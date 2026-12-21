"""Two analytics endpoints + pure functions (Jaccard, Spearman, series) and the area -> country mapping."""
from datetime import UTC, date, datetime, timedelta

import pytest

from app.analytics import stats
from app.database import db
from app.ingestion.mapping import map_areas, rebuild_area_map
from app.ingestion.models import COUNTRIES, ETL_RUNS, MEALS

# --- Pure functions (no DB) -------------------------------------------------------------------


def test_jaccard() -> None:
    """|A ∩ B| / |A ∪ B|; two empty sets are 0."""
    assert stats.jaccard({"a", "b", "c"}, {"b", "c", "d"}) == 0.5
    assert stats.jaccard({"a"}, {"a"}) == 1.0
    assert stats.jaccard(set(), set()) == 0.0


def test_spearman_with_ties_and_edge_cases() -> None:
    """Mean ranks for ties; perfect monotonic relation = 1; fewer than 3 points or constant = None."""
    assert stats.average_ranks([10, 20, 20, 30]) == [1.0, 2.5, 2.5, 4.0]
    perfect = stats.spearman([1, 2, 3, 4, 5], [1, 4, 9, 16, 25])  # Not linear but monotonic
    assert perfect.rho == 1.0 and perfect.p_value == 0.0
    inverse = stats.spearman([1, 2, 3, 4], [8, 6, 4, 2])
    assert inverse.rho == -1.0
    assert stats.spearman([1, 2], [3, 4]).rho is None
    assert stats.spearman([1, 2, 3], [5, 5, 5]).rho is None
    partial = stats.spearman([1, 2, 3, 4, 5, 6], [2, 1, 4, 3, 6, 5])
    assert partial.rho == pytest.approx(0.8286, abs=1e-4)
    assert 0 < partial.p_value < 0.05
    assert stats.strength(0.05) == "negligible" and stats.strength(-0.6) == "strong"


def test_seafood_regex_ignores_sauces() -> None:
    """Fish and seafood by whole word; the sauces (fish sauce, oyster sauce) do not count."""
    assert stats.is_seafood_ingredient("salmon")
    assert stats.is_seafood_ingredient("king prawns")
    assert stats.is_seafood_ingredient("white fish fillets")
    assert not stats.is_seafood_ingredient("fish sauce")
    assert not stats.is_seafood_ingredient("oyster sauce")
    assert not stats.is_seafood_ingredient("codlings")  # Whole word, not prefix


def test_align_series_fills_gaps_and_marks_unknown_periods() -> None:
    """Periods without recipes are 0; those before the first ingestion, None."""
    starts = stats.periods(date(2026, 11, 30), date(2026, 12, 20), "week")
    assert starts == [date(2026, 11, 30), date(2026, 12, 7), date(2026, 12, 14)]
    series = stats.align_series(starts, {date(2026, 12, 7): 5}, baseline=0, first_data=date(2026, 12, 9), unit="week")
    assert series == [(date(2026, 11, 30), None, None), (date(2026, 12, 7), 5, 5), (date(2026, 12, 14), 0, 5)]
    assert stats.periods(date(2026, 11, 15), date(2027, 1, 3), "month") == [
        date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)
    ]


def test_map_areas_by_demonym_name_manual_and_shared() -> None:
    """Manual table, demonym, country name, shared demonyms and areas without a country."""

    def country(name: str, demonym: str) -> dict[str, str]:
        return {"name_common": name, "name_official": f"Republic of {name}", "demonym": demonym}

    countries = {
        "ITA": country("Italy", "Italian"),
        "DMA": country("Dominica", "Dominican"),
        "DOM": country("Dominican Republic", "Dominican"),
        "ARG": country("Argentina", "Argentine"),
        "FRA": country("France", "French"),
        "USA": country("United States", "American"),
    }
    mapping = map_areas(
        ["italian", "Dominican", "Argentinian", "France", "United States", "Unknown", "Martian"], countries
    )
    assert mapping.mapped["italian"] == [("ITA", "demonym")]
    assert mapping.mapped["Dominican"] == [("DMA", "manual"), ("DOM", "manual")]
    assert mapping.mapped["Argentinian"] == [("ARG", "manual")]
    assert mapping.mapped["France"] == [("FRA", "name")]
    assert mapping.mapped["United States"] == [("USA", "name")]
    assert mapping.unmapped == ["Martian", "Unknown"]


# --- Endpoints (against the replica set) ------------------------------------------------------

COUNTRY_DOCS = [
    # cca3, name, region, population, area, landlocked, borders, demonym
    ("ITA", "Italy", "Europe", 59_000_000, 301_000.0, False, ["FRA", "AUT", "CHE"], "Italian"),
    ("FRA", "France", "Europe", 68_000_000, 551_000.0, False, ["ITA", "ESP", "CHE"], "French"),
    ("ESP", "Spain", "Europe", 48_000_000, 506_000.0, False, ["FRA"], "Spanish"),
    ("CHE", "Switzerland", "Europe", 9_000_000, 41_000.0, True, ["ITA", "FRA", "AUT"], "Swiss"),
    ("AUT", "Austria", "Europe", 9_000_000, 84_000.0, True, ["ITA", "CHE"], "Austrian"),
    ("JPN", "Japan", "Asia", 124_000_000, 378_000.0, False, [], "Japanese"),
    ("THA", "Thailand", "Asia", 70_000_000, 513_000.0, False, [], "Thai"),
]

# area, category, ingredients
MEAL_DOCS = [
    ("Italian", "Pasta", ["pasta", "tomato", "olive oil", "garlic"]),
    ("Italian", "Seafood", ["pasta", "prawns", "garlic"]),
    ("Italian", "Dessert", ["sugar", "eggs", "mascarpone"]),
    ("French", "Beef", ["beef", "garlic", "butter", "olive oil"]),
    ("French", "Seafood", ["mussels", "butter", "white wine"]),
    ("Spanish", "Seafood", ["rice", "prawns", "olive oil", "garlic"]),
    ("Swiss", "Vegetarian", ["cheese", "potatoes", "white wine"]),
    ("Japanese", "Seafood", ["salmon", "rice", "soy sauce"]),
    ("Japanese", "Chicken", ["chicken", "soy sauce", "rice"]),
    ("Thai", "Chicken", ["chicken", "fish sauce", "garlic"]),  # fish sauce is not fish
    ("Unknown", "Miscellaneous", ["salt"]),
]


@pytest.fixture
def user_headers(client) -> dict[str, str]:
    """Header of a normal user registered through the API."""
    client.post("/auth/register", json={"username": "analyst", "password": "analyst-pass-123"})
    token = client.post("/auth/login", json={"username": "analyst", "password": "analyst-pass-123"}).json()
    return {"Authorization": f"Bearer {token['access_token']}"}


@pytest.fixture
def seeded(client) -> None:
    """Countries, recipes, area mapping and one successful run of each ETL."""
    now = datetime.now(UTC)
    countries = [
        {"_id": c, "name_common": n, "name_official": n, "region": r, "population": p, "area": a,
         "landlocked": ll, "borders": b, "demonym": d}
        for c, n, r, p, a, ll, b, d in COUNTRY_DOCS
    ]
    meals = [
        {"_id": i, "name": f"Meal {i}", "area": area, "category": cat,
         "ingredients": [{"name": n, "measure": None} for n in ingredients],
         "first_seen_at": now - timedelta(days=3)}
        for i, (area, cat, ingredients) in enumerate(MEAL_DOCS, start=1)
    ]
    client.portal.call(db[COUNTRIES].insert_many, countries)
    client.portal.call(db[MEALS].insert_many, meals)
    client.portal.call(rebuild_area_map, db, now)
    for source in ("mealdb", "countries"):
        client.portal.call(
            db[ETL_RUNS].insert_one,
            {"source": source, "trigger": "scheduled", "status": "success", "started_at": now - timedelta(hours=1),
             "finished_at": now - timedelta(minutes=59), "fetched": 1, "stored": 1, "skipped": 0, "error": None},
        )


def test_analytics_require_authentication(client) -> None:
    """Without a token, 401 with the single error format."""
    response = client.get("/analytics/coverage")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_coverage_by_country_and_region(client, user_headers, seeded) -> None:
    """Recipes per country (with the mapping) and per region; the Unknown area appears in `quality.missing`."""
    response = client.get("/analytics/coverage", params={"min_recipes": 1}, headers=user_headers)
    assert response.status_code == 200
    body = response.json()
    rows = {r["cca3"]: r for r in body["data"]["items"]}
    assert rows["ITA"]["recipes"] == 3 and rows["ITA"]["areas"] == ["Italian"]
    assert rows["ITA"]["recipes_per_million"] == pytest.approx(3 / 59, abs=1e-4)  # The API rounds to 4 decimals
    assert "AUT" not in rows  # 0 recipes < min_recipes
    assert body["data"]["summary"]["total_recipes"] == 11
    assert body["data"]["summary"]["mapped_recipes"] == 10
    assert body["quality"]["degraded"] is False
    assert any("Unknown (1)" in m for m in body["quality"]["missing"])

    regions = client.get("/analytics/coverage", params={"group_by": "region"}, headers=user_headers).json()
    by_region = {r["region"]: r for r in regions["data"]["items"]}
    assert by_region["Europe"]["recipes"] == 7
    assert by_region["Asia"]["countries_with_recipes"] == 2


def test_landlocked_seafood_compares_groups(client, user_headers, seeded) -> None:
    """Seafood = Seafood category or a fish ingredient; Thai fish sauce does not count."""
    body = client.get("/analytics/landlocked-seafood", headers=user_headers).json()
    summary = body["data"]["summary"]
    assert summary["landlocked"]["recipes"] == 1 and summary["landlocked"]["seafood_recipes"] == 0
    assert summary["coastal"]["recipes"] == 9 and summary["coastal"]["seafood_recipes"] == 4
    assert summary["difference_pp"] == pytest.approx(-44.4444, abs=1e-3)
    thai = next(c for c in body["data"]["items"] if c["cca3"] == "THA")
    assert thai["seafood_recipes"] == 0


def test_similarity_and_neighbours(client, user_headers, seeded) -> None:
    """Symmetric matrix with diagonal 1; neighbouring pairs are separated from non-neighbouring ones."""
    body = client.get(
        "/analytics/similarity", params={"areas": "Italian,French,Spanish", "min_recipes": 1}, headers=user_headers
    ).json()
    matrix = body["data"]["matrix"]
    assert [a["area"] for a in body["data"]["areas"]] == ["French", "Italian", "Spanish"]
    assert all(matrix[i][i] == 1.0 for i in range(3))
    assert matrix[0][1] == matrix[1][0]

    body = client.get(
        "/analytics/neighbours", params={"region": "europe", "min_recipes": 1}, headers=user_headers
    ).json()
    summary = body["data"]["summary"]
    assert body["meta"]["filters"]["region"] == "Europe"  # The canonical value is returned
    assert summary["countries"] == 4  # Austria has no recipes
    assert summary["neighbours"]["pairs"] + summary["non_neighbours"]["pairs"] == 6
    assert {(p["a"]["cca3"], p["b"]["cca3"]) for p in body["data"]["items"]} >= {("FRA", "ITA"), ("ESP", "FRA")}


def test_correlation_and_growth(client, user_headers, seeded) -> None:
    """Spearman with the points for the chart; the growth series has all the periods."""
    body = client.get("/analytics/correlation", params={"x": "population", "y": "recipes"}, headers=user_headers).json()
    assert body["data"]["n"] == 6
    assert len(body["data"]["points"]) == 6
    assert -1 <= body["data"]["rho"] <= 1
    assert any("without recipes excluded" in m for m in body["quality"]["missing"])

    today = datetime.now(UTC).date()
    body = client.get(
        "/analytics/catalog/growth",
        params={"from": (today - timedelta(days=6)).isoformat(), "to": today.isoformat(), "granularity": "day"},
        headers=user_headers,
    ).json()
    items = body["data"]["items"]
    assert len(items) == 7
    assert items[0]["new_recipes"] is None  # Before the first ingestion
    assert items[3]["new_recipes"] == 11 and items[-1]["cumulative"] == 11
    assert any("no data before" in m for m in body["quality"]["missing"])


def test_top_ingredients_filters_and_pagination(client, user_headers, seeded) -> None:
    """Cross filter by region, pagination and stable ranking."""
    body = client.get(
        "/analytics/ingredients/top", params={"region": "Europe", "limit": 2}, headers=user_headers
    ).json()
    assert body["data"]["recipes"] == 7
    assert body["data"]["items"][0] == {"rank": 1, "ingredient": "garlic", "recipes": 4, "share": pytest.approx(4 / 7, abs=1e-4)}
    assert body["meta"]["page"] == 1 and body["meta"]["limit"] == 2
    assert set(body["quality"]["sources"]) == {"mealdb", "countries"}


@pytest.mark.parametrize(
    ("path", "params", "field"),
    [
        ("/analytics/coverage", {"region": "Atlantis"}, "region"),
        ("/analytics/ingredients/top", {"limit": 500}, "limit"),
        ("/analytics/similarity", {"areas": "Italian"}, "areas"),
        ("/analytics/correlation", {"x": "gdp"}, "x"),
        ("/analytics/catalog/growth", {"from": "2026-12-10", "to": "2026-12-01"}, "from"),
    ],
)
def test_invalid_parameters_are_400(client, user_headers, seeded, path, params, field) -> None:
    """Any invalid parameter gives 400 VALIDATION_ERROR and says which field fails."""
    response = client.get(path, params=params, headers=user_headers)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert any(d["field"] == field for d in error["details"])


def test_empty_database_is_degraded_not_an_error(client, user_headers) -> None:
    """Without data: 200, empty lists, `degraded` and the reason in `missing`."""
    body = client.get("/analytics/coverage", headers=user_headers).json()
    assert body["data"]["items"] == []
    assert body["quality"]["degraded"] is True
    assert "mealdb: no recipes stored yet" in body["quality"]["missing"]
