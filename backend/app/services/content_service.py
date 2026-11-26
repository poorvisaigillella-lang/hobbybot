"""Helpers for turning catalog rows into API responses with the user's own status attached."""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ContentItem, Favorite, Feedback
from app.schemas.content import ContentOut, ItemStatus

WATCH_CATEGORIES = {"movie", "series"}


def normalize_title(title: str) -> str:
    """'The Lord of the Rings: Fellowship!' -> 'the lord of the rings fellowship'."""
    return " ".join(re.sub(r"[^\w\s]", " ", title.lower()).split())


def status_map(db: Session, user_id: int, content_ids: list[int]) -> dict[int, ItemStatus]:
    """Favorite / reaction / rating / consumed flags for many items in two queries."""
    result = {cid: ItemStatus() for cid in content_ids}
    if not content_ids:
        return result
    for fb in db.scalars(
        select(Feedback).where(Feedback.user_id == user_id, Feedback.content_id.in_(content_ids))
    ):
        status = result[fb.content_id]
        status.reaction = fb.reaction
        status.rating = fb.rating
        status.consumed = fb.consumed
    for fav_id in db.scalars(
        select(Favorite.content_id).where(Favorite.user_id == user_id, Favorite.content_id.in_(content_ids))
    ):
        result[fav_id].favorite = True
    return result


def to_out(item: ContentItem, status: ItemStatus | None = None) -> ContentOut:
    return ContentOut(
        id=item.id,
        title=item.title,
        category=item.category,
        description=item.description,
        genres=list(item.genres or []),
        tags=list(item.tags or []),
        creator=item.creator,
        year=item.year,
        image_url=item.image_url,
        extra=dict(item.extra or {}),
        status=status or ItemStatus(),
    )


def serialize_items(db: Session, user_id: int, items: list[ContentItem]) -> list[ContentOut]:
    statuses = status_map(db, user_id, [i.id for i in items])
    return [to_out(i, statuses[i.id]) for i in items]


def find_catalog_match(db: Session, category: str, title: str) -> ContentItem | None:
    """Link a typed title to a catalog item. Movies and series are matched together,
    since users often file a series under 'movie' and vice versa."""
    wanted = normalize_title(title)
    if not wanted:
        return None
    categories = WATCH_CATEGORIES if category in WATCH_CATEGORIES else {category}
    candidates = db.scalars(select(ContentItem).where(ContentItem.category.in_(categories))).all()
    exact = [c for c in candidates if normalize_title(c.title) == wanted]
    if exact:
        exact.sort(key=lambda c: c.category != category)
        return exact[0]
    return None
