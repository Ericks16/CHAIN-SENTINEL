from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.risk import RiskIndex

Confidence = Literal["low", "medium", "high"]
AgentName = Literal["security_analyst", "market_analyst"]
AgentStatus = Literal["completed", "partial", "not_configured", "failed"]


class RawFinding(BaseModel):
    """What an analyst LLM must emit (structured output). Untrusted until audited."""

    claim: str = Field(max_length=400, description="One factual statement using only the provided data.")
    evidence_ids: list[str] = Field(description="Ids from the provided evidence list that support the claim.")
    confidence: Confidence


class AnalystOutput(BaseModel):
    findings: list[RawFinding] = Field(max_length=6)


class SummaryOutput(BaseModel):
    summary: str = Field(max_length=700)


class Audit(BaseModel):
    status: Literal["verified", "rejected"]
    reasons: list[str] = Field(default_factory=list)


class Finding(BaseModel):
    id: str
    agent: AgentName
    claim: str
    evidence_ids: list[str]
    confidence: Confidence
    audit: Audit


class InvestigationReport(BaseModel):
    address: str
    agent_status: AgentStatus
    status_message: str | None = None
    summary: str
    summary_source: Literal["llm", "deterministic"]
    findings: list[Finding]  # audited and verified only
    rejected_findings: list[Finding]  # kept for transparency, never presented as facts
    risk_index: RiskIndex | None
    model: str | None
    generated_at: datetime
    saved_report_id: str | None = None  # set when a signed-in user's run was saved to their reports
