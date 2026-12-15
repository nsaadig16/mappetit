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

# User of the access token, or None if the request has no token.
# A soft-deleted user stops being valid even if the token has not expired.
# user_id is added to all the logs of the request (request.state is for the middleware's line).
async def get_optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any] | None:
    if credentials is None:
        return None
    payload = decode_token(credentials.credentials, "access")
    try:
        user = await db[USERS].find_one({"_id": ObjectId(payload["sub"]), "deleted_at": None})
    except InvalidId:
        user = None
    if user is None:
        raise AppError(401, ErrorCode.INVALID_CREDENTIALS, "Invalid token", headers={"WWW-Authenticate": "Bearer"})
    request.state.user_id = str(user["_id"])
    structlog.contextvars.bind_contextvars(user_id=request.state.user_id)
    return user

# Authenticated user; 401 if the request has no token.
async def get_current_user(user: dict[str, Any] | None = Depends(get_optional_user)) -> dict[str, Any]:
    if user is None:
        raise AppError(401, ErrorCode.INVALID_CREDENTIALS, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    return user

# Authenticated user with the admin role; 403 otherwise.
async def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] != "admin":
        raise AppError(403, ErrorCode.FORBIDDEN, "Admin role required")
    return user
