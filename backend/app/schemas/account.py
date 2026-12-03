from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.investigation import InvestigationReport
from app.schemas.risk import RiskLevel
from app.schemas.token import TokenAnalysis


class ChallengeRequest(BaseModel):
    address: str


class Challenge(BaseModel):
    nonce: str
    message: str  # the exact text the wallet must sign
    expires_at: datetime


class VerifyRequest(BaseModel):
    address: str
    nonce: str
    signature: str = Field(description="Base64 of the 64-byte ed25519 signature over the challenge message.")


class Me(BaseModel):
    address: str


class AddWatchlistRequest(BaseModel):
    address: str


class WatchlistItem(BaseModel):
    token_address: str
    symbol: str | None = None
    name: str | None = None
    image_url: str | None = None
    added_at: datetime
    last_risk_score: int | None = None
    last_risk_level: RiskLevel | None = None
    last_signal_statuses: dict[str, str] = Field(default_factory=dict)
    last_checked_at: datetime | None = None


AlertKind = Literal["risk_level_changed", "signal_changed"]


class Alert(BaseModel):
    id: str
    token_address: str
    symbol: str | None = None
    kind: AlertKind
    message: str
    created_at: datetime
    read: bool = False


class RefreshResult(BaseModel):
    checked: int
    alerts_created: int
    failed: list[str] = Field(default_factory=list)  # token addresses that could not be checked


class AlertsSummary(BaseModel):
    alerts: list[Alert]
    unread: int


class ReportSummary(BaseModel):
    id: str
    token_address: str
    symbol: str | None = None
    name: str | None = None
    risk_score: int | None = None
    risk_level: RiskLevel | None = None
    agent_status: str
    created_at: datetime


class ReportRecord(BaseModel):
    summary: ReportSummary
    analysis: TokenAnalysis
    report: InvestigationReport
