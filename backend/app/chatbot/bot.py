"""Rule-based HobbyBot chatbot.

How a message is handled:
  1. Normalise the text and detect: categories ("movie", "book"...), genres / moods ("mystery",
     "romantic", "sad"...), a catalog title ("Interstellar") and the intent.
  2. Pick a handler by intent (greeting, help, similar-to, my profile, hobby, discover, recommend).
  3. Every handler uses the same Recommender as the rest of the app, so answers are personalised
     with the user's saved interests and feedback.
  4. If nothing matches, fall back to TF-IDF search of the whole message over the catalog.
"""
import difflib
import random
import re

from sqlalchemy.orm import Session

from app.models import User
from app.recommender.features import label
from app.recommender.recommend import Recommender
from app.services.content_service import normalize_title

CATEGORY_WORDS = {
    "movie": ["movie", "movies", "film", "films", "cinema"],
    "series": ["series", "web series", "show", "shows", "tv", "season"],
    "book": ["book", "books", "novel", "novels", "read", "reading", "author"],
    "music": ["song", "songs", "music", "listen", "artist", "track", "tracks", "playlist"],
    "anime": ["anime", "manga"],
    "game": ["game", "games", "gaming", "video game", "play"],
    "hobby": ["hobby", "hobbies", "activity", "activities", "pastime"],
}

# Words people use -> genres/tags in our catalog
GENRE_SYNONYMS = {
    "sci-fi": ["sci-fi", "scifi", "sci fi", "science fiction", "space", "futuristic"],
    "mystery": ["mystery", "mysteries", "detective", "whodunit", "murder mystery", "suspense"],
    "thriller": ["thriller", "thrillers", "thrilling", "edge of my seat"],
    "romance": ["romance", "romantic", "love story", "love stories", "love songs"],
    "comedy": ["comedy", "comedies", "funny", "hilarious", "laugh"],
    "horror": ["horror", "scary", "creepy", "spooky"],
    "fantasy": ["fantasy", "magic", "magical", "dragons"],
    "action": ["action", "fight", "fighting"],
    "adventure": ["adventure", "adventures", "quest", "exploration"],
    "drama": ["drama", "dramatic", "emotional"],
    "crime": ["crime", "heist", "gangster"],
    "historical": ["historical", "history", "period"],
    "sports": ["sports", "sport", "football", "cricket", "athlete"],
    "psychological": ["psychological", "mind-bending", "mind bending", "twist", "twists"],
    "coming-of-age": ["coming of age", "coming-of-age", "school", "college"],
    "slice-of-life": ["slice of life", "slice-of-life", "cozy", "wholesome"],
    "inspirational": ["inspirational", "inspiring", "motivational", "motivation"],
    "calm": ["calm", "relaxing", "chill", "peaceful", "soothing", "study", "focus"],
    "energetic": ["energetic", "upbeat", "workout", "gym", "hype", "party"],
    "bollywood": ["bollywood", "hindi"],
    "rock": ["rock"],
    "pop": ["pop"],
    "jazz": ["jazz"],
    "classical": ["classical", "piano"],
    "hip-hop": ["hip-hop", "hip hop", "rap"],
    "creative": ["creative", "art", "artistic"],
    "outdoor": ["outdoor", "outdoors", "nature", "outside"],
    "technology": ["technology", "tech", "coding", "programming"],
    "travel": ["travel", "travelling", "traveling", "trip"],
    "fitness": ["fitness", "exercise", "healthy"],
}

# Moods -> genres/tags that suit them
MOODS = {
    "sad": (["sad", "down", "upset", "lonely", "depressed"], {"comedy", "feel-good", "family", "inspirational"},
            "Sorry you're feeling low. Here are some feel-good picks to lift your mood"),
    "bored": (["bored", "boring"], {"adventure", "action", "mystery", "puzzles"},
              "Boredom fix incoming! Something exciting"),
    "stressed": (["stressed", "anxious", "tired", "exhausted"], {"calm", "relaxing", "slice-of-life", "cozy"},
                 "Take a breath. Here's something calm and relaxing"),
    "happy": (["happy", "excited", "great mood"], {"comedy", "adventure", "energetic", "upbeat"},
              "Love the energy! Here's something fun to match it"),
}

GREETINGS = {"hi", "hello", "hey", "hii", "hiya", "yo", "namaste", "good morning", "good evening", "good afternoon"}
THANKS = ["thank", "thanks", "thx", "awesome", "great job", "cool"]
SIMILAR_WORDS = ["similar to", "something like", "like", "same as", "more like", "such as", "if i liked", "if i loved"]

# Catalog terms that are too generic to treat as a genre request ("based on my music taste")
GENERIC_TERMS = {"love", "music", "books", "games", "songs", "story", "time", "movies", "cinema", "reviews",
                 "social", "learning", "lifestyle", "writing", "dreams"}

SUGGESTIONS = [
    "Recommend a movie similar to Interstellar",
    "Suggest some mystery books",
    "What should I watch this weekend?",
    "Recommend songs based on my music taste",
    "Suggest a new hobby based on my interests",
    "Surprise me with something new",
]


def _has_phrase(text: str, phrase: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(phrase)}(?![\w-])", text) is not None


class HobbyBot:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.rec = Recommender(db, user)
        self.first_name = user.name.split()[0]

    # ---------- detection ----------

    def detect_categories(self, text: str) -> set[str]:
        found = {cat for cat, words in CATEGORY_WORDS.items() if any(_has_phrase(text, w) for w in words)}
        if _has_phrase(text, "watch") or _has_phrase(text, "binge"):
            if not found & {"movie", "series", "anime"}:
                found |= {"movie", "series"}
        if "game" in found and "play" in text and not any(_has_phrase(text, w) for w in ["game", "games", "gaming"]):
            found.discard("game")  # "play" alone is ambiguous ("play guitar")
        return found

    def detect_genres(self, text: str) -> set[str]:
        genres = set()
        for genre, words in GENRE_SYNONYMS.items():
            if any(_has_phrase(text, w) for w in words):
                genres.add(genre)
        # Also accept any genre/tag that exists in the catalog, typed as-is
        vocabulary = {t for item in self.rec.index.items for t in list(item.genres) + list(item.tags)}
        category_words = {w for words in CATEGORY_WORDS.values() for w in words}
        for term in vocabulary - GENERIC_TERMS - category_words:
            if len(term) > 3 and _has_phrase(text, term):
                genres.add(term)
        return genres

    def detect_mood(self, text: str):
        for words, genres, intro in MOODS.values():
            if any(_has_phrase(text, w) for w in words):
                return genres, intro
        return None

    def detect_title(self, text: str):
        """Find a catalog title mentioned in the message (exact phrase first, then fuzzy)."""
        normalized = normalize_title(text)
        best = None
        for item in self.rec.index.items:
            title = normalize_title(item.title)
            short = normalize_title(item.title.split(":")[0])
            for candidate in {title, short}:
                if len(candidate) < 3:
                    continue
                # One-word titles ("Dark", "Friends", "Time") are everyday words, so only count them
                # when the user clearly refers to a title: "similar to Dark", "like Friends", or just "Dark".
                if " " not in candidate:
                    pattern = rf"(?:similar to|like|as|than|loved|enjoyed|watched|read)\s+(?:the\s+)?{re.escape(candidate)}\b"
                    if not (re.search(pattern, normalized) or normalized == candidate):
                        continue
                if _has_phrase(normalized, candidate):
                    if best is None or len(candidate) > best[1]:
                        best = (item, len(candidate))
        if best:
            return best[0]
        match = re.search(r"(?:similar to|something like|like|same as)\s+(.+)", normalized)
        if match:
            phrase = re.sub(r"\b(movie|film|book|novel|song|anime|game|show|series)s?\b", "", match.group(1)).strip()
            titles = {normalize_title(i.title): i for i in self.rec.index.items}
            close = difflib.get_close_matches(phrase, list(titles), n=1, cutoff=0.75)
            if close:
                return titles[close[0]]
        return None

    # ---------- reply helpers ----------

    def _what(self, categories: set[str]) -> str:
        if not categories:
            return "picks"
        if categories == {"movie", "series"}:
            return "movies and series"
        return " and ".join(label(c, True) for c in sorted(categories))

    def _no_profile(self) -> dict:
        return self.reply(
            f"I'd love to help, {self.first_name}! I don't know your taste yet. Add a few favourites in "
            "My Interests (or like some items in Explore), then ask me again. Meanwhile, you can ask for "
            "something specific, like “suggest some mystery books”.",
            [], ["Suggest some mystery books", "Recommend a movie similar to Interstellar"],
        )

    @staticmethod
    def reply(text: str, items: list[dict] | None = None, suggestions: list[str] | None = None) -> dict:
        return {"reply": text, "items": items or [], "suggestions": suggestions or random.sample(SUGGESTIONS, 3)}

    # ---------- main entry ----------

    def respond(self, message: str) -> dict:
        text = " ".join(message.lower().strip().split())
        bare = re.sub(r"[^\w\s]", "", text).strip()

        if bare in GREETINGS or (len(bare.split()) <= 3 and bare.split() and bare.split()[0] in GREETINGS):
            return self.reply(
                f"Hi {self.first_name}! 👋 I'm HobbyBot. Ask me for movies, series, books, music, anime, games "
                "or new hobbies. I use your saved interests and feedback to personalise every answer.",
                [], SUGGESTIONS[:4],
            )
        if any(_has_phrase(text, w) for w in ["help", "what can you do", "how do you work", "how does this work"]):
            return self.reply(
                "Here's what I can do:\n• Find things similar to a title (“movies like Inception”)\n"
                "• Recommend by category or genre (“suggest mystery books”)\n"
                "• Pick something for your mood (“I'm bored”, “something relaxing”)\n"
                "• Suggest new hobbies and cross-category ideas\n• Tell you what I know about your taste (“what do I like?”)",
                [], SUGGESTIONS[:4],
            )
        if any(_has_phrase(text, w) for w in THANKS) and len(bare.split()) <= 5:
            return self.reply(f"Happy to help, {self.first_name}! Want more ideas?", [])

        categories = self.detect_categories(text)
        genres = self.detect_genres(text)

        # "What do I like?" / "my profile"
        if any(_has_phrase(text, w) for w in ["my interests", "my profile", "my taste", "what do i like", "about me",
                                                "what do you know about me"]) and not categories:
            if not self.rec.personalized:
                return self._no_profile()
            terms = self.rec.top_terms(8)
            return self.reply(
                f"From your interests and feedback, you seem to love: {', '.join(terms)}. "
                "Here are a few things that fit that profile.",
                self.rec.recommend(limit=4, per_category_cap=1),
            )

        # "Similar to <title>"
        title_item = self.detect_title(text)
        if title_item and (any(_has_phrase(text, w) for w in SIMILAR_WORDS)
                           or normalize_title(text) == normalize_title(title_item.title)):
            results = self.rec.similar_to(title_item.id, limit=60, skip_excluded=True)
            if categories:
                results = [r for r in results if r["item"].category in categories]
            results = results[:5]
            if not results:
                return self.reply(f"I couldn't find anything close to “{title_item.title}” in that category yet. "
                                  "Try asking without a category.")
            kind = self._what(categories) if categories else "things"
            return self.reply(f"If you liked “{title_item.title}”, you'll probably enjoy these {kind}:", results)

        # Mood requests
        mood = self.detect_mood(text)
        if mood:
            mood_genres, intro = mood
            results = self.rec.recommend(categories=categories or None, genres=mood_genres, limit=5,
                                         per_category_cap=None if categories else 2)
            if not results:
                results = self.rec.search(" ".join(mood_genres), categories or None, limit=5)
            return self.reply(f"{intro}, {self.first_name}:", results)

        # New hobby
        wants_hobby = "hobby" in categories or any(_has_phrase(text, w) for w in ["new hobby", "something to do", "free time"])
        if wants_hobby:
            if not self.rec.personalized:
                results = self.rec.search(" ".join(genres) or "creative outdoor", {"hobby"}, limit=5)
                return self.reply("Here are some popular hobbies to get you started:", results)
            results = self.rec.recommend(categories={"hobby"}, genres=genres or None, limit=5)
            cross = [r for r in self.rec.cross_category(limit=20) if r["item"].category == "hobby"][:2]
            seen = {r["item"].id for r in results}
            results += [r for r in cross if r["item"].id not in seen]
            if not results:
                return self.reply("You already do every hobby that matches! Try asking for a specific type, like “outdoor hobbies”.")
            return self.reply(f"Based on your interests, {self.first_name}, these hobbies could be a great fit:", results[:5])

        # Discover / surprise
        if any(_has_phrase(text, w) for w in ["surprise", "something new", "discover", "random", "different"]):
            if not self.rec.personalized:
                return self._no_profile()
            return self.reply("Let's step outside your comfort zone a little:", self.rec.discover(limit=5))

        # Recommendation by category and/or genre
        if categories or genres:
            cats = categories or None
            if self.rec.personalized:
                results = self.rec.recommend(categories=cats, genres=genres or None, limit=5,
                                             per_category_cap=None if cats and len(cats) == 1 else 2)
                if not results and genres:
                    results = self.rec.search(" ".join(genres), cats, limit=5)
            else:
                results = self.rec.search(" ".join(genres) or " ".join(categories), cats, limit=5)
            if not results:
                return self.reply(f"I couldn't find new {self.genre_text(genres)}{self._what(categories)} for you right now. "
                                  "Try a different genre or check Explore.")
            when = " for this weekend" if "weekend" in text else (" for tonight" if "tonight" in text else "")
            basis = "based on your taste" if self.rec.personalized else "that match your request"
            return self.reply(f"Here are some {self.genre_text(genres)}{self._what(categories)}{when} {basis}:", results)

        # Generic "recommend something"
        if any(_has_phrase(text, w) for w in ["recommend", "suggest", "what should", "anything", "something", "ideas"]):
            if not self.rec.personalized:
                return self._no_profile()
            return self.reply(f"Here's a mix of top picks for you, {self.first_name}:",
                              self.rec.recommend(limit=6, per_category_cap=2))

        # Fallback: free-text search
        results = self.rec.search(text, limit=5)
        if results:
            return self.reply("I'm not completely sure what you meant, but these match your message:", results)
        return self.reply(
            "Hmm, I didn't quite get that. Try asking for a category, a genre, a mood, or something similar to a title you love.",
            [], SUGGESTIONS[:4],
        )

    @staticmethod
    def genre_text(genres: set[str]) -> str:
        return f"{', '.join(sorted(genres))} " if genres else ""
