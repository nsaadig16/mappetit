"""Cache Redis del càlcul de /analytics/similarity (millora del load test, N2).

Per a cada combinació de paràmetres es desa el resultat del càlcul (`data`, filtres aplicats i
`missing`). El bloc `quality` no es desa: es recalcula a cada petició perquè `degraded` i l'edat de
les dades siguin sempre actuals.

Invalidació per generació: cada ETL que acaba (i cada arrencada de l'API) incrementa un comptador a
Redis que forma part de la clau, de manera que les entrades antigues deixen de servir-se i caduquen
soles pel TTL. Un càlcul que comença abans d'una invalidació es desa amb la generació antiga i ja no
es llegeix mai.

Si Redis no respon, es calcula com abans i durant `REDIS_COOLDOWN_SECONDS` ni s'hi torna a provar:
la cache mai pot fer fallar ni alentir l'API.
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
    """Client de Redis compartit; `None` si la cache està desactivada o Redis ha fallat fa poc (i no és `force`)."""
    global _redis
    if settings.analytics_cache_ttl_seconds <= 0 or (not force and time.monotonic() < _down_until):
        return None
    if _redis is None:
        _redis = Redis.from_url(
            settings.redis_url, decode_responses=True, socket_connect_timeout=0.5, socket_timeout=0.5
        )
    return _redis


def _mark_down(exc: Exception) -> None:
    """Deixa d'usar Redis durant un temps després d'un error."""
    global _down_until
    _down_until = time.monotonic() + REDIS_COOLDOWN_SECONDS
    logger.warning("analytics_cache_unavailable", error=f"{type(exc).__name__}: {exc}")


def _key(gen: str, params: dict[str, Any]) -> str:
    """Clau d'una combinació de paràmetres dins d'una generació."""
    digest = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:32]
    return f"analytics:similarity:{gen}:{digest}"


async def get_similarity(params: dict[str, Any]) -> tuple[str | None, dict[str, Any] | None]:
    """Retorna `(generació, resultat desat o None)`; `(None, None)` si la cache no està disponible."""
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
    """Desa el resultat amb la generació llegida abans de calcular-lo (res si la cache no està disponible)."""
    redis = _client()
    if redis is None or gen is None:
        return
    try:
        await redis.set(_key(gen, params), json.dumps(value), ex=settings.analytics_cache_ttl_seconds)
    except RedisError as exc:
        _mark_down(exc)


async def invalidate() -> None:
    """Invalida tots els resultats desats (en acabar un ETL o en arrencar l'API).

    Ho prova encara que Redis hagi fallat fa poc: és poc freqüent i, si es perdés, les dades noves no
    es veurien fins que caduqués el TTL.
    """
    redis = _client(force=True)
    if redis is None:
        return
    try:
        await redis.incr(GEN_KEY)
    except RedisError as exc:
        _mark_down(exc)


async def close() -> None:
    """Tanca el client de Redis en aturar l'API."""
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None
