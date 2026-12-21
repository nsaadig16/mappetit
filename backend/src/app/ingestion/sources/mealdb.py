"""TheMealDB ETL: search.php?f=a..z with throttling, normalizes ingredients, upsert by id_meal + content_hash."""
import string
from collections.abc import AsyncIterator
from typing import Any, ClassVar

from pymongo.asynchronous.database import AsyncDatabase

from app.analytics import cache as analytics_cache
from app.config import settings
from app.ingestion.base import BaseETL, utcnow
from app.ingestion.http_client import RateLimiter, get_json
from app.ingestion.mapping import rebuild_area_map
from app.ingestion.models import MEALS, EtlSource, Meal, MealIngredient

MAX_INGREDIENTS = 20  # The source has 20 strIngredientN / strMeasureN pairs


def _clean(value: Any) -> str | None:
    """Text without extra spaces; None if empty, null or not text."""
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
    """Ingredient in lowercase with normalized spaces ("  Olive  Oil " -> "olive oil")."""
    cleaned = _clean(name)
    return cleaned.lower() if cleaned else None


def _ingredients(raw: dict[str, Any]) -> list[MealIngredient]:
    """Turns the 20 columns of the source into a list without empty or repeated ingredients."""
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
    """`strTags` comes as comma-separated text ("Pasta,Curry"): it is turned into a list."""
    if not isinstance(value, str):
        return []
    return [tag for tag in (_clean(t) for t in value.split(",")) if tag]


class MealDbETL(BaseETL):
    """Downloads all the TheMealDB recipes (one request per letter) and stores them in `meals`."""

    source: ClassVar[EtlSource] = "mealdb"
    collection: ClassVar[str] = MEALS
    letters: ClassVar[str] = string.ascii_lowercase

    def __init__(self, db: AsyncDatabase | None = None) -> None:
        super().__init__(db)
        # Shared key "1" with no published limit: we rate-limit ourselves (1 request/s by default)
        self.rate_limiter = RateLimiter(settings.mealdb_min_interval_seconds)

    async def extract(self) -> AsyncIterator[list[dict[str, Any]]]:
        """One batch per letter (a..z); `{"meals": null}` is an empty result, not an error."""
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
        """Recomputes the area -> country mapping, which depends on both sources, and invalidates the analytics cache."""
        await rebuild_area_map(self.db, utcnow())
        await analytics_cache.invalidate()

    def describe(self, raw: dict[str, Any]) -> str | None:
        """Id and name of the recipe for the logs."""
        parts = [str(raw["idMeal"]) if raw.get("idMeal") is not None else None, _clean(raw.get("strMeal"))]
        return " / ".join(p for p in parts if p) or None

    def transform(self, raw: dict[str, Any]) -> Meal:
        """Normalizes a recipe into the `Meal` document; without idMeal or name it is dropped."""
        name = _clean(raw.get("strMeal"))
        if raw.get("idMeal") is None or not name:
            raise ValueError("meal without idMeal or strMeal")
        return Meal(
            _id=int(raw["idMeal"]),  # Comes as text ("52772")
            name=name,
            category=_clean(raw.get("strCategory")),
            # Some recipes have no strArea but do have the country ("Laos"); the mapping also accepts names
            area=_clean(raw.get("strArea")) or _clean(raw.get("strCountry")),
            thumbnail_url=_clean(raw.get("strMealThumb")),
            tags=_tags(raw.get("strTags")),
            ingredients=_ingredients(raw),
            instructions=_instructions(raw.get("strInstructions")),
            youtube_url=_url(raw.get("strYoutube")),
            source_url=_url(raw.get("strSource")),
        )
