"""Fixtures: test DB, app client, admin user."""
import os

os.environ["MONGODB_DB"] = "mappetit_test"
# The tests must never call the real external APIs from the scheduler
os.environ["ETL_SCHEDULER_ENABLED"] = "false"
# Each test empties the DB: a cached result from another test would be wrong (test_analytics_cache.py enables it)
os.environ["ANALYTICS_CACHE_TTL_SECONDS"] = "0"
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.auth.security import hash_password
from app.database import client as mongo_client
from app.database import db
from app.main import app


# Client of the real app (with lifespan: creates the indexes); drops the test DB at the end.
@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
        test_client.portal.call(mongo_client.drop_database, "mappetit_test")

# Empties the collections before each test that uses the DB.
@pytest.fixture(autouse=True)
def clean_db(request):
    if "client" in request.fixturenames:
        portal = request.getfixturevalue("client").portal
        for name in portal.call(db.list_collection_names):
            portal.call(db[name].delete_many, {})

# Creates an admin directly in the DB and returns its credentials.
@pytest.fixture
def admin(client):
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
