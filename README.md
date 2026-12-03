# ChainSentinel

**AI-Powered On-Chain Intelligence** — evidence-first investigation of Solana tokens, built on the CoinGecko API.

The **Token Explorer** takes a Solana mint address and returns price, volume, market cap, candlestick history, liquidity, holders and security flags from CoinGecko, plus **explainable risk signals**: every signal shows its rule and the exact API field that backs it, or says "unknown" when the data cannot support a conclusion. Multi-agent analysis, risk index, evidence graph, wallets and watchlist are planned (see [docs/DEVELOPMENT_PLAN.md](docs/DEVELOPMENT_PLAN.md)) and are clearly marked "Planned" in the UI — nothing is simulated.

It also computes a **Sentinel Risk Index** (0–100, deterministic and explainable), runs a **multi-agent investigation** (LangGraph + Gemini) whose output is filtered by a rule-based **auditor** (no claim is shown unless it cites real evidence and states no ungrounded numbers), and draws an **Evidence Graph** linking signals and findings to the API fields behind them. The AI part needs `GEMINI_API_KEY`; without it everything else works and the UI says the agents are not configured.

With a Solana wallet (Phantom or any Wallet Standard wallet) you can **sign in by signing a free message** (no transaction, no fees, no funds at risk) to get a **watchlist with change alerts** and **saved reports**. Everything is tied to your wallet address only.

## Stack

Next.js 16 · React 19 · TypeScript (strict) · Tailwind 4 · Lightweight Charts · React Flow · Solana Wallet Adapter · FastAPI · Pydantic · HTTPX · LangGraph · Gemini (langchain-google-genai) · CoinGecko API. Architecture and decisions: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Run locally

Prerequisites: Node 20+ and Python 3.12.

### 1. Configure

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set `COINGECKO_API_KEY` (get one at https://www.coingecko.com/en/developers/dashboard). Optionally set `GEMINI_API_KEY` (https://aistudio.google.com/apikey) to enable the AI agents, and `GEMINI_MODEL` if the default id (`gemini-3.5-flash-lite`) is not available to you; Google retires model ids, and older ones answer 404 for new accounts. Set `COINGECKO_PLAN` to match the key type, not its prefix: `demo` for a free Demo key, `pro` for any paid key (a mismatch gives "CoinGecko rejected the API key"). Without a key the app runs and reports "CoinGecko not configured" instead of showing fake data.

To enable wallet sign-in, generate a session secret and put it in `.env` as `SESSION_SECRET`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Data is stored in a local SQLite file (`data/`, git-ignored) unless you configure Supabase: run [supabase/migrations/0001_init.sql](supabase/migrations/0001_init.sql) in your project and set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` (backend only; never expose the service-role key to the browser).

### 2. Backend (http://127.0.0.1:8000)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --no-proxy-headers
```

(`--no-proxy-headers` keeps uvicorn from trusting `X-Forwarded-For` on its own; see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), "Production hardening".)

Interactive API docs at http://127.0.0.1:8000/docs.

### 3. Frontend (http://localhost:3000)

```powershell
cd frontend
npm install
npm run dev
```

> **Windows path with `&`** (e.g. `TAPIA & REYES`): npm's `.bin` shims break, so `npm run …` and `npx …` fail. Either move the repo to a path without `&` (recommended) or run the tools directly:
> `node node_modules/next/dist/bin/next dev` · `node node_modules/typescript/bin/tsc --noEmit` · `node node_modules/eslint/bin/eslint.js .`

## Deploy

Backend on Render (`render.yaml`), frontend on Vercel, data on Supabase. Step-by-step guide with a verification
checklist: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Live demo script: [docs/DEMO.md](docs/DEMO.md).

## Test

```powershell
# Backend unit/API tests (CoinGecko is mocked and labeled as such)
cd backend
.\.venv\Scripts\python.exe -m pytest

# Live test against the real CoinGecko API (needs COINGECKO_API_KEY)
.\.venv\Scripts\python.exe -m pytest -m live

# Frontend <-> backend integration smoke test (both servers running)
cd ..\frontend
node scripts/smoke.mjs
```

Frontend static checks: `tsc --noEmit`, ESLint and `next build` (see the path note above).

## Project layout

```
backend/    FastAPI app (api, core, services, schemas; agents/workflows reserved)
frontend/   Next.js app (app, components, hooks, services, lib, types)
docs/       Architecture and development plan
```

## License

[MIT](LICENSE)

## Security

API keys live only in the backend `.env` (git-ignored) and are never sent to the browser. The browser talks to a Next.js proxy (`/api/backend/*`). Inputs are validated server-side and the analysis endpoint is rate-limited. The app never handles wallet private keys or seed phrases.
