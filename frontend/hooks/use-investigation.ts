"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, runInvestigation } from "@/services/api-client";
import type { InvestigationReport } from "@/types/api";

export type InvestigationState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "success"; report: InvestigationReport }
  | { status: "error"; code: string; message: string };

/** Manual trigger only: an investigation can call a paid LLM, so it never runs automatically. */
export function useInvestigation(address: string) {
  const [state, setState] = useState<InvestigationState>({ status: "idle" });
  const controllerRef = useRef<AbortController | null>(null);

  const run = useCallback(async () => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setState({ status: "loading" });
    try {
      const report = await runInvestigation(address, controller.signal);
      setState({ status: "success", report });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      const apiError = error instanceof ApiError ? error : new ApiError("unknown_error", "Investigation failed.", 0);
      setState({ status: "error", code: apiError.code, message: apiError.message });
    }
  }, [address]);

  useEffect(() => () => controllerRef.current?.abort(), []);

  return { state, run };
}
