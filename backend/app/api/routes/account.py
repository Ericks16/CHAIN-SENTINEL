import uuid

from fastapi import APIRouter, Depends

from app.api.deps import current_wallet, get_account, get_store, require_trusted_origin
from app.core.errors import NotFoundError
from app.core.rate_limit import investigate_rate_limit
from app.core.solana import validate_solana_address
from app.schemas.account import (
    AddWatchlistRequest,
    AlertsSummary,
    RefreshResult,
    ReportRecord,
    ReportSummary,
    WatchlistItem,
)
from app.services.account import AccountService
from app.services.store import Store

router = APIRouter(tags=["account"])


def _report_uuid(report_id: str) -> str:
    try:
        return str(uuid.UUID(report_id))
    except ValueError as exc:
        raise NotFoundError("Report not found.") from exc


# ---------------------------------------------------------------------- watchlist


@router.get("/watchlist", response_model=list[WatchlistItem])
async def list_watchlist(wallet: str = Depends(current_wallet), store: Store = Depends(get_store)) -> list[WatchlistItem]:
    return await store.list_watchlist(wallet)


@router.post("/watchlist", response_model=WatchlistItem, status_code=201, dependencies=[Depends(require_trusted_origin)])
async def add_to_watchlist(
    body: AddWatchlistRequest, wallet: str = Depends(current_wallet), account: AccountService = Depends(get_account)
) -> WatchlistItem:
    return await account.add_to_watchlist(wallet, validate_solana_address(body.address))


@router.delete("/watchlist/{address}", status_code=204, dependencies=[Depends(require_trusted_origin)])
async def remove_from_watchlist(
    address: str, wallet: str = Depends(current_wallet), store: Store = Depends(get_store)
) -> None:
    if not await store.remove_watchlist(wallet, validate_solana_address(address)):
        raise NotFoundError("Token is not on your watchlist.")


@router.post(
    "/watchlist/refresh",
    response_model=RefreshResult,
    dependencies=[Depends(require_trusted_origin), Depends(investigate_rate_limit)],
)
async def refresh_watchlist(
    wallet: str = Depends(current_wallet), account: AccountService = Depends(get_account)
) -> RefreshResult:
    """Re-checks every watched token now and records alerts for meaningful changes (no background worker)."""
    return await account.refresh_watchlist(wallet)


# ---------------------------------------------------------------------- alerts


@router.get("/alerts", response_model=AlertsSummary)
async def list_alerts(wallet: str = Depends(current_wallet), store: Store = Depends(get_store)) -> AlertsSummary:
    alerts = await store.list_alerts(wallet)
    return AlertsSummary(alerts=alerts, unread=sum(1 for alert in alerts if not alert.read))


@router.post("/alerts/read", status_code=204, dependencies=[Depends(require_trusted_origin)])
async def mark_alerts_read(wallet: str = Depends(current_wallet), store: Store = Depends(get_store)) -> None:
    await store.mark_alerts_read(wallet)


# ---------------------------------------------------------------------- reports


@router.get("/reports", response_model=list[ReportSummary])
async def list_reports(wallet: str = Depends(current_wallet), store: Store = Depends(get_store)) -> list[ReportSummary]:
    return await store.list_reports(wallet)


@router.get("/reports/{report_id}", response_model=ReportRecord)
async def get_report(
    report_id: str, wallet: str = Depends(current_wallet), account: AccountService = Depends(get_account)
) -> ReportRecord:
    return await account.get_report(wallet, _report_uuid(report_id))


@router.delete("/reports/{report_id}", status_code=204, dependencies=[Depends(require_trusted_origin)])
async def delete_report(
    report_id: str, wallet: str = Depends(current_wallet), account: AccountService = Depends(get_account)
) -> None:
    await account.delete_report(wallet, _report_uuid(report_id))
