# Assignment 4.1 verification

The actual local application runs at **http://127.0.0.1:5173/**, with FastAPI at **http://127.0.0.1:8000** and canonical capture in `data/market.sqlite3`. The final audit observed real Yahoo observations in the rendered Vue chart and matched a visible record/candle directly to SQLite. The curated [browser audit](../evidence/browser-audit.md) separates screenshots, measurements, genuine provider integration, and remaining manual checks. Raw timestamps are UTC; the working date was November 9, 2026 in New York.

## Requirement-to-evidence matrix

| Check | Actual result / evidence |
|---|---|
| Repository and prerequisites | Confirmed project root and scoped `codex/assignment-4-1` branch. Initially no commits or Git remote. Python 3.14.7, Node 24.12.0, npm 11.6.2. Tested implementation [a176567c9ff06ac131d08f142269e8a7d5b2bd0e](https://github.com/jakebutler22/live-market-workstation/commit/a176567c9ff06ac131d08f142269e8a7d5b2bd0e) is pushed to the public [repository](https://github.com/jakebutler22/live-market-workstation), default branch `codex/assignment-4-1`. Anonymous repository and exact-commit checks returned HTTP 200; signed-out browser inspection confirmed public files. |
| Project-local dependencies | Previously approved installation in `.venv` and `frontend/node_modules`; exact resolutions in `requirements.lock` and `frontend/package-lock.json`. FastAPI 0.162.2, Uvicorn 0.54.0, yfinance 1.8.0, pytest 9.2.0, httpx 0.28.1; Vue 3.5.45, Lightweight Charts 5.2.1 and Vite 8.3.7. `pip check`/`npm ls` passed. No additional dependencies installed for the final audit. |
| Market rules, storage, replay and APIs | **29 tests and 14 subtests passed**, no skips. [Actual output](../evidence/runtime-tests.txt); synthetic fixtures/disposable databases. One Starlette TestClient/httpx deprecation warning is preserved. Backend unchanged during the final browser fixes, so these results were reused. |
| Build/static checks | Production frontend build passed after the two demonstrated frontend fixes. Earlier Python compilation, JS/SFC syntax and Git whitespace checks passed. [Build evidence](../evidence/frontend-build.txt). Final source hashes are frozen in `evidence/tested-source-manifest.json` and match the committed implementation. |
| Real Yahoo → rendered frontend → SQLite | Visible **quote 545**, source `1794271054000`, receipt `1794272256702`, **AUD 59.96**, and displayed **00:37–00:38 UTC candle v12** matched SQLite exactly: O 59.94 / H 59.96 / L 59.93 / C 59.96. [Browser fields](../evidence/browser/visible-live-trace.json), [direct SQL/integrity](../evidence/browser/trace-sql.json), [screenshot](../evidence/browser/visible-record.jpg). Earlier [event 104 transport trace](../evidence/app-live-trace.json) remains supporting evidence, rather than browser proof. |
| Genuine corresponding volume | Keyboard-selected **00:36–00:37 UTC** displayed **5,451 shares**, vendor event **541** / candle **v20**, with visible focus. [Fields](../evidence/browser/keyboard-volume.json), [screenshot](../evidence/browser/selected-volume-keyboard.jpg). Earlier [same-interval reconciliation](../evidence/app-volume-reconciliation.json) traces quote 104's interval to bar 123 / 7,296 shares. Unknown current volume stayed unknown. |
| Induced unavailable source and rising age | Actual UI showed **UNAVAILABLE · INDUCED**, application socket connected, retained chart/history and unchanged source/receipt timestamps while age grew **20m 11s → 20m 25s**. [Initial state](../evidence/browser/unavailable.json), [later age](../evidence/browser/unavailable-later.json), [screenshot](../evidence/browser/unavailable.jpg). This is a controlled upstream pause, not an accidental outage or browser disconnect. |
| Recovery | Resume restored **RECEIVING** and saved Yahoo quote **621**, source 00:42:11 UTC / receipt 01:02:12 UTC. [Actual browser result](../evidence/browser/recovered.json). Earlier [same-socket recovery trace](../evidence/app-recovery.json) also remains applicable. |
| Browser replay controls and isolation | Start/pause/resume/restart worked; original recording time and REPLAY label visible. Paused at **244/576**, restart at **85/576**. While Yahoo was paused, replay reached **307/606** and canonical event count stayed **606**. [Paused](../evidence/browser/replay-paused.json), [restart](../evidence/browser/replay-restarted.json), [offline isolation](../evidence/browser/replay-while-source-paused.json). Earlier full [129-event replay](../evidence/app-failure-replay.json) reached the end without changing storage. |
| Actual persistence/process restart | Stopped and restarted actual servers. **129** earlier events and **127** candle versions retained exact SHA-256 digests; SQLite integrity `ok`; new Yahoo quotes resumed and duplicate seed data was ignored. [Before](../evidence/restart-before.json), [after](../evidence/restart-after.json). Capture was not cleared. |
| Browser layout/keyboard | Observed **1440×900** and **1280×800** layouts; chart/volume readable, numeric columns stable, keyboard interval selection and 2 px focus worked. Measured essential controls were at least 24 px high. No horizontal document overflow at 1280. [Screenshots/measurements](../evidence/browser-audit.md). |
| Equivalent 150% reflow | At **853×533 CSS pixels**, corresponding approximately to a 1280×800 window at 150%, layout became one column, with vertical scroll, no horizontal document overflow and controls at least 24 px high. [Measurements](../evidence/browser/reflow-150-equivalent.json), [screenshot](../evidence/browser/reflow-853x533.jpg). Literal zoom setting remains unverified. |
| Console and performance observations | Browser warning/error log inspection returned an empty result. Captured footer samples showed **0.00–0.20 ms local chart-update call duration**, not completed render/paint. Earlier eight backend-receipt→proxied-socket samples had **3 ms median / 8 ms max**; excludes Yahoo delay, prior network travel and browser work. [Trace measurements](../evidence/app-live-trace.json), [browser audit](../evidence/browser-audit.md). |
| Recorded demonstration | Actual **55-second**, **1440×900**, H.264 fast-start MP4, **no audio**, from **205 genuine browser-page screenshots at real capture timestamps**, encoded using existing system AVFoundation. [MP4](../evidence/demo-4-1.mp4), [metadata](../evidence/demo-video.json), [actual sequence](demo-run-sheet.md). [Download/open the published immutable MP4](https://raw.githubusercontent.com/jakebutler22/live-market-workstation/a176567c9ff06ac131d08f142269e8a7d5b2bd0e/evidence/demo-4-1.mp4); anonymous HTTP 200/full hash and 206 range checks passed. |
| Publication/access | Anonymous repository and exact implementation commit returned HTTP 200; public visibility also observed signed out. MP4 returned 200 / **3,295,740 bytes**, matching its SHA-256; range request returned 206 for bytes 0–1023. GitHub serves application/octet-stream: download/open the MP4; an inline player is not promised. [Actual publication checks](../evidence/publication-access.json). |
| Contrast/static accessibility | Calculated text contrast at least 6.37:1 against raised surface; control boundary 3.44:1 and focus 8.78:1 against panel. Reduced-motion rules are implemented. Actual screen-reader behavior was not tested. |

## Repeatable checks

```sh
.venv/bin/python -m pytest -q
npm --prefix frontend run build
python3 -m compileall -q backend scripts tests
git diff --check
```

The tests cover hand-calculated OHLCV/boundaries, exact duplicates, explicit correction chains, same-time ties, late arrivals, raw null versus genuine zero volume, vendor provisional versus elapsed state, gaps, forced transaction rollback, actual child-process reconstruction, finite provider closure/cancellation, replay against immutable candle revisions and API/WebSocket behavior. Stream cumulative volume is intentionally unused, so speculative counter-baseline/reset logic does not apply. The earlier [24-pass dependency-free run](../evidence/unit-test-results.txt) is retained as historical evidence and superseded by the installed-dependency run.

For a live database inspection, preserve `data/market.sqlite3` and query it read-only:

```sql
SELECT id,kind,symbol,source_ms,received_ms,revision,supersedes_id,payload
FROM events ORDER BY id DESC LIMIT 12;
SELECT symbol,start_ms,revision,event_id,candle
FROM latest_candles ORDER BY start_ms DESC LIMIT 5;
PRAGMA integrity_check;
```

For a browser recheck, follow the [curated browser audit](../evidence/browser-audit.md): show an identifiable saved event, compare its immutable SQL event/candle version, select an interval with reconciled volume, exercise replay, interrupt Yahoo, observe retained data and rising source age, then resume and wait for a genuine quote. Browser disconnect/reconnect is distinct from the induced upstream pause. Live capture retains unknown volume and its actual published exchange delay.

## Genuine failures and corrections

- Framework Python initially lacked a configured CA path; the existing `/etc/ssl/cert.pem` trust bundle resolved Yahoo HTTPS while keeping certificate verification enabled.
- A yfinance 1.8.0 normally exhausted iterator could loop; the finite-close wrapper and cancellation tests bound that behavior.
- Dependency-enabled tests exposed normal WebSocket-disconnect cleanup handling; the focused backend fix passed the full test run.
- The site initially could not be reached because local dependencies/services were absent. The approved installation and readiness-checked one-command launcher resolved startup.
- An earlier browser attempt failed. During the final audit, normal inventory and tab selection reached the actual running localhost page without changing or bypassing a security policy. Browser screenshots and controls are now genuinely observed.
- Actual browser inspection found global `td` styles widening a chart-internal divider from 1 px to 29 px; scoped record-table styles restored 1 px.
- Returning from replay briefly retained old replay status until the new live snapshot. A mode reset now shows unknown/connecting/zero until genuine data arrives. Both frontend fixes were verified in the browser and followed by a production build.

## Remaining verification/submission limits

- Literal browser zoom could not be set through available controls; the shortcut had no effect. Equivalent viewport reflow is verified, explicitly not literal zoom. An assistive-technology screen-reader session remains unperformed.
- Permitted browser tools expose no native recording API and native app control was blocked. The normal screenshot APIs did allow a real-time browser-only sequence: 205 actual app frames over 55 seconds, encoded with system AVFoundation into the local MP4. No audio or synthetic market motion was added. The [existing video](https://raw.githubusercontent.com/jakebutler22/live-market-workstation/a176567c9ff06ac131d08f142269e8a7d5b2bd0e/evidence/demo-4-1.mp4) is public and its content/hash/range access were verified anonymously. Download/open the MP4; another recording/upload or access action is not required.
- The user explicitly approved the reviewed implementation's commit and push; reuse that authorization. The tested [implementation](https://github.com/jakebutler22/live-market-workstation/commit/a176567c9ff06ac131d08f142269e8a7d5b2bd0e) and [video](https://raw.githubusercontent.com/jakebutler22/live-market-workstation/a176567c9ff06ac131d08f142269e8a7d5b2bd0e/evidence/demo-4-1.mp4) are public, with [anonymous access evidence](../evidence/publication-access.json). Repository creation was explicitly requested by the user; no existing visibility was changed. The [current report](https://github.com/jakebutler22/live-market-workstation/blob/codex/assignment-4-1/report.md) uses immutable implementation/evidence links. No instructor-account login or additional sharing step is needed for public resources. Canvas receives only `report.md`.

## Assignment 4.3 current verification

Observed 30 November 2026 New York / 1 December UTC. Prior frozen submission evidence is unchanged.

| Check | Actual result and evidence |
|---|---|
| Backend | `.venv/bin/python -m pytest -q`: **111 passed, 75 subtests, 1.76s**, one existing Starlette/httpx deprecation warning. [Raw output](../submissions/4.3/evidence/backend-tests.txt). Compileall passed. |
| Independent numbers | Three pandas reference cases, 14 exact prefixes, zero mismatches; max difference 1.4210854715202004e-14, tolerance1e-10. Worked equity990/realized−10/fees2/flat. [Evidence](../submissions/4.3/evidence/numerical-verification.json). |
| Browser | Five real frontend/backend tests passed in9.8s with explicitly labeled TEST MOCK provider, disposable DB and synthetic mic. Checks include checked later fills, isolation/persistence, grounded context, exact PNG transport, view-response race, denied/unavailable audio cleanup, keyboard/targets and three viewports. [Output](../submissions/4.3/evidence/browser-tests.txt). CSS125% content zoom tested; native IAB zoom shortcuts had no effect and native zoom is not claimed. |
| Build |25modules;320.90kB JS/107.28kB gzip,131ms. [Output](../submissions/4.3/evidence/frontend-build.txt). No new runtime dependencies. |
| Actual Yahoo + SQLite | [Event8868](../submissions/4.3/evidence/live-yahoo-trace.json)55.54 matches API, direct SQL, candle version and browser; separate source/receipt clocks. [Induced pause/recovery](../submissions/4.3/evidence/feed-failure-recovery.json) kept chart/socket, increased source age and recovered; zero duplicate quote fingerprint groups. PRAGMA integrity_check=ok. |
| Real model | Gemini3.5Flash-Lite actual chat, PNG vision and isolated recorded decisions. [Latest recorded session](../submissions/4.3/evidence/live-ai-final-source.json): three requests, one later BUY at59.875, two HOLD;10shares/cash9400.25/fee1. [Chat](../submissions/4.3/evidence/live-chat-final-source.json), [90-bar vision](../submissions/4.3/evidence/live-vision-final-source.json), [actual PNG](../submissions/4.3/evidence/final-chart-provider-input.png). Earlier3-fill session retained separately. Model narratives may misquote or reason incorrectly; structured values/checks remain authoritative. |
| Native voice | Real Gemini3.8Live [setup acknowledgment](../submissions/4.3/evidence/live-audio-handshake.json); no mic frames/spoken reply in that check. Human exchange BLOCKED: user cannot test now. Offline/synthetic cleanup is not human proof. |
| Visual/manual | Actual IAB1440×900,1280×800 and1100×720; readable restrained chart/volume, explicit source/modes, targets≥24px, scrolling rather than horizontal clipping, no console errors observed. [Final chart/vision](../submissions/4.3/evidence/final-ai-1440.jpg), [laptop](../submissions/4.3/evidence/final-ai-1280.jpg). Chart UI measurements observed0.1–2.5ms; these are render work, not end-to-end latency. |

Meaningful failures corrected: disconnect cancellation, malformed audio messages, false PNG-header acceptance, outage approval survival, historical future-tail context, mutable forming-candle rollback, regressing marks, SMA interpolation across gaps and stale view responses. The evidence log distinguishes actual defects from test fixtures. Whole-app success does not establish model accuracy or audible voice.

Exact hosted-SHA and separate-clone results are recorded after the implementation freeze in `submissions/4.3/evidence/` and linked by the report. The combined30–60s recording remains missing, so the4.3 report stays NOT READY.

### Exact-SHA hosted and clean-checkout results

Implementation `1885ff34226ae117e1ce6c18b38cdf6469a7e35c` passed push run46560278428. The public job log shows111+75 in4.04s, five browser tests14.9s, reference3cases/14prefixes and build306ms. Independent clone passed111+75 in2.01s and five browser tests38.9s, fresh build210ms; no credentials or original DB copied. Its documented startup and actual historical browser/SQLite result were verified at5173/8000. Evidence: [hosted](../submissions/4.3/evidence/hosted-actions.json), [clone](../submissions/4.3/evidence/clean-checkout.json), [restored runtime](../submissions/4.3/evidence/restored-runtime.json). An alternate-port verification setup was corrected to the documented ports after the existing origin allowlist rejected it; app/security behavior was preserved.

### Created4.3 demonstration video

The new 58-second captioned MP4 has 317 actual screen captures,1440×900 output, H.264 avc1, fast-start,4,351,583 bytes and zero audio tracks. All media timestamps increase and match capture timing within0.001s(max 0.000828292). Decoded6/13/20/29/34/40/42/46/55/57s images were inspected for legibility/content. No app pixels were resized, covered or synthesized; an 80px caption footer was appended. This is a real agent-operated app recording, not a human microphone verification. The voice segment states that limitation. See [metadata](../submissions/4.3/evidence/video-metadata.json), [new genuine session](../submissions/4.3/evidence/video-session.json) and [local video](../submissions/4.3/evidence/demo.mp4). No application code changed, so existing implementation tests/CI remain applicable; publication follows the normal scoped Git workflow.

### User-recorded 4.3 demonstration update — 2 December 2026

The user supplied a 130.995-second native screen recording. The Desktop original is preserved; `submissions/4.3/evidence/demo-user-edited.mp4` is a 52.5-second 1914×1956 H.264/AAC fast-start edit. Original source excerpts are 1–5.5, 14–21, 38.5–43.5, 71–77, 83–92 and 100–116 seconds; a five-second process card follows. The card identifies the real frozen feed-gap regression at `tests/test_ai_workstation.py:474` and the previously verified 111/75 result; no new test run is implied. Independent media validation and publication results belong in the new recording evidence, not the older silent-video metadata.

Voice event **233**, session `voice-926e611ac0c14d5c`, uses real Gemini `gemini-3.8-live` and records **119 microphone frames, 20 model audio chunks, one input transcript and six output transcripts**. The user confirmed hearing the response through headphones. Runtime human voice is **USER-VERIFIED**, rather than independently heard by an agent. The model reply is absent from the recording audio. The submission stays **NOT READY solely for recorded reply audio**; a replacement 15–20-second genuine question/reply/Stop clip with both voices audible is the exact next step. The live account shown is AUD 10,000/zero shares; a saved recorded HOLD with AUD 9,996.40 is separate.

No application code or dependencies changed for this edit. Earlier backend/browser/build, hosted-SHA and clean-checkout results above remain historical checks of implementation `1885ff34226ae117e1ce6c18b38cdf6469a7e35c`.

Final media checks: **52.5 seconds, 1575 fully decoded frames in increasing presentation order, one H.264 video track, one AAC audio track, fast-start**. Eleven decoded positions were visually reviewed, including chart, receipt, conversation, image, Voice/Stop and closing card. The retained question waveform correlates **0.99187** with the original after a 23-sample alignment at 16kHz; no replacement audio was added. [Exact metadata/hash](../submissions/4.3/evidence/user-video-metadata.json), [matching SQLite records](../submissions/4.3/evidence/user-recording-session.json). The first low-frame-rate process-card export truncated the card; encoding it at 30fps fixed the final duration. Rejected exports remain only in ignored cache.
