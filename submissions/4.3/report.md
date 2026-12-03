# Assignment 4.3 — Live Market Workstation

**NOT READY FOR CANVAS: the recording still needs the model's spoken reply.** The user completed a real microphone exchange and confirmed hearing the reply through headphones. The edited demonstration preserves the question, visible reply transcript and Stop action, but the recorder did not capture headphone output. Runtime voice is user-verified; its audible video evidence is incomplete.

## Repository and submitted implementation

- Repository: [jakebutler22/live-market-workstation](https://github.com/jakebutler22/live-market-workstation); branch `codex/assignment-4-3`.
- Frozen, tested implementation: [1885ff34226ae117e1ce6c18b38cdf6469a7e35c](https://github.com/jakebutler22/live-market-workstation/commit/1885ff34226ae117e1ce6c18b38cdf6469a7e35c). Later commits contain documentation/evidence only.
- Exact implementation [push-triggered Actions run](https://github.com/jakebutler22/live-market-workstation/actions/runs/46560278428): **SUCCESS**.
- Supporting receipts/documentation: [cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c](https://github.com/jakebutler22/live-market-workstation/commit/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c).
- Edited video/evidence revision: [e11c791328c2f9846241a9ca5f59c2031c32437a](https://github.com/jakebutler22/live-market-workstation/commit/e11c791328c2f9846241a9ca5f59c2031c32437a); public-access receipt: [22c8c79575982eec4812205ceca80417b50481ef](https://github.com/jakebutler22/live-market-workstation/commit/22c8c79575982eec4812205ceca80417b50481ef).
- Demonstration video: **[Open/download the 52.5-second edited MP4](https://raw.githubusercontent.com/jakebutler22/live-market-workstation/e11c791328c2f9846241a9ca5f59c2031c32437a/submissions/4.3/evidence/demo-user-edited.mp4)** — 1914×1956, H.264/AAC, original microphone audio. [Edit and verification metadata](https://github.com/jakebutler22/live-market-workstation/blob/e11c791328c2f9846241a9ca5f59c2031c32437a/submissions/4.3/evidence/user-video-metadata.json), [poster](https://github.com/jakebutler22/live-market-workstation/blob/e11c791328c2f9846241a9ca5f59c2031c32437a/submissions/4.3/evidence/user-video-poster.jpg).

## What works

| Requirement | Verified behavior |
|---|---|
| Market dashboard and persistence | Real Yahoo quotes update candles and SQLite. Source and receipt timestamps, source age, nullable volume, revisions and replay are preserved. An induced source interruption retained the chart and recovered without duplicate observations. |
| Indicators, simulation and backtesting | SMA(5)/SMA(20), confirmed crossovers, long-only Decimal accounting and causal later-price execution pass independent checks. Original paper, historical, replay and AI states remain separate. |
| Decision API and automation | Real Gemini proposals pass strict schema, current context, strategy, freshness, affordability and automation checks before an order can wait for a later eligible price. |
| Grounded conversation | Real replies use backend run, market, indicator and account state. Conversation cannot place orders. |
| Chart vision | Actual chart PNG bytes, including candles, SMAs, volume and markers, reach the vision model. Saved bytes and hashes match SQLite and image retrieval. |
| Two-way audio | A genuine human question reached Gemini Live; the visible native reply and Stop are recorded. SQLite logged 119 microphone frames and 20 model audio chunks. The user confirmed hearing the reply through headphones. Only the question is audible in the video. |

[Full requirements and six-criterion audit](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/requirements-traceability.md).

## Real model result and design

The current video is edited from the user's 2 December 2026 screen recording. It shows the live Yahoo chart and persisted receipt, enabling the live AI monitor, a new grounded conversation, actual chart-image analysis and a genuine human Voice session. The active AI account is **AUD 10,000 cash/equity and zero shares**; this take does not demonstrate a new live AI fill. [Matching conversation, image and voice records](https://github.com/jakebutler22/live-market-workstation/blob/e11c791328c2f9846241a9ca5f59c2031c32437a/submissions/4.3/evidence/user-recording-session.json).

The edit removes waiting, permission dialogs and browser chrome. Six excerpts retain original playback speed and microphone audio. A five-second closing card explains the real feed-gap regression and previously verified 111-test/75-subtest result; it does not stage a new test run. The user's Desktop original is unchanged. No replacement speech or fabricated interface activity was added. The earlier agent-operated silent recording remains available as separate evidence, not as the user's recording.

The saved recorded HOLD decision visible below the live controls belongs to a different run, `ai-recorded-0e2bb81e69474434`. That earlier run used real `gemini-3.5-flash-lite` responses: BUY, SELL and HOLD, two later fills, **AUD 9,996.40 cash/equity, zero shares, AUD 2 fees and −AUD3.60 realized P&L** at 49/358 bars. Its account must not be confused with the active live account. [Earlier recorded-session evidence](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/video-session.json).

Yahoo observations pass through the backend adapter, validation and SQLite before chart publication. The shared SMA/account engine supplies bounded model context; application rules retain execution authority. Feed gaps, Pause and restart cancel unfilled approvals. Historical context excludes its snapshot's future tail, and failed SQLite writes restore the account and forming candle. Minute volume comes from Yahoo interval bars; cumulative session counters are not summed. [Design/schema](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/design-pipeline.md), [review](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/review-4-3.md).

The current conversation correctly reports AUD 10,000 and zero shares for `ai-live:BHP.AX:v1`. The new image analysis receives the actual 1868×624 chart PNG, SHA-256 `b6773261f6aa648947f5c183ae9e138c6e69c35a41820130f1759c94b6e79aac`, and describes the chart with its delayed-data limitations. Earlier recorded checks remain separate. Model prose is fallible: a previous vision narrative misstated 55.635 as 55.5635 and another comparison was imprecise. Structured calculations and independent execution checks remain authoritative. [Current provider image](https://github.com/jakebutler22/live-market-workstation/blob/e11c791328c2f9846241a9ca5f59c2031c32437a/submissions/4.3/evidence/user-chart-provider-input.png), [earlier chat](https://github.com/jakebutler22/live-market-workstation/blob/1885ff34226ae117e1ce6c18b38cdf6469a7e35c/submissions/4.3/evidence/live-chat-final-source.json), [earlier vision](https://github.com/jakebutler22/live-market-workstation/blob/1885ff34226ae117e1ce6c18b38cdf6469a7e35c/submissions/4.3/evidence/live-vision-final-source.json).

## Verification

- Local: **111 backend tests + 75 subtests**, five real frontend/backend browser tests with explicit TEST MOCK providers, production build and compile checks passed.
- Independent numerical comparison: three cases / 14 prefixes, zero mismatches; maximum error 1.42e-14 at 1e-10 tolerance. The eight-bar fixture ends at 990 equity, −10 realized P&L, zero shares and 2 fees.
- Exact-SHA hosted run: 111 + 75 and five browser tests passed. A separate remote clone with fresh locked dependencies, empty SQLite and no copied key/capture also passed 111 + 75/five browser tests, build, documented startup and an actual browser backtest.
- The genuine deterministic Yahoo historical result remains 9990.75 AUD equity, eleven fills/five round trips and ten shares open. It does not measure AI performance.
- Actual browser checks covered 1440×900, 1280×800, 1100×720, keyboard focus, usable targets and 125% CSS content zoom. Native browser zoom is not claimed. Chart-update work measured 0.1–2.5ms in observed samples; this is not end-to-end network/model latency.

[Verification and evidence](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/verification.md), [hosted receipt](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/hosted-actions.json), [independent clone](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/clean-checkout.json).

## Limits and submission steps

BHP.AX observations are sampled and approximately 20 minutes delayed; current volume may lag or be unknown. Recorded final bars assume close availability. Late revisions do not rewrite issued decisions, fills or prior ledger snapshots. Model confidence is not a calibrated success probability, and these results establish no future profitability.

The free-only key stays backend-side. Real session `voice-926e611ac0c14d5c` used `gemini-3.8-live`; SQLite event 233 records 119 microphone frames, 20 model audio chunks, one input transcript event and six output transcript events. The recording visibly shows the human question, matching reply and stopped microphone. The user confirmed hearing the reply through headphones; the agent does not claim to have listened to it. The missing recorded output cannot be recovered from this file. Record only a replacement 15–20-second Voice segment with system audio or speakers, verify both voices in playback, and replace that cut while retaining the 30–60-second total. [Exact recording steps](https://github.com/jakebutler22/live-market-workstation/blob/e11c791328c2f9846241a9ca5f59c2031c32437a/docs/demo-script.md), [code/data-path explanation](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/presentation-guide.md), [AI-use disclosure](https://github.com/jakebutler22/live-market-workstation/blob/e11c791328c2f9846241a9ca5f59c2031c32437a/AI-USE.md).

Anonymous full download (HTTP 200) and byte-range access (HTTP 206) were verified. The edited MP4 is 19,913,869 bytes, SHA-256 `a12a37e34c92b9121a1fab937ba7f14c9fdffa5feb4861430315e1661a2440a6`; all five linked supporting files matched their local copies. These checks are separate from the earlier silent video. [Video access evidence](https://github.com/jakebutler22/live-market-workstation/blob/22c8c79575982eec4812205ceca80417b50481ef/submissions/4.3/evidence/user-video-access.json). After the recorded reply audio is added and the replacement link is verified, Canvas receives only this file named **report.md**. The original 4.1/4.2 submissions remain unchanged. No repository visibility change or Canvas submission was made.
