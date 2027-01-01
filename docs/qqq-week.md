# QQQ five-minute paper run

The requested one-week experiment is separate from the MSFT class account and all submitted assignment artifacts. It makes simulated trades only. No broker, money transfer, Gemini request or paid service is involved.

Open **http://127.0.0.1:5173/**. QQQ is selected and locked while this run is enabled. The LIVE paper account continues when viewing the isolated HISTORICAL backtest or browser REPLAY.

## Active window and strategy

- Run: `qqq-5m-20261231T231432Z`.
- Authorized window: **December 31, 2026, 6:14:32 p.m. through January 7, 2027, 6:14:32 p.m. America/New_York**, end exclusive. UTC: `2026-12-31T23:14:32.732Z` to `2027-01-07T23:14:32.732Z`.
- Fresh account: **USD 10,000**, flat; fixed entry **10 shares**, **USD 1 per fill**, zero modeled slippage. Only SMA(5)/SMA(20) crossover decisions: 25/100 minutes on five-minute candles. A first nonzero side initializes; a subsequent UP crossover buys while flat, DOWN sells the holding. No shorts or leverage.
- Eligible complete observed windows are required. Initial partial capture, source outages and missing five-minute intervals reset warm-up. Historical HTTP bars can populate the chart/indicators and valuation, but cannot seed live orders. A confirming quote cannot fill the order it just created; a later accepted quote is required.
- Orders require both source and receipt inside the authorized window, source age 0–30 seconds, regular-session provider flag, and both times inside regular Nasdaq hours. Corrections update the chart without rewriting prior signals/fills.
- Continuous monitoring means the process runs through nights/weekends. **Trading remains regular-session only, 9:30 a.m.–4 p.m. Eastern.** New Year's Day, January 1, 2027, and weekends are closed. The bounded calendar covers this particular week, not arbitrary future exchange holidays. [Nasdaq holiday/session reference](https://www.nasdaq.com/market-activity/stock-market-holiday-schedule?language=en).
- At the deadline, new execution stops, pending orders are canceled and the final account is saved. An open position is marked rather than forcibly liquidated. Unknown final valuation/fill opportunity is never fabricated.

## Operate and recover

From the project root, using the already installed local dependencies:

```sh
.venv/bin/python -m scripts.qqq_week status
# Resume the same unexpired window after a manual restart, with ports free:
.venv/bin/python -m scripts.qqq_week start
# End the current run early and save its account:
.venv/bin/python -m scripts.qqq_week stop
```

The active run is already started; do not launch `scripts.start` alongside it. `start` refuses occupied ports and never resets or extends the current unexpired account. Starting after a completed/expired run creates a new isolated week; inspect status before doing so. The API is `GET http://127.0.0.1:8000/api/paper-run`; `POST /api/paper-run/stop` durably finishes that account.

The worker builds and serves the production frontend bundle with the existing Vite preview server and its local API/WebSocket proxy. This avoids depending on development hot reload during the week. A later dev-server restart stalled during startup; the production bundle started successfully.

A detached local supervisor survives closing this chat or its launching terminal. Exclusive supervisor/worker locks and saved PID + process-start/command identities prevent duplicate ingestion and avoid killing unrelated port owners. It restarts a failed owned backend/frontend and restores the same SQLite ledger/window. Exhausted Yahoo retry cycles are resumed at bounded intervals (five minutes during regular hours, 30 minutes outside). Healthy browser connectivity is separate from Yahoo availability. Source silence can correctly show unavailable while the paper run waits for the next regular session.

**Leave this Mac powered on, logged in and connected to the internet.** An observed `caffeinate -i` assertion prevents idle system sleep. Closing the lid, manual sleep, shutdown, logout, network loss or killing the supervisor can interrupt capture. There is no automatic reboot/login startup: after a restart, use `start` above to resume the original window. Missed observations are gaps, not retroactive fills. A local process cannot guarantee uninterrupted 24/7 operation.

The first login-launch attempt stalled before Python entered the script. Its exact OS-level cause was not established; it was unloaded and replaced with the verified detached supervisor. No macOS security settings were changed. An induced termination of the owned backend then verified recovery with the same account and deadline; see [reliability evidence](../submissions/4.3/evidence/qqq-week-2026-12-31/runtime.json).

## Saved data and result

- Canonical captured observations/candle versions/account: `data/qqq-5m-20261231T231432Z.sqlite3` (retained locally and ignored by Git).
- Current manifest: `.cache/qqq-week/current.json`.
- Logs, `heartbeat.json`, minute `progress.jsonl`, full `backtest.json`, and eventual `result.json`: `.cache/qqq-week/qqq-5m-20261231T231432Z/`.
- Live account key: `paper-5m-v1`; historical key: `bt-878e6cb8b37770b2c23c`. They cannot append to each other's state. The database pins both the interval and immutable run authorization.

Five-minute UTC candle boundaries are `[start, start + 300 seconds)`. Quotes are sampled observations, not a complete trade feed. Valid vendor interval volume takes precedence. Inconsistent reported volume is retained as raw provenance but displayed unknown. QQQ never treats a session cumulative or rolling counter as five-minute volume.

## Historical backtest already run

Select **HISTORICAL → Run backtest** to reproduce the saved genuine Yahoo QQQ snapshot. The **1,681 finalized five-minute bars** cover November 30, 2026, 1:40 p.m. through December 31, 2026, 1:40 p.m. Eastern (first/final dates are partial). Snapshot SHA-256: `743f43d3092ab7b6f279536f5688ecffb00ddb04049a02b8214164f3acb02089`. The final vendor-bar simulation assumes each final bar available at close, computes the confirmed decision, then fills at a subsequent eligible open. Original revision timing is not reconstructed. Missing intervals reset warm-up; the final holding is not sold artificially.

| Result | USD / count |
|---|---:|
| Starting equity | $10,000.00 |
| Ending marked equity | **$9,955.79** |
| Net change after fees | **−$44.21 (−0.44%)** |
| Cash / open shares | $3,357.14 / 10 |
| Realized / unrealized P&L | +$103.34 / −$147.55 |
| Fills / completed round trips | 59 / 29 |
| Fees | $59.00 |

The independent Decimal checks confirm equity = cash + marked holdings and net P&L = realized + unrealized. Daily volume comparison rejected inconsistent interval volume in 12 of 23 sessions; 773 bars retain usable volume and every original reported value is preserved. Prices remain available; this strategy does not use volume. These are historical simulated results, not the current live paper account or a prediction of profit. [Backtest evidence](../submissions/4.3/evidence/qqq-week-2026-12-31/backtest-summary.json), [actual browser image](../submissions/4.3/evidence/qqq-week-2026-12-31/backtest.jpg).

## Verification and limits

Synthetic deterministic tests cover five-minute boundaries/OHLCV, duplicates/revisions/late data, restart/replay, immutable authorization, stale and after-hours exclusion, deadline/finish, gaps/cancellation, later-quote fills and safe server ownership. Live Yahoo evidence separately traces an actual after-hours QQQ quote into SQLite and a five-minute candle. Its provider session flag is excluded from execution: the initial live account remains $10,000/zero fills. No future regular-session fill or full week of uptime has yet been observed. [Evidence index](../submissions/4.3/evidence/qqq-week-2026-12-31/README.md).

Implementation: [8d5427fe6f0d6ec3929b31e5b39a8804a2276758](https://github.com/jakebutler22/live-market-workstation/commit/8d5427fe6f0d6ec3929b31e5b39a8804a2276758). A separate clean checkout found and fixed the initialization command's one-minute default; the disposable test database was replaced and canonical captures were untouched. Hosted/clean-checkout receipts are linked in the evidence index after verification.

Manual browser verification also exercised the production bundle's actual Run backtest control and confirmed the result above. The original LIVE tab remains connected and was left open. A newly reconnected local tab was slow to receive its snapshot; local Mac headless tests also stalled before assertions in both serving modes. Hosted Linux browser checks passed separately. No browser pass is invented for those stalled local checks.

To exercise the unattended production frontend with the existing disposable browser harness, use `E2E_PREVIEW=1 npm --prefix frontend run test:e2e`. The default command continues to cover the development server.

The verification update [508e4fb6151bdc6958ef030175ff0d748aebeadf](https://github.com/jakebutler22/live-market-workstation/commit/508e4fb6151bdc6958ef030175ff0d748aebeadf) passed [hosted run53168552846](https://github.com/jakebutler22/live-market-workstation/actions/runs/53168552846), including five development and five production-preview browser checks. Its application, fixture, test and locked-dependency trees are identical to the separately clean-checked8d5427f application. Local Mac automated-browser and delayed-reconnect limitations remain disclosed.
