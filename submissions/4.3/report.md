# Assignment 4.3 — Live Market Workstation

**NOT READY FOR CANVAS: human voice verification remains incomplete.** The application and the linked 58-second demonstration/process video work. The captioned recording has no audio and explicitly marks the missing human microphone exchange; it does not substitute for that required proof.

## Repository and submitted implementation

- Repository: [jakebutler22/live-market-workstation](https://github.com/jakebutler22/live-market-workstation); branch `codex/assignment-4-3`.
- Frozen, tested implementation: [1885ff34226ae117e1ce6c18b38cdf6469a7e35c](https://github.com/jakebutler22/live-market-workstation/commit/1885ff34226ae117e1ce6c18b38cdf6469a7e35c). Later commits contain documentation/evidence only.
- Exact implementation [push-triggered Actions run](https://github.com/jakebutler22/live-market-workstation/actions/runs/46560278428): **SUCCESS**.
- Supporting receipts/documentation: [cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c](https://github.com/jakebutler22/live-market-workstation/commit/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c).
- Demonstration video: **[Open/download the 58-second MP4](https://raw.githubusercontent.com/jakebutler22/live-market-workstation/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/demo.mp4)** — 1440×900, captioned, silent. [Recording metadata](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/video-metadata.json).

## What works

| Requirement | Verified behavior |
|---|---|
| Market dashboard and persistence | Real Yahoo quotes update candles and SQLite. Source and receipt timestamps, source age, nullable volume, revisions and replay are preserved. An induced source interruption retained the chart and recovered without duplicate observations. |
| Indicators, simulation and backtesting | SMA(5)/SMA(20), confirmed crossovers, long-only Decimal accounting and causal later-price execution pass independent checks. Original paper, historical, replay and AI states remain separate. |
| Decision API and automation | Real Gemini proposals pass strict schema, current context, strategy, freshness, affordability and automation checks before an order can wait for a later eligible price. |
| Grounded conversation | Real replies use backend run, market, indicator and account state. Conversation cannot place orders. |
| Chart vision | Actual chart PNG bytes, including candles, SMAs, volume and markers, reach the vision model. Saved bytes and hashes match SQLite and image retrieval. |
| Two-way audio | Browser microphone/native-provider relay and cleanup are implemented and tested with mocks. A real Gemini setup acknowledgment succeeded; human speech and audible reply remain unverified. |

[Full requirements and six-criterion audit](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/requirements-traceability.md).

## Real model result and design

The video uses a new genuine recorded Yahoo session, `ai-recorded-0e2bb81e69474434`, with live `gemini-3.5-flash-lite` responses. Three calls produced **BUY, SELL and HOLD**. Two later fills closed the position: **AUD 9,996.40 cash/equity, zero shares, AUD 2 fees and −AUD3.60 realized P&L**, paused at 49/358 bars. It is a partial recorded session, not current-market AI execution or a deterministic AI backtest. A different outcome from earlier runs is expected from a nondeterministic model; calls were not repeated for a preferred result. [Actual session, decisions, fills, conversation and image analysis](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/video-session.json).

The recording contains 317 genuine captures at their original timing, with an 80px caption footer outside unchanged app pixels. Its last segment presents the real frozen feed-gap regression and stored 111-test/75-subtest result, clearly labeled rather than portrayed as tests running in the video. Duration, decoded frames, original timestamps and the file hash were checked independently. It was recorded through Codex UI control, with natural pauses and concise captions; it is not represented as a human-operated recording. [Poster](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/demo-poster.jpg), [process note](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/video-process-note.html).

Yahoo observations pass through the backend adapter, validation and SQLite before chart publication. The shared SMA/account engine supplies bounded model context; application rules retain execution authority. Feed gaps, Pause and restart cancel unfilled approvals. Historical context excludes its snapshot's future tail, and failed SQLite writes restore the account and forming candle. Minute volume comes from Yahoo interval bars; cumulative session counters are not summed. [Design/schema](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/design-pipeline.md), [review](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/review-4-3.md).

During recording, the real conversation reply correctly stated 9,996.40 AUD/zero shares, and the real 49-bar chart interpretation identified the SMA lines, volume and fill markers with the correct account context. Earlier recorded checks are retained separately. An earlier image narrative misstated 55.635 as 55.5635, and another narrative comparison was imprecise. Model prose remains fallible; structured calculations and independent execution checks are authoritative. [Chat](https://github.com/jakebutler22/live-market-workstation/blob/1885ff34226ae117e1ce6c18b38cdf6469a7e35c/submissions/4.3/evidence/live-chat-final-source.json), [vision and image hash](https://github.com/jakebutler22/live-market-workstation/blob/1885ff34226ae117e1ce6c18b38cdf6469a7e35c/submissions/4.3/evidence/live-vision-final-source.json).

## Verification

- Local: **111 backend tests + 75 subtests**, five real frontend/backend browser tests with explicit TEST MOCK providers, production build and compile checks passed.
- Independent numerical comparison: three cases / 14 prefixes, zero mismatches; maximum error 1.42e-14 at 1e-10 tolerance. The eight-bar fixture ends at 990 equity, −10 realized P&L, zero shares and 2 fees.
- Exact-SHA hosted run: 111 + 75 and five browser tests passed. A separate remote clone with fresh locked dependencies, empty SQLite and no copied key/capture also passed 111 + 75/five browser tests, build, documented startup and an actual browser backtest.
- The genuine deterministic Yahoo historical result remains 9990.75 AUD equity, eleven fills/five round trips and ten shares open. It does not measure AI performance.
- Actual browser checks covered 1440×900, 1280×800, 1100×720, keyboard focus, usable targets and 125% CSS content zoom. Native browser zoom is not claimed. Chart-update work measured 0.1–2.5ms in observed samples; this is not end-to-end network/model latency.

[Verification and evidence](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/verification.md), [hosted receipt](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/hosted-actions.json), [independent clone](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/clean-checkout.json).

## Limits and submission steps

BHP.AX observations are sampled and approximately 20 minutes delayed; current volume may lag or be unknown. Recorded final bars assume close availability. Late revisions do not rewrite issued decisions, fills or prior ledger snapshots. Model confidence is not a calibrated success probability, and these results establish no future profitability.

The free-only key stays backend-side. `gemini-3.8-live` connected in the earlier setup check, with zero microphone/audio frames. The video shows Voice controls only, with a clear pending-verification caption. A genuine human question and audible native model reply still need verification and inclusion in the final combined 30–60-second submission recording. Use the [recorded sequence and narration](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/demo-script.md), to add the genuine spoken exchange when available, then verify the replacement video and update this status. [Code/data-path explanation](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/docs/presentation-guide.md), [actual AI-use disclosure](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/AI-USE.md).

The video was retrieved anonymously in full (HTTP 200) and by byte range (HTTP 206); all 4,351,583 bytes matched SHA-256 `9d32e76c5a9de1866dc4c5fa192a54d0cc87bff9ea26bb533453786d103552c0`. Repository, commit, Actions and supporting links were also checked anonymously; no visibility change or Canvas submission was made. [Access evidence](https://github.com/jakebutler22/live-market-workstation/blob/cfd1e6fe9f51b57ab6ce5deefa80a7f9d9ac075c/submissions/4.3/evidence/publication-access.json). Once the human voice/video requirements are verified, Canvas receives only this file named **report.md**. The original 4.1/4.2 submissions remain unchanged.
