"""Chooses the right outside API for each category, caches results, and enriches a result when selected."""
import copy
import logging

import httpx

from app.services.external import providers as p
from app.services.external.http import TTLCache, client

log = logging.getLogger("hobbybot.search")

# Which content categories each search box covers
SEARCH_GROUPS: dict[str, set[str]] = {
    "watch": {"movie", "series"},
    "movie": {"movie"},
    "series": {"series"},
    "book": {"book"},
    "music": {"music"},
    "anime": {"anime"},
    "game": {"game"},
    "hobby": {"hobby"},
}

PROVIDER_NAMES = {
    "watch": "Wikipedia + TVMaze", "movie": "Wikipedia", "series": "Wikipedia + TVMaze", "book": "Open Library",
    "music": "iTunes", "anime": "Kitsu", "game": "Steam", "hobby": "HobbyBot",
}

_search_cache = TTLCache(ttl_seconds=30 * 60)
_result_cache = TTLCache(ttl_seconds=3 * 60 * 60, max_items=5000)


def provider_name(group: str) -> str:
    if group in {"watch", "movie", "series"} and p.tmdb_enabled():
        return "TMDB"
    return PROVIDER_NAMES.get(group, "")


async def _run(http: httpx.AsyncClient, group: str, query: str) -> list[dict]:
    kinds = SEARCH_GROUPS[group]
    if kinds & {"movie", "series"}:
        if p.tmdb_enabled():
            try:
                return await p.search_tmdb(http, query, kinds)
            except (httpx.HTTPError, ValueError, KeyError) as error:
                log.warning("TMDB search failed (%s); falling back to Wikipedia", error)
        return await p.search_wikipedia_watch(http, query, kinds)
    if group == "anime":
        return await p.search_kitsu(http, query)
    if group == "book":
        return await p.search_openlibrary(http, query)
    if group == "music":
        return await p.search_itunes_music(http, query)
    if group == "game":
        return await p.search_steam(http, query)
    return []


async def external_search(group: str, query: str) -> tuple[list[dict], bool]:
    """Returns (results, ok). ok=False means the outside service could not be reached."""
    query = " ".join(query.split())
    cache_key = f"{group}|{provider_name(group)}|{query.lower()}"
    cached = _search_cache.get(cache_key)
    if cached is not None:
        return copy.deepcopy(cached), True
    try:
        async with client() as http:
            results = await _run(http, group, query)
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        log.warning("External search failed for %s %r: %s", group, query, error)
        return [], False
    results = [r for r in results if r.get("title")]
    for r in results:
        _result_cache.set(r["key"], r)
    _search_cache.set(cache_key, results)
    return copy.deepcopy(results), True


async def resolve(key: str) -> dict | None:
    """Full details for a result the user picked (it must come from a recent search)."""
    cached = _result_cache.get(key)
    if cached is None:
        return None
    item = copy.deepcopy(cached)
    try:
        async with client() as http:
            if item["source"] == "wiki" and item["category"] == "series":
                item = await p.enrich_series_with_tvmaze(http, item)
            elif item["source"] == "openlibrary":
                item = await p.enrich_openlibrary(http, item)
            elif item["source"] == "steam":
                item = await p.enrich_steam(http, item)
    except httpx.HTTPError as error:  # details are a bonus; the basic result is still usable
        log.warning("Enriching %s failed: %s", key, error)
    return item


def remember(result: dict) -> None:
    """Used by tests and scripts to make a result selectable without a live search."""
    _result_cache.set(result["key"], result)
