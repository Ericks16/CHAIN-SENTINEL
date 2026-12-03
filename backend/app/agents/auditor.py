"""Auditor agent: decides which LLM statements may be shown as findings.

Deliberately rule-based, not another LLM: the thing that checks the model must not share its failure
modes. A finding is verified only if it (1) cites evidence that exists, (2) states no number that is not
grounded in the evidence/signals, and (3) contains no investment advice or unproven accusation.
Rejected findings are kept with their reasons so users can see what was filtered out.
"""

import re

from app.schemas.investigation import Audit, Finding, RawFinding
from app.schemas.token import TokenAnalysis

MAX_CLAIM_CHARS = 400
FREE_INTEGER_LIMIT = 10  # "top 10", "3 pools", "2 signals" need no grounding

_FORBIDDEN = re.compile(
    r"\b(guarantee[sd]?|financial advice|investment advice|you should (?:buy|sell)|buy now|sell now|"
    r"will (?:moon|pump|dump|rise|fall|go up|go down|crash)|rug ?pull(?:ed|s)?|scam(?:s|mer)?|fraud(?:ulent)?)\b",
    re.IGNORECASE,
)
_NUMBER = re.compile(
    r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s*(%|k|m|b|bn|million|billion|thousand)?(?![\w])",
    re.IGNORECASE,
)
_SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9}


def _numbers_in(text: str) -> list[tuple[float, int, float]]:
    """(value, decimals, scale) for each number in text. 'scale' converts '945M' -> 945e6."""
    found = []
    for raw, suffix in _NUMBER.findall(text):
        digits = raw.replace(",", "")
        decimals = len(digits.split(".")[1]) if "." in digits else 0
        scale = _SCALE.get((suffix or "").lower(), 1.0)
        try:
            found.append((float(digits), decimals, scale))
        except ValueError:
            continue
    return found


def grounded_numbers(analysis: TokenAnalysis) -> list[float]:
    """Every figure a statement may legitimately quote: evidence values, signal texts, rules, index."""
    values: list[float] = []
    for evidence in analysis.evidence:
        if isinstance(evidence.value, bool):
            continue
        if isinstance(evidence.value, (int, float)):
            values.append(float(evidence.value))
        elif isinstance(evidence.value, str):
            values.extend(value * scale for value, _, scale in _numbers_in(evidence.value))
    for signal in analysis.signals:
        for text in (signal.detail, signal.rule):
            values.extend(value * scale for value, _, scale in _numbers_in(text))
    if analysis.risk_index is not None:
        values.append(float(analysis.risk_index.coverage_pct))
        if analysis.risk_index.score is not None:
            values.append(float(analysis.risk_index.score))
    return values


def _number_is_grounded(value: float, decimals: int, scale: float, known: list[float]) -> bool:
    if scale == 1.0 and decimals == 0 and value <= FREE_INTEGER_LIMIT:
        return True
    target = value * scale
    tolerance = 10 ** (-decimals) * scale  # one unit of the last stated digit (tolerates truncation)
    return any(abs(candidate - target) <= tolerance for candidate in known)


def ungrounded_numbers(text: str, analysis: TokenAnalysis) -> list[str]:
    known = grounded_numbers(analysis)
    return [
        f"{value:g}"
        for value, decimals, scale in _numbers_in(text)
        if not _number_is_grounded(value, decimals, scale, known)
    ]


def audit_text(text: str, analysis: TokenAnalysis) -> list[str]:
    """Reasons the text must be rejected (empty list = passes). Shared by findings and the summary."""
    reasons: list[str] = []
    if not text.strip():
        reasons.append("Empty statement.")
    if len(text) > MAX_CLAIM_CHARS * 2:
        reasons.append("Statement is too long.")
    if _FORBIDDEN.search(text):
        reasons.append("Contains investment advice, a prediction or an unproven accusation.")
    bad_numbers = ungrounded_numbers(text, analysis)
    if bad_numbers:
        reasons.append(f"States figures not found in the evidence: {', '.join(bad_numbers)}.")
    return reasons


def audit_findings(
    analysis: TokenAnalysis, raw_findings: list[tuple[str, RawFinding]]
) -> tuple[list[Finding], list[Finding]]:
    """`raw_findings` are (agent_name, finding). Returns (verified, rejected) with stable ids."""
    known_evidence = {evidence.id for evidence in analysis.evidence}
    verified: list[Finding] = []
    rejected: list[Finding] = []

    for index, (agent, raw) in enumerate(raw_findings, start=1):
        reasons = audit_text(raw.claim, analysis)
        evidence_ids = list(dict.fromkeys(raw.evidence_ids))
        if not evidence_ids:
            reasons.append("Cites no evidence.")
        missing = [evidence_id for evidence_id in evidence_ids if evidence_id not in known_evidence]
        if missing:
            reasons.append(f"Cites evidence that does not exist: {', '.join(missing)}.")

        finding = Finding(
            id=f"f{index}",
            agent=agent,  # type: ignore[arg-type]
            claim=raw.claim.strip(),
            evidence_ids=evidence_ids,
            confidence=raw.confidence,
            audit=Audit(status="rejected" if reasons else "verified", reasons=reasons),
        )
        (rejected if reasons else verified).append(finding)
    return verified, rejected
