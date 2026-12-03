"use client";

import { useSearchParams } from "next/navigation";

import { TokenExplorer } from "./token-explorer";

export function InvestigateView() {
  const address = useSearchParams().get("address") ?? undefined;
  // Remount when the deep-linked address changes so the form and analysis restart cleanly.
  return <TokenExplorer key={address ?? "empty"} initialAddress={address} />;
}
