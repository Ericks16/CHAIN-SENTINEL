from datetime import UTC, datetime

from app.services.normalizers import normalize_token_analysis, to_datetime, to_float
from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_POOL, MOCK_TOKEN_PAYLOAD


def test_full_normalization() -> None:
    result = normalize_token_analysis(MOCK_ADDRESS, MOCK_TOKEN_PAYLOAD, MOCK_INFO_PAYLOAD)

    assert result.profile.symbol == "WOJAK"
    assert result.profile.websites == ["https://wojakmeme.fun"]
    assert result.market.price_usd == 0.002108045566
    assert result.market.volume_24h_usd == 235212.154504941
    assert result.market.price_change_pct.h24 == -18.37
    assert result.top_pool is not None and result.top_pool.address == MOCK_POOL
    assert result.top_pool.liquidity_usd == 378242.8559
    assert result.top_pool.transactions_24h.buys == 718
    assert result.holders is not None and result.holders.count == 19901
    assert result.holders.top_10_pct == 32.9547
    assert result.security is not None and result.security.mint_authority == "no"
    assert all(source.available for source in result.sources)


def test_missing_fields_stay_none_and_are_never_invented() -> None:
    # market_cap_usd is null in the payload: it must remain None, not be replaced by FDV.
    result = normalize_token_analysis(MOCK_ADDRESS, MOCK_TOKEN_PAYLOAD, None, info_note="plan restricted")

    assert result.market.market_cap_usd is None
    assert result.holders is None
    assert result.security is None
    assert result.sources[1].available is False
    assert result.sources[1].note == "plan restricted"


def test_token_without_pools() -> None:
    payload = {"data": MOCK_TOKEN_PAYLOAD["data"]}
    result = normalize_token_analysis(MOCK_ADDRESS, payload, None)

    assert result.top_pool is None
    assert result.pool_count == 0
    assert result.market.price_change_pct.h24 is None


def test_parsers_are_defensive() -> None:
    assert to_float("not-a-number") is None
    assert to_float(None) is None
    assert to_float(True) is None
    assert to_datetime("1790730160") == datetime.fromtimestamp(1790730160, tz=UTC)
    assert to_datetime("2025-11-03T20:41:29Z") == datetime(2025, 11, 3, 20, 41, 29, tzinfo=UTC)
    assert to_datetime("garbage") is None
