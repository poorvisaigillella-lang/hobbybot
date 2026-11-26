"""Filtering, sorting and paging of the Library with SQL, plus the filter options (facets) per kind."""
from collections import Counter
from dataclasses import dataclass, field

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session

from app.models.library import LibraryItem
from app.services.external.http import TTLCache
from app.services.library.harvest import facet_version

SORTS = {
    "popular": "Most popular",
    "year_desc": "Year: newest to oldest",
    "year_asc": "Year: oldest to newest",
    "title_asc": "Name: A–Z",
    "title_desc": "Name: Z–A",
    "rating_desc": "Rating: highest to lowest",
    "rating_asc": "Rating: lowest to highest",
    "author_asc": "Author: A–Z",
    "author_desc": "Author: Z–A",
}
SORTS_BY_KIND = {
    "movie": ["popular", "year_desc", "year_asc", "title_asc", "title_desc", "rating_desc", "rating_asc"],
    "series": ["popular", "year_desc", "year_asc", "title_asc", "title_desc", "rating_desc", "rating_asc"],
    "book": ["popular", "year_desc", "year_asc", "title_asc", "title_desc", "author_asc", "author_desc",
             "rating_desc", "rating_asc"],
}

_facet_cache = TTLCache(ttl_seconds=10 * 60, max_items=20)


@dataclass
class LibraryFilters:
    kind: str
    q: str = ""
    year_from: int | None = None
    year_to: int | None = None
    genres: list[str] = field(default_factory=list)
    language: str | None = None
    min_rating: float | None = None
    platform: str | None = None
    author: str | None = None
    sort: str = "popular"


def _like(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def build_query(f: LibraryFilters) -> Select:
    """Every filter narrows the result (they are combined with AND)."""
    stmt = select(LibraryItem).where(LibraryItem.kind == f.kind)
    if f.q:
        for word in f.q.split()[:6]:
            pattern = _like(word.lower())
            stmt = stmt.where(or_(func.lower(LibraryItem.title).like(pattern, escape="\\"),
                                  func.lower(LibraryItem.author).like(pattern, escape="\\")))
    if f.year_from is not None:
        stmt = stmt.where(LibraryItem.year >= f.year_from)
    if f.year_to is not None:
        stmt = stmt.where(LibraryItem.year <= f.year_to)
    for genre in f.genres:
        stmt = stmt.where(LibraryItem.genres_text.like(_like(f"|{genre}|"), escape="\\"))
    if f.language:
        stmt = stmt.where(LibraryItem.language == f.language)
    if f.min_rating is not None:
        stmt = stmt.where(LibraryItem.rating >= f.min_rating)  # unrated titles never pass a rating filter
    if f.platform:
        stmt = stmt.where(LibraryItem.platform == f.platform)
    if f.author:
        stmt = stmt.where(func.lower(LibraryItem.author).like(_like(f.author.lower()), escape="\\"))
    return stmt


# Cinemeta gives IMDb ratings without vote counts. A film almost nobody has seen (TMDB popularity < 1) can have
# a 9.6 from a handful of votes, so in rating sorts such low-confidence ratings come after well-known titles.
LOW_CONFIDENCE_POPULARITY = 1.0


def low_confidence():
    return case(((LibraryItem.source == "cinemeta") & (LibraryItem.popularity < LOW_CONFIDENCE_POPULARITY), 1), else_=0)


def order(stmt: Select, f: LibraryFilters) -> Select:
    """Missing years / ratings / authors always go to the end, in both directions (never counted as 0)."""
    item = LibraryItem
    tie = (item.popularity.desc(), item.id)
    if f.sort == "year_desc":
        return stmt.order_by(item.year.is_(None), item.year.desc(), item.release_date.desc(), *tie)
    if f.sort == "year_asc":
        return stmt.order_by(item.year.is_(None), item.year.asc(), item.release_date.asc(), *tie)
    if f.sort == "title_asc":
        return stmt.order_by(item.sort_title.asc(), item.year.desc(), item.id)
    if f.sort == "title_desc":
        return stmt.order_by(item.sort_title.desc(), item.year.desc(), item.id)
    if f.sort == "rating_desc":
        return stmt.order_by(item.rating.is_(None), low_confidence(), item.rating.desc(), item.vote_count.desc(), *tie)
    if f.sort == "rating_asc":
        return stmt.order_by(item.rating.is_(None), low_confidence(), item.rating.asc(), item.vote_count.desc(), *tie)
    if f.sort == "author_asc":
        return stmt.order_by(item.author.is_(None), func.lower(item.author).asc(), item.sort_title, item.id)
    if f.sort == "author_desc":
        return stmt.order_by(item.author.is_(None), func.lower(item.author).desc(), item.sort_title, item.id)
    if f.q:  # "most popular" while searching: exact and starts-with matches first
        q = f.q.lower()
        relevance = case((func.lower(item.title) == q, 0), (func.lower(item.title).like(_like(q)[1:], escape="\\"), 1), else_=2)
        return stmt.order_by(relevance, *tie)
    return stmt.order_by(*tie)


def search(db: Session, f: LibraryFilters, page: int, page_size: int) -> tuple[list[LibraryItem], int]:
    base = build_query(f)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    items = db.scalars(order(base, f).offset((page - 1) * page_size).limit(page_size)).all()
    return list(items), total


def facets(db: Session, kind: str) -> dict:
    """Filter options built from the data that is actually in the library, with counts."""
    key = f"{kind}:{facet_version()}"
    cached = _facet_cache.get(key)
    if cached:
        return cached
    genre_counts: Counter = Counter()
    for (text,) in db.execute(select(LibraryItem.genres_text).where(LibraryItem.kind == kind)):
        genre_counts.update(g for g in (text or "").split("|") if g)
    languages = db.execute(
        select(LibraryItem.language, func.count()).where(LibraryItem.kind == kind, LibraryItem.language.is_not(None))
        .group_by(LibraryItem.language).order_by(func.count().desc())).all()
    platforms = db.execute(
        select(LibraryItem.platform, func.count()).where(LibraryItem.kind == kind, LibraryItem.platform.is_not(None))
        .group_by(LibraryItem.platform).order_by(func.count().desc()).limit(60)).all() if kind == "series" else []
    years = db.execute(select(func.min(LibraryItem.year), func.max(LibraryItem.year)).where(LibraryItem.kind == kind)).one()
    result = {
        "genres": [{"value": g, "count": c} for g, c in genre_counts.most_common()],
        "languages": [{"value": v, "count": c} for v, c in languages],
        "platforms": [{"value": v, "count": c} for v, c in platforms],
        "year_min": years[0],
        "year_max": years[1],
        "rating_scale": 5 if kind == "book" else 10,
        "sorts": [{"value": key_, "label": SORTS[key_]} for key_ in SORTS_BY_KIND[kind]],
    }
    _facet_cache.set(key, result)
    return result
