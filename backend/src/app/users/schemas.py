"""UserOut, UserUpdate (partial), RoleUpdate."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.users.models import Role


class UserOut(BaseModel):
    id: str
    username: str
    email: str | None = None
    role: Role
    created_at: datetime

    @classmethod
    def from_doc(cls, doc: dict[str, Any]) -> "UserOut":
        return cls(**{**doc, "id": str(doc["_id"])})

class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str | None = Field(default=None, max_length=254)
    password: str = Field(default="", min_length=8, max_length=128)

class RoleUpdate(BaseModel):
    role: Role
