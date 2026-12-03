"use client";

import { History } from "lucide-react";
import Link from "next/link";

import { EmptyState } from "@/components/shared/empty-state";
import { Panel } from "@/components/shared/panel";
import { Button } from "@/components/ui/button";
import { formatDateTime, shortenAddress } from "@/lib/format";
import { useRecentInvestigations } from "@/lib/recent-investigations";

export function RecentInvestigationsPanel() {
  const items = useRecentInvestigations();

  return (
    <Panel
      title="Latest investigations"
      description="Tokens you analyzed in this browser. Cloud history arrives with accounts."
    >
      {items.length === 0 ? (
        <EmptyState icon={History} title="No investigations yet" description="Analyze a Solana token to start your history.">
          <Button render={<Link href="/investigate" />} nativeButton={false} size="sm" className="mt-2">
            Investigate a token
          </Button>
        </EmptyState>
      ) : (
        <ul className="-my-2 divide-y divide-border">
          {items.map((item) => (
            <li key={item.address}>
              <Link
                href={`/investigate?address=${encodeURIComponent(item.address)}`}
                className="flex items-center gap-3 rounded-md py-3 transition-colors hover:text-primary"
              >
                {item.imageUrl ? (
                  // eslint-disable-next-line @next/next/no-img-element -- third-party token logos, host varies
                  <img src={item.imageUrl} alt="" className="size-8 rounded-full bg-secondary" />
                ) : (
                  <span className="flex size-8 items-center justify-center rounded-full bg-secondary text-xs font-semibold text-muted-foreground">
                    {(item.symbol ?? "?").slice(0, 1)}
                  </span>
                )}
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium">{item.name ?? shortenAddress(item.address)}</span>
                  <span className="block font-mono text-xs text-muted-foreground">{shortenAddress(item.address, 5)}</span>
                </span>
                <span className="hidden text-xs text-muted-foreground sm:block">{formatDateTime(item.investigatedAt)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
