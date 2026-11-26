"""Steps 1 and 3 of the algorithm: collect a user's signals and build their interest profile.

Every signal (an interest entry, a like, a favourite, a favourite genre...) becomes a TF-IDF
vector with a weight. The user profile vector is the weighted sum of these vectors:

    P = normalise( max(0, sum_k  w_k * v_k) )

Positive weights pull the profile towards things the user enjoys; dislikes and low ratings have
negative weights and push it away. The same signals also build a genre-weight table used for
genre matching.
"""
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Favorite, Feedback, User, UserInterest
from app.recommender.engine import CatalogIndex
from app.recommender.features import CATEGORY_GROUP, build_document, label
from app.services.content_service import normalize_title
from app.services.external.genres import derive_from_text

# Star rating -> signal weight. 3 stars is mildly positive; 1-2 stars count against similar items.
RATING_WEIGHT = {5: 1.0, 4: 0.7, 3: 0.3, 2: -0.4, 1: -0.8}
UNRATED_INTEREST_WEIGHT = 0.6
LIKE_WEIGHT = 1.0
DISLIKE_WEIGHT = -1.0
FAVORITE_WEIGHT = 0.9
CONSUMED_ONLY_WEIGHT = 0.3
FAVORITE_GENRES_WEIGHT = 0.7
FAVORITE_CREATORS_WEIGHT = 0.5
PREFERENCE_WEIGHT = 0.5
PREFERENCE_SEEDS = {"music_mood": ("music", "music mood"), "gaming_style": ("game", "gaming style")}
LANGUAGE_WEIGHT = 0.35
BIO_WEIGHT = 0.4
# Preferred languages -> catalog tags that indicate content in / from that language
LANGUAGE_TERMS = {
    "hindi": ["bollywood", "india"], "tamil": ["india"], "telugu": ["india"], "malayalam": ["india"],
    "kannada": ["india"], "marathi": ["india"], "bengali": ["india"], "punjabi": ["india"],
    "japanese": ["japan"], "korean": ["korea"], "spanish": ["spain"], "french": ["france"], "german": ["germany"],
}


@dataclass
class Seed:
    """One thing the user likes (or dislikes), used to explain recommendations."""

    label: str  # e.g. "Interstellar" or "your favourite movie genres"
    category: str
    vector: np.ndarray
    weight: float
    terms: set[str]
    kind: str  # "title" or "genres" or "creators"

    @property
    def group(self) -> str:
        return CATEGORY_GROUP.get(self.category, self.category)


@dataclass
class UserTaste:
    vector: np.ndarray | None
    genre_weights: dict[str, float]
    positive_seeds: list[Seed]
    negative_seeds: list[Seed]
    excluded_ids: set[int]
    excluded_titles: set[tuple[str, str]]
    group_counts: Counter = field(default_factory=Counter)
    favorite_categories: set[str] = field(default_factory=set)

    @property
    def has_signals(self) -> bool:
        return self.vector is not None


def _add(seeds: dict, key, seed: Seed) -> None:
    """Merge signals about the same item (e.g. an interest entry and a like) into one seed."""
    if key in seeds:
        seeds[key].weight += seed.weight
        seeds[key].terms |= seed.terms
    else:
        seeds[key] = seed


def build_taste(db: Session, user: User, index: CatalogIndex) -> UserTaste:
    seeds: dict = {}
    excluded_ids: set[int] = set()
    excluded_titles: set[tuple[str, str]] = set()
    items_by_id = {item.id: item for item in index.items}

    # 1. Interest entries ("I watched / read / listen to / do this")
    for entry in db.scalars(select(UserInterest).where(UserInterest.user_id == user.id)):
        weight = RATING_WEIGHT.get(entry.rating, UNRATED_INTEREST_WEIGHT) if entry.rating else UNRATED_INTEREST_WEIGHT
        excluded_titles.add((CATEGORY_GROUP[entry.category], normalize_title(entry.title)))
        vector = index.vector_for_item(entry.content_id) if entry.content_id else None
        if entry.content_id:
            excluded_ids.add(entry.content_id)
        if vector is None:
            vector = index.vector_for_text(
                build_document(entry.genres, entry.tags, entry.creator, f"{entry.title} {entry.notes or ''}")
            )
        key = ("item", entry.content_id) if entry.content_id else ("text", entry.category, entry.title.lower())
        _add(seeds, key, Seed(entry.title, entry.category, vector, weight,
                              set(entry.genres) | set(entry.tags), "title"))

    # 2. Feedback on catalog items (like / dislike / star rating / consumed)
    for fb in db.scalars(select(Feedback).where(Feedback.user_id == user.id)):
        item = items_by_id.get(fb.content_id)
        if item is None:
            continue
        weight = 0.0
        if fb.reaction == "like":
            weight += LIKE_WEIGHT
        elif fb.reaction == "dislike":
            weight += DISLIKE_WEIGHT
        if fb.rating:
            weight += RATING_WEIGHT[fb.rating]
        if fb.consumed and not fb.reaction and not fb.rating:
            weight += CONSUMED_ONLY_WEIGHT
        if fb.consumed or fb.reaction == "dislike":
            excluded_ids.add(item.id)  # never recommend things already consumed or disliked
        if weight:
            _add(seeds, ("item", item.id), Seed(item.title, item.category, index.vector_for_item(item.id),
                                                weight, set(item.genres) | set(item.tags), "title"))

    # 3. Favourites
    for content_id in db.scalars(select(Favorite.content_id).where(Favorite.user_id == user.id)):
        item = items_by_id.get(content_id)
        if item is None:
            continue
        excluded_ids.add(item.id)  # already saved, no need to recommend it again
        _add(seeds, ("item", item.id), Seed(item.title, item.category, index.vector_for_item(item.id),
                                            FAVORITE_WEIGHT, set(item.genres) | set(item.tags), "title"))

    # 4. Favourite genres and creators from the profile
    profile = user.profile
    if profile:
        for category, genres in (profile.favorite_genres or {}).items():
            if genres:
                vector = index.vector_for_text(build_document(genres=genres))
                _add(seeds, ("genres", category), Seed(f"your favourite {label(category)} genres",
                                                        category, vector, FAVORITE_GENRES_WEIGHT, set(genres), "genres"))
        # Preference dropdowns whose values are catalog tags (e.g. music mood "calm", gaming style "story")
        prefs = profile.preferences or {}
        for pref_key, (category, name) in PREFERENCE_SEEDS.items():
            value = prefs.get(pref_key)
            if isinstance(value, str) and value.strip():
                term = value.strip().lower()
                vector = index.vector_for_text(build_document(tags=[term]))
                _add(seeds, ("pref", pref_key), Seed(f"{name} ({term})", category, vector, PREFERENCE_WEIGHT,
                                                     {term}, "pref"))
        if profile.bio and profile.bio.strip():
            vector = index.vector_for_text(build_document(text=profile.bio))
            if np.any(vector):
                genres, _ = derive_from_text(profile.bio)
                _add(seeds, ("pref", "bio"), Seed("description of what you enjoy", "profile", vector, BIO_WEIGHT,
                                                  set(genres), "pref"))
        languages = [str(lang).lower() for lang in prefs.get("languages") or [] if isinstance(lang, str)]
        language_terms = sorted({t for lang in languages for t in LANGUAGE_TERMS.get(lang, [])})
        if language_terms:
            vector = index.vector_for_text(build_document(tags=language_terms))
            names = ", ".join(lang.title() for lang in languages if lang in LANGUAGE_TERMS)
            _add(seeds, ("pref", "languages"), Seed(f"preferred languages ({names})", "language", vector,
                                                    LANGUAGE_WEIGHT, set(language_terms), "pref"))
        for category, creators in (profile.favorite_creators or {}).items():
            if creators:
                vector = index.vector_for_text(build_document(text=" ".join(creators)))
                _add(seeds, ("creators", category), Seed(", ".join(creators[:2]), category, vector,
                                                          FAVORITE_CREATORS_WEIGHT, set(), "creators"))

    # Build the profile vector and the genre-weight table
    all_seeds = [s for s in seeds.values() if s.weight != 0]
    total = np.zeros(index.matrix.shape[1]) if index.items else None
    genre_weights: Counter = Counter()
    group_counts: Counter = Counter()
    for seed in all_seeds:
        if total is not None and np.any(seed.vector):
            total += seed.weight * seed.vector
        for term in seed.terms:
            genre_weights[term] += seed.weight if seed.weight > 0 else seed.weight * 0.5
        if seed.weight > 0:
            group_counts[seed.group] += 1

    vector = None
    if total is not None:
        total = np.maximum(total, 0)  # dislikes can cancel interest but not go below zero
        norm = np.linalg.norm(total)
        if norm > 0:
            vector = total / norm

    return UserTaste(
        vector=vector,
        genre_weights={g: w for g, w in genre_weights.items() if w > 0},
        positive_seeds=[s for s in all_seeds if s.weight > 0 and np.any(s.vector)],
        negative_seeds=[s for s in all_seeds if s.weight < 0 and np.any(s.vector)],
        excluded_ids=excluded_ids,
        excluded_titles=excluded_titles,
        group_counts=group_counts,
        favorite_categories={c for c in ((profile.preferences or {}).get("favorite_categories") or [])
                             if isinstance(c, str)} if profile else set(),
    )
