import asyncio
import logging
import uuid
from datetime import UTC, datetime

from app.core.config import Settings
from app.core.errors import AppError, LimitReachedError, NotFoundError
from app.schemas.account import (
    Alert,
    AlertKind,
    RefreshResult,
    ReportRecord,
    ReportSummary,
    WatchlistItem,
)
from app.schemas.investigation import InvestigationReport
from app.schemas.token import TokenAnalysis
from app.services.coingecko import CoinGeckoService
from app.services.store import Store

logger = logging.getLogger("chainsentinel.account")

_REFRESH_CONCURRENCY = 3


def snapshot_of(analysis: TokenAnalysis) -> tuple[int | None, str | None, dict[str, str]]:
    index = analysis.risk_index
    return (
        index.score if index else None,
        index.level if index else None,
        {signal.id: signal.status for signal in analysis.signals},
    )


def diff_snapshot(previous: WatchlistItem, analysis: TokenAnalysis) -> list[tuple[AlertKind, str]]:
    """Alerts for what changed since the last check. Pure and deterministic.

    Transitions to/from 'unknown' are ignored: they reflect data availability, not a change in the token.
    """
    changes: list[tuple[AlertKind, str]] = []
    score, level, statuses = snapshot_of(analysis)

    if (
        previous.last_risk_level is not None
        and level is not None
        and previous.last_risk_level != level
        and previous.last_risk_score is not None
        and score is not None
        and "insufficient_data" not in (previous.last_risk_level, level)
    ):
        changes.append(
            (
                "risk_level_changed",
                f"Risk level changed from {previous.last_risk_level} to {level} "
                f"(Sentinel Risk Index {previous.last_risk_score} → {score}).",
            )
        )

    titles = {signal.id: signal.title for signal in analysis.signals}
    for signal_id, new_status in statuses.items():
        old_status = previous.last_signal_statuses.get(signal_id)
        if old_status is None or old_status == new_status or "unknown" in (old_status, new_status):
            continue
        changes.append(("signal_changed", f"{titles.get(signal_id, signal_id)}: {old_status} → {new_status}."))
    return changes


class AccountService:
    def __init__(self, settings: Settings, store: Store, coingecko: CoinGeckoService) -> None:
        self._settings = settings
        self._store = store
        self._coingecko = coingecko

    # ------------------------------------------------------------------ watchlist

    async def add_to_watchlist(self, wallet: str, address: str) -> WatchlistItem:
        existing = await self._store.list_watchlist(wallet)
        if any(item.token_address == address for item in existing):
            raise LimitReachedError("This token is already on your watchlist.")
        if len(existing) >= self._settings.watchlist_max_items:
            raise LimitReachedError(f"Your watchlist is full ({self._settings.watchlist_max_items} tokens).")

        analysis = await self._coingecko.get_solana_token_analysis(address)  # also proves the token exists
        score, level, statuses = snapshot_of(analysis)
        now = datetime.now(UTC)
        item = WatchlistItem(
            token_address=address,
            symbol=analysis.profile.symbol,
            name=analysis.profile.name,
            image_url=analysis.profile.image_url,
            added_at=now,
            last_risk_score=score,
            last_risk_level=level,  # type: ignore[arg-type]
            last_signal_statuses=statuses,
            last_checked_at=now,
        )
        if not await self._store.add_watchlist(wallet, item):
            raise LimitReachedError("This token is already on your watchlist.")
        return item

    async def refresh_watchlist(self, wallet: str) -> RefreshResult:
        """Re-analyzes every watched token and records an alert for each meaningful change."""
        items = await self._store.list_watchlist(wallet)
        semaphore = asyncio.Semaphore(_REFRESH_CONCURRENCY)

        async def check(item: WatchlistItem) -> tuple[str, list[Alert] | None]:
            async with semaphore:
                try:
                    analysis = await self._coingecko.get_solana_token_analysis(item.token_address)
                except AppError as exc:
                    logger.warning("Watchlist check failed (%s)", exc.code)
                    return item.token_address, None
            now = datetime.now(UTC)
            alerts = [
                Alert(id=str(uuid.uuid4()), token_address=item.token_address, symbol=item.symbol,
                      kind=kind, message=message, created_at=now)
                for kind, message in diff_snapshot(item, analysis)
            ]
            score, level, statuses = snapshot_of(analysis)
            await self._store.update_watchlist_snapshot(wallet, item.token_address, score, level, statuses, now)
            return item.token_address, alerts

        results = await asyncio.gather(*(check(item) for item in items))
        failed = [address for address, alerts in results if alerts is None]
        new_alerts = [alert for _, alerts in results if alerts for alert in alerts]
        await self._store.add_alerts(wallet, new_alerts)
        return RefreshResult(checked=len(items) - len(failed), alerts_created=len(new_alerts), failed=failed)

    # ------------------------------------------------------------------ reports

    async def save_report(self, wallet: str, analysis: TokenAnalysis, report: InvestigationReport) -> str:
        report_id = str(uuid.uuid4())
        index = analysis.risk_index
        summary = ReportSummary(
            id=report_id,
            token_address=analysis.profile.address,
            symbol=analysis.profile.symbol,
            name=analysis.profile.name,
            risk_score=index.score if index else None,
            risk_level=index.level if index else None,
            agent_status=report.agent_status,
            created_at=datetime.now(UTC),
        )
        await self._store.add_report(wallet, ReportRecord(summary=summary, analysis=analysis, report=report))
        return report_id

    async def get_report(self, wallet: str, report_id: str) -> ReportRecord:
        record = await self._store.get_report(wallet, report_id)
        if record is None:
            raise NotFoundError("Report not found.")
        return record

    async def delete_report(self, wallet: str, report_id: str) -> None:
        if not await self._store.delete_report(wallet, report_id):
            raise NotFoundError("Report not found.")
