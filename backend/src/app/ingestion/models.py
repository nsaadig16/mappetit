"""Col·leccions countries, meals, area_country_map i etl_runs (documents i índexs)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pymongo import ASCENDING, DESCENDING, IndexModel

# Noms de les col·leccions (un sol lloc per no escriure'ls a mà)
COUNTRIES = "countries"
MEALS = "meals"
AREA_COUNTRY_MAP = "area_country_map"
ETL_RUNS = "etl_runs"

EtlSource = Literal["mealdb", "countries"]
EtlTrigger = Literal["scheduled", "manual"]
EtlStatus = Literal["running", "success", "failed"]
MappingMethod = Literal["demonym", "name", "manual"]


class Document(BaseModel):
    """Base dels documents: permet construir-los amb `_id` o amb el nom del camp."""

    model_config = ConfigDict(populate_by_name=True)


class Country(Document):
    """País de REST Countries; `_id` és el codi ISO cca3."""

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

    # Camps de control: els omple BaseETL (upsert_documents), no la font
    content_hash: str | None = None
    first_seen_at: datetime | None = None
    updated_at: datetime | None = None
    last_seen_at: datetime | None = None


class MealIngredient(BaseModel):
    """Ingredient normalitzat (minúscules, sense espais sobrants) incrustat a la recepta."""

    name: str
    measure: str | None = None


class Meal(Document):
    """Recepta de TheMealDB (només els camps rellevants); `_id` és l'idMeal de la font."""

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

    # Camps de control: els omple BaseETL (upsert_documents), no la font
    content_hash: str | None = None
    # first_seen_at només s'omple en inserir ($setOnInsert, base de /analytics/catalog/growth)
    first_seen_at: datetime | None = None
    # updated_at només canvia si el contingut (content_hash) ha canviat
    updated_at: datetime | None = None
    # last_seen_at s'actualitza a cada execució de l'ETL
    last_seen_at: datetime | None = None


class AreaCountryMap(Document):
    """Pont strArea (TheMealDB) -> cca3 (REST Countries); una àrea pot tenir més d'un país."""

    area: str
    cca3: str | None = None
    method: MappingMethod = "demonym"


class EtlRun(Document):
    """Registre d'una execució d'ETL: inici, fi, comptadors i error. `_id` és un ObjectId."""

    id: str | None = Field(default=None, alias="_id")
    source: EtlSource
    trigger: EtlTrigger = "scheduled"
    status: EtlStatus = "running"
    started_at: datetime
    finished_at: datetime | None = None
    fetched: int = 0
    stored: int = 0
    # Registres descartats a transform() (invàlids); el motiu de cadascun va al log
    skipped: int = 0
    error: str | None = None


# Índexs per col·lecció; database.init_db() els crea a l'arrencada (create_indexes és idempotent)
INDEXES: dict[str, list[IndexModel]] = {
    COUNTRIES: [IndexModel([("region", ASCENDING)])],
    MEALS: [
        IndexModel([("area", ASCENDING)]),
        IndexModel([("category", ASCENDING)]),
        # Índex multiclau sobre l'array incrustat: top d'ingredients i Jaccard
        IndexModel([("ingredients.name", ASCENDING)]),
        IndexModel([("first_seen_at", ASCENDING)]),
    ],
    AREA_COUNTRY_MAP: [
        IndexModel([("area", ASCENDING), ("cca3", ASCENDING)], unique=True),
        IndexModel([("cca3", ASCENDING)]),
    ],
    ETL_RUNS: [IndexModel([("source", ASCENDING), ("started_at", DESCENDING)])],
}
