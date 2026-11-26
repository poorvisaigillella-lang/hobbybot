"""Loads the sample catalog into content_items.

Safe to run on every start: items are matched by (category, title), new ones are added and
existing ones are updated, nothing is deleted. User data is never touched.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.seed_data import catalog_rows
from app.models import ContentItem


def seed_content(db: Session) -> int:
    existing = {(c.category, c.title): c for c in db.scalars(select(ContentItem))}
    added = 0
    for row in catalog_rows():
        item = existing.get((row["category"], row["title"]))
        if item is None:
            db.add(ContentItem(**row))
            added += 1
        else:
            for key, value in row.items():
                if key == "image_url" and not value:
                    continue  # no poster found for this item: keep whatever it has
                setattr(item, key, value)
    db.commit()
    return added
