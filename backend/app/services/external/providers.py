"""One function per outside API. Each returns a list of result dicts in the same shape:

    key, source, external_id, category, title, year, creator, subtitle,
    genres, tags, description, image_url, extra

`search_*` functions are used for autocomplete (fast, called while typing).
`enrich_*` functions are called once when the user actually selects a result, to fetch details
(genres, full description) that the quick search does not include.
"""
import asyncio
import re
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.services.external.genres import derive_from_text, normalize_genres, short, strip_html

WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKI_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/"
TMDB_API = "https://api.themoviedb.org/3"
TMDB_IMAGE = "https://image.tmdb.org/t/p/w500"

# TMDB genre ids are fixed, so no extra request is needed to name them.
TMDB_GENRES = {
    28: "Action", 12: "Adventure", 16: "Animation", 35: "Comedy", 80: "Crime", 99: "Documentary", 18: "Drama",
    10751: "Family", 14: "Fantasy", 36: "History", 27: "Horror", 10402: "Music", 9648: "Mystery", 10749: "Romance",
    878: "Science Fiction", 53: "Thriller", 10752: "War", 37: "Western", 10759: "Action & Adventure",
    10762: "Kids", 10765: "Sci-Fi & Fantasy", 10768: "War & Politics",
}

_FILM_WORDS = (" film", "film ")
_SERIES_WORDS = ("television series", "tv series", "web series", "miniseries", "streaming series", "anthology series")
_REJECT_WORDS = ("season of", "episode of", "soundtrack", "character", "film series", "franchise", "song", "novel",
                 "video game", "list of", "television season")
_TITLE_SUFFIX = re.compile(r"\s*\((?:\d{4} )?(?:[\w .'-]*?(?:film|series|miniseries|TV series|serial|show))\)$", re.I)


def result(**fields) -> dict:
    base = {"key": "", "source": "", "external_id": "", "category": "", "title": "", "year": None, "creator": None,
            "subtitle": "", "genres": [], "tags": [], "description": "", "image_url": None, "extra": {}}
    base.update(fields)
    base["key"] = f"{base['source']}:{base['external_id']}"
    return base


def _year(text: str | None) -> int | None:
    match = re.search(r"\b(18|19|20)\d{2}\b", text or "")
    return int(match.group(0)) if match else None


# ---------------------------------------------------------------- Movies & series: Wikipedia (no key)

def _wiki_kind(description: str) -> str | None:
    d = f" {description.lower()} "
    if any(w in d for w in _REJECT_WORDS):
        return None
    if any(w in d for w in _SERIES_WORDS):
        return "series"
    if any(w in d for w in _FILM_WORDS):
        return "movie"
    return None


async def _wiki_summary(http: httpx.AsyncClient, title: str) -> dict | None:
    try:
        r = await http.get(WIKI_SUMMARY + quote(title.replace(" ", "_"), safe=""))
        return r.json() if r.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        return None


# Wikimedia only serves these thumbnail widths; any other width returns HTTP 400.
WIKIMEDIA_WIDTHS = (250, 330, 500, 960, 1280)


def resize_wikimedia(url: str, max_width: int = 500, original_width: int | None = None) -> str:
    """Point a Wikimedia image URL at a standard-size thumbnail (big photos can be 4000px+)."""
    max_width = max(w for w in WIKIMEDIA_WIDTHS if w <= max_width) if max_width >= 250 else 250
    url = url.split("?")[0]
    # Already a thumbnail: .../thumb/a/ab/Name.jpg/3840px-Name.jpg  (host upload. or thumb.wikimedia.org)
    thumb = re.match(r"^(https://(?:upload|thumb)\.wikimedia\.org/.+/thumb/.+/)(\d+)px-(.+)$", url)
    if thumb:
        width = int(thumb.group(2))
        return f"{thumb.group(1)}{max_width}px-{thumb.group(3)}" if width > max_width else url
    # An original file: build its thumbnail URL when we know it is large
    original = re.match(r"^(https://upload\.wikimedia\.org/wikipedia/[\w-]+)/([0-9a-f])/([0-9a-f]{2})/([^/]+)$", url)
    if original and (original_width or 0) > max_width:
        base, a, ab, name = original.groups()
        suffix = ".png" if name.lower().endswith(".svg") else ""
        return f"{base}/thumb/{a}/{ab}/{name}/{max_width}px-{name}{suffix}"
    return url


def wiki_best_image(summary: dict | None, max_width: int = 500) -> str | None:
    """Article image at a sensible size."""
    if not summary:
        return None
    original = summary.get("originalimage") or {}
    url = original.get("source") or (summary.get("thumbnail") or {}).get("source")
    return resize_wikimedia(url, max_width, original.get("width")) if url else None


def _wiki_result(page_title: str, description: str, kind: str, summary: dict | None) -> dict:
    summary = summary or {}
    image = wiki_best_image(summary)
    extract = summary.get("extract") or ""
    clean_title = _TITLE_SUFFIX.sub("", page_title)
    # Leave the title itself out, so "Avengers: Infinity War" is not tagged as a war film.
    genres, tags = derive_from_text(f"{description}. {extract.replace(clean_title, ' ')}")
    creator = None
    by = re.search(r"\bby ([A-Z][\w.'-]+(?: [A-Z][\w.'-]+){0,3})", description)
    if by:
        creator = by.group(1)
    return result(
        source="wiki", external_id=page_title, category=kind, title=_TITLE_SUFFIX.sub("", page_title),
        year=_year(description) or _year(extract), creator=creator, subtitle=description,
        genres=genres, tags=tags, description=short(extract, 500), image_url=image,
        extra={"wikipedia": page_title},
    )


async def search_wikipedia_watch(http: httpx.AsyncClient, query: str, kinds: set[str], limit: int = 6) -> list[dict]:
    params = {"action": "query", "format": "json", "formatversion": 2, "generator": "prefixsearch",
              "gpssearch": query, "gpslimit": 40, "prop": "description"}
    r = await http.get(WIKI_API, params=params)
    r.raise_for_status()
    pages = sorted(r.json().get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
    picked = []
    for page in pages:
        kind = _wiki_kind(page.get("description") or "")
        if kind and kind in kinds:
            picked.append((page["title"], page.get("description") or "", kind))
        if len(picked) >= limit:
            break
    summaries = await asyncio.gather(*(_wiki_summary(http, t) for t, _, _ in picked))
    results = [_wiki_result(t, d, k, s) for (t, d, k), s in zip(picked, summaries)]
    # Wikipedia often has no lead image for TV shows; TVMaze has posters (and proper genres) for them.
    missing = [r for r in results if r["category"] == "series" and not r["image_url"]][:4]
    if missing:
        await asyncio.gather(*(enrich_series_with_tvmaze(http, r) for r in missing))
    return results


async def wikipedia_lookup(http: httpx.AsyncClient, article: str) -> dict | None:
    """Image + summary for one article (used for hobby images and as a poster fallback)."""
    return await _wiki_summary(http, article)


async def enrich_series_with_tvmaze(http: httpx.AsyncClient, item: dict) -> dict:
    """TVMaze has proper genre lists for TV shows."""
    try:
        r = await http.get("https://api.tvmaze.com/singlesearch/shows", params={"q": item["title"]})
        if r.status_code != 200:
            return item
        show = r.json()
    except (httpx.HTTPError, ValueError):
        return item
    from app.services.content_service import normalize_title
    if normalize_title(show.get("name", "")) != normalize_title(item["title"]):
        return item
    genres = normalize_genres(show.get("genres"), strict=True)
    if genres:
        item["genres"] = list(dict.fromkeys(genres + item["genres"]))[:6]
    if not item.get("image_url"):
        # "medium" (210x295, ~40 KB) instead of "original", which can be over 1 MB per poster
        item["image_url"] = (show.get("image") or {}).get("medium")
    if not item.get("description"):
        item["description"] = short(strip_html(show.get("summary")), 500)
    item["extra"]["tvmaze_id"] = show.get("id")
    return item


# ---------------------------------------------------------------- Movies & series: TMDB (optional key)

def tmdb_enabled() -> bool:
    return bool(get_settings().tmdb_api_key)


def _tmdb_auth() -> tuple[dict, dict]:
    key = get_settings().tmdb_api_key
    if key.startswith("eyJ"):  # v4 "read access token"
        return {}, {"Authorization": f"Bearer {key}"}
    return {"api_key": key}, {}


def tmdb_result(entry: dict) -> dict | None:
    media = entry.get("media_type")
    if media not in {"movie", "tv"}:
        return None
    title = entry.get("title") or entry.get("name") or ""
    date = entry.get("release_date") or entry.get("first_air_date") or ""
    genres = normalize_genres([TMDB_GENRES[g] for g in entry.get("genre_ids", []) if g in TMDB_GENRES], strict=True)
    overview = entry.get("overview") or ""
    _, tags = derive_from_text(overview)
    poster = entry.get("poster_path")
    return result(
        source="tmdb", external_id=f"{media}/{entry['id']}", category="movie" if media == "movie" else "series",
        title=title, year=_year(date), subtitle=", ".join(genres[:3]), genres=genres, tags=tags,
        description=short(overview, 500), image_url=f"{TMDB_IMAGE}{poster}" if poster else None,
        extra={"tmdb_id": entry["id"], "media_type": media, "language": entry.get("original_language")},
    )


async def search_tmdb(http: httpx.AsyncClient, query: str, kinds: set[str], limit: int = 8) -> list[dict]:
    params, headers = _tmdb_auth()
    r = await http.get(f"{TMDB_API}/search/multi", params={**params, "query": query, "include_adult": "false"},
                       headers=headers)
    r.raise_for_status()
    results = [tmdb_result(e) for e in r.json().get("results", [])]
    return [x for x in results if x and x["category"] in kinds][:limit]


# ---------------------------------------------------------------- Anime: Kitsu (no key)

def kitsu_result(entry: dict, categories: dict[str, str]) -> dict:
    a = entry.get("attributes", {})
    cat_ids = [c["id"] for c in (entry.get("relationships", {}).get("categories", {}).get("data") or [])]
    raw_genres = [categories[c] for c in cat_ids if c in categories]
    genres = normalize_genres(raw_genres)
    synopsis = a.get("synopsis") or ""
    _, tags = derive_from_text(synopsis)
    title = (a.get("titles") or {}).get("en") or a.get("canonicalTitle") or ""
    poster = (a.get("posterImage") or {})
    return result(
        source="kitsu", external_id=entry["id"], category="anime", title=title,
        year=_year(a.get("startDate")), creator=None,
        subtitle=", ".join(genres[:3]) or (a.get("subtype") or "").upper(),
        genres=genres or ["animation"], tags=tags, description=short(synopsis, 500),
        image_url=poster.get("large") or poster.get("medium") or poster.get("original"),
        extra={"episodes": a.get("episodeCount"), "type": a.get("subtype")},
    )


async def search_kitsu(http: httpx.AsyncClient, query: str, limit: int = 6) -> list[dict]:
    params = {"filter[text]": query, "page[limit]": limit, "include": "categories", "fields[categories]": "title"}
    r = await http.get("https://kitsu.io/api/edge/anime", params=params,
                       headers={"Accept": "application/vnd.api+json"})
    r.raise_for_status()
    body = r.json()
    categories = {c["id"]: c["attributes"]["title"] for c in body.get("included", []) if c.get("type") == "categories"}
    return [kitsu_result(e, categories) for e in body.get("data", [])]


# ---------------------------------------------------------------- Books: Open Library (no key)

def openlibrary_result(doc: dict) -> dict:
    authors = doc.get("author_name") or []
    subjects = doc.get("subject") or []
    genres = normalize_genres(subjects, strict=True)
    _, tags = derive_from_text(" ".join(subjects[:30]))
    cover = doc.get("cover_i")
    return result(
        source="openlibrary", external_id=doc["key"], category="book", title=doc.get("title", ""),
        year=doc.get("first_publish_year"), creator=authors[0] if authors else None,
        subtitle=", ".join(authors[:2]), genres=genres, tags=tags, description="",
        image_url=f"https://covers.openlibrary.org/b/id/{cover}-L.jpg" if cover else None,
        extra={"open_library_key": doc["key"]},
    )


async def _openlibrary(http: httpx.AsyncClient, query: str, limit: int) -> list[dict]:
    params = {"q": query, "limit": limit, "fields": "key,title,author_name,first_publish_year,cover_i,subject"}
    r = await http.get("https://openlibrary.org/search.json", params=params)
    r.raise_for_status()
    return [d for d in r.json().get("docs", []) if d.get("key") and d.get("title")]


async def search_openlibrary(http: httpx.AsyncClient, query: str, limit: int = 6) -> list[dict]:
    words = query.lower().split()
    docs = await _openlibrary(http, query, limit + 4)
    # While the user is still typing the last word ("harry pot"), also search the complete words and
    # keep titles whose words start with what was typed.
    if len(words) > 1 and len(words[-1]) < 6:
        partial = await _openlibrary(http, " ".join(words[:-1]), 20)

        def title_matches(d):
            title_words = re.findall(r"\w+", d["title"].lower())
            return all(any(tw.startswith(w) for tw in title_words) for w in words)

        docs = [d for d in partial if title_matches(d)] + [d for d in docs if title_matches(d)] + docs
    seen, unique = set(), []
    for d in docs:
        if d["key"] not in seen:
            seen.add(d["key"])
            unique.append(d)
    with_cover = [d for d in unique if d.get("cover_i")] + [d for d in unique if not d.get("cover_i")]
    return [openlibrary_result(d) for d in with_cover[:limit]]


async def enrich_openlibrary(http: httpx.AsyncClient, item: dict) -> dict:
    try:
        r = await http.get(f"https://openlibrary.org{item['external_id']}.json")
        work = r.json() if r.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        work = {}
    description = work.get("description")
    if isinstance(description, dict):
        description = description.get("value")
    if description:
        item["description"] = short(re.split(r"\n-{3,}|\(\[source\]", description)[0], 500)
        genres, tags = derive_from_text(description)
        item["genres"] = list(dict.fromkeys(item["genres"] + genres))[:6]
        item["tags"] = list(dict.fromkeys(item["tags"] + tags))[:8]
    subjects = work.get("subjects") or []
    if subjects and not item["genres"]:
        item["genres"] = normalize_genres(subjects, strict=True)
    if not item["description"]:
        item["description"] = f"A book by {item['creator']}." if item.get("creator") else ""
    return item


# ---------------------------------------------------------------- Music: iTunes Search (no key)

def itunes_result(track: dict) -> dict:
    genre = track.get("primaryGenreName") or ""
    genres = normalize_genres([genre]) if genre else []
    artwork = (track.get("artworkUrl100") or "").replace("100x100bb", "400x400bb") or None
    album = track.get("collectionName") or ""
    artist = track.get("artistName") or ""
    return result(
        source="itunes", external_id=str(track["trackId"]), category="music", title=track.get("trackName", ""),
        year=_year(track.get("releaseDate")), creator=artist, subtitle=artist,
        genres=genres, tags=[], description=f"{genre} song by {artist}" + (f" from the album “{album}”." if album else "."),
        image_url=artwork, extra={"album": album, "preview_url": track.get("previewUrl")},
    )


_VARIANT = re.compile(r"\b(remix|instrumental|lofi|lo-fi|karaoke|dance mix|slowed|reverb|sped up|cover|8d|acoustic version)\b", re.I)


async def search_itunes_music(http: httpx.AsyncClient, query: str, limit: int = 8) -> list[dict]:
    params = {"term": query, "media": "music", "entity": "song", "limit": 25}
    r = await http.get("https://itunes.apple.com/search", params=params)
    r.raise_for_status()
    seen, out = set(), []
    for track in r.json().get("results", []):
        if not track.get("trackId"):
            continue
        # Skip remixes/instrumentals unless the user asked for one
        if _VARIANT.search(track.get("trackName", "")) and not _VARIANT.search(query):
            continue
        sig = (re.sub(r"\s*[(\[].*$", "", track.get("trackName", "")).lower(), track.get("artistName", "").lower())
        if sig in seen:
            continue
        seen.add(sig)
        out.append(itunes_result(track))
    return out[:limit]


# ---------------------------------------------------------------- Games: Steam store (no key)

STEAM_ASSETS = "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps"


def steam_result(entry: dict) -> dict:
    platforms = [name.title() if name != "mac" else "macOS" for name, ok in (entry.get("platforms") or {}).items() if ok]
    app_id = entry["id"]
    return result(
        source="steam", external_id=str(app_id), category="game", title=entry.get("name", ""),
        subtitle=" · ".join(["PC"] + [p for p in platforms if p != "Windows"]) if platforms else "PC",
        image_url=f"{STEAM_ASSETS}/{app_id}/library_600x900.jpg",
        extra={"platforms": platforms or ["Windows"], "fallback_image": f"{STEAM_ASSETS}/{app_id}/header.jpg"},
    )


async def search_steam(http: httpx.AsyncClient, query: str, limit: int = 6) -> list[dict]:
    r = await http.get("https://store.steampowered.com/api/storesearch/", params={"term": query, "cc": "us", "l": "en"})
    r.raise_for_status()
    return [steam_result(e) for e in r.json().get("items", []) if e.get("type") in (None, "app")][:limit]


async def enrich_steam(http: httpx.AsyncClient, item: dict) -> dict:
    try:
        r = await http.get("https://store.steampowered.com/api/appdetails",
                           params={"appids": item["external_id"], "l": "en", "cc": "us"})
        data = (r.json().get(item["external_id"]) or {}).get("data") or {}
    except (httpx.HTTPError, ValueError, AttributeError):
        data = {}
    if data:
        item["genres"] = normalize_genres([g.get("description", "") for g in data.get("genres", [])]) or item["genres"]
        description = strip_html(data.get("short_description"))
        item["description"] = short(description, 500)
        _, tags = derive_from_text(description)
        item["tags"] = tags
        item["year"] = _year((data.get("release_date") or {}).get("date")) or item["year"]
        developers = data.get("developers") or []
        item["creator"] = developers[0] if developers else item["creator"]
    return item
