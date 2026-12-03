import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { InvestigateView } from "@/components/token/investigate-view";

export const metadata: Metadata = { title: "Investigate" };

export default function InvestigatePage() {
  return (
    <>
      <PageHeader
        title="Token Explorer"
        description="Look up any Solana token by mint address and review its market, liquidity, holder and security data as reported by CoinGecko."
      />
      <Suspense>
        <InvestigateView />
      </Suspense>
    </>
  );
}
