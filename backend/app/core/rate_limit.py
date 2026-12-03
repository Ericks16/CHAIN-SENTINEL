import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import Settings
from app.core.errors import RateLimitedError

_PURGE_EVERY = 500  # checks between sweeps of idle keys


class SlidingWindowLimiter:
    """In-memory per-key sliding window limiter (single process)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._checks = 0

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        self._checks += 1
        if self._checks % _PURGE_EVERY == 0:
            self._purge(now, window_seconds)
        hits = self._hits[key]
        while hits and hits[0] <= now - window_seconds:
            hits.popleft()
        if len(hits) >= max_requests:
            raise RateLimitedError("Too many analysis requests. Please wait a moment and retry.")
        hits.append(now)

    def _purge(self, now: float, window_seconds: int) -> None:
        """Drop keys with no recent hits so the dict cannot grow without bound."""
        for key in [k for k, hits in self._hits.items() if not hits or hits[-1] <= now - window_seconds]:
            del self._hits[key]


_limiter = SlidingWindowLimiter()


def client_ip(request: Request, trusted_proxies: int) -> str:
    """The caller's IP, aware of reverse proxies.

    `trusted_proxies` is the number of proxies in front of the app that each APPEND the address of their
    peer to X-Forwarded-For (e.g. Vercel + Render's load balancer = 2). The real client is then the
    n-th entry from the right: anything further left was supplied by the client and is spoofable.
    With 0 (default) the header is ignored entirely, so it can never be used to dodge the limiter.

    Only raise it when you KNOW the platform sanitizes the header. Measured: Next.js's own rewrite proxy
    (`next start`) forwards the client's X-Forwarded-For untouched and appends nothing, so there a
    non-zero value is spoofable. Vercel/Render behavior must be verified after deploying.
    """
    if trusted_proxies > 0:
        header = request.headers.get("x-forwarded-for", "")
        entries = [part.strip() for part in header.split(",") if part.strip()]
        if len(entries) >= trusted_proxies:
            return entries[-trusted_proxies]
    return request.client.host if request.client else "unknown"


def _key(request: Request, bucket: str) -> str:
    settings: Settings = request.app.state.settings
    return f"{bucket}:{client_ip(request, settings.trusted_proxy_count)}"


def analyze_rate_limit(request: Request) -> None:
    settings: Settings = request.app.state.settings
    _limiter.check(
        _key(request, "analyze"),
        settings.analyze_rate_limit_requests,
        settings.analyze_rate_limit_window_seconds,
    )


def auth_rate_limit(request: Request) -> None:
    settings: Settings = request.app.state.settings
    _limiter.check(
        _key(request, "auth"),
        settings.auth_rate_limit_requests,
        settings.analyze_rate_limit_window_seconds,
    )


def investigate_rate_limit(request: Request) -> None:
    """Stricter and separate: each investigation can trigger paid LLM calls."""
    settings: Settings = request.app.state.settings
    _limiter.check(
        _key(request, "investigate"),
        settings.investigate_rate_limit_requests,
        settings.analyze_rate_limit_window_seconds,
    )


def reset_rate_limiter() -> None:
    """Test helper."""
    _limiter._hits.clear()
    _limiter._checks = 0
