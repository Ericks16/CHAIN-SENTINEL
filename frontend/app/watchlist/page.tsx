import type { Metadata } from "next";

import { WatchlistView } from "@/components/account/watchlist-view";
import { PageHeader } from "@/components/shared/page-header";

export const metadata: Metadata = { title: "Watchlist" };

export default function WatchlistPage() {
  return (
    <>
      <PageHeader
        title="Watchlist"
        description="Track tokens and get alerted when their risk signals change. Checks run when you ask for them; there is no background monitoring."
      />
      <WatchlistView />
    </>
  );
}
