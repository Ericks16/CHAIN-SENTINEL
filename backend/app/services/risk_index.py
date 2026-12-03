"""Sentinel Risk Index: a transparent weighted aggregation of the deterministic signals.

index = 100 * sum(weight * severity) / sum(weight of signals with a known status)
severity: risk = 1.0, caution = 0.5, ok = 0.  Unknown signals are excluded from both sums, so missing
data neither raises nor lowers the score; it lowers `coverage`. Below MIN_COVERAGE_PCT we refuse to score.
No LLM is involved: the same inputs always give the same index.
"""

from app.schemas.evidence import Signal, SignalStatus
from app.schemas.risk import RiskContribution, RiskIndex, RiskLevel

# Weights sum to 100. They encode "how bad is this if true", not probability.
SIGNAL_WEIGHTS: dict[str, int] = {
    "honeypot": 25,
    "mint_authority": 20,
    "holder_concentration": 15,
    "liquidity_depth": 15,
    "freeze_authority": 10,
    "pool_age": 5,
    "trading_activity": 5,
    "verification": 5,
}
SEVERITY: dict[SignalStatus, float] = {"risk": 1.0, "caution": 0.5, "ok": 0.0, "unknown": 0.0}
MIN_COVERAGE_PCT = 50

METHOD = (
    "Weighted share of risk across signals with known status (risk=1, caution=0.5, ok=0); unknown signals are "
    f"excluded and lower coverage. Not scored below {MIN_COVERAGE_PCT}% coverage."
)


def _level(score: int) -> RiskLevel:
    if score < 25:
        return "low"
    if score < 50:
        return "moderate"
    if score < 75:
        return "elevated"
    return "high"


def compute_risk_index(signals: list[Signal]) -> RiskIndex:
    total_weight = sum(SIGNAL_WEIGHTS.values())
    known_weight = 0
    weighted_points = 0.0
    contributions: list[RiskContribution] = []

    for signal in signals:
        weight = SIGNAL_WEIGHTS.get(signal.id, 0)
        if weight == 0:
            continue
        known = signal.status != "unknown"
        points = weight * SEVERITY[signal.status] if known else 0.0
        if known:
            known_weight += weight
            weighted_points += points
        contributions.append(
            RiskContribution(signal_id=signal.id, weight=weight, status=signal.status, points=points)
        )

    coverage = round(100 * known_weight / total_weight)
    if coverage < MIN_COVERAGE_PCT or known_weight == 0:
        return RiskIndex(score=None, level="insufficient_data", coverage_pct=coverage,
                         contributions=contributions, method=METHOD)

    score = round(100 * weighted_points / known_weight)
    return RiskIndex(score=score, level=_level(score), coverage_pct=coverage,
                     contributions=contributions, method=METHOD)
