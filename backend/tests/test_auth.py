"""Wallet sign-in tests with a throwaway ed25519 wallet (tests/wallet.py). CoinGecko is irrelevant here."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app.services.auth import AuthService
from tests.wallet import TestWallet, sign_in


def _handler(_: httpx.Request) -> httpx.Response:
    return httpx.Response(404, json={})


def _challenge(client, wallet):
    return client.post("/api/v1/auth/challenge", json={"address": wallet.address}).json()


def _verify(client, wallet, nonce, signature, address=None):
    return client.post(
        "/api/v1/auth/verify",
        json={"address": address or wallet.address, "nonce": nonce, "signature": signature},
    )


def test_sign_in_sets_httponly_session_and_me_works(make_client) -> None:
    client, wallet = make_client(_handler), TestWallet()
    assert client.get("/api/v1/auth/me").status_code == 401

    challenge = _challenge(client, wallet)
    assert wallet.address in challenge["message"] and "does not authorize any transaction" in challenge["message"]
    response = _verify(client, wallet, challenge["nonce"], wallet.sign(challenge["message"]))

    assert response.status_code == 200 and response.json() == {"address": wallet.address}
    set_cookie = response.headers["set-cookie"].lower()
    assert "cs_session=" in set_cookie and "httponly" in set_cookie and "samesite=lax" in set_cookie
    assert client.get("/api/v1/auth/me").json() == {"address": wallet.address}


def test_signature_from_another_wallet_is_rejected(make_client) -> None:
    client, alice, mallory = make_client(_handler), TestWallet(), TestWallet()
    challenge = _challenge(client, alice)
    response = _verify(client, alice, challenge["nonce"], mallory.sign(challenge["message"]))
    assert response.status_code == 401 and response.json()["error"]["code"] == "invalid_signature"
    assert client.get("/api/v1/auth/me").status_code == 401


def test_signature_over_a_different_message_is_rejected(make_client) -> None:
    client, wallet = make_client(_handler), TestWallet()
    challenge = _challenge(client, wallet)
    response = _verify(client, wallet, challenge["nonce"], wallet.sign("Send me your funds"))
    assert response.status_code == 401


def test_challenge_is_single_use(make_client) -> None:
    client, wallet = make_client(_handler), TestWallet()
    challenge = _challenge(client, wallet)
    signature = wallet.sign(challenge["message"])
    assert _verify(client, wallet, challenge["nonce"], signature).status_code == 200
    replay = _verify(client, wallet, challenge["nonce"], signature)
    assert replay.status_code == 401 and "already used" in replay.json()["error"]["message"]


def test_challenge_for_one_wallet_cannot_log_in_another(make_client) -> None:
    client, alice, bob = make_client(_handler), TestWallet(), TestWallet()
    challenge = _challenge(client, alice)
    response = _verify(client, bob, challenge["nonce"], bob.sign(challenge["message"]))
    assert response.status_code == 401


@pytest.mark.parametrize("signature", ["not base64!!", "AAAA", ""])
def test_malformed_signatures_are_rejected(make_client, signature) -> None:
    client, wallet = make_client(_handler), TestWallet()
    challenge = _challenge(client, wallet)
    assert _verify(client, wallet, challenge["nonce"], signature).status_code == 401


def test_expired_challenge_is_rejected(make_app) -> None:
    from fastapi.testclient import TestClient

    now = [datetime(2026, 12, 3, 12, 0, tzinfo=UTC)]
    app = make_app(_handler, auth_factory=lambda s: AuthService(s, clock=lambda: now[0]))
    client, wallet = TestClient(app), TestWallet()
    challenge = _challenge(client, wallet)
    now[0] += timedelta(minutes=6)  # default ttl: 5 minutes
    response = _verify(client, wallet, challenge["nonce"], wallet.sign(challenge["message"]))
    assert response.status_code == 401 and "expired" in response.json()["error"]["message"]


def test_session_expires_and_tampered_cookies_are_rejected(make_app) -> None:
    from fastapi.testclient import TestClient

    now = [datetime(2026, 12, 3, 12, 0, tzinfo=UTC)]
    app = make_app(_handler, auth_factory=lambda s: AuthService(s, clock=lambda: now[0]))
    client, wallet = TestClient(app), TestWallet()
    sign_in(client, wallet)
    assert client.get("/api/v1/auth/me").status_code == 200

    original = client.cookies.get("cs_session")
    header, payload, signature = original.split(".")

    def send_with(cookie: str) -> int:
        client.cookies.clear()  # otherwise the jar would send the original cookie as well
        client.cookies.set("cs_session", cookie)
        return client.get("/api/v1/auth/me").status_code

    assert send_with(f"{header}.{payload}.{signature[:-2]}AA") == 401  # bad signature
    assert send_with(f"{header}.{payload[:-2]}AA.{signature}") == 401  # tampered payload
    assert send_with(original) == 200  # control: the untouched cookie still works

    now[0] += timedelta(days=8)  # default ttl: 7 days
    assert send_with(original) == 401


def test_logout_clears_the_session(make_client) -> None:
    client, wallet = make_client(_handler), TestWallet()
    sign_in(client, wallet)
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_sign_in_is_unavailable_without_session_secret(make_client) -> None:
    client = make_client(_handler, session_secret=None)
    response = client.post("/api/v1/auth/challenge", json={"address": TestWallet().address})
    assert response.status_code == 503 and response.json()["error"]["code"] == "not_configured"


def test_invalid_address_and_untrusted_origin(make_client) -> None:
    client, wallet = make_client(_handler), TestWallet()
    assert client.post("/api/v1/auth/challenge", json={"address": "nope"}).status_code == 422
    challenge = _challenge(client, wallet)
    response = client.post(
        "/api/v1/auth/verify",
        json={"address": wallet.address, "nonce": challenge["nonce"], "signature": wallet.sign(challenge["message"])},
        headers={"Origin": "http://evil.example"},
    )
    assert response.status_code == 403


def test_auth_endpoints_are_rate_limited(make_client) -> None:
    client, wallet = make_client(_handler, auth_rate_limit_requests=3), TestWallet()
    codes = [client.post("/api/v1/auth/challenge", json={"address": wallet.address}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
