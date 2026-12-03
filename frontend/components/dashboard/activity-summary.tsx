"use client";

import { useAuth } from "@/components/account/auth-provider";
import { Panel } from "@/components/shared/panel";
import { Stat } from "@/components/shared/stat";
import { useWatchlist } from "@/hooks/use-watchlist";
import { useRecentInvestigations } from "@/lib/recent-investigations";

export function ActivitySummary() {
  const investigations = useRecentInvestigations();
  const { status } = useAuth();
  const { items, alerts } = useWatchlist();
  const signedIn = status === "signed_in";

  return (
    <Panel title="Activity" description="Only counts we can actually measure today.">
      <dl className="grid grid-cols-2 gap-6 sm:grid-cols-3">
        <Stat label="Tokens analyzed (this browser)" value={String(investigations.length)} />
        <Stat
          label="Watched tokens"
          value={signedIn && items ? String(items.length) : "—"}
          hint={signedIn ? undefined : "Sign in to use the watchlist"}
        />
        <Stat
          label="Unread alerts"
          value={signedIn && alerts ? String(alerts.unread) : "—"}
          hint={signedIn ? undefined : "Sign in to receive alerts"}
        />
      </dl>
    </Panel>
  );
}
