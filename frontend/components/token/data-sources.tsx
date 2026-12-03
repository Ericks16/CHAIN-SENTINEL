import { CheckCircle2, CircleAlert } from "lucide-react";

import type { DataSourceStatus } from "@/types/api";

export function DataSources({ sources }: { sources: DataSourceStatus[] }) {
  return (
    <section aria-label="Data sources" className="rounded-xl border border-dashed border-border px-5 py-4">
      <h2 className="text-xs font-medium text-muted-foreground">Evidence sources · CoinGecko API</h2>
      <ul className="mt-2.5 space-y-1.5">
        {sources.map((source) => (
          <li key={source.endpoint} className="flex items-start gap-2 text-xs">
            {source.available ? (
              <CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-primary" aria-label="Available" />
            ) : (
              <CircleAlert className="mt-0.5 size-3.5 shrink-0 text-warning" aria-label="Unavailable" />
            )}
            <span>
              <code className="font-mono text-muted-foreground">GET /{source.endpoint}</code>
              {source.note && <span className="block text-warning">{source.note}</span>}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
