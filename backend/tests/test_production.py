"""Production hardening: proxy-aware rate limiting, access logging, startup warnings."""

import logging

import httpx
import pytest
from pydantic import SecretStr
from starlette.requests import Request

from app.core.config import Settings, production_warnings
from app.core.rate_limit import client_ip
from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_TOKEN_PAYLOAD


def _request(forwarded_for: str | None, peer: str = "10.0.0.9") -> Request:
    headers = [(b"x-forwarded-for", forwarded_for.encode())] if forwarded_for is not None else []
    return Request({"type": "http", "headers": headers, "client": (peer, 1234), "method": "GET", "path": "/"})


def _coingecko(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/info"):
        return httpx.Response(200, json=MOCK_INFO_PAYLOAD)
    return httpx.Response(200, json=MOCK_TOKEN_PAYLOAD)


# ------------------------------------------------------------------ client IP


def test_forwarded_header_is_ignored_by_default() -> None:
    # Without trusted proxies a client could send any header to get a fresh rate-limit bucket.
    assert client_ip(_request("1.2.3.4"), trusted_proxies=0) == "10.0.0.9"


@pytest.mark.parametrize(
    ("header", "trusted", "expected"),
    [
        ("203.0.113.7", 1, "203.0.113.7"),  # one proxy appended the client
        ("203.0.113.7, 76.76.21.9", 2, "203.0.113.7"),  # client, then the Vercel hop appended by the LB
        ("evil, 203.0.113.7, 76.76.21.9", 2, "203.0.113.7"),  # entries left of the trusted ones are ignored
    ],
)
def test_real_client_is_the_nth_entry_from_the_right(header: str, trusted: int, expected: str) -> None:
    assert client_ip(_request(header), trusted_proxies=trusted) == expected


def test_falls_back_to_the_peer_when_the_header_is_missing_or_too_short() -> None:
    assert client_ip(_request(None), trusted_proxies=2) == "10.0.0.9"
    assert client_ip(_request("203.0.113.7"), trusted_proxies=2) == "10.0.0.9"
    assert client_ip(_request(""), trusted_proxies=1) == "10.0.0.9"


def test_rate_limit_is_per_user_behind_a_proxy_and_cannot_be_spoofed(make_client) -> None:
    client = make_client(_coingecko, trusted_proxy_count=1)  # test settings: 3 analyses per window
    url = f"/api/v1/tokens/solana/{MOCK_ADDRESS}"

    def call(ip: str) -> int:
        return client.get(url, headers={"X-Forwarded-For": ip}).status_code

    assert [call("198.51.100.1") for _ in range(4)] == [200, 200, 200, 429]
    assert call("198.51.100.2") == 200  # a different user is unaffected

    # With one trusted proxy only the LAST entry counts; prepending fake IPs does not reset the bucket.
    assert client.get(url, headers={"X-Forwarded-For": "6.6.6.6, 198.51.100.1"}).status_code == 429


def test_without_trusted_proxies_the_header_cannot_reset_the_limit(make_client) -> None:
    client = make_client(_coingecko)  # trusted_proxy_count = 0
    url = f"/api/v1/tokens/solana/{MOCK_ADDRESS}"
    codes = [client.get(url, headers={"X-Forwarded-For": f"9.9.9.{i}"}).status_code for i in range(4)]
    assert codes == [200, 200, 200, 429]


# ------------------------------------------------------------------ access log and headers


def test_responses_carry_request_id_and_safe_headers(make_client) -> None:
    response = make_client(_coingecko).get("/api/v1/health")
    assert len(response.headers["x-request-id"]) == 12
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"


def test_access_log_has_path_and_status_but_never_the_query_or_cookies(make_client, caplog) -> None:
    client = make_client(_coingecko)
    with caplog.at_level(logging.INFO, logger="chainsentinel.access"):
        client.get("/api/v1/health?secret=hunter2", headers={"Cookie": "cs_session=super-secret-token"})
    lines = [r.getMessage() for r in caplog.records if r.name == "chainsentinel.access"]
    assert lines and "/api/v1/health -> 200" in lines[0]
    assert "hunter2" not in lines[0] and "super-secret-token" not in lines[0]


# ------------------------------------------------------------------ startup warnings


def test_no_warnings_outside_production() -> None:
    assert production_warnings(Settings(_env_file=None, environment="development")) == []


def test_production_warns_about_every_dangerous_default() -> None:
    warnings = " ".join(production_warnings(Settings(_env_file=None, environment="production")))
    for expected in ("COINGECKO_API_KEY", "SESSION_SECRET", "Supabase", "CORS_ORIGINS", "APP_ORIGIN", "TRUSTED_PROXY_COUNT"):
        assert expected in warnings


def test_a_correct_production_config_has_no_warnings() -> None:
    settings = Settings(
        _env_file=None,
        environment="production",
        coingecko_api_key=SecretStr("k"),
        session_secret=SecretStr("s" * 40),
        supabase_url="https://p.supabase.co",
        supabase_service_role_key=SecretStr("k"),
        cors_origins="https://chainsentinel.vercel.app",
        app_origin="https://chainsentinel.vercel.app",
        trusted_proxy_count=2,
    )
    assert production_warnings(settings) == []
