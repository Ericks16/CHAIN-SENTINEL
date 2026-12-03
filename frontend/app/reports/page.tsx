import type { Metadata } from "next";
import { Suspense } from "react";

import { ReportsView } from "@/components/account/reports-view";
import { PageHeader } from "@/components/shared/page-header";

export const metadata: Metadata = { title: "Reports" };

export default function ReportsPage() {
  return (
    <>
      <PageHeader
        title="Reports"
        description="Your saved AI investigations: the risk index, audited findings, signals and evidence graph, exactly as they were at the time."
      />
      <Suspense>
        <ReportsView />
      </Suspense>
    </>
  );
}
