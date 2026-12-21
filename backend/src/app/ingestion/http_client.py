"""Shared httpx client: explicit timeout, retries with exponential backoff (tenacity) only for timeout/5xx/429."""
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

# Statuses considered transient (N1): they are retried. The rest of the 4xx are not.
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
# Upper bound of the wait between attempts, also when the source sends a longer Retry-After
MAX_BACKOFF_SECONDS = 30.0
USER_AGENT = "mappetit/0.1 (UdL Distributed Computing project)"


class ExternalAPIError(Exception):
    """Error when calling an external API; `retryable` says whether it is transient (timeout, 5xx, 429)."""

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
    """Guarantees a minimum interval between requests to the same source (e.g. 1 request/s to TheMealDB)."""

    def __init__(self, min_interval_seconds: float) -> None:
        self.min_interval = min_interval_seconds
        self._lock = asyncio.Lock()
        self._last = 0.0

    async def wait(self) -> None:
        """Waits until the minimum interval since the last request has passed."""
        async with self._lock:
            delay = self._last + self.min_interval - time.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
            self._last = time.monotonic()


_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    """Returns the shared httpx client (created the first time, with an explicit timeout)."""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.http_timeout_seconds),
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
        )
    return _client


async def close_client() -> None:
    """Closes the shared client when the application stops."""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def _parse_retry_after(value: str | None) -> float | None:
    """Turns the Retry-After header (seconds or HTTP date) into seconds to wait."""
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
    """Only transient errors are retried."""
    return isinstance(exc, ExternalAPIError) and exc.retryable


_exponential = wait_exponential_jitter(initial=1, max=MAX_BACKOFF_SECONDS, jitter=1)


def _wait(state: RetryCallState) -> float:
    """Exponential backoff with jitter; if the source sends Retry-After (429), it is honoured (with a maximum)."""
    exc = state.outcome.exception() if state.outcome else None
    backoff = _exponential(state)
    if isinstance(exc, ExternalAPIError) and exc.retry_after is not None:
        return min(max(exc.retry_after, backoff), MAX_BACKOFF_SECONDS)
    return backoff


def _log_retry(state: RetryCallState) -> None:
    """Logs each retry (without headers: the REST Countries key travels in them)."""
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
    """Makes a single GET request and classifies it: JSON if 2xx, ExternalAPIError otherwise."""
    if rate_limiter is not None:
        await rate_limiter.wait()

    try:
        response = await get_client().get(url, params=params, headers=headers)
    except httpx.TimeoutException as exc:
        raise ExternalAPIError(source, f"timeout: {type(exc).__name__}", retryable=True) from exc
    except httpx.TransportError as exc:
        # Connection refused, DNS, network cut (make cut-internet)...: transient
        raise ExternalAPIError(source, f"network error: {type(exc).__name__}", retryable=True) from exc

    status = response.status_code
    if status in RETRYABLE_STATUS:
        # The body of a 429/5xx may be HTML (Cloudflare on REST Countries): it is not read as JSON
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
    """GET to an external API with timeout, retries (timeout/network/5xx/429) and optional rate limit."""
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
