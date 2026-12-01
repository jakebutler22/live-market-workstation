# Assignment 4.3: Live Market Workstation

**NOT READY TO SUBMIT.** Real decisions, conversation and chart-image analysis work. Native audio connects, but the user cannot test the microphone now, so human two-way speech and the combined video remain blocked. Exact clean-checkout, hosted revision and publication receipts are pending.

## Project information

- [GitHub repository](https://github.com/jakebutler22/live-market-workstation), `codex/assignment-4-3`.
- Verified 4.3 implementation/direct commit: **pending**.
- Exact hosted Actions: **pending**.
- Accessible 30–60-second combined demonstration/process video: **pending, human voice unavailable**.

## Completed work

I extended the existing Vue/FastAPI/SQLite terminal. Yahoo source/receipt age, candles/volume, SMA5/20, paper trading, causal backtesting and replay remain, and previous submissions are unchanged. Conversation, Chart and Voice share one backend context and a separate simulated AI account.

|Feature|Actual result|
|---|---|
|Decision API/bot|Real Flash-Lite responses are checked for schema, strategy, account, freshness/context and automation state before later simulated execution.|
|Current recorded session|Three live-model calls produced one BUY and two HOLDs; one later fill, no retries for a preferred answer.|
|Grounded chat|Real reply correctly cited selected run, cash, holdings, price, source and latest HOLD. Generic narrative limitations remain disclosed.|
|Chart imagery|Actual candles/SMA/volume/markers PNG reached real vision; exact image hash matches SQLite and HTTP.|
|Native audio|Real setup ACK only, with zero mic/audio frames. Human question/audible reply unverified.|
|Checks|111 backend tests/75 subtests;5 real-local-app browser tests with explicit TEST MOCK providers; independent numerical comparison and build pass.|

## AI decision and automated trading

A confirmed UP while flat can ask for BUY approval; DOWN while long can ask for SELL approval. HOLD, conflict, invalid/stale response or paused automation cannot create a fill. The model cannot choose arbitrary size or mutate balances. Approval needs a later eligible quote/open; source gaps/pause/restart cancel old unfilled work.

Current-source run **ai-recorded-4062d76535a348ad** uses genuine recorded Yahoo bars and a live model, not current-market execution. One checked BUY filled at 59.875×10 plus fee 1, giving **599.75 basis /9400.25 cash**. Two HOLDs caused no further fills. The cap paused at **90/358 bars**, ten shares, equity **10000.349983215332**, realized 0/unrealized 0.349983215332 and one fee. This partial nondeterministic session is not a full AI backtest or proof of outperformance. Earlier BUY/SELL/BUY proof is retained separately.

## Text, vision and live audio

Actual runtime models are **gemini-3.5-flash-lite** for text/images/decisions and **gemini-3.8-live** for native setup. The user confirmed a nonbilling/free-only Gemini project. No billing, paid fallback or automatic retries were enabled. Keys stay backend-only; the earlier Geoapify key was never sent to Google.

Final-source chat got 9400.25 cash, ten shares,60.0099983215332price, source event and latest HOLD right. Its generic strategy comparison was imprecise, so account_scope was clarified. Final full 90-bar image interpretation was correct; an earlier narrow-image reply misstated 55.635 as 55.5635. These free-text limitations are preserved. Structured prices/calculations and deterministic account checks remain authoritative.

Native voice uses real microphone/AudioWorklet PCM and a backend provider socket, not browser TTS. The real handshake has0 mic/0 audio frames. The user's inability to test now is an explicit remaining requirement, not permission to fake speech or reuse a silent recording.

## Key design decisions

Context names the selected account and only its known historical cutoff, never another run's decision/future bars. The server revalidates after asynchronous requests. SQLite commits account/trace together and rollback restores a deep checkpoint; marks carry monotonic known source/availability. Original paper/history and AI accounts stay isolated.

Automation starts disabled, capped at three decisions/enable and six model attempts/minute. Chat/image/voice are read-only and bounded. The compact terminal keeps its chart dominant, source/failure states visible and technical records inspectable.

## Verification and results

Final backend: **111 tests plus 75 subtests, 1.72s**, one existing non-failing test-client warning; compileall passed. Numerical: **3 cases,14 prefixes, zero mismatches**, max 1.4210854715202004e-14 below 1e-10. Browser: **5 tests, 9.8s**, actual frontend/backend with explicit TEST MOCK providers, including stale-view/draft/image guards and CSS 125%content zoom. Native browser zoom is not claimed. Build:25 modules/320.90 kB JS/107.28 kB gzip/131ms.

Actual Yahoo 8868 at 55.54 matched API/SQLite/candle. An induced outage held source/receipt fixed as age 20m14→20m31; browser stayed connected and recovery reached 9056, zero duplicate groups. The preserved full deterministic 4.2 result remains AUD 9990.75 from 10000/−0.0925%, separate from this partial AI session. Exact clean-checkout and hosted revision receipts are pending.

## Failure handling and revised approach

Regression/audit fixed audio cleanup, malformed JSON/full PNG validation, stale approvals filling on recovery, historical context future-tail/foreign IDs, old marks and shallow rollback checkpoints. Earlier real narrative errors remain disclosed rather than hidden behind a success claim.

## Remaining limitations

Human spoken input/native audible response and combined 30–60-second video remain BLOCKED because the user cannot test the mic now. Exact clone/hosted SHA/access links are pending. Model output varies and can misstate narrative facts. Yahoo is sampled/delayed; final-bar fills are an assumption and one limited equity snapshot cannot remove survivorship/overfitting risk. No real-money execution or perfect-grade claim exists.

## Supporting documentation

**Immutable links pending verified revision:** traceability, integration/validation notes, actual model/image/account records, tests/browser/failure/clone receipts, exact Actions, AI-use and combined video. The upload will use real full URLs and the frozen SHA, with a later report-only commit if needed.

Canvas receives only this file, named **report.md**. Prior reports stay unchanged; Codex does not submit to Canvas.
