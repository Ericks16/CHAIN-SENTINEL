"use client";

import { useEffect, useState } from "react";

import { ApiError, fetchSolanaOhlcv } from "@/services/api-client";
import type { OhlcvSeries, Timeframe } from "@/types/api";

export const CHART_RANGES = {
  "24h": { label: "24H", timeframe: "minute", aggregate: 15, limit: 96 },
  "7d": { label: "7D", timeframe: "hour", aggregate: 1, limit: 168 },
  "30d": { label: "30D", timeframe: "hour", aggregate: 4, limit: 180 },
  "90d": { label: "90D", timeframe: "day", aggregate: 1, limit: 90 },
} as const satisfies Record<string, { label: string; timeframe: Timeframe; aggregate: number; limit: number }>;

export type ChartRange = keyof typeof CHART_RANGES;

export type OhlcvState =
  | { status: "loading" }
  | { status: "success"; series: OhlcvSeries }
  | { status: "error"; code: string; message: string };

export function useTokenOhlcv(address: string, range: ChartRange): OhlcvState {
  const [result, setResult] = useState<{ key: string; state: OhlcvState } | null>(null);
  const key = `${address}:${range}`;

  useEffect(() => {
    const controller = new AbortController();
    const { timeframe, aggregate, limit } = CHART_RANGES[range];
    fetchSolanaOhlcv(address, { timeframe, aggregate, limit }, controller.signal)
      .then((series) => setResult({ key, state: { status: "success", series } }))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        const apiError = error instanceof ApiError ? error : new ApiError("unknown_error", "Chart request failed.", 0);
        setResult({ key, state: { status: "error", code: apiError.code, message: apiError.message } });
      });
    return () => controller.abort();
  }, [address, range, key]);

  // A result for a previous address/range counts as loading, so stale charts never flash.
  return result?.key === key ? result.state : { status: "loading" };
}
