"""POST /auth/register, /auth/login, /auth/refresh, /auth/logout."""
from typing import Any

from fastapi import APIRouter, Depends, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.auth import service
from app.auth.dependencies import get_optional_user
from app.auth.schemas import AccessToken, LoginIn, RefreshIn, RegisterIn, TokenPair
from app.database import get_db
from app.users.schemas import UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post(
    "/register", status_code=status.HTTP_201_CREATED, response_model=UserOut,
    description="Creates an account (role user by default; creating an admin needs an admin token). 409 if the username already exists.",
)
async def register(
    data: RegisterIn,
    db: AsyncDatabase = Depends(get_db),
    current_user: dict[str, Any] | None = Depends(get_optional_user),
) -> UserOut:
    return UserOut.from_doc(await service.register(db, data, current_user))

@router.post(
    "/login", response_model=TokenPair,
    description="Returns the access token, the refresh token, the expiry and the role. Same 401 for a wrong username or password.",
)
async def login(data: LoginIn, db: AsyncDatabase = Depends(get_db)) -> TokenPair:
    return await service.login(db, data.username, data.password)

@router.post(
    "/refresh", response_model=AccessToken,
    description="Exchanges a valid refresh token for a new access token.",
)
async def refresh(data: RefreshIn, db: AsyncDatabase = Depends(get_db)) -> AccessToken:
    return await service.refresh(db, data.refresh_token)

@router.post(
    "/logout", status_code=status.HTTP_204_NO_CONTENT,
    description="Revokes the refresh token: it can no longer be used to get access tokens.",
)
async def logout(data: RefreshIn, db: AsyncDatabase = Depends(get_db)) -> Response:
    await service.logout(db, data.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
