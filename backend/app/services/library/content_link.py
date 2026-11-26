"""Connects Library titles to the recommender's catalog, so they can be liked, rated, favourited and
marked as watched / read exactly like catalog items (feedback and favourites point at content_items)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ContentItem
from app.models.library import LibraryItem
from app.schemas.content import ContentOut, ItemStatus
from app.services.content_service import status_map
from app.services.external.genres import derive_from_text, normalize_genres
from app.services.import_service import import_result
from app.services.library.normalize import dedupe_key


def materialize(db: Session, item: LibraryItem) -> ContentItem:
    """Return the catalog row for a library title, creating it the first time (never duplicates)."""
    linked_id = (item.extra or {}).get("content_id")
    if linked_id:
        existing = db.get(ContentItem, linked_id)
        if existing is not None:
            return existing
    _, tags = derive_from_text(item.description)
    genres = normalize_genres([g.replace("Music & Musical", "music") for g in item.genres])
    if item.language and item.language != "English":
        tags = [item.language.lower(), *tags]
    content = import_result(db, {
        "source": item.source, "external_id": f"library-{item.kind}-{item.external_id}", "category": item.kind,
        "title": item.title, "description": item.description, "genres": genres, "tags": tags,
        "creator": item.author or item.platform, "year": item.year, "image_url": item.image_url,
        "extra": {"language": item.language, "library_id": item.id},
    })
    item.extra = {**(item.extra or {}), "content_id": content.id}
    db.commit()
    return content


def linked_content_ids(db: Session, rows: list[LibraryItem]) -> dict[int, int]:
    """library id -> catalog id, for library titles that already have a catalog row: one created from the
    library, or a catalog item with the same title and year (e.g. the sample catalog's "Panchayat")."""
    links = {r.id: r.extra["content_id"] for r in rows if (r.extra or {}).get("content_id")}
    unlinked = [r for r in rows if r.id not in links]
    if unlinked:
        catalog = db.execute(select(ContentItem.id, ContentItem.category, ContentItem.title, ContentItem.year).where(
            func.lower(ContentItem.title).in_({r.title.lower() for r in unlinked}))).all()
        by_key = {(c.category, dedupe_key(c.title, c.year)): c.id for c in catalog}
        for row in unlinked:
            match = by_key.get((row.kind, row.dedupe_key))
            if match:
                links[row.id] = match
    return links


def statuses(db: Session, user_id: int | None, rows: list[LibraryItem]) -> dict[int, tuple[int | None, ItemStatus]]:
    """library id -> (catalog id or None, the user's like / rating / favourite / watched status)."""
    links = linked_content_ids(db, rows)
    found = status_map(db, user_id, list(links.values())) if user_id and links else {}
    return {r.id: (links.get(r.id), found.get(links.get(r.id), ItemStatus())) for r in rows}


def library_as_content(db: Session, user_id: int | None, rows: list[LibraryItem]) -> list[ContentOut]:
    """Library rows in the same shape as catalog items (used by Explore)."""
    info = statuses(db, user_id, rows)
    out = []
    for row in rows:
        content_id, status = info[row.id]
        out.append(ContentOut(
            id=content_id or -row.id, title=row.title, category=row.kind, description=row.description,
            genres=[g.lower() for g in row.genres], tags=[], creator=row.author or row.platform, year=row.year,
            image_url=row.image_url,
            extra={"language": row.language, "rating": row.rating, "rating_scale": row.rating_scale,
                   "platform": row.platform},
            status=status, library_id=row.id,
        ))
    return out
