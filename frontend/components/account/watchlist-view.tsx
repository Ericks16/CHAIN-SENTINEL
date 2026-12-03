"use client";

import { BellRing, Eye, Loader2, RefreshCw, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { EmptyState } from "@/components/shared/empty-state";
import { Panel } from "@/components/shared/panel";
import { RiskBadge } from "@/components/shared/risk-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useWatchlist } from "@/hooks/use-watchlist";
import { formatDateTime, shortenAddress } from "@/lib/format";

import { RequireSignIn } from "./require-sign-in";

function WatchlistContent() {
  const { items, alerts, loading, error, remove, refresh, markRead } = useWatchlist();
  const [checking, setChecking] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  async function checkNow() {
    setChecking(true);
    setNotice(null);
    const result = await refresh();
    setChecking(false);
    if (typeof result === "string") {
      setNotice(result);
      return;
    }
    const failed = result.failed.length > 0 ? ` ${result.failed.length} could not be checked.` : "";
    setNotice(`Checked ${result.checked} token(s): ${result.alerts_created} new alert(s).${failed}`);
  }

  return (
    <div className="space-y-5">
      {error && (
        <p role="alert" className="rounded-lg bg-destructive/10 px-4 py-3 text-sm text-destructive">
          {error}
        </p>
      )}

      <Panel
        title="Watched tokens"
        description="ChainSentinel compares each token with its last check and alerts you when a risk signal changes."
        action={
          <Button size="sm" onClick={() => void checkNow()} disabled={checking || !items?.length}>
            {checking ? <Loader2 className="animate-spin" aria-hidden /> : <RefreshCw aria-hidden />}
            Check for changes now
          </Button>
        }
      >
        {notice && (
          <p role="status" className="mb-4 rounded-lg bg-secondary px-3 py-2 text-xs text-muted-foreground">
            {notice}
          </p>
        )}
        {items === null || loading ? (
          <p className="text-sm text-muted-foreground">Loading…</p>
        ) : items.length === 0 ? (
          <EmptyState
            icon={Eye}
            title="Your watchlist is empty"
            description="Analyze a token in Investigate and press “Watch” to start tracking it."
          >
            <Button render={<Link href="/investigate" />} nativeButton={false} size="sm" className="mt-2">
              Investigate a token
            </Button>
          </EmptyState>
        ) : (
          <ul className="-my-2 divide-y divide-border">
            {items.map((item) => (
              <li key={item.token_address} className="flex items-center gap-3 py-3">
                <Link
                  href={`/investigate?address=${encodeURIComponent(item.token_address)}`}
                  className="flex min-w-0 flex-1 items-center gap-3 hover:text-primary"
                >
                  {item.image_url ? (
                    // eslint-disable-next-line @next/next/no-img-element -- third-party token logos, host varies
                    <img src={item.image_url} alt="" className="size-8 rounded-full bg-secondary" />
                  ) : (
                    <span className="flex size-8 items-center justify-center rounded-full bg-secondary text-xs font-semibold text-muted-foreground">
                      {(item.symbol ?? "?").slice(0, 1)}
                    </span>
                  )}
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium">{item.name ?? shortenAddress(item.token_address)}</span>
                    <span className="block text-xs text-muted-foreground">
                      {item.symbol ?? "—"} · checked {formatDateTime(item.last_checked_at)}
                    </span>
                  </span>
                </Link>
                <RiskBadge score={item.last_risk_score} level={item.last_risk_level} />
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Remove ${item.symbol ?? item.token_address} from watchlist`}
                  onClick={() => void remove(item.token_address)}
                >
                  <Trash2 aria-hidden />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel
        title="Alerts"
        description="Raised when a watched token's risk level or a signal's status changes between checks."
        action={
          alerts && alerts.unread > 0 ? (
            <Button variant="outline" size="sm" onClick={() => void markRead()}>
              Mark {alerts.unread} as read
            </Button>
          ) : undefined
        }
      >
        {!alerts || alerts.alerts.length === 0 ? (
          <EmptyState
            icon={BellRing}
            title="No alerts yet"
            description="Alerts appear after a check finds a real change. There is no background monitoring: press “Check for changes now”."
          />
        ) : (
          <ul className="-my-2 divide-y divide-border">
            {alerts.alerts.map((alert) => (
              <li key={alert.id} className="py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-medium">{alert.symbol ?? shortenAddress(alert.token_address)}</span>
                  {!alert.read && <Badge tone="warning">New</Badge>}
                  <span className="text-xs text-muted-foreground">{formatDateTime(alert.created_at)}</span>
                </div>
                <p className="mt-1 text-sm text-muted-foreground">{alert.message}</p>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
}

export function WatchlistView() {
  return (
    <RequireSignIn feature="the watchlist">
      <WatchlistContent />
    </RequireSignIn>
  );
}
