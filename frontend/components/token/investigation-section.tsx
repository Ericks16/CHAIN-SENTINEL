"use client";

import { useInvestigation } from "@/hooks/use-investigation";
import type { TokenAnalysis } from "@/types/api";

import { EvidenceGraphPanel } from "./evidence-graph-panel";
import { InvestigationPanel } from "./investigation-panel";

/** AI investigation + the evidence graph that grows with its verified findings. */
export function InvestigationSection({ analysis }: { analysis: TokenAnalysis }) {
  const { state, run } = useInvestigation(analysis.profile.address);
  const report = state.status === "success" ? state.report : null;

  return (
    <>
      <InvestigationPanel state={state} onRun={() => void run()} />
      <EvidenceGraphPanel analysis={analysis} report={report} />
    </>
  );
}
