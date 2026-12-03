# Demo script (about 3 minutes)

**Pitch in one line:** ChainSentinel investigates Solana tokens with AI agents, but never lets a claim through
unless it points to real CoinGecko data. *Evidence-first intelligence.*

## Before you go on (5 minutes earlier)

- [ ] Open `/api/v1/health` on the backend to wake it (free instances sleep; the first call can take about a minute).
- [ ] Confirm the service status in the app shows CoinGecko **Operational**.
- [ ] Phantom installed, with a wallet you do not mind showing. Sign-in only signs a message, never a transaction.
- [ ] Run the JUP investigation once (reports are cached 10 minutes, so the live run is instant).
- [ ] Have a second tab ready with `wSOL` (`So11111111111111111111111111111111111111112`).

## The walkthrough

**1. The problem (20 s).** "Token dashboards show isolated numbers. They do not say how those numbers relate or what
they mean, and AI tools happily invent facts."

**2. Token Explorer (30 s)** with `JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN`.
Paste the address → Analyze. Point out: price, market cap, volume, real candlesticks (CoinGecko OHLCV), holders,
mint/freeze authority. Say: "Anything CoinGecko does not return stays blank. We never fill gaps."

**3. Sentinel Risk Index and signals (40 s).**
Show the index (e.g. 20/100, low) and open **How this score was computed**. Open one signal (e.g. *Holder concentration*):
"Every signal states its rule and the exact API endpoint and field behind it." Stress that the score is deterministic:
no AI, same inputs, same result, and unknown signals are excluded instead of guessed.

**4. AI investigation and the auditor (50 s).**
Press **Run AI investigation**. Two specialist agents (security, market) run in parallel on LangGraph with Gemini.
Show the findings, each with evidence chips and **Verified by auditor**. Then explain the key idea:
"The auditor is not another LLM. It is rules: a finding is shown only if it cites evidence that exists, quotes no number
that is not in that evidence, and gives no advice or accusations. Everything else is filtered out, and you can open the
filtered list to see why."
Scroll to the **Evidence Graph**: token → signals → evidence → findings.

**5. Honesty on a hard case (25 s)** with `wSOL`.
"CoinGecko returns pools where wrapped SOL is only the *quote* asset, so their stats belong to a different token.
Most tools show them anyway. We detect it, hide the price change, mark pool-based signals as unknown, and say why."

**6. Your wallet, your data (20 s).**
Connect Phantom → Sign in (point at the plain-text message: "it cannot move funds"). Press **Watch** on JUP, open
**Reports** to show the saved investigation and **Watchlist** → *Check for changes now*.

## What to say about CoinGecko

Endpoints used: onchain token data with top pools, token info (holders, mint/freeze authority, verification), pool OHLCV,
and ping. Pro-only endpoints (top holders list, holders history) are documented as the next step.
Roughly 2 credits per uncached analysis; results are cached 60 seconds.

## If something fails live

| Symptom | Do this |
|---|---|
| Backend is slow on the first request | It is waking up. Wait, or narrate the architecture while it loads |
| "CoinGecko rate limit reached" | Wait a minute; limits are per minute. Use the cached JUP result |
| Agents say "not configured" or "failed" | Say so: the risk index and signals still work, and that is the honest degradation by design |
| Wallet shows no wallet detected | Reload after installing Phantom; or skip step 6 and show the saved Reports from earlier |
| Sign-in 403 | `CORS_ORIGINS`/`APP_ORIGIN` do not match the site URL (see DEPLOYMENT.md, section 4) |

## Likely questions (honest answers)

- **"Is the risk index an audit?"** No. It is a transparent heuristic over public data. The weights are judgement calls, not fitted to data. The UI says so.
- **"Can the AI hallucinate?"** The model can. The auditor stops anything ungrounded from reaching the user; its limit is that it checks numbers and citations, not deep semantics.
- **"What if CoinGecko is wrong?"** We show what it reports and flag implausible data (for example a reserve far above the market cap is marked "not scored").
- **"Scheduled alerts?"** Not yet: checks run when the user asks. A cron or worker is the next step.
- **"Does it work with other wallets?"** Wallet Standard wallets are auto-detected; only Phantom is the reference.
