"""Checks the database schema: relationships, constraints and cascade deletes."""
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import (
    ContentItem,
    Favorite,
    Feedback,
    RecommendationHistory,
    User,
    UserInterest,
    UserProfile,
)


def make_user(db, email="asha@example.com"):
    user = User(name="Asha", email=email, password_hash="not-a-real-hash")
    user.profile = UserProfile(favorite_genres={"movie": ["sci-fi"]})
    db.add(user)
    db.commit()
    return user


def make_item(db, title="Interstellar", category="movie"):
    item = ContentItem(
        title=title,
        category=category,
        description="Explorers travel through a wormhole.",
        genres=["sci-fi", "drama"],
        tags=["space", "time"],
    )
    db.add(item)
    db.commit()
    return item


def test_create_user_with_profile_interests_and_activity(db):
    user = make_user(db)
    item = make_item(db)

    db.add_all(
        [
            UserInterest(user_id=user.id, content_id=item.id, category="movie", title="Interstellar",
                         genres=["sci-fi"], rating=5),
            UserInterest(user_id=user.id, category="hobby", title="Photography"),  # free-text entry
            Feedback(user_id=user.id, content_id=item.id, reaction="like", rating=4, consumed=True),
            Favorite(user_id=user.id, content_id=item.id),
            RecommendationHistory(user_id=user.id, content_id=item.id, score=0.87, reason="Because you like sci-fi"),
        ]
    )
    db.commit()
    db.refresh(user)

    assert user.profile.favorite_genres == {"movie": ["sci-fi"]}
    assert len(user.interests) == 2
    assert user.feedback[0].content.title == "Interstellar"
    assert user.favorites[0].created_at is not None
    assert user.recommendation_history[0].score == pytest.approx(0.87)


def test_email_must_be_unique(db):
    make_user(db)
    with pytest.raises(IntegrityError):
        make_user(db)


def test_invalid_category_is_rejected(db):
    with pytest.raises(IntegrityError):
        make_item(db, category="podcast")


def test_rating_must_be_between_1_and_5(db):
    user = make_user(db)
    db.add(UserInterest(user_id=user.id, category="book", title="Dune", rating=7))
    with pytest.raises(IntegrityError):
        db.commit()


def test_one_feedback_row_per_user_and_item(db):
    user = make_user(db)
    item = make_item(db)
    db.add(Feedback(user_id=user.id, content_id=item.id, reaction="like"))
    db.commit()
    db.add(Feedback(user_id=user.id, content_id=item.id, reaction="dislike"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_deleting_user_deletes_their_data_but_not_catalog(db):
    user = make_user(db)
    item = make_item(db)
    db.add_all(
        [
            UserInterest(user_id=user.id, category="movie", title="Interstellar"),
            Feedback(user_id=user.id, content_id=item.id, reaction="like"),
            Favorite(user_id=user.id, content_id=item.id),
        ]
    )
    db.commit()

    db.delete(user)
    db.commit()

    assert db.scalars(select(UserProfile)).all() == []
    assert db.scalars(select(UserInterest)).all() == []
    assert db.scalars(select(Feedback)).all() == []
    assert db.scalars(select(Favorite)).all() == []
    assert db.get(ContentItem, item.id) is not None


def test_deleting_catalog_item_keeps_interest_but_unlinks_it(db):
    user = make_user(db)
    item = make_item(db)
    interest = UserInterest(user_id=user.id, content_id=item.id, category="movie", title="Interstellar")
    db.add(interest)
    db.commit()

    db.delete(item)
    db.commit()
    db.expire_all()

    kept = db.get(UserInterest, interest.id)
    assert kept is not None and kept.content_id is None
