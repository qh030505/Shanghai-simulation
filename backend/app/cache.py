from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any


@dataclass
class CacheEntry:
    value: Any
    expires_at: float


class TTLCache:
    def __init__(self, ttl_seconds: int, max_items: int) -> None:
        self._ttl_seconds = ttl_seconds
        self._max_items = max_items
        self._store: dict[str, CacheEntry] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if not entry:
            return None
        if entry.expires_at < time.time():
            self._store.pop(key, None)
            return None
        return entry.value

    def set(self, key: str, value: Any) -> None:
        now = time.time()
        self._evict_expired(now)
        if len(self._store) >= self._max_items:
            self._evict_oldest()
        self._store[key] = CacheEntry(value=value, expires_at=now + self._ttl_seconds)

    def _evict_expired(self, now: float) -> None:
        expired = [key for key, entry in self._store.items() if entry.expires_at < now]
        for key in expired:
            self._store.pop(key, None)

    def _evict_oldest(self) -> None:
        if not self._store:
            return
        oldest_key = min(self._store.items(), key=lambda item: item[1].expires_at)[0]
        self._store.pop(oldest_key, None)
