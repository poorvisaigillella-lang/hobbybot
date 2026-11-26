"""What users do with catalog items: feedback, favorites and recommendation history."""
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import MAX_RATING, MIN_RATING, REACTIONS
from app.db.database import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.content import ContentItem
    from app.models.user import User

_reaction_list = ", ".join(f"'{r}'" for r in REACTIONS)


class Feedback(TimestampMixin, Base):
    """A user's reaction to one catalog item. One row per (user, item); updated in place.

    reaction  'like', 'dislike' or NULL
    rating    1-5 stars or NULL
    consumed  True once the user marks it watched / read / listened / played
    """

    __tablename__ = "feedback"
    __table_args__ = (
        UniqueConstraint("user_id", "content_id", name="uq_feedback_user_content"),
        CheckConstraint(f"reaction IS NULL OR reaction IN ({_reaction_list})", name="ck_feedback_reaction"),
        CheckConstraint(
            f"rating IS NULL OR (rating BETWEEN {MIN_RATING} AND {MAX_RATING})",
            name="ck_feedback_rating",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    content_id: Mapped[int] = mapped_column(
        ForeignKey("content_items.id", ondelete="CASCADE"), index=True, nullable=False
    )
    reaction: Mapped[str | None] = mapped_column(String(10))
    rating: Mapped[int | None] = mapped_column(Integer)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship(back_populates="feedback")
    content: Mapped["ContentItem"] = relationship()


class Favorite(Base):
    __tablename__ = "favorites"
    __table_args__ = (UniqueConstraint("user_id", "content_id", name="uq_favorite_user_content"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    content_id: Mapped[int] = mapped_column(
        ForeignKey("content_items.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    user: Mapped["User"] = relationship(back_populates="favorites")
    content: Mapped["ContentItem"] = relationship()


class RecommendationHistory(Base):
    """Log of what was recommended, with the score and reason (useful for the report and evaluation)."""

    __tablename__ = "recommendation_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    content_id: Mapped[int] = mapped_column(
        ForeignKey("content_items.id", ondelete="CASCADE"), index=True, nullable=False
    )
    score: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    source: Mapped[str] = mapped_column(String(30), default="recommendations", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    user: Mapped["User"] = relationship(back_populates="recommendation_history")
    content: Mapped["ContentItem"] = relationship()
