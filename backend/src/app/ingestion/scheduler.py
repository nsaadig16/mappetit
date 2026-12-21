"""APScheduler: schedules the ETLs according to ETL_*_CRON; avoids simultaneous runs of the same source."""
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

# Cron expressions are interpreted in UTC (the backend image does not ship the time zone database)
TIMEZONE = UTC
# At startup, if a source has no successful run within this time, it is run straight away
STARTUP_REFRESH_AFTER = timedelta(hours=24)
STARTUP_DELAY = timedelta(seconds=10)

_scheduler: AsyncIOScheduler | None = None


def cron_for(source: EtlSource) -> str:
    """Cron expression configured for a source (ETL_MEALDB_CRON, ETL_COUNTRIES_CRON)."""
    return {"mealdb": settings.etl_mealdb_cron, "countries": settings.etl_countries_cron}[source]


def cron_interval(cron: str) -> timedelta:
    """Time between two consecutive runs of a cron expression (base of the `degraded` rule)."""
    trigger = CronTrigger.from_crontab(cron, timezone=TIMEZONE)
    first = trigger.get_next_fire_time(None, datetime.now(TIMEZONE))
    second = trigger.get_next_fire_time(first, first + timedelta(seconds=1))
    return second - first


async def _scheduled_run(source: EtlSource) -> None:
    """Scheduler job: runs a source's ETL (skipped if one is already in progress)."""
    structlog.contextvars.clear_contextvars()
    await ETLS[source]().run("scheduled")


def _add_jobs(scheduler: AsyncIOScheduler) -> None:
    """Registers one cron job per source."""
    for source in ETLS:
        scheduler.add_job(
            _scheduled_run,
            CronTrigger.from_crontab(cron_for(source), timezone=TIMEZONE),
            args=[source],
            id=f"etl:{source}",
            max_instances=1,
            coalesce=True,  # If several were missed (API stopped), only one is run
            misfire_grace_time=3600,
        )


async def _schedule_startup_refresh(scheduler: AsyncIOScheduler, db: AsyncDatabase) -> None:
    """Schedules an immediate run of the sources without recent data (fresh clone or API stopped for days)."""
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
    """Starts the scheduler inside the API's event loop (if ETL_SCHEDULER_ENABLED)."""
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
    """Stops the scheduler without waiting for running jobs (BaseETL marks them as interrupted)."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
    _scheduler = None


def next_run(source: EtlSource) -> datetime | None:
    """Next scheduled run of a source (None if the scheduler is not running)."""
    if _scheduler is None:
        return None
    job = _scheduler.get_job(f"etl:{source}")
    return job.next_run_time if job else None


def scheduler_running() -> bool:
    """Whether the scheduler is running."""
    return _scheduler is not None and _scheduler.running
