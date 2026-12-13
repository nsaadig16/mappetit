"""Col·lecció refresh_tokens (jti, user_id, expires_at, revoked_at)."""
from pymongo import ASCENDING, IndexModel

REFRESH_TOKENS = "refresh_tokens"
INDEXES: dict[str, list[IndexModel]] = {
    REFRESH_TOKENS: [IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0)],
}
