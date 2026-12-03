"""TEST HELPER: a throwaway Solana-style wallet that really signs with ed25519 (no funds, no network)."""

import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _b58encode(data: bytes) -> str:
    number = int.from_bytes(data, "big")
    out = ""
    while number:
        number, remainder = divmod(number, 58)
        out = _ALPHABET[remainder] + out
    return "1" * (len(data) - len(data.lstrip(b"\x00"))) + out


class TestWallet:
    __test__ = False  # not a pytest class

    def __init__(self) -> None:
        self._key = Ed25519PrivateKey.generate()
        public = self._key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        self.address = _b58encode(public)

    def sign(self, message: str) -> str:
        return base64.b64encode(self._key.sign(message.encode())).decode()


def sign_in(client: TestClient, wallet: TestWallet) -> None:
    """Full challenge -> sign -> verify flow. The client keeps the session cookie."""
    challenge = client.post("/api/v1/auth/challenge", json={"address": wallet.address}).json()
    response = client.post(
        "/api/v1/auth/verify",
        json={"address": wallet.address, "nonce": challenge["nonce"], "signature": wallet.sign(challenge["message"])},
    )
    assert response.status_code == 200, response.text
