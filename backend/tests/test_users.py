"""Permissions: a user only sees their own profile (403), an admin sees any, soft delete."""
import pytest

PASSWORD = "some-pass-123"

# Logs in and returns the response.
def login(client, username, password=PASSWORD):
    return client.post("/auth/login", json={"username": username, "password": password})

# Authorization header built from the login response.
def auth(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}

# Registers a user and returns (id, headers with their token).
def create(client, username):
    user = client.post("/auth/register", json={"username": username, "password": PASSWORD}).json()
    return user["id"], auth(login(client, username))

# Headers with the token of the test admin.
@pytest.fixture
def admin_headers(client, admin):
    return auth(login(client, **admin))

# A user sees their own profile (without hash), gets 403 for others and 401 without a token.
def test_user_only_sees_own_profile(client):
    alice_id, alice = create(client, "alice")
    bob_id, _ = create(client, "bob")
    own = client.get(f"/users/{alice_id}", headers=alice)
    assert own.status_code == 200
    assert own.json()["username"] == "alice"
    assert "password" not in own.text
    for method in ("GET", "DELETE"):
        assert client.request(method, f"/users/{bob_id}", headers=alice).status_code == 403
    assert client.put(f"/users/{bob_id}", json={"email": "x@x.x"}, headers=alice).status_code == 403
    assert client.get(f"/users/{alice_id}").status_code == 401

# An admin sees any profile; an unknown or malformed id gives 404.
def test_admin_sees_anyone_and_gets_404(client, admin_headers):
    alice_id, _ = create(client, "alice")
    assert client.get(f"/users/{alice_id}", headers=admin_headers).status_code == 200
    for missing in ("0" * 24, "not-an-id"):
        assert client.get(f"/users/{missing}", headers=admin_headers).status_code == 404

# Only the fields sent change; a forbidden field (role) or a null password give 400.
def test_update_is_partial_and_cannot_change_role(client):
    alice_id, alice = create(client, "alice")
    url = f"/users/{alice_id}"
    assert client.put(url, json={"email": "a@b.c"}, headers=alice).json()["email"] == "a@b.c"
    assert client.put(url, json={}, headers=alice).json()["email"] == "a@b.c"
    assert login(client, "alice").status_code == 200
    for body in ({"role": "admin"}, {"password": None}, {"password": "short"}):
        assert client.put(url, json=body, headers=alice).status_code == 400
    assert client.get(url, headers=alice).json()["role"] == "user"

# After changing the password, the old one and the old refresh tokens stop working.
def test_password_change_closes_sessions(client):
    alice_id, alice = create(client, "alice")
    old_refresh = login(client, "alice").json()["refresh_token"]
    response = client.put(f"/users/{alice_id}", json={"password": "new-pass-456"}, headers=alice)
    assert response.status_code == 200
    assert login(client, "alice").status_code == 401
    assert login(client, "alice", "new-pass-456").status_code == 200
    assert client.post("/auth/refresh", json={"refresh_token": old_refresh}).status_code == 401

# A deleted user loses access at once, is not listed and the username stays reserved.
def test_soft_delete(client, admin_headers):
    alice_id, alice = create(client, "alice")
    assert client.delete(f"/users/{alice_id}", headers=alice).status_code == 204
    assert client.get(f"/users/{alice_id}", headers=alice).status_code == 401
    assert login(client, "alice").status_code == 401
    assert client.get(f"/users/{alice_id}", headers=admin_headers).status_code == 404
    assert client.get("/users?role=user", headers=admin_headers).json()["data"] == []
    again = client.post("/auth/register", json={"username": "alice", "password": PASSWORD})
    assert again.status_code == 409

# The list is admin only, paginates, filters by role and validates the parameters.
def test_list_users_paginated_and_admin_only(client, admin_headers):
    _, alice = create(client, "alice")
    create(client, "bob")
    assert client.get("/users", headers=alice).status_code == 403
    body = client.get("/users?role=user&page=2&limit=1", headers=admin_headers).json()
    assert [u["username"] for u in body["data"]] == ["bob"]
    assert body["meta"] == {"page": 2, "limit": 1, "total": 2, "pages": 2}
    assert client.get("/users", headers=admin_headers).json()["meta"]["total"] == 3
    assert client.get("/users?role=boss", headers=admin_headers).status_code == 400

# Only an admin changes roles, and the change applies at once with the same token.
def test_change_role(client, admin_headers):
    alice_id, alice = create(client, "alice")
    url = f"/users/{alice_id}/role"
    assert client.put(url, json={"role": "admin"}, headers=alice).status_code == 403
    assert client.put(url, json={"role": "boss"}, headers=admin_headers).status_code == 400
    assert client.put(url, json={"role": "admin"}, headers=admin_headers).json()["role"] == "admin"
    assert client.get("/users", headers=alice).status_code == 200

# The last admin cannot be deleted or demoted; if there is another one, they can.
def test_last_admin_cannot_be_removed(client, admin_headers):
    users = client.get("/users?role=admin", headers=admin_headers).json()["data"]
    url = f"/users/{users[0]['id']}"
    assert client.delete(url, headers=admin_headers).status_code == 409
    demote = client.put(f"{url}/role", json={"role": "user"}, headers=admin_headers)
    assert demote.status_code == 409
    alice_id, _ = create(client, "alice")
    client.put(f"/users/{alice_id}/role", json={"role": "admin"}, headers=admin_headers)
    assert client.delete(url, headers=admin_headers).status_code == 204

# Only the origins in CORS_ORIGINS get the header that allows reading the response.
def test_cors_only_allows_our_origins(client):
    preflight = {"Access-Control-Request-Method": "PUT"}
    ok = client.options("/users/x", headers={"Origin": "http://localhost:5173", **preflight})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5173"
    bad = client.options("/users/x", headers={"Origin": "http://evil.example", **preflight})
    assert "access-control-allow-origin" not in bad.headers
