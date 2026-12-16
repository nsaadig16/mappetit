"""Esquemes de les respostes analítiques (camp `data` de l'embolcall) i valors permesos dels paràmetres."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.analytics.stats import Granularity

CoverageGroup = Literal["country", "region"]
CoverageSort = Literal["recipes", "per_million", "population", "name"]
CorrelationX = Literal["population", "area", "density", "borders"]
CorrelationY = Literal["recipes", "ingredients", "recipes_per_million"]


class CountryRef(BaseModel):
    """País identificat pel codi ISO alpha-3 i el nom comú."""

    cca3: str
    name: str


# --- /analytics/coverage ------------------------------------------------------------------------


class CoverageSummary(BaseModel):
    """Cobertura global: quantes receptes es poden atribuir a un país i quants països en tenen."""

    total_recipes: int = Field(description="Recipes stored (all areas)")
    mapped_recipes: int = Field(description="Recipes whose area is mapped to at least one country")
    mapped_share: float | None = Field(description="mapped_recipes / total_recipes")
    countries: int = Field(description="Countries in scope (after the region filter)")
    countries_with_recipes: int
    country_coverage: float | None = Field(description="countries_with_recipes / countries")


class CoverageCountry(BaseModel):
    """Receptes d'un país i receptes per milió d'habitants."""

    cca3: str
    name: str
    region: str | None
    population: int
    recipes: int
    recipes_per_million: float | None
    areas: list[str] = Field(description="TheMealDB areas mapped to this country")


class CoverageRegion(BaseModel):
    """Receptes d'una regió (sense comptar dues vegades una recepta) i població total."""

    region: str
    countries: int
    countries_with_recipes: int
    population: int
    recipes: int
    recipes_per_million: float | None


class CoverageData(BaseModel):
    """`data` de /analytics/coverage."""

    summary: CoverageSummary
    items: list[CoverageCountry | CoverageRegion]


# --- /analytics/ingredients/top ---------------------------------------------------------------


class IngredientRank(BaseModel):
    """Posició d'un ingredient: en quantes receptes surt i quina proporció representen."""

    rank: int
    ingredient: str
    recipes: int
    share: float | None = Field(description="recipes / recipes matching the filters")


class TopIngredientsData(BaseModel):
    """`data` de /analytics/ingredients/top."""

    recipes: int = Field(description="Recipes matching the filters")
    distinct_ingredients: int
    items: list[IngredientRank]


# --- /analytics/catalog/categories --------------------------------------------------------------


class CategoryCount(BaseModel):
    """Receptes d'una categoria."""

    category: str
    recipes: int
    share: float | None


class CategoriesData(BaseModel):
    """`data` de /analytics/catalog/categories."""

    recipes: int
    items: list[CategoryCount]


# --- /analytics/catalog/growth ------------------------------------------------------------------


class GrowthPoint(BaseModel):
    """Un període de la sèrie: receptes noves i total acumulat (None = encara no s'ingeria)."""

    period_start: date
    new_recipes: int | None
    cumulative: int | None


class GrowthData(BaseModel):
    """`data` de /analytics/catalog/growth."""

    granularity: Granularity
    first_ingestion: datetime | None = Field(description="first_seen_at of the oldest recipe")
    total_recipes: int
    items: list[GrowthPoint]


# --- /analytics/similarity ----------------------------------------------------------------------


class Cuisine(BaseModel):
    """Una cuina (àrea de TheMealDB) de la matriu."""

    area: str
    recipes: int
    ingredients: int = Field(description="Distinct ingredients used by the area")


class CuisinePair(BaseModel):
    """Similitud de Jaccard entre dues cuines."""

    a: str
    b: str
    jaccard: float
    shared_ingredients: int


class SimilarityData(BaseModel):
    """`data` de /analytics/similarity: `matrix[i][j]` és el Jaccard entre `areas[i]` i `areas[j]`."""

    areas: list[Cuisine]
    matrix: list[list[float]]
    top_pairs: list[CuisinePair]


# --- /analytics/neighbours ----------------------------------------------------------------------


class PairGroup(BaseModel):
    """Estadístics del Jaccard d'un grup de parelles de països."""

    pairs: int
    mean_jaccard: float | None
    median_jaccard: float | None


class NeighboursSummary(BaseModel):
    """Comparació veïns / no veïns."""

    countries: int = Field(description="Countries with at least min_recipes recipes")
    neighbours: PairGroup
    non_neighbours: PairGroup
    lift: float | None = Field(description="mean_jaccard(neighbours) / mean_jaccard(non_neighbours)")
    p_value: float | None = Field(description="One-sided Mann-Whitney U: neighbours more similar than non-neighbours")
    excluded_shared_area_pairs: int = Field(description="Pairs that share a TheMealDB area (identical by construction)")


class CountryPair(BaseModel):
    """Similitud entre dos països veïns."""

    a: CountryRef
    b: CountryRef
    jaccard: float
    shared_ingredients: int


class NeighboursData(BaseModel):
    """`data` de /analytics/neighbours; `items` són les parelles de veïns, de més a menys similars."""

    summary: NeighboursSummary
    items: list[CountryPair]


# --- /analytics/correlation ---------------------------------------------------------------------


class CorrelationPoint(BaseModel):
    """Un país del núvol de punts amb els seus valors i rangs."""

    cca3: str
    name: str
    region: str | None
    x: float
    y: float
    x_rank: float
    y_rank: float


class CorrelationData(BaseModel):
    """`data` de /analytics/correlation."""

    x: CorrelationX
    y: CorrelationY
    rho: float | None = Field(description="Spearman's rank correlation, from -1 to 1")
    p_value: float | None = Field(description="Two-sided p-value (t approximation)")
    n: int
    strength: str | None = Field(description="negligible (<0.1), weak (<0.3), moderate (<0.5) or strong")
    interpretation: str
    points: list[CorrelationPoint]


# --- /analytics/landlocked-seafood --------------------------------------------------------------


class SeafoodGroup(BaseModel):
    """Receptes de peix o marisc d'un grup de països (sense litoral o amb costa)."""

    countries: int
    countries_with_recipes: int
    recipes: int
    seafood_recipes: int
    seafood_share: float | None


class SeafoodSummary(BaseModel):
    """Comparació entre els dos grups."""

    landlocked: SeafoodGroup
    coastal: SeafoodGroup
    difference_pp: float | None = Field(description="(share landlocked - share coastal) in percentage points")
    ratio: float | None = Field(description="share landlocked / share coastal")
    p_value: float | None = Field(description="Two-sided two-proportion z-test")


class SeafoodCountry(BaseModel):
    """Proporció de receptes de peix o marisc d'un país."""

    cca3: str
    name: str
    region: str | None
    landlocked: bool
    recipes: int
    seafood_recipes: int
    seafood_share: float | None


class LandlockedSeafoodData(BaseModel):
    """`data` de /analytics/landlocked-seafood."""

    summary: SeafoodSummary
    items: list[SeafoodCountry]
