"""Fixtures: BD de test, client httpx AsyncClient, usuaris user/admin amb tokens."""
import os

os.environ["MONGODB_DB"] = "mappetit_test"
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.auth.security import hash_password
from app.database import client as mongo_client
from app.database import db
from app.main import app


@pytest.fixture(scope="session")
def client():
    """Client de l'app real (amb lifespan: crea els índexs); esborra la BD de test en acabar."""
    with TestClient(app) as test_client:
        yield test_client
        test_client.portal.call(mongo_client.drop_database, "mappetit_test")

@pytest.fixture(autouse=True)
def clean_db(request):
    """Buida les col·leccions abans de cada test que fa servir la BD."""
    if "client" in request.fixturenames:
        portal = request.getfixturevalue("client").portal
        for name in portal.call(db.list_collection_names):
            portal.call(db[name].delete_many, {})

@pytest.fixture
def admin(client):
    """Crea un admin directament a la BD i retorna les seves credencials."""
    client.portal.call(
        db.users.insert_one,
        {
            "username": "admin_test",
            "password_hash": hash_password("admin-pass-123"),
            "role": "admin",
            "created_at": datetime.now(UTC),
            "deleted_at": None,
        },
    )
    return {"username": "admin_test", "password": "admin-pass-123"}
