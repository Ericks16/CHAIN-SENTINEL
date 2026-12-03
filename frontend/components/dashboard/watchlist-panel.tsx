"use client";

import { Eye } from "lucide-react";
import Link from "next/link";

import { useAuth } from "@/components/account/auth-provider";
import { EmptyState } from "@/components/shared/empty-state";
import { Panel } from "@/components/shared/panel";
import { RiskBadge } from "@/components/shared/risk-badge";
import { Badge } from "@/components/ui/badge";
import { useWatchlist } from "@/hooks/use-watchlist";
import { shortenAddress } from "@/lib/format";

export function WatchlistPanel() {
  const { status } = useAuth();
  const { items, alerts } = useWatchlist();

  const unread = alerts?.unread ?? 0;
  const action =
    status === "signed_in" ? (
      <Link href="/watchlist" className="text-xs text-primary hover:underline">
        {unread > 0 ? `${unread} new alert${unread > 1 ? "s" : ""}` : "Open"}
      </Link>
    ) : undefined;

  return (
    <Panel title="Watchlist" action={action}>
      {status !== "signed_in" ? (
        <EmptyState
          icon={Eye}
          title="Sign in to use your watchlist"
          description="Connect your wallet from the sidebar and sign a free message to track tokens and receive alerts."
        />
      ) : items === null ? (
        <p className="text-sm text-muted-foreground">Loading…</p>
      ) : items.length === 0 ? (
        <EmptyState icon={Eye} title="Nothing watched yet" description="Use “Watch” on a token in Investigate." />
      ) : (
        <ul className="-my-2 divide-y divide-border">
          {items.slice(0, 5).map((item) => (
            <li key={item.token_address} className="flex items-center justify-between gap-3 py-3">
              <Link
                href={`/investigate?address=${encodeURIComponent(item.token_address)}`}
                className="min-w-0 truncate text-sm font-medium hover:text-primary"
              >
                {item.name ?? shortenAddress(item.token_address)}
              </Link>
              <RiskBadge score={item.last_risk_score} level={item.last_risk_level} />
            </li>
          ))}
          {items.length > 5 && (
            <li className="py-3 text-xs text-muted-foreground">
              <Badge>+{items.length - 5} more</Badge>
            </li>
          )}
        </ul>
      )}
    </Panel>
  );
}
