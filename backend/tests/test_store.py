"""Store tests: real SQLite (in memory) and the Supabase store against a MOCKED PostgREST (httpx.MockTransport)."""

import json
import uuid
from datetime import UTC, datetime

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.core.errors import StorageError
from app.schemas.account import Alert, ReportRecord, ReportSummary, WatchlistItem
from app.schemas.investigation import InvestigationReport
from app.services.normalizers import normalize_token_analysis
from app.services.store import SqliteStore, SupabaseStore, build_store
from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_TOKEN_PAYLOAD

ALICE, BOB = "AliceWallet11111111111111111111111111111111", "BobWallet1111111111111111111111111111111111"
NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


def _item(token: str = MOCK_ADDRESS) -> WatchlistItem:
    return WatchlistItem(token_address=token, symbol="WOJAK", name="Wojak", added_at=NOW, last_risk_score=10,
                         last_risk_level="low", last_signal_statuses={"mint_authority": "ok"}, last_checked_at=NOW)


def _alert(message: str = "m") -> Alert:
    return Alert(id=str(uuid.uuid4()), token_address=MOCK_ADDRESS, symbol="WOJAK", kind="signal_changed",
                 message=message, created_at=NOW)


def _record() -> ReportRecord:
    analysis = normalize_token_analysis(MOCK_ADDRESS, MOCK_TOKEN_PAYLOAD, MOCK_INFO_PAYLOAD)
    report = InvestigationReport(
        address=MOCK_ADDRESS, agent_status="not_configured", summary="s", summary_source="deterministic",
        findings=[], rejected_findings=[], risk_index=analysis.risk_index, model=None, generated_at=NOW,
    )
    summary = ReportSummary(id=str(uuid.uuid4()), token_address=MOCK_ADDRESS, symbol="WOJAK", name="Wojak",
                            risk_score=analysis.risk_index.score, risk_level=analysis.risk_index.level,
                            agent_status="not_configured", created_at=NOW)
    return ReportRecord(summary=summary, analysis=analysis, report=report)


# ------------------------------------------------------------------------------ SQLite


async def test_sqlite_watchlist_lifecycle_and_isolation() -> None:
    store = SqliteStore(":memory:")
    assert await store.add_watchlist(ALICE, _item()) is True
    assert await store.add_watchlist(ALICE, _item()) is False  # duplicate
    assert await store.add_watchlist(BOB, _item()) is True  # same token, other user

    assert [i.token_address for i in await store.list_watchlist(ALICE)] == [MOCK_ADDRESS]
    await store.update_watchlist_snapshot(ALICE, MOCK_ADDRESS, 55, "elevated", {"mint_authority": "risk"}, NOW)
    alice_item = (await store.list_watchlist(ALICE))[0]
    assert alice_item.last_risk_score == 55 and alice_item.last_signal_statuses == {"mint_authority": "risk"}
    assert (await store.list_watchlist(BOB))[0].last_risk_score == 10  # untouched

    assert await store.remove_watchlist(BOB, MOCK_ADDRESS) is True
    assert await store.remove_watchlist(BOB, MOCK_ADDRESS) is False
    assert len(await store.list_watchlist(ALICE)) == 1  # Bob's delete did not touch Alice


async def test_sqlite_alerts_are_per_wallet_and_can_be_marked_read() -> None:
    store = SqliteStore(":memory:")
    await store.add_alerts(ALICE, [_alert("a1"), _alert("a2")])
    await store.add_alerts(BOB, [_alert("b1")])

    assert {a.message for a in await store.list_alerts(ALICE)} == {"a1", "a2"}
    await store.mark_alerts_read(ALICE)
    assert all(a.read for a in await store.list_alerts(ALICE))
    assert not any(a.read for a in await store.list_alerts(BOB))


async def test_sqlite_reports_roundtrip_and_isolation() -> None:
    store = SqliteStore(":memory:")
    record = _record()
    await store.add_report(ALICE, record)

    assert [s.id for s in await store.list_reports(ALICE)] == [record.summary.id]
    assert await store.list_reports(BOB) == []
    assert await store.get_report(BOB, record.summary.id) is None  # cannot read another user's report
    assert await store.delete_report(BOB, record.summary.id) is False

    loaded = await store.get_report(ALICE, record.summary.id)
    assert loaded is not None
    assert loaded.analysis.profile.symbol == "WOJAK" and loaded.analysis.risk_index == record.analysis.risk_index
    assert loaded.report.summary == "s"
    assert await store.delete_report(ALICE, record.summary.id) is True


# ------------------------------------------------------------------------------ Supabase (mocked PostgREST)


def _supabase(handler) -> tuple[SupabaseStore, list[httpx.Request]]:
    calls: list[httpx.Request] = []

    def recording(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    settings = Settings(_env_file=None, supabase_url="https://proj.supabase.co",
                        supabase_service_role_key=SecretStr("service-role-secret"))
    client = httpx.AsyncClient(base_url="https://proj.supabase.co/rest/v1", transport=httpx.MockTransport(recording),
                               headers={"apikey": "service-role-secret", "Authorization": "Bearer service-role-secret"})
    return SupabaseStore(settings, client=client), calls


async def test_supabase_every_query_is_filtered_by_wallet() -> None:
    record = _record()
    rows = {
        "/rest/v1/watchlist": {**_item().model_dump(mode="json"), "wallet_address": ALICE},
        "/rest/v1/alerts": {**_alert().model_dump(mode="json"), "wallet_address": ALICE},
        "/rest/v1/reports": {**record.summary.model_dump(mode="json"), "wallet_address": ALICE,
                             "analysis": record.analysis.model_dump(mode="json"),
                             "report": record.report.model_dump(mode="json")},
    }
    store, calls = _supabase(lambda r: httpx.Response(200, json=[rows[r.url.path]]))

    await store.list_watchlist(ALICE)
    await store.add_watchlist(ALICE, _item())
    await store.remove_watchlist(ALICE, MOCK_ADDRESS)
    await store.update_watchlist_snapshot(ALICE, MOCK_ADDRESS, 1, "low", {}, NOW)
    await store.list_alerts(ALICE)
    await store.mark_alerts_read(ALICE)
    await store.list_reports(ALICE)
    await store.get_report(ALICE, record.summary.id)
    await store.delete_report(ALICE, record.summary.id)

    for call in calls:
        if call.method in ("GET", "DELETE", "PATCH"):
            assert call.url.params["wallet_address"] == f"eq.{ALICE}", f"{call.method} {call.url} is not wallet-scoped"
    posts = [json.loads(c.content) for c in calls if c.method == "POST"]
    assert posts and all(p["wallet_address"] == ALICE for p in posts)
    assert all(c.headers["apikey"] == "service-role-secret" for c in calls)


async def test_supabase_duplicate_insert_returns_false_and_new_returns_true() -> None:
    store, calls = _supabase(lambda r: httpx.Response(201, json=[]))  # ignore-duplicates -> empty body
    assert await store.add_watchlist(ALICE, _item()) is False
    assert "ignore-duplicates" in calls[0].headers["prefer"]
    assert calls[0].url.params["on_conflict"] == "wallet_address,token_address"

    store, _ = _supabase(lambda r: httpx.Response(201, json=[{"token_address": MOCK_ADDRESS}]))
    assert await store.add_watchlist(ALICE, _item()) is True


async def test_supabase_get_report_parses_jsonb_and_returns_none_when_absent() -> None:
    record = _record()
    row = {**record.summary.model_dump(mode="json"), "wallet_address": ALICE,
           "analysis": record.analysis.model_dump(mode="json"), "report": record.report.model_dump(mode="json")}
    store, _ = _supabase(lambda r: httpx.Response(200, json=[row]))
    loaded = await store.get_report(ALICE, record.summary.id)
    assert loaded is not None and loaded.analysis.profile.symbol == "WOJAK"

    store, _ = _supabase(lambda r: httpx.Response(200, json=[]))
    assert await store.get_report(ALICE, record.summary.id) is None


async def test_supabase_errors_become_generic_storage_errors_without_leaking_secrets() -> None:
    store, _ = _supabase(lambda r: httpx.Response(401, json={"message": "Invalid API key service-role-secret"}))
    with pytest.raises(StorageError) as excinfo:
        await store.list_watchlist(ALICE)
    assert "service-role-secret" not in excinfo.value.message

    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("cannot reach proj.supabase.co")

    store, _ = _supabase(boom)
    with pytest.raises(StorageError):
        await store.list_alerts(ALICE)


def test_auth_headers_match_the_key_format() -> None:
    legacy_jwt = "eyJhbGciOiJIUzI1NiJ9.payload.signature"
    assert SupabaseStore.auth_headers(legacy_jwt) == {"apikey": legacy_jwt, "Authorization": f"Bearer {legacy_jwt}"}
    # New-style opaque secret keys must not be sent as a Bearer token.
    assert SupabaseStore.auth_headers("sb_secret_abc123") == {"apikey": "sb_secret_abc123"}


def test_build_store_picks_supabase_only_when_fully_configured(tmp_path) -> None:
    sqlite_only = Settings(_env_file=None, sqlite_path=str(tmp_path / "x.db"))
    assert build_store(sqlite_only).kind == "sqlite"
    half = Settings(_env_file=None, sqlite_path=str(tmp_path / "y.db"), supabase_url="https://p.supabase.co")
    assert build_store(half).kind == "sqlite"  # URL without key is not enough
    full = Settings(_env_file=None, supabase_url="https://p.supabase.co", supabase_service_role_key=SecretStr("k"))
    assert build_store(full).kind == "supabase"
