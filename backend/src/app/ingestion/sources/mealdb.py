"""ETL TheMealDB: search.php?f=a..z amb throttling, normalitza ingredients, upsert per id_meal + content_hash."""
import string
from collections.abc import AsyncIterator
from typing import Any, ClassVar

from pymongo.asynchronous.database import AsyncDatabase

from app.config import settings
from app.ingestion.base import BaseETL, utcnow
from app.ingestion.http_client import RateLimiter, get_json
from app.ingestion.mapping import rebuild_area_map
from app.ingestion.models import MEALS, EtlSource, Meal, MealIngredient

MAX_INGREDIENTS = 20  # La font porta 20 parells strIngredientN / strMeasureN


def _clean(value: Any) -> str | None:
    """Text sense espais sobrants; None si és buit, null o no és text."""
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    return value or None


# Web address, or None: the frontend shows it as a link, so any other scheme (javascript:...) is dropped.
def _url(value: Any) -> str | None:
    url = _clean(value)
    return url if url and url.lower().startswith(("https://", "http://")) else None


# Preparation text: one step per line, without empty lines.
def _instructions(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    lines = (" ".join(line.split()) for line in value.splitlines())
    return "\n".join(line for line in lines if line) or None


def normalize_ingredient(name: Any) -> str | None:
    """Ingredient en minúscules i amb els espais normalitzats ("  Olive  Oil " -> "olive oil")."""
    cleaned = _clean(name)
    return cleaned.lower() if cleaned else None


def _ingredients(raw: dict[str, Any]) -> list[MealIngredient]:
    """Passa de les 20 columnes de la font a una llista sense buits ni ingredients repetits."""
    seen: set[str] = set()
    result: list[MealIngredient] = []
    for i in range(1, MAX_INGREDIENTS + 1):
        name = normalize_ingredient(raw.get(f"strIngredient{i}"))
        if name is None or name in seen:
            continue
        seen.add(name)
        result.append(MealIngredient(name=name, measure=_clean(raw.get(f"strMeasure{i}"))))
    return result


def _tags(value: Any) -> list[str]:
    """`strTags` ve com a text separat per comes ("Pasta,Curry"): es passa a llista."""
    if not isinstance(value, str):
        return []
    return [tag for tag in (_clean(t) for t in value.split(",")) if tag]


class MealDbETL(BaseETL):
    """Descarrega totes les receptes de TheMealDB (una petició per lletra) i les desa a `meals`."""

    source: ClassVar[EtlSource] = "mealdb"
    collection: ClassVar[str] = MEALS
    letters: ClassVar[str] = string.ascii_lowercase

    def __init__(self, db: AsyncDatabase | None = None) -> None:
        super().__init__(db)
        # Clau "1" compartida i sense límit publicat: ens autolimitem (1 petició/s per defecte)
        self.rate_limiter = RateLimiter(settings.mealdb_min_interval_seconds)

    async def extract(self) -> AsyncIterator[list[dict[str, Any]]]:
        """Un lot per lletra (a..z); `{"meals": null}` és un resultat buit, no un error."""
        url = f"{settings.mealdb_base_url.rstrip('/')}/search.php"
        for letter in self.letters:
            body = await get_json(
                self.source, url, params={"f": letter}, rate_limiter=self.rate_limiter
            )
            if not isinstance(body, dict):
                raise TypeError("unexpected TheMealDB response: not an object")
            meals = body.get("meals") or []
            if not isinstance(meals, list):
                raise TypeError("unexpected TheMealDB response: 'meals' is not a list")
            yield meals

    async def after_load(self, run_id: str) -> None:
        """Recalcula el mapeig àrea -> país, que depèn de les dues fonts."""
        await rebuild_area_map(self.db, utcnow())

    def describe(self, raw: dict[str, Any]) -> str | None:
        """Id i nom de la recepta per als logs."""
        parts = [str(raw["idMeal"]) if raw.get("idMeal") is not None else None, _clean(raw.get("strMeal"))]
        return " / ".join(p for p in parts if p) or None

    def transform(self, raw: dict[str, Any]) -> Meal:
        """Normalitza una recepta al document `Meal`; sense idMeal o nom es descarta."""
        name = _clean(raw.get("strMeal"))
        if raw.get("idMeal") is None or not name:
            raise ValueError("meal without idMeal or strMeal")
        return Meal(
            _id=int(raw["idMeal"]),  # Arriba com a text ("52772")
            name=name,
            category=_clean(raw.get("strCategory")),
<<<<<<< Updated upstream
<<<<<<< Updated upstream
            # Some recipes have no strArea but do have the country ("Laos"); the mapping also accepts names
=======
            # Moltes receptes arriben amb strArea null però amb strCountry ("Brazil"): el mapeig també casa per nom
>>>>>>> Stashed changes
=======
            # Moltes receptes arriben amb strArea null però amb strCountry ("Brazil"): el mapeig també casa per nom
>>>>>>> Stashed changes
            area=_clean(raw.get("strArea")) or _clean(raw.get("strCountry")),
            thumbnail_url=_clean(raw.get("strMealThumb")),
            tags=_tags(raw.get("strTags")),
            ingredients=_ingredients(raw),
            instructions=_instructions(raw.get("strInstructions")),
            youtube_url=_url(raw.get("strYoutube")),
            source_url=_url(raw.get("strSource")),
        )
