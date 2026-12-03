import { AlertTriangle } from "lucide-react";

const TITLES: Record<string, string> = {
  invalid_address: "Invalid Solana address",
  token_not_found: "Token not found",
  rate_limited: "Too many requests",
  not_configured: "CoinGecko is not configured",
  upstream_auth_error: "CoinGecko rejected the API key",
  upstream_plan_restricted: "Not available on the current plan",
  upstream_unavailable: "CoinGecko is unavailable",
  backend_unreachable: "ChainSentinel API unreachable",
};

export function AnalysisError({ code, message }: { code: string; message: string }) {
  return (
    <div role="alert" className="flex gap-3 rounded-xl border border-destructive/30 bg-destructive/8 px-5 py-4">
      <AlertTriangle className="mt-0.5 size-5 shrink-0 text-destructive" aria-hidden />
      <div>
        <p className="text-sm font-semibold">{TITLES[code] ?? "Analysis failed"}</p>
        <p className="mt-1 text-sm text-muted-foreground">{message}</p>
      </div>
    </div>
  );
}
