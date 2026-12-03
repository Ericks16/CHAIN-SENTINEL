# ChainSentinel — Development Plan

## Environment (inspected 2026-12-03)

| Item | Found |
|---|---|
| Starting directory | Empty, not a git repo |
| Node / npm | v26.13.1 / 11.20.0 |
| Python | **Not installed** → installed 3.12.10 (user scope, winget) |
| Git | 2.56.1 |
| OS | Windows 11 |
| Notable | Project folder name contains `&` (`TAPIA & REYES`) |

## Technical risks

| Risk | Impact | Mitigation |
|---|---|---|
| Folder path contains `&` | `npm run <script>` and `npx <bin>` fail on Windows (broken `.bin` shims) | Run tools via `node …` directly (documented in README) or clone to a path without `&` — recommended |
| CoinGecko plan limits | Holders list/history are Pro-only; Demo is rate/credit limited | Use `/tokens/{addr}/info` (holders summary on Demo); degrade with explicit notes; cache; per-IP limiter |
| No API key available yet | Live path untested | Service is key-ready; honest `not_configured` error; live test + smoke script ready |
| Next.js 16 / Tailwind 4 / shadcn "base-nova" differ from older docs | Wrong APIs | Read `node_modules/next/dist/docs`; verified by typecheck, lint and production build |
| Gemini/LangGraph versions move fast | Breakage | Pin versions in Sprint 2 after checking compatibility |
| Free-tier hosting cold starts (Render) | Slow first demo request | Warm-up request before demos; keep cache |
| Hackathon scope | Too many half-built features | Roadmap pages say "Planned"; no simulated features |

## Sprint 1 — Foundation (this sprint)

- [x] Monorepo, docs, `.env.example`, `.gitignore`
- [x] FastAPI app: config, CORS, centralized errors, logging, rate limit, cache
- [x] CoinGecko service (auth, timeouts, retries, 429 handling, cache, normalization)
- [x] `GET /api/v1/tokens/solana/{address}`, `/health`, `/system/status`
- [x] Next.js app: shell, dashboard, Token Explorer, responsive
- [x] Tests: 36 backend tests (mocks labeled), live test (skipped without key), smoke script
- [x] Verified with a real CoinGecko key (Pro): live test and smoke test pass

## Next sprints (proposal)

**Sprint 2 — Evidence model + risk signals — DONE**
- [x] `Evidence` and `Signal` schemas; every signal states its rule and cites evidence (tested).
- [x] 8 deterministic signals over real fields (see ARCHITECTURE.md).
- [x] Pool OHLCV endpoint + Lightweight Charts (candles + volume, 24H/7D/30D/90D).
- [x] Fixed a Sprint 1 bug: pool stats were attributed to tokens that are only the quote asset of the pool (pool role detection).
- [x] 56 backend tests; live tests and smoke test verified with a real key.
- Follow-ups: better pool selection for quote-role tokens; chart for pools beyond the first; `Finding {claim, evidence_ids, confidence}` arrives with the agents (Sprint 3).

**Sprint 3 — Multi-agent analysis — DONE (verified with real Gemini)**
- [x] LangGraph workflow: 2 parallel analysts → rule-based auditor → audited synthesizer.
- [x] Sentinel Risk Index (0–100), deterministic and explainable; refuses to score below 50% coverage.
- [x] Evidence Graph (React Flow): token → signals → evidence → verified findings; `/evidence-graph` page.
- [x] Prompt-injection hardening (untrusted text never reaches the model), cost controls (POST, own rate limit, cache).
- [x] 99 backend tests (mock LLM labeled) + live tests for CoinGecko and Gemini; smoke test against both real APIs.
- [x] Ran against real Gemini; found and fixed the retired default model id (now `gemini-3.5-flash-lite`).
- Follow-ups: let analysts cite signal ids so statements about unknown data can be shown; model-id fallback list if one is retired.

**Sprint 4 — Accounts & persistence — DONE (Supabase part verified by mocks only)**
- [x] Wallet sign-in by message signature (no transactions); httpOnly signed session cookie; CSRF origin check.
- [x] Store port with SQLite (default, tested for real) and Supabase/PostgREST (tested against a mocked PostgREST) + SQL migration with deny-all RLS.
- [x] Watchlist, user-triggered change alerts, saved reports (with evidence graph snapshot), real Overview panels.
- [x] 142 backend tests; live end-to-end (real signature → real CoinGecko → real Gemini → saved report) through the Next proxy.
- [ ] **Run against a real Supabase project** (blocked on `SUPABASE_URL` + service-role key): apply the migration, then repeat the e2e.
- [ ] **Phantom in a real browser** (the test environment has no extension).
- Follow-ups: scheduled alerts (cron/worker), session revocation, challenge store outside process memory.

**Sprint 5 — Deploy & polish — PREPARED (not deployed)**
- [x] `render.yaml` blueprint, Vercel env contract (fails the build without `BACKEND_URL`), GitHub Actions CI, [DEPLOYMENT.md](DEPLOYMENT.md).
- [x] Production hardening with measured findings: spoofable rate limit via uvicorn proxy headers (fixed), proxy-aware client IP, access log + request ids, startup warnings, `Secure` cookie, security headers.
- [x] Error boundary, 404 page, brand icon; [DEMO.md](DEMO.md) with script, fallbacks and honest Q&A.
- [x] 155 backend tests; smoke test passes against a production-mode build (`ENVIRONMENT=production`, `next start`).
- [ ] **Deploy** (needs Supabase, Render and Vercel accounts and the owner's go-ahead), then run the verification checklist.
- [ ] **Verify behind the real proxies**: `X-Forwarded-For` handling on Vercel/Render, Phantom sign-in, Supabase persistence.
- Follow-ups: CSP, Redis for rate-limit/challenge state, scheduled alerts, session revocation.

## Definition of done

A feature is done only if it has tests, runs locally, handles errors, shows no invented data, and is documented.
