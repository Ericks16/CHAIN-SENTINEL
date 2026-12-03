import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import Settings
from app.core.errors import RateLimitedError


class SlidingWindowLimiter:
    """In-memory per-key sliding window limiter (single process)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and hits[0] <= now - window_seconds:
            hits.popleft()
        if len(hits) >= max_requests:
            raise RateLimitedError("Too many analysis requests. Please wait a moment and retry.")
        hits.append(now)


_limiter = SlidingWindowLimiter()


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def analyze_rate_limit(request: Request) -> None:
    settings: Settings = request.app.state.settings
    _limiter.check(
        f"analyze:{_client_ip(request)}",
        settings.analyze_rate_limit_requests,
        settings.analyze_rate_limit_window_seconds,
    )


def auth_rate_limit(request: Request) -> None:
    settings: Settings = request.app.state.settings
    _limiter.check(
        f"auth:{_client_ip(request)}",
        settings.auth_rate_limit_requests,
        settings.analyze_rate_limit_window_seconds,
    )


def investigate_rate_limit(request: Request) -> None:
    """Stricter and separate: each investigation can trigger paid LLM calls."""
    settings: Settings = request.app.state.settings
    _limiter.check(
        f"investigate:{_client_ip(request)}",
        settings.investigate_rate_limit_requests,
        settings.analyze_rate_limit_window_seconds,
    )


def reset_rate_limiter() -> None:
    """Test helper."""
    _limiter._hits.clear()
