import { Panel } from "@/components/shared/panel";
import { cn } from "@/lib/utils";
import type { RiskIndex, RiskLevel, SignalStatus } from "@/types/api";

const LEVEL: Record<RiskLevel, { label: string; text: string; bar: string }> = {
  low: { label: "Low risk", text: "text-primary", bar: "bg-primary" },
  moderate: { label: "Moderate risk", text: "text-warning", bar: "bg-warning" },
  elevated: { label: "Elevated risk", text: "text-[#f08a4b]", bar: "bg-[#f08a4b]" },
  high: { label: "High risk", text: "text-destructive", bar: "bg-destructive" },
  insufficient_data: { label: "Not enough data", text: "text-muted-foreground", bar: "bg-muted-foreground" },
};

const STATUS_LABEL: Record<SignalStatus, string> = { ok: "clear", caution: "caution", risk: "risk", unknown: "unknown" };

export function RiskIndexPanel({ index, signalTitles }: { index: RiskIndex; signalTitles: Record<string, string> }) {
  const level = LEVEL[index.level];
  const scored = index.score !== null;

  return (
    <Panel
      title="Sentinel Risk Index"
      description="0 = lowest risk, 100 = highest. A transparent weighted sum of the signals below; no AI involved."
    >
      <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
        <div className="shrink-0">
          <p className={cn("tabular text-5xl font-semibold tracking-tight", level.text)}>
            {scored ? index.score : "—"}
            {scored && <span className="text-xl text-muted-foreground"> / 100</span>}
          </p>
          <p className={cn("mt-1 text-sm font-medium", level.text)}>{level.label}</p>
        </div>

        <div className="min-w-0 flex-1">
          <div
            className="relative h-2.5 overflow-hidden rounded-full bg-secondary"
            role="meter"
            aria-label="Sentinel Risk Index"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={index.score ?? undefined}
          >
            {scored && <div className={cn("h-full rounded-full", level.bar)} style={{ width: `${index.score}%` }} />}
          </div>
          <div className="mt-1.5 flex justify-between text-[11px] text-muted-foreground">
            <span>0</span>
            <span>25</span>
            <span>50</span>
            <span>75</span>
            <span>100</span>
          </div>
          <p className="mt-3 text-xs text-muted-foreground">
            Data coverage <span className="tabular text-foreground">{index.coverage_pct}%</span>
            {index.level === "insufficient_data"
              ? ": below 50%, so no score is given rather than guessing."
              : ". Signals with unknown data are excluded, not penalised."}
          </p>
        </div>
      </div>

      <details className="group mt-5 border-t border-border pt-4">
        <summary className="cursor-pointer list-none text-xs font-medium text-muted-foreground hover:text-foreground [&::-webkit-details-marker]:hidden">
          How this score was computed
        </summary>
        <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{index.method}</p>
        <ul className="mt-3 grid gap-x-8 gap-y-1.5 text-xs sm:grid-cols-2">
          {index.contributions.map((c) => (
            <li key={c.signal_id} className="flex items-center justify-between gap-3">
              <span>{signalTitles[c.signal_id] ?? c.signal_id}</span>
              <span className="tabular text-muted-foreground">
                {STATUS_LABEL[c.status]} · weight {c.weight} · <span className="text-foreground">+{c.points}</span>
              </span>
            </li>
          ))}
        </ul>
      </details>
    </Panel>
  );
}
