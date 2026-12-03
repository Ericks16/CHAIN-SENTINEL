"use client";

import { Bot, Loader2, ShieldAlert, ShieldCheck } from "lucide-react";
import Link from "next/link";

import { Panel } from "@/components/shared/panel";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { InvestigationState } from "@/hooks/use-investigation";
import type { AgentName, Finding, InvestigationReport } from "@/types/api";

const AGENT_LABEL: Record<AgentName, string> = {
  security_analyst: "Security analyst",
  market_analyst: "Market analyst",
};
const CONFIDENCE_TONE: Record<Finding["confidence"], BadgeTone> = { high: "positive", medium: "neutral", low: "warning" };

function EvidenceChips({ ids }: { ids: string[] }) {
  return (
    <span className="mt-2 flex flex-wrap gap-1.5">
      {ids.map((id) => (
        <code key={id} className="rounded bg-secondary px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
          {id}
        </code>
      ))}
    </span>
  );
}

function FindingItem({ finding }: { finding: Finding }) {
  const rejected = finding.audit.status === "rejected";
  return (
    <li className="py-3 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-center gap-2">
        <Badge>{AGENT_LABEL[finding.agent]}</Badge>
        <Badge tone={CONFIDENCE_TONE[finding.confidence]}>{finding.confidence} confidence</Badge>
        {rejected ? (
          <Badge tone="negative">
            <ShieldAlert aria-hidden /> Rejected by auditor
          </Badge>
        ) : (
          <Badge tone="positive">
            <ShieldCheck aria-hidden /> Verified by auditor
          </Badge>
        )}
      </div>
      <p className={rejected ? "mt-2 text-sm text-muted-foreground line-through decoration-muted-foreground/40" : "mt-2 text-sm"}>
        {finding.claim}
      </p>
      <EvidenceChips ids={finding.evidence_ids} />
      {rejected && (
        <ul className="mt-2 list-disc space-y-0.5 pl-4 text-xs text-destructive">
          {finding.audit.reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}
    </li>
  );
}

export function ReportBody({ report }: { report: InvestigationReport }) {
  return (
    <div className="space-y-5">
      {report.status_message && (
        <p
          className={
            report.agent_status === "completed"
              ? "rounded-lg bg-secondary px-3 py-2 text-xs text-muted-foreground"
              : "rounded-lg bg-warning/10 px-3 py-2 text-xs leading-relaxed text-warning"
          }
          role="status"
        >
          {report.status_message}
        </p>
      )}

      <div>
        <p className="flex items-center gap-2 text-xs text-muted-foreground">
          Summary
          <Badge>{report.summary_source === "llm" ? `AI · ${report.model}` : "Deterministic"}</Badge>
        </p>
        <p className="mt-1.5 text-sm leading-relaxed">{report.summary}</p>
      </div>

      {report.findings.length > 0 && (
        <div>
          <p className="text-xs text-muted-foreground">Findings (every claim cites evidence and passed the audit)</p>
          <ul className="mt-2 divide-y divide-border">
            {report.findings.map((finding) => (
              <FindingItem key={finding.id} finding={finding} />
            ))}
          </ul>
        </div>
      )}

      {report.rejected_findings.length > 0 && (
        <details className="rounded-lg border border-dashed border-border px-4 py-3">
          <summary className="cursor-pointer list-none text-xs font-medium text-muted-foreground [&::-webkit-details-marker]:hidden">
            {report.rejected_findings.length} statement(s) filtered out by the auditor
          </summary>
          <ul className="mt-3 divide-y divide-border">
            {report.rejected_findings.map((finding) => (
              <FindingItem key={finding.id} finding={finding} />
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

export function InvestigationPanel({ state, onRun }: { state: InvestigationState; onRun: () => void }) {
  const loading = state.status === "loading";

  return (
    <Panel
      title="AI investigation"
      description="Specialist agents (LangGraph + Gemini) interpret the evidence; an auditor filters anything not grounded in it."
      action={
        <Button size="sm" onClick={onRun} disabled={loading}>
          {loading ? <Loader2 className="animate-spin" aria-hidden /> : <Bot aria-hidden />}
          {state.status === "success" ? "Run again" : "Run AI investigation"}
        </Button>
      }
    >
      {state.status === "idle" && (
        <p className="text-sm text-muted-foreground">
          Not run yet. It starts only when you press the button, since it can call a paid model.
        </p>
      )}
      {state.status === "loading" && (
        <p className="text-sm text-muted-foreground" role="status">
          Agents are analyzing the evidence and the auditor is checking their output…
        </p>
      )}
      {state.status === "error" && (
        <p className="text-sm text-destructive" role="alert">
          {state.message}
        </p>
      )}
      {state.status === "success" && (
        <>
          <ReportBody report={state.report} />
          <p className="mt-5 border-t border-border pt-3 text-xs text-muted-foreground">
            {state.report.saved_report_id ? (
              <>
                Saved to your reports.{" "}
                <Link href={`/reports?id=${encodeURIComponent(state.report.saved_report_id)}`} className="text-primary hover:underline">
                  Open it
                </Link>
              </>
            ) : (
              "Not saved. Sign in with your wallet to keep investigations in Reports."
            )}
          </p>
        </>
      )}
    </Panel>
  );
}
