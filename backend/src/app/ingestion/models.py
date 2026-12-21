"""countries, meals, area_country_map and etl_runs collections (documents and indexes)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pymongo import ASCENDING, DESCENDING, IndexModel

# Collection names (a single place so they are not typed by hand)
COUNTRIES = "countries"
MEALS = "meals"
AREA_COUNTRY_MAP = "area_country_map"
ETL_RUNS = "etl_runs"

EtlSource = Literal["mealdb", "countries"]
EtlTrigger = Literal["scheduled", "manual"]
EtlStatus = Literal["running", "success", "failed"]
MappingMethod = Literal["demonym", "name", "manual"]


class Document(BaseModel):
    """Base of the documents: allows building them with `_id` or with the field name."""

    model_config = ConfigDict(populate_by_name=True)


class Country(Document):
    """REST Countries country; `_id` is the ISO cca3 code."""

    cca3: str = Field(alias="_id", min_length=3, max_length=3)
    name_common: str
    name_official: str
    region: str | None = None
    subregion: str | None = None
    population: int = 0
    area: float | None = None
    landlocked: bool = False
    borders: list[str] = Field(default_factory=list)
    demonym: str | None = None
    capital: str | None = None
    languages: dict[str, str] | None = None

    # Control fields: filled by BaseETL (upsert_documents), not by the source
    content_hash: str | None = None
    first_seen_at: datetime | None = None
    updated_at: datetime | None = None
    last_seen_at: datetime | None = None


class MealIngredient(BaseModel):
    """Normalized ingredient (lowercase, no extra spaces) embedded in the recipe."""

    name: str
    measure: str | None = None


class Meal(Document):
    """TheMealDB recipe (only the relevant fields); `_id` is the source's idMeal."""

    id: int = Field(alias="_id")
    name: str
    category: str | None = None
    area: str | None = None
    thumbnail_url: str | None = None
    tags: list[str] = Field(default_factory=list)
    ingredients: list[MealIngredient] = Field(default_factory=list)
    instructions: str | None = None
    youtube_url: str | None = None
    source_url: str | None = None

    # Control fields: filled by BaseETL (upsert_documents), not by the source
    content_hash: str | None = None
    # first_seen_at is only set on insert ($setOnInsert, base of /analytics/catalog/growth)
    first_seen_at: datetime | None = None
    # updated_at only changes if the content (content_hash) has changed
    updated_at: datetime | None = None
    # last_seen_at is updated on every ETL run
    last_seen_at: datetime | None = None


class AreaCountryMap(Document):
    """strArea (TheMealDB) -> cca3 (REST Countries) bridge; an area can have more than one country."""

    area: str
    cca3: str | None = None
    method: MappingMethod = "demonym"


class EtlRun(Document):
    """Record of an ETL run: start, end, counters and error. `_id` is an ObjectId."""

    id: str | None = Field(default=None, alias="_id")
    source: EtlSource
    trigger: EtlTrigger = "scheduled"
    status: EtlStatus = "running"
    started_at: datetime
    finished_at: datetime | None = None
    fetched: int = 0
    stored: int = 0
    # Records dropped in transform() (invalid); the reason for each one goes to the log
    skipped: int = 0
    error: str | None = None


# Indexes per collection; database.init_db() creates them at startup (create_indexes is idempotent)
INDEXES: dict[str, list[IndexModel]] = {
    COUNTRIES: [IndexModel([("region", ASCENDING)])],
    MEALS: [
        IndexModel([("area", ASCENDING)]),
        IndexModel([("category", ASCENDING)]),
        # Multikey index on the embedded array: top ingredients and Jaccard
        IndexModel([("ingredients.name", ASCENDING)]),
        IndexModel([("first_seen_at", ASCENDING)]),
    ],
    AREA_COUNTRY_MAP: [
        IndexModel([("area", ASCENDING), ("cca3", ASCENDING)], unique=True),
        IndexModel([("cca3", ASCENDING)]),
    ],
    ETL_RUNS: [IndexModel([("source", ASCENDING), ("started_at", DESCENDING)])],
}
