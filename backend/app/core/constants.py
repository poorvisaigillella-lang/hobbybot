"""Shared constants used by models, schemas, the recommender and the chatbot."""

# Every content item and every user interest belongs to exactly one of these categories.
CATEGORIES: tuple[str, ...] = (
    "movie",
    "series",
    "book",
    "music",
    "anime",
    "game",
    "hobby",
)

# Allowed values for Feedback.reaction
REACTIONS: tuple[str, ...] = ("like", "dislike")

# Where a recommendation was shown (stored in RecommendationHistory.source)
RECOMMENDATION_SOURCES: tuple[str, ...] = ("dashboard", "recommendations", "cross_category", "chat")

MIN_RATING = 1
MAX_RATING = 5
