"""Platform state for GET /health: database, each external source and the scheduler."""
from typing import Literal

from pydantic import BaseModel
from pymongo.asynchronous.database import AsyncDatabase

from app.database import check_database
from app.ingestion.scheduler import scheduler_running
from app.ingestion.schemas import SourceStatus
from app.ingestion.service import all_sources_status

OverallStatus = Literal["ok", "degraded", "down"]


class DatabaseHealth(BaseModel):
    """State of the MongoDB replica set."""

    status: Literal["up", "down"]


class HealthReport(BaseModel):
    """/health response: `down` if the DB does not respond, `degraded` if any source is not up to date."""

    status: OverallStatus
    database: DatabaseHealth
    scheduler_running: bool
    sources: dict[str, SourceStatus]


async def build_report(db: AsyncDatabase) -> HealthReport:
    """Checks the DB (2 s timeout) and, if it responds, the state of each source from `etl_runs`."""
    database_up = await check_database()
    sources = await all_sources_status(db) if database_up else {}
    if not database_up:
        overall: OverallStatus = "down"
    elif any(s.degraded for s in sources.values()):
        overall = "degraded"
    else:
        overall = "ok"
    return HealthReport(
        status=overall,
        database=DatabaseHealth(status="up" if database_up else "down"),
        scheduler_running=scheduler_running(),
        sources=sources,
    )
