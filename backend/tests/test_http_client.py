"""Shared HTTP client (N1): timeout, retries with backoff for timeout/5xx/429 and no retry for the other 4xx."""
import httpx
import pytest
import respx

from app.ingestion import http_client
from app.ingestion.http_client import ExternalAPIError, get_json

URL = "https://api.example.test/items"


@pytest.fixture(autouse=True)
def no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """No real waits between retries so that the tests run fast."""
    monkeypatch.setattr(http_client, "_wait", lambda state: 0)


@respx.mock
async def test_returns_json_on_success() -> None:
    """A 200 returns the decoded JSON."""
    respx.get(URL).respond(200, json={"meals": [{"idMeal": "1"}]})
    assert await get_json("mealdb", URL) == {"meals": [{"idMeal": "1"}]}


@respx.mock
async def test_retries_5xx_then_succeeds() -> None:
    """A transient 503 is retried and, if it then succeeds, the response is returned."""
    route = respx.get(URL)
    route.side_effect = [httpx.Response(503), httpx.Response(200, json={"ok": True})]
    assert await get_json("mealdb", URL) == {"ok": True}
    assert route.call_count == 2


@respx.mock
async def test_retries_timeout() -> None:
    """A timeout counts as a transient error."""
    route = respx.get(URL)
    route.side_effect = [httpx.ReadTimeout("slow"), httpx.Response(200, json=[])]
    assert await get_json("countries", URL) == []
    assert route.call_count == 2


@respx.mock
async def test_429_html_body_is_not_parsed() -> None:
    """Cloudflare's 429 carries HTML: it is not read as JSON and it is retried."""
    route = respx.get(URL)
    route.side_effect = [
        httpx.Response(429, html="<html>rate limited</html>", headers={"Retry-After": "1"}),
        httpx.Response(200, json={"ok": True}),
    ]
    assert await get_json("countries", URL) == {"ok": True}
    assert route.call_count == 2


@pytest.mark.parametrize("status", [400, 401, 403, 404])
@respx.mock
async def test_client_errors_are_not_retried(status: int) -> None:
    """The other 4xx are not retried: a single call is made."""
    route = respx.get(URL).respond(status)
    with pytest.raises(ExternalAPIError) as exc_info:
        await get_json("countries", URL)
    assert route.call_count == 1
    assert exc_info.value.status_code == status
    assert not exc_info.value.retryable


@respx.mock
async def test_gives_up_after_max_attempts() -> None:
    """If the source stays down, it stops at the maximum attempts and the error is propagated."""
    route = respx.get(URL).respond(500)
    with pytest.raises(ExternalAPIError) as exc_info:
        await get_json("mealdb", URL, max_attempts=3)
    assert route.call_count == 3
    assert exc_info.value.retryable


@respx.mock
async def test_network_error_is_retryable() -> None:
    """Without network (make cut-internet) the error is transient and the message does not include the URL."""
    respx.get(URL).mock(side_effect=httpx.ConnectError("no route"))
    with pytest.raises(ExternalAPIError) as exc_info:
        await get_json("countries", URL, max_attempts=2)
    assert exc_info.value.retryable
    assert URL not in str(exc_info.value)


def test_parse_retry_after() -> None:
    """Retry-After in seconds or empty."""
    assert http_client._parse_retry_after("5") == 5.0
    assert http_client._parse_retry_after(None) is None
    assert http_client._parse_retry_after("not-a-date") is None
