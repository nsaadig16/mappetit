"""Client httpx compartit: timeout explícit, reintents amb backoff exponencial (tenacity) només per timeout/5xx/429."""
import asyncio
import time
from collections.abc import Mapping
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
import structlog
from tenacity import (
    AsyncRetrying,
    RetryCallState,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.config import settings

logger = structlog.get_logger(__name__)

# Status que es consideren transitoris (N1): es reintenten. La resta de 4xx no.
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
# Límit superior d'espera entre intents, també quan la font envia un Retry-After més llarg
MAX_BACKOFF_SECONDS = 30.0
USER_AGENT = "mappetit/0.1 (UdL Distributed Computing project)"


class ExternalAPIError(Exception):
    """Error en cridar una API externa; `retryable` indica si és transitori (timeout, 5xx, 429)."""

    def __init__(
        self,
        source: str,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.source = source
        self.status_code = status_code
        self.retryable = retryable
        self.retry_after = retry_after

    def __str__(self) -> str:
        status = f" (HTTP {self.status_code})" if self.status_code else ""
        return f"{self.source}: {super().__str__()}{status}"


class RateLimiter:
    """Garanteix un interval mínim entre peticions a una mateixa font (p. ex. 1 petició/s a TheMealDB)."""

    def __init__(self, min_interval_seconds: float) -> None:
        self.min_interval = min_interval_seconds
        self._lock = asyncio.Lock()
        self._last = 0.0

    async def wait(self) -> None:
        """Espera fins que hagi passat l'interval mínim des de l'última petició."""
        async with self._lock:
            delay = self._last + self.min_interval - time.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
            self._last = time.monotonic()


_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    """Retorna el client httpx compartit (es crea la primera vegada, amb timeout explícit)."""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.http_timeout_seconds),
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
        )
    return _client


async def close_client() -> None:
    """Tanca el client compartit en aturar l'aplicació."""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def _parse_retry_after(value: str | None) -> float | None:
    """Converteix la capçalera Retry-After (segons o data HTTP) en segons d'espera."""
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
    except (TypeError, ValueError):
        return None


def _is_retryable(exc: BaseException) -> bool:
    """Només es reintenten els errors transitoris."""
    return isinstance(exc, ExternalAPIError) and exc.retryable


_exponential = wait_exponential_jitter(initial=1, max=MAX_BACKOFF_SECONDS, jitter=1)


def _wait(state: RetryCallState) -> float:
    """Backoff exponencial amb jitter; si la font envia Retry-After (429), es respecta (amb un màxim)."""
    exc = state.outcome.exception() if state.outcome else None
    backoff = _exponential(state)
    if isinstance(exc, ExternalAPIError) and exc.retry_after is not None:
        return min(max(exc.retry_after, backoff), MAX_BACKOFF_SECONDS)
    return backoff


def _log_retry(state: RetryCallState) -> None:
    """Registra cada reintent (sense capçaleres: la clau de REST Countries hi viatja)."""
    exc = state.outcome.exception() if state.outcome else None
    logger.warning(
        "http_retry",
        source=getattr(exc, "source", None),
        status_code=getattr(exc, "status_code", None),
        attempt=state.attempt_number,
        wait_seconds=round(state.next_action.sleep, 2) if state.next_action else None,
        error=str(exc),
    )


async def _request_once(
    source: str,
    url: str,
    params: Mapping[str, Any] | None,
    headers: Mapping[str, str] | None,
    rate_limiter: RateLimiter | None,
) -> Any:
    """Fa una sola petició GET i la classifica: JSON si és 2xx, ExternalAPIError si no."""
    if rate_limiter is not None:
        await rate_limiter.wait()

    try:
        response = await get_client().get(url, params=params, headers=headers)
    except httpx.TimeoutException as exc:
        raise ExternalAPIError(source, f"timeout: {type(exc).__name__}", retryable=True) from exc
    except httpx.TransportError as exc:
        # Connexió refusada, DNS, xarxa tallada (make cut-internet)...: transitori
        raise ExternalAPIError(source, f"network error: {type(exc).__name__}", retryable=True) from exc

    status = response.status_code
    if status in RETRYABLE_STATUS:
        # El cos d'un 429/5xx pot ser HTML (Cloudflare a REST Countries): no es llegeix com a JSON
        raise ExternalAPIError(
            source,
            "transient error",
            status_code=status,
            retryable=True,
            retry_after=_parse_retry_after(response.headers.get("Retry-After")),
        )
    if status >= 400:
        raise ExternalAPIError(source, "client error", status_code=status, retryable=False)

    try:
        return response.json()
    except ValueError as exc:
        raise ExternalAPIError(source, "response is not valid JSON", status_code=status) from exc


async def get_json(
    source: str,
    url: str,
    *,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    rate_limiter: RateLimiter | None = None,
    max_attempts: int | None = None,
) -> Any:
    """GET a una API externa amb timeout, reintents (timeout/xarxa/5xx/429) i límit de peticions opcional."""
    retrying = AsyncRetrying(
        retry=retry_if_exception(_is_retryable),
        stop=stop_after_attempt(max_attempts or settings.http_max_retries),
        wait=_wait,
        before_sleep=_log_retry,
        reraise=True,
    )
    async for attempt in retrying:
        with attempt:
            return await _request_once(source, url, params, headers, rate_limiter)
