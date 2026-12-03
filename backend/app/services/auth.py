"""Sign-in with a Solana wallet: the user signs a server-issued message (no transaction, no funds).

Flow: challenge (random one-time nonce + exact message) -> wallet signs the message -> verify the ed25519
signature against the wallet's public key -> signed, expiring session token (httpOnly cookie).
The server rebuilds the message from its own stored challenge, so a client can never choose what gets signed.
"""

import base64
import binascii
import hashlib
import hmac
import json
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app.core.config import Settings
from app.core.errors import InvalidSignatureError, NotConfiguredError, UnauthorizedError
from app.core.solana import decode_solana_address, validate_solana_address
from app.schemas.account import Challenge

_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_MAX_PENDING_CHALLENGES = 5000
_TOKEN_PREFIX = "v1"


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class AuthService:
    def __init__(self, settings: Settings, clock: Callable[[], datetime] | None = None) -> None:
        self._settings = settings
        self._clock = clock or (lambda: datetime.now(UTC))
        # nonce -> (address, message, expires_at). In-memory: fine for one process (see ARCHITECTURE.md).
        self._challenges: dict[str, tuple[str, str, datetime]] = {}

    # ------------------------------------------------------------------ configuration

    @property
    def configured(self) -> bool:
        return self._settings.session_secret is not None

    def _secret(self) -> bytes:
        secret = self._settings.session_secret
        if secret is None:
            raise NotConfiguredError("Wallet sign-in is not configured. Set SESSION_SECRET in the backend environment.")
        return secret.get_secret_value().encode()

    # ------------------------------------------------------------------ challenge / verify

    def create_challenge(self, raw_address: str) -> Challenge:
        self._secret()  # fail early if sign-in is not configured
        address = validate_solana_address(raw_address)
        now = self._clock()
        self._prune(now)
        if len(self._challenges) >= _MAX_PENDING_CHALLENGES:
            raise UnauthorizedError("Too many pending sign-in requests. Try again shortly.")

        nonce = secrets.token_urlsafe(24)
        expires_at = now + timedelta(seconds=self._settings.challenge_ttl_seconds)
        message = (
            "ChainSentinel wants you to sign in with your Solana account:\n"
            f"{address}\n\n"
            "Sign in to ChainSentinel. This only proves you own this wallet. "
            "It does not authorize any transaction or transfer of funds.\n\n"
            f"URI: {self._settings.app_origin}\n"
            f"Nonce: {nonce}\n"
            f"Issued At: {now.strftime(_TIME_FORMAT)}\n"
            f"Expiration Time: {expires_at.strftime(_TIME_FORMAT)}"
        )
        self._challenges[nonce] = (address, message, expires_at)
        return Challenge(nonce=nonce, message=message, expires_at=expires_at)

    def verify(self, raw_address: str, nonce: str, signature_b64: str) -> tuple[str, str]:
        """Returns (address, session_token). Challenges are single-use even when verification fails."""
        self._secret()
        address = validate_solana_address(raw_address)
        challenge = self._challenges.pop(nonce, None)
        if challenge is None:
            raise InvalidSignatureError("Unknown or already used sign-in request. Start again.")
        expected_address, message, expires_at = challenge
        if expected_address != address:
            raise InvalidSignatureError("This sign-in request was issued for a different wallet.")
        if expires_at < self._clock():
            raise InvalidSignatureError("The sign-in request expired. Start again.")

        try:
            signature = base64.b64decode(signature_b64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise InvalidSignatureError("The signature is not valid base64.") from exc
        if len(signature) != 64:
            raise InvalidSignatureError("The signature must be 64 bytes.")
        try:
            Ed25519PublicKey.from_public_bytes(decode_solana_address(address)).verify(signature, message.encode())
        except (InvalidSignature, ValueError) as exc:
            raise InvalidSignatureError("The signature does not match this wallet and message.") from exc

        return address, self.issue_token(address)

    def _prune(self, now: datetime) -> None:
        for nonce in [n for n, (_, _, exp) in self._challenges.items() if exp < now]:
            del self._challenges[nonce]

    # ------------------------------------------------------------------ session tokens

    def issue_token(self, address: str) -> str:
        expires = int(self._clock().timestamp()) + self._settings.session_ttl_hours * 3600
        payload = _b64url(json.dumps({"sub": address, "exp": expires}, separators=(",", ":")).encode())
        return f"{_TOKEN_PREFIX}.{payload}.{self._sign(payload)}"

    def read_token(self, token: str | None) -> str | None:
        """The wallet address if the token is authentic and unexpired, else None."""
        if not token or not self.configured:
            return None
        parts = token.split(".")
        if len(parts) != 3 or parts[0] != _TOKEN_PREFIX:
            return None
        if not hmac.compare_digest(parts[2], self._sign(parts[1])):
            return None
        try:
            payload = json.loads(_b64url_decode(parts[1]))
            address, expires = payload["sub"], int(payload["exp"])
        except (ValueError, KeyError, TypeError, binascii.Error):
            return None
        return address if expires > self._clock().timestamp() and isinstance(address, str) else None

    def _sign(self, payload: str) -> str:
        return _b64url(hmac.new(self._secret(), payload.encode(), hashlib.sha256).digest())

    @property
    def cookie_max_age(self) -> int:
        return self._settings.session_ttl_hours * 3600
