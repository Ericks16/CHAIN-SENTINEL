"use client";

import { Panel } from "@/components/shared/panel";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useSystemStatus } from "@/hooks/use-system-status";
import type { ServiceState } from "@/types/api";

const STATE_LABEL: Record<ServiceState, { label: string; tone: BadgeTone }> = {
  operational: { label: "Operational", tone: "positive" },
  degraded: { label: "Degraded", tone: "warning" },
  not_configured: { label: "Not configured", tone: "warning" },
  unreachable: { label: "Unreachable", tone: "negative" },
};

export function ServiceStatusPanel() {
  const state = useSystemStatus();

  return (
    <Panel title="Service status" description="Live checks from the ChainSentinel backend.">
      {state.status === "loading" && (
        <div className="space-y-3">
          <Skeleton className="h-9" />
          <Skeleton className="h-9" />
        </div>
      )}
      {state.status === "backend_unreachable" && (
        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="text-sm font-medium">ChainSentinel API</p>
            <p className="text-xs text-muted-foreground">Start the backend on port 8000 (see README).</p>
          </div>
          <Badge tone="negative">Unreachable</Badge>
        </div>
      )}
      {state.status === "ready" && (
        <ul className="divide-y divide-border">
          {state.data.services.map((service) => {
            const { label, tone } = STATE_LABEL[service.state];
            return (
              <li key={service.name} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                <div className="min-w-0">
                  <p className="text-sm font-medium">{service.name}</p>
                  {service.detail && <p className="text-xs text-muted-foreground">{service.detail}</p>}
                </div>
                <Badge tone={tone}>{label}</Badge>
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}
