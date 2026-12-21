"""ETL run logic: launching them in the background, querying them and computing the state of each source."""
import asyncio
from datetime import UTC, datetime
from typing import Any

import structlog
from bson import ObjectId
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.errors import AppError, ErrorCode
from app.ingestion.base import BaseETL, EtlAlreadyRunningError, get_last_run
from app.ingestion.models import ETL_RUNS, EtlRun, EtlSource, EtlStatus
from app.ingestion.scheduler import cron_for, cron_interval, next_run
from app.ingestion.schemas import SourceStatus
from app.ingestion.sources import ETLS
from app.pagination import PageParams

logger = structlog.get_logger(__name__)

# References to the background runs so that the garbage collector does not stop them halfway
_background: set[asyncio.Task[Any]] = set()


async def _execute_detached(etl: BaseETL, run_id: str) -> None:
    """Runs the ETL outside the request; its logs carry `run_id` instead of `request_id`."""
    structlog.contextvars.clear_contextvars()
    await etl.execute(run_id)


async def start_run(db: AsyncDatabase, source: EtlSource) -> str:
    """Creates the manual run and launches it in the background; 409 if the source already has one in progress."""
    etl = ETLS[source](db)
    try:
        run_id = await etl.start("manual")
    except EtlAlreadyRunningError as exc:
        raise AppError(409, ErrorCode.CONFLICT, f"An ETL run for '{source}' is already in progress") from exc
    task = asyncio.create_task(_execute_detached(etl, run_id))
    _background.add(task)
    task.add_done_callback(_background.discard)
    logger.info("etl_run_requested", source=source, run_id=run_id)
    return run_id


def _to_run(doc: dict[str, Any]) -> EtlRun:
    """`etl_runs` document to model (the `ObjectId` becomes text)."""
    doc["_id"] = str(doc["_id"])
    return EtlRun.model_validate(doc)


async def get_latest_run(db: AsyncDatabase, source: EtlSource) -> EtlRun:
    """Last run of a source (in progress or finished); 404 if there is none."""
    run = await get_last_run(db, source)
    if run is None:
        raise AppError(404, ErrorCode.NOT_FOUND, f"No ETL runs for '{source}' yet")
    return run


async def get_run(db: AsyncDatabase, source: EtlSource, run_id: str) -> EtlRun:
    """A specific run of a source; 404 if the id does not exist or belongs to another source."""
    doc = None
    if ObjectId.is_valid(run_id):
        doc = await db[ETL_RUNS].find_one({"_id": ObjectId(run_id), "source": source})
    if doc is None:
        raise AppError(404, ErrorCode.NOT_FOUND, "ETL run not found")
    return _to_run(doc)


async def list_runs(
    db: AsyncDatabase, source: EtlSource, params: PageParams, status: EtlStatus | None = None
) -> tuple[list[EtlRun], int]:
    """Page of a source's history (from newest to oldest) and the total."""
    query: dict[str, Any] = {"source": source}
    if status is not None:
        query["status"] = status
    cursor = (
        db[ETL_RUNS]
        .find(query)
        .sort([("started_at", DESCENDING), ("_id", DESCENDING)])
        .skip(params.skip)
        .limit(params.limit)
    )
    return [_to_run(doc) async for doc in cursor], await db[ETL_RUNS].count_documents(query)


async def source_status(db: AsyncDatabase, source: EtlSource, now: datetime | None = None) -> SourceStatus:
    """State of a source: `failing` if the last finished run failed, `stale` if the data is older than
    2× its cron interval, `no_data` if it never succeeded; `degraded` if it is not `ok`."""
    now = now or datetime.now(UTC)
    last_success = await get_last_run(db, source, status="success")
    last_failed = await get_last_run(db, source, status="failed")

    finished = [r for r in (last_success, last_failed) if r is not None and r.finished_at]
    last_finished = max(finished, key=lambda r: r.finished_at) if finished else None
    success_at = last_success.finished_at if last_success else None
    age_hours = round((now - success_at).total_seconds() / 3600, 2) if success_at else None

    if success_at is None:
        state = "failing" if last_failed else "no_data"
    elif last_finished is not None and last_finished.status == "failed":
        state = "failing"
    elif now - success_at > 2 * cron_interval(cron_for(source)):
        state = "stale"
    else:
        state = "ok"

    return SourceStatus(
        status=state,
        degraded=state != "ok",
        running=ETLS[source].is_running(),
        last_success=success_at,
        age_hours=age_hours,
        last_run_status=last_finished.status if last_finished else None,
        last_error=last_failed.error if last_failed else None,
        last_error_at=last_failed.finished_at if last_failed else None,
        next_run=next_run(source),
    )


async def all_sources_status(db: AsyncDatabase) -> dict[EtlSource, SourceStatus]:
    """State of all the registered sources."""
    return {source: await source_status(db, source) for source in ETLS}
