from typing import Any

from pydantic import BaseModel, Field

from app.core.constants import MAX_RATING, MIN_RATING
from app.schemas.common import Reaction


class ItemStatus(BaseModel):
    """What the current user has done with an item."""

    favorite: bool = False
    reaction: Reaction | None = None
    rating: int | None = None
    consumed: bool = False


class ContentOut(BaseModel):
    id: int
    title: str
    category: str
    description: str
    genres: list[str]
    tags: list[str]
    creator: str | None
    year: int | None
    image_url: str | None
    extra: dict[str, Any]
    status: ItemStatus
    # Set for Library titles. Library titles that nobody has liked/rated yet have no catalog row, so their
    # id is negative (-library_id); the first like / rating / watched mark creates the catalog row.
    library_id: int | None = None


class ContentPage(BaseModel):
    total: int
    items: list[ContentOut]


class ContentDetail(ContentOut):
    similar: list["RecommendationOut"] = []


class RecommendationOut(BaseModel):
    item: ContentOut
    score: float
    reason: str
    breakdown: dict[str, float] = {}


class RecommendationList(BaseModel):
    personalized: bool
    message: str | None = None
    items: list[RecommendationOut]


class FeedbackIn(BaseModel):
    """Send only the fields you want to change. reaction=null clears a like/dislike."""

    reaction: Reaction | None = None
    rating: int | None = Field(default=None, ge=MIN_RATING, le=MAX_RATING)
    consumed: bool | None = None


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class ChatOut(BaseModel):
    reply: str
    items: list[RecommendationOut] = []
    suggestions: list[str] = []


ContentDetail.model_rebuild()
