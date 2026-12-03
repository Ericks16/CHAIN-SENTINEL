"""Risk index tests. Signals are built directly (test data)."""

from app.schemas.evidence import Signal, SignalStatus
from app.services.risk_index import SIGNAL_WEIGHTS, compute_risk_index
from app.services.normalizers import normalize_token_analysis
from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_TOKEN_PAYLOAD


def _signals(default: SignalStatus, **overrides: SignalStatus) -> list[Signal]:
    return [
        Signal(id=signal_id, title=signal_id, status=overrides.get(signal_id, default), detail="", rule="r")
        for signal_id in SIGNAL_WEIGHTS
    ]


def test_weights_sum_to_100() -> None:
    assert sum(SIGNAL_WEIGHTS.values()) == 100


def test_all_ok_is_zero_and_all_risk_is_hundred() -> None:
    assert compute_risk_index(_signals("ok")).score == 0
    assert compute_risk_index(_signals("ok")).level == "low"
    high = compute_risk_index(_signals("risk"))
    assert high.score == 100 and high.level == "high"


def test_caution_counts_half() -> None:
    assert compute_risk_index(_signals("caution")).score == 50


def test_weighting_uses_signal_weights() -> None:
    # Only honeypot (25) at risk, rest ok -> 25.
    index = compute_risk_index(_signals("ok", honeypot="risk"))
    assert index.score == 25 and index.level == "moderate"


def test_unknown_is_excluded_not_penalised() -> None:
    # honeypot (25) unknown; everything else ok -> still 0, but coverage drops to 75%.
    index = compute_risk_index(_signals("ok", honeypot="unknown"))
    assert index.score == 0 and index.coverage_pct == 75


def test_insufficient_coverage_refuses_to_score() -> None:
    index = compute_risk_index(_signals("unknown", verification="ok"))
    assert index.score is None and index.level == "insufficient_data"
    assert compute_risk_index(_signals("unknown")).score is None


def test_contributions_are_explainable() -> None:
    index = compute_risk_index(_signals("ok", mint_authority="risk"))
    mint = next(c for c in index.contributions if c.signal_id == "mint_authority")
    assert mint.weight == 20 and mint.points == 20 and mint.status == "risk"
    assert abs(sum(c.points for c in index.contributions) - 20) < 1e-9


def test_analysis_includes_index_and_market_evidence() -> None:
    analysis = normalize_token_analysis(MOCK_ADDRESS, MOCK_TOKEN_PAYLOAD, MOCK_INFO_PAYLOAD)
    assert analysis.risk_index is not None and analysis.risk_index.score is not None
    ids = {e.id for e in analysis.evidence}
    assert {"ev.price_usd", "ev.fdv_usd", "ev.volume_24h_usd"} <= ids
    assert "ev.market_cap_usd" not in ids or analysis.market.market_cap_usd is not None
