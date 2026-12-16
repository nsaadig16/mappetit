"""GET/PUT/DELETE /users/{id}, GET /users (paginated, role filter), PUT /users/{id}/role."""
from typing import Any

from fastapi import APIRouter, Depends, status
from pymongo.asynchronous.database import AsyncDatabase

from app.auth.dependencies import get_current_user, require_admin
from app.database import get_db
from app.pagination import Page, PageParams
from app.users import service
from app.users.models import Role
from app.users.schemas import RoleUpdate, UserOut, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])

@router.get(
    "", dependencies=[Depends(require_admin)],
    description="Paginated list of active users, can be filtered by role. Admin only.",
)
async def list_users(
    role: Role | None = None,
    params: PageParams = Depends(),
    db: AsyncDatabase = Depends(get_db),
) -> Page[UserOut]:
    users, total = await service.list_users(db, params, role)
    return Page[UserOut].build([UserOut.from_doc(u) for u in users], total, params)

@router.get(
    "/{user_id}",
    description="Profile of a user: your own, or anyone's if you are an admin.",
)
async def get_user(
    user_id: str,
    db: AsyncDatabase = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> UserOut:
    return UserOut.from_doc(await service.get_user(db, user_id, current_user))

@router.put(
    "/{user_id}",
    description="Changes the email or the password (only the fields sent): your own, or anyone's if you are an admin.",
)
async def update_user(
    user_id: str,
    data: UserUpdate,
    db: AsyncDatabase = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> UserOut:
    return UserOut.from_doc(await service.update_user(db, user_id, data, current_user))

@router.delete(
    "/{user_id}", status_code=status.HTTP_204_NO_CONTENT,
    description="Soft-deletes your own account, or anyone's if you are an admin. 409 if it is the last admin.",
)
async def delete_user(
    user_id: str,
    db: AsyncDatabase = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> None:
    await service.delete_user(db, user_id, current_user)

@router.put(
    "/{user_id}/role",
    description="Changes the role of a user. Admin only; 409 if the system would be left without admins.",
)
async def change_role(
    user_id: str,
    data: RoleUpdate,
    db: AsyncDatabase = Depends(get_db),
    admin: dict[str, Any] = Depends(require_admin),
) -> UserOut:
    return UserOut.from_doc(await service.change_role(db, user_id, data.role, admin))
