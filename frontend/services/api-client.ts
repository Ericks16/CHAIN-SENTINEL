import type {
  AlertsSummary,
  ApiErrorBody,
  Challenge,
  InvestigationReport,
  Me,
  OhlcvSeries,
  RefreshResult,
  ReportRecord,
  ReportSummary,
  SystemStatus,
  Timeframe,
  TokenAnalysis,
  WatchlistItem,
} from "@/types/api";

/** The browser only talks to the Next.js proxy (/api/backend). API keys never reach the client. */
const API_BASE = "/api/backend/api/v1";

export class ApiError extends Error {
  constructor(
    public readonly code: string,
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface RequestOptions {
  method?: "GET" | "POST" | "DELETE";
  signal?: AbortSignal;
  body?: unknown;
}

/** Same-origin requests carry the httpOnly session cookie automatically; JS never sees it. */
async function request<T>(path: string, { method = "GET", signal, body }: RequestOptions = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      signal,
      cache: "no-store",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("backend_unreachable", "Cannot reach the ChainSentinel API. Is the backend running?", 0);
  }

  if (!response.ok) {
    let parsed: Partial<ApiErrorBody> | null = null;
    try {
      parsed = (await response.json()) as Partial<ApiErrorBody>;
    } catch {
      // Non-JSON error (e.g. proxy failure); handled below.
    }
    if (parsed?.error) throw new ApiError(parsed.error.code, parsed.error.message, response.status);
    throw new ApiError("backend_unreachable", "Cannot reach the ChainSentinel API. Is the backend running?", response.status);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

// ---------------------------------------------------------------------- market data

export function fetchSolanaToken(address: string, signal?: AbortSignal): Promise<TokenAnalysis> {
  return request<TokenAnalysis>(`/tokens/solana/${encodeURIComponent(address)}`, { signal });
}

export function fetchSolanaOhlcv(
  address: string,
  params: { timeframe: Timeframe; aggregate: number; limit: number },
  signal?: AbortSignal,
): Promise<OhlcvSeries> {
  const query = new URLSearchParams({
    timeframe: params.timeframe,
    aggregate: String(params.aggregate),
    limit: String(params.limit),
  });
  return request<OhlcvSeries>(`/tokens/solana/${encodeURIComponent(address)}/ohlcv?${query}`, { signal });
}

/** POST: it may trigger paid LLM calls, so it must be an explicit user action. */
export function runInvestigation(address: string, signal?: AbortSignal): Promise<InvestigationReport> {
  return request<InvestigationReport>(`/investigations/solana/${encodeURIComponent(address)}`, {
    method: "POST",
    signal,
  });
}

export function fetchSystemStatus(signal?: AbortSignal): Promise<SystemStatus> {
  return request<SystemStatus>("/system/status", { signal });
}

// ---------------------------------------------------------------------- wallet sign-in

export const authChallenge = (address: string) =>
  request<Challenge>("/auth/challenge", { method: "POST", body: { address } });

export const authVerify = (address: string, nonce: string, signature: string) =>
  request<Me>("/auth/verify", { method: "POST", body: { address, nonce, signature } });

export const authMe = (signal?: AbortSignal) => request<Me>("/auth/me", { signal });

export const authLogout = () => request<{ status: string }>("/auth/logout", { method: "POST" });

// ---------------------------------------------------------------------- account data (signed-in only)

export const fetchWatchlist = (signal?: AbortSignal) => request<WatchlistItem[]>("/watchlist", { signal });

export const addToWatchlist = (address: string) =>
  request<WatchlistItem>("/watchlist", { method: "POST", body: { address } });

export const removeFromWatchlist = (address: string) =>
  request<void>(`/watchlist/${encodeURIComponent(address)}`, { method: "DELETE" });

export const refreshWatchlist = () => request<RefreshResult>("/watchlist/refresh", { method: "POST" });

export const fetchAlerts = (signal?: AbortSignal) => request<AlertsSummary>("/alerts", { signal });

export const markAlertsRead = () => request<void>("/alerts/read", { method: "POST" });

export const fetchReports = (signal?: AbortSignal) => request<ReportSummary[]>("/reports", { signal });

export const fetchReport = (id: string, signal?: AbortSignal) =>
  request<ReportRecord>(`/reports/${encodeURIComponent(id)}`, { signal });

export const deleteReport = (id: string) => request<void>(`/reports/${encodeURIComponent(id)}`, { method: "DELETE" });
