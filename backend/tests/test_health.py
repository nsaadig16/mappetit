"""/health amb una font fallant."""
from datetime import UTC, datetime, timedelta

from app.database import db
from app.ingestion.models import ETL_RUNS


def insert_run(client, source: str, status: str, finished_ago: timedelta, error: str | None = None) -> None:
    """Afegeix una execució acabada directament a `etl_runs`."""
    finished = datetime.now(UTC) - finished_ago
    client.portal.call(
        db[ETL_RUNS].insert_one,
        {"source": source, "trigger": "scheduled", "status": status, "started_at": finished - timedelta(seconds=30),
         "finished_at": finished, "fetched": 10, "stored": 0, "skipped": 0, "error": error},
    )


def test_health_without_data_is_degraded(client) -> None:
    """Amb la BD buida respon 200; les fonts surten com a `no_data` i l'estat general `degraded`."""
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["database"]["status"] == "up"
    assert body["status"] == "degraded"
    assert {s: v["status"] for s, v in body["sources"].items()} == {"mealdb": "no_data", "countries": "no_data"}


def test_health_reports_failing_source_and_age(client) -> None:
    """Una font amb l'última execució fallada surt `failing` amb l'error; l'altra `ok` amb l'edat de les dades."""
    insert_run(client, "mealdb", "success", timedelta(hours=2))
    insert_run(client, "countries", "success", timedelta(hours=5))
    insert_run(client, "countries", "failed", timedelta(hours=1), error="countries: network error: ConnectError")

    body = client.get("/health").json()
    mealdb, countries = body["sources"]["mealdb"], body["sources"]["countries"]

    assert body["status"] == "degraded"
    assert (mealdb["status"], mealdb["degraded"]) == ("ok", False)
    assert 1.9 < mealdb["age_hours"] < 2.1
    assert countries["status"] == "failing"
    assert countries["last_error"] == "countries: network error: ConnectError"
    assert countries["last_success"] is not None  # Les dades guardades continuen disponibles


def test_health_stale_data(client) -> None:
    """Dades de fa més de 2× l'interval del cron (TheMealDB cada 12 h → 24 h) surten `stale`."""
    insert_run(client, "mealdb", "success", timedelta(hours=30))
    insert_run(client, "countries", "success", timedelta(hours=1))

    body = client.get("/health").json()
    assert body["sources"]["mealdb"]["status"] == "stale"
    assert body["sources"]["countries"]["status"] == "ok"


def test_health_recovers_after_success(client) -> None:
    """Si després d'una fallada hi ha una execució correcta, la font torna a `ok` (l'error queda com a històric)."""
    insert_run(client, "mealdb", "failed", timedelta(hours=3), error="mealdb: timeout: ReadTimeout")
    insert_run(client, "mealdb", "success", timedelta(hours=1))
    insert_run(client, "countries", "success", timedelta(hours=1))

    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["sources"]["mealdb"]["status"] == "ok"
    assert body["sources"]["mealdb"]["last_error"] == "mealdb: timeout: ReadTimeout"
