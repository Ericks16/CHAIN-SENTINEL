import type { Edge, Node } from "@xyflow/react";

import type { Evidence, InvestigationReport, Signal, SignalStatus, TokenAnalysis } from "@/types/api";

const COLUMN_X = { token: 0, signal: 300, evidence: 640, finding: 1010 } as const;
const ROW = { signal: 84, evidence: 72, finding: 110 } as const;

const STATUS_COLOR: Record<SignalStatus, string> = {
  ok: "#28d17c",
  caution: "#f5b84b",
  risk: "#f0616d",
  unknown: "#8b9aa9",
};
const BASE_STYLE = {
  background: "#111923",
  color: "#f4f7fa",
  borderRadius: 10,
  fontSize: 12,
  padding: 10,
  width: 250,
  textAlign: "left" as const,
};

function centered(count: number, row: number): (index: number) => number {
  const offset = ((count - 1) * row) / 2;
  return (index) => index * row - offset;
}

function evidenceLabel(evidence: Evidence): string {
  const value = evidence.value === null ? "—" : String(evidence.value);
  return `${evidence.label}: ${value}`;
}

/**
 * Deterministic layered layout: token -> signals -> evidence -> findings.
 * Evidence appears only when something (a signal or a verified finding) relies on it.
 */
export function buildEvidenceGraph(
  analysis: TokenAnalysis,
  report: InvestigationReport | null,
): { nodes: Node[]; edges: Edge[] } {
  const findings = report?.findings ?? [];
  const nodes: Node[] = [];
  const edges: Edge[] = [];

  const usedEvidenceIds = new Set<string>([
    ...analysis.signals.flatMap((s) => s.evidence_ids),
    ...findings.flatMap((f) => f.evidence_ids),
  ]);
  const evidence = analysis.evidence.filter((e) => usedEvidenceIds.has(e.id));

  nodes.push({
    id: "token",
    position: { x: COLUMN_X.token, y: 0 },
    data: { label: `${analysis.profile.symbol ?? "Token"} · Solana` },
    style: { ...BASE_STYLE, width: 200, border: "1px solid #28d17c", fontWeight: 600 },
    sourcePosition: "right" as Node["sourcePosition"],
    targetPosition: "left" as Node["targetPosition"],
  });

  const signalY = centered(analysis.signals.length, ROW.signal);
  analysis.signals.forEach((signal: Signal, index) => {
    nodes.push({
      id: `signal:${signal.id}`,
      position: { x: COLUMN_X.signal, y: signalY(index) },
      data: { label: `${signal.title} · ${signal.status}` },
      style: { ...BASE_STYLE, border: `1px solid ${STATUS_COLOR[signal.status]}` },
      sourcePosition: "right" as Node["sourcePosition"],
      targetPosition: "left" as Node["targetPosition"],
    });
    edges.push({ id: `token-${signal.id}`, source: "token", target: `signal:${signal.id}`, style: { stroke: "#2b3a48" } });
    for (const evidenceId of signal.evidence_ids) {
      edges.push({
        id: `${signal.id}-${evidenceId}`,
        source: `signal:${signal.id}`,
        target: `evidence:${evidenceId}`,
        style: { stroke: STATUS_COLOR[signal.status], opacity: 0.7 },
      });
    }
  });

  const evidenceY = centered(evidence.length, ROW.evidence);
  evidence.forEach((item, index) => {
    nodes.push({
      id: `evidence:${item.id}`,
      position: { x: COLUMN_X.evidence, y: evidenceY(index) },
      data: { label: evidenceLabel(item) },
      style: { ...BASE_STYLE, background: "#18232d", border: "1px solid rgba(255,255,255,0.12)", fontSize: 11 },
      sourcePosition: "right" as Node["sourcePosition"],
      targetPosition: "left" as Node["targetPosition"],
    });
  });

  const findingY = centered(findings.length, ROW.finding);
  findings.forEach((finding, index) => {
    nodes.push({
      id: `finding:${finding.id}`,
      position: { x: COLUMN_X.finding, y: findingY(index) },
      data: { label: finding.claim },
      style: { ...BASE_STYLE, width: 280, border: "1px dashed #28d17c", fontSize: 11 },
      targetPosition: "left" as Node["targetPosition"],
    });
    for (const evidenceId of finding.evidence_ids) {
      edges.push({
        id: `${finding.id}-${evidenceId}`,
        source: `evidence:${evidenceId}`,
        target: `finding:${finding.id}`,
        animated: true,
        style: { stroke: "#28d17c" },
      });
    }
  });

  return { nodes, edges };
}
