"""Writes request_log, aggregates it for /admin/usage and reads the raw collections."""
import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.admin.models import REQUEST_LOG, RequestLog
from app.admin.schemas import EndpointUsage, RawTable, UsageCounts, UsageReport, UserUsage
from app.pagination import PageParams
from app.users.models import USERS

logger = structlog.get_logger()

# The busiest endpoints and users are enough for the dashboard
MAX_ROWS = 50
# If the DB is down the entries are dropped instead of piling up in memory
MAX_PENDING = 1000

# References to the pending writes, so that the garbage collector does not stop them halfway
_pending: set[asyncio.Task[None]] = set()


# Saves one request. The statistics must never break the API: an error is only logged.
async def _save(db: AsyncDatabase, entry: RequestLog) -> None:
    try:
        await db[REQUEST_LOG].insert_one(entry.model_dump())
    except PyMongoError as exc:
        logger.warning("request_log_failed", error=type(exc).__name__)


# Saves the request in the background, so that the client does not wait for it.
def record_request(db: AsyncDatabase, entry: RequestLog) -> None:
    if len(_pending) >= MAX_PENDING:
        return
    task = asyncio.create_task(_save(db, entry))
    _pending.add(task)
    task.add_done_callback(_pending.discard)


# Waits for the pending writes (when the API stops, and in the tests).
async def flush_requests() -> None:
    await asyncio.gather(*_pending)


# $group stage with the counters of UsageCounts.
def _group(key: Any) -> dict[str, Any]:
    def count_if(condition: dict[str, Any]) -> dict[str, Any]:
        return {"$sum": {"$cond": [condition, 1, 0]}}

    return {
        "$group": {
            "_id": key,
            "requests": {"$sum": 1},
            "client_errors": count_if({"$and": [{"$gte": ["$status", 400]}, {"$lt": ["$status", 500]}]}),
            "server_errors": count_if({"$gte": ["$status", 500]}),
            "avg_duration_ms": {"$avg": "$duration_ms"},
        }
    }


# Counters of a $group result, with the error rate.
def _counts(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "requests": row["requests"],
        "client_errors": row["client_errors"],
        "server_errors": row["server_errors"],
        "error_rate": round((row["client_errors"] + row["server_errors"]) / row["requests"], 4),
        "avg_duration_ms": round(row["avg_duration_ms"], 1),
    }


# Requests of the last days: totals, per endpoint and per user, the busiest first.
async def usage(db: AsyncDatabase, days: int) -> UsageReport:
    since = datetime.now(UTC) - timedelta(days=days)
    busiest = [{"$sort": {"requests": -1, "_id": 1}}, {"$limit": MAX_ROWS}]
    cursor = await db[REQUEST_LOG].aggregate(
        [
            {"$match": {"at": {"$gte": since}}},
            {
                "$facet": {
                    "total": [_group(None)],
                    "endpoints": [_group({"path": "$path", "method": "$method"}), *busiest],
                    "users": [_group("$user_id"), *busiest],
                }
            },
        ]
    )
    result = (await cursor.to_list())[0]
    ids = [ObjectId(row["_id"]) for row in result["users"] if row["_id"]]
    users = await db[USERS].find({"_id": {"$in": ids}}, {"username": 1}).to_list()
    names = {str(user["_id"]): user["username"] for user in users}
    return UsageReport(
        since=since,
        summary=UsageCounts(**_counts(result["total"][0])) if result["total"] else UsageCounts(),
        by_endpoint=[EndpointUsage(**row["_id"], **_counts(row)) for row in result["endpoints"]],
        by_user=[
            UserUsage(user_id=row["_id"], username=names.get(row["_id"]), **_counts(row)) for row in result["users"]
        ],
    )


# One page of a collection as it is stored; `_id` is returned as text because it can be an ObjectId.
async def raw_documents(
    db: AsyncDatabase, table: RawTable, params: PageParams
) -> tuple[list[dict[str, Any]], int]:
    cursor = db[table].find().sort("_id").skip(params.skip).limit(params.limit)
    documents = [{**doc, "_id": str(doc["_id"])} async for doc in cursor]
    return documents, await db[table].count_documents({})
