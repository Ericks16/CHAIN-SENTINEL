"use client";

import { Wallet } from "lucide-react";

import { EmptyState } from "@/components/shared/empty-state";
import { Panel } from "@/components/shared/panel";
import { Skeleton } from "@/components/ui/skeleton";

import { useAuth } from "./auth-provider";

/** Renders children only for a signed-in wallet; otherwise explains what signing in unlocks. */
export function RequireSignIn({ feature, children }: { feature: string; children: React.ReactNode }) {
  const { status } = useAuth();

  if (status === "checking") return <Skeleton className="h-40 w-full" />;
  if (status !== "signed_in") {
    return (
      <Panel title="Sign in required">
        <EmptyState
          icon={Wallet}
          title={`Sign in to use ${feature}`}
          description="Connect your Solana wallet from the sidebar and sign a free message. It proves you own the wallet and never moves funds. Your data is tied to that wallet address only."
        />
      </Panel>
    );
  }
  return <>{children}</>;
}
