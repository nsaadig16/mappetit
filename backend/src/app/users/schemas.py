"""UserOut, UserUpdate (parcial), RoleUpdate."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.users.models import Role


class UserOut(BaseModel):
    """Usuari tal com es retorna a l'API (mai amb el hash de la contrasenya)."""
    id: str
    username: str
    email: str | None = None
    role: Role
    created_at: datetime

    @classmethod
    def from_doc(cls, doc: dict[str, Any]) -> "UserOut":
        """Construeix la resposta a partir d'un document de MongoDB (_id és un ObjectId)."""
        return cls(**{**doc, "id": str(doc["_id"])})
