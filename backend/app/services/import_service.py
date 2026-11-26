"""Adds a title picked from an outside API to the shared catalog, so the recommender can use it."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ContentItem
from app.services.content_service import find_catalog_match

ALLOWED_SOURCES = {"wiki", "tmdb", "kitsu", "openlibrary", "itunes", "steam", "tvmaze", "cinemeta", "wikipedia"}


def _safe_image(url: str | None) -> str | None:
    return url if isinstance(url, str) and url.startswith("https://") and len(url) <= 500 else None


def import_result(db: Session, data: dict) -> ContentItem:
    """Return the catalog item for a search result, creating it if needed (never duplicates)."""
    if data["source"] not in ALLOWED_SOURCES:
        raise ValueError("Unknown result source")
    existing = db.scalar(select(ContentItem).where(
        ContentItem.source == data["source"], ContentItem.external_id == str(data["external_id"])))
    if existing:
        return existing

    # Same title already in the catalog (e.g. Wikipedia's "Interstellar (film)" = our "Interstellar")
    match = find_catalog_match(db, data["category"], data["title"])
    if match:
        if not match.image_url and _safe_image(data.get("image_url")):
            match.image_url = _safe_image(data["image_url"])
            db.commit()
        return match

    extra = {k: v for k, v in (data.get("extra") or {}).items() if isinstance(v, (str, int, float, bool, list))}
    if extra.get("fallback_image") and not _safe_image(extra["fallback_image"]):
        extra.pop("fallback_image")
    item = ContentItem(
        title=data["title"][:200],
        category=data["category"],
        description=(data.get("description") or "")[:2000],
        genres=list(data.get("genres") or [])[:6],
        tags=list(data.get("tags") or [])[:8],
        creator=(data.get("creator") or None) and data["creator"][:200],
        year=data.get("year"),
        image_url=_safe_image(data.get("image_url")),
        extra=extra,
        source=data["source"],
        external_id=str(data["external_id"])[:200],
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item
