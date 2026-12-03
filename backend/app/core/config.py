from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Backend settings, loaded from environment variables (and an optional .env file)."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "production", "test"] = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000"

    # CoinGecko: the key type decides the host and the auth header (see docs/ARCHITECTURE.md).
    coingecko_api_key: SecretStr | None = None
    coingecko_plan: Literal["demo", "pro"] = "demo"
    coingecko_timeout_seconds: float = Field(default=10.0, gt=0)
    coingecko_cache_ttl_seconds: int = Field(default=60, ge=0)
    coingecko_max_retries: int = Field(default=2, ge=0, le=5)

    # Gemini (agents). The model id is configurable because ids change; check Google's model list.
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"  # gemini-2.5-* is closed to new accounts (verified live)
    llm_timeout_seconds: float = Field(default=60.0, gt=0)
    investigation_cache_ttl_seconds: int = Field(default=600, ge=0)
    investigate_rate_limit_requests: int = Field(default=5, ge=1)

    # Wallet sign-in. SESSION_SECRET signs session cookies; generate one with:
    #   python -c "import secrets; print(secrets.token_urlsafe(48))"
    session_secret: SecretStr | None = None
    session_ttl_hours: int = Field(default=168, ge=1)
    challenge_ttl_seconds: int = Field(default=300, ge=30)
    app_origin: str = "http://localhost:3000"  # shown inside the message the wallet signs
    auth_rate_limit_requests: int = Field(default=10, ge=1)

    # Persistence. Supabase if both values are set, otherwise a local SQLite file (development).
    supabase_url: str | None = None
    supabase_service_role_key: SecretStr | None = None
    sqlite_path: str = "data/chainsentinel.db"
    watchlist_max_items: int = Field(default=25, ge=1)

    # Abuse protection for the analysis endpoint (per client IP).
    analyze_rate_limit_requests: int = Field(default=20, ge=1)
    analyze_rate_limit_window_seconds: int = Field(default=60, ge=1)

    # Trusted reverse proxies that append to X-Forwarded-For. 0 ignores the header (safe default; behind a
    # proxy all users then share one rate-limit bucket). Raise only after verifying your platform's behavior:
    # a wrong value lets clients dodge the limit by spoofing the header. See docs/DEPLOYMENT.md.
    trusted_proxy_count: int = Field(default=0, ge=0, le=5)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def coingecko_base_url(self) -> str:
        if self.coingecko_plan == "pro":
            return "https://pro-api.coingecko.com/api/v3"
        return "https://api.coingecko.com/api/v3"

    @property
    def coingecko_auth_header(self) -> str:
        return "x-cg-pro-api-key" if self.coingecko_plan == "pro" else "x-cg-demo-api-key"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def production_warnings(settings: Settings) -> list[str]:
    """Misconfigurations that are legal but wrong for a public deployment. Logged at startup."""
    if settings.environment != "production":
        return []
    warnings: list[str] = []
    if settings.coingecko_api_key is None:
        warnings.append("COINGECKO_API_KEY is not set: every token lookup will fail.")
    if settings.session_secret is None:
        warnings.append("SESSION_SECRET is not set: wallet sign-in, watchlist and reports are disabled.")
    if not (settings.supabase_url and settings.supabase_service_role_key):
        warnings.append("Supabase is not configured: using local SQLite, so watchlists and reports are lost on every redeploy.")
    if any("localhost" in origin or "127.0.0.1" in origin for origin in settings.cors_origin_list):
        warnings.append("CORS_ORIGINS contains a localhost origin.")
    if "localhost" in settings.app_origin:
        warnings.append("APP_ORIGIN is a localhost URL: wallets will be asked to sign a message for the wrong site.")
    if settings.trusted_proxy_count == 0:
        warnings.append(
            "TRUSTED_PROXY_COUNT is 0: safe, but behind a reverse proxy all users share one rate-limit bucket "
            "(verify your platform's X-Forwarded-For handling before raising it)."
        )
    return warnings
