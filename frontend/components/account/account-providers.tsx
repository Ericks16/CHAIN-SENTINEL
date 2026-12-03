"use client";

import type { Adapter } from "@solana/wallet-adapter-base";
import { WalletProvider } from "@solana/wallet-adapter-react";

import { AuthProvider } from "./auth-provider";

// Wallets that follow the Wallet Standard (Phantom, Solflare, Backpack...) are detected automatically,
// so no wallet-specific packages are needed. The list must be a stable reference.
const NO_EXTRA_WALLETS: Adapter[] = [];

export function AccountProviders({ children }: { children: React.ReactNode }) {
  return (
    <WalletProvider wallets={NO_EXTRA_WALLETS} autoConnect>
      <AuthProvider>{children}</AuthProvider>
    </WalletProvider>
  );
}
