"""Personalised recommendations, cross-category picks, discovery and the dashboard."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.database import get_db
from app.models import Favorite, Feedback, User, UserInterest
from app.recommender.recommend import NO_SIGNALS_MESSAGE, Recommender, log_history
from app.routers.content import recs_out
from app.schemas.common import Category
from app.schemas.content import RecommendationList
from app.schemas.profile import InterestOut
from app.services.content_service import serialize_items

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


def _wrap(db, user, rec: Recommender, results: list[dict], empty_message: str) -> RecommendationList:
    if not rec.personalized:
        return RecommendationList(personalized=False, message=NO_SIGNALS_MESSAGE, items=[])
    return RecommendationList(
        personalized=True,
        message=None if results else empty_message,
        items=recs_out(db, user.id, results),
    )


@router.get("", response_model=RecommendationList)
def recommendations(
    category: Category | None = None,
    limit: int = Query(default=12, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = Recommender(db, user)
    results = rec.recommend(
        categories={category} if category else None,
        limit=limit,
        per_category_cap=None if category else 3,  # mixed list: keep it varied
    )
    log_history(db, user.id, results, "recommendations")
    return _wrap(db, user, rec, results,
                 "You've already seen everything that matches here. Try another category or Discover.")


@router.get("/cross-category", response_model=RecommendationList)
def cross_category(limit: int = Query(default=10, ge=1, le=30), user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    rec = Recommender(db, user)
    results = rec.cross_category(limit=limit)
    log_history(db, user.id, results, "cross_category")
    return _wrap(db, user, rec, results, "Add interests in more than one category to unlock cross-category picks.")


@router.get("/discover", response_model=RecommendationList)
def discover(limit: int = Query(default=8, ge=1, le=30), user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    rec = Recommender(db, user)
    return _wrap(db, user, rec, rec.discover(limit=limit), "Nothing new to discover right now.")


@router.get("/dashboard")
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Everything the dashboard needs in one request (the taste profile is built only once)."""
    rec = Recommender(db, user)
    sections = {
        "watch": rec.recommend(categories={"movie", "series"}, limit=8),
        "books": rec.recommend(categories={"book"}, limit=6),
        "music": rec.recommend(categories={"music"}, limit=6),
        "anime_games": rec.recommend(categories={"anime", "game"}, limit=6, per_category_cap=3),
        "hobbies": rec.recommend(categories={"hobby"}, limit=6),
        "cross": rec.cross_category(limit=8),
        "discover": rec.discover(limit=6),
    }
    log_history(db, user.id, [r for key in ("watch", "books", "music", "anime_games", "hobbies") for r in sections[key]],
                "dashboard")

    interests = db.scalars(select(UserInterest).where(UserInterest.user_id == user.id)
                           .order_by(UserInterest.created_at.desc(), UserInterest.id.desc())).all()
    favorites = db.scalars(select(Favorite).where(Favorite.user_id == user.id)
                           .order_by(Favorite.created_at.desc(), Favorite.id.desc()).limit(6)).all()
    stats = {
        "interests": len(interests),
        "favorites": db.scalar(select(func.count()).select_from(Favorite).where(Favorite.user_id == user.id)),
        "liked": db.scalar(select(func.count()).select_from(Feedback)
                           .where(Feedback.user_id == user.id, Feedback.reaction == "like")),
        "consumed": db.scalar(select(func.count()).select_from(Feedback)
                              .where(Feedback.user_id == user.id, Feedback.consumed.is_(True))),
    }
    return {
        "personalized": rec.personalized,
        "message": None if rec.personalized else NO_SIGNALS_MESSAGE,
        "top_interests": rec.top_terms(12),
        "hobbies": [i.title for i in interests if i.category == "hobby"],
        "stats": stats,
        "recent_interests": [InterestOut.model_validate(i).model_dump(mode="json") for i in interests[:6]],
        "recent_favorites": [c.model_dump(mode="json") for c in serialize_items(db, user.id, [f.content for f in favorites])],
        "sections": {k: [r.model_dump(mode="json") for r in recs_out(db, user.id, v)] for k, v in sections.items()},
    }
