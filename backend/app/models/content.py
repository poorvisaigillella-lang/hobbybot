"""The content catalog: movies, series, books, music, anime, games and hobbies.

All categories share one table with a `category` column. This keeps the
recommender simple: every item has the same feature columns (genres, tags,
description), so items from different categories can be compared directly,
which is what cross-category recommendation needs.
"""
from sqlalchemy import JSON, CheckConstraint, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import CATEGORIES
from app.db.database import Base
from app.models.mixins import TimestampMixin

_category_list = ", ".join(f"'{c}'" for c in CATEGORIES)


class ContentItem(TimestampMixin, Base):
    __tablename__ = "content_items"
    __table_args__ = (
        CheckConstraint(f"category IN ({_category_list})", name="ck_content_category"),
        Index("ix_content_source_external", "source", "external_id", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # Lists of lowercase strings, e.g. ["sci-fi", "drama"] and ["space", "time travel"]
    genres: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    # Director / author / artist / studio / developer, depending on category
    creator: Mapped[str | None] = mapped_column(String(200))
    year: Mapped[int | None] = mapped_column(Integer)
    image_url: Mapped[str | None] = mapped_column(String(500))
    # Category-specific details, e.g. {"seasons": 4} or {"platforms": ["Windows"]}
    extra: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    # Where the item came from: "catalog" (sample data) or an outside API ("wiki", "tmdb", "kitsu",
    # "openlibrary", "itunes", "steam") when a user picked it in search. external_id is that API's id.
    source: Mapped[str] = mapped_column(String(20), default="catalog", server_default="catalog", nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(200))

    def __repr__(self) -> str:
        return f"<ContentItem id={self.id} {self.category}:{self.title!r}>"
