import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger("chainsentinel.errors")


class AppError(Exception):
    """Base class for expected, user-facing errors."""

    status_code = 500
    code = "internal_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidAddressError(AppError):
    status_code = 422
    code = "invalid_address"


class TokenNotFoundError(AppError):
    status_code = 404
    code = "token_not_found"


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class InvalidSignatureError(AppError):
    status_code = 401
    code = "invalid_signature"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class LimitReachedError(AppError):
    status_code = 409
    code = "limit_reached"


class StorageError(AppError):
    status_code = 502
    code = "storage_error"


class ChartUnavailableError(AppError):
    status_code = 404
    code = "chart_unavailable"


class InvalidChartParamsError(AppError):
    status_code = 422
    code = "invalid_chart_params"


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"


class UpstreamAuthError(AppError):
    status_code = 502
    code = "upstream_auth_error"


class UpstreamPlanRestrictedError(AppError):
    status_code = 502
    code = "upstream_plan_restricted"


class UpstreamUnavailableError(AppError):
    status_code = 502
    code = "upstream_unavailable"


class UpstreamBadResponseError(AppError):
    status_code = 502
    code = "upstream_bad_response"


class NotConfiguredError(AppError):
    status_code = 503
    code = "not_configured"


def _error_body(code: str, message: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": code, "message": message}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        headers = {"Retry-After": "30"} if isinstance(exc, RateLimitedError) else None
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.message),
            headers=headers,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content=_error_body("internal_error", "Unexpected server error."),
        )
