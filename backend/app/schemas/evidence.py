from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

SignalStatus = Literal["ok", "caution", "risk", "unknown"]


class Evidence(BaseModel):
    """One verifiable fact, traceable to the exact upstream endpoint and field it came from."""

    id: str
    label: str
    source: str = "CoinGecko API"
    endpoint: str
    field: str
    value: str | float | bool | None
    fetched_at: datetime


class Signal(BaseModel):
    """A deterministic, explainable assessment. Never asserted without evidence (or an explicit 'unknown')."""

    id: str
    title: str
    status: SignalStatus
    detail: str
    rule: str = Field(description="The human-readable rule/threshold that produced the status.")
    evidence_ids: list[str] = Field(default_factory=list)
