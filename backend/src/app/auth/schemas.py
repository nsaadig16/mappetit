"""RegisterIn, LoginIn, TokenPair, RefreshIn."""
from pydantic import BaseModel, Field

from app.users.models import Role


# Data to create an account; only an admin can ask for the admin role.
class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)
    email: str | None = Field(default=None, max_length=254)
    role: Role = "user"


# Login credentials.
class LoginIn(BaseModel):
    username: str
    password: str

# Login response: tokens, access token expiry (in seconds) and role.
class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    role: Role

# Refresh response: a new access token.
class AccessToken(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int

# Body of /auth/refresh and /auth/logout.
class RefreshIn(BaseModel):
    refresh_token: str
