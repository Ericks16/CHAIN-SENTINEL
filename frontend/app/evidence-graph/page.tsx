import type { Metadata } from "next";

import { PageHeader } from "@/components/shared/page-header";
import { EvidenceGraphExplorer } from "@/components/token/evidence-graph-explorer";

export const metadata: Metadata = { title: "Evidence Graph" };

export default function EvidenceGraphPage() {
  return (
    <>
      <PageHeader
        title="Evidence Graph"
        description="See how each signal and AI finding is tied to the exact CoinGecko data that supports it."
      />
      <EvidenceGraphExplorer />
    </>
  );
}
