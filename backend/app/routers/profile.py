"""User profile (general preferences) and the My Interests list."""
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.database import get_db
from app.models import User, UserInterest, UserProfile
from app.schemas.common import Category
from app.schemas.profile import InterestIn, InterestOut, ProfileOut, ProfileUpdate
from app.services.content_service import find_catalog_match

router = APIRouter(prefix="/api", tags=["profile"])


def _profile(user: User, db: Session) -> UserProfile:
    if user.profile is None:
        user.profile = UserProfile(favorite_genres={}, favorite_creators={}, preferences={})
        db.commit()
    return user.profile


@router.get("/profile", response_model=ProfileOut)
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _profile(user, db)


@router.put("/profile", response_model=ProfileOut)
def update_profile(data: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = _profile(user, db)
    # JSON columns are replaced with new dicts (not mutated) so SQLAlchemy notices the change.
    if data.bio is not None:
        profile.bio = data.bio.strip() or None
    if data.favorite_genres is not None:
        profile.favorite_genres = {**(profile.favorite_genres or {}), **data.favorite_genres}
    if data.favorite_creators is not None:
        profile.favorite_creators = {**(profile.favorite_creators or {}), **data.favorite_creators}
    if data.preferences is not None:
        profile.preferences = {**(profile.preferences or {}), **data.preferences}
    if data.onboarding_complete is not None:
        profile.onboarding_complete = data.onboarding_complete
    db.commit()
    db.refresh(profile)
    return profile


def _apply_interest(entry: UserInterest, data: InterestIn, db: Session) -> None:
    entry.category = data.category
    entry.title = data.title
    entry.creator = data.creator
    entry.genres = data.genres
    entry.tags = data.tags
    entry.rating = data.rating
    entry.notes = data.notes
    match = find_catalog_match(db, data.category, data.title)
    entry.content_id = match.id if match else None
    if match:
        # Fill in what the user left blank from our catalog, so the recommender has features to use.
        if not entry.genres:
            entry.genres = list(match.genres)
        if not entry.tags:
            entry.tags = list(match.tags)
        if not entry.creator:
            entry.creator = match.creator


@router.get("/interests", response_model=list[InterestOut])
def list_interests(
    category: Category | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(UserInterest).where(UserInterest.user_id == user.id)
    if category:
        query = query.where(UserInterest.category == category)
    return db.scalars(query.order_by(UserInterest.created_at.desc(), UserInterest.id.desc())).all()


@router.post("/interests", response_model=InterestOut, status_code=status.HTTP_201_CREATED)
def add_interest(data: InterestIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    existing = db.scalars(
        select(UserInterest).where(UserInterest.user_id == user.id, UserInterest.category == data.category)
    ).all()
    if any(e.title.lower() == data.title.lower() for e in existing):
        raise HTTPException(status.HTTP_409_CONFLICT, f"'{data.title}' is already in your interests.")
    entry = UserInterest(user_id=user.id)
    _apply_interest(entry, data, db)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def _owned(interest_id: int, user: User, db: Session) -> UserInterest:
    entry = db.get(UserInterest, interest_id)
    if entry is None or entry.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Interest not found.")
    return entry


@router.put("/interests/{interest_id}", response_model=InterestOut)
def update_interest(
    interest_id: int, data: InterestIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    entry = _owned(interest_id, user, db)
    _apply_interest(entry, data, db)
    db.commit()
    db.refresh(entry)
    return entry


@router.delete("/interests/{interest_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_interest(interest_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_owned(interest_id, user, db))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
