"""Cross-cutting infrastructure: X-Request-ID, logs without secrets, pagination, initial admin."""
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.auth.security import verify_password
from app.auth.service import ensure_bootstrap_admin
from app.config import settings
from app.database import db
from app.errors import RegisterExceptionHandlers
from app.logging import redact_sensitive
from app.middleware import request_id_middleware
from app.pagination import Page, PageParams

# Test app with the middleware and a paginated endpoint
infra_app = FastAPI()
RegisterExceptionHandlers(infra_app)
infra_app.middleware("http")(request_id_middleware)


# 45 paginated integers.
@infra_app.get("/items")
async def items(params: PageParams = Depends()) -> Page[int]:
    all_items = list(range(45))
    return Page.build(all_items[params.skip : params.skip + params.limit], len(all_items), params)


# Unexpected error.
@infra_app.get("/boom")
async def boom():
    return 1 / 0


infra_client = TestClient(infra_app, raise_server_exceptions=False)


# Every response has X-Request-ID, the same one that appears inside the errors.
def test_request_id_is_generated_and_returned():
    response = infra_client.get("/no-exists")
    request_id = response.headers["X-Request-ID"]
    assert request_id
    assert response.json()["error"]["request_id"] == request_id


# The client's X-Request-ID is kept if valid; otherwise a new one is generated.
def test_client_request_id_is_propagated_and_validated():
    ok = infra_client.get("/items", headers={"X-Request-ID": "abc-123"})
    assert ok.headers["X-Request-ID"] == "abc-123"
    bad = infra_client.get("/items", headers={"X-Request-ID": "bad id\nwith newline"})
    assert bad.headers["X-Request-ID"] != "bad id\nwith newline"


# 500 errors (which skip the middleware) also carry the request_id.
def test_500_also_has_request_id():
    response = infra_client.get("/boom")
    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == response.json()["error"]["request_id"]


# The log filter hides passwords and tokens, also inside nested objects.
def test_logs_never_contain_secrets():
    event = redact_sensitive(
        None,
        "info",
        {"event": "login", "password": "p", "body": {"refresh_token": "t", "username": "alice"}},
    )
    assert event["password"] == "[REDACTED]"
    assert event["body"]["refresh_token"] == "[REDACTED]"
    assert event["body"]["username"] == "alice"


# Pagination: correct meta, and an out-of-range page returns 200 with empty data.
def test_pagination_meta_and_out_of_range():
    body = infra_client.get("/items?page=3&limit=20").json()
    assert body["data"] == list(range(40, 45))
    assert body["meta"] == {"page": 3, "limit": 20, "total": 45, "pages": 3}
    empty = infra_client.get("/items?page=99&limit=20")
    assert empty.status_code == 200
    assert empty.json()["data"] == []


# limit > 100 gives 400 VALIDATION_ERROR (it is not silently trimmed).
def test_pagination_limit_over_max():
    response = infra_client.get("/items?limit=101")
    assert response.status_code == 400
    assert response.json()["error"]["details"][0]["field"] == "limit"


# The initial admin is created from BOOTSTRAP_ADMIN_* and is not duplicated.
def test_bootstrap_admin_is_created_once(client):
    assert client.portal.call(ensure_bootstrap_admin, db) is True
    assert client.portal.call(ensure_bootstrap_admin, db) is False
    admin = client.portal.call(db.users.find_one, {"username": settings.bootstrap_admin_username})
    assert admin["role"] == "admin"
    assert verify_password(settings.bootstrap_admin_password, admin["password_hash"])
