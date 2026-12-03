"""Watchlist / alerts / reports API. CoinGecko is MOCKED; wallets are throwaway ed25519 keys."""

import copy
import uuid
from datetime import UTC, datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from app.schemas.account import WatchlistItem
from app.services.account import diff_snapshot
from app.services.normalizers import normalize_token_analysis
from tests.conftest import MOCK_ADDRESS, MOCK_INFO_PAYLOAD, MOCK_TOKEN_PAYLOAD
from tests.wallet import TestWallet, sign_in

TRUSTED = {"Origin": "http://localhost:3000"}
OVERRIDES = {"coingecko_cache_ttl_seconds": 0, "investigate_rate_limit_requests": 50, "auth_rate_limit_requests": 50}


class MockCoinGecko:
    """Mutable mock so tests can change what 'CoinGecko' returns between checks."""

    def __init__(self) -> None:
        self.info = copy.deepcopy(MOCK_INFO_PAYLOAD)
        self.failing: set[str] = set()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if any(address in path for address in self.failing):
            return httpx.Response(500, json={})
        if path.endswith("/info"):
            return httpx.Response(200, json=self.info)
        if "/tokens/" in path:
            return httpx.Response(200, json=MOCK_TOKEN_PAYLOAD)
        return httpx.Response(404, json={})

    def set_flag(self, name: str, value: str) -> None:
        self.info["data"]["attributes"][name] = value


def _signed_in(app, wallet: TestWallet | None = None) -> tuple[TestClient, TestWallet]:
    client, wallet = TestClient(app), wallet or TestWallet()
    sign_in(client, wallet)
    return client, wallet


@pytest.fixture
def cg() -> MockCoinGecko:
    return MockCoinGecko()


@pytest.fixture
def app(make_app, cg):
    return make_app(cg, **OVERRIDES)


def _add(client: TestClient, address: str):
    return client.post("/api/v1/watchlist", json={"address": address}, headers=TRUSTED)


# ---------------------------------------------------------------------- authentication gate


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/watchlist"), ("POST", "/watchlist"), ("DELETE", "/watchlist/x"), ("POST", "/watchlist/refresh"),
     ("GET", "/alerts"), ("POST", "/alerts/read"), ("GET", "/reports"), ("GET", f"/reports/{uuid.uuid4()}"),
     ("DELETE", f"/reports/{uuid.uuid4()}")],
)
def test_account_endpoints_require_sign_in(app, method, path) -> None:
    response = TestClient(app).request(method, f"/api/v1{path}", json={"address": MOCK_ADDRESS} if method == "POST" else None)
    assert response.status_code == 401 and response.json()["error"]["code"] == "unauthorized"


# ---------------------------------------------------------------------- watchlist


def test_watchlist_add_list_duplicate_remove(app) -> None:
    client, _ = _signed_in(app)
    token = TestWallet().address

    created = _add(client, token)
    assert created.status_code == 201
    body = created.json()
    assert body["token_address"] == token and body["last_risk_score"] is not None
    assert body["last_signal_statuses"]["mint_authority"] == "ok"

    assert [i["token_address"] for i in client.get("/api/v1/watchlist").json()] == [token]
    assert _add(client, token).status_code == 409
    assert client.delete(f"/api/v1/watchlist/{token}", headers=TRUSTED).status_code == 204
    assert client.delete(f"/api/v1/watchlist/{token}", headers=TRUSTED).status_code == 404
    assert client.get("/api/v1/watchlist").json() == []


def test_watchlist_is_capped(app) -> None:
    client, _ = _signed_in(app)  # test settings: 3 tokens max
    assert [_add(client, TestWallet().address).status_code for _ in range(3)] == [201, 201, 201]
    full = _add(client, TestWallet().address)
    assert full.status_code == 409 and "full" in full.json()["error"]["message"]


def test_unknown_token_or_invalid_address_is_not_stored(make_app) -> None:
    app = make_app(lambda r: httpx.Response(404, json={}), **OVERRIDES)
    client, _ = _signed_in(app)
    assert _add(client, TestWallet().address).status_code == 404
    assert _add(client, "not-an-address").status_code == 422
    assert client.get("/api/v1/watchlist").json() == []


def test_users_cannot_see_or_delete_each_others_data(app) -> None:
    alice, _ = _signed_in(app)
    bob, _ = _signed_in(app)
    token = TestWallet().address
    assert _add(alice, token).status_code == 201

    assert bob.get("/api/v1/watchlist").json() == []
    assert bob.delete(f"/api/v1/watchlist/{token}", headers=TRUSTED).status_code == 404
    assert len(alice.get("/api/v1/watchlist").json()) == 1


def test_state_changing_requests_reject_untrusted_origins(app) -> None:
    client, _ = _signed_in(app)
    evil = {"Origin": "http://evil.example"}
    assert client.post("/api/v1/watchlist", json={"address": TestWallet().address}, headers=evil).status_code == 403
    assert client.post("/api/v1/watchlist/refresh", headers=evil).status_code == 403
    assert client.post("/api/v1/alerts/read", headers=evil).status_code == 403
    assert client.post("/api/v1/investigations/solana/" + MOCK_ADDRESS, headers=evil).status_code == 403


# ---------------------------------------------------------------------- refresh + alerts


def test_refresh_creates_alerts_only_for_real_changes(app, cg) -> None:
    client, _ = _signed_in(app)
    token = TestWallet().address
    assert _add(client, token).status_code == 201

    unchanged = client.post("/api/v1/watchlist/refresh", headers=TRUSTED).json()
    assert unchanged == {"checked": 1, "alerts_created": 0, "failed": []}

    cg.set_flag("mint_authority", "yes")  # the token's mint authority was re-enabled
    changed = client.post("/api/v1/watchlist/refresh", headers=TRUSTED).json()
    assert changed["checked"] == 1 and changed["alerts_created"] >= 1

    alerts = client.get("/api/v1/alerts").json()
    assert alerts["unread"] == changed["alerts_created"]
    messages = [a["message"] for a in alerts["alerts"]]
    assert any("Mint authority: ok → risk" in m for m in messages)
    assert all(a["token_address"] == token for a in alerts["alerts"])

    # The snapshot moved forward, so checking again reports nothing new.
    assert client.post("/api/v1/watchlist/refresh", headers=TRUSTED).json()["alerts_created"] == 0

    assert client.post("/api/v1/alerts/read", headers=TRUSTED).status_code == 204
    assert client.get("/api/v1/alerts").json()["unread"] == 0


def test_refresh_reports_tokens_that_could_not_be_checked(app, cg) -> None:
    client, _ = _signed_in(app)
    good, bad = TestWallet().address, TestWallet().address
    assert _add(client, good).status_code == 201 and _add(client, bad).status_code == 201

    cg.failing.add(bad)
    result = client.post("/api/v1/watchlist/refresh", headers=TRUSTED).json()
    assert result["checked"] == 1 and result["failed"] == [bad]


def _item(**overrides) -> WatchlistItem:
    base = {"token_address": MOCK_ADDRESS, "added_at": datetime(2026, 1, 1, tzinfo=UTC), "last_risk_score": 10,
            "last_risk_level": "low", "last_signal_statuses": {"mint_authority": "ok", "honeypot": "unknown"}}
    return WatchlistItem(**{**base, **overrides})


def test_diff_ignores_transitions_involving_unknown_and_unchanged_state() -> None:
    analysis = normalize_token_analysis(MOCK_ADDRESS, MOCK_TOKEN_PAYLOAD, MOCK_INFO_PAYLOAD)
    statuses = {s.id: s.status for s in analysis.signals}
    previous = _item(last_risk_score=analysis.risk_index.score, last_risk_level=analysis.risk_index.level,
                     last_signal_statuses={**statuses, "honeypot": "ok"})  # was 'ok', now 'unknown'
    assert diff_snapshot(previous, analysis) == []  # unknown<->known is data availability, not a change


def test_diff_reports_level_and_signal_changes() -> None:
    analysis = normalize_token_analysis(MOCK_ADDRESS, MOCK_TOKEN_PAYLOAD, MOCK_INFO_PAYLOAD)
    previous = _item(last_risk_score=80, last_risk_level="high", last_signal_statuses={"mint_authority": "risk"})
    changes = dict((kind, msg) for kind, msg in diff_snapshot(previous, analysis))
    assert "high to" in changes["risk_level_changed"] and "80 →" in changes["risk_level_changed"]
    assert changes["signal_changed"] == "Mint authority: risk → ok."


# ---------------------------------------------------------------------- reports


def test_signed_in_investigation_is_saved_and_retrievable(app) -> None:
    client, _ = _signed_in(app)
    run = client.post(f"/api/v1/investigations/solana/{MOCK_ADDRESS}", headers=TRUSTED)
    assert run.status_code == 200
    report_id = run.json()["saved_report_id"]
    assert report_id

    listed = client.get("/api/v1/reports").json()
    assert [r["id"] for r in listed] == [report_id] and listed[0]["risk_score"] is not None

    full = client.get(f"/api/v1/reports/{report_id}").json()
    assert full["analysis"]["profile"]["address"] == MOCK_ADDRESS
    assert full["report"]["agent_status"] == "not_configured" and full["analysis"]["signals"]

    assert client.delete(f"/api/v1/reports/{report_id}", headers=TRUSTED).status_code == 204
    assert client.get(f"/api/v1/reports/{report_id}").status_code == 404


def test_anonymous_investigation_is_not_saved(app) -> None:
    run = TestClient(app).post(f"/api/v1/investigations/solana/{MOCK_ADDRESS}", headers=TRUSTED)
    assert run.status_code == 200 and run.json()["saved_report_id"] is None


def test_reports_are_private_and_ids_are_validated(app) -> None:
    alice, _ = _signed_in(app)
    bob, _ = _signed_in(app)
    report_id = alice.post(f"/api/v1/investigations/solana/{MOCK_ADDRESS}", headers=TRUSTED).json()["saved_report_id"]

    assert bob.get("/api/v1/reports").json() == []
    assert bob.get(f"/api/v1/reports/{report_id}").status_code == 404
    assert bob.delete(f"/api/v1/reports/{report_id}", headers=TRUSTED).status_code == 404
    assert alice.get(f"/api/v1/reports/{report_id}").status_code == 200

    assert alice.get("/api/v1/reports/not-a-uuid").status_code == 404
    assert alice.get("/api/v1/reports/x.or.1=1").status_code == 404
