"""Explore: search, browse by category, filter by genre, item details."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.database import get_db
from app.models import ContentItem, User
from app.models.library import LIBRARY_KINDS, LibraryItem
from app.recommender.recommend import Recommender
from app.schemas.common import Category
from app.schemas.content import ContentDetail, ContentPage, RecommendationOut
from app.services.content_service import serialize_items, status_map, to_out
from app.services.library import normalize as library_names
from app.services.library import query as library_query
from app.services.library.content_link import library_as_content

router = APIRouter(prefix="/api/content", tags=["content"])


def recs_out(db: Session, user_id: int, recs: list[dict]) -> list[RecommendationOut]:
    """Attach the user's status to recommendation results."""
    statuses = status_map(db, user_id, [r["item"].id for r in recs])
    return [
        RecommendationOut(item=to_out(r["item"], statuses[r["item"].id]), score=r["score"],
                          reason=r["reason"], breakdown=r["breakdown"])
        for r in recs
    ]


@router.get("", response_model=ContentPage)
def list_content(
    q: str | None = Query(default=None, max_length=100),
    category: Category | None = None,
    genre: str | None = Query(default=None, max_length=60),
    limit: int = Query(default=24, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = list(db.scalars(select(ContentItem).order_by(ContentItem.title)))
    if category:
        items = [i for i in items if i.category == category]
    if genre:
        wanted = genre.strip().lower()
        items = [i for i in items if wanted in i.genres or wanted in i.tags]
    if q and q.strip():
        words = q.strip().lower().split()

        def matches(item: ContentItem) -> bool:
            haystack = " ".join([item.title, item.creator or "", item.description, *item.genres, *item.tags]).lower()
            return all(w in haystack for w in words)

        items = [i for i in items if matches(i)]
        # Title matches first
        items.sort(key=lambda i: (not all(w in i.title.lower() for w in words), i.title))
    # Explore shows the catalog first, then every matching title from the Library (movies, series, books)
    library = _library_query(db, category, genre, q)
    library_total = db.scalar(select(func.count()).select_from(library.subquery())) if library is not None else 0
    page = serialize_items(db, user.id, items[offset: offset + limit])
    if library is not None and len(page) < limit:
        library_offset = max(0, offset - len(items))
        rows = list(db.scalars(library.offset(library_offset).limit(limit - len(page))))
        page += library_as_content(db, user.id, rows)
    return ContentPage(total=len(items) + library_total, items=page)


def _library_query(db: Session, category: str | None, genre: str | None, q: str | None):
    """Library titles for Explore, without the ones the catalog already shows (same title and year)."""
    kinds = [category] if category in LIBRARY_KINDS else (list(LIBRARY_KINDS) if category is None else [])
    if not kinds:
        return None
    in_catalog = {library_names.dedupe_key(t, y) for t, y in db.execute(
        select(ContentItem.title, ContentItem.year).where(ContentItem.category.in_(LIBRARY_KINDS)))}
    stmt = select(LibraryItem).where(LibraryItem.kind.in_(kinds), LibraryItem.dedupe_key.not_in(in_catalog))
    if genre and genre.strip():
        stmt = stmt.where(func.lower(LibraryItem.genres_text).like(library_query._like(f"|{genre.strip().lower()}|"), escape="\\"))
    words = (q or "").strip().lower().split()[:6]
    for word in words:
        pattern = library_query._like(word)
        stmt = stmt.where(or_(func.lower(LibraryItem.title).like(pattern, escape="\\"),
                              func.lower(LibraryItem.author).like(pattern, escape="\\")))
    # Popularity is measured differently per source, so compare each title with the most popular of its kind
    top = dict(db.execute(select(LibraryItem.kind, func.max(LibraryItem.popularity)).group_by(LibraryItem.kind)).all())
    relative = LibraryItem.popularity / case(*[(LibraryItem.kind == k, max(v or 1, 1)) for k, v in top.items()], else_=1) \
        if top else LibraryItem.popularity
    order = [relative.desc(), LibraryItem.id]
    if words:
        phrase = " ".join(words)
        order.insert(0, case((func.lower(LibraryItem.title) == phrase, 0),
                             (func.lower(LibraryItem.title).like(library_query._like(phrase)[1:], escape="\\"), 1), else_=2))
    return stmt.order_by(*order)


@router.get("/genres", response_model=list[str])
def list_genres(category: Category | None = None, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    query = select(ContentItem.genres)
    if category:
        query = query.where(ContentItem.category == category)
    genres = {g for row in db.scalars(query) for g in row}
    for kind in ([category] if category in LIBRARY_KINDS else LIBRARY_KINDS if category is None else []):
        genres |= {g["value"].lower() for g in library_query.facets(db, kind)["genres"]}
    return sorted(genres)


@router.get("/stats")
def catalog_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.execute(select(ContentItem.category, func.count()).group_by(ContentItem.category)).all()
    return {category: count for category, count in rows}


@router.get("/{content_id}", response_model=ContentDetail)
def content_detail(content_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.get(ContentItem, content_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found.")
    base = serialize_items(db, user.id, [item])[0]
    similar = Recommender(db, user).similar_to(content_id, limit=6)
    return ContentDetail(**base.model_dump(), similar=recs_out(db, user.id, similar))
