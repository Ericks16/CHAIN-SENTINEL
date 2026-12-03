import { ChevronDown } from "lucide-react";

import { Panel } from "@/components/shared/panel";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import type { Evidence, Signal, SignalStatus } from "@/types/api";

const STATUS: Record<SignalStatus, { label: string; tone: BadgeTone }> = {
  ok: { label: "Clear", tone: "positive" },
  caution: { label: "Caution", tone: "warning" },
  risk: { label: "Risk", tone: "negative" },
  unknown: { label: "Unknown", tone: "neutral" },
};

const ORDER: SignalStatus[] = ["risk", "caution", "unknown", "ok"];

function formatEvidenceValue(value: Evidence["value"]): string {
  if (value === null) return "—";
  if (typeof value === "number") return new Intl.NumberFormat("en-US", { maximumFractionDigits: 6 }).format(value);
  return String(value);
}

function SignalRow({ signal, evidenceById }: { signal: Signal; evidenceById: Map<string, Evidence> }) {
  const { label, tone } = STATUS[signal.status];
  const evidence = signal.evidence_ids.map((id) => evidenceById.get(id)).filter((e): e is Evidence => e !== undefined);

  return (
    <li className="py-3 first:pt-0 last:pb-0">
      <details className="group">
        <summary className="flex cursor-pointer list-none items-start justify-between gap-3 [&::-webkit-details-marker]:hidden">
          <div className="min-w-0">
            <p className="text-sm font-medium">{signal.title}</p>
            <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">{signal.detail}</p>
          </div>
          <span className="flex shrink-0 items-center gap-2">
            <Badge tone={tone}>{label}</Badge>
            <ChevronDown className="size-4 text-muted-foreground transition-transform group-open:rotate-180" aria-hidden />
          </span>
        </summary>

        <div className="mt-3 space-y-3 rounded-lg bg-secondary/50 p-3 text-xs">
          <div>
            <p className="font-medium text-muted-foreground">Rule</p>
            <p className="mt-0.5 leading-relaxed">{signal.rule}</p>
          </div>
          <div>
            <p className="font-medium text-muted-foreground">Evidence</p>
            {evidence.length === 0 ? (
              <p className="mt-0.5 text-muted-foreground">No evidence available for this signal.</p>
            ) : (
              <ul className="mt-1.5 space-y-2">
                {evidence.map((item) => (
                  <li key={item.id}>
                    <p>
                      {item.label}: <span className="tabular font-semibold">{formatEvidenceValue(item.value)}</span>
                    </p>
                    <p className="font-mono text-[11px] text-muted-foreground">
                      {item.source} · GET /{item.endpoint} · {item.field}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </details>
    </li>
  );
}

export function SignalsPanel({ signals, evidence }: { signals: Signal[]; evidence: Evidence[] }) {
  const evidenceById = new Map(evidence.map((item) => [item.id, item]));
  const sorted = [...signals].sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status));
  const counts = ORDER.map((status) => ({ status, count: signals.filter((s) => s.status === status).length })).filter(
    ({ count }) => count > 0,
  );

  return (
    <Panel
      title="Risk signals"
      description="Deterministic rules over CoinGecko data. Each signal shows its rule and evidence. Not an audit or investment advice."
      action={
        <div className="flex flex-wrap justify-end gap-1.5">
          {counts.map(({ status, count }) => (
            <Badge key={status} tone={STATUS[status].tone}>
              {count} {STATUS[status].label.toLowerCase()}
            </Badge>
          ))}
        </div>
      }
    >
      <ul className="divide-y divide-border">
        {sorted.map((signal) => (
          <SignalRow key={signal.id} signal={signal} evidenceById={evidenceById} />
        ))}
      </ul>
    </Panel>
  );
}
