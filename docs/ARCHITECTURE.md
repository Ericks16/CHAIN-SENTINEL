# ChainSentinel — Architecture

## Principles

1. **Evidence-first.** A value is shown only if a data source returned it. Missing data stays `null` end to end and renders as "—" or an explicit "unavailable" state. Nothing is estimated, defaulted or simulated.
2. **Secrets stay on the backend.** The browser never sees an API key. It calls `/api/backend/*` on the Next.js server, which proxies to FastAPI.
3. **Thin layers.** Presentation, business logic, integrations and (later) agents and persistence are separate modules with one-way dependencies.

## Layout

```
frontend/   Next.js 16 (App Router), React 19, TypeScript strict, Tailwind 4, shadcn-style UI
  app/            routes (thin: compose components)
  components/     layout/, dashboard/, token/, shared/, ui/
  hooks/          data hooks (useTokenAnalysis, useSystemStatus)
  services/       api-client.ts — the only module that calls the backend
  lib/            formatting, address check, local recent-investigations store
  types/          TS mirror of backend schemas
backend/    FastAPI, Pydantic v2, HTTPX
  app/api/        routers + dependency providers (HTTP concerns only)
  app/core/       settings, errors, logging, cache, rate limit, Solana address validation
  app/services/   coingecko.py (integration) + normalizers.py (pure mapping)
  app/schemas/    response models (the API contract)
  app/agents/ app/workflows/ app/models/   reserved for LangGraph agents / persistence (empty in Sprint 1)
docs/       this file, DEVELOPMENT_PLAN.md
```

Dependency direction: `api → services → core/schemas`. `normalizers` is pure (no I/O) so it is unit-tested without HTTP.

## Request flow (Token Explorer)

```
Browser ─ GET /api/backend/api/v1/tokens/solana/{addr} ─▶ Next.js rewrite ─▶ FastAPI
  1. rate limit (per IP, in-memory sliding window)
  2. validate_solana_address  (base58, 32–44 chars, decodes to 32 bytes)
  3. CoinGeckoService (TTL cache hit? return)
  4. two concurrent CoinGecko calls (below)
  5. normalize → TokenAnalysis (nulls preserved) → JSON
```

Error envelope for every failure: `{"error": {"code": "...", "message": "..."}}`.

| Code | HTTP | Meaning |
|---|---|---|
| `invalid_address` | 422 | Not a valid Solana public key |
| `token_not_found` | 404 | CoinGecko has no data for it on Solana |
| `rate_limited` | 429 | Our limiter, or CoinGecko 429 after retries |
| `not_configured` | 503 | `COINGECKO_API_KEY` missing — no network call is made |
| `upstream_auth_error` | 502 | Key rejected (wrong plan type / invalid) |
| `upstream_plan_restricted` | 502 | Endpoint not on the current plan |
| `upstream_unavailable` / `upstream_bad_response` | 502 | Timeout, 5xx, non-JSON |

## CoinGecko integration

Verified against https://docs.coingecko.com/ (December 2026). Auth depends on the **key type**, not on the endpoint:

| Plan | Base URL | Header |
|---|---|---|
| Demo (free) | `https://api.coingecko.com/api/v3` | `x-cg-demo-api-key` |
| Pro (any paid plan) | `https://pro-api.coingecko.com/api/v3` | `x-cg-pro-api-key` |

Selected by `COINGECKO_PLAN`. A Demo key against the Pro host (or vice versa) yields error `10010`/`10011`, surfaced as `upstream_auth_error`.

### Endpoints used (Sprint 1)

| Endpoint | Provides | Plan |
|---|---|---|
| `GET /onchain/networks/solana/tokens/{address}?include=top_pools` | price, FDV, market cap (null if unverified), 24h volume, total reserve, top pools (liquidity, 24h tx counts, price change 5m/1h/6h/24h) | Demo+ |
| `GET /onchain/networks/solana/tokens/{address}/info` | name, symbol, image, socials, description, GT score/verified, **holder count + distribution**, **mint / freeze authority**, honeypot flag | Demo+ |
| `GET /ping` | service status | Demo+ |

| `GET /onchain/networks/solana/pools/{pool}/ohlcv/{timeframe}` | Candles `[time, o, h, l, c, volume]` (newest first). We pass `token=<analyzed address>` so the series is always that token's price, `currency=usd`, `aggregate`, `limit` (max 1000). Allowed combos: day:1, hour:1/4/12, minute:1/5/15. | Demo+ (Basic plan history: 6 months) |

### Pool role (important)

In a pool, the stats CoinGecko returns (`price_change_percentage`, `transactions`, creation time) describe the **base** token. For some tokens (e.g. wrapped SOL) the returned pools have the token as the **quote** asset, i.e. the stats belong to another token (observed live: three `X / SOL` pools created the same day). The normalizer therefore:

1. reads `relationships.base_token/quote_token` to set `PoolSummary.token_role`;
2. prefers a base-role pool as the "main pool";
3. only exposes price changes when the main pool's role is `base`; pool-based signals (pool age, trading activity) are `unknown` otherwise;
4. the UI says so explicitly. The chart still works because OHLCV accepts `token=<address>`.

## Evidence and risk signals (Sprint 2)

`app/services/signals.py` produces deterministic `Signal`s. Each has an id, status (`ok | caution | risk | unknown`), the human-readable **rule**, and `evidence_ids` pointing to `Evidence` records `{label, value, source, endpoint, field, fetched_at}` that name the exact upstream endpoint and JSON path. Missing or untrustworthy inputs yield `unknown` with the reason, never a guess. Tests assert that every non-unknown signal cites existing evidence.

| Signal | Rule (heuristic, tunable constants at the top of the file) |
|---|---|
| Mint / freeze authority, honeypot | `yes` = risk, `no` = ok, else unknown |
| Holder concentration | top-10 share >= 80% risk, >= 40% caution. Caveat: holders include unlabeled exchanges/programs/LPs |
| Liquidity depth | reserve < $10k or < 0.1% of market cap = risk; < $100k or < 0.5% = caution; ratio > 3x = implausible, not scored (FDV if no market cap) |
| Pool age | main pool < 24h risk, < 7 days caution (base-role pools only) |
| Trading activity | < 25 swaps in 24h caution (base-role pools only) |
| CoinGecko verification | `gt_verified` true ok, false caution |

Calibration note: the first liquidity rule (ratio only) flagged Jupiter as "risk" in live data; it was reworked to combine absolute floors with stricter ratios. Expect more calibration; thresholds are heuristics, not audit conclusions. There is deliberately **no composite score yet** (Sprint 3).

## Sentinel Risk Index and multi-agent investigation (Sprint 3)

### Risk Index (`app/services/risk_index.py`, deterministic, no LLM)

`index = 100 * Σ(weight × severity) / Σ(weight of signals with known status)`, severity risk = 1, caution = 0.5, ok = 0. Weights (sum 100): honeypot 25, mint authority 20, holder concentration 15, liquidity depth 15, freeze authority 10, pool age 5, trading activity 5, verification 5. Unknown signals are **excluded** (they neither raise nor lower the score) and reduce `coverage_pct`; below 50% coverage the index is `null` ("insufficient data") rather than a guess. Levels: <25 low, <50 moderate, <75 elevated, else high. The response lists every contribution so the score is fully explainable. Weights are judgement calls ("how bad if true"), not statistically fitted.

### Agent workflow (`app/workflows/investigation.py`, LangGraph)

```
CoinGecko collector (cached, deterministic)
        │
START ─┬─ security_analyst (Gemini) ─┐
       └─ market_analyst  (Gemini) ──┴─ auditor (rules) ─ synthesizer (Gemini, audited) ─ END
```

- **Analysts** see only their scope (security: authorities, honeypot, holders, verification; market: liquidity, pool age, activity, market figures) as `signals + evidence` JSON and return structured `RawFinding`s (`claim`, `evidence_ids`, `confidence`). The system prompt forbids outside knowledge, new numbers, advice and fraud accusations.
- **Auditor** is rule-based on purpose (the checker should not share the generator's failure modes). A finding is *verified* only if it cites existing evidence ids, every number it states is grounded in the evidence/signal texts (tolerates rounding, truncation and K/M/B scaling; integers ≤ 10 are free), and it contains no advice, price prediction or accusation (`scam`, `rug pull`, `fraud`...). Rejected findings are returned with reasons, shown collapsed in the UI, and never rendered as facts.
- **Synthesizer** writes a 2–3 sentence summary from verified findings only; the same grounding audit applies, otherwise a deterministic summary is used. An LLM error also falls back to it.
- **Failure handling:** each analyst has a timeout; one failing → `partial`, both → `failed` (deterministic results still returned). Provider exception messages are never returned or logged (only the exception type).
- **No Gemini key:** `agent_status = "not_configured"`, no findings, deterministic summary and risk index. Nothing is simulated.

### Endpoint and cost control

`POST /api/v1/investigations/solana/{address}` (POST because it can spend money; GET returns 405). Own rate limit (default 5/min/IP), whole-report cache (default 10 min), failed reports are not cached, and the UI only runs it on an explicit button press.

### Prompt-injection stance

Token names, descriptions and links are attacker-controlled. They are **never** sent to the model; only numbers, flags, deterministic signal texts and a symbol stripped to `[A-Za-z0-9]` (≤ 12 chars). Prompts say the data is data, not instructions. The auditor is the second line of defense: even a hijacked model cannot get an ungrounded claim displayed.

### Evidence Graph

`frontend/lib/evidence-graph.ts` builds a layered graph (token → signals → evidence → verified findings) with React Flow. Evidence nodes appear only if a signal or verified finding uses them. It is available on the Investigate page and on `/evidence-graph`.

### Testing without Gemini

The LLM sits behind a small protocol (`app/services/llm.py`); unit tests use `tests/fakes.py::FakeLLM`, labeled as a mock. A live test (`pytest -m live`, skipped without `GEMINI_API_KEY`) runs the real pipeline and asserts the contract (every shown finding is audited and cites existing evidence), not the wording.

### Verified live (2026-12-03)

- **Model ids change under you.** `gemini-2.5-flash` is still returned by the model list but `generateContent` answers 404 "no longer available to new users" (Google recommends `gemini-3.5-flash-lite`). Both analysts failed with `GoogleModelNotFoundError` and the system degraded exactly as designed (status `failed`, deterministic summary, no leak). The default is now `gemini-3.5-flash-lite`; other models (`gemini-3.5-flash`, `gemini-flash-latest`) returned transient 503 "high demand" at the time, hence `max_retries=2`. If a model disappears, set `GEMINI_MODEL`.
- Real runs for JUP and wrapped SOL: `completed`, 8 and 7 verified findings, LLM summary passed the grounding audit, ~14–17 s per investigation.
- The auditor rejected two wSOL statements that described *missing* data without citing any evidence ("Cites no evidence"). The prompt now tells analysts to skip unknown signals that have no evidence, and to abbreviate figures ($3.35M) instead of printing raw floats; the auditor already accepts rounded/scaled values.
- `temperature` is not sent: current Gemini models ignore it (langchain warns). Output wording varies between runs; the audit, not determinism, is the safety net.

## Accounts and persistence (Sprint 4)

### Wallet sign-in (`app/services/auth.py`)

Sign-in proves wallet ownership by signing a **message**; no transaction is ever built, so funds cannot move and private keys never leave the wallet.

1. `POST /auth/challenge {address}` → server stores a one-time nonce and returns the exact message (domain/URI, address, nonce, issued-at, expiry; 5 min TTL; states it "does not authorize any transaction").
2. The wallet signs the message bytes (`signMessage`).
3. `POST /auth/verify {address, nonce, signature}` → the server **rebuilds the message from its own stored challenge** (the client cannot choose what is signed), verifies the ed25519 signature against the public key decoded from the address (`cryptography`), consumes the nonce (single use, even on failure) and sets the session cookie.

Session = `v1.<payload>.<HMAC-SHA256>` in an **httpOnly, SameSite=Lax** cookie (`Secure` in production), 7-day expiry, signed with `SESSION_SECRET`. Stateless, tamper-evident (tested: edited payload/signature, wrong key, expiry). Sign-in is disabled (503 `not_configured`) without `SESSION_SECRET`. Because the browser calls the Next.js proxy, the cookie is same-origin and invisible to page scripts.

CSRF: SameSite=Lax plus an `Origin` allow-list check on every state-changing endpoint (defense in depth). Auth endpoints are rate limited.

Frontend: `@solana/wallet-adapter-react` with no wallet-specific packages (Phantom and other Wallet Standard wallets are auto-detected). `AuthProvider` runs connect → sign message → verify; a custom menu replaces the stock modal.

### Storage (`app/services/store/`)

`Store` is a protocol where **every method takes the authenticated wallet** (never a client-supplied one). Two implementations:

| | When | Notes |
|---|---|---|
| `SqliteStore` | default (no Supabase vars) | zero-setup; for development/tests. File lost on ephemeral hosts |
| `SupabaseStore` | `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` set | PostgREST over plain HTTPX (no SDK) |

The backend is the only database client and uses the service-role key, which bypasses RLS, so **authorization is enforced in code** by filtering every query on `wallet_address`. `supabase/migrations/0001_init.sql` enables RLS with **no policies** on all tables, so the public anon key can read nothing. Tests assert that every Supabase request carries the wallet filter and that users cannot read, change or delete each other's data (both stores).

Tables: `watchlist (wallet, token, last snapshot)`, `alerts`, `reports (summary columns + analysis/report jsonb)`.

### Watchlist, alerts, reports

- **Watchlist** (max 25): adding analyzes the token (so it must exist) and stores a snapshot (risk score/level + every signal's status).
- **Alerts** are produced by `POST /watchlist/refresh` (user-triggered; there is **no background worker**, so no alert fires while nobody asks). It re-analyzes each token and diffs against the snapshot (`diff_snapshot`, pure and tested): a risk-level change, or a signal changing status. Transitions to/from `unknown` are ignored because they reflect data availability, not the token. Stricter rate limit (shares the investigation limiter) since it spends CoinGecko calls.
- **Reports**: a signed-in investigation (anything except `failed`) is saved with the analysis snapshot and the audited report, so the evidence graph can be redrawn later exactly as it was. Anonymous runs are not saved.

### Known limitations (accounts)

- Challenges are held in memory: with several backend instances or a restart, a pending sign-in must be restarted. Move to Redis/the DB if scaled out.
- No session revocation list: logout clears the cookie, but a stolen cookie stays valid until expiry. Rotating `SESSION_SECRET` invalidates all sessions.
- Scheduled alerts need a worker or cron (e.g. Supabase cron / Render cron hitting a refresh job); not built.
- `npm audit` reports advisories in `stream-json` → `jayson` → `@solana/web3.js`, pulled in by the wallet adapter. No upstream fix exists; we use no Solana RPC from the browser and run no JSON-RPC server, but re-check on upgrades.
- Phantom itself could not be driven in the test environment (no extension). Verified instead: the sign-in protocol end to end with a throwaway ed25519 key against the live backend through the proxy, the no-wallet UI state, and the signed-in UI via the resulting session cookie.

## Production hardening (Sprint 5)

Deploy steps are in [DEPLOYMENT.md](DEPLOYMENT.md); this section records what was verified and what was found.

- **Client IP and rate limits.** `client_ip()` reads `X-Forwarded-For` only when `TRUSTED_PROXY_COUNT > 0`, taking the n-th entry from the right (anything to its left is client-supplied). Default `0` ignores the header.
  Two measured findings drove this:
  1. Next's own rewrite proxy (`next start`) forwards the client's `X-Forwarded-For` **untouched and appends nothing**.
  2. uvicorn's default `--proxy-headers` trusts `127.0.0.1` and rewrote `request.client` from that header *before the app saw it*, so a client could dodge the limit by spoofing it. This was reproduced (25 requests with fake headers all returned 200 against a limit of 20) and fixed by running uvicorn with `--no-proxy-headers` (now in `render.yaml` and `.claude/launch.json`); after the fix the same test gives 20×200 + 5×429.
  Consequence: behind Vercel + Render the safe default makes all users share one bucket. Per-user limits require verifying how those platforms set the header (procedure in DEPLOYMENT.md section 6); that could not be verified without deploying.
- **Limiter memory.** Idle keys are purged periodically, so the dict cannot grow without bound.
- **Access log and headers.** One line per request (method, path, status, duration, request id), never query strings, headers, cookies or bodies (tested). Every API response has `X-Request-ID`, `X-Content-Type-Options: nosniff` and `Cache-Control: no-store`.
- **Startup warnings** (`production_warnings`): in `ENVIRONMENT=production` the app logs every legal-but-wrong setting (no Supabase, localhost CORS/APP_ORIGIN, no session secret, no CoinGecko key, proxy count 0).
- **Cookie** in production: `HttpOnly; Secure; SameSite=Lax; Max-Age=7d` (verified on a production-mode run).
- **Frontend**: security headers (`nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`), error boundary (`retry`, the API of this Next version) and 404 page, brand icon (the scaffold's default favicon was removed). A Vercel build **fails** if `BACKEND_URL` is missing instead of silently proxying to localhost; rewrites are baked at build time.
- **CI** (`.github/workflows/ci.yml`): backend tests; frontend typecheck, lint and build. Live tests skip themselves without keys.
  The first GitHub run failed in the frontend job, and both causes were invisible locally (reproduced with a clean copy and npm 10, the npm that ships with Node 22):
  1. `npm ci` died with `Missing: utf-8-validate@5.0.10 from lock file`: the lockfile had been generated by npm 11, which resolves an optional peer of `ws` (pulled in by the wallet adapter) differently. Fixed by regenerating the lockfile with npm 10 (no package version changed; it also installs under npm 11). **Regenerate the lock with npm 10 if CI's Node major changes.**
  2. `npm run typecheck` failed with `Cannot find name 'LayoutProps'`: that type is generated by Next and git-ignored, so a clean checkout lacks it. The script now runs `next typegen` first.
- **Not done:** Content-Security-Policy (needs nonce tuning with real wallet extensions); shared (Redis) rate-limit and challenge stores for multi-instance deployments; scheduled alerts.

### Documented but NOT used yet

| Endpoint | Why not |
|---|---|
| `GET /onchain/networks/{network}/tokens/{address}/top_holders` | Appears only in CoinGecko's **Pro** OpenAPI spec (no Demo reference page) → treated as **paid-plan only**. Needed later for per-wallet concentration analysis. |
| "Historical Token Holders Chart by Token Address" (`.../holders_chart`) | Same: listed only under Pro. |
| `GET /coins/{id}/contract/{contract_address}` | Classic coin data by platform + address. Candidate for longer historical changes when `coingecko_coin_id` exists. |

### Behavior worth knowing

- **Price change is pool-level**, from the most liquid pool, not a token-wide figure. The UI says so.
- **Market cap is `null` for unverified tokens** (per docs). We never substitute FDV.
- `/info` failure (plan, 404, timeout) degrades gracefully: the analysis returns with `holders/security = null` and a note in `sources[]`. Auth/config errors still fail the request.
- Retries: transport errors and 5xx back off linearly; 429 honors `Retry-After` (capped at 5 s). `COINGECKO_MAX_RETRIES` bounds it. Failed calls still count against CoinGecko's per-minute limit.
- Cache: in-process TTL (default 60 s) per address. Fine for one instance; use Redis if the backend scales horizontally.

## Decisions

| Decision | Reason |
|---|---|
| Next.js rewrite proxy instead of calling FastAPI from the browser | Keeps the backend origin private, no CORS dependence, single origin for the browser. CORS is still configured for direct use. |
| Own TTL cache and sliding-window limiter (~40 lines each) instead of `cachetools`/`slowapi` | Avoid dependencies for trivial needs (rule: justify every dependency). Replace when we need Redis. |
| Dependencies arrive with the sprint that uses them | Lightweight Charts (S2); LangGraph, `langchain-google-genai`, React Flow (S3); `@solana/wallet-adapter-*` and a pinned `cryptography` (S4). **No Supabase SDK**: PostgREST over the existing HTTPX is enough. |
| `cn()` implemented with `clsx` + `tailwind-merge` | The shadcn init generated a dependency on an unrelated npm package named `cn`; replaced with the standard, auditable implementation. |
| shadcn components hand-written (`input`, `badge`, `skeleton`; `button` from init) | The shadcn CLI shim fails on Windows paths containing `&` (this repo's current folder). Components follow shadcn conventions. |
| Recent investigations in `localStorage` | Real data, no backend needed. Replaced by Supabase history once accounts exist. |
| Roadmap pages show an explicit "Planned" state | No fake content, per the product rule. |

## Security

- Keys only in backend env (`.env`, git-ignored). `SecretStr` in settings; never logged. `httpx` logger set to WARNING so URLs never leak.
- Input validated server-side (full base58/32-byte check); client check is UX only.
- Analysis endpoint rate-limited per IP.
- CORS restricted to `CORS_ORIGINS`, GET only.
- Third-party metadata is untrusted: only `http(s)` links are rendered, token images with empty `alt`, no HTML injection (React escaping).
- No wallet code in Sprint 1; no keys or seed phrases are ever handled.

## Known limitations

- In-memory cache/limiter reset on restart and are per-process.
- Behind a reverse proxy the limiter sees the proxy IP unless forwarded-IP handling is added.
- Demo plan: 100 calls/min and a monthly credit quota (see the CoinGecko dashboard); each uncached analysis costs 2 calls (1 credit per HTTP 200).
- Verified live (2026-12-03, Pro key): wrapped SOL returns price, market cap, volume, holders and mint/freeze flags through the full stack. Unit tests still use labeled mocks.
- **Key prefix does not tell the plan.** A `CG-…` key can be Pro; sending it to the Demo host returns HTTP 400 with top-level `error_code: 10010` (the docs nest it under `status`; the client accepts both). Set `COINGECKO_PLAN` to match the key.
- **Upstream quirk:** for wrapped SOL, `include=top_pools` returns only 3 tiny same-day `X / SOL` pools reporting implausible liquidity ($2.2B each). The liquidity-depth signal flags such data as "implausible, not scored", and the chart for that token is short (a few candles). A better pool selection (e.g. via a dedicated "pools by token" endpoint sorted by liquidity) is a known follow-up.
