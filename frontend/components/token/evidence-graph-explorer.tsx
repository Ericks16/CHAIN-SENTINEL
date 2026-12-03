"use client";

import { useTokenAnalysis } from "@/hooks/use-token-analysis";

import { AnalysisError } from "./analysis-error";
import { AnalysisSkeleton } from "./analysis-skeleton";
import { InvestigationSection } from "./investigation-section";
import { TokenHeader } from "./token-header";
import { TokenSearchForm } from "./token-search-form";

/** Graph-first view: look up a token, then explore how its signals and findings trace back to evidence. */
export function EvidenceGraphExplorer() {
  const { state, analyze } = useTokenAnalysis();

  return (
    <div className="space-y-7">
      <TokenSearchForm loading={state.status === "loading"} onSubmit={(address) => void analyze(address)} />
      {state.status === "loading" && <AnalysisSkeleton />}
      {state.status === "error" && <AnalysisError code={state.code} message={state.message} />}
      {state.status === "success" && (
        <div className="space-y-5">
          <TokenHeader profile={state.data.profile} fetchedAt={state.data.fetched_at} />
          <InvestigationSection key={state.data.profile.address} analysis={state.data} />
        </div>
      )}
    </div>
  );
}
