"""Supabase store through PostgREST (plain HTTPX: no extra SDK dependency).

The backend is the only database client and uses the service-role key, which BYPASSES row-level security.
Authorization therefore lives here: every query filters on `wallet_address = <authenticated wallet>`.
The tables have RLS enabled with no policies, so the public anon key can read nothing
(see supabase/migrations/0001_init.sql).
"""

import logging
from datetime import datetime
from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import StorageError
from app.schemas.account import Alert, ReportRecord, ReportSummary, WatchlistItem

logger = logging.getLogger("chainsentinel.store")

_SUMMARY_COLUMNS = "id,token_address,symbol,name,risk_score,risk_level,agent_status,created_at"


class SupabaseStore:
    kind = "supabase"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        assert settings.supabase_url and settings.supabase_service_role_key
        key = settings.supabase_service_role_key.get_secret_value()
        self._client = client or httpx.AsyncClient(
            base_url=f"{settings.supabase_url.rstrip('/')}/rest/v1",
            headers=self.auth_headers(key),
            timeout=10.0,
        )

    @staticmethod
    def auth_headers(key: str) -> dict[str, str]:
        """Legacy `service_role` keys are JWTs and also go in `Authorization`. The newer `sb_secret_...` keys
        are opaque: they must only be sent as `apikey` (the gateway rejects them as a Bearer token)."""
        headers = {"apikey": key}
        if key.startswith("eyJ"):
            headers["Authorization"] = f"Bearer {key}"
        return headers

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _request(
        self, method: str, table: str, *, params: dict[str, str] | None = None,
        json: Any = None, prefer: str | None = None,
    ) -> list[dict[str, Any]]:
        headers = {"Prefer": prefer} if prefer else None
        try:
            response = await self._client.request(method, f"/{table}", params=params, json=json, headers=headers)
        except httpx.HTTPError as exc:
            logger.warning("Supabase transport error (%s)", type(exc).__name__)
            raise StorageError("The database is unreachable.") from exc
        if response.status_code >= 400:
            logger.warning("Supabase %s %s -> HTTP %s", method, table, response.status_code)
            raise StorageError("The database request failed.")
        if not response.content:
            return []
        body = response.json()
        return body if isinstance(body, list) else []

    # ------------------------------------------------------------------ watchlist

    async def list_watchlist(self, wallet: str) -> list[WatchlistItem]:
        rows = await self._request(
            "GET", "watchlist", params={"wallet_address": f"eq.{wallet}", "order": "added_at.desc"}
        )
        return [WatchlistItem.model_validate(row) for row in rows]

    async def add_watchlist(self, wallet: str, item: WatchlistItem) -> bool:
        row = {"wallet_address": wallet, **item.model_dump(mode="json")}
        created = await self._request(
            "POST", "watchlist", params={"on_conflict": "wallet_address,token_address"}, json=row,
            prefer="resolution=ignore-duplicates,return=representation",
        )
        return len(created) == 1  # empty when the row already existed

    async def remove_watchlist(self, wallet: str, token_address: str) -> bool:
        deleted = await self._request(
            "DELETE", "watchlist", params={"wallet_address": f"eq.{wallet}", "token_address": f"eq.{token_address}"},
            prefer="return=representation",
        )
        return len(deleted) > 0

    async def update_watchlist_snapshot(
        self, wallet: str, token_address: str, score: int | None, level: str | None,
        statuses: dict[str, str], checked_at: datetime,
    ) -> None:
        await self._request(
            "PATCH", "watchlist",
            params={"wallet_address": f"eq.{wallet}", "token_address": f"eq.{token_address}"},
            json={"last_risk_score": score, "last_risk_level": level, "last_signal_statuses": statuses,
                  "last_checked_at": checked_at.isoformat()},
        )

    # ------------------------------------------------------------------ alerts

    async def add_alerts(self, wallet: str, alerts: list[Alert]) -> None:
        if alerts:
            await self._request(
                "POST", "alerts", json=[{"wallet_address": wallet, **a.model_dump(mode="json")} for a in alerts]
            )

    async def list_alerts(self, wallet: str, limit: int = 50) -> list[Alert]:
        rows = await self._request(
            "GET", "alerts", params={"wallet_address": f"eq.{wallet}", "order": "created_at.desc", "limit": str(limit)}
        )
        return [Alert.model_validate(row) for row in rows]

    async def mark_alerts_read(self, wallet: str) -> None:
        await self._request(
            "PATCH", "alerts", params={"wallet_address": f"eq.{wallet}", "read": "eq.false"}, json={"read": True}
        )

    # ------------------------------------------------------------------ reports

    async def add_report(self, wallet: str, record: ReportRecord) -> None:
        await self._request(
            "POST", "reports",
            json={"wallet_address": wallet, **record.summary.model_dump(mode="json"),
                  "analysis": record.analysis.model_dump(mode="json"), "report": record.report.model_dump(mode="json")},
        )

    async def list_reports(self, wallet: str, limit: int = 50) -> list[ReportSummary]:
        rows = await self._request(
            "GET", "reports",
            params={"select": _SUMMARY_COLUMNS, "wallet_address": f"eq.{wallet}", "order": "created_at.desc",
                    "limit": str(limit)},
        )
        return [ReportSummary.model_validate(row) for row in rows]

    async def get_report(self, wallet: str, report_id: str) -> ReportRecord | None:
        rows = await self._request(
            "GET", "reports", params={"wallet_address": f"eq.{wallet}", "id": f"eq.{report_id}", "limit": "1"}
        )
        if not rows:
            return None
        row = rows[0]
        summary = {k: row[k] for k in _SUMMARY_COLUMNS.split(",")}
        return ReportRecord.model_validate({"summary": summary, "analysis": row["analysis"], "report": row["report"]})

    async def delete_report(self, wallet: str, report_id: str) -> bool:
        deleted = await self._request(
            "DELETE", "reports", params={"wallet_address": f"eq.{wallet}", "id": f"eq.{report_id}"},
            prefer="return=representation",
        )
        return len(deleted) > 0
