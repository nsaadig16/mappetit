"""OpenAPI documentation of the /analytics/* endpoints: description, how to read each metric and examples."""
from typing import Any

QUALITY_NOTE = (
    "\n\n**Quality block.** Every response carries `quality`: `degraded` is true if any source used by the "
    "endpoint is not up to date (last ETL failed or data older than 2x its cron interval); `sources` gives the "
    "last successful run and the age of the data in hours, so stored data is still served when a source is down; "
    "`missing` lists, in words, what is incomplete (source without data, areas without a country, periods "
    "before the first ingestion, countries excluded from a metric)."
)

# Common notice: recipes are attributed to countries through the area -> country mapping
MAPPING_NOTE = (
    " Recipes are attributed to countries through their TheMealDB area (`strArea`, e.g. `Italian`) mapped to "
    "REST Countries by demonym plus a table of manual exceptions; an area with a shared demonym (`Dominican`, "
    "`Congolese`) counts for every country that uses it."
)


def _quality(degraded: bool = False, missing: list[str] | None = None, sources: tuple[str, ...] = ("mealdb", "countries")) -> dict[str, Any]:
    """Example `quality` block."""
    freshness = {
        "mealdb": {"last_success": "2026-12-16T12:00:31Z", "age_hours": 3.5, "last_error": None},
        "countries": {"last_success": "2026-12-16T03:00:04Z", "age_hours": 12.5, "last_error": None},
    }
    return {"degraded": degraded, "sources": {s: freshness[s] for s in sources}, "missing": missing or []}


def _example(summary: str, value: dict[str, Any]) -> dict[int | str, dict[str, Any]]:
    """Example 200 response plus the common error ones."""
    return {
        200: {"content": {"application/json": {"examples": {"default": {"summary": summary, "value": value}}}}},
        **ERRORS,
    }


def _error(status: int, code: str, message: str, details: Any = None) -> dict[str, Any]:
    """Example error response with the API's single format."""
    body = {"error": {"code": code, "message": message, "details": details, "request_id": "3f1c2a9e-1b7d-4c55-9a8e-2b0e6f4d8a10"}}
    return {"description": message, "content": {"application/json": {"example": body}}}


ERRORS: dict[int | str, dict[str, Any]] = {
    400: _error(400, "VALIDATION_ERROR", "Invalid request", [{"field": "region", "issue": "unknown value 'Atlantis'"}]),
    401: _error(401, "INVALID_CREDENTIALS", "Not authenticated"),
}

UNMAPPED = (
    "area_mapping: 12 recipes from 1 area(s) not mapped to any country are excluded from country metrics: "
    "Unknown (12)"
)

COVERAGE = {
    "description": (
        "**Cross-source.** Recipes per country or per region and recipes per million inhabitants.\n\n"
        "Example: `GET /analytics/coverage?group_by=region&sort=per_million`\n\n"
        "- `recipes`: recipes attributed to the country (or distinct recipes of the region).\n"
        "- `recipes_per_million`: recipes / population x 10^6. High values mean a cuisine that is very visible "
        "in TheMealDB relative to the size of the country (e.g. small Caribbean islands); low values, large "
        "countries that are under-represented.\n"
        "- `summary.mapped_share`: share of recipes that could be attributed to some country.\n"
        "- `summary.country_coverage`: share of countries in scope with at least one recipe.\n\n"
        "Filters: `region`, `min_recipes` (drops rows below it); `sort` is descending except `name`. Paginated."
        + MAPPING_NOTE + QUALITY_NOTE
    ),
    "responses": _example(
        "Two regions, sorted by recipes per million",
        {
            "data": {
                "summary": {
                    "total_recipes": 598, "mapped_recipes": 586, "mapped_share": 0.9799, "countries": 250,
                    "countries_with_recipes": 38, "country_coverage": 0.152,
                },
                "items": [
                    {"region": "Europe", "countries": 53, "countries_with_recipes": 17, "population": 744807803,
                     "recipes": 301, "recipes_per_million": 0.4041},
                    {"region": "Americas", "countries": 56, "countries_with_recipes": 9, "population": 1035210382,
                     "recipes": 121, "recipes_per_million": 0.1169},
                ],
            },
            "meta": {"page": 1, "limit": 2, "total": 6, "pages": 3,
                     "filters": {"group_by": "region", "region": None, "min_recipes": 0, "sort": "per_million"}},
            "quality": _quality(missing=[UNMAPPED]),
        },
    ),
}

TOP_INGREDIENTS = {
    "description": (
        "Most frequent ingredients of the recipes that match the filters, paginated (ties in alphabetical order).\n\n"
        "Example: `GET /analytics/ingredients/top?region=Asia&category=Chicken&limit=3`\n\n"
        "- `recipes` (per item): number of recipes that use the ingredient.\n"
        "- `share`: that number divided by the recipes that match the filters (0.42 = used in 42% of them).\n"
        "- `data.recipes`: recipes that match the filters; `meta.total`: distinct ingredients.\n\n"
        "Filters: `area` and `category` (TheMealDB); `region` and `country` (REST Countries, **cross-source**: "
        "restrict to the areas mapped to them). Ingredient names are normalised to lower case."
        + QUALITY_NOTE
    ),
    "responses": _example(
        "Top 3 ingredients of Asian chicken recipes",
        {
            "data": {
                "recipes": 24, "distinct_ingredients": 97,
                "items": [
                    {"rank": 1, "ingredient": "soy sauce", "recipes": 15, "share": 0.625},
                    {"rank": 2, "ingredient": "garlic", "recipes": 14, "share": 0.5833},
                    {"rank": 3, "ingredient": "ginger", "recipes": 11, "share": 0.4583},
                ],
            },
            "meta": {"page": 1, "limit": 3, "total": 97, "pages": 33, "filters": {"region": "Asia", "category": "Chicken"}},
            "quality": _quality(),
        },
    ),
}

CATEGORIES = {
    "description": (
        "Distribution of recipes by TheMealDB category (Beef, Dessert, Seafood...).\n\n"
        "Example: `GET /analytics/catalog/categories?area=Italian`\n\n"
        "- `recipes`: recipes of the category; `share`: recipes / all recipes that match the filters.\n\n"
        "Filters: `area`; `region` (**cross-source**, areas mapped to that region). Not paginated "
        "(there are about 14 categories). Recipes without a category are reported in `quality.missing`."
        + QUALITY_NOTE
    ),
    "responses": _example(
        "Categories of Italian recipes",
        {
            "data": {"recipes": 32, "items": [
                {"category": "Pasta", "recipes": 9, "share": 0.2812},
                {"category": "Dessert", "recipes": 7, "share": 0.2188},
                {"category": "Seafood", "recipes": 5, "share": 0.1562},
            ]},
            "meta": {"filters": {"area": "Italian"}},
            "quality": _quality(sources=("mealdb",)),
        },
    ),
}

GROWTH = {
    "description": (
        "Time series of the TheMealDB catalogue: recipes first seen by our ETL (`first_seen_at`) per day, week "
        "(starting on Monday) or month, and the cumulative total.\n\n"
        "Example: `GET /analytics/catalog/growth?from=2026-12-01&to=2026-12-16&granularity=week`\n\n"
        "- `new_recipes`: recipes that appeared in TheMealDB during the period (0 = none appeared).\n"
        "- `cumulative`: recipes in the catalogue at the end of the period.\n"
        "- `null` values: the period ends before our first ingestion, so it is unknown, not zero.\n"
        "- The period of the first ingestion contains the whole catalogue as it existed then (initial load); "
        "later periods show real additions.\n\n"
        "Defaults: `to` = today, `from` = `to` - 90 days; `from` must be on or before `to`, `to` cannot be in "
        "the future and the range can have at most 366 periods. Every period in the range is returned, "
        "also those without new recipes (aligned series)."
        + QUALITY_NOTE
    ),
    "responses": _example(
        "Weekly growth, with a week before the first ingestion",
        {
            "data": {
                "granularity": "week", "first_ingestion": "2026-12-09T18:42:10Z", "total_recipes": 598,
                "items": [
                    {"period_start": "2026-12-01", "new_recipes": None, "cumulative": None},
                    {"period_start": "2026-12-08", "new_recipes": 596, "cumulative": 596},
                    {"period_start": "2026-12-15", "new_recipes": 2, "cumulative": 598},
                ],
            },
            "meta": {"filters": {"from": "2026-12-01", "to": "2026-12-16", "granularity": "week"}},
            "quality": _quality(
                missing=["mealdb: no data before 2026-12-09 (first ingestion); periods that end before it have null values"],
                sources=("mealdb",),
            ),
        },
    ),
}

SIMILARITY = {
    "description": (
        "Similarity between cuisines (TheMealDB areas) measured with the **Jaccard index** of their sets of "
        "distinct ingredients: |A ∩ B| / |A ∪ B|.\n\n"
        "Example: `GET /analytics/similarity?areas=Italian,French,Spanish,Greek&top=3`\n\n"
        "- `matrix[i][j]`: Jaccard between `areas[i]` and `areas[j]`, from 0 (no ingredient in common) to 1 "
        "(same ingredients); the diagonal is 1. Values around 0.2-0.3 are already high, because each cuisine "
        "has many specific ingredients.\n"
        "- `top_pairs`: the most similar pairs, with the number of shared ingredients.\n"
        "- `areas[].ingredients`: size of each set; small areas have noisy sets, hence `min_recipes` "
        "(default 3).\n\n"
        "Without `areas`, all cuisines with at least `min_recipes` recipes are compared (max. 30, the ones with "
        "most recipes). `region` (**cross-source**) keeps only the areas mapped to that region."
        + QUALITY_NOTE
    ),
    "responses": _example(
        "Four Mediterranean cuisines",
        {
            "data": {
                "areas": [
                    {"area": "French", "recipes": 30, "ingredients": 141},
                    {"area": "Greek", "recipes": 12, "ingredients": 73},
                    {"area": "Italian", "recipes": 32, "ingredients": 120},
                    {"area": "Spanish", "recipes": 13, "ingredients": 70},
                ],
                "matrix": [
                    [1.0, 0.2061, 0.2752, 0.2],
                    [0.2061, 1.0, 0.2289, 0.2459],
                    [0.2752, 0.2289, 1.0, 0.2222],
                    [0.2, 0.2459, 0.2222, 1.0],
                ],
                "top_pairs": [
                    {"a": "French", "b": "Italian", "jaccard": 0.2752, "shared_ingredients": 56},
                    {"a": "Greek", "b": "Spanish", "jaccard": 0.2459, "shared_ingredients": 28},
                    {"a": "Greek", "b": "Italian", "jaccard": 0.2289, "shared_ingredients": 36},
                ],
            },
            "meta": {"filters": {"min_recipes": 3, "areas": ["Italian", "French", "Spanish", "Greek"]}},
            "quality": _quality(sources=("mealdb",)),
        },
    ),
}

NEIGHBOURS = {
    "description": (
        "**Cross-source.** Do neighbouring countries cook with more similar ingredients? Each country's "
        "ingredient set (TheMealDB) is compared with the Jaccard index, and pairs are split into neighbours "
        "(sharing a land border according to REST Countries `borders`) and non-neighbours.\n\n"
        "Example: `GET /analytics/neighbours?region=Europe&min_recipes=5`\n\n"
        "- `summary.neighbours` / `non_neighbours`: number of pairs, mean and median Jaccard of each group.\n"
        "- `summary.lift`: mean of neighbours / mean of non-neighbours. 1.3 means bordering countries share "
        "30% more of their ingredients than countries that do not border.\n"
        "- `summary.p_value`: one-sided Mann-Whitney U test; below 0.05, neighbours are significantly more "
        "similar.\n"
        "- `excluded_shared_area_pairs`: pairs that share a TheMealDB area (e.g. Dominica and the Dominican "
        "Republic): their sets are identical by construction and would bias the result.\n"
        "- `items`: bordering pairs from most to least similar (paginated).\n\n"
        "Countries with fewer than `min_recipes` recipes (default 3) are excluded." + MAPPING_NOTE + QUALITY_NOTE
    ),
    "responses": _example(
        "European neighbours",
        {
            "data": {
                "summary": {
                    "countries": 14,
                    "neighbours": {"pairs": 9, "mean_jaccard": 0.2214, "median_jaccard": 0.2183},
                    "non_neighbours": {"pairs": 82, "mean_jaccard": 0.1702, "median_jaccard": 0.1655},
                    "lift": 1.3008, "p_value": 0.0123, "excluded_shared_area_pairs": 0,
                },
                "items": [
                    {"a": {"cca3": "FRA", "name": "France"}, "b": {"cca3": "ITA", "name": "Italy"},
                     "jaccard": 0.2752, "shared_ingredients": 56},
                ],
            },
            "meta": {"page": 1, "limit": 1, "total": 9, "pages": 9, "filters": {"region": "Europe", "min_recipes": 5}},
            "quality": _quality(missing=[UNMAPPED, "neighbours: 3 countries with fewer than 5 recipes excluded"]),
        },
    ),
}

CORRELATION = {
    "description": (
        "**Cross-source.** Spearman rank correlation between a variable of the country (REST Countries) and its "
        "recipes (TheMealDB).\n\n"
        "Example: `GET /analytics/correlation?x=population&y=recipes`\n\n"
        "- `x`: `population`, `area` (km²), `density` (inhabitants/km²) or `borders` (number of land borders).\n"
        "- `y`: `recipes`, `ingredients` (distinct ingredients) or `recipes_per_million`.\n"
        "- `rho`: from -1 to 1. Positive: countries with a higher x tend to have a higher y; 0: no monotonic "
        "relation. Spearman uses ranks, so it is robust to the huge range of populations and areas. "
        "`strength`: negligible (|rho| < 0.1), weak (< 0.3), moderate (< 0.5), strong.\n"
        "- `p_value`: two-sided (t approximation); below 0.05 the correlation is unlikely to be chance.\n"
        "- `points`: one per country with x, y and their ranks, ready for a scatter plot.\n\n"
        "By default only countries with at least one recipe are used (the question is \"among the cuisines in "
        "TheMealDB...\"); `include_zero=true` adds the others with y = 0. Filter: `region`."
        + MAPPING_NOTE + QUALITY_NOTE
    ),
    "responses": _example(
        "Population vs recipes",
        {
            "data": {
                "x": "population", "y": "recipes", "rho": 0.4127, "p_value": 0.0101, "n": 38,
                "strength": "moderate",
                "interpretation": (
                    "Moderate positive correlation (rho = 0.41): countries with a higher population tend to have "
                    "more recipes; significant at the 5% level (p = 0.0101)."
                ),
                "points": [
                    {"cca3": "ESP", "name": "Spain", "region": "Europe", "x": 47351567.0, "y": 13.0,
                     "x_rank": 25.0, "y_rank": 22.5},
                ],
            },
            "meta": {"filters": {"x": "population", "y": "recipes", "region": None, "include_zero": False}},
            "quality": _quality(missing=[UNMAPPED, "correlation: 212 countries without recipes excluded (use include_zero=true)"]),
        },
    ),
}

LANDLOCKED_SEAFOOD = {
    "description": (
        "**Cross-source.** Share of fish and seafood recipes in countries without a coastline (REST Countries "
        "`landlocked`) and in coastal countries.\n\n"
        "Example: `GET /analytics/landlocked-seafood?limit=5`\n\n"
        "- A recipe is fish/seafood if its category is `Seafood` or one of its ingredients is fish or shellfish "
        "(salmon, prawns, cod...); sauces such as fish sauce or oyster sauce do not count.\n"
        "- `seafood_share`: seafood recipes / recipes of the group or country.\n"
        "- `difference_pp`: landlocked share minus coastal share, in percentage points (negative = landlocked "
        "countries cook less seafood). `ratio`: landlocked share / coastal share.\n"
        "- `p_value`: two-sided two-proportion z-test; below 0.05 the difference is unlikely to be chance. "
        "Few landlocked countries have recipes, so read it with care.\n"
        "- `items`: countries with recipes, from the highest seafood share (paginated).\n\n"
        "Filter: `region`." + MAPPING_NOTE + QUALITY_NOTE
    ),
    "responses": _example(
        "Landlocked vs coastal",
        {
            "data": {
                "summary": {
                    "landlocked": {"countries": 45, "countries_with_recipes": 3, "recipes": 9, "seafood_recipes": 0,
                                   "seafood_share": 0.0},
                    "coastal": {"countries": 205, "countries_with_recipes": 35, "recipes": 577, "seafood_recipes": 121,
                                "seafood_share": 0.2097},
                    "difference_pp": -20.97, "ratio": 0.0, "p_value": 0.1234,
                },
                "items": [
                    {"cca3": "JPN", "name": "Japan", "region": "Asia", "landlocked": False, "recipes": 17,
                     "seafood_recipes": 8, "seafood_share": 0.4706},
                ],
            },
            "meta": {"page": 1, "limit": 1, "total": 38, "pages": 38, "filters": {"region": None}},
            "quality": _quality(missing=[UNMAPPED]),
        },
    ),
}
