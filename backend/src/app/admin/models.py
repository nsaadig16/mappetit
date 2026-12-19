"""request_log collection: one document per request, the base of the usage statistics."""
from datetime import datetime

from pydantic import BaseModel
from pymongo import ASCENDING, IndexModel

REQUEST_LOG = "request_log"
RETENTION_DAYS = 30


class RequestLog(BaseModel):
    method: str
    # Route template (/users/{user_id}), so that the statistics group by endpoint
    path: str
    status: int
    user_id: str | None = None
    duration_ms: float
    at: datetime


# TTL index: MongoDB deletes the old entries by itself
INDEXES: dict[str, list[IndexModel]] = {
    REQUEST_LOG: [IndexModel([("at", ASCENDING)], expireAfterSeconds=RETENTION_DAYS * 24 * 3600)],
}
