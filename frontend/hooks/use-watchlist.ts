"use client";

import { useCallback, useEffect, useState } from "react";

import { useAuth } from "@/components/account/auth-provider";
import {
  ApiError,
  addToWatchlist,
  fetchAlerts,
  fetchWatchlist,
  markAlertsRead,
  refreshWatchlist,
  removeFromWatchlist,
} from "@/services/api-client";
import type { AlertsSummary, RefreshResult, WatchlistItem } from "@/types/api";

interface WatchlistState {
  items: WatchlistItem[] | null;
  alerts: AlertsSummary | null;
  loading: boolean;
  error: string | null;
}

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
}

/** Watchlist + alerts of the signed-in wallet. Does nothing (and loads nothing) when signed out. */
export function useWatchlist() {
  const { status } = useAuth();
  const signedIn = status === "signed_in";
  const [state, setState] = useState<WatchlistState>({ items: null, alerts: null, loading: false, error: null });

  const reload = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const [items, alerts] = await Promise.all([fetchWatchlist(), fetchAlerts()]);
      setState({ items, alerts, loading: false, error: null });
    } catch (error) {
      setState((s) => ({ ...s, loading: false, error: messageOf(error) }));
    }
  }, []);

  useEffect(() => {
    if (signedIn) void reload();
    else setState({ items: null, alerts: null, loading: false, error: null });
  }, [signedIn, reload]);

  const add = useCallback(
    async (address: string): Promise<string | null> => {
      try {
        await addToWatchlist(address);
        await reload();
        return null;
      } catch (error) {
        return messageOf(error);
      }
    },
    [reload],
  );

  const remove = useCallback(
    async (address: string): Promise<string | null> => {
      try {
        await removeFromWatchlist(address);
        await reload();
        return null;
      } catch (error) {
        return messageOf(error);
      }
    },
    [reload],
  );

  const refresh = useCallback(async (): Promise<RefreshResult | string> => {
    try {
      const result = await refreshWatchlist();
      await reload();
      return result;
    } catch (error) {
      return messageOf(error);
    }
  }, [reload]);

  const markRead = useCallback(async () => {
    try {
      await markAlertsRead();
      await reload();
    } catch (error) {
      setState((s) => ({ ...s, error: messageOf(error) }));
    }
  }, [reload]);

  return { ...state, signedIn, reload, add, remove, refresh, markRead };
}
