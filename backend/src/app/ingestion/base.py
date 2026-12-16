"""BaseETL: extract -> transform -> load, crea i actualitza etl_runs (fetched, stored, errors)."""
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

# Camps que gestiona upsert_documents(); no formen part del contingut ni del content_hash
CONTROL_FIELDS = {"content_hash", "first_seen_at", "updated_at", "last_seen_at"}
MAX_ERROR_LENGTH = 500


class EtlAlreadyRunningError(Exception):
    """Ja hi ha una execució en curs per a aquesta font (l'endpoint ho tradueix a 409)."""

    def __init__(self, source: str) -> None:
        super().__init__(f"an ETL run for '{source}' is already in progress")
        self.source = source


def utcnow() -> datetime:
    """Data i hora actuals en UTC (amb zona horària, com les retorna el client de MongoDB)."""
    return datetime.now(UTC)


def content_hash(document: dict[str, Any]) -> str:
    """SHA-256 del contingut d'un document (sense els camps de control), estable entre execucions."""
    content = {k: v for k, v in document.items() if k not in CONTROL_FIELDS}
    payload = json.dumps(content, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def to_document(item: BaseModel | dict[str, Any]) -> dict[str, Any]:
    """Converteix un model (Country, Meal...) en document de MongoDB amb `_id` i sense camps de control."""
    if isinstance(item, BaseModel):
        return item.model_dump(by_alias=True, exclude=CONTROL_FIELDS)
    return {k: v for k, v in item.items() if k not in CONTROL_FIELDS}


async def upsert_documents(
    collection: AsyncCollection, items: Iterable[BaseModel | dict[str, Any]], now: datetime
) -> int:
    """Upsert idempotent per `_id`; només escriu els documents nous o canviats. Retorna quants n'ha escrit."""
    # Un mateix _id dues vegades al lot: es queda l'última versió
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

    # Tots els vistos en aquesta execució, hagin canviat o no
    await collection.update_many({"_id": {"$in": ids}}, {"$set": {"last_seen_at": now}})
    return len(operations)


def _describe(exc: BaseException) -> str:
    """Missatge d'error curt per desar a etl_runs (mai inclou capçaleres ni claus)."""
    message = str(exc) or type(exc).__name__
    return message[:MAX_ERROR_LENGTH]


class BaseETL(ABC):
    """Esquelet comú dels ETL. Cada font implementa extract() i transform(); la base registra l'execució.

    Ús des del scheduler: `await MealDbETL().run("scheduled")`.
    Ús des de `POST /etl/{source}/run`: `run_id = await etl.start("manual")` (retorna l'id de seguida)
    i després `background_tasks.add_task(etl.execute, run_id)`.
    """

    source: ClassVar[EtlSource]
    collection: ClassVar[str]

    # Fonts amb una execució en curs dins d'aquest procés (evita dues execucions simultànies)
    _running: ClassVar[set[str]] = set()

    def __init__(self, db: AsyncDatabase | None = None) -> None:
        self.db = db if db is not None else get_db()

    # --- A implementar per cada font -------------------------------------------------------

    @abstractmethod
    def extract(self) -> AsyncIterator[list[dict[str, Any]]]:
        """Generador asíncron de lots de registres crus (una pàgina, una lletra...)."""

    @abstractmethod
    def transform(self, raw: dict[str, Any]) -> BaseModel | dict[str, Any] | None:
        """Normalitza un registre cru; retorna el document (amb `_id`) o None per descartar-lo."""

    async def load(self, items: list[BaseModel | dict[str, Any]], now: datetime) -> int:
        """Desa un lot a la col·lecció de la font; retorna quants documents s'han escrit."""
        return await upsert_documents(self.db[self.collection], items, now)

    def describe(self, raw: dict[str, Any]) -> str | None:
        """Identificador llegible d'un registre cru per als logs (p. ex. el nom); None si no se'n sap cap."""
        return None

    async def after_load(self, run_id: str) -> None:
        """Pas opcional quan tots els lots s'han carregat (p. ex. mapeig d'àrees o precomputació)."""

    # --- Execució ----------------------------------------------------------------------------

    def _safe_describe(self, raw: Any) -> str | None:
        """`describe()` sense que un registre estrany pugui fer fallar el log."""
        try:
            return self.describe(raw) if isinstance(raw, dict) else None
        except (KeyError, TypeError, ValueError, AttributeError):  # Només és per al log
            return None

    @classmethod
    def is_running(cls) -> bool:
        """Indica si aquesta font té una execució en curs."""
        return cls.source in BaseETL._running

    async def start(self, trigger: EtlTrigger = "manual") -> str:
        """Crea el registre a etl_runs amb estat `running` i retorna el run_id (no executa res encara)."""
        if self.is_running():
            raise EtlAlreadyRunningError(self.source)
        # Sense cap await entre la comprovació i l'alta: atòmic dins del bucle d'esdeveniments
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
        """Executa extract -> transform -> load i actualitza etl_runs. Mai propaga cap excepció."""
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
                        # ValidationError de Pydantic és un ValueError: registre invàlid, es descarta
                        skipped += 1
                        log.warning("etl_record_skipped", error=_describe(exc), record=self._safe_describe(raw))
                        continue
                    if item is not None:
                        items.append(item)
                stored += await self.load(items, now)
                # Progrés visible al dashboard d'admin mentre l'ETL s'executa
                await runs.update_one(
                    {"_id": oid},
                    {"$set": {"fetched": fetched, "stored": stored, "skipped": skipped}},
                )
            await self.after_load(run_id)
        except Exception as exc:  # Un ETL que falla mai tomba l'API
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
        except (PyMongoError, OSError) as exc:  # BD caiguda: només es pot loguejar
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
            # La BD no ha respost: es retorna el que se sap
            return EtlRun(
                _id=run_id, source=self.source, started_at=now, **update  # type: ignore[arg-type]
            )
        run["_id"] = str(run["_id"])
        return EtlRun.model_validate(run)

    async def run(self, trigger: EtlTrigger = "scheduled") -> EtlRun | None:
        """Crea el registre i executa l'ETL de cop (scheduler). Retorna None si ja n'hi havia un en curs."""
        try:
            run_id = await self.start(trigger)
        except EtlAlreadyRunningError:
            logger.info("etl_skipped_already_running", source=self.source, trigger=trigger)
            return None
        return await self.execute(run_id)


# --- Consultes d'etl_runs (per a /etl/{source}/results, /history i /health) ------------------


async def get_last_run(
    db: AsyncDatabase, source: EtlSource, status: EtlStatus | None = None
) -> EtlRun | None:
    """Última execució d'una font (opcionalment, només amb un estat concret)."""
    query: dict[str, Any] = {"source": source}
    if status is not None:
        query["status"] = status
    doc = await db[ETL_RUNS].find_one(query, sort=[("started_at", DESCENDING)])
    if doc is None:
        return None
    doc["_id"] = str(doc["_id"])
    return EtlRun.model_validate(doc)


async def mark_interrupted_runs(db: AsyncDatabase) -> int:
    """En arrencar, marca com a fallades les execucions que van quedar `running` (l'API es va aturar)."""
    result = await db[ETL_RUNS].update_many(
        {"status": "running"},
        {"$set": {"status": "failed", "finished_at": utcnow(), "error": "interrupted: API restarted"}},
    )
    if result.modified_count:
        logger.warning("etl_runs_interrupted", count=result.modified_count)
    return result.modified_count
