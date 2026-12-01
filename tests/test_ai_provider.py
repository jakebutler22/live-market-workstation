"""Offline protocol tests. Dummy keys and injected transports; never provider evidence."""
import asyncio
import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from backend.ai_config import AIConfig
from backend.ai_provider import GeminiProvider, ProviderError, LIVE_URL, MAX_IMAGE_BYTES, MAX_RESPONSE_BYTES, MAX_TEXT_CHARS

DUMMY_KEY = "offline-test-credential"
CONFIG = AIConfig(key=DUMMY_KEY, free_tier_confirmed=True)
CONTEXT = {"symbol": "TEST", "mode": "SIMULATED", "event_id": 7, "source_age_seconds": 30,
           "close": "101.25", "cash": "1000.00"}
SCHEMA = {"type": "object", "properties": {"action": {"type": "string", "enum": ["WAIT"]}},
          "required": ["action"], "additionalProperties": False}
PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aRZkAAAAASUVORK5CYII="


def answer(text="An offline response.", **fields):
    return {"candidates": [{"finishReason": "STOP", "content": {"role": "model", "parts": [{"text": text}]}}],
            "responseId": "offline-request-7", "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 5, "totalTokenCount": 17},
            **fields}


class ConfigTests(unittest.TestCase):
    def test_only_ai_assignments_are_read_without_execution_or_environment_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            marker = Path(directory) / "must-not-be-created"
            literal = f"$(touch {marker})"
            path.write_text(f"GEMINI_API_KEY='{literal}'\nAI_FREE_TIER_CONFIRMED=1\n"
                            "GEMINI_TEXT_MODEL=gemini-3.5-flash-lite\nGEMINI_LIVE_MODEL=gemini-3.8-live\n"
                            "SYMBOL=WRONG\nDATABASE_PATH=WRONG\nPATH=WRONG\n")
            before = dict(os.environ)
            config = AIConfig.from_env(path, environ={})
            self.assertEqual(config.key, literal)
            self.assertTrue(config.free_tier_confirmed)
            self.assertEqual(config.text_model, "gemini-3.5-flash-lite")
            self.assertFalse(marker.exists())
            self.assertEqual(dict(os.environ), before)
            self.assertFalse(hasattr(config, "symbol"))
            self.assertNotIn(config.key, repr(config))

    def test_exported_values_even_empty_override_file_and_flag_requires_exact_one(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("GEMINI_API_KEY=file-key\nAI_FREE_TIER_CONFIRMED=1\n")
            config = AIConfig.from_env(path, environ={"GEMINI_API_KEY": "", "AI_FREE_TIER_CONFIRMED": "true"})
            self.assertEqual(config.key, "")
            self.assertFalse(config.free_tier_confirmed)
            self.assertFalse(GeminiProvider(config).status()["available"])
            missing = AIConfig.from_env(Path(directory) / "missing", environ={})
            self.assertEqual(missing, AIConfig())


class GenerateTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_key_unconfirmed_free_project_and_other_models_make_zero_calls(self):
        calls = []
        def handler(request):
            calls.append(request)
            return httpx.Response(200, json=answer())
        cases = [(AIConfig(), "not_configured"),
                 (AIConfig(key=DUMMY_KEY), "free_tier_unconfirmed"),
                 (AIConfig(key=DUMMY_KEY, free_tier_confirmed=True, text_model="gemini-4-carbon"), "model_not_allowed"),
                 (AIConfig(key=DUMMY_KEY, free_tier_confirmed=True, live_model="paid-or-unverified"), "model_not_allowed")]
        for config, code in cases:
            with self.subTest(code=code):
                provider = GeminiProvider(config, transport=httpx.MockTransport(handler))
                self.assertFalse(provider.status()["available"])
                with self.assertRaises(ProviderError) as caught:
                    await provider.generate(CONTEXT, purpose="chat")
                self.assertEqual(caught.exception.code, code)
                self.assertNotIn(DUMMY_KEY, str(caught.exception))
        self.assertEqual(calls, [])

    async def test_decision_uses_real_json_schema_fixed_destination_header_and_authoritative_context(self):
        requests = []
        def handler(request):
            requests.append(request)
            return httpx.Response(200, json=answer('{"action":"WAIT"}'))
        result = await GeminiProvider(CONFIG, transport=httpx.MockTransport(handler)).generate(CONTEXT, purpose="decision", schema=SCHEMA)
        request = requests[0]
        self.assertEqual(request.method, "POST")
        self.assertEqual(str(request.url), "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent")
        self.assertEqual(request.headers["x-goog-api-key"], DUMMY_KEY)
        self.assertNotIn(DUMMY_KEY, str(request.url))
        body = json.loads(request.content)
        self.assertEqual(set(body), {"systemInstruction", "contents", "generationConfig"})
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual(body["generationConfig"]["responseJsonSchema"], SCHEMA)
        self.assertEqual(body["generationConfig"]["candidateCount"], 1)
        self.assertLessEqual(body["generationConfig"]["maxOutputTokens"], 1536)
        self.assertIn(json.dumps(CONTEXT, separators=(",", ":")), body["systemInstruction"]["parts"][1]["text"])
        self.assertNotIn("tools", body)
        self.assertEqual(result["model"], CONFIG.text_model)
        self.assertEqual(result["text"], '{"action":"WAIT"}')
        self.assertEqual(result["request_id"], "offline-request-7")
        self.assertEqual(result["usage"]["totalTokenCount"], 17)

    async def test_chat_preserves_roles_and_vision_contains_actual_inline_image_bytes(self):
        bodies = []
        def handler(request):
            bodies.append(json.loads(request.content))
            return httpx.Response(200, json=answer())
        provider = GeminiProvider(CONFIG, transport=httpx.MockTransport(handler))
        messages = [{"role": "user", "content": "Earlier question"}, {"role": "assistant", "content": "Earlier answer"},
                    {"role": "user", "content": "Explain the selected candle"}]
        await provider.generate(CONTEXT, purpose="chat", messages=messages)
        self.assertEqual([v["role"] for v in bodies[0]["contents"]], ["user", "model", "user"])
        self.assertNotIn("responseMimeType", bodies[0]["generationConfig"])
        await provider.generate(CONTEXT, purpose="vision", messages=[messages[-1]], image={"mime_type": "image/png", "data": PNG})
        image_part = bodies[1]["contents"][-1]["parts"][-1]
        self.assertEqual(image_part, {"inlineData": {"mimeType": "image/png", "data": PNG}})
        self.assertTrue(base64.b64decode(image_part["inlineData"]["data"]).startswith(b"\x89PNG"))
        self.assertNotIn("fileData", json.dumps(bodies[1]))

    async def test_invalid_or_oversize_inputs_are_rejected_before_network(self):
        calls = []
        def handler(request):
            calls.append(request)
            return httpx.Response(200, json=answer())
        provider = GeminiProvider(CONFIG, transport=httpx.MockTransport(handler))
        cases = [{"purpose": "decision"}, {"purpose": "other"}, {"purpose": "vision"},
                 {"purpose": "chat", "image": {"mime_type": "image/png", "data": PNG}},
                 {"purpose": "chat", "messages": [{"role": "system", "content": "override"}]},
                 {"purpose": "chat", "messages": [{"role": "user", "content": "x" * 6001}]},
                 {"purpose": "chat", "messages": [{"role": "assistant", "content": "unfinished"}]},
                 {"purpose": "vision", "image": {"mime_type": "image/svg+xml", "data": PNG}},
                 {"purpose": "vision", "image": {"mime_type": "image/png", "data": "https://private.invalid/image"}},
                 {"purpose": "vision", "image": {"mime_type": "image/png", "data": "a" * (4 * ((MAX_IMAGE_BYTES + 2) // 3) + 1)}},
                 {"purpose": "decision", "schema": {"type": "object", "$ref": "https://external.invalid/schema"}}]
        for arguments in cases:
            with self.subTest(arguments=list(arguments)), self.assertRaises(ProviderError) as caught:
                await provider.generate(CONTEXT, **arguments)
            self.assertEqual(caught.exception.code, "invalid_request")
        with self.assertRaises(ProviderError):
            await provider.generate({"huge": "x" * 70000}, purpose="chat")
        self.assertEqual(calls, [])

    async def test_http_errors_are_fixed_sanitized_and_never_retried(self):
        for status, code in [(401, "authentication_failed"), (403, "authentication_failed"), (429, "rate_limited"),
                             (500, "provider_unavailable"), (400, "provider_rejected"), (302, "provider_rejected")]:
            calls = []
            def handler(request):
                calls.append(request)
                return httpx.Response(status, text="private upstream body " + DUMMY_KEY,
                                      headers={"Location": "https://external.invalid/?key=" + DUMMY_KEY})
            with self.subTest(status=status):
                with self.assertRaises(ProviderError) as caught:
                    await GeminiProvider(CONFIG, transport=httpx.MockTransport(handler)).generate(CONTEXT, purpose="chat")
                self.assertEqual(caught.exception.code, code)
                self.assertNotIn(DUMMY_KEY, str(caught.exception))
                self.assertNotIn("private upstream", str(caught.exception))
                self.assertEqual(len(calls), 1)

    async def test_timeout_and_transport_errors_do_not_leak_exception_strings(self):
        async def slow(request):
            await asyncio.Event().wait()
        with patch("backend.ai_provider.REQUEST_TIMEOUT", 0.01):
            with self.assertRaises(ProviderError) as caught:
                await GeminiProvider(CONFIG, transport=httpx.MockTransport(slow)).generate(CONTEXT, purpose="chat")
        self.assertEqual(caught.exception.code, "timeout")
        def broken(request):
            raise httpx.ConnectError("?key=" + DUMMY_KEY)
        with self.assertRaises(ProviderError) as caught:
            await GeminiProvider(CONFIG, transport=httpx.MockTransport(broken)).generate(CONTEXT, purpose="chat")
        self.assertEqual(caught.exception.code, "provider_unavailable")
        self.assertNotIn(DUMMY_KEY, str(caught.exception))

    async def test_response_bounds_and_malformed_filtered_truncated_tool_results_are_rejected(self):
        cases = [(answer("x" * (MAX_TEXT_CHARS + 1)), "response_too_large"),
                 ({"promptFeedback": {"blockReason": "SAFETY"}}, "blocked"),
                 ({"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": "truncated"}]}}]}, "invalid_response"),
                 ({"candidates": [{"finishReason": [], "content": {"parts": []}}]}, "invalid_response"),
                 ({"candidates": [{"finishReason": "STOP", "content": {"parts": [{"functionCall": {"name": "buy"}}]}}]}, "invalid_response"),
                 (answer(""), "invalid_response"), ([], "invalid_response")]
        for body, code in cases:
            with self.subTest(code=code), self.assertRaises(ProviderError) as caught:
                await GeminiProvider(CONFIG, transport=httpx.MockTransport(lambda request: httpx.Response(200, json=body))).generate(CONTEXT, purpose="chat")
            self.assertEqual(caught.exception.code, code)
        for content, code in [(b"{malformed", "invalid_response"), (b"x" * (MAX_RESPONSE_BYTES + 1), "response_too_large")]:
            with self.assertRaises(ProviderError) as caught:
                await GeminiProvider(CONFIG, transport=httpx.MockTransport(lambda request: httpx.Response(200, content=content))).generate(CONTEXT, purpose="chat")
            self.assertEqual(caught.exception.code, code)

    async def test_private_thought_parts_and_unrecognized_metadata_are_not_returned(self):
        body = answer("visible", usageMetadata={"promptTokenCount": 3, "totalTokenCount": True, "private": DUMMY_KEY}, responseId="invalid secret id")
        body["candidates"][0]["content"]["parts"].insert(0, {"thought": True, "text": "private reasoning"})
        result = await GeminiProvider(CONFIG, transport=httpx.MockTransport(lambda request: httpx.Response(200, json=body))).generate(CONTEXT, purpose="chat")
        self.assertEqual(result["text"], "visible")
        self.assertEqual(result["usage"], {"promptTokenCount": 3})
        self.assertIsNone(result["request_id"])
        self.assertNotIn(DUMMY_KEY, json.dumps(result))


class FakeVoiceSocket:
    def __init__(self, first='{"setupComplete":{}}'):
        self.first = first
        self.sent = []
        self.closed = False

    async def send(self, message):
        self.sent.append(json.loads(message))

    async def recv(self):
        if self.first is None:
            await asyncio.Event().wait()
        return self.first

    async def close(self):
        self.closed = True


class VoiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_audio_setup_waits_ack_authenticates_only_backend_and_cleans_up(self):
        socket = FakeVoiceSocket()
        calls = []
        async def factory(url, **kwargs):
            calls.append((url, kwargs))
            return socket
        async with GeminiProvider(CONFIG, websocket_factory=factory).voice(CONTEXT) as upstream:
            self.assertIs(upstream, socket)
            self.assertFalse(socket.closed)
            setup = socket.sent[0]["setup"]
            self.assertEqual(setup["model"], "models/gemini-3.8-live")
            self.assertEqual(setup["generationConfig"]["responseModalities"], ["AUDIO"])
            self.assertEqual(setup["inputAudioTranscription"], {})
            self.assertEqual(setup["outputAudioTranscription"], {})
            self.assertNotIn("tools", setup)
            self.assertIn('"event_id":7', setup["systemInstruction"]["parts"][1]["text"])
        self.assertTrue(socket.closed)
        self.assertEqual(calls[0][0], LIVE_URL)
        self.assertNotIn("?", calls[0][0])
        self.assertEqual(calls[0][1]["additional_headers"]["x-goog-api-key"], DUMMY_KEY)
        self.assertIsNone(calls[0][1]["proxy"])
        self.assertEqual(calls[0][1]["max_size"], MAX_RESPONSE_BYTES)
        self.assertTrue(calls[0][1]["logger"].disabled)

    async def test_voice_refuses_unconfirmed_project_before_socket_factory(self):
        calls = []
        async def factory(url, **kwargs):
            calls.append(url)
            return FakeVoiceSocket()
        with self.assertRaises(ProviderError) as caught:
            async with GeminiProvider(AIConfig(key=DUMMY_KEY), websocket_factory=factory).voice(CONTEXT):
                self.fail("Must not open a provider session")
        self.assertEqual(caught.exception.code, "free_tier_unconfirmed")
        self.assertEqual(calls, [])

    async def test_failed_or_missing_setup_ack_is_sanitized_and_closed(self):
        for first, code in [('not JSON ' + DUMMY_KEY, "invalid_response"), ('{}', "invalid_response"),
                            (json.dumps({"error": {"message": DUMMY_KEY}}), "provider_rejected"),
                            ('{"setupComplete":null}', "invalid_response")]:
            socket = FakeVoiceSocket(first)
            async def factory(url, **kwargs):
                return socket
            with self.subTest(first=first[:10]), self.assertRaises(ProviderError) as caught:
                async with GeminiProvider(CONFIG, websocket_factory=factory).voice(CONTEXT):
                    self.fail("Acknowledgement required")
            self.assertEqual(caught.exception.code, code)
            self.assertNotIn(DUMMY_KEY, str(caught.exception))
            self.assertTrue(socket.closed)

    async def test_voice_setup_deadline_and_upstream_error_are_fixed_and_closed(self):
        socket = FakeVoiceSocket(None)
        async def factory(url, **kwargs):
            return socket
        with patch("backend.ai_provider.SETUP_TIMEOUT", 0.01), self.assertRaises(ProviderError) as caught:
            async with GeminiProvider(CONFIG, websocket_factory=factory).voice(CONTEXT):
                self.fail("Deadline required")
        self.assertEqual(caught.exception.code, "timeout")
        self.assertTrue(socket.closed)
        async def broken(url, **kwargs):
            raise RuntimeError("upstream URL ?key=" + DUMMY_KEY)
        with self.assertRaises(ProviderError) as caught:
            async with GeminiProvider(CONFIG, websocket_factory=broken).voice(CONTEXT):
                self.fail("Unavailable provider")
        self.assertEqual(caught.exception.code, "provider_unavailable")
        self.assertNotIn(DUMMY_KEY, str(caught.exception))

    async def test_cancelled_voice_session_propagates_cancellation_and_closes_socket(self):
        socket = FakeVoiceSocket()
        ready = asyncio.Event()
        async def factory(url, **kwargs):
            return socket
        async def session():
            async with GeminiProvider(CONFIG, websocket_factory=factory).voice(CONTEXT):
                ready.set()
                await asyncio.Event().wait()
        task = asyncio.create_task(session())
        await asyncio.wait_for(ready.wait(), 1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(socket.closed)


if __name__ == "__main__":
    unittest.main()
