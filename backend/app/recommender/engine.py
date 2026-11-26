"""TF-IDF index of the whole catalog (Step 2 of the algorithm).

Every catalog item becomes one row of an L2-normalised TF-IDF matrix. Because rows have length 1,
the cosine similarity between two vectors is just their dot product.

The index is cached in memory and rebuilt automatically when the catalog changes.
"""
from dataclasses import dataclass

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ContentItem
from app.recommender.features import item_document


@dataclass
class CatalogIndex:
    items: list[ContentItem]
    position: dict[int, int]  # content id -> row number
    vectorizer: TfidfVectorizer
    matrix: np.ndarray  # shape (n_items, n_terms), each row L2-normalised

    @classmethod
    def build(cls, items: list[ContentItem]) -> "CatalogIndex":
        vectorizer = TfidfVectorizer(
            stop_words="english",
            sublinear_tf=True,  # 1 + log(tf): repeated words help, but with diminishing returns
            token_pattern=r"(?u)\b\w\w+\b",
        )
        if not items:  # empty catalog: keep a valid (empty) index instead of crashing
            vectorizer.fit(["placeholder"])
            return cls(items=[], position={}, vectorizer=vectorizer, matrix=np.zeros((0, 1)))
        matrix = vectorizer.fit_transform([item_document(i) for i in items]).toarray()
        return cls(
            items=items,
            position={item.id: n for n, item in enumerate(items)},
            vectorizer=vectorizer,
            matrix=matrix,
        )

    def vector_for_item(self, content_id: int) -> np.ndarray | None:
        row = self.position.get(content_id)
        return None if row is None else self.matrix[row]

    def vector_for_text(self, document: str) -> np.ndarray:
        vector = self.vectorizer.transform([document]).toarray()[0]
        norm = np.linalg.norm(vector)
        return vector / norm if norm > 0 else vector

    def similarities(self, vector: np.ndarray) -> np.ndarray:
        """Cosine similarity of `vector` (unit length) with every catalog item."""
        return self.matrix @ vector


_cache: dict = {"key": None, "index": None}


def get_index(db: Session) -> CatalogIndex:
    count, last_update, max_id = db.execute(
        select(func.count(ContentItem.id), func.max(ContentItem.updated_at), func.max(ContentItem.id))
    ).one()
    key = (str(db.get_bind().url), count, str(last_update), max_id)
    if _cache["key"] != key:
        items = list(db.scalars(select(ContentItem).order_by(ContentItem.id)))
        _cache["index"] = CatalogIndex.build(items)
        _cache["key"] = key
    return _cache["index"]
