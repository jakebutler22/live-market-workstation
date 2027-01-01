# Live Market Workstation design and data pipeline

The preserved Assignment 4.1 foundation records Yahoo Finance observations, builds one-minute candles, and replays the recorded availability sequence. The original 4.1 implementation had no trading/account features. Assignment 4.2 adds the simulated SMA strategy and historical engine; the cumulative Assignment 4.3 assistant, validation, AI account and audio paths are described below. The current class instrument is **MSFT**, quoted in USD with volume measured in shares. The preserved earlier BHP.AX submission used a 20-minute-delayed ASX source; its reports and capture remain unchanged. The interface keeps actual source age visible for either explicitly configured instrument.

## File responsibilities

| File | Responsibility |
| --- | --- |
| `backend/config.py` | Validated startup symbol and SQLite path. One symbol per backend process; fixed 60-second interval. |
| `backend/provider.py` | The single application-owned `yfinance.AsyncWebSocket`, valid-message watchdog, bounded retries, cleanup, and separate Yahoo minute-bar reconciliation. |
| `backend/market.py` | Validation, normalization, deterministic event-time candle reduction, corrections, interval completion, and coverage/provenance fields. No networking or wall-clock reads. |
| `backend/store.py` | SQLite schema initialization, accepted-event identity/deduplication, append-only revisions, atomic event/candle-version writes, and latest-state retrieval. |
| `backend/service.py` | Serialized ingestion, capture clock events, source status, persist-before-publish, and bounded per-browser queues. |
| `backend/replay.py` | A private reducer and frozen recording per browser. Replay controls and timing never write to capture storage. |
| `backend/main.py` | FastAPI lifespan, bounded retrieval routes, application WebSockets, and induced upstream interruption/resume. |
| `frontend/src/App.vue` | Live/replay state, socket lifecycle, source-age clock, accessible inspectors/table, and controls. |
| `frontend/src/MarketChart.vue` | One Lightweight Charts instance with candlestick and volume panes, incremental updates, older-candle corrections, resize handling, and cleanup. |
| `frontend/src/tokens.css`, `frontend/src/style.css` | Recorded design tokens and responsive financial-terminal layout. |
| `frontend/vite.config.js` | Local frontend on `127.0.0.1:5173`; `/api` and `/ws` proxy to FastAPI on `127.0.0.1:8000`. |

## Live path and boundaries

```mermaid
flowchart LR
  Y[Yahoo WebSocket] --> P[yfinance provider adapter]
  H[Yahoo 1-minute chart endpoint] --> P
  P --> N[Validate and normalize]
  N --> S[SQLite accepted events]
  S --> R[Deterministic candle reducer]
  R --> V[SQLite candle versions]
  V --> W[Application WebSocket]
  W --> U[Vue chart and inspectors]
  S --> Q[Per-browser replay reducer]
  Q --> U
```

Ingestion is serialized. An accepted event and its resulting candle versions are committed in one SQLite transaction before the service publishes the saved update. Published events include the internal `id`; candles include `last_event_id`, `last_quote_event_id`, and `volume_event_id` so source, receipt, database, and display can be traced. These are application identifiers, not Yahoo trade IDs.

The provider belongs to application startup, not a browser connection. Opening more browser tabs does not start more source listeners. The pinned yfinance1.8 compatibility wrapper `FiniteSocket` turns normal iterator exhaustion into a connection error (avoiding a library busy loop), and errors propagate with `yf.config.debug.hide_exceptions=False`. Listener cleanup is bounded as well as socket closure. A listener attempt has finite subscribe/quiet-source timeouts; five attempts use backoff capped at 16 seconds. Exhaustion remains visibly unavailable until an explicit resume. Shutdown cancels source/history/clock tasks and closes sockets and SQLite.

`/ws/live` registers its bounded queue and obtains the saved snapshot without yielding between those operations. The snapshot followed by queued updates prevents an HTTP-history/stream handoff gap. A slow browser receives a resync/close and reconnects for a fresh saved snapshot; capture does not wait for the browser. The frontend merges candles by interval key and protects mode changes with a connection-generation token so an old live response cannot enter a replay view.

| Interface | Meaning and bounds |
| --- | --- |
| `GET /api/health` | Backend/SQLite readiness, with upstream state reported separately. |
| `GET /api/status` | Source status, maximum accepted source timestamp, separate receipt time, saved counts, and errors. |
| `GET /api/history?limit=360` | Latest saved candles in time order; limit 1–600. |
| `GET /api/observations?limit=20` | Recent saved events; limit 1–100. |
| `GET /api/replay` | Recording bounds and replay availability. |
| `WS /ws/live` | Saved snapshot, committed event/candle updates, and status. |
| `WS /ws/replay` | Frozen recording; `start`, `pause`, `resume`, and `restart`, with bounded playback speed. |
| `POST /api/feed/pause`, `/api/feed/resume` | Induced Yahoo interruption/recovery. The application socket remains connected. |

The symbol accepts 1–20 uppercase letters/digits and Yahoo punctuation `. ^ = -`; requests cannot inject arbitrary URLs or database queries. Retrieval size is bounded. Change the startup `SYMBOL` and restart to capture another instrument; price/volume semantics must be verified for that instrument before relying on it.

## Provider fields and volume policy

Yahoo stream `id` identifies the symbol; it is not a unique observation/trade identifier. `price` is the quoted price in the instrument's currency. `time` is Unix milliseconds and may arrive as a protobuf int64 string. The backend validates a finite positive price, the configured symbol, and a plausible source timestamp. It preserves the decoded original payload inside normalized quote `payload.raw`.

The stream is a sampled quote feed. `day_volume` is a session-level cumulative share counter, and `last_size` is not a complete interval trade-volume feed. Neither is summed as minute volume. Validated vendor interval volume is preferred. For MSFT only, when that volume is unknown, `observed_counter_volume` computes an explicitly partial lower bound from the first and last current accepted counter observations within the same UTC minute. It requires at least two distinct source times and monotonic nonnegative integer counters; a decrease, invalid field or overlapping counter ranges across distinct times makes the estimate unknown. For rounded equal source timestamps it uses the first group’s maximum and last group’s minimum, excluding uncertain within-second increments. It never borrows a prior minute baseline. Stable event-time ordering and accepted revision replacement make duplicates, late arrivals and corrections deterministic. Baseline/endpoint values, source times, event IDs and availability are retained in `volume_counter`; `volume_partial` and the source label prevent this observed span from being mistaken for full-minute trade coverage.

Corresponding volume comes from Yahoo's **one-minute historical chart aggregates**, polled every 30 seconds, with a bounded initial history and the latest five bars reconciled thereafter. Raw chart JSON is read with Python's standard-library HTTP client to preserve JSON `null`: yfinance history conversion can coerce missing volume to zero. An OHLC row missing required prices is skipped; a missing volume remains `None`, appears as “—”, and produces chart whitespace rather than an invented zero-volume bar. Genuine reported zero remains zero. MSFT and archived BHP.AX minute volume is share quantity, not currency turnover.

Reconciliation records each accepted bar with the time it became available to this application. It does not retroactively pretend that the aggregate was available at its source interval. `volume_source`, `volume_event_id`, and `volume_asof_ms` identify this path and its lag. Polling lag is additional to Yahoo's instrument/source delay. A volume bar may remain unavailable or partial until Yahoo supplies it.

Price precedence is explicit: sampled quotes determine an observed candle when quotes exist until its vendor aggregate is finalized; an elapsed interval with a finalized vendor aggregate uses that aggregate's OHLC. A vendor-only interval uses vendor OHLC, including provisional OHLC when that is all Yahoo has supplied. Every displayed candle says whether its price came from sampled Yahoo quotes or the Yahoo one-minute aggregate. Volume comes from the corresponding validated vendor interval independently of price precedence; otherwise only the labeled MSFT partial-counter fallback may supply it. A later changed vendor aggregate creates a revision; it does not add to the earlier volume.

The newest vendor bar is provisional even if its interval precedes the local wall clock, because a delayed feed can still be reporting an unfinished source interval. A bar becomes vendor-finalized when a later source bucket is present. “Elapsed” and “finalized vendor aggregate” remain distinct. The application does not claim exchange-complete OHLC or trades from the stream.

## Time, identity, and candle rules

All stored times are UTC Unix milliseconds. Chart time keys use Unix seconds; the display explicitly labels **UTC**. Minute buckets are half-open: `[start, start + 60,000)`. An observation exactly at 09:31:00 belongs to the 09:31 interval, never the 09:30 interval. No empty candles are manufactured.

For sampled quotes, the reducer sorts by `(source_ms, fingerprint)`. Open is the first price, close the last, high the maximum, and low the minimum in that order. The hash is a deterministic application tie-breaker for distinct messages with equal source time; it does not assert an exchange execution order. Arrival order cannot move a late observation into the wrong bucket. An accepted explicit quote correction must retain its source timestamp; it removes the superseded active quote before recomputing that interval.

Exact quote duplicates use SHA-256 of canonical normalized useful payload, including the retained decoded source payload. Equal source timestamps alone never cause deduplication. Identical useful messages can collapse even if Yahoo emitted two indistinguishable observations, and changed payloads without a genuine provider identity cannot be automatically recognized as corrections. These are documented limits of this source. The backend supports explicit `supersedes_id` corrections for tests/integration contracts; it never infers that Yahoo supplied that ID. Corrections must reference the same source, symbol, and kind and supersede an active revision.

Minute-bar identity is `(source, symbol, kind='bar', start_ms)`. An identical normalized bar is ignored. A changed bar for that key is a new accepted revision that links to its predecessor. Repeated quote/bar duplicates do not alter candle OHLCV, create a false candle revision, or add another canonical observation. Lifecycle/feed/clock occurrences preserve their recorded order so repeated interruptions remain replayable.

A candle version changes only when its material displayed state changes. It preserves OHLCV, `revision`, ending boundary, elapsed/partial/capture/gap flags, quote count, price/volume provenance, and trace IDs. Up candles use their own `close > open`; down candles use `close < open`; equal open and close uses neutral muted gray. The volume bar always uses the same direction as its candle.

The reducer's clock advances monotonically from recorded receipt times. In live capture, the service records clock events when needed to close observed forming intervals; it does not create empty intervals. Replay sees those same close events. Ending an interval marks `elapsed`, not complete observation coverage. Sampled candles remain partial; capture beginning after a bucket boundary and source interruptions are separately flagged. Recovery preserves the affected gap flags. Late observations or reconciliations may revise an elapsed candle.

## SQLite and reconstruction

`Store` creates the configured parent directory and schema at startup. The default database is `data/market.sqlite3`; disposable tests use separate temporary or in-memory databases. WAL mode and foreign keys are enabled. Capture survives restarts and is not cleared for a clean Git tree.

| Object | Preserved data and constraints |
| --- | --- |
| `events` | `id INTEGER PRIMARY KEY AUTOINCREMENT`; source, symbol, kind; source and receipt timestamps; application identity and fingerprint; revision and nullable `supersedes_id` foreign key; canonical JSON payload. Unique `(source,symbol,kind,identity,revision)`. |
| `events_symbol_time` | Index on `(symbol,source_ms,id)` for trace/time access. |
| `events_kind_time` | Index on `(symbol,kind,source_ms,id)` for quote-status retrieval. |
| `events_fingerprint` | Index on `(source,symbol,kind,fingerprint)` for exact quote-repeat lookup. |
| `events_available` | Index on `(received_ms,id)` for availability inspection. |
| `candle_versions` | `(symbol,start_ms,revision)` primary key, triggering `event_id` foreign key, and complete candle JSON. Earlier versions remain available. |
| `latest_candles` | Latest revision for each symbol/interval; used by bounded history retrieval. |

Receipt IDs are the stable processing order, including ties and a possible operating-system clock adjustment. Original receipt values are preserved; the reducer clock never reverses. On restart, a new engine replays the accepted event log by ID. The latest saved candle view remains independently queryable; reconstruction must yield the same candle state. The duplicate-receipt counter is a process diagnostic, not an immutable total of every rejected network repeat.

## Replay and failure behavior

A replay connection freezes the saved event list at connection time and creates a fresh `CandleEngine`. It starts empty, applies each accepted observation/revision/feed/clock event in ID order, and spaces playback by nonnegative differences in original receipt times divided by speed. It never reads future candle revisions from `latest_candles`, uses today's clock to close every interval, or reinserts replay events into canonical live capture. Original source and receipt times and the original recording start are visible. Pause/resume retains position; restart reconstructs from zero; an empty recording and finished playback have explicit states. Live capture may continue independently while the display is in replay.

Backend source state, browser socket state, and source freshness are separate facts. A heartbeat does not change `last_source_ms`. Age is calculated from source time against the live browser clock, or against the recorded replay clock in replay. The full source age is always visible. For the verified delayed BHP.AX feed, stale status begins 30 seconds beyond its expected 20-minute delay; other symbols use 30 seconds unless their delay is explicitly verified and configured. The interface labels BHP.AX's published delay, so “receiving” does not imply real-time prices. Missing source time is unknown. Market closure is not inferred from silence or an old timestamp.

On an induced interruption, the backend stops Yahoo streaming and reconciliation, records the feed transition, retains saved candles, and leaves the browser/backend socket connected. The source time stays fixed while age rises. Resume starts one provider session; identity rules prevent exact repeats from double-counting. An application-socket failure has its own connection label and bounded frontend reconnect backoff. Neither failure erases the useful saved chart.

## Interface tokens, accessibility, and update cost

The actual tokens live in `frontend/src/tokens.css`. Long/short names are design-system terms; 4.1 had no trading controls, and 4.2 is long-only simulated accounting without a manual order ticket.

| Token | CSS variable | Value |
| --- | --- | --- |
| Background | `--background` | `#0B0E11` |
| Panel background | `--panel` | `#11161C` |
| Raised/control background | `--raised` | `#161D25` |
| Panel border | `--border` | `#29323D` |
| Hover/active divider | `--divider-active` | `#3B4858` |
| Interactive control boundary | `--control-boundary` | `#607286` |
| Primary text | `--text` | `#E7EDF4` |
| Muted text | `--muted` | `#9AA7B5` |
| Semantic up / long | `--up` | `#53C6A5` |
| Semantic down / short | `--down` | `#E6818A` |
| Focus / selection | `--focus` | `#8FB4FF` |
| Warning / stale | `--warning` | `#D8B36A` |

The shell uses CSS Grid/Flexbox, crisp one-pixel divisions, 0–2px corners, system sans-serif structure, and reliable local monospace numerals. Focus indicators, control boundaries, text labels alongside semantic colors, and keyboard-selectable interval rows make essential chart information available without hover. Status announcements are separate from ordinary tick updates. Small windows/zoom reflow or scroll without discarding controls. Reduced-motion preferences disable nonessential motion.

The chart is created once with one candlestick series and an aligned volume pane. Ordinary changes use `series.update`; corrections to existing older points use the library's historical-update flag. A newly appearing late interval requires a sorted reset with the visible range preserved. Bounded pruning also preserves the visible range. Initial snapshots/explicit Fit may fit content; ordinary updates do not repeatedly fit the chart. The frontend bounds displayed history while SQLite retains capture. Sockets, reconnect/age timers, crosshair listeners, resize observers, and charts are cleaned up on teardown.

The footer reports chart-update call duration measured with `performance.now`; backend status reports measured ingestion processing time. These measure local JavaScript/backend work, not completed screen paint or end-to-end Yahoo latency. During the actual browser audit, snapshot footers showed 0.00–0.20 ms chart-update calls; this is an observed sample, not a guaranteed frame budget. Actual verification results and remaining limits are in [verification.md](verification.md); source samples and browser/database evidence are in the repository's `evidence/` area.

The final browser audit caught two concrete defects: global table-cell styling widened a Lightweight Charts internal pane divider to 29 px, and mode reconnection briefly retained old replay status. Table styles are now scoped to the application's records table; the divider is 1 px. A mode reset clears previous status/timestamps/counts before its new snapshot, showing unknown/connecting rather than a stale replay value. Both fixes were checked in the actual browser and followed by a production build. [Curated browser observations](../evidence/browser-audit.md).

## Assignment 4.2 extension

The original root 4.1 report, recording, evidence and capture are preserved. The current implementation extends the same chart/feed/replay. Local numerical, independent-reference and browser outputs below are observed; exact hosted CI/publication verification remains in progress in [verification-4-2.md](verification-4-2.md).

### Responsibilities and storage

| File/object | 4.2 responsibility |
|---|---|
| `backend/strategy.py` | Pure Decimal configuration/validation, full-window SMA, equality-memory crossovers, pending orders, fills, fees/basis/P&L, audit/equity snapshots; no network/database/wall-clock dependency. |
| `backend/trading.py` | Original availability-ordered paper adapter, allowlisted dataset loading, deterministic isolated backtest IDs, SQLite results and chart/paper overview. |
| `backend/service.py` | Sends accepted stored events to the paper adapter and publishes account/indicator state alongside existing market updates. |
| `backend/main.py` | Strategy overview, bounded historical runs/retrieval and read-only replay indicator route. `CAPTURE_ENABLED=0` disables upstream startup for deterministic tests without disabling real local APIs. |
| `fixtures/historical/bhp-4-1.json` | Genuine read-only finalized Yahoo OHLC snapshot: 358 minute bars, immutable snapshot hash/provenance. |
| `fixtures/worked-eight.json` | Labeled synthetic assignment fixture with independent expected numerical/accounting values. |
| `strategy_runs` | SQLite `id TEXT PRIMARY KEY`, `kind`, `snapshot_id`, `last_event_id INTEGER`, `result TEXT` (JSON); stores `paper-v1` and isolated historical results in the existing configured database. |

`GET /api/strategy` returns paper state, datasets and chart points/signals/fills/config. `POST /api/backtests` accepts an allowlisted `dataset_id` (`yahoo-4-1` or `worked-eight`), optional fast/slow integers and UTC millisecond range. HTTP windows are bounded to `1 ≤ fast < slow ≤ 200`; engine configuration additionally validates its internal limits. Range end is exclusive by candle-start time. `GET /api/backtests/{id}` retrieves a stored historical result. `POST /api/indicators` accepts up to 600 candles and computes read-only batch indicator points; it cannot write orders or paper state. Historical engine inputs are bounded to 100,000 bars.

Historical run identity hashes snapshot SHA, strategy version `4.2-v1`, full configuration and selected range; cash/size/fees are fixed per allowlisted dataset. Repeating the same request returns its stored result, preserving economic determinism and keeping `paper-v1` isolated. The paper result is saved in the same SQLite file and rebuilt deterministically from original immutable market events on startup, so refresh/restart does not duplicate trades. The ledger is a frozen decision projection of original inputs, not a recomputation from corrected latest candles.

```mermaid
flowchart LR
  Q[Immutable quote event IDs] --> A[Availability-ordered paper adapter]
  H[Finalized Yahoo minute snapshot] --> B[Historical open then close adapter]
  A --> S[Shared Decimal SMA and ledger]
  B --> S
  S --> P[SQLite strategy_runs and isolated results]
  P --> V[Existing Vue chart and account/backtest inspectors]
  R[Independent pandas reference] --> T[Verification evidence]
  S --> T
```

### Indicator and accounting rules

Defaults for real BHP.AX paper/history are SMA(5)/SMA(20), AUD 10,000 starting cash, 10-share entry, AUD 1 per actual fill and zero slippage. The synthetic fixture uses 2/3, USD 1,000, two shares and USD 1 fees. Numeric inputs become Decimal from their stored string representation; calculations use precision 40. Indicator output keeps exact decimal strings plus floats for chart rendering. Display rounding never drives decisions. A fast/slow difference within `1e-10` is equal.

Each average includes its just-confirmed close and needs a full eligible window; otherwise it is null. The first nonzero side initializes without signaling. Equality retains that side; only a later opposite side emits one UP/DOWN. Gaps/ineligible bars reset windows and side. Duplicate completions, late revisions and older bars cannot rewrite emitted points or issue repeat orders. A new configuration/run keeps old rationale intact.

UP while flat creates a fixed-size BUY; DOWN while long sells the full position. Other signals create reasoned skipped orders (flat/no shorting, already long/no pyramiding, outside selected range or another pending order). Fill-time affordability includes the fee. Rejections change neither cash nor holdings. Entry fees are capitalized in total cost basis; exit fees reduce proceeds once. Marks preserve source time. Every snapshot exposes cash, held quantity, basis, mark/time, realized/unrealized P&L, fee total and equity; flat unrealized is zero. The invariants are equity = cash + marked holdings and equity − starting cash = realized + unrealized. Fills and completed round trips are separate counts.

### Paper availability versus historical final bars

Paper follows original market event IDs. Vendor bars do not feed paper decisions or fills. Finalized vendor aggregates can update the current account mark only when their interval end is no later than their receipt time and no older than the current mark. `mark_source`, `mark_event_id`, `mark_available_ms` and source time disclose that valuation input; this cannot change prior signals/orders/fills/equity snapshots. Initial capture-partial and flagged outage intervals are excluded; other fully observed sampled intervals may qualify without claiming complete exchange-trade coverage. A new interval's first accepted quote confirms the preceding sampled close. That event has already been consumed and cannot fill a new decision; only a subsequent accepted non-late quote can. Quotes with a correction link or source time older than the last processed source time are retained by 4.1 but ignored by paper, with an audit reason. Existing pending orders can execute before this quote confirms a later bar. The current forming bar never orders.

Paper's original sampled closes can differ from the visible corrected/finalized vendor chart; the UI must label that distinction. Late corrections never rewrite issued signals, orders, fills or historical account snapshots. A missing-minute jump or marked outage resets warm-up rather than filling fictional prices.

The genuine snapshot `yahoo-4-1` contains **358** finalized vendor bars from **2026-11-09 23:00 through 2026-11-11 03:22 UTC**, AUD/share units, raw Yahoo OHLC without application adjustment. Snapshot SHA-256: `919fe8716db104587c8f376b0552b865a61cd44f15cae0393b4c4f874bc5fa4d`. It was extracted read-only from original canonical 4.1 capture; vendor revision receipt history is not reconstructed. Source event IDs are retained. Recorded capture gaps are provenance, while genuine final vendor bars can still supply historical data; structural missing-minute gaps reset historical windows.

Historical chronology is explicit: at a new eligible bar open fill an already-pending order; only then reveal its close, update confirmed SMA and create a later pending decision. Final OHLC is assumed available at close. Earlier bars may warm up a selected start but cannot create actionable pre-start trades. A final pending order expires without a subsequent eligible price. Open positions are marked at the final known close; no forced liquidation occurs.

### Observed local verification and publication boundary

The default genuine historical run returned **9,990.74999237060544 AUD equity**, total P&L **−9.25000762939456 AUD**, return **−0.0925000762939456%**, 14 signals/orders, 11 fills, five completed round trips, 10 shares open and 11 AUD fees. Cash was 9,388.04998779296874; open basis 600.8500061035156; mark 60.27000045776367; realized P&L −11.10000610351566 and unrealized +1.8499984741211. The first historical UP at source candle time `1794266820` created a buy filled at next open `1794266880`, 59.875 × 10 plus 1 fee, leaving cash 9,400.25 and basis 599.75. The same economic result was observed through the actual browser; saved run `bt-1467499c08ac8d946575` and its snapshot are reproducible offline. Hosted Actions still requires the final pushed implementation SHA.

The supplied eight-bar fixture returned 990 equity, −10 realized, zero shares, two fees/two fills and one completed round trip. Final local checks passed: 45 backend tests +19 subtests, three independent pandas cases (maximum difference 1.4210854715202004e-14 at 1e-10 tolerance, no mismatches), 14 exact batch/incremental prefixes, two actual frontend/backend browser tests and a production build. Browser inspection confirmed both labeled SMA lines, UP/DOWN arrows, separate square fill markers and the linked account trace. Tests cover forming reversals, duplicate completions, affordability, final unfilled orders, future-data/revision prefix immutability, isolated repeat runs/restart and mark-only vendor updates. The workflow triggers on pushes to the submitted branch and uses disposable offline services; its exact hosted result, the milestone review/commit and anonymous access to the already-recorded 55-second 4.2 video remain pending. Actual evidence and commands are in [verification-4-2.md](verification-4-2.md).

### Final presentation review

The user delegated the review and requested a more natural interface (`prompts/04-review-and-polish.md`). The final pass uses sentence-case headings, larger essential text, a readable four-step crossover/order/fill/account story and expandable source/execution records. IDs and full timestamps remain available; the record shows unrounded execution prices. The original tokens, chart semantics, backend accounting and live/replay separation are unchanged. The final 1440×900 and 1280×800 screens, keyboard access, build and browser checks were observed again after these edits. AI assistance remains disclosed in `AI-USE.md`.

## Assignment 4.3 extension

Existing ingestion, candle processing, original paper trading and backtesting remain in place. `Service` now also owns one `AIWorkstation`. Accepted market data is saved first. The AI adapter consumes the same immutable event and persists its own account checkpoint before an AI update is broadcast. An AI persistence failure does not erase or block the canonical market event.

### File map and decision timing

- `backend/ai_state.py`: strict `Proposal`, bounded real-PNG validation and the causal `Run` adapter. Original quote availability produces live signals; recorded final bars use explicitly assumed close availability. Corrections never rewrite issued decisions.
- `backend/strategy.py`: the original Decimal engine now has an opt-in deferred-order mode, explicit authorization/cancellation and JSON checkpoints. The original default SMA account still orders automatically. The AI account cannot execute an awaiting-decision order. Authorization records an activation cursor; live fills need a strictly newer accepted event. Generic partial exits allocate fee-inclusive basis proportionally, while the default SMA/AI policy still closes the full holding.
- `backend/ai.py`: bounded authoritative context, bot lifecycle, one decision reservation per account/signal, post-response checks, transactional account/audit updates, read-only chat and chart analysis. Model waits happen outside the ingestion lock and SQLite transaction. The recorded session pauses its own clock during those waits.
- `backend/ai_config.py` / `ai_provider.py`: literal local configuration and free-tier-only Gemini REST/native-audio protocol adapters; no permanent keys in the frontend and no paid fallback.
- `backend/ai_audio.py`: origin-checked, one-session native audio relay, bounded frames, periodic fresh read-only context, 60-second limit and shielded cancellation cleanup.
- `frontend/src/AIWorkspace.vue`, `useVoice.js`, `frontend/public/pcm-worklet.js`: compact assistant tabs, trace/history, actual microphone PCM and provider PCM playback. `MarketChart.capture()` returns the actual rendered canvas, including overlays and panes.

A decision context binds run, symbol, source/receipt times, latest completed point, signal, account version and bot generation. The model returns the same context ID and symbol. Application checks run again after the response; a changed session, paused bot, superseding completed candle, account mutation, stale source or expired decision prevents authorization. New quotes during model latency cannot retrospectively fill an order. The model never supplies executable quantity and cannot call account/database tools.

### SQLite extension

| Table | Purpose |
|---|---|
| `ai_runs(id, mode, snapshot)` | Latest lossless JSON engine/adapter checkpoint per separate AI account. |
| `ai_decisions(id, run_id, context_key, created_ms, payload)` | Unique reservation and context/proposal/check/action/order/fill/before-after trace. `(run_id, context_key)` prevents duplicate evaluation. |
| `ai_events(id, run_id, kind, created_ms, payload)` | Append-only control, validation, execution and audio-session audit. |
| `ai_chat(id, created_ms, role, content, context_id)` | Last 40 bounded conversational messages; read-only account access. |
| `ai_analyses(id, created_ms, payload, image)` | Actual PNG bytes, hash, capture context and model interpretation. |

Validation plus approval/order changes share a SQLite transaction. A failed save restores the in-memory checkpoint and disables automation. A restart preserves history, marks interrupted decisions skipped, cancels unfilled AI orders and requires explicit enable. Existing market tables and original 4.1/4.2 reports/captures are retained.

### Source and design honesty

The original tokens and compact terminal remain shared. Live, recorded AI, deterministic history and original replay contexts are labeled separately. A background Yahoo feed inspector is explicitly labeled when the AI account is displayed. TEST MOCK providers are visibly labeled in the isolated browser harness. Required AI-use disclosure remains accurate despite the request for a natural, understated presentation.

Vision is read-only and includes actual PNG bytes, not just numerical context. PNG chunk checksums and bounded pixel decompression reject malformed images before a provider call. Native voice is also read-only: browser microphone frames are relayed to the model and model audio returns for playback. Mock protocol/audio tests are never proof of a live human conversation.

### Final 4.3 audit details

Run checkpoints copy mutable state so SQL rollback also restores the forming candle and cursor. AI marks include source/event/availability provenance, reject future-at-receipt and regressing source marks, and preserve old snapshots without invented IDs. Feed unavailability, pause and missing-minute gaps cancel approvals; a response must still refer to an awaiting order. Historical assistant context is bounded by that run's last known mark rather than the full saved snapshot. Chat/vision persist their bounded context and provider metadata, and saved images retain run identity.

The first chart view shows the latest 80 logical bars; Fit chart remains explicit. Incremental updates preserve pan/zoom. Transparent outgoing SMA segments prevent line interpolation across missing warm-up windows. The accessible numerical inspector remains authoritative.
# Unified MSFT class session — 10 December 2026

The default `Config` selects MSFT, `data/msft-presentation.sqlite3` and recorded dataset `yahoo-msft`. `scripts.start` serves one Vue/FastAPI instance on 5173/8000; `scripts.start_live_presentation` is an alias. The archived BHP database, submitted reports and old AI rows remain intact. Configuration rejects using the archived BHP capture path for MSFT.

`Trading` loads and checksums `fixtures/historical/msft-presentation.json` once at startup. Its `recording()` method supplies the same pinned bars and metadata to the recorded AI coordinator and historical backtest. The current selector exposes only this dataset. The live chart continues the same MSFT capture after the snapshot cutoff, while recorded AI/backtest identify their earlier original times. Their final-bar simulation assumes vendor bars available at interval close; it does not reconstruct original revision arrival order. The ordinary observation replay remains availability-ordered.

`backend/config.py:instrument_metadata` supplies verified instrument units. Service status, paper/AI accounts and the active chart inspector use MSFT/USD. The coordinator filters archived foreign-symbol decisions/chat/vision from the current UI and model history without deleting stored records; old foreign backtest retrieval is unavailable in the MSFT presentation. This prevents a BHP example from appearing beneath an MSFT chart.

The live walkthrough found Yahoo snapshots with summed minute volumes above their own reported session total, including a later MSFT snapshot. `YahooProvider.fetch_bars` excludes appended last-trade points even at minute boundaries and rejects volume for an inconsistent one-day snapshot while retaining price. Accepted corrections preserve `reported_volume` and a stable `volume_quality` reason; failure/recovery reconciles the bounded snapshot so older bad volume cannot silently remain valid. Earlier immutable observations/candle versions are retained. The MSFT partial-counter fallback above preserves useful observed volume where possible without claiming full-minute coverage. A known vendor value, including zero, always wins. Recorded AI and historical chart serialization retain partial/provenance flags from the same snapshot.

### Class capture migration and checkpoint safety

On startup `Store._rebuild_engine` compares reconstructed candle semantics with the latest saved versions. Changed derived values append a new version referencing their existing accepted event; all old versions and receipts remain. Unchanged candles retain the saved revision counter so a later update cannot collide. Repeating startup is stable. The same alignment runs after transaction rollback. A compatible MSFT recorded AI checkpoint restores paused, never enabled: its snapshot hash or exact retained source-ID/time/OHLCV prefix must match the pinned recording. Cash, fills and call count persist; pending execution is canceled.

### Four-instrument selector and chart SMA

`POST /api/instrument` accepts only MSFT, ANT, AAPL or BTC-USD. `backend/config.py` maps the symbols to isolated databases/snapshots and units. The application caches at most four workspaces, stops the previous provider/clock and cancels automation before starting the selected one. Existing browser queues receive resync; the selecting browser reloads, discarding old view requests and cached backtest selection. A running voice session blocks switching. The current service supplies all history/replay/AI/backtest routes.

`GET /api/chart-indicators` projects finalized, elapsed vendor OHLC into the existing pure SMA reducer. It includes no forming bar and writes no ledger/history. The frontend fetches initially and after bar changes with a150ms debounce, generation/symbol guards and cleanup. Chart lines use these corrected prices; signal/fill markers remain the original ledger’s. Selecting a ledger row shows its original indicator inputs. Following a forming candle displays the latest completed chart values and explicit UTC time. Recorded AI and backtest behavior is unchanged.

ANT/AAPL/BTC historical seeds retain original Yahoo HTTP metadata, receipt time, raw rejected volume and checksums. Their application-generated seed references are not Yahoo trade IDs. All three also produced actual WebSocket observations. Crypto volume stays unknown; no rolling `day_volume` allocation or fractional Bitcoin strategy was invented.

## QQQ five-minute paper-week extension

`Config.interval_seconds` explicitly permits 60/300, with QQQ default/required 300. `CandleEngine`, vendor normalization, Store, Service, Replay, chart corrections and indicator calculations use the configured interval; existing 60-second defaults remain compatible. SQLite `market_intervals(symbol PRIMARY KEY, interval_seconds)` rejects reopening the same symbol DB at another interval. New QQQ capture is isolated from every existing instrument.

`Trading` uses `paper-5m-v1` and persists `paper_authorizations(run_id PRIMARY KEY, symbol, interval_seconds, start_ms, end_ms, regular_session_only)`. Removing or changing saved restrictions is rejected. It reads original availability order; late/corrected historical quotes remain audit-only for issued decisions. The bounded regular-session calendar, source/receipt deadline and 30-second source freshness gate run before execution. Outages/missing intervals cancel pending work and reset warm-up. A durable `paper_control` finish event makes deadline/stop reproducible after restart. Vendor marks cannot create signals or fills.

`GET /api/paper-run` exposes the window, state, server clock, account and separate strategy ID. `POST /api/paper-run/stop` persists finish. Active run blocks ticker switching. `PaperOnlyProvider` disables all model requests without loading unrelated credentials; the QQQ interface hides assistant/bot controls. Other instruments retain their existing features.

`scripts/qqq_week.py` creates a seven-day manifest and separate SQLite path, builds/serves the production frontend bundle with the existing Vite preview proxy, starts a detached locked supervisor, holds an idle-sleep assertion and runs one owned backend/frontend. Child identity includes PID and exact start/command before orphan recovery. It samples a heartbeat/progress log, resumes exhausted Yahoo attempts with cooldown and saves final account at stop/end. It does not auto-start on reboot/login. Physical/network downtime produces missing observations rather than fabricated fills. Full operating constraints and genuine backtest provenance are in [qqq-week.md](qqq-week.md).

The Vue chart is still created once and updated incrementally, with interval-aware gaps/markers/corrections; SMA windows now mean 25/100 minutes for QQQ. HISTORICAL and REPLAY do not pause or mutate live paper. UTC remains the chart timezone. Unknown QQQ volume stays unknown; validated vendor five-minute volume may reconcile the chart. No daily/rolling counters are summed.
