from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.constants import CATEGORIES, MAX_RATING, MIN_RATING
from app.schemas.common import Category, clean_names, clean_terms


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    bio: str | None = None
    favorite_genres: dict[str, list[str]] = {}
    favorite_creators: dict[str, list[str]] = {}
    preferences: dict[str, Any] = {}
    onboarding_complete: bool = False


class ProfileUpdate(BaseModel):
    bio: str | None = Field(default=None, max_length=1000)
    favorite_genres: dict[str, list[str]] | None = None
    favorite_creators: dict[str, list[str]] | None = None
    preferences: dict[str, Any] | None = None
    onboarding_complete: bool | None = None

    @field_validator("favorite_genres")
    @classmethod
    def check_genres(cls, value):
        if value is None:
            return None
        bad = [k for k in value if k not in CATEGORIES]
        if bad:
            raise ValueError(f"Unknown categories: {', '.join(bad)}")
        return {k: clean_terms(v) for k, v in value.items()}

    @field_validator("favorite_creators")
    @classmethod
    def check_creators(cls, value):
        if value is None:
            return None
        bad = [k for k in value if k not in CATEGORIES]
        if bad:
            raise ValueError(f"Unknown categories: {', '.join(bad)}")
        return {k: clean_names(v) for k, v in value.items()}

    @field_validator("preferences")
    @classmethod
    def check_preferences(cls, value):
        if value is None:
            return None
        if len(value) > 30:
            raise ValueError("Too many preference fields.")
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            if isinstance(item, list):
                cleaned[key] = clean_names(item)
            elif isinstance(item, (str, int, float, bool)) or item is None:
                cleaned[key] = item.strip()[:200] if isinstance(item, str) else item
            else:
                raise ValueError(f"Preference '{key}' must be text, a number, true/false or a list.")
        return cleaned


class InterestIn(BaseModel):
    category: Category
    title: str = Field(min_length=1, max_length=200)
    creator: str | None = Field(default=None, max_length=200)
    genres: list[str] = []
    tags: list[str] = []
    rating: int | None = Field(default=None, ge=MIN_RATING, le=MAX_RATING)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = " ".join(value.strip().split())
        if not value:
            raise ValueError("Title cannot be empty.")
        return value

    @field_validator("creator", "notes")
    @classmethod
    def blank_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("genres", "tags")
    @classmethod
    def clean_lists(cls, value: list[str]) -> list[str]:
        return clean_terms(value)


class InterestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: str
    title: str
    creator: str | None
    genres: list[str]
    tags: list[str]
    rating: int | None
    notes: str | None
    content_id: int | None
    image_url: str | None = None
    fallback_image: str | None = None
    year: int | None = None
    created_at: datetime
    updated_at: datetime
