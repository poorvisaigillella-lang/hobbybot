"""Turns the different shapes of API data into one library vocabulary (genres, languages, titles)."""
import re
import unicodedata

# ---------- genres ----------
# Every source's genre name -> the display genre used by the Library filters
GENRE_MAP = {
    "action": "Action", "action & adventure": "Action", "adventure": "Adventure", "animation": "Animation",
    "anime": "Anime", "biography": "Biography", "comedy": "Comedy", "crime": "Crime",
    "documentary": "Documentary", "drama": "Drama", "family": "Family", "fantasy": "Fantasy",
    "history": "Historical", "historical": "Historical", "horror": "Horror", "music": "Music & Musical",
    "musical": "Music & Musical", "mystery": "Mystery", "romance": "Romance", "science-fiction": "Sci-Fi",
    "science fiction": "Sci-Fi", "sci-fi": "Sci-Fi", "sci-fi & fantasy": "Sci-Fi", "sport": "Sport",
    "sports": "Sport", "thriller": "Thriller", "war": "War", "war & politics": "War", "western": "Western",
    "supernatural": "Supernatural", "espionage": "Spy", "legal": "Legal", "medical": "Medical",
    "children": "Kids", "kids": "Kids", "reality": "Reality", "talk show": "Talk Show", "talk": "Talk Show",
    "food": "Food", "travel": "Travel", "nature": "Nature", "soap": "Soap", "news": "News",
    "game show": "Game Show", "tv movie": "TV Movie",
}

TMDB_GENRES = {
    28: "Action", 12: "Adventure", 16: "Animation", 35: "Comedy", 80: "Crime", 99: "Documentary", 18: "Drama",
    10751: "Family", 14: "Fantasy", 36: "Historical", 27: "Horror", 10402: "Music & Musical", 9648: "Mystery",
    10749: "Romance", 878: "Sci-Fi", 10770: "TV Movie", 53: "Thriller", 10752: "War", 37: "Western",
    # TV-only ids
    10759: "Action", 10762: "Kids", 10763: "News", 10764: "Reality", 10765: "Sci-Fi", 10766: "Soap",
    10767: "Talk Show", 10768: "War",
}

# Book genres: the library genre -> the Open Library subject used to harvest it
BOOK_SUBJECTS = {
    "Fiction": "fiction", "Fantasy": "fantasy", "Romance": "romance", "Mystery": "mystery",
    "Thriller": "thriller", "Crime": "crime", "Science Fiction": "science_fiction", "Horror": "horror",
    "Historical Fiction": "historical_fiction", "Self-help": "self-help", "Psychology": "psychology",
    "Biography": "biography", "Autobiography": "autobiography", "Business": "business",
    "Finance": "finance", "Personal Development": "personal_development", "Philosophy": "philosophy",
    "Young Adult": "young_adult_fiction", "Contemporary Literature": "literary_fiction",
    "Educational": "education", "Indian Writing": "india", "Non-fiction": "nonfiction",
    "Graphic Novels": "graphic_novels", "Poetry": "poetry", "Children's": "juvenile_fiction",
}

# Keywords in an Open Library subject string -> library genre
_BOOK_KEYWORDS = [
    ("young adult", "Young Adult"), ("juvenile", "Children's"), ("children", "Children's"),
    ("science fiction", "Science Fiction"), ("fantasy", "Fantasy"), ("romance", "Romance"),
    ("love stories", "Romance"), ("mystery", "Mystery"), ("detective", "Mystery"), ("thriller", "Thriller"),
    ("suspense", "Thriller"), ("crime", "Crime"), ("horror", "Horror"), ("historical fiction", "Historical Fiction"),
    ("self-help", "Self-help"), ("self-actualization", "Personal Development"),
    ("personal development", "Personal Development"), ("success", "Personal Development"),
    ("psychology", "Psychology"), ("autobiography", "Autobiography"), ("memoir", "Autobiography"),
    ("biography", "Biography"), ("business", "Business"), ("management", "Business"),
    ("finance", "Finance"), ("investment", "Finance"), ("money", "Finance"), ("philosophy", "Philosophy"),
    ("literary fiction", "Contemporary Literature"), ("graphic novel", "Graphic Novels"),
    ("comic", "Graphic Novels"), ("poetry", "Poetry"), ("education", "Educational"), ("textbook", "Educational"),
    ("study and teaching", "Educational"), ("indic fiction", "Indian Writing"), ("india", "Indian Writing"),
]


def book_genres(subjects: list[str] | None, harvested_as: str | None = None) -> list[str]:
    found: list[str] = [harvested_as] if harvested_as else []
    for subject in (subjects or [])[:40]:
        low = subject.lower()
        for keyword, genre in _BOOK_KEYWORDS:
            if keyword in low and genre not in found:
                found.append(genre)
    if not found and subjects:
        found.append("Fiction" if any("fiction" in s.lower() for s in subjects) else "Non-fiction")
    return found[:5]


def map_genres(names: list[str] | None) -> list[str]:
    out: list[str] = []
    for name in names or []:
        genre = GENRE_MAP.get(str(name).strip().lower())
        if genre and genre not in out:
            out.append(genre)
    return out


def genres_text(genres: list[str]) -> str:
    return "|" + "|".join(genres) + "|" if genres else "|"


# ---------- languages ----------
ISO_639_1 = {
    "en": "English", "hi": "Hindi", "ta": "Tamil", "te": "Telugu", "ml": "Malayalam", "kn": "Kannada",
    "bn": "Bengali", "mr": "Marathi", "pa": "Punjabi", "gu": "Gujarati", "ur": "Urdu", "ko": "Korean",
    "ja": "Japanese", "zh": "Chinese", "cn": "Chinese", "es": "Spanish", "fr": "French", "de": "German",
    "it": "Italian", "pt": "Portuguese", "ru": "Russian", "tr": "Turkish", "th": "Thai", "id": "Indonesian",
    "ar": "Arabic", "sv": "Swedish", "da": "Danish", "no": "Norwegian", "nb": "Norwegian", "pl": "Polish",
    "nl": "Dutch", "fa": "Persian", "he": "Hebrew", "tl": "Filipino", "fi": "Finnish", "el": "Greek",
    "hu": "Hungarian", "cs": "Czech", "ro": "Romanian", "uk": "Ukrainian", "vi": "Vietnamese", "ms": "Malay",
}

# Open Library uses 3-letter MARC codes
MARC_LANGUAGES = {
    "eng": "English", "hin": "Hindi", "tam": "Tamil", "tel": "Telugu", "mal": "Malayalam", "kan": "Kannada",
    "ben": "Bengali", "mar": "Marathi", "pan": "Punjabi", "guj": "Gujarati", "urd": "Urdu", "kor": "Korean",
    "jpn": "Japanese", "chi": "Chinese", "zho": "Chinese", "spa": "Spanish", "fre": "French", "fra": "French",
    "ger": "German", "deu": "German", "ita": "Italian", "por": "Portuguese", "rus": "Russian", "tur": "Turkish",
    "ara": "Arabic", "swe": "Swedish", "dan": "Danish", "nor": "Norwegian", "pol": "Polish", "dut": "Dutch",
    "nld": "Dutch", "per": "Persian", "heb": "Hebrew", "fin": "Finnish", "gre": "Greek", "vie": "Vietnamese",
}

# Wikidata language items (used to find the language of Indian films, whose country alone is ambiguous)
WIKIDATA_LANGUAGES = {
    "Q1568": "Hindi", "Q5885": "Tamil", "Q8097": "Telugu", "Q36236": "Malayalam", "Q33673": "Kannada",
    "Q9610": "Bengali", "Q1571": "Marathi", "Q58635": "Punjabi", "Q5137": "Gujarati", "Q1617": "Urdu",
    "Q1860": "English", "Q33810": "Odia", "Q29401": "Assamese", "Q9176": "Korean", "Q5287": "Japanese",
    "Q7850": "Chinese", "Q727694": "Chinese", "Q9186": "Chinese", "Q1321": "Spanish", "Q150": "French",
    "Q188": "German", "Q652": "Italian", "Q5146": "Portuguese", "Q7737": "Russian", "Q256": "Turkish",
}

# Production country -> language, for countries where that is unambiguous. India is left out on purpose
# (Hindi, Tamil, Telugu, Malayalam, Kannada, ...): those films get their language from Wikidata instead.
COUNTRY_LANGUAGE = {
    "United States": "English", "United Kingdom": "English", "Canada": "English", "Australia": "English",
    "New Zealand": "English", "Ireland": "English", "South Korea": "Korean", "Korea": "Korean",
    "Japan": "Japanese", "China": "Chinese", "Hong Kong": "Chinese", "Taiwan": "Chinese", "France": "French",
    "Spain": "Spanish", "Mexico": "Spanish", "Argentina": "Spanish", "Colombia": "Spanish", "Chile": "Spanish",
    "Peru": "Spanish", "Germany": "German", "Austria": "German", "Italy": "Italian", "Brazil": "Portuguese",
    "Portugal": "Portuguese", "Russia": "Russian", "Turkey": "Turkish", "Thailand": "Thai",
    "Indonesia": "Indonesian", "Denmark": "Danish", "Sweden": "Swedish", "Norway": "Norwegian",
    "Poland": "Polish", "Netherlands": "Dutch", "Iran": "Persian", "Israel": "Hebrew",
    "Philippines": "Filipino", "Egypt": "Arabic", "Saudi Arabia": "Arabic", "Pakistan": "Urdu",
    "Bangladesh": "Bengali", "Finland": "Finnish", "Greece": "Greek", "Hungary": "Hungarian",
    "Czech Republic": "Czech", "Czechia": "Czech", "Romania": "Romanian", "Ukraine": "Ukrainian",
    "Vietnam": "Vietnamese", "Malaysia": "Malay",
}
ENGLISH_COUNTRIES = {c for c, lang in COUNTRY_LANGUAGE.items() if lang == "English"}


def language_from_countries(country_text: str | None) -> str | None:
    """'South Korea' -> Korean. For co-productions the first listed country decides. None = unknown."""
    countries = [c.strip() for c in (country_text or "").split(",") if c.strip()]
    if not countries or countries[0] in {"India"}:
        return None
    return COUNTRY_LANGUAGE.get(countries[0])


# ---------- titles ----------
def normalize_title(title: str) -> str:
    text = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode() or (title or "")
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def sort_title(title: str) -> str:
    """Lower-case title without leading punctuation, so '"Weird Al"' sorts under W, not before A."""
    return re.sub(r"^[^\w]+", "", (title or "").lower()).strip()[:250] or (title or "").lower()


def dedupe_key(title: str, year: int | None) -> str:
    return f"{normalize_title(title)[:240]}|{year or ''}"


def strip_html(text: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()


def clean_person(name: str | None) -> str | None:
    """' -. Manhattan Prep ' -> 'Manhattan Prep' (stray spaces / punctuation would break A–Z sorting)."""
    cleaned = re.sub(r"^[\W_]+", "", " ".join(str(name or "").split()))
    return cleaned or None
