import { Droplets } from "lucide-react";

import { EmptyState } from "@/components/shared/empty-state";
import { Panel } from "@/components/shared/panel";
import { Stat } from "@/components/shared/stat";
import { formatCompactUsd, formatDateTime, formatNumber } from "@/lib/format";
import type { PoolSummary, TokenMarket } from "@/types/api";

export function LiquidityPanel({
  pool,
  poolCount,
  market,
}: {
  pool: PoolSummary | null;
  poolCount: number;
  market: TokenMarket;
}) {
  if (!pool) {
    return (
      <Panel title="Liquidity">
        <EmptyState
          icon={Droplets}
          title="No pool data"
          description="CoinGecko did not return any liquidity pool for this token."
        />
      </Panel>
    );
  }

  // Swap counts describe the pool's base token; only show them when that is the analyzed token.
  const ownStats = pool.token_role === "base";
  const { buys, sells } = pool.transactions_24h;
  const total = buys !== null && sells !== null ? buys + sells : 0;
  const buyShare = ownStats && total > 0 && buys !== null ? (buys / total) * 100 : null;

  return (
    <Panel
      title="Liquidity"
      description={`Most liquid pool: ${pool.name ?? pool.address}${poolCount > 1 ? ` · ${poolCount} pools returned` : ""}`}
    >
      {!ownStats && (
        <p className="mb-5 rounded-lg bg-warning/10 px-3 py-2 text-xs leading-relaxed text-warning">
          This token is the quote asset in this pool. The pool figures below describe the pair, not this token alone, and
          per-token swap counts are hidden.
        </p>
      )}
      <dl className="grid grid-cols-2 gap-x-6 gap-y-5">
        <Stat label="Pool liquidity" value={formatCompactUsd(pool.liquidity_usd)} />
        <Stat label="Token reserve (all pools)" value={formatCompactUsd(market.total_reserve_usd)} />
        <Stat label="Pool 24h volume" value={formatCompactUsd(pool.volume_24h_usd)} />
        <Stat label="Pool created" value={formatDateTime(pool.created_at)} valueClassName="text-sm" />
      </dl>

      <div className="mt-6 border-t border-border pt-5">
        <div className="flex items-baseline justify-between text-xs text-muted-foreground">
          <span>24h transactions</span>
          <span className="tabular">
            {ownStats ? `${formatNumber(buys)} buys · ${formatNumber(sells)} sells` : "—"}
          </span>
        </div>
        {buyShare !== null ? (
          <div
            className="mt-2 flex h-2 overflow-hidden rounded-full bg-destructive/60"
            role="img"
            aria-label={`${buyShare.toFixed(0)} percent of 24h transactions were buys`}
          >
            <div className="bg-primary" style={{ width: `${buyShare}%` }} />
          </div>
        ) : (
          <p className="mt-2 text-xs text-muted-foreground">
            {ownStats ? "Transaction counts not provided." : "Not attributable to this token."}
          </p>
        )}
      </div>
    </Panel>
  );
}
