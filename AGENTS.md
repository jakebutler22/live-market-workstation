# Live Market Workstation agent instructions

## Boundary

Current authorized scope is cumulative Assignment **4.3**, AI-Assisted Automated Trading and Interaction, on the existing Vue/FastAPI/SQLite localhost application. The explicit master brief in `prompts/05-assignment-4-3.md` supersedes the earlier 4.1-only and 4.2-only restrictions. Preserve Yahoo capture, candlesticks/volume, source/receipt/freshness labels, persistence and replay. Keep the submitted 4.1 root `report.md`, original `evidence/`, video, canonical captures and frozen implementation `a176567c9ff06ac131d08f142269e8a7d5b2bd0e` unchanged. Preserve the entire submitted `submissions/4.2/` and its tested implementation `18f89d505464d704a73b485dc03b4cebdd1baed2`. Put new 4.3 report/evidence/video under `submissions/4.3/`; its Canvas upload filename is exactly `report.md`.

Preserve the SMA(5)/SMA(20), crossover, long-only **SIMULATED** account, causal backtest and CI foundation. Add a checked real-model BUY/SELL/HOLD endpoint, automated simulated execution, grounded read-only conversation, actual chart-image interpretation and genuine bidirectional live audio. No real-money/broker execution, leverage, shorting, unrelated indicators, authentication, deployment, CSV import or docking framework. Keep the interface natural, restrained and chart-first; retain truthful AI-use disclosure.

## Responsibilities

For the live class, one MSFT/USD workstation runs on frontend **5173** / backend **8000**, with `data/msft-presentation.sqlite3`. `scripts.start_live_presentation` is a compatibility alias for `scripts.start`, not a parallel instance. Preserve the archived BHP `data/market.sqlite3`, all prior reports/captures and old AI rows; do not relabel or delete them. The current selector, recorded AI and backtest use one genuine frozen MSFT snapshot, `fixtures/historical/msft-presentation.json`, pinned through `Trading.recording()`. Current MSFT controls and assistant history must not expose archived BHP results. Currency follows the actual instrument. Browser tests use their own port5174 and disposable databases.

Validated vendor interval volume takes precedence, including zero. Reject inconsistent vendor volume without discarding prices or its original reported value. MSFT may use a labeled partial counter change within one minute: at least two distinct source times, monotonic integer cumulative values, no cross-minute baseline. Group rounded source seconds: use maximum first-group counter and minimum last-group counter, excluding uncertain within-second increments. Reset, invalid or overlapping ranges across source times remain unknown. Preserve baseline/endpoint event/time provenance; never call partial volume exchange-complete.

- `backend/provider.py`: Yahoo communication, finite retry/watchdog, minute reconciliation; one application-owned upstream session.
- `backend/market.py`: validated normalized market rules and pure replayable candle reduction.
- `backend/store.py`: immutable accepted observations, dedup/revision policy, transactional SQLite event/candle versions.
- `backend/service.py`: capture lifecycle and persist-before-publish orchestration.
- `backend/main.py`, `backend/replay.py`: bounded APIs, browser sockets and isolated recorded replay.
- `backend/strategy.py`: authoritative Decimal SMA/crossover/accounting rules, deferred AI authorization/cancellation and state restoration; no provider or Vue dependencies. Baseline 4.2 automatic behavior must remain unchanged.
- `backend/trading.py`: availability-ordered paper adapter, bounded snapshot selection, isolated historical runs and durable `strategy_runs` results. Preserve paper, historical and 4.1 replay isolation.
- `backend/ai_config.py`, `backend/ai_provider.py`: backend-only free-provider configuration, bounded decision/chat/image requests and native live-audio connection; no secrets in responses/logs/browser and no paid fallback.
- `backend/ai.py`, `backend/ai_state.py`, `backend/ai_audio.py` (coordinator/state/audio relay): authoritative context, response validation, serialized/idempotent AI-session execution, persistence and audio relay. Document actual functions/routes once verified.
- `frontend/src`: existing chart/account/backtest plus compact conversation/chart/voice workspace and decision trace. Capture the actual chart image, stream real microphone/provider audio and clean up resources. No independent trading authority or permanent provider credentials in the browser.
- `tests/`: synthetic deterministic edge cases, independent reference comparison, actual local frontend/backend end-to-end tests and separate disposable databases. Synthetic fixtures must stay visibly distinct from real historical results.
- `.github/workflows/`: clean-runner backend/build/browser checks triggered on pushes to the submitted branch; no Yahoo availability or personal credentials required.
- `docs/`, `submissions/4.3/`, `handoffs/current.md`: truthful current traceability/evidence/submission materials. Never invent live provider/audio observations, tests, historical results, Actions runs, recordings, models, commits or access checks. Preserve all original 4.1 and 4.2 submission artifacts.

## Strategy and causality contract

Use trailing arithmetic means of full eligible close windows (default 5/20); incomplete windows return null. Forming candles cannot order. The first nonzero fast/slow side initializes; equality retains the previous nonzero side; only a subsequent opposite side emits one confirmed crossover. Validate integer windows `1 ≤ fast < slow`; changed settings create a new run/configuration, not rewritten trade history.

The long-only account buys the fixed quantity while flat on UP and sells to close while long on DOWN. Use Decimal/fixed-precision money; include fees in affordability. Capitalize entry fees in basis and subtract exit fees once. Cash/holdings change only on actual simulated fills. Persist ledger identity across refresh and reject duplicate completion/order/fill events. Late source revisions may update corrected chart history but cannot rewrite issued signals, orders, fills or equity snapshots. A finalized vendor bar may update only the current account mark when its source interval end is known by its receipt time; expose mark source/event/availability provenance and preserve prior ledger snapshots.

Historical final-bar runs execute an existing pending order at the next eligible bar open, then reveal that bar's close and compute its confirmed decision. Disclose the assumption that final vendor bars were available at close. Recorded/paper processing follows original receipt/availability order with stable IDs. The quote used to confirm the prior interval cannot also fill the newly created order; wait for a later eligible observed quote. Exclude initial capture-partial and flagged outage intervals; otherwise confirmed sampled-quote intervals may be eligible without claiming exchange-complete coverage. Reset warm-up at missing-minute gaps, never manufacture gap prices and leave a final signal unfilled when no later execution exists. Preserve the exact policy actually implemented and tested in the design notes.

Verify equity = cash + marked holdings and equity − starting cash = realized + unrealized P&L. Keep completed round trips distinct from orders/fills. The mandatory eight-bar fixture expects $990 equity, −$10 realized P&L, zero holdings, $2 fees, two fills and one completed round trip; expected values must not be generated by production code.

## AI authority, cost and credentials

Use only free services under the user's explicit free-only constraint. No paid project setup, billing enablement, automatic upgrade, paid fallback, provider shopping or repeated calls to obtain a preferred BUY. The Gemini adapter permits only its documented free-tier model allowlist and requires a nonempty `GEMINI_API_KEY` plus `AI_FREE_TIER_CONFIRMED=1`, confirming a nonbilling project. This flag is a user assertion, not a programmatic billing audit. Missing/unsupported credentials block live AI while the workstation remains usable.

The supplied local credential was clarified to be **Geoapify**, not Gemini. It is preserved only as ignored `GEOAPIFY_API_KEY` and must never be sent to Google or misidentified as a text/vision/audio model key. Do not inspect/print secret values. A separate Gemini key is now configured and the user explicitly confirmed billing is disabled/free-only; the ignored local `AI_FREE_TIER_CONFIRMED` flag is now 1. Do not request that confirmation again. Bounded live checks are authorized, but key presence/configuration is not proof of model access. Keep the earlier Geoapify credential separate, never print either value, and never enable billing or a paid fallback.

Build model context from authoritative backend market/indicator/account state; client financial values, external content, chat and model output are untrusted. Enforce bounded schemas, freshness, completed confirmed signal, strategy alignment, affordability/holdings, deterministic quantity/position limits, context revalidation and server idempotence. The model may propose an action but cannot mutate the ledger. Keep AI-session accounts isolated from the original paper account and deterministic backtests. Record live/model versus mocked/test provenance.

Automation defaults disabled. Pause must invalidate pending responses and cancel approved-but-unfilled work; a late response cannot restart it. Concurrency and request budgets are finite (initial bot budget: at most three model evaluations per enable). Decision approval is not a fill: only a later eligible observed event/open can execute. Persist sanitized context/reference, model result, validation/skip, linked order/fill and before/after account state. Chat, chart interpretation and voice are read-only.

Capture real chart PNG/JPEG/WebP bytes using the chart's supported mechanism; a numeric-only prompt is not vision. Two-way voice must use a genuine provider session and real microphone input/spoken model output, never browser TTS, fake activity, prerecorded speech or synthetic microphone input presented as human proof. Bound voice sessions, expose actual states/transcripts and release mic/audio/socket resources on stop/error. Keep the permanent key backend-only.

## CHECK → TAKE ACTION → VERIFY

Inspect repository root/branch/status/remotes, README, these instructions, current handoff, relevant docs/source/manifests/locks. Check runtime/dependency versions before changes. Before any new dependency installation not already approved in this session, show missing packages, exact commands and project-local target environments, then obtain the course checkpoint approval. Reuse prior approval. Keep secrets, test DBs and environments out of Git. Keep captured DB files intact locally.

Implement backend configuration/provider/routes first. Inspect actual running backend responses; prove a frontend/backend round trip before extending integration. Verify actual provider fields and units; cumulative or rolling volume must never be summed as interval volume. Preserve nulls, original times, revisions, gaps and limitations.

## SmokeTest

**SmokeTest runs verification without editing application code.** Run appropriate existing tests/builds/health checks and inspect results. Tests may use disposable databases and evidence output. Report failures and unverified behavior; do not silently fix application code during this mode.

## AutoLoop

**AutoLoop runs the agreed check, inspects its failure, makes the smallest in-scope fix and reruns it.** Stop on success, after five correction cycles, or at a genuine blocker. Keep a cycle count and report remaining failures/unverified checks. Do not expand scope or install unapproved dependencies.

## Git milestone / agent review

Work on scoped `codex/assignment-4-3`, based on `f532d8bcf696b310cef831c607240c44fb38caf4`, preserving existing changes and the actual remote. The new master brief authorizes completion, agent review, scoped commit/push and submission preparation. Review the concrete diff/results, verify the finished interface and proceed without another personal-review approval request. Do not claim the user personally reviewed code or change repository visibility, force-push or submit to Canvas.

Freeze the tested implementation/evidence revision, verify the hosted push-triggered Actions run for that exact SHA, and perform a genuinely separate clean-checkout install/database/tests/build/start/browser check. Offline mocks are not live-provider proof. Preserve the actual provider/model/time/identifier and captured-image evidence. Real human microphone-to-model and audible model response must be verified separately from fake/offline audio tests.

`submissions/4.3/report.md` is the sole new Canvas artifact, uploaded as `report.md`. Use full immutable repository/evidence URLs, a real verified commit and an accessible combined demonstration/process video lasting 30–60 seconds. A later report-only commit must retain the tested implementation SHA. Mark missing required live integrations, human microphone proof, clean checkout, hosted result or video/link unmistakably **NOT READY**. Never promise a perfect grade or hide blockers. Do not overwrite prior reports or submit to Canvas.

## Latest class steering: four instruments

The user explicitly authorized a ticker dropdown for MSFT, ANT, AAPL and BTC-USD, with Microsoft selected for presentation. This supersedes the earlier single-instrument class restriction. Preserve the MSFT prepared account. One active provider switches among bounded, isolated cached Service workspaces; never relabel/mix captures, accounts or recordings. New HTTP historical seeds are labeled as such. BTC volume is unknown and cannot use a rolling counter as interval volume. Live chart SMA uses finalized saved vendor prices in a read-only projection; original quote-based ledger inputs remain frozen. Forming-candle fallback must show its completed-candle timestamp.

## Latest follow-up: bounded QQQ five-minute paper week

The user authorized one week of QQQ paper trading with five-minute candles and a backtest. `scripts.qqq_week` owns the active localhost instance on 5173/8000, a separate $10,000/10-share/$1-fee SMA5/20 account and database. Preserve MSFT and all earlier submissions/captures. Active manifest `.cache/qqq-week/current.json` pins Dec 31, 2026 23:14:32.732UTC–Jan 7, 2027 same time. Do not extend/reset it, switch instruments or start another launcher. This is deterministic simulated execution; AI/model/broker calls are disabled. Capture runs continuously when the Mac remains on; execution requires fresh regular-session quotes and both source/receipt inside the window. Final pending work is canceled, with no forced liquidation. Detached supervision, idle-sleep inhibition and owned-child recovery are implemented; automatic reboot/login recovery is not. See `docs/qqq-week.md`; never promise uninterrupted uptime, future fills or profit.
