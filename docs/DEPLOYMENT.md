# Deployment guide

ChainSentinel runs as two services plus a database:

```
Browser ──▶ Vercel (Next.js, /frontend) ── rewrite /api/backend/* ──▶ Render (FastAPI, /backend) ──▶ CoinGecko, Gemini
                                                                              └────────────────────▶ Supabase (Postgres)
```

The browser only talks to Vercel. The Next.js rewrite forwards `/api/backend/*` to the backend, so the session
cookie is same-origin and **no API key ever reaches the browser**.

Nothing in the repo deploys itself: you create the accounts and press the buttons. Follow the steps in order.

## 0. What you need

| Item | Why |
|---|---|
| GitHub repo (done) | Render and Vercel deploy from it |
| [Supabase](https://supabase.com) account | Persistent watchlist/alerts/reports. Without it the deployed backend falls back to SQLite, which is **wiped on every redeploy** |
| [Render](https://render.com) account | Backend host |
| [Vercel](https://vercel.com) account | Frontend host |
| CoinGecko key | `COINGECKO_API_KEY` + `COINGECKO_PLAN` (`demo` or `pro`, matching the key type, not its prefix) |
| Gemini key (optional) | `GEMINI_API_KEY`. Without it the AI agents report "not configured"; everything else works |

## 1. Supabase

1. New project (pick a region near Render's). Save the database password.
2. **SQL Editor** → paste [`supabase/migrations/0001_init.sql`](../supabase/migrations/0001_init.sql) → Run. This creates 3 tables with row-level security enabled and **no policies**.
3. **Project Settings → API**: copy the **Project URL** and the **secret** key (`service_role` or `sb_secret_...`).
   The secret key bypasses RLS: it only ever goes into Render's environment, never into Vercel or the browser.

## 2. Render (backend)

1. **New → Blueprint**, select the repo. Render reads [`render.yaml`](../render.yaml).
2. Fill the values it asks for (marked `sync: false`):
   `COINGECKO_API_KEY`, `COINGECKO_PLAN`, `GEMINI_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`.
   Leave `CORS_ORIGINS` and `APP_ORIGIN` empty for now (step 4). `SESSION_SECRET` is generated for you.
3. Deploy. When it is live, open `https://<your-service>.onrender.com/api/v1/health` → `{"status":"ok",...}`.
4. Open the **Logs** tab: at startup the app prints warnings for anything wrong with a public deployment
   (e.g. "Supabase is not configured", "CORS_ORIGINS contains a localhost origin"). Fix every warning you did not intend.

> Free instances sleep when idle; the first request after a pause can take about a minute. Warm it before a demo.

## 3. Vercel (frontend)

1. **Add New → Project**, import the repo.
2. **Root Directory: `frontend`**. Framework is detected as Next.js.
3. **Environment Variable** `BACKEND_URL` = the Render URL, with no trailing slash. It must exist **at build time**
   (Next bakes rewrites into the build), so after changing it you must redeploy. If you forget it, the build fails on
   purpose instead of silently proxying to localhost.
4. Deploy and note the URL (e.g. `https://chainsentinel.vercel.app`).

## 4. Wire the two together

In Render → Environment, set both to the Vercel URL (no trailing slash) and redeploy the backend:

- `CORS_ORIGINS=https://chainsentinel.vercel.app`
- `APP_ORIGIN=https://chainsentinel.vercel.app`

`APP_ORIGIN` appears inside the message the wallet asks the user to sign; `CORS_ORIGINS` is also the allow-list for
the `Origin` check on state-changing requests. A mismatch shows up as 403 on sign-in or watchlist actions.

## 5. Verify (in this order)

1. `https://<vercel>/api/backend/api/v1/health` → ok (proves the rewrite works).
2. Open the app → Settings (or Overview) → service status shows CoinGecko **Operational**.
3. Investigate `JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN` → market data, chart, signals, risk index.
4. **Run AI investigation** → findings with "Verified by auditor".
5. Connect Phantom → **Sign in** → watch a token → refresh the page: still signed in. Trigger a redeploy on Render
   and confirm the watchlist is still there (proves Supabase, not SQLite, is storing it).
6. Not yet verified by the maintainers: step 5 with a real Phantom in a real browser, and Supabase end to end.
   Treat them as the first things to test.

## 6. Rate limits behind proxies (read this)

The limiter keys on the caller's IP. Behind Vercel and Render the TCP peer is a proxy, so with the safe default
(`TRUSTED_PROXY_COUNT=0`) **all users share one bucket**: 20 analyses and 5 investigations per minute in total.
That is safe (and protects your Gemini bill) but throttles a busy demo.

Do **not** simply raise the number. `X-Forwarded-For` is attacker-controlled unless the platform sanitizes it:
measured locally, Next's own rewrite proxy forwards the client's header untouched, and uvicorn's default
`--proxy-headers` would trust it too (the start command in `render.yaml` therefore uses `--no-proxy-headers`).

To enable per-user limits, verify first:

1. Set `TRUSTED_PROXY_COUNT=1` (try `2` if 1 does not work) and redeploy.
2. From one machine run the spoofing test (PowerShell). Replace the host with your Vercel URL:
   ```powershell
   1..25 | % { curl.exe -s -o NUL -w "%{http_code} " -H "X-Forwarded-For: 10.9.8.$_" https://<vercel>/api/backend/api/v1/tokens/solana/JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN }
   ```
3. If you see `429` after about 20 requests, the header cannot be spoofed: keep the value. If all 25 return `200`,
   the platform lets the header through: set it back to `0`.
4. Then confirm users are separated: after step 2 is throttled, request from another network (phone data). It should get `200`.

## 7. Monitoring

- **Logs**: one line per request, `METHOD /path -> status 123ms rid=<id>`. Query strings, headers, cookies and bodies are never logged.
  Every response carries `X-Request-ID`, so a user's failing request can be matched to a log line.
- **Health**: `GET /api/v1/health` (liveness, used by Render) and `GET /api/v1/system/status` (CoinGecko reachability and key validity).
- **Uptime monitor** (optional): point a free monitor at `/api/v1/health`. It also keeps a free instance from sleeping; check Render's
  current free-plan hour allowance before relying on that.

## 8. Cost and abuse controls already in place

- Gemini: investigations are `POST`, limited to 5 per minute per bucket, cached for 10 minutes, and only run on an explicit click.
- CoinGecko: token analyses are cached 60 s; each uncached analysis costs 2 calls (1 credit each on a 200).
- Watchlist is capped at 25 tokens per wallet; `refresh` shares the strict limiter.
- Sessions: httpOnly, `SameSite=Lax`, `Secure` when `ENVIRONMENT=production`, 7-day expiry. Rotating `SESSION_SECRET` signs everyone out.

## 9. Before you announce it

- Regenerate any key that was ever pasted into a chat or a screenshot, then update Render.
- Re-read the startup warnings in the Render logs.
- No `Content-Security-Policy` is set yet (wallet extensions inject scripts; it needs nonce tuning and testing with a real wallet).
- The challenge store and rate limiter live in process memory: run a **single** backend instance (the free plan does).

## Environment variable reference

| Variable | Where | Notes |
|---|---|---|
| `BACKEND_URL` | Vercel (build time) | Render URL, no trailing slash |
| `COINGECKO_API_KEY`, `COINGECKO_PLAN` | Render | plan must match the key type |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Render | model ids get retired; default `gemini-3.5-flash-lite` |
| `SESSION_SECRET` | Render | generated by the blueprint |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | Render only | never in Vercel |
| `CORS_ORIGINS`, `APP_ORIGIN` | Render | the Vercel URL |
| `ENVIRONMENT=production` | Render | enables `Secure` cookies and startup warnings |
| `TRUSTED_PROXY_COUNT` | Render | default `0`; see section 6 |

All other variables and their defaults are in [`.env.example`](../.env.example).
