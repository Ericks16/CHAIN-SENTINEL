from typing import Literal

from pydantic import BaseModel

from app.schemas.evidence import SignalStatus

RiskLevel = Literal["low", "moderate", "elevated", "high", "insufficient_data"]


class RiskContribution(BaseModel):
    signal_id: str
    weight: int
    status: SignalStatus
    points: float  # weight * status severity; 0 for unknown (excluded from the denominator)


class RiskIndex(BaseModel):
    """Sentinel Risk Index: 0 (lowest risk) to 100 (highest). None when too little data to score."""

    score: int | None
    level: RiskLevel
    coverage_pct: int  # share of total signal weight that had a usable (non-unknown) status
    contributions: list[RiskContribution]
    method: str
