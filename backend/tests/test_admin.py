"""Admin endpoints: usage statistics from request_log and raw data, only for admins."""
from datetime import UTC, datetime, timedelta

import pytest

from app.admin.models import REQUEST_LOG
from app.admin.service import flush_requests
from app.database import db


# Logs in and returns the headers with the token.
def login(client, username, password):
    token = client.post("/auth/login", json={"username": username, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers(client, admin):
    return login(client, **admin)


# Empties request_log once the requests of the fixtures have been written.
def reset_log(client):
    client.portal.call(flush_requests)
    client.portal.call(db[REQUEST_LOG].delete_many, {})


# Without a token 401; a normal user 403.
def test_admin_endpoints_require_admin(client):
    client.post("/auth/register", json={"username": "alice", "password": "some-pass-123"})
    alice = login(client, "alice", "some-pass-123")
    for path in ("/admin/usage", "/admin/raw/meals"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=alice).status_code == 403


# Requests are grouped by route template and by user, with their error rate.
def test_usage_groups_by_endpoint_and_user(client, admin_headers):
    reset_log(client)
    client.get("/users", headers=admin_headers)
    for user_id in ("unknown-1", "unknown-2"):
        assert client.get(f"/users/{user_id}", headers=admin_headers).status_code == 404
    client.get("/no-such-page/1")
    client.portal.call(flush_requests)
    body = client.get("/admin/usage", headers=admin_headers).json()

    assert body["summary"]["requests"] == 4
    assert body["summary"]["client_errors"] == 3 and body["summary"]["server_errors"] == 0
    assert body["summary"]["error_rate"] == 0.75
    endpoints = {(e["method"], e["path"]): e for e in body["by_endpoint"]}
    assert endpoints[("GET", "/users/{user_id}")]["requests"] == 2
    assert endpoints[("GET", "/users/{user_id}")]["error_rate"] == 1
    assert endpoints[("GET", "(unmatched)")]["requests"] == 1
    assert {u["username"]: u["requests"] for u in body["by_user"]} == {"admin_test": 3, None: 1}


# Only the requested days count, and an empty period is not an error.
def test_usage_period(client, admin_headers):
    reset_log(client)
    old = {"method": "GET", "path": "/health", "status": 503, "user_id": None, "duration_ms": 10.0}
    client.portal.call(db[REQUEST_LOG].insert_one, {**old, "at": datetime.now(UTC) - timedelta(days=3)})
    empty = client.get("/admin/usage?days=1", headers=admin_headers).json()
    assert empty["summary"]["requests"] == 0 and empty["summary"]["error_rate"] is None
    reset_log(client)
    client.portal.call(db[REQUEST_LOG].insert_one, {**old, "at": datetime.now(UTC) - timedelta(days=3)})
    week = client.get("/admin/usage?days=7", headers=admin_headers).json()
    assert week["summary"]["server_errors"] == 1
    assert client.get("/admin/usage?days=31", headers=admin_headers).status_code == 400


# Raw data is paginated; the collections with private data are not available.
def test_raw_data(client, admin_headers):
    client.portal.call(db.meals.insert_many, [{"_id": i, "name": f"Meal {i}"} for i in range(1, 4)])
    client.portal.call(db.etl_runs.insert_one, {"source": "mealdb", "started_at": datetime.now(UTC)})
    body = client.get("/admin/raw/meals?limit=2", headers=admin_headers).json()
    assert [d["name"] for d in body["data"]] == ["Meal 1", "Meal 2"]
    assert body["meta"] == {"page": 1, "limit": 2, "total": 3, "pages": 2}
    assert client.get("/admin/raw/etl_runs", headers=admin_headers).status_code == 200
    for table in ("users", "refresh_tokens", "request_log"):
        assert client.get(f"/admin/raw/{table}", headers=admin_headers).status_code == 400
