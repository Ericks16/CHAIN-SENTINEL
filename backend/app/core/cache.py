import time
from typing import Generic, TypeVar

T = TypeVar("T")


class TTLCache(Generic[T]):
    """Tiny in-memory TTL cache. Sufficient for a single process; swap for Redis if we scale out."""

    def __init__(self, ttl_seconds: int, max_entries: int = 512) -> None:
        self._ttl = ttl_seconds
        self._max_entries = max_entries
        self._items: dict[str, tuple[float, T]] = {}

    def get(self, key: str) -> T | None:
        entry = self._items.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at < time.monotonic():
            del self._items[key]
            return None
        return value

    def set(self, key: str, value: T) -> None:
        if self._ttl <= 0:
            return
        if len(self._items) >= self._max_entries:
            oldest_key = min(self._items, key=lambda k: self._items[k][0])
            del self._items[oldest_key]
        self._items[key] = (time.monotonic() + self._ttl, value)
