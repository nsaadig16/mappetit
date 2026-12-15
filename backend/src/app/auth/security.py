"""argon2 hash/verify, creation and validation of JWTs (access + refresh with jti)."""
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt
from pwdlib import PasswordHash

from app.config import settings
from app.errors import AppError, ErrorCode

TokenType = Literal["access", "refresh"]
_password_hash = PasswordHash.recommended()

def hash_password(password: str) -> str:
    return _password_hash.hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    return _password_hash.verify(password, password_hash)

def _create_token(user_id: str, role: str, token_type: TokenType, ttl: timedelta) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "role": role,
        "type": token_type,
        "iat": now,
        "exp": now + ttl,
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: str, role: str) -> str:
    return _create_token(user_id, role, "access", timedelta(minutes=settings.access_token_ttl_minutes))

def create_refresh_token(user_id: str, role: str) -> str:
    return _create_token(user_id, role, "refresh", timedelta(days=settings.refresh_token_ttl_days))

def decode_token(token: str, expected_type: TokenType) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "type", "exp", "jti"]},
        )
    except jwt.ExpiredSignatureError:
        raise _unauthorized(ErrorCode.TOKEN_EXPIRED, "Token has expired") from None
    except jwt.InvalidTokenError:
        raise _unauthorized(ErrorCode.INVALID_CREDENTIALS, "Invalid token") from None
    if payload["type"] != expected_type:
        raise _unauthorized(ErrorCode.INVALID_CREDENTIALS, "Invalid token")
    return payload

def _unauthorized(code: ErrorCode, message: str) -> AppError:
    return AppError(401, code, message, headers={"WWW-Authenticate": "Bearer"})
