"""RegisterIn, LoginIn, TokenPair, RefreshIn."""
from pydantic import BaseModel, Field

from app.users.models import Role


class RegisterIn(BaseModel):
    """Dades per crear un compte; el rol admin només el pot demanar un admin."""
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)
    email: str | None = Field(default=None, max_length=254)
    role: Role = "user"


class LoginIn(BaseModel):
    """Credencials de login."""
    username: str
    password: str

class TokenPair(BaseModel):
    """Resposta del login: tokens, caducitat de l'accés (en segons) i rol."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    role: Role

class AccessToken(BaseModel):
    """Resposta del refresh: un token d'accés nou."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int

class RefreshIn(BaseModel):
    """Cos de /auth/refresh i /auth/logout."""
    refresh_token: str
