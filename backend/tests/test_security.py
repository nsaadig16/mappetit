"""auth/security.py: hash de contrasenyes i validació de tokens JWT."""
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.config import settings
from app.errors import AppError


def test_password_hash_and_verify():
    hashed = hash_password("secret-123")
    assert hashed != "secret-123"
    assert verify_password("secret-123", hashed)
    assert not verify_password("wrong", hashed)

def test_access_token_roundtrip():
    payload = decode_token(create_access_token("u1", "admin"), "access")
    assert payload["sub"] == "u1"
    assert payload["role"] == "admin"
    assert payload["jti"] != decode_token(create_access_token("u1", "admin"), "access")["jti"]

def test_refresh_token_is_not_an_access_token():
    with pytest.raises(AppError) as exc:
        decode_token(create_refresh_token("u1", "user"), "access")
    assert exc.value.code == "INVALID_CREDENTIALS"

def test_expired_token():
    past = datetime.now(UTC) - timedelta(minutes=1)
    token = jwt.encode(
        {"sub": "u1", "type": "access", "exp": past, "jti": "x"},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(AppError) as exc:
        decode_token(token, "access")
    assert exc.value.code == "TOKEN_EXPIRED"

def test_token_signed_with_another_secret():
    token = jwt.encode(
        {"sub": "u1", "type": "access", "exp": datetime.now(UTC) + timedelta(minutes=5), "jti": "x"},
        "x" * 64,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(AppError) as exc:
        decode_token(token, "access")
    assert exc.value.code == "INVALID_CREDENTIALS"
