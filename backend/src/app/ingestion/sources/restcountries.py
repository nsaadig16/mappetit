"""ETL REST Countries v5: una crida paginada (limit=100) amb response_fields, upsert per cca3 + content_hash."""
from collections.abc import AsyncIterator
from typing import Any, ClassVar

from pymongo.asynchronous.database import AsyncDatabase

from app.analytics import cache as analytics_cache
from app.config import settings
from app.ingestion.base import BaseETL, utcnow
from app.ingestion.http_client import RateLimiter, get_json
from app.ingestion.mapping import rebuild_area_map
from app.ingestion.models import COUNTRIES, Country, EtlSource

PAGE_SIZE = 100  # Màxim del pla gratuït (per sobre retorna 403)
MAX_PAGES = 5  # Seguretat: hi ha ~250 països (3 pàgines); mai més de 5 peticions per execució
# Només els camps que fem servir (l'enunciat demana guardar només la part rellevant)
RESPONSE_FIELDS = (
    "codes.alpha_3",
    "codes.alpha_2",  # Només per identificar als logs els països sense alpha-3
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
    """Llegeix un camp per ruta amb punts; accepta l'objecte niat o la clau aplanada ("codes.alpha_3")."""
    if path in raw:
        return raw[path]
    value: Any = raw
    for key in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _clean_str(value: Any) -> str | None:
    """Text sense espais sobrants; None si és buit o no és text."""
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    return value or None


def _capital(capitals: Any) -> str | None:
    """Nom de la capital: la marcada com a principal o, si no n'hi ha, la primera."""
    if not isinstance(capitals, list) or not capitals:
        return None
    primary = next(
        (c for c in capitals if isinstance(c, dict) and (c.get("attributes") or {}).get("primary")),
        capitals[0],
    )
    return _clean_str(primary.get("name")) if isinstance(primary, dict) else None


def _demonym(demonyms: Any) -> str | None:
    """Gentilici en anglès (masculí; en anglès coincideix amb el femení)."""
    if not isinstance(demonyms, dict):
        return None
    eng = demonyms.get("eng") or {}
    return _clean_str(eng.get("m") or eng.get("f"))


class CountriesETL(BaseETL):
    """Descarrega tots els països de REST Countries v5 i els desa a `countries` (`_id` = cca3)."""

    source: ClassVar[EtlSource] = "countries"
    collection: ClassVar[str] = COUNTRIES

    def __init__(self, db: AsyncDatabase | None = None) -> None:
        super().__init__(db)
        # 20 peticions / 10 s a Cloudflare: amb 3 peticions no cal, però evita ràfegues en reintents
        self.rate_limiter = RateLimiter(0.5)

    async def extract(self) -> AsyncIterator[list[dict[str, Any]]]:
        """Recorre les pàgines de /countries/v5 fins que `meta.more` és fals."""
        url = f"{settings.countries_base_url.rstrip('/')}/countries/v5"
        # La clau va a la capçalera, mai a la URL (que es pot loguejar)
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
        """Recalcula el mapeig àrea -> país, que depèn de les dues fonts, i invalida la cache d'analítica."""
        await rebuild_area_map(self.db, utcnow())
        await analytics_cache.invalidate()

    def describe(self, raw: dict[str, Any]) -> str | None:
        """Nom i codis del país per als logs, per saber quins es descarten."""
        parts = [
            _clean_str(_field(raw, "names.common")) or _clean_str(_field(raw, "names.official")),
            _clean_str(_field(raw, "codes.alpha_3")) or _clean_str(_field(raw, "codes.alpha_2")),
        ]
        return " / ".join(p for p in parts if p) or None

    def transform(self, raw: dict[str, Any]) -> Country:
        """Normalitza un país de la v5 al document `Country`; sense cca3 o nom es descarta."""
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
