"""Fills and refreshes the local Library from the outside APIs.

- Full harvest: walks the APIs once (movies year by year, TVMaze's whole show index, books subject by
  subject). Progress is saved after every page, so stopping the server and starting it again resumes.
- Refresh (every LIBRARY_REFRESH_DAYS): fetches the newest releases again, so the library keeps growing.
- Online search: a search in the Library also asks the APIs, and new matches are added to the library.

Every write goes through `upsert`, which never creates duplicates (same API id, or same title + year).
"""
import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import SessionLocal
from app.models.library import LIBRARY_KINDS, LibraryItem, LibrarySync
from app.services.external.http import USER_AGENT, TTLCache
from app.services.library import normalize as n
from app.services.library import sources as s

log = logging.getLogger("hobbybot.library")

SessionFactory = Callable[[], Session]
SOURCE_PRIORITY = {"tmdb": 3, "cinemeta": 2, "tvmaze": 2, "openlibrary": 2, "wikipedia": 1}
UPDATABLE = ("title", "sort_title", "year", "release_date", "genres", "genres_text", "language", "country", "rating",
             "rating_scale", "vote_count", "popularity", "platform", "author", "description", "image_url")

CINEMETA_MAX_SKIP = 3000   # per year / genre list (the API stops earlier for most years)
BOOK_PAGES = 6             # x 100 books per subject in a full harvest
TOP_GENRES = ["Action", "Adventure", "Animation", "Biography", "Comedy", "Crime", "Documentary", "Drama", "Family",
              "Fantasy", "History", "Horror", "Mystery", "Romance", "Sci-Fi", "Sport", "Thriller", "War"]
TMDB_LANGUAGES = ["hi", "ta", "te", "ml", "kn", "ko", "ja", "zh", "es", "fr"]

_running: set[str] = set()
_online_cache = TTLCache(ttl_seconds=30 * 60, max_items=2000)
_facet_version = {"value": 0}  # bumped after writes so cached filter options are rebuilt


def http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=8.0), headers={"User-Agent": USER_AGENT},
                             follow_redirects=True)


# ---------------------------------------------------------------- writing
def upsert(db: Session, records: list[dict]) -> int:
    """Insert new records and update known ones. Returns the number of new rows."""
    records = [r for r in records if r]
    if not records:
        return 0
    kind = records[0]["kind"]
    by_external = {(i.source, i.external_id): i for i in db.scalars(select(LibraryItem).where(
        LibraryItem.kind == kind, LibraryItem.external_id.in_({r["external_id"] for r in records})))}
    by_dedupe = {i.dedupe_key: i for i in db.scalars(select(LibraryItem).where(
        LibraryItem.kind == kind, LibraryItem.dedupe_key.in_({r["dedupe_key"] for r in records})))}
    added = 0
    for rec in records:
        item = by_external.get((rec["source"], rec["external_id"])) or by_dedupe.get(rec["dedupe_key"])
        if item is None:
            item = LibraryItem(**{k: v for k, v in rec.items() if hasattr(LibraryItem, k)})
            item.extra = rec.get("extra") or {}
            db.add(item)
            by_dedupe[rec["dedupe_key"]] = item
            by_external[(rec["source"], rec["external_id"])] = item
            added += 1
            continue
        stronger = SOURCE_PRIORITY.get(rec["source"], 0) >= SOURCE_PRIORITY.get(item.source, 0)
        for field in UPDATABLE:
            new, old = rec.get(field), getattr(item, field)
            empty_new = new in (None, "", [], "|")
            if empty_new:
                continue
            if field == "dedupe_key":
                continue
            if stronger or old in (None, "", [], "|"):
                if field in ("title", "sort_title", "year") and item.source != rec["source"]:
                    continue  # keep the dedupe key stable
                if field == "description" and old and len(old) > len(new):
                    continue  # never replace a full description with a shorter snippet
                setattr(item, field, new)
        new_extra = {k: v for k, v in (rec.get("extra") or {}).items() if v not in (None, "", [])}
        item.extra = {**(item.extra or {}), **new_extra} if stronger else {**new_extra, **(item.extra or {})}
    db.commit()
    if added:
        _facet_version["value"] += 1
    return added


def facet_version() -> int:
    return _facet_version["value"]


# ---------------------------------------------------------------- sync state
def _state(db: Session, kind: str) -> LibrarySync:
    state = db.get(LibrarySync, kind)
    if state is None:
        state = LibrarySync(kind=kind, status="idle", cursor={}, message="")
        db.add(state)
        db.commit()
    return state


def _save(db: Session, state: LibrarySync, **changes) -> None:
    for key, value in changes.items():
        setattr(state, key, value)
    db.commit()


def status(db: Session) -> dict:
    counts = dict(db.execute(select(LibraryItem.kind, func.count()).group_by(LibraryItem.kind)).all())
    out = {}
    for kind in LIBRARY_KINDS:
        state = db.get(LibrarySync, kind)
        out[kind] = {
            "count": counts.get(kind, 0),
            "status": "running" if kind in _running else (state.status if state else "idle"),
            "message": state.message if state else "",
            "full_harvest_at": state.full_harvest_at.isoformat() if state and state.full_harvest_at else None,
            "refreshed_at": state.refreshed_at.isoformat() if state and state.refreshed_at else None,
        }
    return out


# ---------------------------------------------------------------- harvest plans
def _years() -> list[int]:
    return list(range(date.today().year, get_settings().library_first_year - 1, -1))


def _tasks(kind: str, refresh: bool) -> list[list]:
    """The list of steps of a harvest. The saved cursor is the index of the next step."""
    this_year = date.today().year
    if kind == "movie":
        years = [this_year, this_year - 1] if refresh else _years()
        if s.tmdb_enabled():
            return [["tmdb", y, None] for y in years] + [["tmdb", y, lang] for y in years for lang in TMDB_LANGUAGES]
        # The saved cursor is a step index, so change this order only together with the cursor
        return ([["year", y] for y in years] + [["regional", y, lang] for y in years for lang in s.REGIONAL_CATEGORIES]
                + ([] if refresh else [["top", g] for g in TOP_GENRES]))
    if kind == "series":
        return [["tvmaze"]]
    return [["books", subject, genre] for genre, subject in n.BOOK_SUBJECTS.items()]


def _describe(step: list) -> str:
    """Readable progress text shown on the Library page."""
    if step[0] == "regional":
        return f"{step[2]} films from {step[1]}"
    if step[0] in ("year", "tmdb"):
        return f"movies from {step[1]}" + (f" ({step[2]})" if len(step) > 2 and step[2] else "")
    if step[0] == "top":
        return f"popular {step[1].lower()} movies"
    if step[0] == "books":
        return f"{step[2].lower()} books"
    return "TV shows"


async def _movie_step(http, db: Session, step: list, refresh: bool) -> int:
    added = 0
    if step[0] == "tmdb":
        _, year, language = step
        max_pages = 3 if language else (5 if refresh else 25)
        page, total = 1, 1
        while page <= min(total, max_pages):
            records, total = await s.tmdb_discover(http, "movie", year, page, language)
            added += upsert(db, records)
            page += 1
            await asyncio.sleep(0.15)
        return added
    if step[0] == "regional":
        return await _regional_step(http, db, step[1], step[2])
    catalog, value = step
    skip = 0
    while skip <= CINEMETA_MAX_SKIP:
        metas = await s.cinemeta_page(http, catalog, str(value), skip)
        if not metas:
            break
        added += upsert(db, [s.cinemeta_record(m) for m in metas])
        skip += len(metas)
        if refresh and skip >= 500:
            break
        await asyncio.sleep(0.2)
    await fill_indian_languages(http, db)
    return added


async def _regional_step(http, db: Session, year: int, language: str) -> int:
    """Films of one language and year from Wikipedia's category, with ratings/posters from Cinemeta."""
    films = await s.wikipedia_category_films(http, s.REGIONAL_CATEGORIES[language].format(year=year))
    imdb_ids = [f["imdb"] for f in films if f["imdb"]]
    known = {i.external_id: i for i in db.scalars(select(LibraryItem).where(
        LibraryItem.kind == "movie", LibraryItem.source == "cinemeta", LibraryItem.external_id.in_(imdb_ids)))}
    for item in known.values():  # already in the library: the category tells us the language
        if not item.language or (item.extra or {}).get("language_from") == "country":
            item.language = language
            item.extra = {**(item.extra or {}), "language_from": "wikipedia"}
    db.commit()
    limit = asyncio.Semaphore(10)

    async def build(film):
        meta = None
        if film["imdb"]:
            async with limit:
                try:
                    meta = await s.cinemeta_meta(http, film["imdb"])
                except s.SourceError:
                    meta = None
        rec = s.cinemeta_record(meta) if meta else None
        if rec is None:
            return s.wikipedia_film_record(film, year, language)
        rec["language"] = language
        rec["extra"]["language_from"] = "wikipedia"
        if not rec["image_url"] and film.get("image"):
            rec["image_url"] = film["image"]
        return rec

    records = await asyncio.gather(*(build(f) for f in films if f["imdb"] not in known))
    added = upsert(db, [r for r in records if r])
    _facet_version["value"] += 1
    return added


async def fill_indian_languages(http, db: Session, limit: int = 600) -> int:
    """Indian films: look up the original language (Hindi, Tamil, ...) on Wikidata by IMDb id."""
    rows = [r for r in db.scalars(select(LibraryItem).where(
        LibraryItem.kind == "movie", LibraryItem.source == "cinemeta", LibraryItem.language.is_(None),
        LibraryItem.country.like("India%")).limit(limit * 3)) if not (r.extra or {}).get("wikidata_checked")][:limit]
    if not rows:
        return 0
    try:
        languages = await s.wikidata_languages(http, [r.external_id for r in rows])
    except s.SourceError as error:
        log.warning("Wikidata language lookup failed: %s", error)
        return 0
    for row in rows:
        row.extra = {**(row.extra or {}), "wikidata_checked": True}
        if row.external_id in languages:
            row.language = languages[row.external_id]
            row.extra = {**row.extra, "language_from": "wikidata"}
    db.commit()
    _facet_version["value"] += 1
    return len(languages)


async def _series_step(http, db: Session, state: LibrarySync, refresh: bool) -> int:
    page = int(state.cursor.get("tvmaze_page", 0))
    if refresh:
        page = max(0, int(state.cursor.get("tvmaze_last_page", page)) - 2)
    added = 0
    while True:
        shows = await s.tvmaze_index_page(http, page)
        if shows is None:
            break
        added += upsert(db, [s.tvmaze_record(show) for show in shows])
        page += 1
        _save(db, state, cursor={**state.cursor, "tvmaze_page": page, "tvmaze_last_page": page},
              message=f"TV shows (TVMaze page {page})")
        await asyncio.sleep(0.6)  # TVMaze allows ~20 requests per 10 seconds
    return added


async def _book_step(http, db: Session, step: list, refresh: bool) -> int:
    _, subject, genre = step
    this_year = date.today().year
    year_from = this_year - 1 if refresh else get_settings().library_first_year
    added = 0
    for page in range(1, (2 if refresh else BOOK_PAGES) + 1):
        docs = await s.openlibrary_subject_page(http, subject, page, year_from, this_year)
        added += upsert(db, [s.openlibrary_record(d, genre) for d in docs])
        if len(docs) < 100:
            break
        await asyncio.sleep(1.0)  # Open Library asks for gentle use
    return added


async def harvest(kind: str, refresh: bool = False, session_factory: SessionFactory = SessionLocal) -> int:
    """Run (or resume) a full harvest or a refresh for one kind. Returns the number of new rows."""
    if kind in _running:
        return 0
    _running.add(kind)
    added = 0
    try:
        async with http_client() as http:
            with session_factory() as db:
                state = _state(db, kind)
                tasks = _tasks(kind, refresh)
                start = 0 if refresh else int(state.cursor.get("step", 0))
                _save(db, state, status="running", message="Starting")
                for index in range(start, len(tasks)):
                    step = tasks[index]
                    _save(db, state, message=_describe(step))
                    try:
                        if kind == "movie":
                            added += await _movie_step(http, db, step, refresh)
                        elif kind == "series":
                            added += await _series_step(http, db, state, refresh)
                        else:
                            added += await _book_step(http, db, step, refresh)
                    except s.SourceError as error:
                        log.warning("Library %s step %s failed: %s", kind, step, error)
                    if not refresh:
                        _save(db, state, cursor={**state.cursor, "step": index + 1})
                now = datetime.now(UTC).replace(tzinfo=None)
                done = {"refreshed_at": now} if refresh else {"full_harvest_at": now, "refreshed_at": now,
                                                               "cursor": {**state.cursor, "step": 0}}
                count = db.scalar(select(func.count()).select_from(LibraryItem).where(LibraryItem.kind == kind))
                _save(db, state, status="done", message=f"{count} titles", **done)
    except Exception as error:  # keep the server running whatever an API does
        log.exception("Library harvest for %s stopped", kind)
        with session_factory() as db:
            _save(db, _state(db, kind), status="error", message=str(error)[:300])
    finally:
        _running.discard(kind)
    log.info("Library %s %s: %d new titles", kind, "refresh" if refresh else "harvest", added)
    return added


async def scheduled_harvest(session_factory: SessionFactory = SessionLocal) -> None:
    """Started with the server: finish any unfinished harvest, or refresh when the last one is old."""
    settings = get_settings()
    await asyncio.sleep(3)  # let the server finish starting first
    with session_factory() as db:  # titles announced for a future date are not "released up to today"
        db.query(LibraryItem).filter(LibraryItem.release_date > date.today().isoformat()).delete()
        for row in db.scalars(select(LibraryItem).where(LibraryItem.author.op("GLOB")("[^A-Za-z0-9]*"))):
            row.author = n.clean_person(row.author)
        db.commit()

    async def one(kind: str):
        with session_factory() as db:
            state = _state(db, kind)
            full_at, refreshed_at = state.full_harvest_at, state.refreshed_at
        if full_at is None:
            await harvest(kind, refresh=False, session_factory=session_factory)
        elif refreshed_at is None or datetime.now(UTC).replace(tzinfo=None) - refreshed_at > timedelta(days=settings.library_refresh_days):
            await harvest(kind, refresh=True, session_factory=session_factory)

    await asyncio.gather(*(one(kind) for kind in LIBRARY_KINDS))


# ---------------------------------------------------------------- online search & details
async def online_search(db: Session, kind: str, query: str) -> bool:
    """Ask the APIs for `query` and add new matches to the library. Returns False if the API failed."""
    key = f"{kind}:{n.normalize_title(query)}"
    if _online_cache.get(key) is not None:
        return True
    try:
        async with http_client() as http:
            if kind == "movie":
                records = await (s.tmdb_search(http, "movie", query) if s.tmdb_enabled() else s.cinemeta_search(http, query))
            elif kind == "series":
                records = await s.tvmaze_search(http, query)
            else:
                records = await s.openlibrary_search(http, query)
            upsert(db, records)
            if kind == "movie" and not s.tmdb_enabled():
                await fill_indian_languages(http, db, limit=40)
    except (s.SourceError, httpx.HTTPError, ValueError) as error:
        log.warning("Online library search failed for %s %r: %s", kind, query, error)
        return False
    _online_cache.set(key, True)
    return True


async def complete_details(db: Session, item: LibraryItem) -> LibraryItem:
    """Fill in a missing description (book descriptions are not part of Open Library search results)."""
    extra = item.extra or {}
    if extra.get("details_loaded"):
        return item
    try:
        async with http_client() as http:
            if item.source == "openlibrary" and extra.get("work"):
                text = await s.openlibrary_description(http, extra["work"])
                if text:
                    item.description = text
            elif item.source == "cinemeta" and (not item.description or item.rating is None):
                meta = await s.cinemeta_meta(http, item.external_id)
                rec = s.cinemeta_record(meta) if meta else None
                if rec:
                    item.description = item.description or rec["description"]
                    item.rating = item.rating or rec["rating"]
                    item.image_url = item.image_url or rec["image_url"]
    except (s.SourceError, httpx.HTTPError) as error:
        log.info("Could not load details for %s: %s", item, error)
        return item
    item.extra = {**extra, "details_loaded": True}
    db.commit()
    return item
