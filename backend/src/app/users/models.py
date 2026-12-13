"""Col·lecció users (_id, username, email, password_hash, role, created_at, deleted_at)."""
from datetime import datetime
from typing import Literal

from pydantic import Field
from pymongo import ASCENDING, IndexModel

from app.ingestion.models import Document

USERS = "users"

Role = Literal["user", "admin"]


class User(Document):
    """Usuari tal com es desa a MongoDB; inclou el hash, així que mai es retorna a l'API."""

    id: str | None = Field(default=None, alias="_id")
    username: str
    email: str | None = None
    password_hash: str
    role: Role = "user"
    created_at: datetime
    # Soft delete: si té data, l'usuari no pot fer login ni surt als llistats
    deleted_at: datetime | None = None


INDEXES: dict[str, list[IndexModel]] = {
    # Únic també per als esborrats: un nom d'usuari no es pot reutilitzar
    USERS: [IndexModel([("username", ASCENDING)], unique=True)],
}
