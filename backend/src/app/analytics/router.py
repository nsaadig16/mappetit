"""Endpoints /analytics/* (coverage, ingredients/top, landlocked-seafood, similarity, neighbours, correlation, catalog/*)."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from pymongo.asynchronous.database import AsyncDatabase

from app.analytics import openapi, service
from app.analytics.schemas import (
    CategoriesData,
    CorrelationData,
    CorrelationX,
    CorrelationY,
    CoverageData,
    CoverageGroup,
    CoverageSort,
    GrowthData,
    LandlockedSeafoodData,
    NeighboursData,
    SimilarityData,
    TopIngredientsData,
)
from app.analytics.stats import Granularity
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.envelope import Envelope
from app.pagination import PageParams

# Any authenticated user (user or admin): they serve both dashboards
router = APIRouter(prefix="/analytics", tags=["analytics"], dependencies=[Depends(get_current_user)])

REGION = Query(None, min_length=1, max_length=50, description="REST Countries region (e.g. Europe)")
AREA = Query(None, min_length=1, max_length=50, description="TheMealDB area (e.g. Italian)")
MIN_RECIPES = Query(3, ge=1, le=100, description="Minimum recipes for an area or country to be included")


@router.get("/coverage", **openapi.COVERAGE)
async def coverage(
    group_by: CoverageGroup = Query("country", description="Row per country or per region"),
    region: str | None = REGION,
    min_recipes: int = Query(0, ge=0, le=1000, description="Hide rows with fewer recipes"),
    sort: CoverageSort = Query("recipes", description="Sort key (descending, except name)"),
    params: PageParams = Depends(),
    db: AsyncDatabase = Depends(get_db),
) -> Envelope[CoverageData]:
    """Recipes per country or region and per million inhabitants."""
    return await service.coverage(db, group_by, region, min_recipes, sort, params)


@router.get("/ingredients/top", **openapi.TOP_INGREDIENTS)
async def top_ingredients(
    area: str | None = AREA,
    category: str | None = Query(None, min_length=1, max_length=50, description="TheMealDB category (e.g. Chicken)"),
    region: str | None = REGION,
    country: str | None = Query(None, min_length=3, max_length=3, description="ISO alpha-3 code (e.g. ITA)"),
    params: PageParams = Depends(),
    db: AsyncDatabase = Depends(get_db),
) -> Envelope[TopIngredientsData]:
    """Most frequent ingredients with filters by area, category, region and country."""
    return await service.top_ingredients(db, area, category, region, country, params)


@router.get("/catalog/categories", **openapi.CATEGORIES)
async def categories(
    area: str | None = AREA,
    region: str | None = REGION,
    db: AsyncDatabase = Depends(get_db),
) -> Envelope[CategoriesData]:
    """Distribution of recipes per category."""
    return await service.categories(db, area, region)


@router.get("/catalog/growth", **openapi.GROWTH)
async def growth(
    date_from: date | None = Query(None, alias="from", description="First day (YYYY-MM-DD); default to - 90 days"),
    date_to: date | None = Query(None, alias="to", description="Last day (YYYY-MM-DD); default today"),
    granularity: Granularity = Query("week", description="Length of each period"),
    db: AsyncDatabase = Depends(get_db),
) -> Envelope[GrowthData]:
    """New recipes per period and cumulative total."""
    return await service.growth(db, date_from, date_to, granularity)


@router.get("/similarity", **openapi.SIMILARITY)
async def similarity(
    areas: str | None = Query(
        None, min_length=1, max_length=1000, description="Comma-separated areas to compare (2 to 30)"
    ),
    region: str | None = REGION,
    min_recipes: int = MIN_RECIPES,
    top: int = Query(10, ge=1, le=100, description="Number of most similar pairs returned"),
    db: AsyncDatabase = Depends(get_db),
) -> Envelope[SimilarityData]:
    """Jaccard similarity matrix between cuisines."""
    return await service.similarity(db, areas, region, min_recipes, top)


@router.get("/neighbours", **openapi.NEIGHBOURS)
async def neighbours(
    region: str | None = REGION,
    min_recipes: int = MIN_RECIPES,
    params: PageParams = Depends(),
    db: AsyncDatabase = Depends(get_db),
) -> Envelope[NeighboursData]:
    """Ingredient similarity between neighbouring and non-neighbouring countries."""
    return await service.neighbours(db, region, min_recipes, params)


@router.get("/correlation", **openapi.CORRELATION)
async def correlation(
    x: CorrelationX = Query("population", description="Country variable (REST Countries)"),
    y: CorrelationY = Query("recipes", description="Recipe variable (TheMealDB)"),
    region: str | None = REGION,
    include_zero: bool = Query(False, description="Also include countries without recipes (y = 0)"),
    db: AsyncDatabase = Depends(get_db),
) -> Envelope[CorrelationData]:
    """Spearman correlation between a country variable and its recipes."""
    return await service.correlation(db, x, y, region, include_zero)


@router.get("/landlocked-seafood", **openapi.LANDLOCKED_SEAFOOD)
async def landlocked_seafood(
    region: str | None = REGION,
    params: PageParams = Depends(),
    db: AsyncDatabase = Depends(get_db),
) -> Envelope[LandlockedSeafoodData]:
    """Share of fish or seafood recipes in landlocked and coastal countries."""
    return await service.landlocked_seafood(db, region, params)
