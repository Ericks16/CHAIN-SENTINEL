"""Pure functions that turn raw CoinGecko onchain payloads into our schemas.

Rule: a field that CoinGecko did not provide stays None. We never fill gaps.
"""

from datetime import UTC, datetime
from typing import Any, Literal

from app.schemas.ohlcv import Candle
from app.schemas.token import (
    DataSourceStatus,
    PoolSummary,
    PriceChanges,
    TokenAnalysis,
    TokenHolders,
    TokenMarket,
    TokenProfile,
    TokenSecurity,
    Transactions24h,
)
from app.services.risk_index import compute_risk_index
from app.services.signals import build_signals


def to_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def to_int(value: Any) -> int | None:
    number = to_float(value)
    return int(number) if number is not None else None


def to_datetime(value: Any) -> datetime | None:
    """Accepts ISO-8601 strings or unix timestamps (seconds), as CoinGecko mixes both."""
    if value is None or value == "":
        return None
    if isinstance(value, str) and not value.replace(".", "", 1).isdigit():
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    seconds = to_float(value)
    return datetime.fromtimestamp(seconds, tz=UTC) if seconds is not None else None


def parse_ohlcv_list(payload: dict[str, Any]) -> list[Candle]:
    """CoinGecko rows are [timestamp, open, high, low, close, volume], newest first. Malformed rows are dropped."""
    rows = (((payload.get("data") or {}).get("attributes") or {}).get("ohlcv_list")) or []
    candles: dict[int, Candle] = {}
    for row in rows:
        if not isinstance(row, list) or len(row) < 6:
            continue
        time, open_, high, low, close, volume = (to_float(v) for v in row[:6])
        if None in (time, open_, high, low, close, volume):
            continue
        candles[int(time)] = Candle(  # type: ignore[arg-type]
            time=int(time), open=open_, high=high, low=low, close=close, volume=volume  # type: ignore[arg-type]
        )
    return [candles[t] for t in sorted(candles)]


def _str_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _token_role(pool: dict[str, Any], token_address: str) -> Literal["base", "quote"] | None:
    relationships = pool.get("relationships") or {}
    for role in ("base", "quote"):
        token_id = ((relationships.get(f"{role}_token") or {}).get("data") or {}).get("id")
        if token_id == f"solana_{token_address}":
            return role
    return None


def _pool_summary(pool: dict[str, Any], token_address: str) -> PoolSummary | None:
    attributes = pool.get("attributes") or {}
    address = _str_or_none(attributes.get("address"))
    if address is None:
        return None
    # Liquidity is the pool's reserve in USD.
    tx_24h = (attributes.get("transactions") or {}).get("h24") or {}
    return PoolSummary(
        address=address,
        name=_str_or_none(attributes.get("name")),
        token_role=_token_role(pool, token_address),
        liquidity_usd=to_float(attributes.get("reserve_in_usd")),
        volume_24h_usd=to_float((attributes.get("volume_usd") or {}).get("h24")),
        transactions_24h=Transactions24h(
            buys=to_int(tx_24h.get("buys")),
            sells=to_int(tx_24h.get("sells")),
            buyers=to_int(tx_24h.get("buyers")),
            sellers=to_int(tx_24h.get("sellers")),
        ),
        created_at=to_datetime(attributes.get("pool_created_at")),
    )


def _holders(info_attributes: dict[str, Any]) -> TokenHolders | None:
    holders = info_attributes.get("holders")
    if not isinstance(holders, dict):
        return None
    distribution = holders.get("distribution_percentage") or {}
    return TokenHolders(
        count=to_int(holders.get("count")),
        top_10_pct=to_float(distribution.get("top_10")),
        pct_11_to_20=to_float(distribution.get("11_20")),
        pct_21_to_40=to_float(distribution.get("21_40")),
        rest_pct=to_float(distribution.get("rest")),
        last_updated=to_datetime(holders.get("last_updated")),
    )


def normalize_token_analysis(
    address: str,
    token_payload: dict[str, Any],
    info_payload: dict[str, Any] | None,
    info_note: str | None = None,
    fetched_at: datetime | None = None,
) -> TokenAnalysis:
    data = token_payload.get("data") or {}
    attributes = data.get("attributes") or {}
    info_attributes = ((info_payload or {}).get("data") or {}).get("attributes") or {}

    pools = [p for p in token_payload.get("included") or [] if p.get("type") == "pool"]
    # Prefer a pool where the token is the BASE asset: only then do pool-level stats describe the token.
    top_pool_raw = next((p for p in pools if _token_role(p, address) == "base"), pools[0] if pools else None)
    top_pool = _pool_summary(top_pool_raw, address) if top_pool_raw else None
    changes_raw: dict[str, Any] = {}
    if top_pool_raw is not None and top_pool is not None and top_pool.token_role == "base":
        changes_raw = (top_pool_raw.get("attributes") or {}).get("price_change_percentage") or {}

    profile = TokenProfile(
        address=address,
        name=_str_or_none(attributes.get("name")) or _str_or_none(info_attributes.get("name")),
        symbol=_str_or_none(attributes.get("symbol")) or _str_or_none(info_attributes.get("symbol")),
        decimals=to_int(attributes.get("decimals")),
        image_url=_str_or_none(info_attributes.get("image_url")) or _str_or_none(attributes.get("image_url")),
        coingecko_coin_id=_str_or_none(attributes.get("coingecko_coin_id"))
        or _str_or_none(info_attributes.get("coingecko_coin_id")),
        description=_str_or_none(info_attributes.get("description")),
        websites=[w for w in info_attributes.get("websites") or [] if isinstance(w, str)],
        twitter_handle=_str_or_none(info_attributes.get("twitter_handle")),
        telegram_handle=_str_or_none(info_attributes.get("telegram_handle")),
        discord_url=_str_or_none(info_attributes.get("discord_url")),
        categories=[c for c in info_attributes.get("categories") or [] if isinstance(c, str)],
        gt_score=to_float(info_attributes.get("gt_score")),
        gt_verified=info_attributes.get("gt_verified")
        if isinstance(info_attributes.get("gt_verified"), bool)
        else None,
    )

    market = TokenMarket(
        price_usd=to_float(attributes.get("price_usd")),
        fdv_usd=to_float(attributes.get("fdv_usd")),
        market_cap_usd=to_float(attributes.get("market_cap_usd")),
        volume_24h_usd=to_float((attributes.get("volume_usd") or {}).get("h24")),
        total_reserve_usd=to_float(attributes.get("total_reserve_in_usd")),
        price_change_pct=PriceChanges(
            m5=to_float(changes_raw.get("m5")),
            h1=to_float(changes_raw.get("h1")),
            h6=to_float(changes_raw.get("h6")),
            h24=to_float(changes_raw.get("h24")),
        ),
        last_trade_at=to_datetime(attributes.get("last_trade_timestamp")),
    )

    security = None
    if info_payload is not None:
        candidate = TokenSecurity(
            mint_authority=_str_or_none(info_attributes.get("mint_authority")),
            freeze_authority=_str_or_none(info_attributes.get("freeze_authority")),
            is_honeypot=_str_or_none(info_attributes.get("is_honeypot")),
        )
        if any(value is not None for value in candidate.model_dump().values()):
            security = candidate

    sources = [
        DataSourceStatus(endpoint="onchain/networks/solana/tokens/{address}", available=True),
        DataSourceStatus(
            endpoint="onchain/networks/solana/tokens/{address}/info",
            available=info_payload is not None,
            note=info_note,
        ),
    ]

    analysis = TokenAnalysis(
        profile=profile,
        market=market,
        top_pool=top_pool,
        pool_count=len(pools),
        holders=_holders(info_attributes) if info_payload is not None else None,
        security=security,
        sources=sources,
        fetched_at=fetched_at or datetime.now(UTC),
    )
    analysis.evidence, analysis.signals = build_signals(analysis)
    analysis.risk_index = compute_risk_index(analysis.signals)
    return analysis
