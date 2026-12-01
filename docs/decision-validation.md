# Decision validation and simulated execution

**Implementation boundary:** shared engine, authoritative coordinator, strict guards and transactional trace are implemented. Final local checks passed111 backend tests/75 subtests and five explicit TEST MOCK/frontend/backend browser tests. Separate real Gemini records prove checked recorded-market execution, HOLDs, chat and actual image delivery. Human speech remains unverified; hosted/clean-checkout receipts follow the freeze.

## Who controls the account

The model proposes BUY, SELL or HOLD. The server supplies market/indicator/account facts and calculates permitted quantity. The Decimal `StrategyEngine` changes cash, holdings, basis, fees and P&L only when an authorized simulated order later fills. Conversation, image interpretation and voice are read-only. Original 4.2 paper and deterministic historical runs remain separate from AI-session accounts.

| Stage | Required check | Failure outcome |
|---|---|---|
| Provider attempt | Compatible key, nonbilling/free confirmation, allowed model, request deadline/quota | Record unavailable/not configured; no paid retry/fallback or order |
| Response schema | BUY/SELL/HOLD only; finite confidence in [0,1]; bounded rationale, supported alignment/risk flags; no unexpected executable fields | REJECTED with a fixed reason; account unchanged |
| Identity | Correct symbol, timeframe, source candle/signal, run and context hash/reference | SKIPPED if unrelated or stale |
| Market | Known source time/age, acceptable freshness including documented ASX delay, eligible completed interval, sufficient indicator window | HOLD/SKIPPED for missing/stale/provisional data |
| Strategy | Confirmed UP may approve BUY while flat; DOWN may approve SELL while long; initial/equal/no signal cannot trigger | HOLD/SKIPPED on conflict/no eligible signal |
| Account | Finite positive price, server quantity, position cap, fee-inclusive cash or holdings, no leverage/shorting | SKIPPED/rejected; no account mutation |
| Lifecycle | Automation enabled, same generation, one bounded request per eligible signal, evaluation budget not exhausted | SKIPPED when disabled/paused/canceled |
| Current state | Recheck context/account/source after asynchronous provider response and before approval | SKIPPED when state changed |
| Identity/transaction | Server idempotency key/unique decision, serialized atomic state + trace persistence | No duplicate or partial order/account update |
| Later execution | An event/open strictly after decision approval in availability order, not the consumed confirmation input; normal fill-time checks still pass | Remain pending or expire/cancel with reason |

Model confidence, when present, is self-reported, not a calibrated probability of profitable trading. The model never sets arbitrary order quantity or execution price.

## Core functions that already exist

`backend/strategy.py` can instantiate `StrategyEngine(..., defer_orders=True)`. Confirmed signals remain non-executable until `authorize_signal` succeeds. Authorization validates the signal and approval boundary; it does not fill immediately. `execute_pending` accepts only a later eligible event and rechecks account constraints. `cancel_pending` stops awaiting/approved work without erasing completed fills. JSON `export_state` / `from_state` retains equality memory, pending reference and account state; invalid restored derived state is rejected. Existing non-deferred 4.2 behavior must continue to match its historical economics.

The targeted tests also exercise partial sales: allocate the appropriate entry-fee-inclusive basis once, subtract an exit fee once, and count a completed round trip only when flat. This is a tested accounting rule, not a new manual trading ticket or permission for the model to select arbitrary sizing.

## Context and trace to persist

The coordinator must retain a decision ID and live/mock mode; provider/model; bounded sanitized context or reproducible reference/hash; source observation/candle and signal IDs; source, receipt, request, response and approval times; proposed action/rationale; schema/policy/current-state result and skip reason; final action; order/fill IDs; and account before/after. SQLite `ai_runs` stores checkpoints, `ai_decisions` uniquely binds `(run_id,context_key)`, `ai_events` records ordered lifecycle/trace entries, `ai_chat` stores bounded conversation and `ai_analyses` retains exact image bytes/metadata. `POST /api/ai/decision` accepts no financial order parameters; `AIWorkstation.context`, `evaluate`, `_reason`, `transaction` and `_attach_fill` build/check/commit the path. Never store credentials or claim an application-generated ID came from Yahoo or Google.

A changed chart can legitimately show a corrected vendor candle while an issued decision retains the original sampled inputs. Do not rewrite old ledger rationale to match a later revision. Current marks can advance with separately visible source/event/availability provenance, without changing old fills/equity snapshots.

## Pause, gaps and failure races

Pause must disable the run immediately, increment/invalidate its generation and cancel approved-but-unfilled work. A request already in flight may finish but cannot authorize after that pause. Reconnect/restart and repeated HTTP/stream completions must not duplicate a decision/order/fill. A source outage must cancel awaiting/approved live work before a recovery quote can fill it. A database rollback must not leave a publishable unsaved account mutation. No stored final-current table can leak a later revision into earlier recorded-session decisions. Historical chat context must stop at the selected result's known mark/cutoff and carry its own source/event/version, rather than a future snapshot tail or unrelated live identifiers.

For a recorded final-bar AI session, disclose that the bar snapshot is final history and advance in its explicit causal order. AI approval must wait for a subsequent eligible open after approval; a previously consumed open is not reused. Keep this session isolated from the ordinary paper account and deterministic SMA backtest. A live model returning HOLD is valid evidence; do not repeatedly ask for BUY to create a preferred demonstration.

## Current automated result

`tests/test_ai_workstation.py` now exercises aligned BUY/SELL with later-open fills, legitimate HOLD/conflict/risk skips, malformed/wrong-context proposals, provider failures without fake replies, pending response revalidation against time/market/account/pause, idempotent duplicate requests, three-call enable budget, fill-time price jumps, live freshness, disabled/provisional/no-history skips, atomic SQL rollback and read-only grounded chat/exact image persistence. Together with provider/core/baseline/API/audio tests, the main session reported 111 tests plus 75 subtests passed after input/audio guard fixes; source-gap/restart/context/marks/rollback regressions passed the final backend rerun. Five browser tests also passed, including the explicit mocked later-fill/grounding/image/voice-failure paths. No real provider or human mic proof follows from the mocks. Separate real decision and text/vision evidence is linked below; human voice remains unverified.

## Verification checklist

Offline tests must cover valid BUY/SELL/HOLD; malformed/missing/extra fields; confidence NaN/out-of-range; wrong symbol/context; no warm-up/provisional signal; stale market; conflicting recommendation; cash/holdings/quantity/cap failure; provider timeout/quota/unavailable; duplicate decisions; disabled automation; pause in flight; atomic rollback/restart; and later-event authorization timing. Browser tests must show executed and skipped traces with actual balances while marking their provider doubles as mocked.

A separate actual model request sequence has now been tested using genuine recorded context. The [live trace](../submissions/4.3/evidence/live-ai-decision-trace.json) links the proposal, independent checks, later executed or prechecked skipped action and persisted account. The decision/text/vision path is VERIFIED LIVE separately; actual human voice remains BLOCKED despite a successful native setup acknowledgment. Current status is maintained in [requirements traceability](requirements-traceability.md).


## Input and audio corrections

`Proposal` rejects malformed/non-object JSON, unsupported or extra fields, nonfinite confidence and empty trimmed rationale. HTTP AI request models reject unexpected fields, so a client cannot add financial order parameters. `chart_image` verifies complete bounded PNG structure, CRCs, supported dimensions and decompressed scanline length; a forged header/truncated image cannot reach the provider. The browser's captured PNG is independently hashed and compared through provider-double input and stored retrieval.

Audio message guards reject non-object JSON, invalid base64, odd/oversize PCM16 frames, wrong sample-rate/MIME and excessive frame rate before forwarding. `ai_audio.py` cancels child tasks and closes its provider context inside shielded final cleanup; disconnect, explicit stop and error paths are covered. Browser synthetic-input tests verify actual resource release. None of these checks substitutes for a human/live-provider voice exchange.


## The actual checked session

Run `ai-recorded-532d03ee612d4cb6` used the real Flash-Lite model on the genuine Yahoo snapshot. Four decision records contain one flat/DOWN precheck skip without a model call, then three actual aligned proposals checked APPROVED and filled later as BUY/SELL/BUY. The first actual decision `decision-44c9e401c3cc48e6b7feafcc8a69bb81` belongs to UP signal `1794266820`, context `ctx-b2cf9ad4eeb7755ced2c6101f035cf22`. Its next-open fill at 59.875 ×10 plus 1 fee leaves 9,400.25 cash and 599.75 basis. All model confidence values remain self-reported, not calibrated success probabilities.

The three-call cap paused the session at 50/358 bars with cash 9,396.7999954223633, quantity 10, equity 9,995.4000015258789 and fees 3. The original paper account remains separate. [Trace and exact balances](../submissions/4.3/evidence/live-ai-decision-trace.json). This is not a full deterministic AI backtest and no original vendor-revision timing is claimed.


## Current-source verified result

The current [real-provider session](../submissions/4.3/evidence/live-ai-final-source.json), `ai-recorded-4062d76535a348ad`, made three calls: one approved BUY and two HOLDs. The BUY's later 59.875×10 +fee 1 leaves 9400.25 cash/599.75 basis. It paused 90/358 bars with ten shares, equity10000.349983215332, realized 0/unrealized 0.349983215332. Precheck skips did not call the provider. The earlier BUY/SELL/BUY run is preserved separately and is not substituted for this nondeterministic result. Final backend 111+75passes after gap cancellation, historical cutoff, monotonic marks and deep-copy rollback fixes; mocked browser proof remains distinct from actual provider records.


## Frozen implementation and independent reproduction

Verified implementation `1885ff34226ae117e1ce6c18b38cdf6469a7e35c` is pushed to `codex/assignment-4-3`. Its actual push-triggered [Actions run](https://github.com/jakebutler22/live-market-workstation/actions/runs/46560278428) succeeded:111 tests/75 subtests in4.04s, five browser tests in14.9s, independent3cases/14prefixes and build. [Hosted receipt](../submissions/4.3/evidence/hosted-actions.json), [concise job output](../submissions/4.3/evidence/hosted-results.txt).

A genuinely separate remote clone, fresh local venv/npm/browser cache and no copied credentials/capture passed111+75 in2.01s, five browser tests in38.9s and build210ms. SQLite initialized empty, documented scripts.start served5173/8000, and an actual browser backtest reproduced9990.74999237060544 equity/11 fills/ten shares. [Clone receipt](../submissions/4.3/evidence/clean-checkout.json), [browser](../submissions/4.3/evidence/clean-checkout-browser.jpg). An initial manual5175 launch correctly hit the source-origin allowlist; using documented ports resolved it without application/security changes. Canonical capture was restored, source receiving, bot disabled and history retained.

Human microphone input, audible reply and the accessible combined30–60s video remain unverified/blocked. Native setup is not a speech exchange. The report remains NOT READY; no other implementation, hosted or clean-checkout work is pending.
