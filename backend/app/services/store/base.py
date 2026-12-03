from datetime import datetime
from typing import Protocol

from app.schemas.account import Alert, ReportRecord, ReportSummary, WatchlistItem


class Store(Protocol):
    """Persistence port. EVERY method is scoped by `wallet`: callers pass the authenticated wallet only,
    never a client-supplied one, so one user can never read or change another user's data."""

    kind: str

    async def list_watchlist(self, wallet: str) -> list[WatchlistItem]: ...

    async def add_watchlist(self, wallet: str, item: WatchlistItem) -> bool:
        """False if the token was already on the list."""
        ...

    async def remove_watchlist(self, wallet: str, token_address: str) -> bool: ...

    async def update_watchlist_snapshot(
        self,
        wallet: str,
        token_address: str,
        score: int | None,
        level: str | None,
        statuses: dict[str, str],
        checked_at: datetime,
    ) -> None: ...

    async def add_alerts(self, wallet: str, alerts: list[Alert]) -> None: ...

    async def list_alerts(self, wallet: str, limit: int = 50) -> list[Alert]: ...

    async def mark_alerts_read(self, wallet: str) -> None: ...

    async def add_report(self, wallet: str, record: ReportRecord) -> None: ...

    async def list_reports(self, wallet: str, limit: int = 50) -> list[ReportSummary]: ...

    async def get_report(self, wallet: str, report_id: str) -> ReportRecord | None: ...

    async def delete_report(self, wallet: str, report_id: str) -> bool: ...
