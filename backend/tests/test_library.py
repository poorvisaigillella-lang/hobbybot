"""Library: API data mapping, duplicate handling, every filter and sort, paging, online search, harvest resume
and 'Add to my interests'. Outside APIs are replaced by fixed sample data, so the tests run offline."""
import asyncio
from datetime import date

import pytest
from sqlalchemy.orm import sessionmaker

from app.models.library import LibraryItem, LibrarySync
from app.services.library import harvest, sources
from app.services.library.harvest import upsert

THIS_YEAR = date.today().year


def movie(external_id, title, year, genres, language, rating, popularity=5.0, released=None):
    rec = sources.record("movie", "cinemeta", external_id, title, year, genres=genres, language=language,
                         rating=rating, popularity=popularity, release_date=released, description=f"About {title}.",
                         image_url=f"https://images.metahub.space/poster/medium/{external_id}/img", extra={})
    return rec


SAMPLE_MOVIES = [
    movie("tt1", "Parasite", 2019, ["Comedy", "Drama", "Thriller"], "Korean", 8.5, 42),
    movie("tt2", "Memories of Murder", 2003, ["Crime", "Drama", "Thriller"], "Korean", 8.1, 12),
    movie("tt3", "Decision to Leave", 2022, ["Crime", "Mystery", "Thriller"], "Korean", 7.2, 9),
    movie("tt4", "The Wailing", 2016, ["Horror", "Mystery", "Thriller"], "Korean", 7.4, 8),
    movie("tt5", "Train to Busan", 2016, ["Action", "Horror", "Thriller"], "Korean", 7.6, 20),
    movie("tt6", "Dangal", 2016, ["Action", "Biography", "Drama"], "Hindi", 8.3, 15),
    movie("tt7", "Drishyam", 2013, ["Crime", "Drama", "Thriller"], "Malayalam", 8.3, 4),
    movie("tt8", "Inception", 2010, ["Action", "Sci-Fi", "Thriller"], "English", 8.8, 60),
    movie("tt9", "Amélie", 2001, ["Comedy", "Romance"], "French", 8.3, 18),
    movie("tt10", "Unrated Thriller", 2018, ["Thriller"], "Korean", None, 1.5),
    movie("tt11", "Obscure Gem", 2021, ["Drama"], "English", 9.7, 0.1),  # high rating, almost no viewers
    movie("tt12", "Zodiac", 2007, ["Crime", "Mystery", "Thriller"], "English", 7.7, 25),
]


@pytest.fixture
def library(engine):
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as db:
        upsert(db, [dict(m) for m in SAMPLE_MOVIES])
        upsert(db, [
            sources.record("series", "tvmaze", 1, "Squid Game", 2021, genres=["Drama", "Thriller"], language="Korean",
                           rating=7.9, platform="Netflix", popularity=99, description="", extra={}),
            sources.record("series", "tvmaze", 2, "Panchayat", 2020, genres=["Comedy", "Drama"], language="Hindi",
                           rating=8.6, platform="Prime Video", popularity=90, description="", extra={}),
            sources.record("series", "tvmaze", 3, "Dark", 2017, genres=["Drama", "Mystery", "Sci-Fi"], language="German",
                           rating=8.2, platform="Netflix", popularity=99, description="", extra={}),
            sources.record("series", "tvmaze", 4, "The Office", 2005, genres=["Comedy", "Sitcom"], language="English",
                           rating=8.4, platform="NBC", popularity=100, description="", extra={}),
        ])
        upsert(db, [
            sources.record("book", "openlibrary", "OL1W", "The White Tiger", 2008, genres=["Fiction", "Indian Writing"],
                           language="English", rating=3.7, rating_scale=5, author="Aravind Adiga", popularity=300,
                           description="", extra={"work": "/works/OL1W"}),
            sources.record("book", "openlibrary", "OL2W", "Atomic Habits", 2018, genres=["Self-help", "Personal Development"],
                           language="English", rating=4.3, rating_scale=5, author="James Clear", popularity=900,
                           description="", extra={"work": "/works/OL2W"}),
            sources.record("book", "openlibrary", "OL3W", "Five Point Someone", 2004, genres=["Fiction", "Indian Writing"],
                           language="English", rating=None, rating_scale=5, author="Chetan Bhagat", popularity=150,
                           description="", extra={"work": "/works/OL3W"}),
            sources.record("book", "openlibrary", "OL4W", "Gone Girl", 2012, genres=["Thriller", "Mystery"],
                           language="English", rating=4.1, rating_scale=5, author="Gillian Flynn", popularity=700,
                           description="", extra={"work": "/works/OL4W"}),
        ])
    return Session


@pytest.fixture(autouse=True)
def no_online(monkeypatch):
    """By default the 'search online' step finds nothing new (tests that need it replace it)."""
    async def offline(db, kind, query):
        return True
    monkeypatch.setattr(harvest, "online_search", offline)


def browse(client, kind="movie", **params):
    response = client.get(f"/api/library/{kind}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def titles(body):
    return [i["title"] for i in body["items"]]


# ---------------------------------------------------------------- mapping from the APIs
def test_cinemeta_mapping_and_date_range():
    meta = {"id": "tt8108198", "type": "movie", "name": "Andhadhun", "year": "2018", "released": "2018-10-05T00:00:00.000Z",
            "genres": ["Crime", "Music", "Thriller"], "imdbRating": "8.2", "country": "India", "director": [" Sriram Raghavan"],
            "poster": "https://images.metahub.space/poster/small/tt8108198/img", "description": "A blind pianist&apos;s story."}
    rec = sources.cinemeta_record(meta)
    assert rec["year"] == 2018 and rec["rating"] == 8.2 and rec["genres"] == ["Crime", "Music & Musical", "Thriller"]
    assert rec["language"] is None  # India: language comes from Wikidata, never guessed from the country
    assert rec["author"] == "Sriram Raghavan" and "/poster/medium/" in rec["image_url"] and "'" in rec["description"]
    assert sources.cinemeta_record({**meta, "year": "1999", "released": "1999-01-01"}) is None  # before 2000
    future = f"{THIS_YEAR}-12-31" if date.today().isoformat() < f"{THIS_YEAR}-12-31" else None
    if future:
        assert sources.cinemeta_record({**meta, "year": str(THIS_YEAR), "released": future}) is None  # not released yet
    korean = sources.cinemeta_record({**meta, "id": "tt6751668", "country": "South Korea"})
    assert korean["language"] == "Korean"


def test_tvmaze_openlibrary_and_tmdb_mapping():
    show = {"id": 43, "name": "Brooklyn Nine-Nine", "premiered": "2013-09-17", "type": "Scripted", "language": "English",
            "genres": ["Comedy"], "averageRuntime": 22, "rating": {"average": 8.1}, "weight": 99,
            "network": {"name": "NBC", "country": {"name": "United States"}}, "webChannel": None,
            "image": {"medium": "https://static.tvmaze.com/x.jpg"}, "summary": "<p>A detective squad.</p>"}
    rec = sources.tvmaze_record(show)
    assert rec["platform"] == "NBC" and "Sitcom" in rec["genres"] and rec["description"] == "A detective squad."
    assert sources.tvmaze_record({**show, "premiered": "1994-09-22"}) is None

    doc = {"key": "/works/OL5W", "title": "The God of Small Things", "first_publish_year": 2000,
           "author_name": [" Arundhati Roy"], "subject": ["Indic fiction (English)", "Fiction"], "language": ["eng"],
           "ratings_average": 3.9, "ratings_count": 3, "cover_i": 123}
    book = sources.openlibrary_record(doc, "Fiction")
    assert book["author"] == "Arundhati Roy" and book["rating"] is None  # 3 ratings is too few to show
    assert book["rating_scale"] == 5 and "Indian Writing" in book["genres"] and book["image_url"].endswith("-M.jpg")

    entry = {"id": 496243, "title": "Parasite", "release_date": "2019-05-30", "genre_ids": [35, 53, 18],
             "original_language": "ko", "vote_average": 8.5, "vote_count": 19000, "popularity": 40, "poster_path": "/p.jpg"}
    tmdb = sources.tmdb_record(entry)
    assert tmdb["language"] == "Korean" and tmdb["genres"] == ["Comedy", "Thriller", "Drama"]
    assert sources.tmdb_record({**entry, "vote_count": 3})["rating"] is None


def test_upsert_never_duplicates(engine, library):
    with library() as db:
        before = db.query(LibraryItem).filter_by(kind="movie").count()
        # same API id again -> update, not insert
        added = upsert(db, [movie("tt1", "Parasite", 2019, ["Comedy", "Drama", "Thriller"], "Korean", 8.6, 50)])
        # same film from another source (TMDB) -> merged by title + year
        tmdb = sources.record("movie", "tmdb", 496243, "Parasite", 2019, genres=["Thriller"], language="Korean",
                              rating=8.5, popularity=40, description="A poor family schemes to become employed by a wealthy family.", extra={})
        added += upsert(db, [tmdb])
        assert added == 0 and db.query(LibraryItem).filter_by(kind="movie").count() == before
        row = db.query(LibraryItem).filter_by(title="Parasite").one()
        assert row.description.startswith("A poor family")  # the longer description won


# ---------------------------------------------------------------- filters
def test_year_genre_language_rating_filters(client, library):
    assert set(titles(browse(client, year_from=2016, year_to=2020))) == {"Parasite", "The Wailing", "Train to Busan", "Dangal", "Unrated Thriller"}
    assert set(titles(browse(client, genre="Horror"))) == {"The Wailing", "Train to Busan"}
    assert set(titles(browse(client, genre=["Crime", "Mystery"]))) == {"Decision to Leave", "Zodiac"}  # must have both
    assert set(titles(browse(client, language="Malayalam"))) == {"Drishyam"}
    rated = browse(client, min_rating=8)
    assert all(i["rating"] >= 8 for i in rated["items"]) and "Unrated Thriller" not in titles(rated)
    assert browse(client, min_rating=9)["total"] == 1  # only the 9.7 one


def test_all_filters_combined_like_the_brief(client, library):
    """Movies, 2015–2025, Thriller, Korean, 7+ -> only titles matching every condition."""
    body = browse(client, year_from=2015, year_to=2025, genre="Thriller", language="Korean", min_rating=7, sort="rating_desc")
    assert titles(body) == ["Parasite", "Train to Busan", "The Wailing", "Decision to Leave"]
    assert body["total"] == 4
    empty = browse(client, year_from=2000, year_to=2005, genre="Horror", language="Korean")
    assert empty["total"] == 0 and empty["items"] == []


def test_series_platform_and_book_author_filters(client, library):
    assert set(titles(browse(client, "series", platform="Netflix"))) == {"Squid Game", "Dark"}
    assert titles(browse(client, "series", platform="Netflix", language="Korean")) == ["Squid Game"]
    assert titles(browse(client, "series", genre="Sitcom")) == ["The Office"]
    assert titles(browse(client, "book", author="bhagat")) == ["Five Point Someone"]
    assert set(titles(browse(client, "book", genre="Indian Writing", year_from=2000, year_to=2010))) == {"The White Tiger", "Five Point Someone"}
    assert titles(browse(client, "book", min_rating=4)) == ["Atomic Habits", "Gone Girl"]


# ---------------------------------------------------------------- sorting
def test_name_and_year_sorting_both_directions(client, library):
    a_z = titles(browse(client, sort="title_asc", page_size=60))
    assert a_z == sorted(a_z, key=str.lower) and a_z[0] == "Amélie"
    assert titles(browse(client, sort="title_desc", page_size=60)) == list(reversed(a_z))
    years = [i["year"] for i in browse(client, sort="year_desc", page_size=60)["items"]]
    assert years == sorted(years, reverse=True)
    assert [i["year"] for i in browse(client, sort="year_asc", page_size=60)["items"]] == sorted(years)


def test_rating_sorting_puts_missing_ratings_last(client, library):
    high = browse(client, sort="rating_desc", page_size=60)["items"]
    low = browse(client, sort="rating_asc", page_size=60)["items"]
    # Unrated title is last in both directions (not treated as 0)
    assert high[-1]["title"] == "Unrated Thriller" and low[-1]["title"] == "Unrated Thriller"
    confident = [i["rating"] for i in high if i["rating"] is not None and i["title"] != "Obscure Gem"]
    assert confident == sorted(confident, reverse=True) and high[0]["title"] == "Inception"
    # A 9.7 from a film almost nobody has seen comes after the well-known films, but before unrated ones
    assert [i["title"] for i in high][-2] == "Obscure Gem"
    assert [i["rating"] for i in low if i["rating"] is not None][:-1] == sorted(confident)


def test_book_author_sort_and_sort_keeps_filters(client, library):
    assert [i["author"] for i in browse(client, "book", sort="author_asc")["items"]] == \
        ["Aravind Adiga", "Chetan Bhagat", "Gillian Flynn", "James Clear"]
    assert titles(browse(client, "book", sort="author_desc"))[0] == "Atomic Habits"
    a = browse(client, genre="Thriller", language="Korean", sort="year_desc")
    b = browse(client, genre="Thriller", language="Korean", sort="title_asc")
    assert a["total"] == b["total"] == 6 and set(titles(a)) == set(titles(b))
    assert client.get("/api/library/movie", params={"sort": "author_asc"}).status_code == 422  # books only


# ---------------------------------------------------------------- paging, facets, search
def test_pagination_returns_every_title_once(client, library):
    first = browse(client, sort="title_asc", page_size=5, page=1)
    second = browse(client, sort="title_asc", page_size=5, page=2)
    third = browse(client, sort="title_asc", page_size=5, page=3)
    assert first["pages"] == 3 and first["total"] == 12
    combined = titles(first) + titles(second) + titles(third)
    assert len(combined) == 12 and len(set(combined)) == 12


def test_facets_come_from_the_data(client, library):
    facets = client.get("/api/library/movie/facets").json()
    genres = {g["value"]: g["count"] for g in facets["genres"]}
    assert genres["Thriller"] == 9 and genres["Horror"] == 2
    assert facets["languages"][0] == {"value": "Korean", "count": 6}
    assert client.get("/api/library/series/facets").json()["platforms"][0]["value"] == "Netflix"
    assert client.get("/api/library/book/facets").json()["rating_scale"] == 5


def test_search_reaches_beyond_the_loaded_library(client, library, monkeypatch):
    calls = []

    async def fake_online(db, kind, query):
        calls.append((kind, query))
        upsert(db, [movie("tt99", "Vikram Vedha", 2017, ["Action", "Crime", "Thriller"], "Tamil", 8.2, 6)])
        return True

    monkeypatch.setattr(harvest, "online_search", fake_online)
    assert browse(client, q="vikram", online=False)["total"] == 0
    found = browse(client, q="vikram")
    assert titles(found) == ["Vikram Vedha"] and found["online_searched"] and calls == [("movie", "vikram")]
    # once added it is part of the library, so filters see it too
    assert titles(browse(client, language="Tamil", online=False)) == ["Vikram Vedha"]
    assert browse(client, q="vikram", page=2)["items"] == []  # later pages never call the API
    assert len(calls) == 1


def test_online_search_failure_still_returns_local_results(client, library, monkeypatch):
    async def broken(db, kind, query):
        return False
    monkeypatch.setattr(harvest, "online_search", broken)
    body = browse(client, q="parasite")
    assert titles(body) == ["Parasite"] and body["online_ok"] is False


# ---------------------------------------------------------------- harvest & interests
def test_series_harvest_resumes_and_finishes(engine, monkeypatch):
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    pages = {
        0: [{"id": 1, "name": "Old Show", "premiered": "1995-01-01", "genres": [], "type": "Scripted"},
            {"id": 2, "name": "Sacred Games", "premiered": "2018-07-06", "language": "Hindi", "genres": ["Crime", "Thriller"],
             "type": "Scripted", "rating": {"average": 8.3}, "weight": 90, "webChannel": {"name": "Netflix"}}],
        1: [{"id": 3, "name": "Kota Factory", "premiered": "2019-04-16", "language": "Hindi", "genres": ["Comedy", "Drama"],
             "type": "Scripted", "rating": {"average": 8.9}, "weight": 85, "webChannel": {"name": "Netflix"}}],
    }
    requested = []

    async def fake_page(http, page):
        requested.append(page)
        return pages.get(page)

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(sources, "tvmaze_index_page", fake_page)
    monkeypatch.setattr(harvest.asyncio, "sleep", no_sleep)
    with Session() as db:  # pretend an earlier run stopped after page 0
        db.add(LibrarySync(kind="series", status="running", cursor={"tvmaze_page": 1}, message=""))
        db.commit()
    asyncio.run(harvest.harvest("series", session_factory=Session))
    assert requested == [1, 2]  # resumed at page 1, stopped at the first missing page
    with Session() as db:
        assert [r.title for r in db.query(LibraryItem).all()] == ["Kota Factory"]
        state = db.get(LibrarySync, "series")
        assert state.status == "done" and state.full_harvest_at is not None


def test_add_library_title_to_interests_feeds_recommendations(client, auth, library):
    item_id = browse(client, q="dangal")["items"][0]["id"]
    added = client.post(f"/api/library/item/{item_id}/add", json={"rating": 5}, headers=auth)
    assert added.status_code == 201, added.text
    assert added.json()["title"] == "Dangal" and added.json()["rating"] == 5 and added.json()["year"] == 2016
    again = client.post(f"/api/library/item/{item_id}/add", json={}, headers=auth)
    assert again.status_code == 409
    interests = client.get("/api/interests", headers=auth).json()
    assert [i["title"] for i in interests] == ["Dangal"]
    recs = client.get("/api/recommendations", params={"limit": 5}, headers=auth)
    assert recs.status_code == 200 and recs.json()
    assert client.post(f"/api/library/item/{item_id}/add", json={}).status_code == 401  # login required


def test_detail_endpoint(client, library):
    item_id = browse(client, q="inception")["items"][0]["id"]
    detail = client.get(f"/api/library/item/{item_id}").json()
    assert detail["title"] == "Inception" and detail["language"] == "English" and detail["description"]
    assert client.get("/api/library/item/999999").status_code == 404


def test_regional_step_uses_wikipedia_language_and_cinemeta_details(engine, library, monkeypatch):
    """Indian / Asian films come from Wikipedia's '<year> <language>-language films' categories."""
    async def fake_category(http, category):
        assert category == "2015 Tamil-language films"
        return [{"title": "Kaaka Muttai", "imdb": "tt4151192", "description": "", "image": None},
                {"title": "Thani Oruvan", "imdb": "tt4675362", "description": "", "image": "https://upload.wikimedia.org/t.jpg"},
                {"title": "Rare Film (2015 film)", "imdb": None, "description": "", "image": None},
                {"title": "Drishyam", "imdb": "tt7", "description": "", "image": None}]  # already in the library

    async def fake_meta(http, imdb):
        if imdb == "tt4151192":
            return {"id": imdb, "type": "movie", "name": "Kaaka Muttai", "year": "2015", "genres": ["Comedy", "Drama"],
                    "imdbRating": "8.3", "country": "India", "poster": "https://images.metahub.space/poster/small/x/img"}
        if imdb == "tt4675362":
            return {"id": imdb, "type": "movie", "name": "Thani Oruvan", "year": "2015", "genres": ["Action", "Thriller"],
                    "imdbRating": "8.4", "country": "India"}
        return None

    monkeypatch.setattr(sources, "wikipedia_category_films", fake_category)
    monkeypatch.setattr(sources, "cinemeta_meta", fake_meta)
    with library() as db:
        added = asyncio.run(harvest._regional_step(None, db, 2015, "Tamil"))
        assert added == 3
        rows = {r.title: r for r in db.query(LibraryItem).filter(LibraryItem.year == 2015, LibraryItem.kind == "movie")}
        assert rows["Kaaka Muttai"].language == "Tamil" and rows["Kaaka Muttai"].rating == 8.3
        assert rows["Thani Oruvan"].image_url == "https://upload.wikimedia.org/t.jpg"  # poster from Wikipedia
        assert rows["Rare Film"].source == "wikipedia" and rows["Rare Film"].rating is None
        assert db.query(LibraryItem).filter_by(title="Drishyam").one().language == "Malayalam"  # not overwritten


# ---------------------------------------------------------------- Explore + like / watched on library titles
def test_explore_lists_library_titles_after_the_catalog(client, auth, library):
    everything = client.get("/api/content", params={"limit": 100}, headers=auth).json()
    catalog_only = [i for i in everything["items"] if not i["library_id"]]
    assert everything["total"] > len(catalog_only)
    # Inception is in the sample catalog, so the library copy is not shown twice
    inception = client.get("/api/content", params={"q": "inception"}, headers=auth).json()["items"]
    assert [i["title"] for i in inception].count("Inception") == 1
    squid = client.get("/api/content", params={"q": "squid", "category": "series"}, headers=auth).json()
    assert squid["total"] == 1 and squid["items"][0]["library_id"] and squid["items"][0]["id"] < 0
    thrillers = client.get("/api/content", params={"category": "movie", "genre": "thriller", "limit": 100}, headers=auth).json()
    assert "Train to Busan" in [i["title"] for i in thrillers["items"]]
    # paging continues from the catalog into the library without repeats
    first = client.get("/api/content", params={"category": "book", "limit": 10, "offset": 0}, headers=auth).json()
    rest = client.get("/api/content", params={"category": "book", "limit": 100, "offset": 10}, headers=auth).json()
    keys = [(i["id"], i["library_id"]) for i in first["items"] + rest["items"]]
    assert len(keys) == len(set(keys)) == first["total"]
    assert "sitcom" in client.get("/api/content/genres", params={"category": "series"}, headers=auth).json()


def test_like_and_mark_watched_on_a_library_title(client, auth, library):
    squid = client.get("/api/library/series", params={"q": "squid", "online": False}, headers=auth).json()["items"][0]
    assert squid["content_id"] is None and squid["status"]["reaction"] is None
    linked = client.post(f"/api/library/item/{squid['id']}/content", headers=auth)
    assert linked.status_code == 200 and linked.json()["id"] > 0
    content_id = linked.json()["id"]
    assert client.post(f"/api/library/item/{squid['id']}/content", headers=auth).json()["id"] == content_id  # once
    assert client.put(f"/api/feedback/{content_id}", json={"reaction": "like", "consumed": True}, headers=auth).status_code == 200
    assert client.post(f"/api/favorites/{content_id}", headers=auth).status_code in (200, 201)

    again = client.get("/api/library/series", params={"q": "squid", "online": False}, headers=auth).json()["items"][0]
    assert again["content_id"] == content_id
    assert again["status"]["reaction"] == "like" and again["status"]["consumed"] and again["status"]["favorite"]
    explore = client.get("/api/content", params={"q": "squid game", "category": "series"}, headers=auth).json()["items"]
    assert explore[0]["id"] == content_id and explore[0]["status"]["reaction"] == "like"
    assert [f["title"] for f in client.get("/api/favorites", headers=auth).json()] == ["Squid Game"]
    # visitors still see the library, without anyone's status
    public = client.get("/api/library/series", params={"q": "squid", "online": False}).json()["items"][0]
    assert public["status"]["reaction"] is None
    assert client.post(f"/api/library/item/{squid['id']}/content").status_code == 401


def test_library_title_shows_status_of_the_same_catalog_title(client, auth, library, db):
    """The sample catalog already has some titles; liking it in Explore must show in the Library too."""
    from app.models import ContentItem
    catalog = db.query(ContentItem).filter(ContentItem.source == "catalog", ContentItem.category == "movie").first()
    with library() as session:
        upsert(session, [movie("tt500", catalog.title, catalog.year, ["Drama"], "English", 8.0, 30)])
    client.put(f"/api/feedback/{catalog.id}", json={"reaction": "like"}, headers=auth)
    row = client.get("/api/library/movie", params={"q": catalog.title, "online": False}, headers=auth).json()["items"][0]
    assert row["content_id"] == catalog.id and row["status"]["reaction"] == "like"
