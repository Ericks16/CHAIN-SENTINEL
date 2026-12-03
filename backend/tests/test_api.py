"""API-level tests. CoinGecko is MOCKED (httpx.MockTransport)."""

import httpx

from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_TOKEN_PAYLOAD


def _handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path.endswith("/info"):
        return httpx.Response(200, json=MOCK_INFO_PAYLOAD)
    if path.endswith("/ping"):
        return httpx.Response(200, json={"gecko_says": "ok"})
    if MOCK_ADDRESS in path:
        return httpx.Response(200, json=MOCK_TOKEN_PAYLOAD)
    return httpx.Response(404, json={})


def test_health(make_client) -> None:
    response = make_client(_handler).get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_system_status_lists_services(make_client) -> None:
    body = make_client(_handler).get("/api/v1/system/status").json()
    assert {s["name"]: s["state"] for s in body["services"]} == {
        "ChainSentinel API": "operational",
        "CoinGecko API": "operational",
    }


def test_token_endpoint_success(make_client) -> None:
    response = make_client(_handler).get(f"/api/v1/tokens/solana/{MOCK_ADDRESS}")
    assert response.status_code == 200
    body = response.json()
    assert body["profile"]["symbol"] == "WOJAK"
    assert body["market"]["market_cap_usd"] is None


def test_invalid_address_is_422_with_error_envelope(make_client) -> None:
    response = make_client(_handler).get("/api/v1/tokens/solana/not-an-address")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_address"


def test_unknown_token_is_404(make_client) -> None:
    unknown = "So11111111111111111111111111111111111111112"
    response = make_client(_handler).get(f"/api/v1/tokens/solana/{unknown}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "token_not_found"


def test_analysis_endpoint_is_rate_limited(make_client) -> None:
    client = make_client(_handler)  # limit is 3 per window in test settings
    codes = [client.get(f"/api/v1/tokens/solana/{MOCK_ADDRESS}").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_cors_allows_configured_origin_only(make_client) -> None:
    client = make_client(_handler)
    allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    denied = client.get("/api/v1/health", headers={"Origin": "http://evil.example"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "access-control-allow-origin" not in denied.headers
