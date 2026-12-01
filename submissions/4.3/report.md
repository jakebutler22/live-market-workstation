# Assignment 4.3 — Live Market Workstation

**NOT READY FOR CANVAS.** The local application, real text/image integrations, simulated execution and reproducibility checks work. A genuine human microphone exchange and the accessible combined 30–60-second video remain missing. Native audio setup alone does not verify spoken interaction.

## Repository and submitted implementation

- Repository: [jakebutler22/live-market-workstation](https://github.com/jakebutler22/live-market-workstation); branch `codex/assignment-4-3`.
- Frozen, tested implementation: [1885ff34226ae117e1ce6c18b38cdf6469a7e35c](https://github.com/jakebutler22/live-market-workstation/commit/1885ff34226ae117e1ce6c18b38cdf6469a7e35c). Later commits contain documentation/evidence only.
- Exact implementation [push-triggered Actions run](https://github.com/jakebutler22/live-market-workstation/actions/runs/46560278428): **SUCCESS**.
- Supporting receipts/documentation: [5a9de08e473e794450dda9a252d7ead87e3bdf07](https://github.com/jakebutler22/live-market-workstation/commit/5a9de08e473e794450dda9a252d7ead87e3bdf07).
- Demonstration video: **MISSING — no recording or URL is claimed.**

## What works

| Requirement | Verified behavior |
|---|---|
| Market dashboard and persistence | Real Yahoo quotes update candles and SQLite. Source and receipt timestamps, source age, nullable volume, revisions and replay are preserved. An induced source interruption retained the chart and recovered without duplicate observations. |
| Indicators, simulation and backtesting | SMA5/20, confirmed crossovers, long-only Decimal accounting and causal later-price execution pass independent checks. Original paper, historical, replay and AI states remain separate. |
| Decision API and automation | Real Gemini proposals pass strict schema, current context, strategy, freshness, affordability and automation checks before an order can wait for a later eligible price. |
| Grounded conversation | Real replies use backend run, market, indicator and account state. Conversation cannot place orders. |
| Chart vision | Actual chart PNG bytes, including candles, SMAs, volume and markers, reach the vision model. Saved bytes and hashes match SQLite and image retrieval. |
| Two-way audio | Browser microphone/native-provider relay and cleanup are implemented and tested with mocks. A real Gemini setup acknowledgment succeeded; human speech and audible reply remain unverified. |

[Full requirements and six-criterion audit](https://github.com/jakebutler22/live-market-workstation/blob/5a9de08e473e794450dda9a252d7ead87e3bdf07/docs/requirements-traceability.md).

## Real model result and design

The latest recorded BHP.AX session used genuine Yahoo bars and live `gemini-3.5-flash-lite` responses. Three requests produced one approved BUY and two HOLDs. The later buy filled ten shares at 59.875 plus a 1 AUD fee: basis 599.75, cash 9400.25. The session automatically paused at 90/358 bars with ten shares and equity 10000.35 AUD. HOLD caused no additional fill. This is a partial recorded session, not current-market AI execution or a deterministic AI backtest. [Actual decisions, contexts, checks and fills](https://github.com/jakebutler22/live-market-workstation/blob/1885ff34226ae117e1ce6c18b38cdf6469a7e35c/submissions/4.3/evidence/live-ai-final-source.json).

Yahoo observations pass through the backend adapter, validation and SQLite before chart publication. The shared SMA/account engine supplies bounded model context; application rules retain execution authority. Feed gaps, Pause and restart cancel unfilled approvals. Historical context excludes its snapshot's future tail, and failed SQLite writes restore the account and forming candle. Minute volume comes from Yahoo interval bars; cumulative session counters are not summed. [Design/schema](https://github.com/jakebutler22/live-market-workstation/blob/5a9de08e473e794450dda9a252d7ead87e3bdf07/docs/design-pipeline.md), [review](https://github.com/jakebutler22/live-market-workstation/blob/5a9de08e473e794450dda9a252d7ead87e3bdf07/docs/review-4-3.md).

Real conversation and the final 90-bar image interpretation correctly identified their recorded data and account. An earlier image narrative misstated 55.635 as 55.5635, and another narrative comparison was imprecise. Model prose remains fallible; structured calculations and independent execution checks are authoritative. [Chat](https://github.com/jakebutler22/live-market-workstation/blob/1885ff34226ae117e1ce6c18b38cdf6469a7e35c/submissions/4.3/evidence/live-chat-final-source.json), [vision and image hash](https://github.com/jakebutler22/live-market-workstation/blob/1885ff34226ae117e1ce6c18b38cdf6469a7e35c/submissions/4.3/evidence/live-vision-final-source.json).

## Verification

- Local: **111 backend tests  + 75 subtests**, five real frontend/backend browser tests with explicit TEST MOCK providers, production build and compile checks passed.
- Independent numerical comparison: three cases / 14 prefixes, zero mismatches; maximum error 1.42e-14 at 1e-10 tolerance. The eight-bar fixture ends at 990 equity, −10 realized P&L, zero shares and 2 fees.
- Exact-SHA hosted run:111 + 75 and five browser tests passed. A separate remote clone with fresh locked dependencies, empty SQLite and no copied key/capture also passed111 + 75/five browser tests, build, documented startup and an actual browser backtest.
- The genuine deterministic Yahoo historical result remains 9990.75 AUD equity, eleven fills/five round trips and ten shares open. It does not measure AI performance.
- Actual browser checks covered 1440×900, 1280×800, 1100×720, keyboard focus, usable targets and 125% CSS content zoom. Native browser zoom is not claimed. Chart-update work measured 0.1–2.5ms in observed samples; this is not end-to-end network/model latency.

[Verification and evidence](https://github.com/jakebutler22/live-market-workstation/blob/5a9de08e473e794450dda9a252d7ead87e3bdf07/docs/verification.md), [hosted receipt](https://github.com/jakebutler22/live-market-workstation/blob/5a9de08e473e794450dda9a252d7ead87e3bdf07/submissions/4.3/evidence/hosted-actions.json), [independent clone](https://github.com/jakebutler22/live-market-workstation/blob/5a9de08e473e794450dda9a252d7ead87e3bdf07/submissions/4.3/evidence/clean-checkout.json).

## Limits and submission steps

BHP.AX observations are sampled and approximately 20 minutes delayed; current volume may lag or be unknown. Recorded final bars assume close availability. Late revisions do not rewrite issued decisions, fills or prior ledger snapshots. Model confidence is not a calibrated success probability, and these results establish no future profitability.

The free-only key stays backend-side. `gemini-3.8-live` connected, with zero microphone/audio frames in the setup check. The user could not test speech, so the required human exchange and combined recording remain blocked. Complete the [58-second recording sequence and narration](https://github.com/jakebutler22/live-market-workstation/blob/5a9de08e473e794450dda9a252d7ead87e3bdf07/docs/demo-script.md), verify both voices and signed-out video access, then add its real URL and update this status. [Code/data-path explanation](https://github.com/jakebutler22/live-market-workstation/blob/5a9de08e473e794450dda9a252d7ead87e3bdf07/docs/presentation-guide.md), [actual AI-use disclosure](https://github.com/jakebutler22/live-market-workstation/blob/5a9de08e473e794450dda9a252d7ead87e3bdf07/AI-USE.md).

Repository, commit, Actions and supporting links were checked anonymously with HTTP 200; no visibility change or Canvas submission was made. [Access evidence](https://github.com/jakebutler22/live-market-workstation/blob/5a9de08e473e794450dda9a252d7ead87e3bdf07/submissions/4.3/evidence/publication-access.json). Once the human voice/video requirements are verified, Canvas receives only this file named **report.md**. The original 4.1/4.2 submissions remain unchanged.
