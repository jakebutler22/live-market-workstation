# Explaining the workstation in class

Use this as the actual code/evidence map. Real Gemini chat, chart-image analysis and a three-call recorded AI-account session are now observed. Native audio setup succeeded, but the user cannot test the microphone now: human speech/audible response and the combined video remain incomplete. Final current-source, clean-checkout and hosted checks are still being finalized.
## Follow one fact through the system

| Part | Actual file/function | Plain explanation |
|---|---|---|
| Yahoo input | `backend/provider.py`, `YahooProvider.run` / `on_message` | One backend-owned Yahoo WebSocket receives sampled observations. Browser reconnects do not start another source. |
| Normalization/candles | `backend/market.py`, `normalize_quote`, `CandleEngine.apply` / `_candle` | Validate symbol/price/times, then place an observation in its UTC minute using source chronology rather than receipt order. |
| Durable record | `backend/store.py`, `Store.append` | Save immutable accepted events and candle versions transactionally before publishing them. Fingerprints are application IDs, not Yahoo trade IDs. |
| Browser update | `backend/service.py`, `Service.ingest`; `main.py` live route | A saved snapshot plus queued WebSocket updates keeps the chart in sync without losing the history/stream handoff. |
| Chart | `frontend/src/MarketChart.vue`, `snapshot` / `update` / `strategy` | One Lightweight Charts instance draws candles, corresponding vendor volume, SMA lines and different signal/fill shapes. |
| SMA/cross | `backend/strategy.py`, `batch_sma`, `batch_indicators`, `StrategyEngine.close_bar` | Full eligible trailing windows; equality remembers the last nonzero side. The first side initializes and forming candles do not order. |
| Paper/history timing | `backend/trading.py`, `Trading.consume` / `backtest`; `run_backtest` | Captured quotes keep original availability order. Final-bar history uses an explicit next-open assumption. The two account paths stay isolated. |
| Account | `StrategyEngine.execute_pending` / `_account` | Fees, basis, cash, holdings and realized/unrealized P&L reconcile in Decimal. Current mark provenance is separate from an old trade. |
| Deferred AI permission | `StrategyEngine.authorize_signal` / `cancel_pending` | An AI session cannot execute its signal until deterministic application authorization. Approval still needs a later eligible price. Pause cancels unfilled work. |
| Model request | `backend/ai_provider.py`, `GeminiProvider.generate` | A fixed, bounded Google request carries backend context, optional structured schema and actual image bytes. No model tools or database access. |
| Context/validation/persistence | `AIWorkstation.context` / `evaluate` / `_reason` / `transaction` / `_attach_fill`; `Run` and `Proposal` | Server context enters the strict model schema, then current-state policy checks authorize or skip; account and trace commit together and a later fill links back. Mocked backend and real-browser tests pass; real provider records separately prove a checked later fill and legitimate HOLD outcomes. |
| Chart image | `MarketChart.vue`, `capture`; `AIWorkspace.vue`, `capture` / `analyze` | `chart.takeScreenshot(true, false)` exports the actual rendered chart with its layers/panes to PNG; preview metadata and inline image transmission must be verified end to end. |
| Voice | `frontend/src/useVoice.js`, `start` / `receive` / `playback` / `stop`; provider `voice` | Real getUserMedia + AudioWorklet sends PCM to a backend relay and plays native provider audio. A 60-second frontend cap/stop cleanup exists in code; actual human/provider proof is still blocked. |

## Short answers to likely questions

**Why 5 and 20?** They are the established 4.2 defaults and allow a readable short/long comparison on this recorded minute dataset. They were not optimized to make the submitted losing backtest attractive.

**What is a completed candle?** Its source interval has ended under the recorded clock. That does not mean every exchange trade was captured. Sampled/partial coverage, initial capture-partial intervals, gaps and final vendor reconciliation are labeled separately. Only eligible confirmed inputs enter trading decisions.

**How do the SMA and AI work together?** The intended 4.3 policy lets a confirmed UP ask for BUY approval while flat, and DOWN ask for SELL while long. HOLD or a conflicting/invalid/stale answer creates no fill. The model does not choose arbitrary size or override the account engine. The actual recorded session produced three checked live-model decisions and later BUY/SELL/BUY fills, separate from deterministic mocked tests.

**What does the model receive?** A bounded server-built snapshot of symbol/timeframe, source/receipt/freshness/feed state, recent completed observations, actual SMA/signal and simulated account/trade facts. Chat/image/voice share that authoritative context, with image observations separated from exact numerical calculations. The source builds this context and mocked backend/browser tests inspect it. A Gemini key is configured; a live request still needs confirmation that the project has no billing, then actual compatibility verification.

**How can an invalid answer affect money?** It cannot bypass validation. The schema and deterministic policy must pass; after an asynchronous reply the server rechecks current context, automation generation, cash/holdings and duplicate identity. Only then can a deferred order become eligible for a later fill. A provider error is not replaced by a fake decision.

**How is P&L calculated?** Equity is cash plus marked shares. Unrealized P&L is marked position value minus fee-inclusive basis; realized P&L is net sale proceeds minus allocated basis. Entry fees enter basis once, exit fees reduce proceeds once. Equity minus initial cash equals realized plus unrealized P&L. Flat unrealized is zero.

**How do you avoid looking ahead?** In the original quote path, a quote used to confirm the preceding interval cannot fill its new order. Historical processing fills an existing pending order at a subsequent eligible open, then reveals that bar's close. AI approval needs a still-later eligible event after approval. Late revisions do not rewrite earlier decisions or fills.

**Does the backtest prove profitability?** No. The preserved actual run lost about AUD 9.25 on AUD 10,000. It uses one available equity snapshot, so it is not a delisted/universe study and cannot rule out survivorship bias. Short coverage, sampled data, gaps and idealized fills limit realism. No optimization study or future-performance claim is made.

**How do you know it is vision?** The browser must preview a real nonblank chart export and the provider request must contain its actual image bytes/hash. A prompt containing only OHLC/SMA numbers is not vision. Offline wire-format tests exist, but a real model has now received the chart, with identical image hash in provider input, SQLite and HTTP retrieval. One earlier vision narrative misquoted 55.635 as 55.5635; do not treat free text as exact numerical authority.

**What makes the audio real-time?** A genuine bidirectional provider socket carries actual microphone PCM16/16kHz and native returned PCM/24kHz. Speech recognition plus browser TTS would not meet this feature. Fake sockets prove protocol/cleanup only; the real provider handshake is verified, but counts are zero mic/audio/transcript events. The user cannot test human speech/audible reply now, so that required exchange remains BLOCKED.

**Which tests are mocked?** Provider HTTP/socket failure and deterministic AI browser/account scenarios use labeled doubles/synthetic keys. Prior Yahoo integration and historical bars are genuine recorded evidence. A local checkpoint passed 111 tests plus 75 subtests; four real frontend/backend browser tests passed with explicit TEST MOCK provider/coordinator/audio doubles. New outage/context corrections need their final backend rerun. Real text/vision/decision calls are separately observed; human microphone/spoken reply is not.

**What happened with the supplied key?** The earlier credential was Geoapify and stayed under its actual local provider name. A separate Gemini key is now configured. The user has now explicitly confirmed billing is disabled/free-only and the guard is enabled. Real model text/image/decision calls and a native setup acknowledgment have now succeeded without paid fallback. Human spoken interaction is still unverified. Neither key is exposed in the report/browser.

## A small accounting example to explain

The preserved genuine historical trade is not an AI trade: its UP confirms the 23:27–23:28 UTC candle and the next-open fill buys ten shares at 59.875. Price cost 598.75 + fee 1 gives basis 599.75, leaving cash 9,400.25. The separate supplied eight-bar fixture ends at 990 with −10 realized, zero shares and 2 fees. Say which example is genuine history and which is synthetic.

For a new 4.3 presentation, replace this with an actual persisted AI decision ID only after provider/context/check/order/fill-or-skip/account evidence exists. A legitimate live HOLD with unchanged account is valid; do not manufacture a BUY story or claim a perfect grade.


## An actual AI trade to explain

Use `ai-recorded-532d03ee612d4cb6`, not a fabricated example. A real Flash-Lite BUY proposal for the confirmed UP was checked against symbol/context/alignment/account/generation, approved, and filled at the subsequent 59.875 open. Ten shares plus one fee leave9,400.25 cash and 599.75 basis. A later SELL and BUY also passed independent checks; the three-call limit paused at 50/358 bars. End equity is 9,995.40 with ten shares open and three fees. The original paper account was not overwritten. [Exact live-model/recorded-market trace](../submissions/4.3/evidence/live-ai-decision-trace.json).

For a skipped example, use the preceding DOWN while flat: the server skipped it before contacting the model, because shorting is disabled. Do not call that a model HOLD. For voice, explain only the actual successful setup and its zero frame counts; do not imply an exchange occurred when the user could not test the microphone.


## Lead with the current-source run

Use `ai-recorded-4062d76535a348ad`: one real checked BUY fills later at 59.875×10 +fee 1, leaving9400.25 cash and 599.75 basis. Two genuine HOLDs create no additional trades. The cap pauses 90/358 bars with equity10000.35 and ten shares open. The earlier three-fill record is a separate observation. Do not compare different-length runs to claim AI outperformance. Final-source chat and actual full 90-bar vision have live receipts; narrative remains fallible/read-only. Native setup is real, but the user cannot test human voice now. Do not claim or fabricate the audible exchange.


## Frozen implementation and independent reproduction

Verified implementation `1885ff34226ae117e1ce6c18b38cdf6469a7e35c` is pushed to `codex/assignment-4-3`. Its actual push-triggered [Actions run](https://github.com/jakebutler22/live-market-workstation/actions/runs/46560278428) succeeded:111 tests/75 subtests in4.04s, five browser tests in14.9s, independent3cases/14prefixes and build. [Hosted receipt](../submissions/4.3/evidence/hosted-actions.json), [concise job output](../submissions/4.3/evidence/hosted-results.txt).

A genuinely separate remote clone, fresh local venv/npm/browser cache and no copied credentials/capture passed111+75 in2.01s, five browser tests in38.9s and build210ms. SQLite initialized empty, documented scripts.start served5173/8000, and an actual browser backtest reproduced9990.74999237060544 equity/11 fills/ten shares. [Clone receipt](../submissions/4.3/evidence/clean-checkout.json), [browser](../submissions/4.3/evidence/clean-checkout-browser.jpg). An initial manual5175 launch correctly hit the source-origin allowlist; using documented ports resolved it without application/security changes. Canonical capture was restored, source receiving, bot disabled and history retained.

Human microphone input, audible reply and the accessible combined30–60s video remain unverified/blocked. Native setup is not a speech exchange. The report remains NOT READY; no other implementation, hosted or clean-checkout work is pending.
