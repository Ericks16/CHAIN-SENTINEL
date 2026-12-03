"""Live integration test against the REAL CoinGecko API.

Skipped unless COINGECKO_API_KEY is available (environment or backend/.env). Uses the wrapped SOL mint,
which CoinGecko is expected to know. Run:  pytest -m live
"""

import pytest

from app.core.config import Settings
from app.services.coingecko import CoinGeckoService

WRAPPED_SOL = "So11111111111111111111111111111111111111112"

_settings = Settings()
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(_settings.coingecko_api_key is None, reason="COINGECKO_API_KEY not set"),
]


async def test_live_wrapped_sol_analysis() -> None:
    service = CoinGeckoService(_settings)
    try:
        analysis = await service.get_solana_token_analysis(WRAPPED_SOL)
    finally:
        await service.aclose()

    assert analysis.profile.address == WRAPPED_SOL
    assert analysis.market.price_usd is not None and analysis.market.price_usd > 0
    known_evidence = {e.id for e in analysis.evidence}
    assert analysis.signals
    for signal in analysis.signals:
        assert set(signal.evidence_ids) <= known_evidence


@pytest.mark.skipif(_settings.gemini_api_key is None, reason="GEMINI_API_KEY not set")
async def test_live_gemini_investigation_is_audited() -> None:
    """Real CoinGecko + real Gemini. Asserts the contract (not the wording, which varies run to run)."""
    from app.services.investigation import InvestigationService
    from app.services.llm import build_llm_client

    coingecko = CoinGeckoService(_settings)
    try:
        report = await InvestigationService(_settings, coingecko, build_llm_client(_settings)).investigate(WRAPPED_SOL)
        evidence_ids = {e.id for e in (await coingecko.get_solana_token_analysis(WRAPPED_SOL)).evidence}
    finally:
        await coingecko.aclose()

    if report.agent_status == "failed":
        pytest.skip(f"Gemini unavailable right now (transient): {report.status_message}")
    assert report.agent_status in ("completed", "partial")
    assert report.findings, "expected at least one audited finding"
    for finding in report.findings:
        assert finding.audit.status == "verified"
        assert finding.evidence_ids and set(finding.evidence_ids) <= evidence_ids
    assert all(f.audit.status == "rejected" and f.audit.reasons for f in report.rejected_findings)


async def test_live_ohlcv_candles_are_ascending_and_unique() -> None:
    service = CoinGeckoService(_settings)
    try:
        series = await service.get_solana_token_ohlcv(WRAPPED_SOL, "hour", 1, 24)
    finally:
        await service.aclose()

    times = [candle.time for candle in series.candles]
    assert times and times == sorted(set(times))
    assert all(candle.high >= candle.low for candle in series.candles)
