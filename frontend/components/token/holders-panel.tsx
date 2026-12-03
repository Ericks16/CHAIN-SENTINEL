import { Users } from "lucide-react";

import { EmptyState } from "@/components/shared/empty-state";
import { Panel } from "@/components/shared/panel";
import { Stat } from "@/components/shared/stat";
import { formatDateTime, formatNumber, formatPercent } from "@/lib/format";
import type { TokenHolders } from "@/types/api";

const SEGMENTS: { key: keyof TokenHolders; label: string; color: string }[] = [
  { key: "top_10_pct", label: "Top 10", color: "bg-primary" },
  { key: "pct_11_to_20", label: "11–20", color: "bg-brand-deep" },
  { key: "pct_21_to_40", label: "21–40", color: "bg-[#2c6b50]" },
  { key: "rest_pct", label: "Rest", color: "bg-secondary" },
];

export function HoldersPanel({ holders }: { holders: TokenHolders | null }) {
  if (!holders) {
    return (
      <Panel title="Holders">
        <EmptyState
          icon={Users}
          title="Holder data unavailable"
          description="CoinGecko did not provide holder distribution for this token on the current plan or response."
        />
      </Panel>
    );
  }

  const segments = SEGMENTS.filter(({ key }) => holders[key] !== null);

  return (
    <Panel title="Holders" description={`Last updated ${formatDateTime(holders.last_updated)}`}>
      <dl className="grid grid-cols-2 gap-6">
        <Stat label="Holder count" value={formatNumber(holders.count)} />
        <Stat label="Top 10 hold" value={formatPercent(holders.top_10_pct)} />
      </dl>

      {segments.length > 0 && (
        <div className="mt-6 border-t border-border pt-5">
          <p className="text-xs text-muted-foreground">Supply distribution</p>
          <div className="mt-2 flex h-2.5 overflow-hidden rounded-full bg-secondary" role="img" aria-label="Holder supply distribution">
            {segments.map(({ key, color }) => (
              <div key={key} className={color} style={{ width: `${holders[key] as number}%` }} />
            ))}
          </div>
          <ul className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs sm:grid-cols-4">
            {segments.map(({ key, label, color }) => (
              <li key={key} className="flex items-center gap-1.5 text-muted-foreground">
                <span className={`size-2 rounded-full ${color} ring-1 ring-white/10`} aria-hidden />
                {label} <span className="tabular text-foreground">{formatPercent(holders[key] as number)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Panel>
  );
}
