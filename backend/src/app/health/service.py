"""Estat de la plataforma per a GET /health: base de dades, cada font externa i el scheduler."""
from typing import Literal

from pydantic import BaseModel
from pymongo.asynchronous.database import AsyncDatabase

from app.database import check_database
from app.ingestion.scheduler import scheduler_running
from app.ingestion.schemas import SourceStatus
from app.ingestion.service import all_sources_status

OverallStatus = Literal["ok", "degraded", "down"]


class DatabaseHealth(BaseModel):
    """Estat del replica set de MongoDB."""

    status: Literal["up", "down"]


class HealthReport(BaseModel):
    """Resposta de /health: `down` si la BD no respon, `degraded` si alguna font no està al dia."""

    status: OverallStatus
    database: DatabaseHealth
    scheduler_running: bool
    sources: dict[str, SourceStatus]


async def build_report(db: AsyncDatabase) -> HealthReport:
    """Comprova la BD (timeout de 2 s) i, si respon, l'estat de cada font a partir d'`etl_runs`."""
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
