"""MongoDB queries and aggregation pipelines that feed service.py (they return simple structures)."""
from datetime import date, datetime
from typing import Any

from pymongo import ASCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.analytics.stats import SEAFOOD_REGEX, Granularity
from app.ingestion.models import AREA_COUNTRY_MAP, COUNTRIES, MEALS

# Fields of `countries` used by the analytics (never returned as is: only derived data)
COUNTRY_FIELDS = {
    "name_common": 1,
    "region": 1,
    "subregion": 1,
    "population": 1,
    "area": 1,
    "landlocked": 1,
    "borders": 1,
}


def meal_match(areas: list[str] | None = None, category: str | None = None) -> dict[str, Any]:
    """Filter of `meals` by areas and category (None = no filter)."""
    match: dict[str, Any] = {}
    if areas is not None:
        match["area"] = {"$in": areas}
    if category is not None:
        match["category"] = category
    return match


async def countries(db: AsyncDatabase) -> dict[str, dict[str, Any]]:
    """All the countries `{cca3: reduced document}`."""
    return {doc["_id"]: doc async for doc in db[COUNTRIES].find({}, COUNTRY_FIELDS)}


async def area_map(db: AsyncDatabase) -> dict[str, list[str]]:
    """Mapping `{area: [cca3, ...]}` grouped from `area_country_map`."""
    pipeline = [
        {"$match": {"cca3": {"$ne": None}}},
        {"$group": {"_id": "$area", "codes": {"$addToSet": "$cca3"}}},
    ]
    cursor = await db[AREA_COUNTRY_MAP].aggregate(pipeline)
    return {doc["_id"]: sorted(doc["codes"]) async for doc in cursor}


async def distinct_values(db: AsyncDatabase, collection: str, key: str) -> list[str]:
    """Distinct (non-empty) values of a field: areas, categories or regions."""
    return sorted(v for v in await db[collection].distinct(key) if isinstance(v, str) and v)


async def recipes_by_area(db: AsyncDatabase, category: str | None = None) -> dict[str, int]:
    """Number of recipes per area (optionally of one category)."""
    pipeline = [
        {"$match": {"area": {"$ne": None}, **meal_match(category=category)}},
        {"$group": {"_id": "$area", "recipes": {"$sum": 1}}},
    ]
    cursor = await db[MEALS].aggregate(pipeline)
    return {doc["_id"]: doc["recipes"] async for doc in cursor}


async def ingredient_sets_by_area(db: AsyncDatabase, areas: list[str] | None = None) -> dict[str, set[str]]:
    """Set of distinct ingredients of each area (`$unwind` + `$addToSet`)."""
    pipeline = [
        {"$match": {"area": {"$ne": None}, **meal_match(areas=areas)}},
        {"$unwind": "$ingredients"},
        {"$group": {"_id": "$area", "ingredients": {"$addToSet": "$ingredients.name"}}},
    ]
    cursor = await db[MEALS].aggregate(pipeline)
    return {doc["_id"]: set(doc["ingredients"]) async for doc in cursor}


async def seafood_by_area(db: AsyncDatabase) -> dict[str, tuple[int, int]]:
    """Per area, `(recipes, fish or seafood recipes)`: category `Seafood` or some ingredient matching `SEAFOOD_REGEX`."""
    is_seafood = {
        "$or": [
            {"$eq": ["$category", "Seafood"]},
            {
                "$anyElementTrue": [
                    {
                        "$map": {
                            "input": {"$ifNull": ["$ingredients", []]},
                            "as": "i",
                            "in": {"$regexMatch": {"input": "$$i.name", "regex": SEAFOOD_REGEX}},
                        }
                    }
                ]
            },
        ]
    }
    pipeline = [
        {"$match": {"area": {"$ne": None}}},
        {"$group": {"_id": "$area", "recipes": {"$sum": 1}, "seafood": {"$sum": {"$cond": [is_seafood, 1, 0]}}}},
    ]
    cursor = await db[MEALS].aggregate(pipeline)
    return {doc["_id"]: (doc["recipes"], doc["seafood"]) async for doc in cursor}


async def top_ingredients(
    db: AsyncDatabase, match: dict[str, Any], skip: int, limit: int
) -> tuple[list[tuple[str, int]], int, int]:
    """Ingredients sorted by number of recipes: `(page [(ingredient, recipes)], total ingredients, recipes)`.

    A `$facet` computes in a single query the total of filtered recipes, the total of distinct ingredients
    and the requested page (ties sorted alphabetically so that the pagination is stable).
    """
    by_ingredient = [
        {"$unwind": "$ingredients"},
        {"$group": {"_id": "$ingredients.name", "recipes": {"$sum": 1}}},
    ]
    pipeline = [
        {"$match": match},
        {
            "$facet": {
                "recipes": [{"$count": "n"}],
                "total": [*by_ingredient, {"$count": "n"}],
                "items": [*by_ingredient, {"$sort": {"recipes": -1, "_id": 1}}, {"$skip": skip}, {"$limit": limit}],
            }
        },
    ]
    cursor = await db[MEALS].aggregate(pipeline)
    result = await cursor.next()
    recipes = result["recipes"][0]["n"] if result["recipes"] else 0
    total = result["total"][0]["n"] if result["total"] else 0
    return [(doc["_id"], doc["recipes"]) for doc in result["items"]], total, recipes


async def recipes_by_category(db: AsyncDatabase, match: dict[str, Any]) -> list[tuple[str | None, int]]:
    """Number of recipes per category (None = recipe without category), from most to least."""
    pipeline = [
        {"$match": match},
        {"$group": {"_id": "$category", "recipes": {"$sum": 1}}},
        {"$sort": {"recipes": -1, "_id": 1}},
    ]
    cursor = await db[MEALS].aggregate(pipeline)
    return [(doc["_id"], doc["recipes"]) async for doc in cursor]


async def new_recipes_by_period(
    db: AsyncDatabase, start: datetime, end: datetime, unit: Granularity
) -> dict[date, int]:
    """Recipes seen for the first time (`first_seen_at`) in `[start, end)`, grouped by period with `$dateTrunc`."""
    trunc: dict[str, Any] = {"date": "$first_seen_at", "unit": unit, "timezone": "UTC"}
    if unit == "week":
        trunc["startOfWeek"] = "monday"
    pipeline = [
        {"$match": {"first_seen_at": {"$gte": start, "$lt": end}}},
        {"$group": {"_id": {"$dateTrunc": trunc}, "recipes": {"$sum": 1}}},
    ]
    cursor = await db[MEALS].aggregate(pipeline)
    return {doc["_id"].date(): doc["recipes"] async for doc in cursor}


async def recipes_seen_before(db: AsyncDatabase, moment: datetime) -> int:
    """Recipes already seen before `moment` (base of the cumulative total)."""
    return await db[MEALS].count_documents({"first_seen_at": {"$lt": moment}})


async def first_seen(db: AsyncDatabase) -> datetime | None:
    """Date of the first ingested recipe (the first TheMealDB ETL run with data)."""
    doc = await db[MEALS].find_one(
        {"first_seen_at": {"$ne": None}}, {"first_seen_at": 1}, sort=[("first_seen_at", ASCENDING)]
    )
    return doc["first_seen_at"] if doc else None
