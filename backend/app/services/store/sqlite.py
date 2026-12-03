"""SQLite store: zero-setup persistence for local development and tests.

Not for production on ephemeral hosts (the file disappears on redeploy): use Supabase there.
Same schema shape as supabase/migrations/0001_init.sql.
"""

import asyncio
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.errors import StorageError
from app.schemas.account import Alert, ReportRecord, ReportSummary, WatchlistItem

_SCHEMA = """
CREATE TABLE IF NOT EXISTS watchlist (
    wallet_address TEXT NOT NULL,
    token_address TEXT NOT NULL,
    symbol TEXT, name TEXT, image_url TEXT,
    added_at TEXT NOT NULL,
    last_risk_score INTEGER, last_risk_level TEXT,
    last_signal_statuses TEXT NOT NULL DEFAULT '{}',
    last_checked_at TEXT,
    PRIMARY KEY (wallet_address, token_address)
);
CREATE TABLE IF NOT EXISTS alerts (
    id TEXT PRIMARY KEY,
    wallet_address TEXT NOT NULL,
    token_address TEXT NOT NULL,
    symbol TEXT, kind TEXT NOT NULL, message TEXT NOT NULL,
    created_at TEXT NOT NULL,
    read INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS alerts_wallet_idx ON alerts (wallet_address, created_at DESC);
CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    wallet_address TEXT NOT NULL,
    token_address TEXT NOT NULL,
    symbol TEXT, name TEXT, risk_score INTEGER, risk_level TEXT,
    agent_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    analysis TEXT NOT NULL,
    report TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS reports_wallet_idx ON reports (wallet_address, created_at DESC);
"""


class SqliteStore:
    kind = "sqlite"

    def __init__(self, path: str) -> None:
        self._path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._memory = sqlite3.connect(":memory:", check_same_thread=False) if path == ":memory:" else None
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = self._memory or sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        return conn

    async def _run(self, fn):
        def call() -> Any:
            conn = self._connect()
            try:
                with conn:  # commit / rollback
                    return fn(conn)
            except sqlite3.Error as exc:
                raise StorageError("The database request failed.") from exc
            finally:
                if self._memory is None:
                    conn.close()

        return await asyncio.to_thread(call)

    # ------------------------------------------------------------------ watchlist

    async def list_watchlist(self, wallet: str) -> list[WatchlistItem]:
        rows = await self._run(
            lambda c: c.execute(
                "SELECT * FROM watchlist WHERE wallet_address = ? ORDER BY added_at DESC", (wallet,)
            ).fetchall()
        )
        return [
            WatchlistItem(
                token_address=r["token_address"], symbol=r["symbol"], name=r["name"], image_url=r["image_url"],
                added_at=r["added_at"], last_risk_score=r["last_risk_score"], last_risk_level=r["last_risk_level"],
                last_signal_statuses=json.loads(r["last_signal_statuses"]), last_checked_at=r["last_checked_at"],
            )
            for r in rows
        ]

    async def add_watchlist(self, wallet: str, item: WatchlistItem) -> bool:
        def op(c: sqlite3.Connection) -> bool:
            cursor = c.execute(
                "INSERT OR IGNORE INTO watchlist (wallet_address, token_address, symbol, name, image_url, added_at,"
                " last_risk_score, last_risk_level, last_signal_statuses, last_checked_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)",
                (wallet, item.token_address, item.symbol, item.name, item.image_url, item.added_at.isoformat(),
                 item.last_risk_score, item.last_risk_level, json.dumps(item.last_signal_statuses),
                 item.last_checked_at.isoformat() if item.last_checked_at else None),
            )
            return cursor.rowcount == 1

        return await self._run(op)

    async def remove_watchlist(self, wallet: str, token_address: str) -> bool:
        return await self._run(
            lambda c: c.execute(
                "DELETE FROM watchlist WHERE wallet_address = ? AND token_address = ?", (wallet, token_address)
            ).rowcount
            > 0
        )

    async def update_watchlist_snapshot(
        self, wallet: str, token_address: str, score: int | None, level: str | None,
        statuses: dict[str, str], checked_at: datetime,
    ) -> None:
        await self._run(
            lambda c: c.execute(
                "UPDATE watchlist SET last_risk_score = ?, last_risk_level = ?, last_signal_statuses = ?,"
                " last_checked_at = ? WHERE wallet_address = ? AND token_address = ?",
                (score, level, json.dumps(statuses), checked_at.isoformat(), wallet, token_address),
            )
        )

    # ------------------------------------------------------------------ alerts

    async def add_alerts(self, wallet: str, alerts: list[Alert]) -> None:
        if not alerts:
            return
        await self._run(
            lambda c: c.executemany(
                "INSERT INTO alerts (id, wallet_address, token_address, symbol, kind, message, created_at, read)"
                " VALUES (?,?,?,?,?,?,?,?)",
                [(a.id, wallet, a.token_address, a.symbol, a.kind, a.message, a.created_at.isoformat(), int(a.read))
                 for a in alerts],
            )
        )

    async def list_alerts(self, wallet: str, limit: int = 50) -> list[Alert]:
        rows = await self._run(
            lambda c: c.execute(
                "SELECT * FROM alerts WHERE wallet_address = ? ORDER BY created_at DESC LIMIT ?", (wallet, limit)
            ).fetchall()
        )
        return [
            Alert(id=r["id"], token_address=r["token_address"], symbol=r["symbol"], kind=r["kind"],
                  message=r["message"], created_at=r["created_at"], read=bool(r["read"]))
            for r in rows
        ]

    async def mark_alerts_read(self, wallet: str) -> None:
        await self._run(lambda c: c.execute("UPDATE alerts SET read = 1 WHERE wallet_address = ?", (wallet,)))

    # ------------------------------------------------------------------ reports

    async def add_report(self, wallet: str, record: ReportRecord) -> None:
        s = record.summary
        await self._run(
            lambda c: c.execute(
                "INSERT INTO reports (id, wallet_address, token_address, symbol, name, risk_score, risk_level,"
                " agent_status, created_at, analysis, report) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (s.id, wallet, s.token_address, s.symbol, s.name, s.risk_score, s.risk_level, s.agent_status,
                 s.created_at.isoformat(), record.analysis.model_dump_json(), record.report.model_dump_json()),
            )
        )

    @staticmethod
    def _summary(r: sqlite3.Row) -> ReportSummary:
        return ReportSummary(
            id=r["id"], token_address=r["token_address"], symbol=r["symbol"], name=r["name"],
            risk_score=r["risk_score"], risk_level=r["risk_level"], agent_status=r["agent_status"],
            created_at=r["created_at"],
        )

    async def list_reports(self, wallet: str, limit: int = 50) -> list[ReportSummary]:
        rows = await self._run(
            lambda c: c.execute(
                "SELECT id, token_address, symbol, name, risk_score, risk_level, agent_status, created_at"
                " FROM reports WHERE wallet_address = ? ORDER BY created_at DESC LIMIT ?", (wallet, limit)
            ).fetchall()
        )
        return [self._summary(r) for r in rows]

    async def get_report(self, wallet: str, report_id: str) -> ReportRecord | None:
        row = await self._run(
            lambda c: c.execute(
                "SELECT * FROM reports WHERE wallet_address = ? AND id = ?", (wallet, report_id)
            ).fetchone()
        )
        if row is None:
            return None
        return ReportRecord.model_validate(
            {"summary": self._summary(row).model_dump(), "analysis": json.loads(row["analysis"]),
             "report": json.loads(row["report"])}
        )

    async def delete_report(self, wallet: str, report_id: str) -> bool:
        return await self._run(
            lambda c: c.execute(
                "DELETE FROM reports WHERE wallet_address = ? AND id = ?", (wallet, report_id)
            ).rowcount
            > 0
        )
