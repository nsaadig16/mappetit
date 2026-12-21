"""Schemas of the analytics responses (`data` field of the envelope) and allowed parameter values."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.analytics.stats import Granularity

CoverageGroup = Literal["country", "region"]
CoverageSort = Literal["recipes", "per_million", "population", "name"]
CorrelationX = Literal["population", "area", "density", "borders"]
CorrelationY = Literal["recipes", "ingredients", "recipes_per_million"]


class CountryRef(BaseModel):
    """Country identified by its ISO alpha-3 code and common name."""

    cca3: str
    name: str


# --- /analytics/coverage ------------------------------------------------------------------------


class CoverageSummary(BaseModel):
    """Global coverage: how many recipes can be attributed to a country and how many countries have any."""

    total_recipes: int = Field(description="Recipes stored (all areas)")
    mapped_recipes: int = Field(description="Recipes whose area is mapped to at least one country")
    mapped_share: float | None = Field(description="mapped_recipes / total_recipes")
    countries: int = Field(description="Countries in scope (after the region filter)")
    countries_with_recipes: int
    country_coverage: float | None = Field(description="countries_with_recipes / countries")


class CoverageCountry(BaseModel):
    """Recipes of a country and recipes per million inhabitants."""

    cca3: str
    name: str
    region: str | None
    population: int
    recipes: int
    recipes_per_million: float | None
    areas: list[str] = Field(description="TheMealDB areas mapped to this country")


class CoverageRegion(BaseModel):
    """Recipes of a region (without counting a recipe twice) and total population."""

    region: str
    countries: int
    countries_with_recipes: int
    population: int
    recipes: int
    recipes_per_million: float | None


class CoverageData(BaseModel):
    """`data` of /analytics/coverage."""

    summary: CoverageSummary
    items: list[CoverageCountry | CoverageRegion]


# --- /analytics/ingredients/top ---------------------------------------------------------------


class IngredientRank(BaseModel):
    """Rank of an ingredient: in how many recipes it appears and what share they represent."""

    rank: int
    ingredient: str
    recipes: int
    share: float | None = Field(description="recipes / recipes matching the filters")


class TopIngredientsData(BaseModel):
    """`data` of /analytics/ingredients/top."""

    recipes: int = Field(description="Recipes matching the filters")
    distinct_ingredients: int
    items: list[IngredientRank]


# --- /analytics/catalog/categories --------------------------------------------------------------


class CategoryCount(BaseModel):
    """Recipes of a category."""

    category: str
    recipes: int
    share: float | None


class CategoriesData(BaseModel):
    """`data` of /analytics/catalog/categories."""

    recipes: int
    items: list[CategoryCount]


# --- /analytics/catalog/growth ------------------------------------------------------------------


class GrowthPoint(BaseModel):
    """One period of the series: new recipes and cumulative total (None = not ingesting yet)."""

    period_start: date
    new_recipes: int | None
    cumulative: int | None


class GrowthData(BaseModel):
    """`data` of /analytics/catalog/growth."""

    granularity: Granularity
    first_ingestion: datetime | None = Field(description="first_seen_at of the oldest recipe")
    total_recipes: int
    items: list[GrowthPoint]


# --- /analytics/similarity ----------------------------------------------------------------------


class Cuisine(BaseModel):
    """A cuisine (TheMealDB area) of the matrix."""

    area: str
    recipes: int
    ingredients: int = Field(description="Distinct ingredients used by the area")


class CuisinePair(BaseModel):
    """Jaccard similarity between two cuisines."""

    a: str
    b: str
    jaccard: float
    shared_ingredients: int


class SimilarityData(BaseModel):
    """`data` of /analytics/similarity: `matrix[i][j]` is the Jaccard between `areas[i]` and `areas[j]`."""

    areas: list[Cuisine]
    matrix: list[list[float]]
    top_pairs: list[CuisinePair]


# --- /analytics/neighbours ----------------------------------------------------------------------


class PairGroup(BaseModel):
    """Jaccard statistics of a group of country pairs."""

    pairs: int
    mean_jaccard: float | None
    median_jaccard: float | None


class NeighboursSummary(BaseModel):
    """Neighbours / non-neighbours comparison."""

    countries: int = Field(description="Countries with at least min_recipes recipes")
    neighbours: PairGroup
    non_neighbours: PairGroup
    lift: float | None = Field(description="mean_jaccard(neighbours) / mean_jaccard(non_neighbours)")
    p_value: float | None = Field(description="One-sided Mann-Whitney U: neighbours more similar than non-neighbours")
    excluded_shared_area_pairs: int = Field(description="Pairs that share a TheMealDB area (identical by construction)")


class CountryPair(BaseModel):
    """Similarity between two neighbouring countries."""

    a: CountryRef
    b: CountryRef
    jaccard: float
    shared_ingredients: int


class NeighboursData(BaseModel):
    """`data` of /analytics/neighbours; `items` are the neighbour pairs, from most to least similar."""

    summary: NeighboursSummary
    items: list[CountryPair]


# --- /analytics/correlation ---------------------------------------------------------------------


class CorrelationPoint(BaseModel):
    """A country of the scatter plot with its values and ranks."""

    cca3: str
    name: str
    region: str | None
    x: float
    y: float
    x_rank: float
    y_rank: float


class CorrelationData(BaseModel):
    """`data` of /analytics/correlation."""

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
    """Fish or seafood recipes of a group of countries (landlocked or coastal)."""

    countries: int
    countries_with_recipes: int
    recipes: int
    seafood_recipes: int
    seafood_share: float | None


class SeafoodSummary(BaseModel):
    """Comparison between the two groups."""

    landlocked: SeafoodGroup
    coastal: SeafoodGroup
    difference_pp: float | None = Field(description="(share landlocked - share coastal) in percentage points")
    ratio: float | None = Field(description="share landlocked / share coastal")
    p_value: float | None = Field(description="Two-sided two-proportion z-test")


class SeafoodCountry(BaseModel):
    """Share of fish or seafood recipes of a country."""

    cca3: str
    name: str
    region: str | None
    landlocked: bool
    recipes: int
    seafood_recipes: int
    seafood_share: float | None


class LandlockedSeafoodData(BaseModel):
    """`data` of /analytics/landlocked-seafood."""

    summary: SeafoodSummary
    items: list[SeafoodCountry]
