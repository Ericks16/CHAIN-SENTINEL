"use client";

import { useWallet } from "@solana/wallet-adapter-react";
import { LogOut, ShieldCheck, Wallet } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { shortenAddress } from "@/lib/format";

import { useAuth } from "./auth-provider";

const PHANTOM_URL = "https://phantom.app/download";

/** Connect → sign a message → signed in. Shows exactly what each step does and never asks for a transaction. */
export function WalletMenu() {
  const { status, address, error, signIn, signOut } = useAuth();
  const { wallets, wallet, connected, connecting, select, connect } = useWallet();
  const [picking, setPicking] = useState(false);

  const detected = wallets.filter((entry) => entry.readyState === "Installed");

  async function choose(name: (typeof wallets)[number]["adapter"]["name"]) {
    select(name);
    setPicking(false);
    // `select` updates state asynchronously; connect on the next tick once the adapter is selected.
    setTimeout(() => void connect().catch(() => undefined), 0);
  }

  if (status === "checking") {
    return <p className="px-3 text-xs text-muted-foreground">Checking session…</p>;
  }

  if (status === "signed_in" && address) {
    return (
      <div className="space-y-2 px-1">
        <p className="flex items-center gap-2 px-2 text-xs text-muted-foreground">
          <ShieldCheck className="size-3.5 text-primary" aria-hidden />
          Signed in <span className="font-mono text-foreground">{shortenAddress(address, 4)}</span>
        </p>
        <Button variant="outline" size="sm" className="w-full justify-start" onClick={() => void signOut()}>
          <LogOut aria-hidden /> Sign out
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-2 px-1">
      {!connected ? (
        <>
          <Button size="sm" className="w-full justify-start" onClick={() => setPicking((open) => !open)} disabled={connecting}>
            <Wallet aria-hidden /> {connecting ? "Connecting…" : "Connect wallet"}
          </Button>
          {picking && (
            <div className="rounded-lg border border-border bg-card p-2 text-xs">
              {detected.length > 0 ? (
                <ul className="space-y-1">
                  {detected.map((entry) => (
                    <li key={entry.adapter.name}>
                      <button
                        type="button"
                        onClick={() => void choose(entry.adapter.name)}
                        className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left hover:bg-secondary"
                      >
                        {/* eslint-disable-next-line @next/next/no-img-element -- wallet-provided icon (data URI) */}
                        <img src={entry.adapter.icon} alt="" className="size-5 rounded" />
                        {entry.adapter.name}
                      </button>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="px-1 py-1 leading-relaxed text-muted-foreground">
                  No Solana wallet detected in this browser.{" "}
                  <a href={PHANTOM_URL} target="_blank" rel="noopener noreferrer" className="text-primary underline">
                    Install Phantom
                  </a>
                  , then reload.
                </p>
              )}
            </div>
          )}
        </>
      ) : (
        <>
          <p className="px-2 text-xs text-muted-foreground">
            {wallet?.adapter.name} connected. Sign a message to prove you own it.
          </p>
          <Button size="sm" className="w-full justify-start" onClick={() => void signIn()} disabled={status === "signing_in"}>
            <ShieldCheck aria-hidden /> {status === "signing_in" ? "Waiting for signature…" : "Sign in"}
          </Button>
          <p className="px-2 text-[11px] leading-relaxed text-muted-foreground">
            Signing a message is free. It cannot move funds or approve anything.
          </p>
        </>
      )}
      {error && (
        <p role="alert" className="px-2 text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
