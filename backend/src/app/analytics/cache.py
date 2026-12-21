"""Redis cache of the /analytics/similarity computation (load test improvement, N2).

For each combination of parameters the result of the computation is stored (`data`, applied filters and
`missing`). The `quality` block is not stored: it is recomputed on each request so that `degraded` and the
age of the data are always current.

Invalidation by generation: each ETL that finishes (and each API startup) increments a counter in
Redis that is part of the key, so the old entries stop being served and expire on their own
through the TTL. A computation that starts before an invalidation is stored with the old generation and is
never read.

If Redis does not respond, the result is computed as before and it is not retried for `REDIS_COOLDOWN_SECONDS`:
the cache can never make the API fail or slow it down.
"""
import hashlib
import json
import time
from typing import Any

import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import settings

logger = structlog.get_logger(__name__)

GEN_KEY = "analytics:similarity:gen"
REDIS_COOLDOWN_SECONDS = 30.0

_redis: Redis | None = None
_down_until = 0.0


def _client(force: bool = False) -> Redis | None:
    """Shared Redis client; `None` if the cache is disabled or Redis failed recently (and it is not `force`)."""
    global _redis
    if settings.analytics_cache_ttl_seconds <= 0 or (not force and time.monotonic() < _down_until):
        return None
    if _redis is None:
        _redis = Redis.from_url(
            settings.redis_url, decode_responses=True, socket_connect_timeout=0.5, socket_timeout=0.5
        )
    return _redis


def _mark_down(exc: Exception) -> None:
    """Stops using Redis for a while after an error."""
    global _down_until
    _down_until = time.monotonic() + REDIS_COOLDOWN_SECONDS
    logger.warning("analytics_cache_unavailable", error=f"{type(exc).__name__}: {exc}")


def _key(gen: str, params: dict[str, Any]) -> str:
    """Key of a combination of parameters within a generation."""
    digest = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:32]
    return f"analytics:similarity:{gen}:{digest}"


async def get_similarity(params: dict[str, Any]) -> tuple[str | None, dict[str, Any] | None]:
    """Returns `(generation, stored result or None)`; `(None, None)` if the cache is not available."""
    redis = _client()
    if redis is None:
        return None, None
    try:
        gen = await redis.get(GEN_KEY) or "0"
        raw = await redis.get(_key(gen, params))
    except RedisError as exc:
        _mark_down(exc)
        return None, None
    return gen, (json.loads(raw) if raw is not None else None)


async def set_similarity(gen: str | None, params: dict[str, Any], value: dict[str, Any]) -> None:
    """Stores the result with the generation read before computing it (nothing if the cache is not available)."""
    redis = _client()
    if redis is None or gen is None:
        return
    try:
        await redis.set(_key(gen, params), json.dumps(value), ex=settings.analytics_cache_ttl_seconds)
    except RedisError as exc:
        _mark_down(exc)


async def invalidate() -> None:
    """Invalidates all the stored results (when an ETL finishes or the API starts).

    It is tried even if Redis failed recently: it is infrequent and, if it were lost, the new data would
    not be seen until the TTL expired.
    """
    redis = _client(force=True)
    if redis is None:
        return
    try:
        await redis.incr(GEN_KEY)
    except RedisError as exc:
        _mark_down(exc)


async def close() -> None:
    """Closes the Redis client when the API stops."""
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None
