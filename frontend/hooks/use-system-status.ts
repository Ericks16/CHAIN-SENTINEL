"use client";

import { useEffect, useState } from "react";

import { fetchSystemStatus } from "@/services/api-client";
import type { SystemStatus } from "@/types/api";

export type SystemStatusState =
  | { status: "loading" }
  | { status: "ready"; data: SystemStatus }
  | { status: "backend_unreachable" };

export function useSystemStatus(): SystemStatusState {
  const [state, setState] = useState<SystemStatusState>({ status: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    fetchSystemStatus(controller.signal)
      .then((data) => setState({ status: "ready", data }))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setState({ status: "backend_unreachable" });
      });
    return () => controller.abort();
  }, []);

  return state;
}
