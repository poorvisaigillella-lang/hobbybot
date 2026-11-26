"""Things a user tells us they already watched, read, listened to, played or do."""
from typing import TYPE_CHECKING

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import CATEGORIES, MAX_RATING, MIN_RATING
from app.db.database import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.content import ContentItem
    from app.models.user import User

_category_list = ", ".join(f"'{c}'" for c in CATEGORIES)


class UserInterest(TimestampMixin, Base):
    """One entry in a user's "My Interests" list.

    The user may type any title. If it matches an item in our catalog,
    content_id links to it; otherwise it stays a free-text entry, and its
    genres/tags are still used to build the user's interest profile.
    """

    __tablename__ = "user_interests"
    __table_args__ = (
        CheckConstraint(f"category IN ({_category_list})", name="ck_interest_category"),
        CheckConstraint(
            f"rating IS NULL OR (rating BETWEEN {MIN_RATING} AND {MAX_RATING})",
            name="ck_interest_rating",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    content_id: Mapped[int | None] = mapped_column(
        ForeignKey("content_items.id", ondelete="SET NULL"), index=True
    )
    category: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    creator: Mapped[str | None] = mapped_column(String(200))
    genres: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    rating: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)

    user: Mapped["User"] = relationship(back_populates="interests")
    content: Mapped["ContentItem | None"] = relationship()

    # Poster details from the linked catalog item (used by the API to show poster cards).
    @property
    def image_url(self) -> str | None:
        return self.content.image_url if self.content else None

    @property
    def fallback_image(self) -> str | None:
        return (self.content.extra or {}).get("fallback_image") if self.content else None

    @property
    def year(self) -> int | None:
        return self.content.year if self.content else None
