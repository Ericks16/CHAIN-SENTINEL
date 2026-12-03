import type { Metadata } from "next";

import { ServiceStatusPanel } from "@/components/dashboard/service-status-panel";
import { PageHeader } from "@/components/shared/page-header";

export const metadata: Metadata = { title: "Settings" };

export default function SettingsPage() {
  return (
    <>
      <PageHeader
        title="Settings"
        description="API credentials are configured on the backend through environment variables and are never exposed to the browser."
      />
      <div className="max-w-2xl">
        <ServiceStatusPanel />
      </div>
    </>
  );
}
