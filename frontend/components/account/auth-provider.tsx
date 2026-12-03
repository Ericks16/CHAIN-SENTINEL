"use client";

import { useWallet } from "@solana/wallet-adapter-react";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { ApiError, authChallenge, authLogout, authMe, authVerify } from "@/services/api-client";

export type AuthStatus = "checking" | "signed_out" | "signing_in" | "signed_in";

interface AuthContextValue {
  status: AuthStatus;
  /** Wallet address of the signed-in session (not necessarily the currently connected wallet). */
  address: string | null;
  error: string | null;
  signIn: () => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function toBase64(bytes: Uint8Array): string {
  let binary = "";
  bytes.forEach((byte) => (binary += String.fromCharCode(byte)));
  return btoa(binary);
}

/**
 * Wallet sign-in. The user signs a plain-text message issued by our server. No transaction is created or
 * sent, no funds move, and private keys never leave the wallet. The session is an httpOnly cookie.
 */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const { publicKey, signMessage, disconnect } = useWallet();
  const [status, setStatus] = useState<AuthStatus>("checking");
  const [address, setAddress] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    authMe(controller.signal)
      .then((me) => {
        setAddress(me.address);
        setStatus("signed_in");
      })
      .catch((caught: unknown) => {
        if (caught instanceof DOMException && caught.name === "AbortError") return;
        setStatus("signed_out");
      });
    return () => controller.abort();
  }, []);

  const signIn = useCallback(async () => {
    setError(null);
    if (!publicKey || !signMessage) {
      setError(
        publicKey
          ? "This wallet cannot sign messages. Try another wallet."
          : "Connect a wallet first.",
      );
      return;
    }
    setStatus("signing_in");
    try {
      const walletAddress = publicKey.toBase58();
      const challenge = await authChallenge(walletAddress);
      const signature = await signMessage(new TextEncoder().encode(challenge.message));
      const me = await authVerify(walletAddress, challenge.nonce, toBase64(signature));
      setAddress(me.address);
      setStatus("signed_in");
    } catch (caught) {
      setStatus("signed_out");
      // Wallets reject with various errors when the user cancels; keep the message short and non-technical.
      setError(caught instanceof ApiError ? caught.message : "Sign-in was cancelled or failed. Please try again.");
    }
  }, [publicKey, signMessage]);

  const signOut = useCallback(async () => {
    try {
      await authLogout();
    } finally {
      setAddress(null);
      setStatus("signed_out");
      await disconnect().catch(() => undefined);
    }
  }, [disconnect]);

  const value = useMemo(() => ({ status, address, error, signIn, signOut }), [status, address, error, signIn, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
