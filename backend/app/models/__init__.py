"""Importing this package registers every table on Base.metadata."""
from app.models.activity import Favorite, Feedback, RecommendationHistory
from app.models.content import ContentItem
from app.models.interest import UserInterest
from app.models.library import LibraryItem, LibrarySync
from app.models.user import User, UserProfile

__all__ = [
    "User",
    "UserProfile",
    "UserInterest",
    "ContentItem",
    "Feedback",
    "Favorite",
    "RecommendationHistory",
    "LibraryItem",
    "LibrarySync",
]
