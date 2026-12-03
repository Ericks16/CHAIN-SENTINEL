"""Test fixtures.

IMPORTANT: every payload in this file is a MOCK shaped after the examples in the official CoinGecko
docs (token 8J69rb...pump "Wojak"). It is test data only and must never be shown as real market data.
"""

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.core.rate_limit import reset_rate_limiter
from app.main import create_app
from app.services.coingecko import CoinGeckoService

MOCK_ADDRESS = "8J69rbLTzWWgUJziFY8jeu5tDwEPBwUz4pKBMr5rpump"
MOCK_POOL = "FDrY5i5kuadZ1ik8gPS26qjj9Rw9mpufXMegGC2HNSP7"

MOCK_TOKEN_PAYLOAD = {
    "data": {
        "id": f"solana_{MOCK_ADDRESS}",
        "type": "token",
        "attributes": {
            "address": MOCK_ADDRESS,
            "name": "Wojak",
            "symbol": "WOJAK",
            "decimals": 6,
            "coingecko_coin_id": "wojak-4",
            "price_usd": "0.002108045566",
            "fdv_usd": "2107721.35423239",
            "total_reserve_in_usd": "324836.6973",
            "volume_usd": {"h24": "235212.154504941"},
            "market_cap_usd": None,
            "last_trade_timestamp": "1790730160",
        },
    },
    "included": [
        {
            "id": f"solana_{MOCK_POOL}",
            "type": "pool",
            "attributes": {
                "address": MOCK_POOL,
                "name": "WOJAK / SOL",
                "pool_created_at": "2025-11-03T20:41:29Z",
                "reserve_in_usd": "378242.8559",
                "price_change_percentage": {"m5": "0", "h1": "0.29", "h6": "-4.34", "h24": "-18.37"},
                "transactions": {"h24": {"buys": 718, "sells": 756, "buyers": 449, "sellers": 478}},
                "volume_usd": {"h24": "196594.914390978"},
            },
            "relationships": {
                "base_token": {"data": {"id": f"solana_{MOCK_ADDRESS}", "type": "token"}},
                "quote_token": {"data": {"id": "solana_So11111111111111111111111111111111111111112", "type": "token"}},
            },
        }
    ],
}


def token_payload_as_quote() -> dict:
    """Same payload, but the analyzed token is the QUOTE asset of the pool (the wrapped-SOL situation)."""
    import copy

    payload = copy.deepcopy(MOCK_TOKEN_PAYLOAD)
    relationships = payload["included"][0]["relationships"]
    relationships["base_token"], relationships["quote_token"] = relationships["quote_token"], relationships["base_token"]
    return payload


MOCK_OHLCV_PAYLOAD = {
    "data": {
        "attributes": {
            "ohlcv_list": [  # CoinGecko returns newest first
                [1700003600, 3.0, 4.0, 2.5, 3.5, 100.0],
                [1700000000, 1.0, 2.0, 0.5, 1.5, 50.0],
                [1700003600, 3.0, 4.0, 2.5, 3.5, 100.0],  # duplicate timestamp
                [1700007200, "bad"],  # malformed row
            ]
        }
    },
    "meta": {},
}

MOCK_INFO_PAYLOAD = {
    "data": {
        "attributes": {
            "name": "Wojak",
            "symbol": "WOJAK",
            "image_url": "https://example.test/wojak.png",
            "websites": ["https://wojakmeme.fun"],
            "twitter_handle": "wojakonx",
            "description": "Mock description",
            "gt_score": 72.7,
            "gt_verified": True,
            "categories": ["Pump Fun"],
            "holders": {
                "count": 19901,
                "distribution_percentage": {"top_10": "32.9547", "11_20": "7.1417", "21_40": "9.5026", "rest": "50.401"},
                "last_updated": "2026-09-29T03:08:40Z",
            },
            "mint_authority": "no",
            "freeze_authority": "no",
            "is_honeypot": "unknown",
        }
    }
}


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        coingecko_api_key=SecretStr("test-key"),
        coingecko_cache_ttl_seconds=60,
        coingecko_max_retries=1,
        analyze_rate_limit_requests=3,
        investigate_rate_limit_requests=2,
        gemini_api_key=None,
        session_secret=SecretStr("test-session-secret-not-for-production"),
        sqlite_path=":memory:",
        supabase_url=None,
        supabase_service_role_key=None,
        watchlist_max_items=3,
    )


async def _no_sleep(_: float) -> None:
    return None


@pytest.fixture
def make_service():
    def factory(settings: Settings, handler: httpx.MockTransport) -> CoinGeckoService:
        client = httpx.AsyncClient(base_url=settings.coingecko_base_url, transport=handler)
        return CoinGeckoService(settings, client=client, sleeper=_no_sleep)

    return factory


@pytest.fixture
def make_app(settings: Settings, make_service):
    """Builds an app with mocked CoinGecko (and optional mock LLM / auth clock / settings overrides)."""

    def factory(handler, llm=None, auth_factory=None, **overrides):
        reset_rate_limiter()
        effective = settings.model_copy(update=overrides) if overrides else settings
        service = make_service(effective, httpx.MockTransport(handler))
        auth = auth_factory(effective) if auth_factory else None
        return create_app(effective, service, llm=llm, auth=auth)

    return factory


@pytest.fixture
def make_client(make_app):
    def factory(handler, llm=None, **overrides) -> TestClient:
        return TestClient(make_app(handler, llm=llm, **overrides))

    return factory
