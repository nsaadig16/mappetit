"""ETL with TheMealDB mocked (respx): idempotency, retries, 4xx is not retried."""
import httpx
import pytest
import respx

from app.config import settings
from app.database import db
from app.ingestion import http_client
from app.ingestion.models import MEALS
from app.ingestion.sources.mealdb import MealDbETL, normalize_ingredient

URL = f"{settings.mealdb_base_url.rstrip('/')}/search.php"


def meal(meal_id: str, name: str, **extra) -> dict:
    """Recipe with the source's shape (20 ingredient columns, empty ones included)."""
    raw = {
        "idMeal": meal_id,
        "strMeal": name,
        "strCategory": "Seafood",
        "strArea": "Spanish",
        "strMealThumb": "https://www.themealdb.com/images/media/meals/x.jpg",
        "strTags": "Paella, Rice,",
        **{f"strIngredient{i}": "" for i in range(1, 21)},
        **{f"strMeasure{i}": None for i in range(1, 21)},
    }
    raw.update(strIngredient1=" Olive  Oil ", strMeasure1="2 tbs", strIngredient2="Rice",
               strIngredient3="olive oil")
    raw.update(extra)
    return raw


@pytest.fixture(autouse=True)
def fast(monkeypatch: pytest.MonkeyPatch) -> None:
    """No waits (neither backoff nor the 1 request/s limit) and only two letters per run."""
    monkeypatch.setattr(http_client, "_wait", lambda state: 0)
    monkeypatch.setattr(settings, "mealdb_min_interval_seconds", 0.0)
    monkeypatch.setattr(MealDbETL, "letters", "ab")


def by_letter(meals_by_letter: dict[str, list[dict] | None]):
    """search.php response by the `f` parameter; letters without recipes -> {"meals": null}."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"meals": meals_by_letter.get(request.url.params["f"])})

    return handler


# --- No DB ------------------------------------------------------------------------------------


def test_normalize_ingredient() -> None:
    """Lowercase and normalized spaces; empty or null -> None."""
    assert normalize_ingredient("  Olive   OIL ") == "olive oil"
    assert normalize_ingredient("") is None
    assert normalize_ingredient(None) is None


def test_transform_meal() -> None:
    """idMeal to int, ingredients without empty or repeated ones, tags as a list."""
    doc = MealDbETL().transform(meal("52772", "Paella"))
    assert doc.id == 52772
    assert [i.name for i in doc.ingredients] == ["olive oil", "rice"]
    assert doc.ingredients[0].measure == "2 tbs"
    assert doc.tags == ["Paella", "Rice"]


# Steps one per line, only web links, and the country is used when there is no area.
def test_transform_text_links_and_country() -> None:
    doc = MealDbETL().transform(
        meal("1", "Larb", strArea=None, strCountry="Laos", strInstructions=" Mix  well.\r\n\r\nServe. ",
             strYoutube="https://www.youtube.com/watch?v=x", strSource="javascript:alert(1)")
    )
    assert doc.area == "Laos"
    assert doc.instructions == "Mix well.\nServe."
    assert doc.youtube_url == "https://www.youtube.com/watch?v=x"
    assert doc.source_url is None


def test_transform_uses_country_when_area_is_missing() -> None:
    """Without strArea, strCountry is used; if there is strArea, it takes priority; with neither, None."""
    etl = MealDbETL()
    assert etl.transform(meal("1", "Feijoada", strArea=None, strCountry="Brazil")).area == "Brazil"
    assert etl.transform(meal("2", "Paella", strCountry="Spain")).area == "Spanish"
    assert etl.transform(meal("3", "Soup", strArea="", strCountry=None)).area is None


@respx.mock
async def test_null_meals_is_an_empty_batch() -> None:
    """`{"meals": null}` is a letter without recipes, not an error."""
    respx.get(URL).mock(side_effect=by_letter({"a": [meal("1", "Arrabbiata")]}))
    batches = [batch async for batch in MealDbETL().extract()]
    assert [len(b) for b in batches] == [1, 0]


@respx.mock
async def test_extract_retries_transient_error() -> None:
    """A 503 on one letter is retried and the extraction continues."""
    route = respx.get(URL)
    route.side_effect = [
        httpx.Response(503),
        httpx.Response(200, json={"meals": [meal("1", "Arrabbiata")]}),
        httpx.Response(200, json={"meals": None}),
    ]
    batches = [batch async for batch in MealDbETL().extract()]
    assert [len(b) for b in batches] == [1, 0]
    assert route.call_count == 3


# --- With DB (conftest.py fixtures) -----------------------------------------------------------


@respx.mock
def test_run_is_idempotent_and_keeps_first_seen(client) -> None:
    """The second run neither duplicates nor rewrites, and `first_seen_at` does not change."""
    respx.get(URL).mock(side_effect=by_letter({"a": [meal("1", "Arrabbiata")], "b": [meal("2", "Bread")]}))

    first = client.portal.call(MealDbETL().run, "manual")
    seen = client.portal.call(db[MEALS].find_one, {"_id": 1})["first_seen_at"]
    second = client.portal.call(MealDbETL().run, "manual")

    assert (first.status, first.fetched, first.stored) == ("success", 2, 2)
    assert (second.status, second.stored) == ("success", 0)
    assert client.portal.call(db[MEALS].count_documents, {}) == 2
    assert client.portal.call(db[MEALS].find_one, {"_id": 1})["first_seen_at"] == seen


@respx.mock
def test_invalid_record_is_skipped(client) -> None:
    """A recipe without idMeal is dropped and the rest are loaded."""
    respx.get(URL).mock(side_effect=by_letter({"a": [meal("1", "Arrabbiata"), {"strMeal": "No id"}]}))

    run = client.portal.call(MealDbETL().run, "manual")

    assert (run.status, run.fetched, run.stored, run.skipped) == ("success", 2, 1, 1)
