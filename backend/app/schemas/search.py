from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.core.constants import MAX_RATING, MIN_RATING

SearchGroup = Literal["watch", "movie", "series", "book", "music", "anime", "game", "hobby"]


class SearchResult(BaseModel):
    key: str
    source: str  # "catalog" or the outside API name
    category: str
    title: str
    year: int | None = None
    creator: str | None = None
    subtitle: str = ""
    genres: list[str] = []
    description: str = ""
    image_url: str | None = None
    fallback_image: str | None = None
    content_id: int | None = None  # set when the title is already in HobbyBot's catalog


class SearchResponse(BaseModel):
    results: list[SearchResult]
    external_ok: bool = True
    provider: str = ""
    message: str | None = None


class SelectIn(BaseModel):
    """Add a search result to My Interests: either a catalog item (content_id) or an outside result (key)."""

    key: str | None = Field(default=None, max_length=300)
    content_id: int | None = None
    rating: int | None = Field(default=None, ge=MIN_RATING, le=MAX_RATING)

    @model_validator(mode="after")
    def one_of(self):
        if not self.key and not self.content_id:
            raise ValueError("Pick a search result to add.")
        return self


class Showcase(BaseModel):
    categories: dict[str, list[str]]
    hobbies: dict[str, str]
    extra: dict[str, Any] = {}
