import { ActivitySummary } from "@/components/dashboard/activity-summary";
import { RecentInvestigationsPanel } from "@/components/dashboard/recent-investigations-panel";
import { ServiceStatusPanel } from "@/components/dashboard/service-status-panel";
import { WatchlistPanel } from "@/components/dashboard/watchlist-panel";
import { PageHeader } from "@/components/shared/page-header";

export default function OverviewPage() {
  return (
    <>
      <PageHeader
        title="Overview"
        description="Investigate Solana tokens with evidence-first intelligence. Every number on this screen comes from a live source or is left blank."
      />
      <div className="space-y-5">
        <ActivitySummary />
        <div className="grid gap-5 lg:grid-cols-5">
          <div className="lg:col-span-3">
            <RecentInvestigationsPanel />
          </div>
          <div className="space-y-5 lg:col-span-2">
            <ServiceStatusPanel />
            <WatchlistPanel />
          </div>
        </div>
      </div>
    </>
  );
}
