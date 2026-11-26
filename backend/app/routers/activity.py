"""Feedback (like / dislike / rating / consumed) and favourites."""
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.database import get_db
from app.models import ContentItem, Favorite, Feedback, User
from app.schemas.common import Category
from app.schemas.content import ContentOut, FeedbackIn, ItemStatus
from app.services.content_service import serialize_items, status_map

router = APIRouter(prefix="/api", tags=["feedback & favorites"])


def _item_or_404(db: Session, content_id: int) -> ContentItem:
    item = db.get(ContentItem, content_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Item not found.")
    return item


@router.put("/feedback/{content_id}", response_model=ItemStatus)
def set_feedback(content_id: int, data: FeedbackIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """Update only the fields sent. Example: {"reaction": "like"} or {"consumed": true, "rating": 4}."""
    _item_or_404(db, content_id)
    fb = db.scalar(select(Feedback).where(Feedback.user_id == user.id, Feedback.content_id == content_id))
    if fb is None:
        fb = Feedback(user_id=user.id, content_id=content_id, consumed=False)
        db.add(fb)
    sent = data.model_fields_set
    if "reaction" in sent:
        fb.reaction = data.reaction
    if "rating" in sent:
        fb.rating = data.rating
    if "consumed" in sent and data.consumed is not None:
        fb.consumed = data.consumed
    if fb.reaction is None and fb.rating is None and not fb.consumed:
        if fb.id is not None:
            db.delete(fb)  # nothing left to remember
        else:
            db.expunge(fb)
    db.commit()
    return status_map(db, user.id, [content_id])[content_id]


@router.get("/feedback", response_model=list[ContentOut])
def list_feedback_items(
    kind: str = Query(default="all", pattern="^(all|liked|disliked|consumed|rated)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Feedback).where(Feedback.user_id == user.id)
    if kind == "liked":
        query = query.where(Feedback.reaction == "like")
    elif kind == "disliked":
        query = query.where(Feedback.reaction == "dislike")
    elif kind == "consumed":
        query = query.where(Feedback.consumed.is_(True))
    elif kind == "rated":
        query = query.where(Feedback.rating.is_not(None))
    rows = db.scalars(query.order_by(Feedback.updated_at.desc(), Feedback.id.desc())).all()
    return serialize_items(db, user.id, [fb.content for fb in rows])


@router.delete("/feedback", status_code=status.HTTP_204_NO_CONTENT)
def reset_feedback(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Clear all likes, dislikes, ratings and 'consumed' marks for this user."""
    db.execute(delete(Feedback).where(Feedback.user_id == user.id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/favorites", response_model=list[ContentOut])
def list_favorites(category: Category | None = None, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    query = select(Favorite).where(Favorite.user_id == user.id).order_by(Favorite.created_at.desc(), Favorite.id.desc())
    items = [fav.content for fav in db.scalars(query)]
    if category:
        items = [i for i in items if i.category == category]
    return serialize_items(db, user.id, items)


@router.post("/favorites/{content_id}", response_model=ItemStatus, status_code=status.HTTP_201_CREATED)
def add_favorite(content_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _item_or_404(db, content_id)
    exists = db.scalar(select(Favorite).where(Favorite.user_id == user.id, Favorite.content_id == content_id))
    if exists is None:
        db.add(Favorite(user_id=user.id, content_id=content_id))
        db.commit()
    return status_map(db, user.id, [content_id])[content_id]


@router.delete("/favorites/{content_id}", response_model=ItemStatus)
def remove_favorite(content_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.content_id == content_id))
    db.commit()
    return status_map(db, user.id, [content_id])[content_id]
