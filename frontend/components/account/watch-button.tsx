"use client";

import { Eye, EyeOff, Loader2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { useWatchlist } from "@/hooks/use-watchlist";

import { useAuth } from "./auth-provider";

export function WatchButton({ address }: { address: string }) {
  const { status } = useAuth();
  const { items, add, remove } = useWatchlist();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (status !== "signed_in") {
    return <p className="text-xs text-muted-foreground">Sign in with your wallet to watch this token.</p>;
  }

  const watched = items?.some((item) => item.token_address === address) ?? false;

  async function toggle() {
    setBusy(true);
    setError(null);
    const failure = watched ? await remove(address) : await add(address);
    setBusy(false);
    setError(failure);
  }

  return (
    <div className="flex flex-col items-start gap-1">
      <Button variant={watched ? "outline" : "default"} size="sm" onClick={() => void toggle()} disabled={busy || items === null}>
        {busy ? <Loader2 className="animate-spin" aria-hidden /> : watched ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
        {watched ? "Stop watching" : "Watch"}
      </Button>
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
