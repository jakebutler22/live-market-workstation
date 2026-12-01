# AI provider contract — Assignment 4.3

Checked **30 November 2026** against current Google documentation. The backend uses the already installed `httpx 0.28.1` and `websockets 17.4`; no SDK or new dependency was installed. No provider request was made while implementing or testing this adapter.

## Free-only configuration

`backend/ai_config.py` reads only `GEMINI_API_KEY`, `AI_FREE_TIER_CONFIRMED`, `GEMINI_TEXT_MODEL`, and `GEMINI_LIVE_MODEL` from the ignored project `.env`. Exported environment values take precedence, including an exported empty value. Parsing is literal: no shell execution, interpolation, general environment loading or mutation. The key is excluded from the configuration representation and all status responses.

Both a nonempty key and **`AI_FREE_TIER_CONFIRMED=1`** are required before any REST request or voice connection. This flag is the user's confirmation that the key belongs to a project **without billing**; it is not a programmatic billing audit. The adapter cannot inspect the key's billing tier without additional account information. It does not enable billing, upgrade a project, automatically retry, or switch providers/models after a failure. Quota exhaustion remains a visible failure.

The exact allowlist is deliberately small:

| Purpose | Model | Verified capability |
| --- | --- | --- |
| Decision, chat, screenshot interpretation | `gemini-3.5-flash-lite` | Text/image input, text output |
| Two-way native voice | `gemini-3.8-live` | Audio input and audio output |

Google's [pricing table](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite) lists free-tier input/output for Flash-Lite; its [Live pricing section](https://aistudio.google.com/docs/pricing#gemini-3.8-live) does likewise for the selected Live model. These models also have paid tiers: the project must remain nonbilling. Model capability checks: [Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite), [Live](https://aistudio.google.com/docs/models/gemini-3.8-live). Pricing and access can change; review these links before changing the allowlist. Free-tier content can be used by Google to improve its products, as disclosed in the pricing table.

## Python interface

`AIConfig.from_env(env_file=None, environ=None)` returns `key`, `free_tier_confirmed`, `text_model`, and `live_model`. Optional arguments support isolated tests; normal use reads the project `.env` plus exported values.

`GeminiProvider(config=None, transport=None, websocket_factory=None)` supplies:

- `status()`: provider, credential-presence flag, free-tier confirmation, allowed model names, `available`, and a fixed message. Here `available` means configuration permits an attempt; it does **not** claim a successful provider connection.
- `await generate(context, *, purpose, messages=None, image=None, schema=None)`: `purpose` is `decision`, `chat`, or `vision`. Context is authoritative backend JSON. Messages are bounded `{role: user|assistant, content: string}` turns ending in a user turn. Vision requires `{mime_type, data}` with real base64 PNG/JPEG/WebP bytes. Decision requires a JSON object schema. The result is `{text, provider, model, request_id, usage}`. Usage contains only valid returned token counters; an absent provider request identifier remains null.
- `async with voice(context) as upstream`: yields the server-side upstream WebSocket only after Google's setup acknowledgment. The caller owns the subsequent audio relay, session duration, browser cancellation, playback and transcript presentation.

`ProviderError.code` and `.message` use fixed local strings. Upstream response bodies, exception messages, key-bearing URLs and authentication headers are never copied into user errors. Cancellation is propagated. The adapter never executes model tool requests.

## REST and screenshot wire format

`backend/ai_provider.py` sends one bounded request to Google's fixed HTTPS `v1beta/models/{model}:generateContent` endpoint. Authentication uses the `x-goog-api-key` header. The body contains only `systemInstruction`, `contents`, and `generationConfig`; assistant turns become Google's `model` role. Context is explicitly labeled data, and the instruction distinguishes simulated account facts, delayed data and image uncertainty.

Decision configuration uses `responseMimeType: application/json` and `responseJsonSchema`. Screenshot bytes are attached as `inlineData: {mimeType, data}` rather than an image URL. No grounding, URL-context, file-fetch, code execution or function tools are supplied. References: [REST request/schema API](https://aistudio.google.com/api-reference/generate-content/generate-content), [inline image input](https://aistudio.google.com/docs/image-understanding#inline-image).

Limits: 20-second total generation deadline; 65,536-byte JSON context; 12 turns, 6,000 characters per turn and 24,000 combined message characters; 2 MiB decoded image; 131,072-byte response; 12,000 answer characters; 1,536 maximum output tokens. Missing, filtered, truncated and unexpected tool/media responses fail explicitly. Private thought parts are discarded. HTTP redirects and automatic retries are disabled.

## Native voice wire format

The fixed WSS endpoint is Google's `v1beta.GenerativeService.BidiGenerateContent`. The permanent key stays in a backend-only authentication header, following the [official Google Python client's header-based connection](https://github.com/googleapis/python-genai/blob/main/google/genai/live.py); it is absent from the URI and browser. A dedicated disabled WebSocket logger prevents handshake headers from entering debug logs.

The first frame contains `setup.model`, `setup.generationConfig.responseModalities: [AUDIO]`, contextual `systemInstruction`, and empty input/output transcription configurations. The adapter waits up to 15 seconds for `setupComplete`; no browser audio is sent before that acknowledgment. It supplies no tools or JSON-output schema to Live. Connection opening is limited to 10 seconds, closing to 3 seconds, incoming frames to 131,072 bytes and the receive queue to eight frames.

The [canonical Live reference](https://aistudio.google.com/api-reference/live#BidiGenerateContentSetup) places response modalities inside `generationConfig`; this is used instead of a flattened field shown in one tutorial. [Live specifications](https://aistudio.google.com/docs/live-api#technical-specifications) identify little-endian PCM16 at **16 kHz input** and **24 kHz output**. Relay messages use `realtimeInput.audio: {mimeType: audio/pcm;rate=16000, data: base64}`; model audio arrives under `serverContent.modelTurn.parts[].inlineData`. Input/output transcriptions are distinct from generated audio. This is native bidirectional audio, not browser speech recognition plus text-to-speech.

## Verification status

`.venv/bin/python -m unittest discover -s tests -p test_ai_provider.py -v` passed **15 offline tests**. Injected `httpx.MockTransport` and fake upstream sockets verify actual outgoing schema/image/setup structures, authentication placement, free-only guards, role/context handling, size limits, response parsing, quota/authentication failures, deadlines, sanitized errors and socket cleanup. All keys and results in those tests are visibly synthetic.

These tests establish the adapter contract. They do not establish real model access, successful free-tier inference, screenshot reasoning quality, microphone capture, audible playback, native voice turn completion or actual provider latency. Those require separately labeled integration evidence after the user's nonbilling project is configured.
