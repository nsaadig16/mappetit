"""APScheduler: programa els ETLs segons ETL_*_CRON; evita execucions simultànies de la mateixa font."""
from datetime import UTC, datetime, timedelta

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from pymongo.asynchronous.database import AsyncDatabase

from app.config import settings
from app.ingestion.base import get_last_run
from app.ingestion.models import EtlSource
from app.ingestion.sources import ETLS

logger = structlog.get_logger(__name__)

# Els cron s'interpreten en UTC (la imatge del backend no porta la base de dades de zones horàries)
TIMEZONE = UTC
# En arrencar, si una font no té cap execució correcta en aquest temps, s'executa de seguida
STARTUP_REFRESH_AFTER = timedelta(hours=24)
STARTUP_DELAY = timedelta(seconds=10)

_scheduler: AsyncIOScheduler | None = None


def cron_for(source: EtlSource) -> str:
    """Expressió cron configurada per a una font (ETL_MEALDB_CRON, ETL_COUNTRIES_CRON)."""
    return {"mealdb": settings.etl_mealdb_cron, "countries": settings.etl_countries_cron}[source]


def cron_interval(cron: str) -> timedelta:
    """Temps entre dues execucions seguides d'una expressió cron (base de la regla de `degraded`)."""
    trigger = CronTrigger.from_crontab(cron, timezone=TIMEZONE)
    first = trigger.get_next_fire_time(None, datetime.now(TIMEZONE))
    second = trigger.get_next_fire_time(first, first + timedelta(seconds=1))
    return second - first


async def _scheduled_run(source: EtlSource) -> None:
    """Feina del scheduler: executa l'ETL d'una font (si ja n'hi ha un en curs, se salta)."""
    structlog.contextvars.clear_contextvars()
    await ETLS[source]().run("scheduled")


def _add_jobs(scheduler: AsyncIOScheduler) -> None:
    """Registra una feina cron per font."""
    for source in ETLS:
        scheduler.add_job(
            _scheduled_run,
            CronTrigger.from_crontab(cron_for(source), timezone=TIMEZONE),
            args=[source],
            id=f"etl:{source}",
            max_instances=1,
            coalesce=True,  # Si se n'han perdut diverses (API aturada), només se n'executa una
            misfire_grace_time=3600,
        )


async def _schedule_startup_refresh(scheduler: AsyncIOScheduler, db: AsyncDatabase) -> None:
    """Programa una execució immediata de les fonts sense dades recents (clon net o API aturada dies)."""
    now = datetime.now(UTC)
    for source in ETLS:
        last = await get_last_run(db, source, status="success")
        if last is None or (last.finished_at and now - last.finished_at > STARTUP_REFRESH_AFTER):
            scheduler.add_job(
                _scheduled_run,
                DateTrigger(run_date=now + STARTUP_DELAY, timezone=TIMEZONE),
                args=[source],
                id=f"etl:{source}:startup",
                replace_existing=True,
            )
            logger.info("etl_startup_refresh_scheduled", source=source)


async def start_scheduler(db: AsyncDatabase) -> None:
    """Arrenca el scheduler dins del bucle d'esdeveniments de l'API (si ETL_SCHEDULER_ENABLED)."""
    global _scheduler
    if not settings.etl_scheduler_enabled:
        logger.info("etl_scheduler_disabled")
        return
    _scheduler = AsyncIOScheduler(timezone=TIMEZONE)
    _add_jobs(_scheduler)
    await _schedule_startup_refresh(_scheduler, db)
    _scheduler.start()
    logger.info("etl_scheduler_started", jobs=[job.id for job in _scheduler.get_jobs()])


def stop_scheduler() -> None:
    """Atura el scheduler sense esperar les feines en curs (BaseETL les marca com a interrompudes)."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
    _scheduler = None


def next_run(source: EtlSource) -> datetime | None:
    """Pròxima execució programada d'una font (None si el scheduler no està actiu)."""
    if _scheduler is None:
        return None
    job = _scheduler.get_job(f"etl:{source}")
    return job.next_run_time if job else None


def scheduler_running() -> bool:
    """Indica si el scheduler està actiu."""
    return _scheduler is not None and _scheduler.running
