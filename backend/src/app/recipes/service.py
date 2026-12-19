"""Search and detail of the stored recipes."""
import re
from typing import Any

from pymongo.asynchronous.database import AsyncDatabase

from app.analytics.queries import meal_match
from app.analytics.service import areas_for_filters, validate_category
from app.errors import AppError, ErrorCode
from app.ingestion.models import AREA_COUNTRY_MAP, COUNTRIES, MEALS
from app.pagination import PageParams

SUMMARY_FIELDS = {"name": 1, "category": 1, "area": 1, "thumbnail_url": 1}


# Returns a page of recipes sorted by name and the total. An unknown category, area or country gives a 400.
# The text is escaped: the user searches for a text, not for a regular expression.
# shortcut: the text search reads the whole collection, use a text index if there are many thousands of recipes.
async def list_recipes(
    db: AsyncDatabase, q: str | None, category: str | None, area: str | None, country: str | None, params: PageParams
) -> tuple[list[dict[str, Any]], int]:
    areas, *_ = await areas_for_filters(db, area, None, country)
    match = meal_match(areas, await validate_category(db, category) if category else None)
    if q and q.strip():
        match["name"] = {"$regex": re.escape(q.strip()), "$options": "i"}
    cursor = db[MEALS].find(match, SUMMARY_FIELDS).sort([("name", 1), ("_id", 1)])
    return await cursor.skip(params.skip).limit(params.limit).to_list(), await db[MEALS].count_documents(match)


# Returns a recipe and the countries of its area; 404 if it does not exist.
async def get_recipe(db: AsyncDatabase, recipe_id: int) -> tuple[dict[str, Any], list[dict[str, str]]]:
    recipe = await db[MEALS].find_one({"_id": recipe_id})
    if recipe is None:
        raise AppError(404, ErrorCode.NOT_FOUND, "Recipe not found")
    codes = await db[AREA_COUNTRY_MAP].distinct("cca3", {"area": recipe.get("area"), "cca3": {"$ne": None}})
    cursor = db[COUNTRIES].find({"_id": {"$in": codes}}, {"name_common": 1}).sort("name_common")
    return recipe, [{"cca3": c["_id"], "name": c["name_common"]} async for c in cursor]
