"""RecipeSummary, RecipeDetail, RecipeIngredient."""
from typing import Any

from pydantic import BaseModel

from app.analytics.schemas import CountryRef


# Card of a recipe in a list.
class RecipeSummary(BaseModel):
    id: int
    name: str
    category: str | None
    area: str | None
    thumbnail_url: str | None

    @classmethod
    def from_doc(cls, doc: dict[str, Any], **extra: Any) -> "RecipeSummary":
        return cls(**{**doc, "id": doc["_id"], **extra})


class RecipeIngredient(BaseModel):
    name: str
    measure: str | None


# Whole recipe. instructions has one step per line; countries are the ones its area is mapped to.
class RecipeDetail(RecipeSummary):
    tags: list[str]
    ingredients: list[RecipeIngredient]
    instructions: str | None = None
    youtube_url: str | None = None
    source_url: str | None = None
    countries: list[CountryRef]
