"""Signal rules. Inputs are MOCK analyses built from test fixtures."""

from datetime import UTC, datetime, timedelta

from app.schemas.token import TokenAnalysis
from app.services.normalizers import normalize_token_analysis
from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_TOKEN_PAYLOAD, token_payload_as_quote

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


def _analysis(token=MOCK_TOKEN_PAYLOAD, info=MOCK_INFO_PAYLOAD, **info_overrides) -> TokenAnalysis:
    if info is not None and info_overrides:
        import copy

        info = copy.deepcopy(info)
        info["data"]["attributes"].update(info_overrides)
    return normalize_token_analysis(MOCK_ADDRESS, token, info, fetched_at=NOW)


def _status(analysis: TokenAnalysis) -> dict[str, str]:
    return {signal.id: signal.status for signal in analysis.signals}


def test_every_non_unknown_signal_cites_existing_evidence() -> None:
    analysis = _analysis()
    known = {e.id for e in analysis.evidence}
    for signal in analysis.signals:
        assert signal.rule
        if signal.status != "unknown":
            assert signal.evidence_ids, signal.id
        assert set(signal.evidence_ids) <= known


def test_baseline_statuses() -> None:
    status = _status(_analysis())
    assert status["mint_authority"] == "ok"
    assert status["freeze_authority"] == "ok"
    assert status["honeypot"] == "unknown"  # CoinGecko says "unknown": we do not upgrade it
    assert status["holder_concentration"] == "ok"  # top 10 = 32.95%
    assert status["verification"] == "ok"
    assert status["trading_activity"] == "ok"  # 1474 swaps


def test_active_authorities_are_risks() -> None:
    status = _status(_analysis(mint_authority="yes", freeze_authority="yes", is_honeypot="yes"))
    assert status["mint_authority"] == status["freeze_authority"] == status["honeypot"] == "risk"


def test_holder_concentration_thresholds() -> None:
    def with_top10(value: str) -> str:
        import copy

        info = copy.deepcopy(MOCK_INFO_PAYLOAD)
        info["data"]["attributes"]["holders"]["distribution_percentage"]["top_10"] = value
        return _status(_analysis(info=info))["holder_concentration"]

    assert with_top10("39.9") == "ok"
    assert with_top10("40") == "caution"
    assert with_top10("80") == "risk"


def test_missing_info_yields_unknown_not_ok() -> None:
    status = _status(_analysis(info=None))
    for signal_id in ("mint_authority", "freeze_authority", "honeypot", "holder_concentration", "verification"):
        assert status[signal_id] == "unknown"


def test_pool_age_thresholds() -> None:
    # Pool created 2025-11-03 -> far older than 7 days at NOW.
    assert _status(_analysis())["pool_age"] == "ok"

    def aged(hours: float) -> str:
        import copy

        payload = copy.deepcopy(MOCK_TOKEN_PAYLOAD)
        created = (NOW - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
        payload["included"][0]["attributes"]["pool_created_at"] = created
        return _status(_analysis(token=payload))["pool_age"]

    assert aged(2) == "risk"
    assert aged(72) == "caution"


def test_liquidity_depth_rules() -> None:
    def with_reserve(reserve: str, market_cap: str | None = "1000000") -> str:
        import copy

        payload = copy.deepcopy(MOCK_TOKEN_PAYLOAD)
        payload["data"]["attributes"]["total_reserve_in_usd"] = reserve
        payload["data"]["attributes"]["market_cap_usd"] = market_cap
        return _status(_analysis(token=payload))["liquidity_depth"]

    assert with_reserve("1000") == "risk"  # below the $10k floor
    assert with_reserve("10000") == "caution"  # above risk floor, below $100k
    assert with_reserve("500000") == "ok"  # 50% of market cap
    assert with_reserve("5000000") == "unknown"  # 5x market cap: implausible, not scored
    # Large cap: ratio 0.45% is a caution (not a risk), as seen live for a legitimate large token.
    assert with_reserve("3400000", "750000000") == "caution"
    assert with_reserve("400000", "750000000") == "risk"  # ratio 0.05% < 0.1%
    # Falls back to FDV when market cap is missing (mock FDV ~2.1M, reserve 324k -> ok).
    assert _status(_analysis())["liquidity_depth"] == "ok"


def test_quote_role_pool_is_not_attributed_to_the_token() -> None:
    analysis = _analysis(token=token_payload_as_quote())

    assert analysis.top_pool is not None and analysis.top_pool.token_role == "quote"
    assert analysis.market.price_change_pct.h24 is None
    status = _status(analysis)
    assert status["pool_age"] == "unknown"
    assert status["trading_activity"] == "unknown"


def test_base_role_pool_is_preferred_over_quote_pool() -> None:
    import copy

    payload = copy.deepcopy(MOCK_TOKEN_PAYLOAD)
    quote_pool = copy.deepcopy(token_payload_as_quote()["included"][0])
    quote_pool["attributes"]["address"] = "QuotePool1111111111111111111111111111111111"
    payload["included"].insert(0, quote_pool)  # returned first, but token is quote there

    analysis = _analysis(token=payload)
    assert analysis.top_pool is not None
    assert analysis.top_pool.token_role == "base"
    assert analysis.pool_count == 2
