"""Endpoints A3 (/etl/{source}/run, /results, /history): 202 amb run_id, només admin, 409 i paginació."""
import time
from datetime import UTC, datetime, timedelta

import pytest
import respx

from app.config import settings
from app.database import db
from app.ingestion import http_client
from app.ingestion.base import BaseETL
from app.ingestion.models import ETL_RUNS

COUNTRIES_URL = f"{settings.countries_base_url.rstrip('/')}/countries/v5"
PAGE = {
    "data": {
        "objects": [{"codes": {"alpha_3": "ESP"}, "names": {"common": "Spain", "official": "Kingdom of Spain"}}],
        "meta": {"total": 1, "count": 1, "more": False},
    }
}


def auth(client, username: str, password: str) -> dict[str, str]:
    """Capçalera Authorization amb el token d'accés d'un usuari."""
    token = client.post("/auth/login", json={"username": username, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers(client, admin) -> dict[str, str]:
    """Token de l'admin de test."""
    return auth(client, **admin)


@pytest.fixture(autouse=True)
def no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sense esperes de backoff ni de límit de peticions."""
    monkeypatch.setattr(http_client, "_wait", lambda state: 0)
    monkeypatch.setattr(http_client.RateLimiter, "wait", _no_wait)


async def _no_wait(self) -> None:
    return None


def insert_run(client, source: str, status: str, minutes_ago: int) -> None:
    """Afegeix una execució acabada directament a `etl_runs`."""
    started = datetime.now(UTC) - timedelta(minutes=minutes_ago)
    client.portal.call(
        db[ETL_RUNS].insert_one,
        {"source": source, "trigger": "scheduled", "status": status, "started_at": started,
         "finished_at": started + timedelta(seconds=5), "fetched": 3, "stored": 1, "skipped": 0, "error": None},
    )


def wait_finished(client, headers, source: str, run_id: str, timeout: float = 5.0) -> dict:
    """Consulta l'execució fins que deixa d'estar `running`."""
    deadline = time.monotonic() + timeout
    while True:
        run = client.get(f"/etl/{source}/runs/{run_id}", headers=headers).json()
        if run["status"] != "running" or time.monotonic() > deadline:
            return run
        time.sleep(0.05)


def test_etl_endpoints_require_admin(client) -> None:
    """Sense token 401; amb un usuari normal 403."""
    assert client.post("/etl/mealdb/run").status_code == 401
    client.post("/auth/register", json={"username": "bob", "password": "some-pass-123"})
    headers = auth(client, "bob", "some-pass-123")
    assert client.post("/etl/mealdb/run", headers=headers).status_code == 403
    assert client.get("/etl/mealdb/history", headers=headers).status_code == 403


def test_unknown_source_is_400(client, admin_headers) -> None:
    """Una font que no existeix és un error de validació amb el format únic."""
    response = client.post("/etl/steam/run", headers=admin_headers)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@respx.mock
def test_run_returns_202_and_runs_in_background(client, admin_headers) -> None:
    """El POST respon de seguida amb el run_id; l'execució acaba en segon pla i surt a /results."""
    respx.get(COUNTRIES_URL).respond(200, json=PAGE)

    response = client.post("/etl/countries/run", headers=admin_headers)
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "running" and body["status_url"].endswith(body["run_id"])

    run = wait_finished(client, admin_headers, "countries", body["run_id"])
    assert (run["status"], run["trigger"], run["fetched"], run["stored"]) == ("success", "manual", 1, 1)
    assert client.get("/etl/countries/results", headers=admin_headers).json()["run_id"] == body["run_id"]


def test_run_while_running_is_409(client, admin_headers) -> None:
    """Una segona execució de la mateixa font mentre n'hi ha una en curs dona 409."""
    BaseETL._running.add("mealdb")
    try:
        response = client.post("/etl/mealdb/run", headers=admin_headers)
    finally:
        BaseETL._running.discard("mealdb")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"


def test_results_404_without_runs(client, admin_headers) -> None:
    """Si la font no s'ha executat mai, /results dona 404."""
    response = client.get("/etl/mealdb/results", headers=admin_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_history_is_paginated_newest_first_and_filterable(client, admin_headers) -> None:
    """Historial amb {data, meta}, de més nou a més antic, i filtre per status."""
    for minutes_ago, status in [(30, "success"), (20, "failed"), (10, "success")]:
        insert_run(client, "mealdb", status, minutes_ago)
    insert_run(client, "countries", "success", 5)

    page = client.get("/etl/mealdb/history?page=1&limit=2", headers=admin_headers).json()
    assert page["meta"] == {"page": 1, "limit": 2, "total": 3, "pages": 2}
    assert [r["status"] for r in page["data"]] == ["success", "failed"]

    failed = client.get("/etl/mealdb/history?status=failed", headers=admin_headers).json()
    assert failed["meta"]["total"] == 1
    assert client.get("/etl/mealdb/history?limit=101", headers=admin_headers).status_code == 400
