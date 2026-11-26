"""Fetchers for the Library. Each returns plain dicts shaped like LibraryItem rows ("records").

Movies:  TMDB when TMDB_API_KEY is set, otherwise Cinemeta (free, no key: IMDb ratings, genres, posters,
         countries). Languages of Indian films come from Wikidata, since "India" alone does not say whether
         a film is Hindi, Tamil, Telugu, Malayalam or Kannada.
Series:  TVMaze (free, no key): language, genres, rating, original network / streaming service.
Books:   Open Library (free, no key): authors, covers, first publication year, subjects, ratings.
"""
import asyncio
import logging
import re
from datetime import date

import httpx

from app.core.config import get_settings
from app.services.library import normalize as n

log = logging.getLogger("hobbybot.library")

CINEMETA_CATALOGS = "https://cinemeta-catalogs.strem.io"
CINEMETA = "https://v3-cinemeta.strem.io"
TVMAZE = "https://api.tvmaze.com"
OPENLIBRARY = "https://openlibrary.org"
WIKIDATA = "https://www.wikidata.org/w/api.php"
TMDB = "https://api.themoviedb.org/3"
TMDB_POSTER = "https://image.tmdb.org/t/p/w342"
OL_FIELDS = ("key,title,author_name,first_publish_year,cover_i,subject,language,ratings_average,ratings_count,"
             "readinglog_count,edition_count,first_sentence")

MIN_TMDB_VOTES = 20  # fewer votes than this -> rating shown as "not rated" instead of a misleading 10.0
MIN_BOOK_RATINGS = 5


class SourceError(Exception):
    """An outside API failed after retries."""


async def get_json(http: httpx.AsyncClient, url: str, params: dict | None = None, headers: dict | None = None,
                   retries: int = 3, not_found_ok: bool = False):
    """GET with retries. Respects HTTP 429 (rate limit) by waiting before trying again."""
    delay = 1.0
    for attempt in range(retries + 1):
        try:
            response = await http.get(url, params=params, headers=headers)
        except httpx.HTTPError as error:
            if attempt == retries:
                raise SourceError(f"{url}: {error}") from error
            await asyncio.sleep(delay)
            delay *= 2
            continue
        if response.status_code == 404 and not_found_ok:
            return None
        if response.status_code in (429, 500, 502, 503, 504) and attempt < retries:
            retry_after = response.headers.get("Retry-After", "")
            await asyncio.sleep(float(retry_after) if retry_after.isdigit() else delay)
            delay *= 2
            continue
        if response.status_code >= 400:
            raise SourceError(f"{url}: HTTP {response.status_code}")
        return response.json()
    raise SourceError(url)


def _year(value) -> int | None:
    text = str(value or "")[:4]
    return int(text) if text.isdigit() else None


def in_range(year: int | None, date_text: str | None = None) -> bool:
    """Released from LIBRARY_FIRST_YEAR (2000) up to today. Announced titles with a future date are skipped."""
    if year is None or not get_settings().library_first_year <= year <= date.today().year:
        return False
    return not (date_text and len(date_text) >= 10 and date_text[:10] > date.today().isoformat())


def _float(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def record(kind: str, source: str, external_id, title: str, year: int | None, **fields) -> dict:
    genres = fields.pop("genres", None) or []
    return {
        "kind": kind, "source": source, "external_id": str(external_id)[:100], "title": title[:250],
        "sort_title": n.sort_title(title), "dedupe_key": n.dedupe_key(title, year), "year": year,
        "genres": genres, "genres_text": n.genres_text(genres),
        "release_date": fields.pop("release_date", None), "language": fields.pop("language", None),
        "country": fields.pop("country", None),
        **fields,
    }


# ---------------------------------------------------------------- movies: Cinemeta (no key)
def _cinemeta_poster(url: str | None) -> str | None:
    if not url or not url.startswith("https://"):
        return None
    return url.replace("/poster/small/", "/poster/medium/")


def cinemeta_record(meta: dict) -> dict | None:
    if meta.get("type") not in (None, "movie") or not meta.get("id", "").startswith("tt") or not meta.get("name"):
        return None
    year = _year(meta.get("year") or meta.get("releaseInfo") or meta.get("released"))
    if not in_range(year, meta.get("released")):
        return None
    country = (meta.get("country") or "").strip() or None
    directors = meta.get("director") or []
    popularity = (meta.get("popularities") or {}).get("moviedb") or meta.get("popularity") or 0
    rec = record(
        "movie", "cinemeta", meta["id"], meta["name"], year,
        genres=n.map_genres(meta.get("genres") or meta.get("genre")),
        release_date=(meta.get("released") or "")[:10] or None,
        language=n.language_from_countries(country),
        rating=_float(meta.get("imdbRating")), rating_scale=10, popularity=float(popularity or 0),
        author=", ".join(filter(None, map(n.clean_person, directors[:2])))[:250] or None if isinstance(directors, list) else None,
        description=(meta.get("description") or "").replace("&apos;", "'").strip(),
        image_url=_cinemeta_poster(meta.get("poster")),
        extra={"imdb_id": meta["id"], "cast": (meta.get("cast") or [])[:5], "runtime": meta.get("runtime"),
               "language_from": "country" if n.language_from_countries(country) else None},
    )
    rec["country"] = country[:120] if country else None
    return rec


async def cinemeta_page(http: httpx.AsyncClient, catalog: str, value: str, skip: int) -> list[dict]:
    """catalog 'year' (value = 2015) or 'top' (value = genre). Returns raw metas (empty = no more pages)."""
    key = "genre"
    extra = f"{key}={value}" + (f"&skip={skip}" if skip else "")
    url = f"{CINEMETA_CATALOGS}/{catalog}/catalog/movie/{catalog}/{extra}.json"
    data = await get_json(http, url, not_found_ok=True)
    return (data or {}).get("metas") or []


async def cinemeta_search(http: httpx.AsyncClient, query: str, limit: int = 8) -> list[dict]:
    data = await get_json(http, f"{CINEMETA}/catalog/movie/top/search={query}.json", not_found_ok=True)
    candidates = [m for m in (data or {}).get("metas") or [] if in_range(_year(m.get("releaseInfo")))][:limit]

    async def full(meta):
        try:
            detail = await get_json(http, f"{CINEMETA}/meta/movie/{meta['id']}.json", retries=1, not_found_ok=True)
            return (detail or {}).get("meta") or meta
        except SourceError:
            return meta

    metas = await asyncio.gather(*(full(m) for m in candidates))
    return [r for r in (cinemeta_record(m) for m in metas) if r]


async def cinemeta_meta(http: httpx.AsyncClient, imdb_id: str) -> dict | None:
    detail = await get_json(http, f"{CINEMETA}/meta/movie/{imdb_id}.json", retries=1, not_found_ok=True)
    return (detail or {}).get("meta")


async def wikidata_languages(http: httpx.AsyncClient, imdb_ids: list[str]) -> dict[str, str]:
    """IMDb id -> original language name, looked up on Wikidata (P345 = IMDb id, P364 = original language)."""
    found: dict[str, str] = {}
    qids: list[str] = []
    for start in range(0, len(imdb_ids), 15):
        batch = imdb_ids[start:start + 15]
        query = "haswbstatement:" + "|".join(f"P345={i}" for i in batch)
        data = await get_json(http, WIKIDATA, params={"action": "query", "list": "search", "srsearch": query,
                                                      "srlimit": 50, "format": "json"})
        qids += [hit["title"] for hit in data.get("query", {}).get("search", [])]
        await asyncio.sleep(0.3)
    for start in range(0, len(qids), 40):
        data = await get_json(http, WIKIDATA, params={"action": "wbgetentities", "ids": "|".join(qids[start:start + 40]),
                                                      "props": "claims", "format": "json"})
        for entity in (data.get("entities") or {}).values():
            claims = entity.get("claims") or {}

            def values(prop):
                out = []
                for claim in claims.get(prop, []):
                    value = (claim.get("mainsnak", {}).get("datavalue") or {}).get("value")
                    out.append(value.get("id") if isinstance(value, dict) else value)
                return [v for v in out if v]

            languages = [n.WIKIDATA_LANGUAGES[q] for q in values("P364") if q in n.WIKIDATA_LANGUAGES]
            for imdb in values("P345"):
                if languages:
                    found[imdb] = languages[0]
        await asyncio.sleep(0.3)
    return found


# ---------------------------------------------------------------- movies by language: Wikipedia categories
# Cinemeta's yearly lists are mostly Hollywood. Wikipedia files films in categories such as
# "2015 Hindi-language films", which gives (year, language) lists for Indian, Korean, Japanese and Chinese
# cinema. Each film's IMDb id comes from its Wikipedia page; rating, genres and poster then come from Cinemeta.
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
REGIONAL_CATEGORIES = {
    "Hindi": "{year} Hindi-language films", "Tamil": "{year} Tamil-language films",
    "Telugu": "{year} Telugu-language films", "Malayalam": "{year} Malayalam-language films",
    "Kannada": "{year} Kannada-language films", "Bengali": "{year} Bengali-language films",
    "Marathi": "{year} Marathi-language films", "Korean": "{year} South Korean films",
    "Japanese": "{year} Japanese films", "Chinese": "{year} Chinese films",
}
WIKIPEDIA_GAP = 1.5  # seconds between Wikipedia API calls (it rate-limits anonymous clients)
_wiki_lock: asyncio.Lock | None = None


async def wikipedia_get(http: httpx.AsyncClient, params: dict) -> dict:
    global _wiki_lock
    if _wiki_lock is None:
        _wiki_lock = asyncio.Lock()
    async with _wiki_lock:  # one Wikipedia call at a time, spaced out
        data = await get_json(http, WIKIPEDIA_API, params={**params, "format": "json", "formatversion": 2}, retries=4)
        await asyncio.sleep(WIKIPEDIA_GAP)
    return data


async def wikipedia_category_films(http: httpx.AsyncClient, category: str) -> list[dict]:
    """Films in a Wikipedia category, with IMDb id, poster thumbnail and short description."""
    titles: list[str] = []
    params = {"action": "query", "list": "categorymembers", "cmtitle": f"Category:{category}", "cmnamespace": 0,
              "cmlimit": 500}
    while True:
        data = await wikipedia_get(http, params)
        titles += [m["title"] for m in data.get("query", {}).get("categorymembers", [])]
        if "continue" not in data or len(titles) > 1500:
            break
        params = {**params, **data["continue"]}
    films = []
    for start in range(0, len(titles), 50):
        data = await wikipedia_get(http, {
            "action": "query", "titles": "|".join(titles[start:start + 50]), "prop": "extlinks|pageimages|description",
            "elquery": "www.imdb.com/title/", "elprotocol": "https", "ellimit": 500, "pithumbsize": 500,
            "pilicense": "any"})
        for page in data.get("query", {}).get("pages", []):
            imdb = None
            for link in page.get("extlinks", []):
                match = re.search(r"/title/(tt\d{7,9})", link.get("url", ""))
                if match:
                    imdb = match.group(1)
                    break
            films.append({"title": page["title"], "imdb": imdb, "description": page.get("description") or "",
                          "image": (page.get("thumbnail") or {}).get("source")})
    return films


def wikipedia_film_record(film: dict, year: int, language: str) -> dict | None:
    """Used only when Cinemeta does not know the film: title, year, language and poster from Wikipedia."""
    title = re.sub(r"\s*\((?:\d{4} )?(?:[A-Za-z]+ )?film\)$", "", film["title"]).strip()
    if not title or not in_range(year):
        return None
    image = film.get("image")
    return record("movie", "wikipedia", film.get("imdb") or film["title"], title, year, genres=[], language=language,
                  description="", image_url=image if image and image.startswith("https://") else None,
                  extra={"imdb_id": film.get("imdb"), "wikipedia": film["title"], "language_from": "wikipedia"})


# ---------------------------------------------------------------- movies & series: TMDB (optional key)
def tmdb_enabled() -> bool:
    return bool(get_settings().tmdb_api_key)


def _tmdb_auth() -> tuple[dict, dict]:
    key = get_settings().tmdb_api_key
    if len(key) > 40:  # "API Read Access Token" (a JWT) goes in a header, the short "API Key" in the URL
        return {}, {"Authorization": f"Bearer {key}"}
    return {"api_key": key}, {}


def tmdb_record(entry: dict, kind: str = "movie") -> dict | None:
    title = entry.get("title") or entry.get("name")
    date_text = entry.get("release_date") or entry.get("first_air_date") or ""
    year = _year(date_text)
    if not title or not in_range(year, date_text) or entry.get("adult"):
        return None
    votes = entry.get("vote_count") or 0
    poster = entry.get("poster_path")
    return record(
        kind, "tmdb", entry["id"], title, year,
        genres=[n.TMDB_GENRES[g] for g in entry.get("genre_ids", []) if g in n.TMDB_GENRES],
        release_date=date_text[:10] or None,
        language=n.ISO_639_1.get(entry.get("original_language") or "", (entry.get("original_language") or "").upper() or None),
        rating=round(entry["vote_average"], 1) if votes >= MIN_TMDB_VOTES and entry.get("vote_average") else None,
        rating_scale=10, vote_count=votes, popularity=float(entry.get("popularity") or 0),
        description=entry.get("overview") or "",
        image_url=f"{TMDB_POSTER}{poster}" if poster else None,
        extra={"tmdb_id": entry["id"], "original_title": entry.get("original_title") or entry.get("original_name")},
    )


async def tmdb_discover(http: httpx.AsyncClient, kind: str, year: int, page: int, language: str | None = None) -> tuple[list[dict], int]:
    params, headers = _tmdb_auth()
    path = "movie" if kind == "movie" else "tv"
    params.update({"sort_by": "popularity.desc", "page": page, "include_adult": "false"})
    params["primary_release_year" if kind == "movie" else "first_air_date_year"] = year
    if language:
        params["with_original_language"] = language
    data = await get_json(http, f"{TMDB}/discover/{path}", params=params, headers=headers)
    records = [r for r in (tmdb_record(e, kind) for e in data.get("results", [])) if r]
    return records, int(data.get("total_pages") or 0)


async def tmdb_search(http: httpx.AsyncClient, kind: str, query: str) -> list[dict]:
    params, headers = _tmdb_auth()
    params.update({"query": query, "include_adult": "false"})
    data = await get_json(http, f"{TMDB}/search/{'movie' if kind == 'movie' else 'tv'}", params=params, headers=headers)
    return [r for r in (tmdb_record(e, kind) for e in data.get("results", [])) if r]


# ---------------------------------------------------------------- series: TVMaze (no key)
def tvmaze_record(show: dict) -> dict | None:
    year = _year(show.get("premiered"))
    if not show.get("name") or not in_range(year, show.get("premiered")):
        return None
    genres = n.map_genres(show.get("genres"))
    show_type = show.get("type") or ""
    for type_name, genre in (("Animation", "Animation"), ("Documentary", "Documentary"), ("Reality", "Reality"),
                             ("Talk Show", "Talk Show"), ("Game Show", "Game Show"), ("News", "News")):
        if show_type == type_name and genre not in genres:
            genres.append(genre)
    summary = n.strip_html(show.get("summary"))
    runtime = show.get("averageRuntime") or show.get("runtime") or 0
    # Derived from TVMaze's own data: half-hour scripted comedies are sitcoms; shows about teenagers are teen dramas
    if show_type == "Scripted" and "Comedy" in genres and 0 < runtime <= 35:
        genres.append("Sitcom")
    low = summary.lower()
    if any(w in low for w in ("teenager", "teenage", "high school", " teens ")) and "Drama" in genres:
        genres.append("Teen Drama")
    channel = show.get("webChannel") or show.get("network") or {}
    country = ((show.get("network") or {}).get("country") or (show.get("webChannel") or {}).get("country") or {}).get("name")
    image = (show.get("image") or {}).get("medium")
    rec = record(
        "series", "tvmaze", show["id"], show["name"], year,
        genres=genres, release_date=(show.get("premiered") or "")[:10] or None,
        language=show.get("language"), rating=_float((show.get("rating") or {}).get("average")), rating_scale=10,
        popularity=float(show.get("weight") or 0), platform=(channel.get("name") or None),
        description=summary, image_url=image if image and image.startswith("https://") else None,
        extra={"tvmaze_id": show["id"], "status": show.get("status"), "type": show_type,
               "ended": show.get("ended"), "imdb_id": (show.get("externals") or {}).get("imdb")},
    )
    rec["country"] = country
    return rec


async def tvmaze_index_page(http: httpx.AsyncClient, page: int) -> list[dict] | None:
    """One page (250 shows) of TVMaze's full show index. None = past the last page."""
    data = await get_json(http, f"{TVMAZE}/shows", params={"page": page}, not_found_ok=True)
    return None if data is None else data


async def tvmaze_search(http: httpx.AsyncClient, query: str) -> list[dict]:
    data = await get_json(http, f"{TVMAZE}/search/shows", params={"q": query}) or []
    return [r for r in (tvmaze_record(hit.get("show") or {}) for hit in data) if r]


# ---------------------------------------------------------------- books: Open Library (no key)
def openlibrary_record(doc: dict, harvested_as: str | None = None) -> dict | None:
    year = doc.get("first_publish_year")
    if not doc.get("title") or not doc.get("key") or not in_range(year):
        return None
    authors = [a for a in (n.clean_person(a) for a in doc.get("author_name") or []) if a]
    languages = doc.get("language") or []
    language = None
    if languages:
        language = n.MARC_LANGUAGES.get(languages[0]) if len(languages) == 1 else (
            "English" if "eng" in languages else n.MARC_LANGUAGES.get(languages[0]))
    count = doc.get("ratings_count") or 0
    first = doc.get("first_sentence")
    sentence = (first[0] if isinstance(first, list) and first else first) or ""
    return record(
        "book", "openlibrary", doc["key"].rsplit("/", 1)[-1], doc["title"], year,
        genres=n.book_genres(doc.get("subject"), harvested_as),
        language=language,
        rating=round(doc["ratings_average"], 2) if count >= MIN_BOOK_RATINGS and doc.get("ratings_average") else None,
        rating_scale=5, vote_count=count or None, popularity=float(doc.get("readinglog_count") or 0),
        author=", ".join(authors[:2])[:250] or None, description=str(sentence)[:600],
        image_url=f"https://covers.openlibrary.org/b/id/{doc['cover_i']}-M.jpg" if doc.get("cover_i") else None,
        extra={"work": doc["key"], "authors": authors[:5], "languages": languages[:8],
               "editions": doc.get("edition_count"), "description_is_first_sentence": bool(sentence)},
    )


async def openlibrary_subject_page(http: httpx.AsyncClient, subject: str, page: int, year_from: int, year_to: int) -> list[dict]:
    params = {"q": f"subject:{subject} first_publish_year:[{year_from} TO {year_to}]", "sort": "readinglog",
              "limit": 100, "page": page, "fields": OL_FIELDS}
    data = await get_json(http, f"{OPENLIBRARY}/search.json", params=params)
    return data.get("docs") or []


async def openlibrary_search(http: httpx.AsyncClient, query: str) -> list[dict]:
    first = get_settings().library_first_year
    params = {"q": f"{query} first_publish_year:[{first} TO {date.today().year}]", "limit": 40, "fields": OL_FIELDS}
    data = await get_json(http, f"{OPENLIBRARY}/search.json", params=params)
    return [r for r in (openlibrary_record(d) for d in data.get("docs") or []) if r]


async def openlibrary_description(http: httpx.AsyncClient, work_key: str) -> str:
    data = await get_json(http, f"{OPENLIBRARY}{work_key}.json", retries=1, not_found_ok=True) or {}
    description = data.get("description")
    if isinstance(description, dict):
        description = description.get("value")
    return (description or "").replace("**", "").split("\r\n----")[0].split("([source]")[0].strip()[:3000]
