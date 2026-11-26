"""Shared HTTP client settings and a small in-memory cache for outside API calls."""
import time
from typing import Any

import httpx

USER_AGENT = "HobbyBot/1.0 (educational recommendation project)"
TIMEOUT = httpx.Timeout(9.0, connect=5.0)


def client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}, follow_redirects=True)


class TTLCache:
    """Tiny time-limited cache. Keeps repeated keystroke searches from hitting APIs again."""

    def __init__(self, ttl_seconds: int, max_items: int = 1000):
        self.ttl = ttl_seconds
        self.max_items = max_items
        self._data: dict[str, tuple[float, Any]] = {}

    def get(self, key: str):
        hit = self._data.get(key)
        if hit is None:
            return None
        expires, value = hit
        if expires < time.monotonic():
            self._data.pop(key, None)
            return None
        return value

    def set(self, key: str, value) -> None:
        if len(self._data) >= self.max_items:
            # drop the oldest ~10%
            for old in sorted(self._data, key=lambda k: self._data[k][0])[: self.max_items // 10 or 1]:
                self._data.pop(old, None)
        self._data[key] = (time.monotonic() + self.ttl, value)

    def clear(self) -> None:
        self._data.clear()
