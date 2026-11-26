"""The browsable Library: a large local index of movies, series and books (2000 – today).

Rows are filled from outside APIs by the harvester (app/services/library/harvest.py) and by online
searches, then filtered and sorted with SQL, so every filter and sort works on the whole library instead
of only on one page of API results.

This table is separate from `content_items` on purpose. `content_items` is the recommender's catalog and
only grows when a user adds a title to their interests ("Add to my interests" copies a library row there).
Keeping tens of thousands of library rows out of it keeps recommendations fast.
"""
from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Float, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

LIBRARY_KINDS = ("movie", "series", "book")


class LibraryItem(Base):
    __tablename__ = "library_items"
    __table_args__ = (
        CheckConstraint("kind IN ('movie', 'series', 'book')", name="ck_library_kind"),
        Index("ix_library_source_external", "kind", "source", "external_id", unique=True),
        Index("ix_library_dedupe", "kind", "dedupe_key", unique=True),
        Index("ix_library_kind_year", "kind", "year"),
        Index("ix_library_kind_rating", "kind", "rating"),
        Index("ix_library_kind_title", "kind", "sort_title"),
        Index("ix_library_kind_popularity", "kind", "popularity"),
        Index("ix_library_kind_language", "kind", "language"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    # Which API the row came from ("tmdb", "cinemeta", "tvmaze", "openlibrary") and its id there
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    external_id: Mapped[str] = mapped_column(String(100), nullable=False)
    # "normalised title|year": stops the same title arriving twice from different sources
    dedupe_key: Mapped[str] = mapped_column(String(260), nullable=False)

    title: Mapped[str] = mapped_column(String(250), nullable=False)
    sort_title: Mapped[str] = mapped_column(String(250), nullable=False)
    year: Mapped[int | None] = mapped_column(Integer)
    release_date: Mapped[str | None] = mapped_column(String(10))  # YYYY-MM-DD when known
    # Display genres, e.g. ["Crime", "Thriller"], plus the same list as "|Crime|Thriller|" for fast filtering
    genres: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    genres_text: Mapped[str] = mapped_column(String(400), default="|", nullable=False)
    language: Mapped[str | None] = mapped_column(String(40))  # display name, e.g. "Korean"
    country: Mapped[str | None] = mapped_column(String(120))
    # Average rating on the source's own scale (rating_scale = 10 for movies/series, 5 for books).
    # NULL when the source has no rating or too few votes; NULL is always sorted last, never treated as 0.
    rating: Mapped[float | None] = mapped_column(Float)
    rating_scale: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    vote_count: Mapped[int | None] = mapped_column(Integer)
    popularity: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    platform: Mapped[str | None] = mapped_column(String(80))  # series: original network / streaming service
    author: Mapped[str | None] = mapped_column(String(250))  # books: author, movies: director
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(500))
    extra: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<LibraryItem {self.kind}:{self.title!r} ({self.year})>"


class LibrarySync(Base):
    """Progress of the harvester for one kind, so a stopped harvest resumes where it left off."""

    __tablename__ = "library_sync"

    kind: Mapped[str] = mapped_column(String(10), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default="idle", nullable=False)  # idle|running|done|error
    cursor: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    message: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    full_harvest_at: Mapped[datetime | None] = mapped_column(DateTime)
    refreshed_at: Mapped[datetime | None] = mapped_column(DateTime)
