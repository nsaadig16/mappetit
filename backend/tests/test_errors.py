"""Single error format: 404, validation (400), AppError and unhandled exceptions (500)."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.errors import AppError, ErrorCode, RegisterExceptionHandlers

# Test app with one endpoint for each kind of error.
error_app = FastAPI()
RegisterExceptionHandlers(error_app)


# Fails validation if limit is not an integer.
@error_app.get("/needs-int")
async def needs_int(limit: int):
    return {}


# Raises an AppError with its own code.
@error_app.get("/app-error")
async def app_error():
    raise AppError(401, ErrorCode.INVALID_CREDENTIALS, "Invalid credentials")


# Unexpected error.
@error_app.get("/boom")
async def boom():
    return 1 / 0


client = TestClient(error_app, raise_server_exceptions=False)


# An unknown route returns 404 NOT_FOUND.
def test_not_found():
    response = client.get("/no-exists")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


# An invalid parameter returns 400 with the field in details.
def test_validation_error():
    response = client.get("/needs-int?limit=abc")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["error"]["details"][0]["field"] == "limit"


# An AppError comes out with its own status and code.
def test_app_error():
    response = client.get("/app-error")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


# An unexpected error returns 500 INTERNAL_ERROR.
def test_unhandled_exception():
    response = client.get("/boom")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
