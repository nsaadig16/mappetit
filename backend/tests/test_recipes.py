"""GET /recipes: filters, text search, pagination, detail and permissions."""
import pytest

from app.database import db


@pytest.fixture
def headers(client):
    user = {"username": "cook", "password": "cook-pass-123"}
    client.post("/auth/register", json=user)
    client.portal.call(db.countries.insert_one, {"_id": "ESP", "name_common": "Spain", "region": "Europe"})
    client.portal.call(db.countries.insert_one, {"_id": "ITA", "name_common": "Italy", "region": "Europe"})
    client.portal.call(db.area_country_map.insert_one, {"area": "Spanish", "cca3": "ESP"})
    meals = [("Paella", "Spanish", "Seafood"), ("Tortilla (classic)", "Spanish", "Side"), ("Mystery", None, "Side")]
    client.portal.call(
        db.meals.insert_many,
        [{"_id": i, "name": n, "area": a, "category": c, "thumbnail_url": None, "tags": [],
          "ingredients": [{"name": "salt", "measure": None}]} for i, (n, a, c) in enumerate(meals, 1)],
    )
    return {"Authorization": f"Bearer {client.post('/auth/login', json=user).json()['access_token']}"}


def names(response):
    assert response.status_code == 200
    return [r["name"] for r in response.json()["data"]]


def test_recipes_need_login(client):
    assert client.get("/recipes").status_code == 401
    assert client.get("/recipes/1").status_code == 401


def test_list_filters_and_pages(client, headers):
    assert names(client.get("/recipes", headers=headers)) == ["Mystery", "Paella", "Tortilla (classic)"]
    assert names(client.get("/recipes?country=esp", headers=headers)) == ["Paella", "Tortilla (classic)"]
    assert names(client.get("/recipes?country=ESP&category=side", headers=headers)) == ["Tortilla (classic)"]
    assert names(client.get("/recipes?country=ITA", headers=headers)) == []
    second = client.get("/recipes?limit=2&page=2", headers=headers)
    assert names(second) == ["Tortilla (classic)"]
    assert second.json()["meta"]["total"] == 3


# The special characters of a regular expression are searched as plain text.
def test_search_is_plain_text(client, headers):
    assert names(client.get("/recipes", params={"q": "PAELL"}, headers=headers)) == ["Paella"]
    assert names(client.get("/recipes", params={"q": "(classic)"}, headers=headers)) == ["Tortilla (classic)"]
    assert names(client.get("/recipes", params={"q": ".*"}, headers=headers)) == []


@pytest.mark.parametrize("query", ["country=XXX", "country=E1P", "category=nope", "area=nope", "limit=101"])
def test_invalid_filters_give_400(client, headers, query):
    response = client.get(f"/recipes?{query}", headers=headers)
    assert response.status_code == 400
    assert response.json()["error"]["details"][0]["field"] == query.split("=")[0]


def test_detail(client, headers):
    recipe = client.get("/recipes/1", headers=headers).json()
    assert recipe["countries"] == [{"cca3": "ESP", "name": "Spain"}]
    assert recipe["ingredients"] == [{"name": "salt", "measure": None}]
    assert client.get("/recipes/3", headers=headers).json()["countries"] == []
    assert client.get("/recipes/999", headers=headers).status_code == 404
    assert client.get("/recipes/abc", headers=headers).status_code == 400
