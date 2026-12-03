"""CoinGecko service tests. HTTP is MOCKED with httpx.MockTransport (no network)."""

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import (
    NotConfiguredError,
    RateLimitedError,
    TokenNotFoundError,
    UpstreamAuthError,
    UpstreamBadResponseError,
    UpstreamPlanRestrictedError,
    UpstreamUnavailableError,
)
from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_TOKEN_PAYLOAD


def _transport(routes: dict[str, httpx.Response | Exception], calls: list[httpx.Request] | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        result = routes[request.url.path.removeprefix("/api/v3")]
        if isinstance(result, Exception):
            raise result
        return result

    return httpx.MockTransport(handler)


TOKEN_PATH = f"/onchain/networks/solana/tokens/{MOCK_ADDRESS}"
INFO_PATH = f"{TOKEN_PATH}/info"


async def test_success_sends_demo_auth_header_and_normalizes(settings: Settings, make_service) -> None:
    calls: list[httpx.Request] = []
    service = make_service(
        settings,
        _transport(
            {TOKEN_PATH: httpx.Response(200, json=MOCK_TOKEN_PAYLOAD), INFO_PATH: httpx.Response(200, json=MOCK_INFO_PAYLOAD)},
            calls,
        ),
    )

    analysis = await service.get_solana_token_analysis(MOCK_ADDRESS)

    assert analysis.profile.name == "Wojak"
    assert {call.headers["x-cg-demo-api-key"] for call in calls} == {"test-key"}
    token_call = next(c for c in calls if c.url.path.endswith(MOCK_ADDRESS))
    assert token_call.url.params["include"] == "top_pools"
    assert str(calls[0].url).startswith("https://api.coingecko.com/api/v3/")


async def test_pro_plan_uses_pro_header(settings: Settings, make_service) -> None:
    pro = settings.model_copy(update={"coingecko_plan": "pro"})
    calls: list[httpx.Request] = []
    service = make_service(
        pro,
        _transport(
            {TOKEN_PATH: httpx.Response(200, json=MOCK_TOKEN_PAYLOAD), INFO_PATH: httpx.Response(200, json=MOCK_INFO_PAYLOAD)},
            calls,
        ),
    )
    await service.get_solana_token_analysis(MOCK_ADDRESS)

    assert str(calls[0].url).startswith("https://pro-api.coingecko.com/api/v3/")
    assert "x-cg-pro-api-key" in calls[0].headers


async def test_responses_are_cached(settings: Settings, make_service) -> None:
    calls: list[httpx.Request] = []
    service = make_service(
        settings,
        _transport(
            {TOKEN_PATH: httpx.Response(200, json=MOCK_TOKEN_PAYLOAD), INFO_PATH: httpx.Response(200, json=MOCK_INFO_PAYLOAD)},
            calls,
        ),
    )
    await service.get_solana_token_analysis(MOCK_ADDRESS)
    await service.get_solana_token_analysis(MOCK_ADDRESS)

    assert len(calls) == 2  # one token call + one info call, second analysis served from cache


async def test_not_configured_raises_without_calling_network(settings: Settings, make_service) -> None:
    unconfigured = settings.model_copy(update={"coingecko_api_key": None})
    calls: list[httpx.Request] = []
    service = make_service(unconfigured, _transport({}, calls))

    with pytest.raises(NotConfiguredError):
        await service.get_solana_token_analysis(MOCK_ADDRESS)
    assert calls == []


async def test_unknown_token_is_not_found(settings: Settings, make_service) -> None:
    service = make_service(
        settings,
        _transport({TOKEN_PATH: httpx.Response(404, json={}), INFO_PATH: httpx.Response(404, json={})}),
    )
    with pytest.raises(TokenNotFoundError):
        await service.get_solana_token_analysis(MOCK_ADDRESS)


async def test_empty_200_is_not_found(settings: Settings, make_service) -> None:
    service = make_service(
        settings,
        _transport({TOKEN_PATH: httpx.Response(200, json={"data": {}}), INFO_PATH: httpx.Response(200, json={})}),
    )
    with pytest.raises(TokenNotFoundError):
        await service.get_solana_token_analysis(MOCK_ADDRESS)


async def test_invalid_key_maps_to_auth_error(settings: Settings, make_service) -> None:
    bad = httpx.Response(401, json={"status": {"error_code": 10010}})
    service = make_service(settings, _transport({TOKEN_PATH: bad, INFO_PATH: bad}))
    with pytest.raises(UpstreamAuthError):
        await service.get_solana_token_analysis(MOCK_ADDRESS)


async def test_wrong_key_type_400_top_level_error_code_is_auth_error(settings: Settings, make_service) -> None:
    # Shape observed from the real API when a Pro key hits the Demo host (HTTP 400, top-level error_code).
    wrong_host = httpx.Response(400, json={"error_code": 10010, "status": {"error_message": "use pro-api"}})
    service = make_service(settings, _transport({TOKEN_PATH: wrong_host, INFO_PATH: wrong_host}))
    with pytest.raises(UpstreamAuthError):
        await service.get_solana_token_analysis(MOCK_ADDRESS)


async def test_plan_restricted_error_code(settings: Settings, make_service) -> None:
    restricted = httpx.Response(400, json={"status": {"error_code": 10005}})
    service = make_service(settings, _transport({TOKEN_PATH: restricted, INFO_PATH: restricted}))
    with pytest.raises(UpstreamPlanRestrictedError):
        await service.get_solana_token_analysis(MOCK_ADDRESS)


async def test_info_failure_degrades_gracefully_with_note(settings: Settings, make_service) -> None:
    service = make_service(
        settings,
        _transport(
            {
                TOKEN_PATH: httpx.Response(200, json=MOCK_TOKEN_PAYLOAD),
                INFO_PATH: httpx.Response(403, json={}),
            }
        ),
    )
    analysis = await service.get_solana_token_analysis(MOCK_ADDRESS)

    assert analysis.holders is None and analysis.security is None
    assert analysis.sources[1].available is False
    assert "not available on the current plan" in (analysis.sources[1].note or "")


async def test_rate_limit_retries_then_raises(settings: Settings, make_service) -> None:
    calls: list[httpx.Request] = []
    limited = httpx.Response(429, headers={"retry-after": "1"})
    service = make_service(settings, _transport({TOKEN_PATH: limited, INFO_PATH: limited}, calls))

    with pytest.raises(RateLimitedError):
        await service.get_solana_token_analysis(MOCK_ADDRESS)
    assert len(calls) >= 4  # 2 attempts per endpoint (max_retries=1)


async def test_timeout_maps_to_unavailable(settings: Settings, make_service) -> None:
    timeout = httpx.ReadTimeout("slow")
    service = make_service(settings, _transport({TOKEN_PATH: timeout, INFO_PATH: timeout}))
    with pytest.raises(UpstreamUnavailableError):
        await service.get_solana_token_analysis(MOCK_ADDRESS)


async def test_non_json_body_is_bad_response(settings: Settings, make_service) -> None:
    junk = httpx.Response(200, text="<html>nope</html>")
    service = make_service(settings, _transport({TOKEN_PATH: junk, INFO_PATH: junk}))
    with pytest.raises(UpstreamBadResponseError):
        await service.get_solana_token_analysis(MOCK_ADDRESS)


async def test_status_not_configured(settings: Settings, make_service) -> None:
    service = make_service(settings.model_copy(update={"coingecko_api_key": None}), _transport({}))
    assert (await service.get_status()).state == "not_configured"


async def test_status_operational(settings: Settings, make_service) -> None:
    service = make_service(settings, _transport({"/ping": httpx.Response(200, json={"gecko_says": "(V3) To the Moon!"})}))
    assert (await service.get_status()).state == "operational"
