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

@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserOut)
async def register(
    data: RegisterIn,
    db: AsyncDatabase = Depends(get_db),
    current_user: dict[str, Any] | None = Depends(get_optional_user),
) -> UserOut:
    """Crea un compte (rol user per defecte; per crear un admin cal un token d'admin). 409 si el nom ja existeix."""
    return UserOut.from_doc(await service.register(db, data, current_user))

@router.post("/login", response_model=TokenPair)
async def login(data: LoginIn, db: AsyncDatabase = Depends(get_db)) -> TokenPair:
    """Retorna el token d'accés, el de refresc, la caducitat i el rol. Mateix 401 per usuari o contrasenya erronis."""
    return await service.login(db, data.username, data.password)

@router.post("/refresh", response_model=AccessToken)
async def refresh(data: RefreshIn, db: AsyncDatabase = Depends(get_db)) -> AccessToken:
    """Canvia un token de refresc vàlid per un token d'accés nou."""
    return await service.refresh(db, data.refresh_token)

@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshIn, db: AsyncDatabase = Depends(get_db)) -> Response:
    """Revoca el token de refresc: deixa de servir per obtenir tokens d'accés."""
    await service.logout(db, data.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
