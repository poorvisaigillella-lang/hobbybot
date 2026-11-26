"""Autocomplete search, picking results into My Interests, showcase images and the schema upgrade.
Outside APIs are replaced with fixed sample responses so tests run offline."""
import pytest
from sqlalchemy import inspect, text

from app.db.database import build_engine
from app.db.init_db import init_db
from app.routers import search as search_router
from app.services.external import providers
from app.services.external.genres import derive_from_text, normalize_genres
from app.services.external.search import remember

WEDNESDAY = providers.result(
    source="wiki", external_id="Wednesday (TV series)", category="series", title="Wednesday", year=2022,
    subtitle="American supernatural mystery television series", genres=["supernatural", "mystery", "comedy"],
    tags=["school", "murder"], description="Wednesday Addams investigates a murder mystery at her new school.",
    image_url="https://static.tvmaze.com/uploads/images/original_untouched/586/1466410.jpg",
)
AVATAR = providers.result(source="wiki", external_id="Avatar (2009 film)", category="movie", title="Avatar",
                          year=2009, genres=["sci-fi"], image_url="https://upload.wikimedia.org/a.jpg")
INTERSTELLAR_WIKI = providers.result(source="wiki", external_id="Interstellar (film)", category="movie",
                                     title="Interstellar", year=2014, genres=["sci-fi"],
                                     image_url="https://upload.wikimedia.org/i.jpg")


@pytest.fixture
def fake_apis(monkeypatch):
    calls = []

    async def fake_search(group, query):
        calls.append((group, query))
        results = [r for r in (WEDNESDAY, AVATAR, INTERSTELLAR_WIKI) if r["title"].lower().startswith(query.lower()[:2])]
        for r in results:
            remember(r)
        return [dict(r, extra=dict(r["extra"])) for r in results], True

    monkeypatch.setattr(search_router, "external_search", fake_search)
    return calls


def test_search_merges_catalog_and_outside_results(client, auth, fake_apis):
    body = client.get("/api/search", params={"category": "watch", "q": "In"}, headers=auth).json()
    titles = [r["title"] for r in body["results"]]
    # Catalog "Inception"/"Interstellar" come first; Wikipedia's Interstellar is hidden as a duplicate
    assert titles[:2] == ["Inception", "Interstellar"]
    assert titles.count("Interstellar") == 1
    assert body["results"][0]["source"] == "catalog" and body["results"][0]["content_id"]


def test_select_outside_result_imports_it_once(client, auth, fake_apis):
    client.get("/api/search", params={"category": "watch", "q": "Wedn"}, headers=auth)
    added = client.post("/api/interests/select", json={"key": WEDNESDAY["key"], "rating": 5}, headers=auth)
    assert added.status_code == 201, added.text
    entry = added.json()
    assert entry["title"] == "Wednesday" and entry["rating"] == 5
    assert entry["image_url"].startswith("https://") and entry["year"] == 2022
    assert "mystery" in entry["genres"]

    # Duplicate is refused
    again = client.post("/api/interests/select", json={"key": WEDNESDAY["key"]}, headers=auth)
    assert again.status_code == 409

    # The imported title is now a catalog item: it shows up in Explore and links in later searches
    explore = client.get("/api/content", params={"q": "wednesday"}, headers=auth).json()
    assert explore["total"] == 1 and explore["items"][0]["image_url"]
    later = client.get("/api/search", params={"category": "watch", "q": "Wedn"}, headers=auth).json()
    assert later["results"][0]["content_id"] == entry["content_id"]


def test_selecting_wikipedia_duplicate_links_existing_catalog_item(client, auth, fake_apis):
    remember(INTERSTELLAR_WIKI)
    entry = client.post("/api/interests/select", json={"key": INTERSTELLAR_WIKI["key"]}, headers=auth).json()
    catalog = client.get("/api/content", params={"q": "interstellar", "category": "movie"}, headers=auth).json()
    assert catalog["total"] == 1 and entry["content_id"] == catalog["items"][0]["id"]


def test_select_catalog_item_and_expired_key(client, auth, fake_apis):
    item = client.get("/api/content", params={"q": "Dark", "category": "series"}, headers=auth).json()["items"][0]
    assert client.post("/api/interests/select", json={"content_id": item["id"]}, headers=auth).status_code == 201
    assert client.post("/api/interests/select", json={"key": "wiki:never-searched"}, headers=auth).status_code == 410
    assert client.post("/api/interests/select", json={}, headers=auth).status_code == 422


def test_outside_api_failure_is_reported_not_crashing(client, auth, monkeypatch):
    async def broken(group, query):
        return [], False

    monkeypatch.setattr(search_router, "external_search", broken)
    body = client.get("/api/search", params={"category": "watch", "q": "Inter"}, headers=auth).json()
    assert body["external_ok"] is False and body["message"]
    assert [r["title"] for r in body["results"]] == ["Interstellar"]  # catalog still works


def test_search_requires_login_and_valid_category(client, auth):
    assert client.get("/api/search", params={"category": "watch", "q": "av"}).status_code == 401
    assert client.get("/api/search", params={"category": "podcast", "q": "av"}, headers=auth).status_code == 422


def test_wednesday_drives_mystery_recommendations(client, auth, fake_apis):
    """The example from the brief: Stranger Things + Dark + Wednesday -> mystery / thriller / sci-fi picks."""
    for title in ["Stranger Things", "Dark"]:
        item = client.get("/api/content", params={"q": title, "category": "series"}, headers=auth).json()["items"][0]
        client.post("/api/interests/select", json={"content_id": item["id"], "rating": 5}, headers=auth)
    client.get("/api/search", params={"category": "watch", "q": "Wedn"}, headers=auth)
    client.post("/api/interests/select", json={"key": WEDNESDAY["key"], "rating": 5}, headers=auth)

    recs = client.get("/api/recommendations", params={"category": "series"}, headers=auth).json()["items"]
    titles = [r["item"]["title"] for r in recs]
    assert not {"Stranger Things", "Dark", "Wednesday"} & set(titles)
    top_genres = {g for r in recs[:3] for g in r["item"]["genres"]}
    assert top_genres & {"mystery", "thriller", "sci-fi", "supernatural"}


def test_language_preference_and_reason(client, auth):
    client.put("/api/profile", json={"preferences": {"languages": ["Hindi"], "favorite_categories": ["movie"]}},
               headers=auth)
    recs = client.get("/api/recommendations", params={"category": "movie"}, headers=auth).json()
    assert recs["personalized"] is True
    assert recs["items"][0]["item"]["title"] in {"3 Idiots", "Dangal"}
    assert "Hindi" in recs["items"][0]["reason"]


def test_showcase_is_public(client):
    body = client.get("/api/content-showcase").json()
    assert set(body) >= {"categories", "hobbies"}


def test_genre_normalisation():
    assert normalize_genres(["Science Fiction", "Sci-Fi & Fantasy", "Mystery"]) == ["sci-fi", "fantasy", "mystery"]
    assert normalize_genres(["Fiction / Science Fiction / General", "Accessible book"], strict=True) == ["sci-fi"]
    genres, tags = derive_from_text("2022 American supernatural mystery television series set at a boarding school")
    assert genres == ["supernatural", "mystery"] and "boarding school" in tags


def test_schema_upgrade_adds_columns_to_old_database(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as conn:  # a v1.0 content table without source / external_id
        conn.execute(text("CREATE TABLE content_items (id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL, "
                          "category VARCHAR(20) NOT NULL, description TEXT NOT NULL, genres JSON NOT NULL, "
                          "tags JSON NOT NULL, creator VARCHAR(200), year INTEGER, image_url VARCHAR(500), "
                          "extra JSON NOT NULL, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)"))
        conn.execute(text("INSERT INTO content_items VALUES (1,'Old','movie','', '[]','[]',NULL,NULL,NULL,'{}',"
                          "CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"))
    init_db(engine)
    columns = {c["name"] for c in inspect(engine).get_columns("content_items")}
    assert {"source", "external_id"} <= columns
    with engine.connect() as conn:
        assert conn.execute(text("SELECT source FROM content_items WHERE id=1")).scalar() == "catalog"


def test_image_cache_only_allows_known_image_hosts(client):
    from app.routers.images import allowed
    assert allowed("https://upload.wikimedia.org/wikipedia/en/b/bc/Interstellar_film_poster.jpg")
    assert allowed("https://is1-ssl.mzstatic.com/image/thumb/a.jpg/400x400bb.jpg")
    assert allowed("https://ia800100.us.archive.org/view_archive.php?x=1")
    assert not allowed("http://upload.wikimedia.org/x.jpg")          # must be https
    assert not allowed("https://evil.example.com/upload.wikimedia.org.jpg")
    assert not allowed("https://127.0.0.1:8000/api/health")
    assert client.get("/api/image", params={"u": "https://127.0.0.1:8000/api/health"}).status_code == 400
