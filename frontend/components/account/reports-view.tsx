"use client";

import { ArrowLeft, FileText, Loader2, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { EmptyState } from "@/components/shared/empty-state";
import { Panel } from "@/components/shared/panel";
import { RiskBadge } from "@/components/shared/risk-badge";
import { Button } from "@/components/ui/button";
import { EvidenceGraphPanel } from "@/components/token/evidence-graph-panel";
import { ReportBody } from "@/components/token/investigation-panel";
import { RiskIndexPanel } from "@/components/token/risk-index-panel";
import { SignalsPanel } from "@/components/token/signals-panel";
import { formatDateTime, shortenAddress } from "@/lib/format";
import { ApiError, deleteReport, fetchReport, fetchReports } from "@/services/api-client";
import type { ReportRecord, ReportSummary } from "@/types/api";

import { RequireSignIn } from "./require-sign-in";

type Loaded<T> = { status: "loading" } | { status: "ready"; data: T } | { status: "error"; message: string };

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
}

function ReportList() {
  const [state, setState] = useState<Loaded<ReportSummary[]>>({ status: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    fetchReports(controller.signal)
      .then((data) => setState({ status: "ready", data }))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setState({ status: "error", message: errorMessage(error) });
      });
    return () => controller.abort();
  }, []);

  async function remove(id: string) {
    try {
      await deleteReport(id);
      setState((current) =>
        current.status === "ready" ? { status: "ready", data: current.data.filter((report) => report.id !== id) } : current,
      );
    } catch (error) {
      setState({ status: "error", message: errorMessage(error) });
    }
  }

  return (
    <Panel
      title="Saved investigations"
      description="Every AI investigation you run while signed in is saved here with its evidence, so you can revisit it as it was."
    >
      {state.status === "loading" && <p className="text-sm text-muted-foreground">Loading…</p>}
      {state.status === "error" && (
        <p role="alert" className="text-sm text-destructive">
          {state.message}
        </p>
      )}
      {state.status === "ready" &&
        (state.data.length === 0 ? (
          <EmptyState
            icon={FileText}
            title="No saved investigations yet"
            description="Open a token in Investigate and press “Run AI investigation” while signed in."
          >
            <Button render={<Link href="/investigate" />} nativeButton={false} size="sm" className="mt-2">
              Investigate a token
            </Button>
          </EmptyState>
        ) : (
          <ul className="-my-2 divide-y divide-border">
            {state.data.map((report) => (
              <li key={report.id} className="flex items-center gap-3 py-3">
                <Link href={`/reports?id=${encodeURIComponent(report.id)}`} className="min-w-0 flex-1 hover:text-primary">
                  <span className="block truncate text-sm font-medium">{report.name ?? shortenAddress(report.token_address)}</span>
                  <span className="block text-xs text-muted-foreground">
                    {report.symbol ?? "—"} · {formatDateTime(report.created_at)} ·{" "}
                    {report.agent_status === "not_configured" ? "deterministic only" : `AI ${report.agent_status}`}
                  </span>
                </Link>
                <RiskBadge score={report.risk_score} level={report.risk_level} />
                <Button variant="ghost" size="icon-sm" aria-label="Delete report" onClick={() => void remove(report.id)}>
                  <Trash2 aria-hidden />
                </Button>
              </li>
            ))}
          </ul>
        ))}
    </Panel>
  );
}

function ReportDetail({ id }: { id: string }) {
  const router = useRouter();
  const [state, setState] = useState<Loaded<ReportRecord>>({ status: "loading" });
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetchReport(id, controller.signal)
      .then((data) => setState({ status: "ready", data }))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setState({ status: "error", message: errorMessage(error) });
      });
    return () => controller.abort();
  }, [id]);

  async function remove() {
    setDeleting(true);
    try {
      await deleteReport(id);
      router.push("/reports");
    } catch (error) {
      setDeleting(false);
      setState({ status: "error", message: errorMessage(error) });
    }
  }

  const back = (
    <Link href="/reports" className="inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-primary">
      <ArrowLeft className="size-3.5" aria-hidden /> All reports
    </Link>
  );

  if (state.status === "loading") return <p className="text-sm text-muted-foreground">Loading report…</p>;
  if (state.status === "error") {
    return (
      <div className="space-y-4">
        {back}
        <p role="alert" className="rounded-lg bg-destructive/10 px-4 py-3 text-sm text-destructive">
          {state.message}
        </p>
      </div>
    );
  }

  const { summary, analysis, report } = state.data;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {back}
        <Button variant="outline" size="sm" onClick={() => void remove()} disabled={deleting}>
          {deleting ? <Loader2 className="animate-spin" aria-hidden /> : <Trash2 aria-hidden />} Delete report
        </Button>
      </div>
      <div>
        <h2 className="text-xl font-semibold tracking-tight">
          {summary.name ?? shortenAddress(summary.token_address)} <span className="text-muted-foreground">{summary.symbol}</span>
        </h2>
        <p className="mt-1 text-xs text-muted-foreground">
          Snapshot from {formatDateTime(summary.created_at)} ·{" "}
          <Link href={`/investigate?address=${encodeURIComponent(summary.token_address)}`} className="text-primary hover:underline">
            analyze the token again with live data
          </Link>
        </p>
      </div>
      {analysis.risk_index && (
        <RiskIndexPanel
          index={analysis.risk_index}
          signalTitles={Object.fromEntries(analysis.signals.map((signal) => [signal.id, signal.title]))}
        />
      )}
      <Panel title="AI investigation" description="Exactly as it was produced and audited at the time.">
        <ReportBody report={report} />
      </Panel>
      <SignalsPanel signals={analysis.signals} evidence={analysis.evidence} />
      <EvidenceGraphPanel analysis={analysis} report={report} />
    </div>
  );
}

export function ReportsView() {
  const id = useSearchParams().get("id");
  return <RequireSignIn feature="saved reports">{id ? <ReportDetail id={id} /> : <ReportList />}</RequireSignIn>;
}
