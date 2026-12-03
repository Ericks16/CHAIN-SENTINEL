"""CoinGecko API client.

Only documented endpoints are used (https://docs.coingecko.com/):
  - GET /onchain/networks/solana/tokens/{address}?include=top_pools   (price, volume, mcap, FDV, pools)
  - GET /onchain/networks/solana/tokens/{address}/info                (metadata, holders, mint/freeze authority)
  - GET /onchain/networks/solana/pools/{pool}/ohlcv/{timeframe}       (candles)
  - GET /ping                                                         (service status)

Top holders and holders history (/top_holders, /holders_chart) are paid-plan endpoints and are not
used in Sprint 1. See docs/ARCHITECTURE.md.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from app.core.cache import TTLCache
from app.core.config import Settings
from app.core.errors import (
    AppError,
    ChartUnavailableError,
    InvalidChartParamsError,
    NotConfiguredError,
    RateLimitedError,
    TokenNotFoundError,
    UpstreamAuthError,
    UpstreamBadResponseError,
    UpstreamPlanRestrictedError,
    UpstreamUnavailableError,
)
from app.schemas.ohlcv import ALLOWED_AGGREGATES, OhlcvSeries, Timeframe
from app.schemas.system import ServiceStatus
from app.schemas.token import TokenAnalysis
from app.services.normalizers import normalize_token_analysis, parse_ohlcv_list

logger = logging.getLogger("chainsentinel.coingecko")

SOLANA_NETWORK = "solana"
MAX_OHLCV_LIMIT = 1000  # documented maximum for the OHLCV endpoint
_MAX_RETRY_AFTER_SECONDS = 5.0
_PLAN_RESTRICTED_CODE = 10005
_AUTH_ERROR_CODES = {10002, 10010, 10011}  # missing key / wrong key type for the host

Sleeper = Callable[[float], Awaitable[None]]


class CoinGeckoService:
    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
        sleeper: Sleeper = asyncio.sleep,
    ) -> None:
        self._settings = settings
        self._client = client or httpx.AsyncClient(
            base_url=settings.coingecko_base_url,
            timeout=settings.coingecko_timeout_seconds,
        )
        self._sleep = sleeper
        self._analysis_cache: TTLCache[TokenAnalysis] = TTLCache(settings.coingecko_cache_ttl_seconds)
        self._ohlcv_cache: TTLCache[OhlcvSeries] = TTLCache(settings.coingecko_cache_ttl_seconds)
        self._status_cache: TTLCache[ServiceStatus] = TTLCache(30)

    @property
    def is_configured(self) -> bool:
        return self._settings.coingecko_api_key is not None

    async def aclose(self) -> None:
        await self._client.aclose()

    # ------------------------------------------------------------------ public API

    async def get_solana_token_analysis(self, address: str) -> TokenAnalysis:
        """`address` must already be validated by app.core.solana.validate_solana_address."""
        cached = self._analysis_cache.get(address)
        if cached is not None:
            return cached

        token_result, info_result = await asyncio.gather(
            self._get(f"/onchain/networks/{SOLANA_NETWORK}/tokens/{address}", {"include": "top_pools"}),
            self._get(f"/onchain/networks/{SOLANA_NETWORK}/tokens/{address}/info"),
            return_exceptions=True,
        )

        if isinstance(token_result, BaseException):
            raise token_result
        if not (token_result.get("data") or {}).get("attributes"):
            raise TokenNotFoundError("CoinGecko has no data for this address on Solana.")

        info_payload: dict[str, Any] | None = None
        info_note: str | None = None
        if isinstance(info_result, BaseException):
            if not isinstance(info_result, AppError):
                raise info_result
            if isinstance(info_result, UpstreamAuthError | NotConfiguredError):
                raise info_result
            info_note = f"Metadata, holders and security fields unavailable: {info_result.message}"
            logger.warning("Token info unavailable (%s)", info_result.code)
        else:
            info_payload = info_result

        analysis = normalize_token_analysis(address, token_result, info_payload, info_note)
        self._analysis_cache.set(address, analysis)
        return analysis

    async def get_solana_token_ohlcv(
        self, address: str, timeframe: Timeframe, aggregate: int, limit: int
    ) -> OhlcvSeries:
        """Real candles from the token's main pool, priced for the analyzed token (never inverted by accident)."""
        if aggregate not in ALLOWED_AGGREGATES[timeframe]:
            allowed = ", ".join(str(a) for a in ALLOWED_AGGREGATES[timeframe])
            raise InvalidChartParamsError(f"For timeframe '{timeframe}' the aggregate must be one of: {allowed}.")
        if not 1 <= limit <= MAX_OHLCV_LIMIT:
            raise InvalidChartParamsError(f"limit must be between 1 and {MAX_OHLCV_LIMIT}.")

        cache_key = f"{address}:{timeframe}:{aggregate}:{limit}"
        cached = self._ohlcv_cache.get(cache_key)
        if cached is not None:
            return cached

        pool = (await self.get_solana_token_analysis(address)).top_pool
        if pool is None:
            raise ChartUnavailableError("CoinGecko returned no pool for this token, so there is no price history.")

        payload = await self._get(
            f"/onchain/networks/{SOLANA_NETWORK}/pools/{pool.address}/ohlcv/{timeframe}",
            {"aggregate": str(aggregate), "limit": str(limit), "currency": "usd", "token": address},
        )
        series = OhlcvSeries(
            pool_address=pool.address,
            pool_name=pool.name,
            token_role=pool.token_role,
            timeframe=timeframe,
            aggregate=aggregate,
            candles=parse_ohlcv_list(payload),
        )
        if not series.candles:
            raise ChartUnavailableError("CoinGecko returned no candles for this pool and timeframe.")
        self._ohlcv_cache.set(cache_key, series)
        return series

    async def get_status(self) -> ServiceStatus:
        cached = self._status_cache.get("status")
        if cached is not None:
            return cached
        if not self.is_configured:
            return ServiceStatus(
                name="CoinGecko API",
                state="not_configured",
                detail="COINGECKO_API_KEY is not set on the backend.",
            )
        try:
            await self._get("/ping")
            status = ServiceStatus(
                name="CoinGecko API",
                state="operational",
                detail=f"{self._settings.coingecko_plan} plan",
            )
        except UpstreamAuthError as exc:
            status = ServiceStatus(name="CoinGecko API", state="degraded", detail=exc.message)
        except AppError as exc:
            status = ServiceStatus(name="CoinGecko API", state="unreachable", detail=exc.message)
        self._status_cache.set("status", status)
        return status

    # ------------------------------------------------------------------ HTTP layer

    async def _get(self, path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        api_key = self._settings.coingecko_api_key
        if api_key is None:
            raise NotConfiguredError(
                "CoinGecko is not configured. Set COINGECKO_API_KEY in the backend environment."
            )
        headers = {
            self._settings.coingecko_auth_header: api_key.get_secret_value(),
            "accept": "application/json",
        }

        attempts = self._settings.coingecko_max_retries + 1
        for attempt in range(1, attempts + 1):
            is_last = attempt == attempts
            try:
                response = await self._client.get(path, params=params, headers=headers)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                logger.warning("CoinGecko transport error (%s) on attempt %d", type(exc).__name__, attempt)
                if is_last:
                    raise UpstreamUnavailableError("CoinGecko did not respond in time.") from exc
                await self._sleep(0.5 * attempt)
                continue

            status = response.status_code
            if status == 200:
                return self._parse_json(response)
            if status == 404:
                raise TokenNotFoundError("CoinGecko has no data for this address on Solana.")
            if status == 401 or self._error_code(response) in _AUTH_ERROR_CODES:
                raise UpstreamAuthError(
                    "CoinGecko rejected the API key (missing, invalid, or COINGECKO_PLAN does not match the key type)."
                )
            if status == 403 or self._error_code(response) == _PLAN_RESTRICTED_CODE:
                raise UpstreamPlanRestrictedError("This CoinGecko endpoint is not available on the current plan.")
            if status == 429:
                if is_last:
                    raise RateLimitedError("CoinGecko rate limit reached. Please retry shortly.")
                await self._sleep(self._retry_after(response, attempt))
                continue
            if status >= 500:
                if is_last:
                    raise UpstreamUnavailableError(f"CoinGecko returned HTTP {status}.")
                await self._sleep(0.5 * attempt)
                continue
            raise UpstreamBadResponseError(f"Unexpected CoinGecko response (HTTP {status}).")

        raise UpstreamUnavailableError("CoinGecko request failed.")  # pragma: no cover

    @staticmethod
    def _parse_json(response: httpx.Response) -> dict[str, Any]:
        try:
            body = response.json()
        except ValueError as exc:
            raise UpstreamBadResponseError("CoinGecko returned a non-JSON response.") from exc
        if not isinstance(body, dict):
            raise UpstreamBadResponseError("CoinGecko returned an unexpected JSON shape.")
        return body

    @staticmethod
    def _error_code(response: httpx.Response) -> int | None:
        try:
            body = response.json()
        except ValueError:
            return None
        if not isinstance(body, dict):
            return None
        # Observed live: `error_code` is top-level (docs examples nest it under `status`). Accept both.
        status = body.get("status")
        code = body.get("error_code", status.get("error_code") if isinstance(status, dict) else None)
        return code if isinstance(code, int) else None

    @staticmethod
    def _retry_after(response: httpx.Response, attempt: int) -> float:
        header = response.headers.get("retry-after")
        try:
            seconds = float(header) if header is not None else float(attempt)
        except ValueError:
            seconds = float(attempt)
        return min(seconds, _MAX_RETRY_AFTER_SECONDS)
