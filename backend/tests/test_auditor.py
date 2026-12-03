"""Auditor tests on a MOCK analysis (test fixtures)."""

from datetime import UTC, datetime

import pytest

from app.agents.auditor import audit_findings, audit_text, ungrounded_numbers
from app.services.normalizers import normalize_token_analysis
from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_TOKEN_PAYLOAD
from tests.fakes import finding

ANALYSIS = normalize_token_analysis(
    MOCK_ADDRESS, MOCK_TOKEN_PAYLOAD, MOCK_INFO_PAYLOAD, fetched_at=datetime(2026, 12, 3, tzinfo=UTC)
)


def _audit(raw):
    return audit_findings(ANALYSIS, [("security_analyst", raw)])


def test_grounded_finding_is_verified() -> None:
    verified, rejected = _audit(finding("No mint authority exists, so supply cannot be increased.", "ev.mint_authority"))
    assert len(verified) == 1 and not rejected
    assert verified[0].audit.status == "verified" and verified[0].id == "f1"


def test_missing_or_nonexistent_evidence_is_rejected() -> None:
    _, rejected = _audit(finding("Looks fine."))
    assert "Cites no evidence." in rejected[0].audit.reasons

    _, rejected = _audit(finding("Looks fine.", "ev.made_up"))
    assert any("does not exist" in reason for reason in rejected[0].audit.reasons)


@pytest.mark.parametrize(
    "claim",
    [
        "The top 10 holders control 32.9% of supply.",  # 32.9547 truncated
        "The top 10 holders control 33% of supply.",  # rounded
        "24h volume is $235.2K.",  # 235212 scaled
        "Fully diluted value is about $2.11M.",  # 2107721 scaled
        "Holder count is 19,901.",
        "There are 3 pools.",  # tiny integers need no grounding
    ],
)
def test_grounded_numbers_pass(claim: str) -> None:
    assert ungrounded_numbers(claim, ANALYSIS) == []


@pytest.mark.parametrize(
    "claim",
    [
        "The top 10 holders control 45% of supply.",
        "24h volume is $9.9M.",
        "There are 52,000 holders.",
    ],
)
def test_invented_numbers_are_rejected(claim: str) -> None:
    verified, rejected = _audit(finding(claim, "ev.top_10_pct"))
    assert not verified
    assert any("figures not found" in reason for reason in rejected[0].audit.reasons)


@pytest.mark.parametrize(
    "claim",
    [
        "This is a scam.",
        "You should buy before it rises.",
        "The price will go up soon.",
        "Guaranteed returns.",
        "This looks like a rug pull.",
        "This is not financial advice, but sell now.",
    ],
)
def test_advice_predictions_and_accusations_are_rejected(claim: str) -> None:
    assert audit_text(claim, ANALYSIS)


def test_duplicate_evidence_ids_are_collapsed_and_ids_are_stable() -> None:
    verified, _ = audit_findings(
        ANALYSIS,
        [
            ("security_analyst", finding("No mint authority.", "ev.mint_authority", "ev.mint_authority")),
            ("market_analyst", finding("No freeze authority.", "ev.freeze_authority")),
        ],
    )
    assert verified[0].evidence_ids == ["ev.mint_authority"]
    assert [f.id for f in verified] == ["f1", "f2"]


def test_mixed_batch_splits_verified_and_rejected() -> None:
    verified, rejected = audit_findings(
        ANALYSIS,
        [
            ("security_analyst", finding("No mint authority.", "ev.mint_authority")),
            ("market_analyst", finding("Invented 77% figure.", "ev.price_usd")),
        ],
    )
    assert [f.id for f in verified] == ["f1"] and [f.id for f in rejected] == ["f2"]
