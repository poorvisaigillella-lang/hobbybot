"""Step 2 of the algorithm: turn items and user entries into text "documents" for TF-IDF.

Genres and tags become single tokens ("sci-fi" -> "sci_fi", "time travel" -> "time_travel") so
they match exactly across categories. Genres are repeated so they weigh more than tags, and tags
more than plain description words.
"""
import re

GENRE_REPEAT = 3
TAG_REPEAT = 2

CATEGORY_LABELS = {
    "movie": ("movie", "movies"),
    "series": ("web series", "web series"),
    "book": ("book", "books"),
    "music": ("song", "music"),
    "anime": ("anime", "anime"),
    "game": ("game", "games"),
    "hobby": ("hobby", "hobbies"),
}

# Categories that count as the "same kind" when deciding what is a cross-category recommendation.
CATEGORY_GROUP = {
    "movie": "watch",
    "series": "watch",
    "book": "book",
    "music": "music",
    "anime": "anime",
    "game": "game",
    "hobby": "hobby",
}


def label(category: str, plural: bool = False) -> str:
    singular, many = CATEGORY_LABELS.get(category, (category, category))
    return many if plural else singular


def term_token(term: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", term.lower()).strip("_")


def build_document(
    genres: list[str] | None = None,
    tags: list[str] | None = None,
    creator: str | None = None,
    text: str = "",
) -> str:
    parts: list[str] = []
    for genre in genres or []:
        token = term_token(genre)
        if token:
            parts.extend([token] * GENRE_REPEAT)
    for tag in tags or []:
        token = term_token(tag)
        if token:
            parts.extend([token] * TAG_REPEAT)
            if "_" in token:  # also keep the individual words of multi-word tags
                parts.extend(token.split("_"))
    if creator:
        parts.append(term_token(creator))
    if text:
        parts.append(text.lower())
    return " ".join(parts)


def item_document(item) -> str:
    return build_document(item.genres, item.tags, item.creator, f"{item.title} {item.description}")
