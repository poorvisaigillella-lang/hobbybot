"""Steps 4-7 of the algorithm: compare, score, rank and explain.

For every catalog item i the final score is a weighted sum of three parts, each between 0 and 1:

    content_i  = cos(P, x_i)                       profile vector vs item TF-IDF vector
    genre_i    = mean over item genres/tags g of min(1, W[g] / max(W))
                                                   how strongly the user likes this item's genres
    liked_i    = clip( max_k cos(s_k, x_i) - 0.5 * max_j cos(d_j, x_i), 0, 1 )
                                                   closeness to the single most similar liked thing,
                                                   minus closeness to the most similar disliked thing

    score_i = 0.60 * content_i + 0.25 * genre_i + 0.15 * liked_i

Items the user already consumed, disliked, saved, or listed as an interest are removed, the rest
are sorted by score and the top N are returned with a human-readable reason.
"""
from collections import defaultdict

import numpy as np
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import ContentItem, RecommendationHistory, User
from app.recommender.engine import CatalogIndex, get_index
from app.recommender.features import CATEGORY_GROUP, build_document, label
from app.recommender.profile import Seed, UserTaste, build_taste
from app.services.content_service import normalize_title

W_CONTENT = 0.60
W_GENRE = 0.25
W_LIKED = 0.15
W_CATEGORY = 0.05  # small bonus for categories the user said they enjoy during onboarding
DISLIKE_PENALTY = 0.5
MIN_SCORE = 0.05
HISTORY_LIMIT = 300

NO_SIGNALS_MESSAGE = (
    "Add a few movies, books, songs or hobbies you enjoy (or like some items in Explore) "
    "and HobbyBot will start recommending things for you."
)


class Recommender:
    """Builds the user's taste once and answers several recommendation questions with it."""

    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.index: CatalogIndex = get_index(db)
        self.taste: UserTaste = build_taste(db, user, self.index)
        self._compute_scores()

    # ---------- scoring ----------

    def _compute_scores(self) -> None:
        index, taste = self.index, self.taste
        n = len(index.items)
        self.content = np.zeros(n)
        self.genre = np.zeros(n)
        self.liked = np.zeros(n)
        self.seed_sims = np.zeros((n, 0))
        if n == 0 or not taste.has_signals:
            self.score = np.zeros(n)
            return

        self.content = np.clip(index.similarities(taste.vector), 0, 1)

        weights = taste.genre_weights
        max_weight = max(weights.values()) if weights else 0
        for row, item in enumerate(index.items):
            terms = list(item.genres) + list(item.tags)
            if terms and max_weight > 0:
                self.genre[row] = float(np.mean([min(1.0, weights.get(t, 0) / max_weight) for t in terms]))

        if taste.positive_seeds:
            positive = np.stack([s.vector for s in taste.positive_seeds])
            self.seed_sims = index.matrix @ positive.T  # (n_items, n_seeds)
            best_positive = self.seed_sims.max(axis=1)
        else:
            best_positive = np.zeros(n)
        if taste.negative_seeds:
            negative = np.stack([s.vector for s in taste.negative_seeds])
            best_negative = (index.matrix @ negative.T).max(axis=1)
        else:
            best_negative = np.zeros(n)
        self.liked = np.clip(best_positive - DISLIKE_PENALTY * best_negative, 0, 1)

        self.score = W_CONTENT * self.content + W_GENRE * self.genre + W_LIKED * self.liked
        if taste.favorite_categories:
            liked_category = np.array([item.category in taste.favorite_categories for item in index.items])
            self.score = self.score + W_CATEGORY * liked_category * (self.content > 0)

    def _is_excluded(self, item: ContentItem) -> bool:
        if item.id in self.taste.excluded_ids:
            return True
        return (CATEGORY_GROUP[item.category], normalize_title(item.title)) in self.taste.excluded_titles

    def _breakdown(self, row: int) -> dict[str, float]:
        return {
            "content_similarity": round(float(self.content[row]), 3),
            "genre_match": round(float(self.genre[row]), 3),
            "liked_similarity": round(float(self.liked[row]), 3),
        }

    # ---------- explanations ----------

    def _best_seed(self, row: int, seeds_mask=None) -> tuple[Seed | None, float]:
        if self.seed_sims.shape[1] == 0:
            return None, 0.0
        sims = self.seed_sims[row].copy()
        weights = np.array([min(1.0, s.weight) for s in self.taste.positive_seeds])
        sims = sims * weights
        if seeds_mask is not None:
            sims = np.where(seeds_mask, sims, -1)
        best = int(np.argmax(sims))
        if sims[best] <= 0:
            return None, 0.0
        return self.taste.positive_seeds[best], float(self.seed_sims[row, best])

    @staticmethod
    def _shared(item: ContentItem, seed: Seed | None, limit: int = 3) -> list[str]:
        if seed is None:
            return []
        item_terms = list(item.genres) + list(item.tags)
        return [t for t in item_terms if t in seed.terms][:limit]

    def _reason(self, row: int) -> str:
        item = self.index.items[row]
        seed, _ = self._best_seed(row)
        shared = self._shared(item, seed)
        if seed is None:
            top = sorted(
                (t for t in list(item.genres) + list(item.tags) if t in self.taste.genre_weights),
                key=lambda t: -self.taste.genre_weights[t],
            )[:3]
            return f"Matches your interest in {', '.join(top)}" if top else "Matches your overall taste profile"
        if seed.kind == "genres":
            return f"Matches {seed.label}: {', '.join(shared)}" if shared else f"Fits {seed.label}"
        if seed.kind == "creators":
            return f"From creators you like ({seed.label})"
        if seed.kind == "pref":
            return f"Fits your {seed.label}" + (f": {', '.join(shared)}" if shared else "")
        shared_text = f" · shared themes: {', '.join(shared)}" if shared else ""
        if seed.group != CATEGORY_GROUP[item.category]:
            return f"Because you enjoyed the {label(seed.category)} “{seed.label}”{shared_text}"
        return f"Because you liked “{seed.label}”{shared_text}"

    def _result(self, row: int, score: float | None = None, reason: str | None = None) -> dict:
        return {
            "item": self.index.items[row],
            "score": round(float(self.score[row] if score is None else score), 4),
            "reason": reason or self._reason(row),
            "breakdown": self._breakdown(row),
        }

    # ---------- public API ----------

    @property
    def personalized(self) -> bool:
        return self.taste.has_signals

    def recommend(
        self,
        categories: set[str] | None = None,
        limit: int = 12,
        genres: set[str] | None = None,
        exclude_ids: set[int] | None = None,
        per_category_cap: int | None = None,
    ) -> list[dict]:
        """Top-N personalised items, optionally limited to categories and/or genres/tags."""
        if not self.personalized:
            return []
        exclude_ids = exclude_ids or set()
        per_category: dict[str, int] = defaultdict(int)
        results = []
        for row in np.argsort(-self.score):
            item = self.index.items[row]
            if self.score[row] < MIN_SCORE:
                break
            if categories and item.category not in categories:
                continue
            if genres and not (set(item.genres) | set(item.tags)) & genres:
                continue
            if item.id in exclude_ids or self._is_excluded(item):
                continue
            if per_category_cap and per_category[item.category] >= per_category_cap:
                continue
            per_category[item.category] += 1
            results.append(self._result(row))
            if len(results) >= limit:
                break
        return results

    def cross_category(self, limit: int = 8, per_category_cap: int = 2) -> list[dict]:
        """Items from a different kind of category than the liked thing they resemble most.
        (sci-fi movie -> sci-fi book / game; photography hobby -> travel; romantic song -> romance movie)."""
        if not self.personalized or self.seed_sims.shape[1] == 0:
            return []
        seed_groups = [s.group for s in self.taste.positive_seeds]
        candidates = []
        for row, item in enumerate(self.index.items):
            if self._is_excluded(item):
                continue
            mask = np.array([g != CATEGORY_GROUP[item.category] for g in seed_groups])
            if not mask.any():
                continue
            seed, sim = self._best_seed(row, mask)
            if seed is None or sim < 0.08:
                continue
            cross_score = 0.7 * sim + 0.3 * float(self.genre[row])
            candidates.append((cross_score, row, seed))
        candidates.sort(key=lambda c: -c[0])

        per_category: dict[str, int] = defaultdict(int)
        results = []
        for cross_score, row, seed in candidates:
            item = self.index.items[row]
            if per_category[item.category] >= per_category_cap:
                continue
            per_category[item.category] += 1
            shared = self._shared(item, seed)
            target = label(item.category)
            if seed.kind == "genres" and shared:
                reason = f"You love {', '.join(shared)} {label(seed.category, True)} → a {target} with the same themes"
            elif seed.kind == "pref":
                reason = f"Matches your {seed.label} → a {target} you might enjoy"
            elif seed.kind == "title":
                link = f"shares {', '.join(shared)} with it" if shared else "has a similar feel"
                reason = f"You enjoyed the {label(seed.category)} “{seed.label}” → this {target} {link}"
            else:
                reason = f"Connects your {label(seed.category, True)} taste to {label(item.category, True)}"
            results.append(self._result(row, cross_score, reason))
            if len(results) >= limit:
                break
        return results

    def discover(self, limit: int = 6) -> list[dict]:
        """'Discover Something New': relevant items from categories and genres the user hasn't explored."""
        if not self.personalized:
            return []
        known = self.taste.genre_weights
        top_content = float(self.content.max()) or 1.0
        candidates = []
        for row, item in enumerate(self.index.items):
            if self._is_excluded(item):
                continue
            item_genres = list(item.genres)
            new_genres = [g for g in item_genres if g not in known]
            novelty = len(new_genres) / len(item_genres) if item_genres else 0
            unexplored = self.taste.group_counts[CATEGORY_GROUP[item.category]] == 0
            relevance = float(self.content[row]) / top_content  # 0-1, relative to the best match
            if relevance < 0.05 and not unexplored:
                continue
            score = 0.50 * relevance + 0.30 * novelty + 0.20 * (1.0 if unexplored else 0.0)
            candidates.append((score, row, unexplored, new_genres))
        candidates.sort(key=lambda c: -c[0])

        per_category: dict[str, int] = defaultdict(int)
        results = []
        for score, row, unexplored, new_genres in candidates:
            item = self.index.items[row]
            if per_category[item.category] >= 2:
                continue
            per_category[item.category] += 1
            if unexplored:
                reason = f"Something new: you haven't explored {label(item.category, True)} yet"
            elif new_genres:
                reason = f"Try a new genre: {', '.join(new_genres[:2])}"
            else:
                reason = "A fresh pick outside your usual favourites"
            results.append(self._result(row, score, reason))
            if len(results) >= limit:
                break
        return results

    def similar_to(self, content_id: int, limit: int = 6, skip_excluded: bool = False) -> list[dict]:
        """Items most similar to one catalog item, nudged slightly towards the user's taste."""
        base = self.index.vector_for_item(content_id)
        if base is None:
            return []
        sims = np.clip(self.index.similarities(base), 0, 1)
        blended = 0.8 * sims + 0.2 * self.content
        source = self.index.items[self.index.position[content_id]]
        results = []
        for row in np.argsort(-blended):
            item = self.index.items[row]
            if item.id == content_id or sims[row] <= 0.02:
                continue
            if skip_excluded and self._is_excluded(item):
                continue
            shared = [t for t in list(item.genres) + list(item.tags) if t in set(source.genres) | set(source.tags)][:3]
            reason = f"Similar to “{source.title}”" + (f": {', '.join(shared)}" if shared else "")
            results.append(self._result(row, float(blended[row]), reason))
            if len(results) >= limit:
                break
        return results

    def search(self, text: str, categories: set[str] | None = None, limit: int = 6) -> list[dict]:
        """Free-text search over the catalog by TF-IDF similarity (used by the chatbot)."""
        if not self.index.items:
            return []
        query = self.index.vector_for_text(build_document(text=text))
        if not np.any(query):
            return []
        sims = self.index.similarities(query)
        combined = 0.75 * sims + 0.25 * self.content
        results = []
        for row in np.argsort(-combined):
            item = self.index.items[row]
            if sims[row] < 0.05:
                continue
            if categories and item.category not in categories:
                continue
            if self._is_excluded(item):
                continue
            results.append(self._result(row, float(combined[row]), "Matches what you asked for"))
            if len(results) >= limit:
                break
        return results

    def top_terms(self, limit: int = 10) -> list[str]:
        weights = self.taste.genre_weights
        return [t for t, _ in sorted(weights.items(), key=lambda kv: -kv[1])[:limit]]


def log_history(db: Session, user_id: int, results: list[dict], source: str) -> None:
    """Step 7 bookkeeping: remember what was shown (kept to the latest HISTORY_LIMIT rows)."""
    if not results:
        return
    for rec in results:
        db.add(RecommendationHistory(user_id=user_id, content_id=rec["item"].id, score=rec["score"],
                                     reason=rec["reason"][:500], source=source))
    db.flush()
    keep = select(RecommendationHistory.id).where(RecommendationHistory.user_id == user_id).order_by(
        RecommendationHistory.id.desc()).limit(HISTORY_LIMIT)
    db.execute(delete(RecommendationHistory).where(
        RecommendationHistory.user_id == user_id, RecommendationHistory.id.not_in(keep)))
    db.commit()
