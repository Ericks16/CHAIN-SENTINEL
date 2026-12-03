"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { recordInvestigation } from "@/lib/recent-investigations";
import { ApiError, fetchSolanaToken } from "@/services/api-client";
import type { TokenAnalysis } from "@/types/api";

export type TokenAnalysisState =
  | { status: "idle" }
  | { status: "loading"; address: string }
  | { status: "success"; data: TokenAnalysis }
  | { status: "error"; address: string; code: string; message: string };

export function useTokenAnalysis() {
  const [state, setState] = useState<TokenAnalysisState>({ status: "idle" });
  const controllerRef = useRef<AbortController | null>(null);

  const analyze = useCallback(async (rawAddress: string) => {
    const address = rawAddress.trim();
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setState({ status: "loading", address });

    try {
      const data = await fetchSolanaToken(address, controller.signal);
      setState({ status: "success", data });
      recordInvestigation({
        address: data.profile.address,
        name: data.profile.name,
        symbol: data.profile.symbol,
        imageUrl: data.profile.image_url,
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      const apiError =
        error instanceof ApiError ? error : new ApiError("unknown_error", "Something went wrong.", 0);
      setState({ status: "error", address, code: apiError.code, message: apiError.message });
    }
  }, []);

  useEffect(() => () => controllerRef.current?.abort(), []);

  return { state, analyze };
}
