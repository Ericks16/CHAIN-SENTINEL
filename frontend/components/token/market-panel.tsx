import { Panel } from "@/components/shared/panel";
import { Stat } from "@/components/shared/stat";
import { formatCompactUsd, formatPercent, formatUsd } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { PoolSummary, PriceChanges, TokenMarket } from "@/types/api";

const WINDOWS: { key: keyof PriceChanges; label: string }[] = [
  { key: "m5", label: "5m" },
  { key: "h1", label: "1h" },
  { key: "h6", label: "6h" },
  { key: "h24", label: "24h" },
];

function changeColor(value: number | null): string {
  if (value === null || value === 0) return "text-muted-foreground";
  return value > 0 ? "text-primary" : "text-destructive";
}

function changesNote(pool: PoolSummary | null): string | null {
  if (!pool) return "No pool data returned, so price changes are unavailable.";
  if (pool.token_role === "quote") {
    return "Not shown: this token is the quote asset in the pools CoinGecko returned, so their price changes describe another token.";
  }
  if (pool.token_role === null) return "Not shown: CoinGecko did not identify this token's role in the pool.";
  return null;
}

export function MarketPanel({ market, pool }: { market: TokenMarket; pool: PoolSummary | null }) {
  const note = changesNote(pool);
  return (
    <Panel title="Market" description="Onchain market data reported by CoinGecko (USD).">
      <dl className="grid grid-cols-2 gap-x-6 gap-y-5 lg:grid-cols-4">
        <Stat label="Price" value={formatUsd(market.price_usd)} />
        <Stat label="24h volume" value={formatCompactUsd(market.volume_24h_usd)} />
        <Stat
          label="Market cap"
          value={formatCompactUsd(market.market_cap_usd)}
          hint={market.market_cap_usd === null ? "Not reported for this token" : undefined}
        />
        <Stat label="Fully diluted value" value={formatCompactUsd(market.fdv_usd)} />
      </dl>

      <div className="mt-6 border-t border-border pt-5">
        <p className="text-xs text-muted-foreground">
          Price change{" "}
          <span className="text-[11px]">(from the most liquid pool, not a token-wide figure)</span>
        </p>
        <ul className="mt-3 grid grid-cols-4 gap-2">
          {WINDOWS.map(({ key, label }) => {
            const value = market.price_change_pct[key];
            return (
              <li key={key} className="rounded-lg bg-secondary/60 px-3 py-2.5">
                <p className="text-[11px] text-muted-foreground">{label}</p>
                <p className={cn("tabular mt-0.5 text-sm font-semibold", changeColor(value))}>
                  {formatPercent(value, true)}
                </p>
              </li>
            );
          })}
        </ul>
        {note && <p className="mt-2 text-[11px] text-muted-foreground">{note}</p>}
      </div>
    </Panel>
  );
}
