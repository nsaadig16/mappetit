"""get_current_user, require_admin."""
from typing import Any

import structlog
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.asynchronous.database import AsyncDatabase

from app.auth.security import decode_token
from app.database import get_db
from app.errors import AppError, ErrorCode
from app.users.models import USERS

_bearer = HTTPBearer(auto_error=False)

async def get_optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any] | None:
    """Usuari del token d'accés, o None si la petició no porta token."""
    if credentials is None:
        return None
    payload = decode_token(credentials.credentials, "access")
    try:
        # Un usuari esborrat (soft delete) deixa de ser vàlid encara que el token no hagi caducat
        user = await db[USERS].find_one({"_id": ObjectId(payload["sub"]), "deleted_at": None})
    except InvalidId:
        user = None
    if user is None:
        raise AppError(401, ErrorCode.INVALID_CREDENTIALS, "Invalid token", headers={"WWW-Authenticate": "Bearer"})
    # user_id a tots els logs d'aquesta petició (i a la línia final del middleware via request.state)
    request.state.user_id = str(user["_id"])
    structlog.contextvars.bind_contextvars(user_id=request.state.user_id)
    return user

async def get_current_user(user: dict[str, Any] | None = Depends(get_optional_user)) -> dict[str, Any]:
    """Usuari autenticat; 401 si la petició no porta token."""
    if user is None:
        raise AppError(401, ErrorCode.INVALID_CREDENTIALS, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    return user

async def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """Usuari autenticat amb rol admin; 403 si no ho és."""
    if user["role"] != "admin":
        raise AppError(403, ErrorCode.FORBIDDEN, "Admin role required")
    return user
