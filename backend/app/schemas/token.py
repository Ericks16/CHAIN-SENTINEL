from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.evidence import Evidence, Signal
from app.schemas.risk import RiskIndex


class PriceChanges(BaseModel):
    """Price change in percent, taken from the token's most liquid pool (not a token-wide figure)."""

    m5: float | None = None
    h1: float | None = None
    h6: float | None = None
    h24: float | None = None


class TokenMarket(BaseModel):
    price_usd: float | None = None
    fdv_usd: float | None = None
    market_cap_usd: float | None = None
    volume_24h_usd: float | None = None
    total_reserve_usd: float | None = None
    price_change_pct: PriceChanges = Field(default_factory=PriceChanges)
    last_trade_at: datetime | None = None


class Transactions24h(BaseModel):
    buys: int | None = None
    sells: int | None = None
    buyers: int | None = None
    sellers: int | None = None


class PoolSummary(BaseModel):
    address: str
    name: str | None = None
    # Pool-level stats (price change, tx counts, age) describe the BASE token of the pool. If the
    # analyzed token is the quote asset they describe a different token and must not be attributed to it.
    token_role: Literal["base", "quote"] | None = None
    liquidity_usd: float | None = None
    volume_24h_usd: float | None = None
    transactions_24h: Transactions24h = Field(default_factory=Transactions24h)
    created_at: datetime | None = None


class TokenHolders(BaseModel):
    count: int | None = None
    top_10_pct: float | None = None
    pct_11_to_20: float | None = None
    pct_21_to_40: float | None = None
    rest_pct: float | None = None
    last_updated: datetime | None = None


class TokenSecurity(BaseModel):
    """Values are passed through from CoinGecko ('yes' / 'no' / 'unknown'); None means not provided."""

    mint_authority: str | None = None
    freeze_authority: str | None = None
    is_honeypot: str | None = None


class TokenProfile(BaseModel):
    address: str
    network: str = "solana"
    name: str | None = None
    symbol: str | None = None
    decimals: int | None = None
    image_url: str | None = None
    coingecko_coin_id: str | None = None
    description: str | None = None
    websites: list[str] = Field(default_factory=list)
    twitter_handle: str | None = None
    telegram_handle: str | None = None
    discord_url: str | None = None
    categories: list[str] = Field(default_factory=list)
    gt_score: float | None = None
    gt_verified: bool | None = None


class DataSourceStatus(BaseModel):
    """Which upstream calls contributed to this response, so the UI never implies missing data."""

    endpoint: str
    available: bool
    note: str | None = None


class TokenAnalysis(BaseModel):
    profile: TokenProfile
    market: TokenMarket
    top_pool: PoolSummary | None = None
    pool_count: int = 0
    holders: TokenHolders | None = None
    security: TokenSecurity | None = None
    sources: list[DataSourceStatus] = Field(default_factory=list)
    signals: list[Signal] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    risk_index: RiskIndex | None = None
    fetched_at: datetime
