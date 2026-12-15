"""CRUD, soft delete, owner-or-admin check."""
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.auth.models import REFRESH_TOKENS
from app.auth.security import hash_password
from app.errors import AppError, ErrorCode
from app.pagination import PageParams
from app.users.models import USERS, Role
from app.users.schemas import UserUpdate


# Returns an active user; 403 if it is neither your own nor you are an admin, 404 if not found.
# The 403 goes before the DB query: a normal user cannot find out which ids exist.
async def get_user(db: AsyncDatabase, user_id: str, current_user: dict[str, Any]) -> dict[str, Any]:
    if current_user["role"] != "admin" and str(current_user["_id"]) != user_id:
        raise AppError(403, ErrorCode.FORBIDDEN, "You can only access your own account")
    user = None
    if ObjectId.is_valid(user_id):
        user = await db[USERS].find_one({"_id": ObjectId(user_id), "deleted_at": None})
    if user is None:
        raise AppError(404, ErrorCode.NOT_FOUND, "User not found")
    return user

# Returns a page of active users (optionally of a single role) and the total.
# Fixed order by _id: without it, a user could appear on two pages.
async def list_users(
    db: AsyncDatabase, params: PageParams, role: Role | None
) -> tuple[list[dict[str, Any]], int]:
    query: dict[str, Any] = {"deleted_at": None}
    if role:
        query["role"] = role
    cursor = db[USERS].find(query).sort("_id").skip(params.skip).limit(params.limit)
    return await cursor.to_list(), await db[USERS].count_documents(query)

# Updates only the fields sent; changing the password closes the open sessions.
async def update_user(
    db: AsyncDatabase, user_id: str, data: UserUpdate, current_user: dict[str, Any]
) -> dict[str, Any]:
    user = await get_user(db, user_id, current_user)
    changes = data.model_dump(exclude_unset=True)
    if "password" in changes:
        changes["password_hash"] = hash_password(changes.pop("password"))
    if not changes:
        return user
    updated = await _set_fields(db, user, changes)
    if "password_hash" in changes:
        await db[REFRESH_TOKENS].update_many(
            {"user_id": user["_id"], "revoked_at": None},
            {"$set": {"revoked_at": datetime.now(UTC)}},
        )
    return updated

# Changes the role of a user; 409 if the system would be left without admins.
async def change_role(
    db: AsyncDatabase, user_id: str, role: Role, current_user: dict[str, Any]
) -> dict[str, Any]:
    user = await get_user(db, user_id, current_user)
    if role != "admin":
        await _ensure_not_last_admin(db, user)
    return await _set_fields(db, user, {"role": role})

# Soft delete: sets deleted_at; 409 if it is the last admin.
async def delete_user(db: AsyncDatabase, user_id: str, current_user: dict[str, Any]) -> None:
    user = await get_user(db, user_id, current_user)
    await _ensure_not_last_admin(db, user)
    await _set_fields(db, user, {"deleted_at": datetime.now(UTC)})

# Applies the changes and returns the updated document; 404 if it was deleted meanwhile.
async def _set_fields(
    db: AsyncDatabase, user: dict[str, Any], changes: dict[str, Any]
) -> dict[str, Any]:
    updated = await db[USERS].find_one_and_update(
        {"_id": user["_id"], "deleted_at": None},
        {"$set": changes},
        return_document=ReturnDocument.AFTER,
    )
    if updated is None:
        raise AppError(404, ErrorCode.NOT_FOUND, "User not found")
    return updated

# 409 if the user is the only active admin: without admins nobody could create another one.
# shortcut: two simultaneous admin removals could both pass, use a transaction if that matters.
async def _ensure_not_last_admin(db: AsyncDatabase, user: dict[str, Any]) -> None:
    if user["role"] == "admin" and (
        await db[USERS].count_documents({"role": "admin", "deleted_at": None}) <= 1
    ):
        raise AppError(409, ErrorCode.CONFLICT, "Cannot remove the last admin")
