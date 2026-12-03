# Assignment 4.3 demonstration video

The current edit uses the user's native screen recording from **2 December 2026, 9:48:41 PM New York time**. Its original 130.995-second MOV remains untouched on the Desktop. The new file is [demo-user-edited.mp4](../submissions/4.3/evidence/demo-user-edited.mp4): a 52.5-second, 1914×1956 H.264/AAC edit with six original-speed excerpts and a five-second process card. Encoding validation and public-link checks are recorded separately when complete. The earlier silent 58-second video and its metadata remain unchanged.

| Edited time | Source time | Content |
|---|---|---|
| 0–4.5s | 1–5.5s | Enable the live AI bot. |
| 4.5–11.5s | 14–21s | Market chart. |
| 11.5–16.5s | 38.5–43.5s | Feed and persistence inspector. |
| 16.5–22.5s | 71–77s | New conversation using the current live account. |
| 22.5–31.5s | 83–92s | Chart-image interpretation. |
| 31.5–47.5s | 100–116s | Genuine human microphone session and Stop. |
| 47.5–52.5s | Added card | Clearly labeled process note: the frozen feed-gap regression at `tests/test_ai_workstation.py:474` and the previously verified 111 tests/75 subtests. This is not a new test run. |

The active live AI account shows **AUD 10,000 and zero shares**. A saved recorded decision showing HOLD and AUD 9,996.40 belongs to a different recorded account. Do not describe that saved value as the current live account or as a new live fill.

## One remaining recording fix

The user confirmed that the real model spoke back through headphones. This is **user-verified runtime voice behavior**, supported by SQLite voice event **233**, session `voice-926e611ac0c14d5c`, Gemini `gemini-3.8-live`: 119 microphone frames, 20 model audio chunks, one input transcript and six output transcripts. It is not an agent listening claim. The reply is absent from the recording's audio, so the submission remains **NOT READY** for that specific missing evidence.

Record a replacement **15–20-second Voice segment** with system audio enabled, or use speakers and verify that the microphone captures the reply. Ask “What are my simulated cash and shares? Answer briefly.” Let the audible response finish, then press **Stop**. Play the clip back and confirm both voices are audible before replacing the existing Voice cut. Preserve the current account context and keep private configuration outside the recording. Do not add synthesized dialogue.

On Mac, press **Shift–Command–5**, choose the app area and select a microphone under **Options**. Enable system audio if the recorder offers it. [Apple's recording guide](https://support.apple.com/en-us/102618). After the replacement, recheck 30–60-second total duration, audio, public access and the 4.3 report link. Canvas receives only `submissions/4.3/report.md`, uploaded as `report.md`.
