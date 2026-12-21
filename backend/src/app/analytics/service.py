"""Building of the /analytics/* responses: validates the filters, combines queries and computations and adds `quality`.

The pure computations (Jaccard, Spearman, tests, series) are in `stats.py`; the queries, in `queries.py`.
"""
import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from pymongo.asynchronous.database import AsyncDatabase

from app.analytics import cache, stats
from app.analytics import queries as q
from app.analytics.schemas import (
    CategoriesData,
    CategoryCount,
    CorrelationData,
    CorrelationPoint,
    CorrelationX,
    CorrelationY,
    CountryPair,
    CountryRef,
    CoverageCountry,
    CoverageData,
    CoverageGroup,
    CoverageRegion,
    CoverageSort,
    CoverageSummary,
    Cuisine,
    CuisinePair,
    GrowthData,
    GrowthPoint,
    IngredientRank,
    LandlockedSeafoodData,
    NeighboursData,
    NeighboursSummary,
    PairGroup,
    SeafoodCountry,
    SeafoodGroup,
    SeafoodSummary,
    SimilarityData,
    TopIngredientsData,
)
from app.envelope import Envelope, Quality
from app.errors import AppError, ErrorCode
from app.ingestion.mapping import MANUAL_AREA_MAP
from app.ingestion.models import COUNTRIES, MEALS, EtlSource
from app.ingestion.service import all_sources_status
from app.pagination import PageMeta, PageParams

MEALDB_ONLY: tuple[EtlSource, ...] = ("mealdb",)
BOTH_SOURCES: tuple[EtlSource, ...] = ("mealdb", "countries")
MAX_AREAS = 30  # Maximum size of the similarity matrix (30 × 30)
MAX_PERIODS = 366  # Maximum points of a time series
# TheMealDB areas that are not a cuisine (e.g. "Unknown"): left out of the similarity
NON_CUISINE_AREAS = {area for area, codes in MANUAL_AREA_MAP.items() if not codes}


# --- Validation and common utilities ----------------------------------------------------------


def invalid(field_name: str, issue: str) -> AppError:
    """400 error with the single validation format (`details: [{field, issue}]`)."""
    return AppError(400, ErrorCode.VALIDATION_ERROR, "Invalid request", details=[{"field": field_name, "issue": issue}])


def canonical(value: str, options: Iterable[str], field_name: str) -> str:
    """Returns the value as stored (case-insensitive); 400 if it does not exist."""
    lookup = {option.casefold(): option for option in options}
    found = lookup.get(value.strip().casefold())
    if found is None:
        raise invalid(field_name, f"unknown value '{value.strip()}'")
    return found


def parse_list(raw: str, field_name: str, minimum: int, maximum: int) -> list[str]:
    """Comma-separated list, without empty or repeated items; 400 if it has fewer than `minimum` or more than `maximum`."""
    items = list(dict.fromkeys(part.strip() for part in raw.split(",") if part.strip()))
    if not minimum <= len(items) <= maximum:
        raise invalid(field_name, f"expected between {minimum} and {maximum} comma-separated values")
    return items


def paginate[T](items: Sequence[T], params: PageParams) -> tuple[list[T], PageMeta]:
    """Page of an already computed list; an out-of-range page returns an empty list."""
    total = len(items)
    meta = PageMeta(
        page=params.page,
        limit=params.limit,
        total=total,
        pages=math.ceil(total / params.limit) if total else 0,
    )
    return list(items[params.skip : params.skip + params.limit]), meta


def page_meta(meta: PageMeta, **filters: Any) -> dict[str, Any]:
    """`meta` of a paginated response: pagination + applied filters."""
    return {**meta.model_dump(), "filters": filters}


def top_counts(counts: dict[str, int], limit: int = 10) -> str:
    """Text "A (3), B (2)..." with the largest values, for the `missing` messages."""
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    text = ", ".join(f"{key} ({value})" for key, value in ordered[:limit])
    return text + (f" and {len(ordered) - limit} more" if len(ordered) > limit else "")


async def build_quality(db: AsyncDatabase, sources: Sequence[EtlSource], missing: list[str]) -> Quality:
    """`quality` block: freshness of the sources used, `degraded` if any is not up to date, and what is missing."""
    statuses = await all_sources_status(db)
    used = {source: statuses[source] for source in sources}
    return Quality(
        degraded=any(status.degraded for status in used.values()),
        sources={source: status.to_quality() for source, status in used.items()},
        missing=missing,
    )


async def validate_area(db: AsyncDatabase, area: str, field_name: str = "area") -> str:
    """Existing TheMealDB area (400 otherwise)."""
    return canonical(area, await q.distinct_values(db, MEALS, "area"), field_name)


async def validate_category(db: AsyncDatabase, category: str) -> str:
    """Existing TheMealDB category (400 otherwise)."""
    return canonical(category, await q.distinct_values(db, MEALS, "category"), "category")


async def validate_region(db: AsyncDatabase, region: str) -> str:
    """Existing REST Countries region (400 otherwise, also if there are no countries yet)."""
    return canonical(region, await q.distinct_values(db, COUNTRIES, "region"), "region")


async def validate_country(db: AsyncDatabase, cca3: str) -> str:
    """ISO alpha-3 code of a stored country (400 otherwise)."""
    code = cca3.strip().upper()
    if len(code) != 3 or not code.isalpha():
        raise invalid("country", "expected an ISO 3166-1 alpha-3 code (e.g. ESP)")
    if await db[COUNTRIES].count_documents({"_id": code}, limit=1) == 0:
        raise invalid("country", f"unknown country '{code}'")
    return code


# --- Cross-source data (TheMealDB + REST Countries) -------------------------------------------


@dataclass
class CrossData:
    """Countries, area -> countries mapping and recipes per area, with the gaps detected."""

    countries: dict[str, dict[str, Any]]
    area_map: dict[str, list[str]]
    recipes_by_area: dict[str, int]
    missing: list[str] = field(default_factory=list)

    def areas_of(self, cca3: str) -> list[str]:
        """TheMealDB areas mapped to a country."""
        return sorted(area for area, codes in self.area_map.items() if cca3 in codes)

    def areas_in(self, cca3s: set[str]) -> set[str]:
        """Areas mapped to any of the given countries."""
        return {area for area, codes in self.area_map.items() if cca3s.intersection(codes)}

    def in_region(self, region: str | None) -> dict[str, dict[str, Any]]:
        """Countries of a region (all if None)."""
        return {c: doc for c, doc in self.countries.items() if region is None or doc.get("region") == region}

    def recipes_of(self, cca3: str) -> int:
        """Recipes attributed to a country: those of all its areas (a shared area counts for all of them)."""
        return sum(self.recipes_by_area.get(area, 0) for area in self.areas_of(cca3))

    def recipes_of_group(self, cca3s: set[str]) -> int:
        """Distinct recipes of a group of countries (each area is counted only once)."""
        return sum(self.recipes_by_area.get(area, 0) for area in self.areas_in(cca3s))

    def ref(self, cca3: str) -> CountryRef:
        """Code and name of a country."""
        return CountryRef(cca3=cca3, name=self.countries[cca3].get("name_common", cca3))


def data_gaps(
    countries: dict[str, Any], recipes_by_area: dict[str, int], area_map: dict[str, list[str]]
) -> list[str]:
    """Common `quality.missing` messages: sources without data and areas without a country (with their recipes)."""
    missing = []
    if not recipes_by_area:
        missing.append("mealdb: no recipes stored yet")
    if not countries:
        missing.append("countries: no country data stored yet; cross-source metrics are empty")
    unmapped = {area: n for area, n in recipes_by_area.items() if area not in area_map}
    if unmapped and countries:
        missing.append(
            f"area_mapping: {sum(unmapped.values())} recipes from {len(unmapped)} area(s) not mapped to any "
            f"country are excluded from country metrics: {top_counts(unmapped)}"
        )
    return missing


async def load_cross(db: AsyncDatabase, recipes_by_area: dict[str, int] | None = None) -> CrossData:
    """Loads countries, mapping and recipes per area; drops mapping codes that are no longer in `countries`."""
    countries = await q.countries(db)
    raw_map = await q.area_map(db)
    area_map = {area: [c for c in codes if c in countries] for area, codes in raw_map.items()}
    area_map = {area: codes for area, codes in area_map.items() if codes}
    if recipes_by_area is None:
        recipes_by_area = await q.recipes_by_area(db)
    return CrossData(countries, area_map, recipes_by_area, data_gaps(countries, recipes_by_area, area_map))


# --- GET /analytics/coverage ------------------------------------------------------------------


def _sort_key(sort: CoverageSort, recipes: int, per_million: float | None, population: int, name: str) -> tuple:
    """Sort key: descending for the metrics (None last), alphabetical for the name."""
    if sort == "name":
        return (name,)
    value = {"recipes": recipes, "per_million": per_million, "population": population}[sort]
    return (value is None, -(value or 0), name)


async def coverage(
    db: AsyncDatabase,
    group_by: CoverageGroup,
    region: str | None,
    min_recipes: int,
    sort: CoverageSort,
    params: PageParams,
) -> Envelope[CoverageData]:
    """Recipes per country or per region and per million inhabitants, with the global coverage."""
    if region is not None:
        region = await validate_region(db, region)
    data = await load_cross(db)
    scope = data.in_region(region)

    countries = []
    for cca3, doc in scope.items():
        recipes = data.recipes_of(cca3)
        countries.append(
            CoverageCountry(
                cca3=cca3,
                name=doc.get("name_common", cca3),
                region=doc.get("region"),
                population=doc.get("population") or 0,
                recipes=recipes,
                recipes_per_million=stats.per_million(recipes, doc.get("population")),
                areas=data.areas_of(cca3),
            )
        )

    items: list[CoverageCountry | CoverageRegion]
    if group_by == "country":
        rows = [c for c in countries if c.recipes >= min_recipes]
        rows.sort(key=lambda c: _sort_key(sort, c.recipes, c.recipes_per_million, c.population, c.name))
        items = list(rows)
    else:
        by_region: dict[str, list[CoverageCountry]] = defaultdict(list)
        for country in countries:
            by_region[country.region or "Unknown"].append(country)
        regions = []
        for name, members in by_region.items():
            population = sum(c.population for c in members)
            recipes = data.recipes_of_group({c.cca3 for c in members})
            regions.append(
                CoverageRegion(
                    region=name,
                    countries=len(members),
                    countries_with_recipes=sum(1 for c in members if c.recipes),
                    population=population,
                    recipes=recipes,
                    recipes_per_million=stats.per_million(recipes, population),
                )
            )
        regions = [r for r in regions if r.recipes >= min_recipes]
        regions.sort(key=lambda r: _sort_key(sort, r.recipes, r.recipes_per_million, r.population, r.region))
        items = list(regions)

    total = sum(data.recipes_by_area.values())
    mapped = sum(n for area, n in data.recipes_by_area.items() if area in data.area_map)
    with_recipes = sum(1 for c in countries if c.recipes)
    summary = CoverageSummary(
        total_recipes=total,
        mapped_recipes=mapped,
        mapped_share=stats.share(mapped, total),
        countries=len(countries),
        countries_with_recipes=with_recipes,
        country_coverage=stats.share(with_recipes, len(countries)),
    )
    page, meta = paginate(items, params)
    return Envelope(
        data=CoverageData(summary=summary, items=page),
        meta=page_meta(meta, group_by=group_by, region=region, min_recipes=min_recipes, sort=sort),
        quality=await build_quality(db, BOTH_SOURCES, data.missing),
    )


# --- GET /analytics/ingredients/top -----------------------------------------------------------


async def areas_for_filters(
    db: AsyncDatabase, area: str | None, region: str | None, country: str | None
) -> tuple[list[str] | None, dict[str, Any], list[str], bool]:
    """Resolves the area, region and country filters to a list of areas (None = all).

    Returns `(areas, canonical filters, missing, uses REST Countries)`.
    """
    filters: dict[str, Any] = {}
    missing: list[str] = []
    areas: set[str] | None = None
    if area is not None:
        filters["area"] = await validate_area(db, area)
        areas = {filters["area"]}
    if region is None and country is None:
        return (sorted(areas) if areas is not None else None), filters, missing, False

    data = await load_cross(db)
    missing.extend(m for m in data.missing if not m.startswith("area_mapping"))
    if region is not None:
        filters["region"] = await validate_region(db, region)
        selected = data.areas_in(set(data.in_region(filters["region"])))
        areas = selected if areas is None else areas & selected
    if country is not None:
        filters["country"] = await validate_country(db, country)
        selected = set(data.areas_of(filters["country"]))
        areas = selected if areas is None else areas & selected
    if not areas:
        missing.append("area_mapping: no TheMealDB area is mapped to the selected region/country")
    return sorted(areas or []), filters, missing, True


async def top_ingredients(
    db: AsyncDatabase,
    area: str | None,
    category: str | None,
    region: str | None,
    country: str | None,
    params: PageParams,
) -> Envelope[TopIngredientsData]:
    """Most frequent ingredients of the recipes that match the filters, paginated."""
    areas, filters, missing, cross = await areas_for_filters(db, area, region, country)
    if category is not None:
        filters["category"] = await validate_category(db, category)

    rows: list[tuple[str, int]] = []
    total = recipes = 0
    if areas is None or areas:
        rows, total, recipes = await q.top_ingredients(
            db, q.meal_match(areas, filters.get("category")), params.skip, params.limit
        )
    if not recipes and not missing:
        missing.append("mealdb: no recipes match the filters" if filters else "mealdb: no recipes stored yet")

    items = [
        IngredientRank(rank=params.skip + i + 1, ingredient=name, recipes=n, share=stats.share(n, recipes))
        for i, (name, n) in enumerate(rows)
    ]
    meta = PageMeta(
        page=params.page, limit=params.limit, total=total, pages=math.ceil(total / params.limit) if total else 0
    )
    return Envelope(
        data=TopIngredientsData(recipes=recipes, distinct_ingredients=total, items=items),
        meta=page_meta(meta, **filters),
        quality=await build_quality(db, BOTH_SOURCES if cross else MEALDB_ONLY, missing),
    )


# --- GET /analytics/catalog/categories ----------------------------------------------------------


async def categories(db: AsyncDatabase, area: str | None, region: str | None) -> Envelope[CategoriesData]:
    """Distribution of the recipes per category, optionally of one area or one region."""
    areas, filters, missing, cross = await areas_for_filters(db, area, region, None)
    counts: list[tuple[str | None, int]] = []
    if areas is None or areas:
        counts = await q.recipes_by_category(db, q.meal_match(areas))
    recipes = sum(n for _, n in counts)
    without = sum(n for name, n in counts if name is None)
    if without:
        missing.append(f"mealdb: {without} recipes have no category and are not listed")
    if not recipes and not missing:
        missing.append("mealdb: no recipes match the filters" if filters else "mealdb: no recipes stored yet")
    items = [
        CategoryCount(category=name, recipes=n, share=stats.share(n, recipes)) for name, n in counts if name is not None
    ]
    return Envelope(
        data=CategoriesData(recipes=recipes, items=items),
        meta={"filters": filters},
        quality=await build_quality(db, BOTH_SOURCES if cross else MEALDB_ONLY, missing),
    )


# --- GET /analytics/catalog/growth --------------------------------------------------------------


def _midnight(day: date) -> datetime:
    """Start of the day in UTC."""
    return datetime.combine(day, time.min, tzinfo=UTC)


async def growth(
    db: AsyncDatabase, date_from: date | None, date_to: date | None, granularity: stats.Granularity
) -> Envelope[GrowthData]:
    """New recipes per period (by `first_seen_at`) and cumulative total, with all the periods aligned."""
    today = datetime.now(UTC).date()
    date_to = date_to or today
    date_from = date_from or date_to - timedelta(days=90)
    if date_to > today:
        raise invalid("to", "must not be in the future")
    if date_from > date_to:
        raise invalid("from", "must be on or before 'to'")
    starts = stats.periods(date_from, date_to, granularity)
    if len(starts) > MAX_PERIODS:
        raise invalid("granularity", f"the range has {len(starts)} periods (max. {MAX_PERIODS}); use a coarser one")

    start = _midnight(starts[0])
    end = _midnight(stats.next_period(starts[-1], granularity))
    counts = await q.new_recipes_by_period(db, start, end, granularity)
    baseline = await q.recipes_seen_before(db, start)
    first = await q.first_seen(db)
    first_day = first.date() if first else None
    series = stats.align_series(starts, counts, baseline, first_day, granularity)

    missing = []
    if first_day is None:
        missing.append("mealdb: no recipes stored yet")
    elif date_from < first_day:
        missing.append(
            f"mealdb: no data before {first_day.isoformat()} (first ingestion); "
            "periods that end before it have null values"
        )
    return Envelope(
        data=GrowthData(
            granularity=granularity,
            first_ingestion=first,
            total_recipes=await db[MEALS].count_documents({}),
            items=[GrowthPoint(period_start=s, new_recipes=n, cumulative=c) for s, n, c in series],
        ),
        meta={"filters": {"from": date_from, "to": date_to, "granularity": granularity}},
        quality=await build_quality(db, MEALDB_ONLY, missing),
    )


# --- GET /analytics/similarity ------------------------------------------------------------------


async def similarity(
    db: AsyncDatabase, areas: str | None, region: str | None, min_recipes: int, top: int
) -> Envelope[SimilarityData]:
    """Jaccard matrix between cuisines; the computation is read from the Redis cache if already done (see `cache.py`)."""
    # Text filters are case-insensitive: "italian" and "Italian" share an entry
    params = {
        "areas": areas.casefold() if areas is not None else None,
        "region": region.casefold() if region is not None else None,
        "min_recipes": min_recipes,
        "top": top,
    }
    gen, cached = await cache.get_similarity(params)
    if cached is not None:
        data = SimilarityData.model_validate(cached["data"])
        filters, missing = cached["filters"], cached["missing"]
    else:
        data, filters, missing = await _compute_similarity(db, areas, region, min_recipes, top)
        value = {"data": data.model_dump(mode="json"), "filters": filters, "missing": missing}
        await cache.set_similarity(gen, params, value)
    # `quality` is always recomputed: the state of the sources can change without the data changing
    sources = BOTH_SOURCES if region is not None else MEALDB_ONLY
    return Envelope(data=data, meta={"filters": filters}, quality=await build_quality(db, sources, missing))


async def _compute_similarity(
    db: AsyncDatabase, areas: str | None, region: str | None, min_recipes: int, top: int
) -> tuple[SimilarityData, dict[str, Any], list[str]]:
    """Computes the Jaccard matrix; returns the data, the applied filters and what is missing."""
    recipes = await q.recipes_by_area(db)
    missing: list[str] = []
    filters: dict[str, Any] = {"min_recipes": min_recipes}

    if areas is not None:
        selected = [canonical(a, recipes, "areas") for a in parse_list(areas, "areas", 2, MAX_AREAS)]
        filters["areas"] = selected
    else:
        selected = [a for a in recipes if a.casefold() not in NON_CUISINE_AREAS]
    if region is not None:
        filters["region"] = await validate_region(db, region)
        cross_data = await load_cross(db, recipes)
        missing.extend(m for m in cross_data.missing if not m.startswith("mealdb"))
        in_region = cross_data.areas_in(set(cross_data.in_region(filters["region"])))
        selected = [a for a in selected if a in in_region]

    few = {a: recipes[a] for a in selected if recipes[a] < min_recipes}
    if few:
        missing.append(f"similarity: {len(few)} area(s) with fewer than {min_recipes} recipes excluded: {top_counts(few)}")
    selected = [a for a in selected if a not in few]
    if areas is None and len(selected) > MAX_AREAS:
        missing.append(f"similarity: only the {MAX_AREAS} areas with most recipes are included (of {len(selected)})")
        selected = sorted(selected, key=lambda a: (-recipes[a], a))[:MAX_AREAS]
    selected.sort()
    if not recipes:
        missing.append("mealdb: no recipes stored yet")
    elif len(selected) < 2:
        missing.append("similarity: fewer than 2 areas match the filters; no pairs to compare")

    sets = await q.ingredient_sets_by_area(db, selected) if selected else {}
    sets = {a: sets.get(a, set()) for a in selected}
    pairs = sorted(stats.pairwise_jaccard(sets), key=lambda p: (-p[2], p[0], p[1]))
    data = SimilarityData(
        areas=[Cuisine(area=a, recipes=recipes[a], ingredients=len(sets[a])) for a in selected],
        matrix=stats.similarity_matrix(selected, sets),
        top_pairs=[
            CuisinePair(a=a, b=b, jaccard=stats.rounded(j), shared_ingredients=shared)  # type: ignore[arg-type]
            for a, b, j, shared in pairs[:top]
        ],
    )
    return data, filters, missing


# --- GET /analytics/neighbours ------------------------------------------------------------------


def _pair_group(values: list[float]) -> PairGroup:
    """Number of pairs, mean and median of the Jaccard."""
    s = stats.summary(values)
    return PairGroup(pairs=len(values), mean_jaccard=s["mean"], median_jaccard=s["median"])


def are_neighbours(a: dict[str, Any], a_code: str, b: dict[str, Any], b_code: str) -> bool:
    """Two countries are neighbours if either has the other in `borders`."""
    return b_code in (a.get("borders") or []) or a_code in (b.get("borders") or [])


async def neighbours(
    db: AsyncDatabase, region: str | None, min_recipes: int, params: PageParams
) -> Envelope[NeighboursData]:
    """Compares the ingredient similarity (Jaccard) between neighbouring and non-neighbouring countries."""
    if region is not None:
        region = await validate_region(db, region)
    data = await load_cross(db)
    area_sets = await q.ingredient_sets_by_area(db, sorted(data.area_map)) if data.area_map else {}
    missing = list(data.missing)

    scope = data.in_region(region)
    recipes = {c: data.recipes_of(c) for c in scope}
    eligible = sorted(c for c, n in recipes.items() if n >= min_recipes)
    few = sum(1 for n in recipes.values() if 0 < n < min_recipes)
    if few:
        missing.append(f"neighbours: {few} countries with fewer than {min_recipes} recipes excluded")
    if recipes and not any(recipes.values()):
        missing.append("neighbours: no country in scope has recipes")

    country_areas = {c: set(data.areas_of(c)) for c in eligible}
    country_sets = {c: set().union(*(area_sets.get(a, set()) for a in country_areas[c])) for c in eligible}

    neighbour_pairs: list[tuple[str, str, float, int]] = []
    others: list[float] = []
    shared_area = 0
    for a, b, j, shared in stats.pairwise_jaccard(country_sets):
        if country_areas[a] & country_areas[b]:
            shared_area += 1  # Same area (shared demonym): Jaccard 1 by construction
        elif are_neighbours(data.countries[a], a, data.countries[b], b):
            neighbour_pairs.append((a, b, j, shared))
        else:
            others.append(j)
    if eligible and not neighbour_pairs:
        missing.append("neighbours: no pair of bordering countries has enough recipes; comparison not possible")

    near = [j for _, _, j, _ in neighbour_pairs]
    near_group, other_group = _pair_group(near), _pair_group(others)
    lift = (
        stats.rounded(near_group.mean_jaccard / other_group.mean_jaccard)
        if near_group.mean_jaccard is not None and other_group.mean_jaccard
        else None
    )
    neighbour_pairs.sort(key=lambda p: (-p[2], p[0], p[1]))
    page, meta = paginate(neighbour_pairs, params)
    return Envelope(
        data=NeighboursData(
            summary=NeighboursSummary(
                countries=len(eligible),
                neighbours=near_group,
                non_neighbours=other_group,
                lift=lift,
                p_value=stats.rounded(stats.mann_whitney_greater_p(near, others)),
                excluded_shared_area_pairs=shared_area,
            ),
            items=[
                CountryPair(a=data.ref(a), b=data.ref(b), jaccard=stats.rounded(j), shared_ingredients=s)  # type: ignore[arg-type]
                for a, b, j, s in page
            ],
        ),
        meta=page_meta(meta, region=region, min_recipes=min_recipes),
        quality=await build_quality(db, BOTH_SOURCES, missing),
    )


# --- GET /analytics/correlation -----------------------------------------------------------------

X_LABELS = {
    "population": "population",
    "area": "surface area",
    "density": "population density",
    "borders": "number of land borders",
}
Y_LABELS = {
    "recipes": "recipes",
    "ingredients": "distinct ingredients",
    "recipes_per_million": "recipes per million inhabitants",
}


def x_value(doc: dict[str, Any], x: CorrelationX) -> float | None:
    """Country variable: population, area (km²), density (inhab./km²) or number of land borders."""
    population, area = doc.get("population") or 0, doc.get("area")
    if x == "population":
        return float(population) if population > 0 else None
    if x == "area":
        return float(area) if area else None
    if x == "density":
        return population / area if population > 0 and area else None
    return float(len(doc.get("borders") or []))


def interpret(rho: float | None, p_value: float | None, x: CorrelationX, y: CorrelationY) -> str:
    """Sentence that explains the result of the correlation."""
    if rho is None:
        return "Not enough data to compute the correlation (at least 3 countries with varying values are needed)."
    label = stats.strength(rho)
    if label == "negligible":
        trend = f"there is no monotonic relation between {X_LABELS[x]} and {Y_LABELS[y]}"
    else:
        direction = "more" if rho > 0 else "fewer"
        trend = f"countries with a higher {X_LABELS[x]} tend to have {direction} {Y_LABELS[y]}"
    sign = "positive" if rho > 0 else "negative"
    p_text = f"{p_value:.3g}" if p_value is not None else "n/a"
    significant = "significant" if p_value is not None and p_value < 0.05 else "not significant"
    return f"{label.capitalize()} {sign} correlation (rho = {rho:.2f}): {trend}; {significant} at the 5% level (p = {p_text})."


async def correlation(
    db: AsyncDatabase, x: CorrelationX, y: CorrelationY, region: str | None, include_zero: bool
) -> Envelope[CorrelationData]:
    """Spearman correlation between a country variable (REST Countries) and its recipes (TheMealDB)."""
    if region is not None:
        region = await validate_region(db, region)
    data = await load_cross(db)
    missing = list(data.missing)
    area_sets: dict[str, set[str]] = {}
    if y == "ingredients" and data.area_map:
        area_sets = await q.ingredient_sets_by_area(db, sorted(data.area_map))

    rows: list[tuple[str, dict[str, Any], float, float]] = []
    no_x = no_recipes = 0
    for cca3, doc in data.in_region(region).items():
        recipes = data.recipes_of(cca3)
        if not recipes and not include_zero:
            no_recipes += 1
            continue
        xv = x_value(doc, x)
        if y == "recipes":
            yv: float | None = float(recipes)
        elif y == "ingredients":
            yv = float(len(set().union(*(area_sets.get(a, set()) for a in data.areas_of(cca3)))))
        else:
            yv = stats.per_million(recipes, doc.get("population"))
        if xv is None or yv is None:
            no_x += 1
            continue
        rows.append((cca3, doc, xv, yv))

    if no_recipes:
        missing.append(f"correlation: {no_recipes} countries without recipes excluded (use include_zero=true)")
    if no_x:
        missing.append(f"correlation: {no_x} countries excluded because {X_LABELS[x]} or population is unknown")

    xs, ys = [r[2] for r in rows], [r[3] for r in rows]
    result = stats.spearman(xs, ys)
    x_ranks, y_ranks = stats.average_ranks(xs), stats.average_ranks(ys)
    points = sorted(
        (
            CorrelationPoint(
                cca3=cca3, name=doc.get("name_common", cca3), region=doc.get("region"),
                x=stats.rounded(xv), y=stats.rounded(yv), x_rank=xr, y_rank=yr,  # type: ignore[arg-type]
            )
            for (cca3, doc, xv, yv), xr, yr in zip(rows, x_ranks, y_ranks, strict=True)
        ),
        key=lambda p: p.cca3,
    )
    return Envelope(
        data=CorrelationData(
            x=x,
            y=y,
            rho=stats.rounded(result.rho),
            p_value=stats.rounded(result.p_value),
            n=result.n,
            strength=stats.strength(result.rho),
            interpretation=interpret(result.rho, result.p_value, x, y),
            points=points,
        ),
        meta={"filters": {"x": x, "y": y, "region": region, "include_zero": include_zero}},
        quality=await build_quality(db, BOTH_SOURCES, missing),
    )


# --- GET /analytics/landlocked-seafood ----------------------------------------------------------


async def landlocked_seafood(
    db: AsyncDatabase, region: str | None, params: PageParams
) -> Envelope[LandlockedSeafoodData]:
    """Share of fish or seafood recipes in landlocked countries and in coastal countries."""
    if region is not None:
        region = await validate_region(db, region)
    seafood = await q.seafood_by_area(db)
    data = await load_cross(db, {area: total for area, (total, _) in seafood.items()})
    scope = data.in_region(region)

    def seafood_of(areas: Iterable[str]) -> int:
        """Fish or seafood recipes of a set of areas."""
        return sum(seafood.get(area, (0, 0))[1] for area in areas)

    def group(landlocked: bool) -> tuple[SeafoodGroup, int, int]:
        """Statistics of a group and its totals (recipes, fish or seafood ones)."""
        members = {c for c, doc in scope.items() if bool(doc.get("landlocked")) == landlocked}
        areas = data.areas_in(members)
        recipes, fish = data.recipes_of_group(members), seafood_of(areas)
        return (
            SeafoodGroup(
                countries=len(members),
                countries_with_recipes=sum(1 for c in members if data.recipes_of(c)),
                recipes=recipes,
                seafood_recipes=fish,
                seafood_share=stats.share(fish, recipes),
            ),
            fish,
            recipes,
        )

    landlocked, l_fish, l_total = group(True)
    coastal, c_fish, c_total = group(False)
    # With the counts, not with the already rounded proportions
    both = bool(l_total and c_total)
    l_share, c_share = (l_fish / l_total, c_fish / c_total) if both else (0.0, 0.0)
    summary = SeafoodSummary(
        landlocked=landlocked,
        coastal=coastal,
        difference_pp=stats.rounded((l_share - c_share) * 100) if both else None,
        ratio=stats.rounded(l_share / c_share) if both and c_share else None,
        p_value=stats.rounded(stats.two_proportion_p_value(l_fish, l_total, c_fish, c_total)),
    )
    missing = list(data.missing)
    if not l_total:
        missing.append("landlocked-seafood: no recipes from landlocked countries; comparison not possible")

    items = []
    for cca3, doc in scope.items():
        recipes = data.recipes_of(cca3)
        if recipes:
            fish = seafood_of(data.areas_of(cca3))
            items.append(
                SeafoodCountry(
                    cca3=cca3, name=doc.get("name_common", cca3), region=doc.get("region"),
                    landlocked=bool(doc.get("landlocked")), recipes=recipes, seafood_recipes=fish,
                    seafood_share=stats.share(fish, recipes),
                )
            )
    items.sort(key=lambda c: (-(c.seafood_share or 0), -c.recipes, c.cca3))
    page, meta = paginate(items, params)
    return Envelope(
        data=LandlockedSeafoodData(summary=summary, items=page),
        meta=page_meta(meta, region=region),
        quality=await build_quality(db, BOTH_SOURCES, missing),
    )
