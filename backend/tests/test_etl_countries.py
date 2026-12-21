"""REST Countries ETL with the API mocked (respx): transformation, pagination, idempotency and 4xx errors."""
import httpx
import pytest
import respx

from app.config import settings
from app.database import db
from app.ingestion import http_client
from app.ingestion.models import COUNTRIES
from app.ingestion.sources.restcountries import CountriesETL

URL = f"{settings.countries_base_url.rstrip('/')}/countries/v5"


def country(code: str, name: str, **extra) -> dict:
    """Country with the nested v5 shape."""
    return {
        "codes": {"alpha_3": code},
        "names": {"common": name, "official": f"Republic of {name}"},
        "region": "Europe",
        "subregion": "Southern Europe",
        "population": 1000,
        "area": {"kilometers": 500.5, "miles": 193.2},
        "landlocked": False,
        "borders": ["fra", "AND"],
        "demonyms": {"eng": {"m": "Spanish", "f": "Spanish"}},
        "capitals": [{"name": "Madrid", "attributes": {"primary": True}}],
        **extra,
    }


def page(objects: list[dict], *, more: bool) -> dict:
    """Envelope of the v5 paginated response."""
    return {"data": {"objects": objects, "meta": {"total": 3, "count": len(objects), "more": more}}}


@pytest.fixture(autouse=True)
def no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """No waits between retries or between pages."""
    monkeypatch.setattr(http_client, "_wait", lambda state: 0)
    monkeypatch.setattr(http_client.RateLimiter, "wait", _no_wait)


async def _no_wait(self) -> None:
    return None


# --- No DB ------------------------------------------------------------------------------------


def test_transform_maps_v5_fields() -> None:
    """Maps codes.alpha_3, area.kilometers, demonyms.eng.m and the primary capital."""
    doc = CountriesETL().transform(country("esp", "Spain"))
    assert doc.cca3 == "ESP"
    assert doc.area == 500.5
    assert doc.demonym == "Spanish"
    assert doc.capital == "Madrid"
    assert doc.borders == ["AND", "FRA"]


def test_transform_accepts_flat_dotted_keys() -> None:
    """If response_fields returns flattened keys ("codes.alpha_3"), it also works."""
    raw = {"codes.alpha_3": "PRT", "names.common": "Portugal", "area.kilometers": 92090}
    doc = CountriesETL().transform(raw)
    assert (doc.cca3, doc.name_common, doc.area) == ("PRT", "Portugal", 92090)


def test_describe_identifies_skipped_country() -> None:
    """Dropped countries appear in the log with whatever name and code they have."""
    etl = CountriesETL()
    assert etl.describe({"names": {"common": "Somewhere"}, "codes": {"alpha_2": "XS"}}) == "Somewhere / XS"
    assert etl.describe({}) is None


def test_transform_rejects_country_without_code() -> None:
    """A country without an alpha-3 code is invalid (BaseETL counts it as `skipped`)."""
    with pytest.raises(ValueError):
        CountriesETL().transform({"names": {"common": "Nowhere"}})


@respx.mock
async def test_extract_follows_pagination_with_bearer_key() -> None:
    """Requests pages until `more` is false and sends the key in the header, not in the URL."""
    route = respx.get(URL)
    route.side_effect = [
        httpx.Response(200, json=page([country("ESP", "Spain"), country("FRA", "France")], more=True)),
        httpx.Response(200, json=page([country("AND", "Andorra")], more=False)),
    ]
    batches = [batch async for batch in CountriesETL().extract()]

    assert [len(b) for b in batches] == [2, 1]
    first, second = (call.request for call in route.calls)
    assert first.url.params["offset"] == "0" and second.url.params["offset"] == "2"
    assert first.headers["Authorization"] == f"Bearer {settings.countries_api_key}"
    assert "api-key" not in str(first.url)


# --- With DB (conftest.py fixtures) -----------------------------------------------------------


@respx.mock
def test_run_is_idempotent(client) -> None:
    """Two consecutive runs create no duplicates; the second one rewrites nothing."""
    respx.get(URL).respond(200, json=page([country("ESP", "Spain"), country("FRA", "France")], more=False))

    first = client.portal.call(CountriesETL().run, "manual")
    second = client.portal.call(CountriesETL().run, "manual")

    assert (first.status, first.fetched, first.stored) == ("success", 2, 2)
    assert (second.status, second.fetched, second.stored) == ("success", 2, 0)
    assert client.portal.call(db[COUNTRIES].count_documents, {}) == 2


@respx.mock
def test_invalid_key_fails_without_retry_and_api_stays_up(client) -> None:
    """A 401 (invalid key) is not retried, the run ends `failed` and the API keeps responding."""
    route = respx.get(URL).respond(401, json={"error": "invalid key"})

    run = client.portal.call(CountriesETL().run, "manual")

    assert run.status == "failed"
    assert "401" in run.error
    assert route.call_count == 1
    assert client.get("/health").status_code == 200
