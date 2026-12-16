"""users collection (_id, username, email, password_hash, role, created_at, deleted_at)."""
from datetime import datetime
from typing import Literal

from pydantic import Field
from pymongo import ASCENDING, IndexModel

from app.ingestion.models import Document

USERS = "users"
Role = Literal["user", "admin"]

class User(Document):
    id: str | None = Field(default=None, alias="_id")
    username: str
    email: str | None = None
    password_hash: str
    role: Role = "user"
    created_at: datetime
    # Soft delete
    deleted_at: datetime | None = None

INDEXES: dict[str, list[IndexModel]] = {
    USERS: [IndexModel([("username", ASCENDING)], unique=True)],
}
