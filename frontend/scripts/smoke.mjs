// Frontend <-> backend integration smoke test. No dependencies, no mocks: it exercises the real
// Next.js proxy and the real FastAPI backend. Both must be running.
//
//   node scripts/smoke.mjs [frontendUrl]        (default http://localhost:3000)
//
// With COINGECKO_API_KEY configured on the backend it also checks a real token lookup.

const base = process.argv[2] ?? "http://localhost:3000";
const api = `${base}/api/backend/api/v1`;
const WRAPPED_SOL = "So11111111111111111111111111111111111111112";

let failures = 0;
function check(name, condition, detail = "") {
  console.log(`${condition ? "PASS" : "FAIL"}  ${name}${condition ? "" : `  ${detail}`}`);
  if (!condition) failures += 1;
}

async function get(path) {
  const response = await fetch(`${api}${path}`);
  return { status: response.status, body: await response.json() };
}

const health = await get("/health");
check("proxy -> backend health", health.status === 200 && health.body.status === "ok");

const status = await get("/system/status");
check("system status lists services", status.status === 200 && status.body.services.length >= 2);
const coingecko = status.body.services.find((s) => s.name === "CoinGecko API");

const invalid = await get("/tokens/solana/not-an-address");
check("invalid address -> 422 error envelope", invalid.status === 422 && invalid.body.error?.code === "invalid_address");

// Accounts: everything personal is closed to anonymous callers; sign-in issues a message, never a transaction.
for (const path of ["/watchlist", "/alerts", "/reports", "/auth/me"]) {
  const response = await fetch(`${api}${path}`);
  check(`anonymous GET ${path} -> 401`, response.status === 401);
}
const challengeResponse = await fetch(`${api}/auth/challenge`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ address: WRAPPED_SOL }),
});
const challenge = await challengeResponse.json();
check(
  "wallet challenge is a plain message that authorizes nothing",
  challengeResponse.status === 200 && challenge.message?.includes("does not authorize any transaction") && challenge.nonce,
  JSON.stringify(challenge).slice(0, 200),
);

const badChart = await get(`/tokens/solana/${WRAPPED_SOL}/ohlcv?timeframe=hour&aggregate=5`);
check("invalid chart params -> 422", badChart.status === 422 && badChart.body.error?.code === "invalid_chart_params");

if (coingecko?.state === "not_configured") {
  const token = await get(`/tokens/solana/${WRAPPED_SOL}`);
  check("no API key -> explicit not_configured (no fake data)", token.status === 503 && token.body.error?.code === "not_configured");
  console.log("SKIP  live token lookup (COINGECKO_API_KEY not set on backend)");
} else {
  const token = await get(`/tokens/solana/${WRAPPED_SOL}`);
  check("live token lookup returns market data", token.status === 200 && token.body.market?.price_usd > 0, JSON.stringify(token.body).slice(0, 200));

  const evidenceIds = new Set((token.body.evidence ?? []).map((e) => e.id));
  const signals = token.body.signals ?? [];
  check(
    "every scored signal cites existing evidence",
    signals.length > 0 &&
      signals.every((s) => s.rule && (s.status === "unknown" || s.evidence_ids.length > 0) && s.evidence_ids.every((id) => evidenceIds.has(id))),
  );

  check(
    "risk index is computed or explicitly refused",
    token.body.risk_index && (token.body.risk_index.score === null ? token.body.risk_index.level === "insufficient_data" : token.body.risk_index.score >= 0 && token.body.risk_index.score <= 100),
  );

  // Investigations are POST-only (they may call a paid LLM). Without GEMINI_API_KEY the report must say so.
  const getResponse = await fetch(`${api}/investigations/solana/${WRAPPED_SOL}`);
  check("investigation endpoint rejects GET", getResponse.status === 405);
  const investigation = await fetch(`${api}/investigations/solana/${WRAPPED_SOL}`, { method: "POST" });
  const report = await investigation.json();
  check(
    "investigation report is honest about agent status",
    investigation.status === 200 &&
      ["completed", "partial", "not_configured", "failed"].includes(report.agent_status) &&
      (report.agent_status !== "not_configured" || report.findings.length === 0) &&
      report.findings.every((f) => f.audit.status === "verified" && f.evidence_ids.every((id) => evidenceIds.has(id))),
    JSON.stringify(report).slice(0, 200),
  );

  const chart = await get(`/tokens/solana/${WRAPPED_SOL}/ohlcv?timeframe=hour&aggregate=1&limit=24`);
  const times = (chart.body.candles ?? []).map((c) => c.time);
  check(
    "live OHLCV returns ascending, unique candles",
    chart.status === 200 && times.length > 0 && times.every((t, i) => i === 0 || t > times[i - 1]),
    JSON.stringify(chart.body).slice(0, 200),
  );
}

process.exit(failures === 0 ? 0 : 1);
