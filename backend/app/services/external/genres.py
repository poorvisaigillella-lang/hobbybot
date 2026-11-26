"""Turn genre names and descriptions from outside APIs into HobbyBot's shared genre/tag vocabulary.

Different APIs call the same thing differently ("Science Fiction", "Sci-Fi & Fantasy",
"Fiction / Science Fiction / General"). Mapping them onto one vocabulary is what lets an imported
title connect to the rest of the catalog in the recommender.
"""
import re

GENRE_ALIASES: dict[str, list[str]] = {
    "science fiction": ["sci-fi"], "science-fiction": ["sci-fi"], "sci-fi": ["sci-fi"], "scifi": ["sci-fi"],
    "sci-fi & fantasy": ["sci-fi", "fantasy"], "action & adventure": ["action", "adventure"],
    "war & politics": ["war", "politics"], "mystery": ["mystery"], "mysteries": ["mystery"],
    "detective": ["mystery"], "detective and mystery stories": ["mystery"], "mystery & detective": ["mystery"],
    "whodunit": ["mystery"], "suspense": ["thriller"], "thriller": ["thriller"], "thrillers": ["thriller"],
    "horror": ["horror"], "crime": ["crime"], "drama": ["drama"], "comedy": ["comedy"], "sitcom": ["comedy"],
    "romance": ["romance"], "romantic": ["romance"], "love stories": ["romance"], "fantasy": ["fantasy"],
    "animation": ["animation"], "animated": ["animation"], "family": ["family"], "kids": ["family"],
    "children": ["family"], "juvenile fiction": ["family"], "documentary": ["documentary"],
    "history": ["historical"], "historical": ["historical"], "period": ["historical"],
    "biography": ["biography"], "biographical": ["biography"], "biography & autobiography": ["biography"],
    "autobiography": ["biography"], "musical": ["musical"], "war": ["war"], "western": ["western"],
    "adventure": ["adventure"], "action": ["action"], "supernatural": ["supernatural"],
    "psychological": ["psychological"], "slice of life": ["slice-of-life"], "sports": ["sports"],
    "sport": ["sports"], "self-help": ["self-help"], "self help": ["self-help"], "philosophy": ["non-fiction"],
    "non-fiction": ["non-fiction"], "nonfiction": ["non-fiction"], "dystopian": ["dystopian"],
    "dystopia": ["dystopian"], "coming of age": ["coming-of-age"], "coming-of-age": ["coming-of-age"],
    "superhero": ["action"], "teen": ["coming-of-age"], "satire": ["comedy"], "legal": ["crime"],
    "medical": ["drama"], "anime": ["animation"], "mecha": ["sci-fi"], "magic": ["fantasy"],
    # games
    "rpg": ["rpg"], "role-playing": ["rpg"], "role playing": ["rpg"], "shooter": ["shooter"], "puzzle": ["puzzle"],
    "strategy": ["strategy"], "simulation": ["simulation"], "racing": ["racing"], "platformer": ["platformer"],
    "indie": ["indie"], "casual": ["casual"], "massively multiplayer": ["multiplayer"], "multiplayer": ["multiplayer"],
    "open world": ["open-world"], "open-world": ["open-world"], "sandbox": ["sandbox"], "fighting": ["action"],
    # music
    "pop": ["pop"], "rock": ["rock"], "hip-hop/rap": ["hip-hop"], "hip-hop": ["hip-hop"], "hip hop": ["hip-hop"],
    "rap": ["hip-hop"], "bollywood": ["bollywood"], "indian pop": ["pop", "bollywood"], "classical": ["classical"],
    "jazz": ["jazz"], "electronic": ["electronic"], "dance": ["electronic"], "soundtrack": ["soundtrack"],
    "alternative": ["alternative"], "r&b/soul": ["r&b"], "r&b": ["r&b"], "country": ["country"], "metal": ["rock"],
    "hard rock": ["rock"], "sufi": ["sufi"], "k-pop": ["pop"], "ambient": ["ambient"], "singer/songwriter": ["pop"],
    "devotional & spiritual": ["sufi"], "tamil": ["pop"], "punjabi": ["pop"],
}

# Themes worth keeping as tags when they appear in a description.
THEME_TAGS = [
    "space", "time travel", "heist", "detective", "zombie", "vampire", "magic", "school", "college", "friendship",
    "family", "survival", "revenge", "dragons", "aliens", "robots", "artificial intelligence", "dystopia", "war",
    "prison", "love story", "music", "mars", "ninja", "pirates", "samurai", "superhero", "spy", "witch", "monsters",
    "serial killer", "murder", "conspiracy", "politics", "royalty", "mythology", "quest", "exploration", "cricket",
    "football", "dance", "cooking", "travel", "nature", "technology", "dreams", "twist", "mind games",
    "post-apocalyptic", "teen", "boarding school",
]
# Only countries that the language preference can use (American/British would tag almost everything).
COUNTRY_TAGS = {"indian": "india", "hindi": "india", "bollywood": "india", "tamil": "india", "telugu": "india",
                "korean": "korea", "japanese": "japan", "spanish": "spain", "french": "france", "german": "germany"}

GENRE_TERMS = sorted(GENRE_ALIASES, key=len, reverse=True)


def _has(text: str, phrase: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(phrase)}(?![\w-])", text) is not None


def normalize_genres(raw: list[str] | None, strict: bool = False) -> list[str]:
    """Map API genre names onto our vocabulary. With strict=False, short unknown genres are kept as-is."""
    result: list[str] = []
    for value in raw or []:
        for part in re.split(r"[/,]", str(value)):
            name = " ".join(part.strip().lower().split())
            if not name or name in {"general", "fiction", "tv movie", "award winning", "unknown"}:
                continue
            mapped = GENRE_ALIASES.get(name)
            if mapped is None and not strict and len(name.split()) <= 2 and len(name) <= 20:
                mapped = [name]
            for genre in mapped or []:
                if genre not in result:
                    result.append(genre)
    return result[:6]


def derive_from_text(text: str | None) -> tuple[list[str], list[str]]:
    """Find genres and theme tags mentioned in free text (e.g. '2022 supernatural mystery television series')."""
    lowered = (text or "").lower()
    genres: list[str] = []
    for term in GENRE_TERMS:
        if _has(lowered, term):
            for genre in GENRE_ALIASES[term]:
                if genre not in genres:
                    genres.append(genre)
    tags = [t for t in THEME_TAGS if _has(lowered, t)]
    for word, tag in COUNTRY_TAGS.items():
        if _has(lowered, word) and tag not in tags:
            tags.append(tag)
    return genres[:5], tags[:8]


def strip_html(text: str | None) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", text or "").split())


def short(text: str | None, limit: int = 600) -> str:
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(",.;:") + "…"
