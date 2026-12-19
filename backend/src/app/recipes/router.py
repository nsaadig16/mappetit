"""GET /recipes (search) and GET /recipes/{recipe_id}."""
from fastapi import APIRouter, Depends, Path, Query
from pymongo.asynchronous.database import AsyncDatabase

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.pagination import Page, PageParams
from app.recipes import service
from app.recipes.schemas import RecipeDetail, RecipeSummary

router = APIRouter(prefix="/recipes", tags=["recipes"], dependencies=[Depends(get_current_user)])


@router.get(
    "",
    description="Recipes sorted by name. The filters can be combined; an unknown category, area or country gives a 400.",
)
async def list_recipes(
    q: str | None = Query(None, max_length=100, description="Text contained in the name"),
    category: str | None = Query(None, min_length=1, max_length=50, description="TheMealDB category (e.g. Chicken)"),
    area: str | None = Query(None, min_length=1, max_length=50, description="TheMealDB area (e.g. Italian)"),
    country: str | None = Query(None, min_length=3, max_length=3, description="ISO alpha-3 code (e.g. ITA)"),
    params: PageParams = Depends(),
    db: AsyncDatabase = Depends(get_db),
) -> Page[RecipeSummary]:
    recipes, total = await service.list_recipes(db, q, category, area, country, params)
    return Page[RecipeSummary].build([RecipeSummary.from_doc(r) for r in recipes], total, params)


@router.get(
    "/{recipe_id}",
    description="Whole recipe: photo, ingredients with measures, preparation, links and countries. 404 if not found.",
)
async def get_recipe(
    recipe_id: int = Path(ge=1, le=2**63 - 1, description="TheMealDB id (e.g. 52772)"),
    db: AsyncDatabase = Depends(get_db),
) -> RecipeDetail:
    recipe, countries = await service.get_recipe(db, recipe_id)
    return RecipeDetail.from_doc(recipe, countries=countries)
