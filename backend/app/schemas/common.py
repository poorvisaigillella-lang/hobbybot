"""Small shared types and helpers for request/response schemas."""
from typing import Literal

Category = Literal["movie", "series", "book", "music", "anime", "game", "hobby"]
Reaction = Literal["like", "dislike"]


def clean_terms(values: list[str] | None, max_items: int = 30) -> list[str]:
    """Lowercase, trim and de-duplicate a list of genres/tags, keeping order."""
    seen: list[str] = []
    for value in values or []:
        term = " ".join(str(value).strip().lower().split())
        if term and term not in seen and len(term) <= 60:
            seen.append(term)
    return seen[:max_items]


def clean_names(values: list[str] | None, max_items: int = 30) -> list[str]:
    """Trim and de-duplicate names (keeps their capitalisation)."""
    seen: list[str] = []
    lowered: set[str] = set()
    for value in values or []:
        name = " ".join(str(value).strip().split())
        if name and name.lower() not in lowered and len(name) <= 100:
            seen.append(name)
            lowered.add(name.lower())
    return seen[:max_items]
