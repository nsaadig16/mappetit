"""BaseETL: extract -> transform -> load, creates and updates etl_runs (fetched, stored, errors)."""
import hashlib
import json
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Iterable
from datetime import UTC, datetime
from typing import Any, ClassVar

import structlog
from bson import ObjectId
from pydantic import BaseModel
from pymongo import DESCENDING, UpdateOne
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.database import get_db
from app.ingestion.models import ETL_RUNS, EtlRun, EtlSource, EtlStatus, EtlTrigger

logger = structlog.get_logger(__name__)

# Fields managed by upsert_documents(); they are not part of the content nor of the content_hash
CONTROL_FIELDS = {"content_hash", "first_seen_at", "updated_at", "last_seen_at"}
MAX_ERROR_LENGTH = 500


class EtlAlreadyRunningError(Exception):
    """There is already a run in progress for this source (the endpoint turns it into a 409)."""

    def __init__(self, source: str) -> None:
        super().__init__(f"an ETL run for '{source}' is already in progress")
        self.source = source


def utcnow() -> datetime:
    """Current date and time in UTC (timezone-aware, as the MongoDB client returns them)."""
    return datetime.now(UTC)


def content_hash(document: dict[str, Any]) -> str:
    """SHA-256 of the content of a document (without the control fields), stable across runs."""
    content = {k: v for k, v in document.items() if k not in CONTROL_FIELDS}
    payload = json.dumps(content, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def to_document(item: BaseModel | dict[str, Any]) -> dict[str, Any]:
    """Turns a model (Country, Meal...) into a MongoDB document with `_id` and without control fields."""
    if isinstance(item, BaseModel):
        return item.model_dump(by_alias=True, exclude=CONTROL_FIELDS)
    return {k: v for k, v in item.items() if k not in CONTROL_FIELDS}


async def upsert_documents(
    collection: AsyncCollection, items: Iterable[BaseModel | dict[str, Any]], now: datetime
) -> int:
    """Idempotent upsert by `_id`; only writes new or changed documents. Returns how many it wrote."""
    # The same _id twice in the batch: the last version wins
    docs = {doc["_id"]: doc for doc in map(to_document, items)}
    if not docs:
        return 0
    for doc in docs.values():
        doc["content_hash"] = content_hash(doc)

    ids = list(docs)
    existing = {
        d["_id"]: d.get("content_hash")
        async for d in collection.find({"_id": {"$in": ids}}, {"content_hash": 1})
    }

    operations = [
        UpdateOne(
            {"_id": _id},
            {
                "$set": {**{k: v for k, v in doc.items() if k != "_id"}, "updated_at": now},
                "$setOnInsert": {"first_seen_at": now},
            },
            upsert=True,
        )
        for _id, doc in docs.items()
        if existing.get(_id) != doc["content_hash"]
    ]
    if operations:
        await collection.bulk_write(operations, ordered=False)

    # All the ones seen in this run, whether they changed or not
    await collection.update_many({"_id": {"$in": ids}}, {"$set": {"last_seen_at": now}})
    return len(operations)


def _describe(exc: BaseException) -> str:
    """Short error message to store in etl_runs (never includes headers or keys)."""
    message = str(exc) or type(exc).__name__
    return message[:MAX_ERROR_LENGTH]


class BaseETL(ABC):
    """Common skeleton of the ETLs. Each source implements extract() and transform(); the base records the run.

    Usage from the scheduler: `await MealDbETL().run("scheduled")`.
    Usage from `POST /etl/{source}/run`: `run_id = await etl.start("manual")` (returns the id at once)
    and then `background_tasks.add_task(etl.execute, run_id)`.
    """

    source: ClassVar[EtlSource]
    collection: ClassVar[str]

    # Sources with a run in progress within this process (avoids two simultaneous runs)
    _running: ClassVar[set[str]] = set()

    def __init__(self, db: AsyncDatabase | None = None) -> None:
        self.db = db if db is not None else get_db()

    # --- To be implemented by each source ------------------------------------------------------

    @abstractmethod
    def extract(self) -> AsyncIterator[list[dict[str, Any]]]:
        """Async generator of batches of raw records (a page, a letter...)."""

    @abstractmethod
    def transform(self, raw: dict[str, Any]) -> BaseModel | dict[str, Any] | None:
        """Normalizes a raw record; returns the document (with `_id`) or None to drop it."""

    async def load(self, items: list[BaseModel | dict[str, Any]], now: datetime) -> int:
        """Stores a batch in the source's collection; returns how many documents were written."""
        return await upsert_documents(self.db[self.collection], items, now)

    def describe(self, raw: dict[str, Any]) -> str | None:
        """Readable identifier of a raw record for the logs (e.g. the name); None if none is known."""
        return None

    async def after_load(self, run_id: str) -> None:
        """Optional step once all the batches are loaded (e.g. area mapping or precomputation)."""

    # --- Run --------------------------------------------------------------------------------------

    def _safe_describe(self, raw: Any) -> str | None:
        """`describe()` without letting an odd record make the log fail."""
        try:
            return self.describe(raw) if isinstance(raw, dict) else None
        except (KeyError, TypeError, ValueError, AttributeError):  # Only for the log
            return None

    @classmethod
    def is_running(cls) -> bool:
        """Whether this source has a run in progress."""
        return cls.source in BaseETL._running

    async def start(self, trigger: EtlTrigger = "manual") -> str:
        """Creates the etl_runs record with status `running` and returns the run_id (does not run anything yet)."""
        if self.is_running():
            raise EtlAlreadyRunningError(self.source)
        # No await between the check and the insert: atomic within the event loop
        BaseETL._running.add(self.source)
        try:
            run = EtlRun(source=self.source, trigger=trigger, started_at=utcnow())
            result = await self.db[ETL_RUNS].insert_one(
                run.model_dump(by_alias=True, exclude={"id"})
            )
        except BaseException:
            BaseETL._running.discard(self.source)
            raise
        return str(result.inserted_id)

    async def execute(self, run_id: str) -> EtlRun:
        """Runs extract -> transform -> load and updates etl_runs. Never propagates any exception."""
        oid = ObjectId(run_id)
        runs = self.db[ETL_RUNS]
        fetched = stored = skipped = 0
        status: EtlStatus = "success"
        error: str | None = None
        now = utcnow()
        log = logger.bind(run_id=run_id, source=self.source)
        log.info("etl_started")

        try:
            async for batch in self.extract():
                fetched += len(batch)
                items = []
                for raw in batch:
                    try:
                        item = self.transform(raw)
                    except (ValueError, KeyError, TypeError) as exc:
                        # Pydantic's ValidationError is a ValueError: invalid record, it is dropped
                        skipped += 1
                        log.warning("etl_record_skipped", error=_describe(exc), record=self._safe_describe(raw))
                        continue
                    if item is not None:
                        items.append(item)
                stored += await self.load(items, now)
                # Progress visible in the admin dashboard while the ETL runs
                await runs.update_one(
                    {"_id": oid},
                    {"$set": {"fetched": fetched, "stored": stored, "skipped": skipped}},
                )
            await self.after_load(run_id)
        except Exception as exc:  # A failing ETL never brings the API down
            status, error = "failed", _describe(exc)
            log.exception("etl_failed", error=error)

        finished = utcnow()
        update = {
            "status": status,
            "finished_at": finished,
            "fetched": fetched,
            "stored": stored,
            "skipped": skipped,
            "error": error,
        }
        try:
            await runs.update_one({"_id": oid}, {"$set": update})
        except (PyMongoError, OSError) as exc:  # DB down: it can only be logged
            log.error("etl_run_not_saved", error=_describe(exc))
        finally:
            BaseETL._running.discard(self.source)

        log.info(
            "etl_finished",
            status=status,
            fetched=fetched,
            stored=stored,
            skipped=skipped,
            duration_seconds=round((finished - now).total_seconds(), 2),
        )
        run = await self.db[ETL_RUNS].find_one({"_id": oid})
        if run is None:
            # The DB did not respond: return what is known
            return EtlRun(
                _id=run_id, source=self.source, started_at=now, **update  # type: ignore[arg-type]
            )
        run["_id"] = str(run["_id"])
        return EtlRun.model_validate(run)

    async def run(self, trigger: EtlTrigger = "scheduled") -> EtlRun | None:
        """Creates the record and runs the ETL straight away (scheduler). Returns None if one was already in progress."""
        try:
            run_id = await self.start(trigger)
        except EtlAlreadyRunningError:
            logger.info("etl_skipped_already_running", source=self.source, trigger=trigger)
            return None
        return await self.execute(run_id)


# --- etl_runs queries (for /etl/{source}/results, /history and /health) ----------------------


async def get_last_run(
    db: AsyncDatabase, source: EtlSource, status: EtlStatus | None = None
) -> EtlRun | None:
    """Last run of a source (optionally, only with a given status)."""
    query: dict[str, Any] = {"source": source}
    if status is not None:
        query["status"] = status
    doc = await db[ETL_RUNS].find_one(query, sort=[("started_at", DESCENDING)])
    if doc is None:
        return None
    doc["_id"] = str(doc["_id"])
    return EtlRun.model_validate(doc)


async def mark_interrupted_runs(db: AsyncDatabase) -> int:
    """At startup, marks as failed the runs left `running` (the API was stopped)."""
    result = await db[ETL_RUNS].update_many(
        {"status": "running"},
        {"$set": {"status": "failed", "finished_at": utcnow(), "error": "interrupted: API restarted"}},
    )
    if result.modified_count:
        logger.warning("etl_runs_interrupted", count=result.modified_count)
    return result.modified_count
