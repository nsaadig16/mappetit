"""Format únic d'error: 404, validació (400), AppError i excepcions no controlades (500)."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.errors import AppError, ErrorCode, RegisterExceptionHandlers

# App de prova amb un endpoint per a cada tipus d'error.
error_app = FastAPI()
RegisterExceptionHandlers(error_app)


@error_app.get("/needs-int")
async def needs_int(limit: int):
    """Falla la validació si limit no és un enter."""
    return {}


@error_app.get("/app-error")
async def app_error():
    """Llança un AppError amb codi propi."""
    raise AppError(401, ErrorCode.INVALID_CREDENTIALS, "Invalid credentials")


@error_app.get("/boom")
async def boom():
    """Error no previst."""
    return 1 / 0


client = TestClient(error_app, raise_server_exceptions=False)


def test_not_found():
    """Una ruta inexistent retorna 404 NOT_FOUND."""
    response = client.get("/no-exists")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_validation_error():
    """Un paràmetre invàlid retorna 400 amb el camp a details."""
    response = client.get("/needs-int?limit=abc")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["error"]["details"][0]["field"] == "limit"


def test_app_error():
    """Un AppError surt amb el seu status i el seu codi."""
    response = client.get("/app-error")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_unhandled_exception():
    """Un error no previst retorna 500 INTERNAL_ERROR."""
    response = client.get("/boom")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
