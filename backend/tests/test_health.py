"""/health with a failing source."""
from datetime import UTC, datetime, timedelta

from app.database import db
from app.ingestion.models import ETL_RUNS


def insert_run(client, source: str, status: str, finished_ago: timedelta, error: str | None = None) -> None:
    """Adds a finished run directly to `etl_runs`."""
    finished = datetime.now(UTC) - finished_ago
    client.portal.call(
        db[ETL_RUNS].insert_one,
        {"source": source, "trigger": "scheduled", "status": status, "started_at": finished - timedelta(seconds=30),
         "finished_at": finished, "fetched": 10, "stored": 0, "skipped": 0, "error": error},
    )


def test_health_without_data_is_degraded(client) -> None:
    """With an empty DB it responds 200; the sources appear as `no_data` and the overall state `degraded`."""
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["database"]["status"] == "up"
    assert body["status"] == "degraded"
    assert {s: v["status"] for s, v in body["sources"].items()} == {"mealdb": "no_data", "countries": "no_data"}


def test_health_reports_failing_source_and_age(client) -> None:
    """A source whose last run failed appears `failing` with the error; the other `ok` with the data age."""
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
    assert countries["last_success"] is not None  # The stored data is still available


def test_health_stale_data(client) -> None:
    """Data older than 2× the cron interval (TheMealDB every 12 h → 24 h) appears `stale`."""
    insert_run(client, "mealdb", "success", timedelta(hours=30))
    insert_run(client, "countries", "success", timedelta(hours=1))

    body = client.get("/health").json()
    assert body["sources"]["mealdb"]["status"] == "stale"
    assert body["sources"]["countries"]["status"] == "ok"


def test_health_recovers_after_success(client) -> None:
    """If a successful run follows a failure, the source goes back to `ok` (the error stays as history)."""
    insert_run(client, "mealdb", "failed", timedelta(hours=3), error="mealdb: timeout: ReadTimeout")
    insert_run(client, "mealdb", "success", timedelta(hours=1))
    insert_run(client, "countries", "success", timedelta(hours=1))

    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["sources"]["mealdb"]["status"] == "ok"
    assert body["sources"]["mealdb"]["last_error"] == "mealdb: timeout: ReadTimeout"
