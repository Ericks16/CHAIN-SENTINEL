"use client";

import { useEffect } from "react";

import { WatchButton } from "@/components/account/watch-button";
import { useTokenAnalysis } from "@/hooks/use-token-analysis";

import { AnalysisError } from "./analysis-error";
import { AnalysisSkeleton } from "./analysis-skeleton";
import { DataSources } from "./data-sources";
import { HoldersPanel } from "./holders-panel";
import { InvestigationSection } from "./investigation-section";
import { LiquidityPanel } from "./liquidity-panel";
import { MarketPanel } from "./market-panel";
import { PriceChartPanel } from "./price-chart-panel";
import { RiskIndexPanel } from "./risk-index-panel";
import { SecurityPanel } from "./security-panel";
import { SignalsPanel } from "./signals-panel";
import { TokenHeader } from "./token-header";
import { TokenSearchForm } from "./token-search-form";

export function TokenExplorer({ initialAddress }: { initialAddress?: string }) {
  const { state, analyze } = useTokenAnalysis();

  // Deep links from the dashboard (?address=...) run the analysis on arrival. No "already ran"
  // guard on purpose: React may unmount/remount effects (Strict Mode, Activity), which aborts the
  // in-flight request, and analyze() safely supersedes any previous one.
  useEffect(() => {
    if (initialAddress) void analyze(initialAddress);
  }, [initialAddress, analyze]);

  return (
    <div className="space-y-7">
      <TokenSearchForm
        initialAddress={initialAddress}
        loading={state.status === "loading"}
        onSubmit={(address) => void analyze(address)}
      />

      {state.status === "loading" && <AnalysisSkeleton />}
      {state.status === "error" && <AnalysisError code={state.code} message={state.message} />}
      {state.status === "success" && (
        <div className="space-y-5">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <TokenHeader profile={state.data.profile} fetchedAt={state.data.fetched_at} />
            <WatchButton address={state.data.profile.address} />
          </div>
          {state.data.risk_index && (
            <RiskIndexPanel
              index={state.data.risk_index}
              signalTitles={Object.fromEntries(state.data.signals.map((s) => [s.id, s.title]))}
            />
          )}
          <MarketPanel market={state.data.market} pool={state.data.top_pool} />
          <PriceChartPanel address={state.data.profile.address} />
          <SignalsPanel signals={state.data.signals} evidence={state.data.evidence} />
          <InvestigationSection key={state.data.profile.address} analysis={state.data} />
          <div className="grid gap-5 lg:grid-cols-2">
            <LiquidityPanel pool={state.data.top_pool} poolCount={state.data.pool_count} market={state.data.market} />
            <HoldersPanel holders={state.data.holders} />
          </div>
          <SecurityPanel security={state.data.security} />
          <DataSources sources={state.data.sources} />
        </div>
      )}
    </div>
  );
}
