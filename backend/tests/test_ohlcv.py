"""OHLCV tests. CoinGecko is MOCKED (httpx.MockTransport)."""

import httpx
import pytest

from app.core.errors import ChartUnavailableError, InvalidChartParamsError
from app.services.normalizers import parse_ohlcv_list
from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_OHLCV_PAYLOAD, MOCK_POOL, MOCK_TOKEN_PAYLOAD

OHLCV_PATH = f"/onchain/networks/solana/pools/{MOCK_POOL}/ohlcv/hour"


def _handler(calls: list[httpx.Request], ohlcv: httpx.Response | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        path = request.url.path.removeprefix("/api/v3")
        if path == OHLCV_PATH:
            return ohlcv or httpx.Response(200, json=MOCK_OHLCV_PAYLOAD)
        if path.endswith("/info"):
            return httpx.Response(200, json=MOCK_INFO_PAYLOAD)
        return httpx.Response(200, json=MOCK_TOKEN_PAYLOAD)

    return httpx.MockTransport(handler)


def test_parser_sorts_ascending_dedupes_and_drops_malformed_rows() -> None:
    candles = parse_ohlcv_list(MOCK_OHLCV_PAYLOAD)
    assert [c.time for c in candles] == [1700000000, 1700003600]
    assert candles[0].close == 1.5


async def test_ohlcv_requests_the_analyzed_token_and_returns_series(settings, make_service) -> None:
    calls: list[httpx.Request] = []
    service = make_service(settings, _handler(calls))

    series = await service.get_solana_token_ohlcv(MOCK_ADDRESS, "hour", 4, 100)

    request = next(c for c in calls if c.url.path.endswith("/ohlcv/hour"))
    assert request.url.params["token"] == MOCK_ADDRESS
    assert request.url.params["aggregate"] == "4"
    assert request.url.params["currency"] == "usd"
    assert series.pool_address == MOCK_POOL and series.token_role == "base"
    assert len(series.candles) == 2


async def test_ohlcv_is_cached(settings, make_service) -> None:
    calls: list[httpx.Request] = []
    service = make_service(settings, _handler(calls))
    await service.get_solana_token_ohlcv(MOCK_ADDRESS, "hour", 1, 100)
    before = len(calls)
    await service.get_solana_token_ohlcv(MOCK_ADDRESS, "hour", 1, 100)
    assert len(calls) == before


@pytest.mark.parametrize(("timeframe", "aggregate"), [("day", 4), ("hour", 5), ("minute", 4)])
async def test_invalid_aggregate_is_rejected_without_network(settings, make_service, timeframe, aggregate) -> None:
    calls: list[httpx.Request] = []
    service = make_service(settings, _handler(calls))
    with pytest.raises(InvalidChartParamsError):
        await service.get_solana_token_ohlcv(MOCK_ADDRESS, timeframe, aggregate, 100)
    assert calls == []


async def test_empty_candles_raise_chart_unavailable(settings, make_service) -> None:
    empty = httpx.Response(200, json={"data": {"attributes": {"ohlcv_list": []}}})
    service = make_service(settings, _handler([], empty))
    with pytest.raises(ChartUnavailableError):
        await service.get_solana_token_ohlcv(MOCK_ADDRESS, "hour", 1, 100)


def test_ohlcv_endpoint(make_client) -> None:
    client = make_client(_handler([]).handler)
    ok = client.get(f"/api/v1/tokens/solana/{MOCK_ADDRESS}/ohlcv?timeframe=hour&aggregate=1&limit=10")
    assert ok.status_code == 200 and len(ok.json()["candles"]) == 2

    bad = client.get(f"/api/v1/tokens/solana/{MOCK_ADDRESS}/ohlcv?timeframe=hour&aggregate=5")
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_chart_params"

    too_many = client.get(f"/api/v1/tokens/solana/{MOCK_ADDRESS}/ohlcv?limit=5000")
    assert too_many.status_code == 422
