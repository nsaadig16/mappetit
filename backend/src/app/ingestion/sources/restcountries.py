"""REST Countries v5 ETL: one paginated call (limit=100) with response_fields, upsert by cca3 + content_hash."""
from collections.abc import AsyncIterator
from typing import Any, ClassVar

from pymongo.asynchronous.database import AsyncDatabase

from app.analytics import cache as analytics_cache
from app.config import settings
from app.ingestion.base import BaseETL, utcnow
from app.ingestion.http_client import RateLimiter, get_json
from app.ingestion.mapping import rebuild_area_map
from app.ingestion.models import COUNTRIES, Country, EtlSource

PAGE_SIZE = 100  # Maximum of the free plan (above it returns 403)
MAX_PAGES = 5  # Safety: there are ~250 countries (3 pages); never more than 5 requests per run
# Only the fields we use (the assignment asks to store only the relevant part)
RESPONSE_FIELDS = (
    "codes.alpha_3",
    "codes.alpha_2",  # Only to identify in the logs the countries without alpha-3
    "names.common",
    "names.official",
    "region",
    "subregion",
    "population",
    "area.kilometers",
    "landlocked",
    "borders",
    "demonyms",
    "capitals",
)


def _field(raw: dict[str, Any], path: str) -> Any:
    """Reads a field by dotted path; accepts the nested object or the flattened key ("codes.alpha_3")."""
    if path in raw:
        return raw[path]
    value: Any = raw
    for key in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _clean_str(value: Any) -> str | None:
    """Text without extra spaces; None if empty or not text."""
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    return value or None


def _capital(capitals: Any) -> str | None:
    """Name of the capital: the one marked as primary or, if there is none, the first."""
    if not isinstance(capitals, list) or not capitals:
        return None
    primary = next(
        (c for c in capitals if isinstance(c, dict) and (c.get("attributes") or {}).get("primary")),
        capitals[0],
    )
    return _clean_str(primary.get("name")) if isinstance(primary, dict) else None


def _demonym(demonyms: Any) -> str | None:
    """English demonym (masculine; in English it matches the feminine)."""
    if not isinstance(demonyms, dict):
        return None
    eng = demonyms.get("eng") or {}
    return _clean_str(eng.get("m") or eng.get("f"))


class CountriesETL(BaseETL):
    """Downloads all the countries from REST Countries v5 and stores them in `countries` (`_id` = cca3)."""

    source: ClassVar[EtlSource] = "countries"
    collection: ClassVar[str] = COUNTRIES

    def __init__(self, db: AsyncDatabase | None = None) -> None:
        super().__init__(db)
        # 20 requests / 10 s at Cloudflare: with 3 requests it is not needed, but it avoids bursts on retries
        self.rate_limiter = RateLimiter(0.5)

    async def extract(self) -> AsyncIterator[list[dict[str, Any]]]:
        """Walks the pages of /countries/v5 until `meta.more` is false."""
        url = f"{settings.countries_base_url.rstrip('/')}/countries/v5"
        # The key goes in the header, never in the URL (which may be logged)
        headers = {"Authorization": f"Bearer {settings.countries_api_key}"}
        offset = 0
        for _ in range(MAX_PAGES):
            body = await get_json(
                self.source,
                url,
                params={"limit": PAGE_SIZE, "offset": offset, "response_fields": ",".join(RESPONSE_FIELDS)},
                headers=headers,
                rate_limiter=self.rate_limiter,
            )
            data = body.get("data") if isinstance(body, dict) else None
            if not isinstance(data, dict) or not isinstance(data.get("objects"), list):
                raise TypeError("unexpected REST Countries response: missing data.objects")
            objects: list[dict[str, Any]] = data["objects"]
            yield objects

            meta = data.get("meta") or {}
            if not meta.get("more") or not objects:
                return
            offset += len(objects)

    async def after_load(self, run_id: str) -> None:
        """Recomputes the area -> country mapping, which depends on both sources, and invalidates the analytics cache."""
        await rebuild_area_map(self.db, utcnow())
        await analytics_cache.invalidate()

    def describe(self, raw: dict[str, Any]) -> str | None:
        """Name and codes of the country for the logs, to know which ones are dropped."""
        parts = [
            _clean_str(_field(raw, "names.common")) or _clean_str(_field(raw, "names.official")),
            _clean_str(_field(raw, "codes.alpha_3")) or _clean_str(_field(raw, "codes.alpha_2")),
        ]
        return " / ".join(p for p in parts if p) or None

    def transform(self, raw: dict[str, Any]) -> Country:
        """Normalizes a v5 country into the `Country` document; without cca3 or name it is dropped."""
        cca3 = _clean_str(_field(raw, "codes.alpha_3"))
        name_common = _clean_str(_field(raw, "names.common"))
        if not cca3 or not name_common:
            raise ValueError("country without codes.alpha_3 or names.common")

        borders = _field(raw, "borders") or []
        return Country(
            _id=cca3.upper(),
            name_common=name_common,
            name_official=_clean_str(_field(raw, "names.official")) or name_common,
            region=_clean_str(_field(raw, "region")),
            subregion=_clean_str(_field(raw, "subregion")),
            population=int(_field(raw, "population") or 0),
            area=_field(raw, "area.kilometers"),
            landlocked=bool(_field(raw, "landlocked")),
            borders=sorted({b.upper() for b in borders if isinstance(b, str) and b.strip()}),
            demonym=_demonym(_field(raw, "demonyms")),
            capital=_capital(_field(raw, "capitals")),
        )
