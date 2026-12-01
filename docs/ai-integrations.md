# AI integrations — Assignment 4.3

**Current status:** real Gemini chat, chart-image analysis and checked recorded-session automation are verified live. Final-source run `ai-recorded-4062d76535a348ad` produced one BUY and two HOLDs at 90/358 bars. Earlier three-fill proof is separate. Final local backend 111+75, browser5/9.8s, numerical and build checks pass. Native voice setup succeeded with zero mic/audio frames. The user cannot test the microphone now, so human exchange and combined video remain BLOCKED. Exact hosted and clean-checkout receipts are recorded in the final section.
## Four capabilities, one workstation context

| Capability | Provider/model configured in code | Actual adapter contract | Application status |
|---|---|---|---|
| BUY/SELL/HOLD decision | Google Gemini `gemini-3.5-flash-lite` | `GeminiProvider.generate(..., purpose="decision", schema=...)` requests JSON output | VERIFIED LIVE on genuine recorded bars: three actual proposals validated and filled later; separate account/SQL trace |
| Grounded conversation | Same text model | Bounded actual snapshot + user/assistant turns, text result | VERIFIED LIVE: actual UI reply matched BHP.AX 55.62/event8941 and AI cash 10,000/zero holdings |
| Chart-image interpretation | Same text/image model | `purpose="vision"` includes inline PNG/JPEG/WebP bytes, not just numbers | VERIFIED LIVE: actual PNG interpreted; source image hash matches SQLite and HTTP retrieval; one numeric misquote disclosed below |
| Two-way native voice | `gemini-3.8-live` | `GeminiProvider.voice(context)` waits for provider setup acknowledgment, then exposes bidirectional upstream audio socket | PARTIALLY VERIFIED: real native setup ACK; human speech/audible model response BLOCKED by unavailable user mic test |

These exact model identifiers were used in the observed requests: Flash-Lite for the live text/image/decision calls, Live for native setup only. The current [provider contract](provider-ai.md) records official model/pricing/protocol references inspected for this implementation. Recheck official free availability before changing the allowlist. Runtime AI models are distinct from the coding assistant disclosed in `AI-USE.md`.

## Free-only configuration

The project uses existing `httpx` and `websockets`; no SDK dependency was added. `backend/ai_config.py` reads only four literal AI assignments from ignored `.env`, with exported values taking precedence:

```text
GEMINI_API_KEY=<compatible project key, never commit>
AI_FREE_TIER_CONFIRMED=1
GEMINI_TEXT_MODEL=gemini-3.5-flash-lite
GEMINI_LIVE_MODEL=gemini-3.8-live
```

Set the confirmation only after establishing that the key's project has **no billing**. It is the user's assertion, not a billing lookup. Both a nonempty compatible key and that exact confirmation are required before any provider request. Current configuration has a Gemini key and `free_tier_confirmed=true` after the user explicitly confirmed that billing is disabled and use must remain free-only. Actual successful requests are recorded below; no paid fallback or alternate-provider attempt was used. The guarded local flag was enabled without exposing the key. This permits bounded provider attempts; key presence and confirmation do not prove a successful model connection. Geoapify's key remains a separate ignored local credential and is not an LLM/audio credential.

The adapter never enables billing, upgrades a project, automatically retries, switches providers or falls back to a paid model. Rate limits remain explicit failures. Google free-tier content handling is linked in [the provider pricing references](provider-ai.md); send only the necessary public market/simulated-account context, not secrets or unrelated private data. Configuration/status can report readiness to attempt a connection, which is not proof of provider health.

## Authority and request boundaries

The implemented `AIWorkstation.context` in `backend/ai.py` uses the state bridge `Run` in `backend/ai_state.py` to build the bounded snapshot from the same persisted market/strategy/account state used by the UI. It includes up to 30 completed candles, latest/previous signal, exact indicator values, source/receipt/freshness/feed information, account/position limits, recent fills and current automation/decision context. The selected view/run filters its last decision and historical candles to what its final mark actually knew, retaining correct source/event/version provenance; a historical run with no associated AI decision gets none. Automation context names the actual active run and is enabled only for the matching account. Actual local-browser grounding, stale-view isolation and real provider receipts are verified separately. A client cannot provide executable account balances, prices or quantities. Snapshot/run/context identifiers bind a returned proposal to the data that was actually supplied.

The existing `StrategyEngine` remains the only account authority. Its new deferred mode creates no executable order until deterministic authorization. `authorize_signal`, `cancel_pending`, `export_state` and `from_state` support isolated AI sessions and pause/restart behavior without replacing original 4.2 automatic paper/backtest behavior. A model proposal is neither an order nor a fill. Chat, vision and voice cannot authorize trading.

The coordinator flow is `context` → `evaluate` → provider request → strict `Proposal`/policy validation → current-state revalidation → engine approval or explicit skip → later execution → `_attach_fill` and persisted trace. Current mocked coordinator and real-browser tests exercise this flow, including a later simulated fill; mocked results remain distinct from the separately recorded real calls below. It must not use an already-consumed quote/open to fill a later approval. Pause invalidates pending generations and approved-but-unfilled work. Automatic requests are bounded and tied to confirmed signals, not a polling prompt loop. The current suite covers mocked outcomes/races/rollback plus HTTP/image/voice failure guards and browser flows; human voice and final revision checks remain pending; see [decision validation](decision-validation.md).

## Actual provider transport and failures

`backend/ai_provider.py` uses fixed Google HTTPS/WSS destinations and backend authentication headers. REST generation has a 20-second deadline, bounded context/messages/image/response, structured JSON mode for decisions and no tools, URL fetch or redirects. Vision bytes are passed as `inlineData`; the adapter validates base64, MIME signature and a 2 MiB decoded limit. Text context is capped at 65,536 bytes, conversation input at 12 turns / 24,000 combined characters, and output at 12,000 characters. Model text is untrusted and must be rendered as text, never executed HTML.

Provider errors use fixed sanitized local messages. Upstream bodies, authentication headers, key-bearing exception strings and debug WebSocket handshakes are not returned or logged. Missing key, unconfirmed free tier, unsupported model, timeout, quota/authentication failure, filtered/truncated/malformed answer and unsupported tool/media response fail explicitly. No simulated action follows a failed call.

## Implemented application routes and storage

| Interface | Contract |
|---|---|
| `GET /api/ai/status` | Provider configuration state, automation/account, recent decisions/chat/vision and exact context; readiness is not live provider health. |
| `POST /api/ai/bot` | Strict enabled boolean and `live`/`recorded` mode; pause advances generation and cancels unfilled work. |
| `POST /api/ai/decision` | Empty application request; server derives all financial context and idempotent signal key. |
| `POST /api/ai/chat`, `DELETE /api/ai/chat` | Bounded message plus selected view/run, or clear stored conversation; no execution tool. |
| `POST /api/ai/vision` | Actual PNG data URL/capture time and selected view/run. |
| `GET /api/ai/vision/{id}/image` | Retrieve the exact stored image bytes used for analysis. |
| `WS /ws/ai/audio` | Local backend native-audio relay; permanent provider key is never returned. |

`ai_runs` stores isolated live/recorded engine checkpoints. `ai_decisions` has stable ID/run/context key/time/payload with a unique `(run_id,context_key)` constraint. `ai_events` records ordered control/request/check/fill/voice events. `ai_chat` stores at most the current 40 records and sends at most ten prior turns plus the new message. `ai_analyses` stores the image BLOB, hash/dimensions and sanitized model record. `AIWorkstation.transaction` saves account/decision/events together and restores its in-memory checkpoint on rollback; current rollback/restart tests cover this path.

`Proposal` forbids extra fields and nonfinite numbers. Required fields are action, finite confidence 0–1, trimmed rationale 1–800 characters, supported alignment/risk flags, symbol and exact context ID. No price/quantity/order ticket is accepted from the model. `AIWorkstation._reason` checks warm-up/completion/alignment/account and, for live mode, source age within expected delay +30 seconds, receipt age 45 seconds and signal confirmation age 30 seconds. After the asynchronous request, `evaluate` rechecks session generation, run, account version, latest completed candle and current eligibility, with a 30-second response validity window.

Automation allows at most three decision attempts per enable. A shared local rolling-minute budget permits six model request attempts; there is no automatic provider retry. Recorded mode advances one genuine final bar at a time, pauses its simulated clock while awaiting a response, then permits a later open. It is labeled final recorded history and does not reconstruct vendor revision timing. Startup disables automation and cancels pending prior-session work; manual re-enable is required.

## Voice protocol and verification boundary

The actual provider adapter requests AUDIO and waits up to 15 seconds for `setupComplete`. Input is little-endian PCM16 at **16 kHz**; output is native PCM at **24 kHz**. The implemented browser path is real microphone → AudioWorklet PCM → local application WebSocket → backend-only provider socket, with returned audio decoded/played in the browser. The permanent key never reaches browser JavaScript. Both the relay in `backend/ai_audio.py` and frontend `useVoice.js` cap a session at 60 seconds. The relay permits one voice connection, bounded PCM16 frames/rate and local browser origins, refreshes authoritative context every eight seconds and records sanitized session counters. Stop/error paths cancel tasks and close socket/mic/audio resources. Browser permission-denial and provider-failure cleanup were verified with explicitly synthetic input. The native provider setup is separately verified; actual human speech and audible native output remain BLOCKED because the user cannot test the microphone now.

Fake upstream sockets verify setup shape/acknowledgment, refusal before configuration, sanitized connection/deadline errors and cancellation cleanup. They do not establish microphone capture, a provider recognizing human speech, audible model output or real latency. Do not use browser TTS, silence/synthetic microphone audio, prerecorded clips or an animated control as live proof. Required final evidence is a genuine spoken question and audible provider response in the actual app, with session events and cleanup observed.

## Actual live observations

[Live Gemini integration record](../submissions/4.3/evidence/live-gemini-integrations.json) contains the real UI chat exchange and its exact referenced Yahoo event **8941**, price **55.62**, source timestamp `1796089302000`, separate receipt timestamp, and AI account **10,000 cash / zero holdings**. The model correctly described the approximately 20-minute ASX delay. [Chat screen](../submissions/4.3/evidence/live-gemini-chat.jpg). This was the isolated live AI account, not the original paper account.

[Live recorded decision trace](../submissions/4.3/evidence/live-ai-decision-trace.json) records run **ai-recorded-532d03ee612d4cb6**, actual model `gemini-3.5-flash-lite`, three calls and three independently APPROVED proposals: **BUY → SELL → BUY**. They filled only at subsequent eligible opens. A preceding DOWN while flat was SKIPPED before provider invocation (`provider_called=false`). The run automatically paused at **50/358 bars** after its three-call budget. Account: cash **9,396.7999954223633**, ten shares, equity **9,995.4000015258789**, fees **3**, realized **−3.5999984741211**, unrealized **−1**, one completed round trip. It is a genuine recorded-market session using a live model, not deterministic AI backtesting or current-market execution. [Actual session screen](../submissions/4.3/evidence/live-ai-recorded-session.jpg).

Vision was called with real imagery twice. The first narrow live viewport contained only a few candles and little visible SMA detail. Its narrative misstated structured 55.635 as 55.5635; the saved output preserves this error rather than claiming perfect numeric grounding. The second request used an actual recorded chart with candles, both SMA lines, volume and signal/fill markers. Its analysis and image hash are in the decision trace; [the exact provider-input PNG](../submissions/4.3/evidence/live-chart-provider-input.png) has SHA-256 **15ba7081aab1c8cf0a59cd32933f0f167b7df027c7497be92b2c737cda73870b**, matching persisted/retrieved bytes. [Vision screen](../submissions/4.3/evidence/live-gemini-vision.jpg). Generative narrative remains approximate/read-only; exact numerical UI/account data and deterministic trading checks are authoritative.

[Native audio handshake](../submissions/4.3/evidence/live-audio-handshake.json) shows real `gemini-3.8-live` `setupComplete` through `/ws/ai/audio`. Its persisted audit has **zero microphone frames, zero model-audio chunks and zero transcripts**. This proves connectivity/setup only. It does not prove that a human spoke, that the provider heard a question, or that an audible answer returned. The user's “can't test microphone now” is the remaining human-input blocker, not permission to substitute synthetic speech.

## Current checks and remaining work

Current local runs reported by the main session: **111 backend tests plus 75 subtests passed in 1.72 seconds** at the pre-outage-fix checkpoint, with one existing non-failing warning; compileall passed. Outage/restart/context/mark/rollback regressions now pass in the final local suite. **Five real frontend/backend Playwright tests passed; the latest rerun took 9.8 seconds**, including the preserved market/strategy flows and explicit **TEST MOCK** assistant cases. The build passed with 25 modules, 320.90 kB JavaScript /107.28 kB gzip in 131 ms. The separate pandas check passed three cases/14 prefixes, no mismatches, max 1.4210854715202004e-14 below 1e-10.

The assistant end-to-end test starts a separately labeled recorded AI account, obtains a mocked aligned BUY, verifies its later 59.875 ×10 +1 fill/cash 9,400.25, pauses through the actual UI, sends actual bounded account context to the mock chatbot, captures a real nonblank chart PNG, hashes it and proves identical bytes reach the mock provider and SQLite retrieval. Refresh preserves state; a forced 503 leaves accounts/history unchanged. The [actual TEST MOCK screen](../submissions/4.3/evidence/mock-assistant-screen.png) labels the provider as no-network and not live vision.

A second browser case denies microphone permission, then supplies an explicitly synthetic oscillator stream to exercise unavailable-provider cleanup. It observes tracks stopped, AudioContexts closed, meter reset and recovery controls without requesting a human microphone or external model. Backend fake-native-protocol tests also exercise PCM input/output/transcripts, busy/origin rejection, invalid audio, provider closure and cancellation cleanup. These are not live two-way speech proof.

Genuine corrections strengthened shielded audio cleanup/close ordering, rejected non-object/malformed JSON frames and decoded bounded PNG chunks/CRC/zlib rather than trusting headers. The final 111-test/75-subtest suite and five mocked-provider browser checks pass after these fixes. Subsequent source-gap and historical-context corrections now add cancellation of old approvals before a recovery quote and exclusion of future-tail bars/unrelated live identifiers from historical chat context; final backend rerun passed (111 tests plus 75 subtests). Hosted Actions and the separate clone now pass; receipts are below. Human microphone/audible reply and an accessible combined 30–60-second recording remain blocked. The [traceability matrix](requirements-traceability.md) records the current statuses.


## Final-source receipt

[Final AI session](../submissions/4.3/evidence/live-ai-final-source.json): one checked BUY fills ten at 59.875 plus fee 1, cash 9400.25/basis599.75; two genuine HOLDs create no further fills. Cap-paused 90/358 bars; mark60.0099983215332, equity10000.349983215332, realized 0, unrealized 0.349983215332. It is recorded Yahoo data with a live model, not current-market execution or deterministic AI backtesting. [Final chat](../submissions/4.3/evidence/live-chat-final-source.json) correctly identifies these numbers/source/latest HOLD; account_scope was made explicit after an imprecise generic comparison.

[Final90-bar image interpretation](../submissions/4.3/evidence/live-vision-final-source.json) correctly describes the actual full chart in three paragraphs. [Exact PNG](../submissions/4.3/evidence/final-chart-provider-input.png):88533 bytes, SHA 9626d8c46c080b502f339a075c8fc984141623241a0b7507da93936cceaa9c95, matching SQLite/HTTP. The earlier55.635→55.5635 narrative error remains disclosed; structured values and deterministic checks stay authoritative. Backend111+75passes 1.76s; browser5passes9.8s including stale-view/draft/vision guards and CSS 125%content zoom; native zoom is not claimed. Build25 modules/320.90 kB JS/107.28 kB gzip/131ms. Exact hosted/clone receipts are recorded below.


## Frozen implementation and independent reproduction

Verified implementation `1885ff34226ae117e1ce6c18b38cdf6469a7e35c` is pushed to `codex/assignment-4-3`. Its actual push-triggered [Actions run](https://github.com/jakebutler22/live-market-workstation/actions/runs/46560278428) succeeded:111 tests/75 subtests in4.04s, five browser tests in14.9s, independent3cases/14prefixes and build. [Hosted receipt](../submissions/4.3/evidence/hosted-actions.json), [concise job output](../submissions/4.3/evidence/hosted-results.txt).

A genuinely separate remote clone, fresh local venv/npm/browser cache and no copied credentials/capture passed111+75 in2.01s, five browser tests in38.9s and build210ms. SQLite initialized empty, documented scripts.start served5173/8000, and an actual browser backtest reproduced9990.74999237060544 equity/11 fills/ten shares. [Clone receipt](../submissions/4.3/evidence/clean-checkout.json), [browser](../submissions/4.3/evidence/clean-checkout-browser.jpg). An initial manual5175 launch correctly hit the source-origin allowlist; using documented ports resolved it without application/security changes. Canonical capture was restored, source receiving, bot disabled and history retained.

Human microphone input, audible reply and the accessible combined30–60s video remain unverified/blocked. Native setup is not a speech exchange. The report remains NOT READY; no other implementation, hosted or clean-checkout work is pending.
