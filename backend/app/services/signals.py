"""Deterministic risk signals with evidence.

Every signal states its rule and cites the evidence it used. When the inputs are missing or not
trustworthy the status is "unknown" with the reason; we never guess. Thresholds are heuristics
(documented in docs/ARCHITECTURE.md), not audit conclusions.
"""

from app.schemas.evidence import Evidence, Signal
from app.schemas.token import TokenAnalysis

TOKEN_ENDPOINT = "onchain/networks/solana/tokens/{address}"
INFO_ENDPOINT = "onchain/networks/solana/tokens/{address}/info"

# Heuristic thresholds
HOLDER_TOP10_CAUTION_PCT = 40.0
HOLDER_TOP10_RISK_PCT = 80.0
LIQUIDITY_RATIO_RISK = 0.001  # reserve / market cap
LIQUIDITY_RATIO_CAUTION = 0.005
LIQUIDITY_RATIO_IMPLAUSIBLE = 3.0
LIQUIDITY_FLOOR_RISK_USD = 10_000  # absolute depth, independent of market cap
LIQUIDITY_FLOOR_CAUTION_USD = 100_000
POOL_AGE_RISK_HOURS = 24
POOL_AGE_CAUTION_DAYS = 7
MIN_ACTIVE_TX_24H = 25

_QUOTE_ROLE_REASON = (
    "The analyzed token is the quote asset in the pools CoinGecko returned, so their pool-level "
    "statistics describe a different token and are not attributed to it."
)


class _EvidenceBook:
    def __init__(self, analysis: TokenAnalysis) -> None:
        self._fetched_at = analysis.fetched_at
        self.items: dict[str, Evidence] = {}

    def add(self, key: str, label: str, endpoint: str, field: str, value: str | float | bool | None) -> str:
        evidence_id = f"ev.{key}"
        self.items.setdefault(
            evidence_id,
            Evidence(
                id=evidence_id,
                label=label,
                endpoint=endpoint,
                field=field,
                value=value,
                fetched_at=self._fetched_at,
            ),
        )
        return evidence_id


def _flag_signal(
    book: _EvidenceBook,
    *,
    key: str,
    title: str,
    label: str,
    field: str,
    value: str | None,
    risk_detail: str,
    ok_detail: str,
) -> Signal:
    rule = f"'{field}' = 'yes' is a risk, 'no' is fine, anything else is unknown."
    if value is None:
        return Signal(id=key, title=title, status="unknown", rule=rule, detail="CoinGecko did not provide this flag.")
    evidence_id = book.add(key, label, INFO_ENDPOINT, f"data.attributes.{field}", value)
    if value == "yes":
        return Signal(id=key, title=title, status="risk", rule=rule, detail=risk_detail, evidence_ids=[evidence_id])
    if value == "no":
        return Signal(id=key, title=title, status="ok", rule=rule, detail=ok_detail, evidence_ids=[evidence_id])
    return Signal(
        id=key,
        title=title,
        status="unknown",
        rule=rule,
        detail=f"CoinGecko reports '{value}': it could not determine this.",
        evidence_ids=[evidence_id],
    )


def _holder_signal(analysis: TokenAnalysis, book: _EvidenceBook) -> Signal:
    rule = (
        f"Top-10 holders >= {HOLDER_TOP10_RISK_PCT:.0f}% of supply is a risk, >= {HOLDER_TOP10_CAUTION_PCT:.0f}% "
        "is a caution."
    )
    top_10 = analysis.holders.top_10_pct if analysis.holders else None
    if top_10 is None:
        return Signal(
            id="holder_concentration",
            title="Holder concentration",
            status="unknown",
            rule=rule,
            detail="CoinGecko did not provide the holder distribution.",
        )
    evidence_ids = [
        book.add("top_10_pct", "Top 10 holders' share of supply (%)", INFO_ENDPOINT,
                 "data.attributes.holders.distribution_percentage.top_10", top_10)
    ]
    caveat = " Top holders may include exchanges, programs or liquidity pools, which CoinGecko does not label."
    if top_10 >= HOLDER_TOP10_RISK_PCT:
        status, detail = "risk", f"The 10 largest holders control {top_10:.1f}% of supply.{caveat}"
    elif top_10 >= HOLDER_TOP10_CAUTION_PCT:
        status, detail = "caution", f"The 10 largest holders control {top_10:.1f}% of supply.{caveat}"
    else:
        status, detail = "ok", f"The 10 largest holders control {top_10:.1f}% of supply."
    return Signal(id="holder_concentration", title="Holder concentration", status=status, rule=rule,
                  detail=detail, evidence_ids=evidence_ids)


def _liquidity_signal(analysis: TokenAnalysis, book: _EvidenceBook) -> Signal:
    rule = (
        f"Risk if token reserve < ${LIQUIDITY_FLOOR_RISK_USD:,} or < {LIQUIDITY_RATIO_RISK:.1%} of market cap; "
        f"caution if < ${LIQUIDITY_FLOOR_CAUTION_USD:,} or < {LIQUIDITY_RATIO_CAUTION:.1%} of market cap; "
        f"a ratio above {LIQUIDITY_RATIO_IMPLAUSIBLE:.0f}x is implausible and not scored. "
        "Uses FDV if market cap is absent."
    )
    market = analysis.market
    reserve = market.total_reserve_usd
    if market.market_cap_usd is not None:
        basis, basis_label, basis_field = market.market_cap_usd, "Market cap (USD)", "market_cap_usd"
    else:
        basis, basis_label, basis_field = market.fdv_usd, "Fully diluted value (USD)", "fdv_usd"
    if reserve is None or not basis:
        return Signal(id="liquidity_depth", title="Liquidity depth", status="unknown", rule=rule,
                      detail="Reserve or market cap was not provided, so the ratio cannot be computed.")

    evidence_ids = [
        book.add("total_reserve_usd", "Token reserve across pools (USD)", TOKEN_ENDPOINT,
                 "data.attributes.total_reserve_in_usd", reserve),
        book.add(basis_field, basis_label, TOKEN_ENDPOINT, f"data.attributes.{basis_field}", basis),
    ]
    ratio = reserve / basis
    if ratio > LIQUIDITY_RATIO_IMPLAUSIBLE:
        return Signal(
            id="liquidity_depth", title="Liquidity depth", status="unknown", rule=rule, evidence_ids=evidence_ids,
            detail=f"Reported reserve is {ratio:.1f}x the {basis_label.lower()}, which is implausible. It likely "
                   "includes pools with unreliable data, so it is not scored.",
        )
    detail = f"Pool reserves are ${reserve:,.0f}, {ratio:.2%} of the {basis_label.lower()}."
    if reserve < LIQUIDITY_FLOOR_RISK_USD or ratio < LIQUIDITY_RATIO_RISK:
        status = "risk"
    elif reserve < LIQUIDITY_FLOOR_CAUTION_USD or ratio < LIQUIDITY_RATIO_CAUTION:
        status = "caution"
    else:
        status = "ok"
    return Signal(id="liquidity_depth", title="Liquidity depth", status=status, rule=rule, detail=detail,
                  evidence_ids=evidence_ids)


def _pool_age_signal(analysis: TokenAnalysis, book: _EvidenceBook) -> Signal:
    rule = f"Pool younger than {POOL_AGE_RISK_HOURS}h is a risk, younger than {POOL_AGE_CAUTION_DAYS} days is a caution."
    pool = analysis.top_pool
    if pool is None or pool.created_at is None:
        return Signal(id="pool_age", title="Pool age", status="unknown", rule=rule,
                      detail="No pool creation date was provided.")
    if pool.token_role != "base":
        return Signal(id="pool_age", title="Pool age", status="unknown", rule=rule, detail=_QUOTE_ROLE_REASON)

    evidence_id = book.add("pool_created_at", f"Creation time of pool {pool.name or pool.address}", TOKEN_ENDPOINT,
                           "included[pool].attributes.pool_created_at", pool.created_at.isoformat())
    age_hours = (analysis.fetched_at - pool.created_at).total_seconds() / 3600
    if age_hours < POOL_AGE_RISK_HOURS:
        status, detail = "risk", f"The main pool is only {age_hours:.1f} hours old."
    elif age_hours < POOL_AGE_CAUTION_DAYS * 24:
        status, detail = "caution", f"The main pool is {age_hours / 24:.1f} days old."
    else:
        status, detail = "ok", f"The main pool is {age_hours / 24:.0f} days old."
    return Signal(id="pool_age", title="Pool age", status=status, rule=rule, detail=detail, evidence_ids=[evidence_id])


def _activity_signal(analysis: TokenAnalysis, book: _EvidenceBook) -> Signal:
    rule = f"Fewer than {MIN_ACTIVE_TX_24H} swaps in 24h in the main pool is a caution."
    pool = analysis.top_pool
    if pool is None:
        return Signal(id="trading_activity", title="Trading activity", status="unknown", rule=rule,
                      detail="No pool data was provided.")
    if pool.token_role != "base":
        return Signal(id="trading_activity", title="Trading activity", status="unknown", rule=rule,
                      detail=_QUOTE_ROLE_REASON)
    buys, sells = pool.transactions_24h.buys, pool.transactions_24h.sells
    if buys is None or sells is None:
        return Signal(id="trading_activity", title="Trading activity", status="unknown", rule=rule,
                      detail="Transaction counts were not provided.")
    evidence_ids = [
        book.add("buys_24h", "Buys in the main pool, 24h", TOKEN_ENDPOINT,
                 "included[pool].attributes.transactions.h24.buys", buys),
        book.add("sells_24h", "Sells in the main pool, 24h", TOKEN_ENDPOINT,
                 "included[pool].attributes.transactions.h24.sells", sells),
    ]
    total = buys + sells
    status = "caution" if total < MIN_ACTIVE_TX_24H else "ok"
    return Signal(id="trading_activity", title="Trading activity", status=status, rule=rule,
                  detail=f"{total} swaps in 24h ({buys} buys, {sells} sells).", evidence_ids=evidence_ids)


def _verification_signal(analysis: TokenAnalysis, book: _EvidenceBook) -> Signal:
    rule = "'gt_verified' true is fine, false is a caution, absent is unknown."
    verified = analysis.profile.gt_verified
    if verified is None:
        return Signal(id="verification", title="CoinGecko verification", status="unknown", rule=rule,
                      detail="CoinGecko did not provide verification status.")
    evidence_ids = [book.add("gt_verified", "Verified on CoinGecko/GeckoTerminal", INFO_ENDPOINT,
                             "data.attributes.gt_verified", verified)]
    if analysis.profile.gt_score is not None:
        evidence_ids.append(book.add("gt_score", "GeckoTerminal score (0-100)", INFO_ENDPOINT,
                                     "data.attributes.gt_score", analysis.profile.gt_score))
    if verified:
        return Signal(id="verification", title="CoinGecko verification", status="ok", rule=rule,
                      detail="The token is verified on CoinGecko.", evidence_ids=evidence_ids)
    return Signal(id="verification", title="CoinGecko verification", status="caution", rule=rule,
                  detail="The token is not verified on CoinGecko.", evidence_ids=evidence_ids)


def build_signals(analysis: TokenAnalysis) -> tuple[list[Evidence], list[Signal]]:
    book = _EvidenceBook(analysis)
    security = analysis.security
    signals = [
        _flag_signal(
            book, key="mint_authority", title="Mint authority", label="Mint authority active", field="mint_authority",
            value=security.mint_authority if security else None,
            risk_detail="A mint authority exists: new supply can be created, diluting holders.",
            ok_detail="No mint authority: supply cannot be increased.",
        ),
        _flag_signal(
            book, key="freeze_authority", title="Freeze authority", label="Freeze authority active",
            field="freeze_authority", value=security.freeze_authority if security else None,
            risk_detail="A freeze authority exists: holder accounts can be frozen.",
            ok_detail="No freeze authority: accounts cannot be frozen.",
        ),
        _flag_signal(
            book, key="honeypot", title="Honeypot flag", label="Flagged as honeypot", field="is_honeypot",
            value=security.is_honeypot if security else None,
            risk_detail="CoinGecko flags this token as a honeypot (selling may be impossible).",
            ok_detail="CoinGecko does not flag this token as a honeypot.",
        ),
        _holder_signal(analysis, book),
        _liquidity_signal(analysis, book),
        _pool_age_signal(analysis, book),
        _activity_signal(analysis, book),
        _verification_signal(analysis, book),
    ]
    _add_market_context(analysis, book)
    return list(book.items.values()), signals


def _add_market_context(analysis: TokenAnalysis, book: _EvidenceBook) -> None:
    """Plain market figures as citable evidence (no signal uses them directly)."""
    market = analysis.market
    context = [
        ("price_usd", "Price (USD)", "price_usd", market.price_usd),
        ("market_cap_usd", "Market cap (USD)", "market_cap_usd", market.market_cap_usd),
        ("fdv_usd", "Fully diluted value (USD)", "fdv_usd", market.fdv_usd),
        ("volume_24h_usd", "24h trading volume (USD)", "volume_usd.h24", market.volume_24h_usd),
    ]
    for key, label, field, value in context:
        if value is not None:
            book.add(key, label, TOKEN_ENDPOINT, f"data.attributes.{field}", value)
    if analysis.holders is not None and analysis.holders.count is not None:
        book.add("holder_count", "Number of holders", INFO_ENDPOINT, "data.attributes.holders.count",
                 analysis.holders.count)
