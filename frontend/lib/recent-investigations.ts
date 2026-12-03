import { useSyncExternalStore } from "react";

/** Real lookups the user performed in this browser. Stored locally; replaced by Supabase once auth exists. */
export interface RecentInvestigation {
  address: string;
  name: string | null;
  symbol: string | null;
  imageUrl: string | null;
  investigatedAt: string;
}

const STORAGE_KEY = "chainsentinel.recent-investigations.v1";
const MAX_ITEMS = 8;
const EMPTY: RecentInvestigation[] = [];

const listeners = new Set<() => void>();
let cachedRaw: string | null = null;
let cachedValue: RecentInvestigation[] = EMPTY;

function readSnapshot(): RecentInvestigation[] {
  const raw = window.localStorage.getItem(STORAGE_KEY);
  if (raw === cachedRaw) return cachedValue;
  cachedRaw = raw;
  try {
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    cachedValue = Array.isArray(parsed) ? (parsed as RecentInvestigation[]) : EMPTY;
  } catch {
    cachedValue = EMPTY;
  }
  return cachedValue;
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  window.addEventListener("storage", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}

export function recordInvestigation(entry: Omit<RecentInvestigation, "investigatedAt">): void {
  const next = [
    { ...entry, investigatedAt: new Date().toISOString() },
    ...readSnapshot().filter((item) => item.address !== entry.address),
  ].slice(0, MAX_ITEMS);
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  listeners.forEach((listener) => listener());
}

export function useRecentInvestigations(): RecentInvestigation[] {
  return useSyncExternalStore(subscribe, readSnapshot, () => EMPTY);
}
