"""Image cache: posters and covers are downloaded once from their public host and then served locally.

Why: image hosts (especially Wikimedia) refuse bursts of requests from one browser, and the demo should
still show images without internet once they are cached. Only known image hosts are allowed, so this
cannot be used to fetch arbitrary URLs.
"""
import asyncio
import hashlib
import logging
from pathlib import Path
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.core.config import get_settings
from app.db.database import SessionLocal
from app.models import ContentItem
from app.services.external.http import USER_AGENT

log = logging.getLogger("hobbybot.images")
router = APIRouter(prefix="/api", tags=["images"])

CACHE_DIR = get_settings().image_cache_path
MAX_BYTES = 5 * 1024 * 1024
ALLOWED_HOSTS = (
    "upload.wikimedia.org", "thumb.wikimedia.org", "static.tvmaze.com", "covers.openlibrary.org",
    ".archive.org", ".mzstatic.com", "media.kitsu.app", "media.kitsu.io", "shared.akamai.steamstatic.com",
    "cdn.akamai.steamstatic.com", "image.tmdb.org", "images.metahub.space",
)
EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}
_limit = asyncio.Semaphore(4)  # at most 4 downloads at once, so hosts don't throttle us


def allowed(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.hostname or ""
    return parsed.scheme == "https" and any(host == h or (h.startswith(".") and host.endswith(h)) for h in ALLOWED_HOSTS)


def _cache_path(url: str) -> Path | None:
    digest = hashlib.sha256(url.encode()).hexdigest()[:40]
    for ext in EXTENSIONS.values():
        path = CACHE_DIR / f"{digest}{ext}"
        if path.exists():
            return path
    return None


async def fetch_into_cache(url: str, http: httpx.AsyncClient | None = None) -> Path | None:
    """Download one image into the cache (with one retry if the host asks us to slow down)."""
    if not allowed(url):
        return None
    cached = _cache_path(url)
    if cached:
        return cached
    own = http is None
    http = http or httpx.AsyncClient(timeout=15, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    try:
        async with _limit:
            for attempt in range(3):
                response = await http.get(url)
                if response.status_code == 429 and attempt < 2:
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                break
        content_type = response.headers.get("content-type", "").split(";")[0].strip()
        if response.status_code != 200 or content_type not in EXTENSIONS or not allowed(str(response.url)):
            return None
        if len(response.content) > MAX_BYTES:
            return None
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path = CACHE_DIR / f"{hashlib.sha256(url.encode()).hexdigest()[:40]}{EXTENSIONS[content_type]}"
        path.write_bytes(response.content)
        return path
    except httpx.HTTPError as error:
        log.info("Image download failed for %s: %s", url, error)
        return None
    finally:
        if own:
            await http.aclose()


@router.get("/image")
async def image(u: str = Query(min_length=10, max_length=600)):
    """Public on purpose: <img> tags cannot send login tokens. Restricted to known image hosts."""
    if not allowed(u):
        raise HTTPException(400, "Image host not allowed")
    path = await fetch_into_cache(u)
    if path is None:
        raise HTTPException(404, "Image unavailable")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=604800, immutable"})


async def warm_catalog_images() -> None:
    """Background task at startup: download any catalog images not cached yet (gently)."""
    with SessionLocal() as db:
        urls = [u for u in db.scalars(select(ContentItem.image_url).where(ContentItem.image_url.is_not(None))) if u]
        urls += [e.get("fallback_image") for e in db.scalars(select(ContentItem.extra)) if e and e.get("fallback_image")]
    missing = [u for u in urls if allowed(u) and _cache_path(u) is None]
    if not missing:
        return
    log.info("Caching %d images in the background…", len(missing))
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as http:
        for url in missing:
            await fetch_into_cache(url, http)
            await asyncio.sleep(0.2)
