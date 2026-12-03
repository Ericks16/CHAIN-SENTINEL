import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response

logger = logging.getLogger("chainsentinel.access")


async def request_context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    """Request id + one access-log line per request + safe default response headers.

    Logs method, path, status and duration only: never the query string, headers, cookies or bodies,
    which can carry secrets (session cookie, signatures).
    """
    request_id = uuid.uuid4().hex[:12]
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.error("%s %s -> 500 %.0fms rid=%s", request.method, request.url.path,
                     (time.perf_counter() - started) * 1000, request_id)
        raise
    logger.info("%s %s -> %s %.0fms rid=%s", request.method, request.url.path, response.status_code,
                (time.perf_counter() - started) * 1000, request_id)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"  # personal and live data must not be cached by intermediaries
    return response
