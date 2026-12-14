"""Lògica d'autenticació; login amb usuari o password erronis -> mateix 401."""
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.auth.models import REFRESH_TOKENS
from app.auth.schemas import AccessToken, RegisterIn, TokenPair
from app.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.config import settings
from app.errors import AppError, ErrorCode
from app.users.models import USERS, User

_DUMMY_HASH = hash_password("dummy-password-for-timing")

def _invalid_credentials() -> AppError:
    """El mateix 401 per a usuari inexistent, esborrat o contrasenya incorrecta."""
    return AppError(401, ErrorCode.INVALID_CREDENTIALS, "Invalid username or password")

def _invalid_refresh() -> AppError:
    """401 per a un token de refresc revocat, caducat o desconegut."""
    return AppError(401, ErrorCode.INVALID_CREDENTIALS, "Invalid refresh token")

async def register(db: AsyncDatabase, data: RegisterIn, current_user: dict[str, Any] | None) -> dict[str, Any]:
    """Crea un usuari (rol user per defecte); només un admin pot crear-ne un d'admin."""
    if data.role == "admin" and (current_user is None or current_user["role"] != "admin"):
        raise AppError(403, ErrorCode.FORBIDDEN, "Only an admin can create admin users")
    user = User(
        username=data.username,
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
        created_at=datetime.now(UTC),
    )
    doc = user.model_dump(by_alias=True, exclude={"id"})
    try:
        result = await db[USERS].insert_one(doc)
    except DuplicateKeyError:
        raise AppError(409, ErrorCode.CONFLICT, "Username already exists") from None
    return {**doc, "_id": result.inserted_id}

async def login(db: AsyncDatabase, username: str, password: str) -> TokenPair:
    """Verifica les credencials i retorna els tokens; desa el jti del refresc per poder revocar-lo."""
    user = await db[USERS].find_one({"username": username, "deleted_at": None})
    password_ok = verify_password(password, user["password_hash"] if user else _DUMMY_HASH)
    if user is None or not password_ok:
        raise _invalid_credentials()

    user_id = str(user["_id"])
    refresh_token = create_refresh_token(user_id, user["role"])
    claims = decode_token(refresh_token, "refresh")
    await db[REFRESH_TOKENS].insert_one(
        {
            "_id": claims["jti"],
            "user_id": user["_id"],
            "expires_at": datetime.fromtimestamp(claims["exp"], UTC),
            "revoked_at": None,
        }
    )
    return TokenPair(
        access_token=create_access_token(user_id, user["role"]),
        refresh_token=refresh_token,
        expires_in=settings.access_token_ttl_minutes * 60,
        role=user["role"],
    )

async def refresh(db: AsyncDatabase, refresh_token: str) -> AccessToken:
    """Retorna un token d'accés nou si el de refresc és vàlid, no revocat i l'usuari existeix."""
    claims = decode_token(refresh_token, "refresh")
    stored = await db[REFRESH_TOKENS].find_one({"_id": claims["jti"], "revoked_at": None})
    if stored is None:
        raise _invalid_refresh()
    # Es llegeix el rol actual de la BD: si l'han canviat, el token nou ja porta el rol nou
    user = await db[USERS].find_one({"_id": ObjectId(claims["sub"]), "deleted_at": None})
    if user is None:
        raise _invalid_refresh()
    return AccessToken(
        access_token=create_access_token(claims["sub"], user["role"]),
        expires_in=settings.access_token_ttl_minutes * 60,
    )

async def logout(db: AsyncDatabase, refresh_token: str) -> None:
    """Revoca el token de refresc (marca revoked_at); 401 si no és vàlid o ja estava revocat."""
    claims = decode_token(refresh_token, "refresh")
    result = await db[REFRESH_TOKENS].update_one(
        {"_id": claims["jti"], "revoked_at": None},
        {"$set": {"revoked_at": datetime.now(UTC)}},
    )
    if result.matched_count == 0:
        raise _invalid_refresh()


async def ensure_bootstrap_admin(db: AsyncDatabase) -> bool:
    """Crea l'admin inicial (BOOTSTRAP_ADMIN_*) si encara no existeix; retorna True si l'ha creat."""
    if await db[USERS].find_one({"username": settings.bootstrap_admin_username}):
        return False
    admin = User(
        username=settings.bootstrap_admin_username,
        password_hash=hash_password(settings.bootstrap_admin_password),
        role="admin",
        created_at=datetime.now(UTC),
    )
    try:
        await db[USERS].insert_one(admin.model_dump(by_alias=True, exclude={"id"}))
    except DuplicateKeyError:
        return False  # un altre procés l'ha creat alhora: ja existeix
    return True
