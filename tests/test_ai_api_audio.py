"""Offline TEST MOCK API/native-protocol fixtures; never live AI or human-audio proof."""
import asyncio
import base64
import copy
import hashlib
import json
import struct
import tempfile
import unittest
import zlib
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.ai_config import AIConfig
from backend.ai_provider import GeminiProvider, ProviderError
from backend.config import Config
from backend.main import create_app

ORIGIN = {"origin": "http://127.0.0.1:5173"}
SYNTHETIC_PCM = base64.b64encode(struct.pack("<hhhh", 0, 16384, -16384, 0)).decode()
_CLOSE = object()


def png_fixture():
    """Generated TEST raster, not a screenshot or chart/provider evidence."""
    width, height = 160, 120
    rows = [b"\0" + b"".join(bytes((x % 256, y % 256, (x+y) % 256)) for x in range(width)) for y in range(height)]
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


def data_url(data):
    return "data:image/png;base64," + base64.b64encode(data).decode()


class FakeSocket:
    """Native Google JSON wire fixture with an actual asynchronous receive waiter."""
    def __init__(self):
        self.incoming = asyncio.Queue()
        self.sent = []
        self.sent_event = asyncio.Event()
        self.closed = False
        self.iteration_cancelled = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            value = await self.incoming.get()
        except asyncio.CancelledError:
            self.iteration_cancelled = True
            raise
        if value is _CLOSE:
            raise StopAsyncIteration
        return json.dumps(value)

    async def send(self, value):
        self.sent.append(json.loads(value))
        self.sent_event.set()

    async def push(self, value):
        await self.incoming.put(value)

    async def close(self):
        self.closed = True
        await asyncio.sleep(0)


class FakeProvider:
    mode = "mock"
    def __init__(self):
        self.calls = []
        self.voice_calls = []
        self.voice_exits = 0
        self.socket = None
        self.error = None
        self.voice_error = None

    def status(self):
        return {"provider": "TEST MOCK", "configured": True, "free_tier_confirmed": True,
                "available": True, "text_model": "mock-text", "live_model": "mock-native-audio",
                "message": "Offline protocol fixture; no external traffic"}

    async def generate(self, context, **arguments):
        self.calls.append({"context": copy.deepcopy(context), **copy.deepcopy(arguments)})
        if self.error:
            raise self.error
        return {"text": "TEST MOCK read-only answer grounded in the provided snapshot.", "provider": "TEST MOCK",
                "model": "mock-text", "request_id": f"mock-request-{len(self.calls)}", "usage": {"totalTokenCount": 12}}

    @asynccontextmanager
    async def voice(self, context):
        self.voice_calls.append(copy.deepcopy(context))
        if self.voice_error:
            raise self.voice_error
        self.socket = FakeSocket()
        try:
            yield self.socket
        finally:
            await self.socket.close()
            self.voice_exits += 1


class AIAPIAudioTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.provider = FakeProvider()
        self.config = Config(symbol="TEST", db_path=str(Path(self.temp.name) / "mock-ai.sqlite3"))
        self.app = create_app(self.config, start_provider=False, ai_provider=self.provider)
        self.client_context = TestClient(self.app)
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        self.temp.cleanup()

    def accounts(self):
        async def read():
            service = self.app.state.service
            return {"ai": service.ai.run.engine.export_state(), "paper": service.trading.paper(),
                    "market_count": service.store.count()}
        return self.client.portal.call(read)

    def audit(self):
        async def read():
            rows = self.app.state.service.store.db.execute("SELECT kind,payload FROM ai_events ORDER BY id").fetchall()
            return [{"kind": row["kind"], "payload": json.loads(row["payload"])} for row in rows]
        return self.client.portal.call(read)

    def assert_voice_finished(self, socket=None):
        async def wait():
            for _ in range(200):
                if not getattr(self.app.state.service.ai, "voice_active", False):
                    return
                await asyncio.sleep(.001)
            raise AssertionError("Voice activity flag remained set after the session ended")
        self.client.portal.call(wait)
        if socket is not None:
            self.assertTrue(socket.closed)

    def test_http_models_reject_client_financial_authority_and_invalid_context_before_provider(self):
        before = self.accounts()
        requests = [
            ("/api/ai/decision", {"cash": "999999", "action": "BUY", "quantity": 500}),
            ("/api/ai/bot", {"enabled": True, "mode": "live", "order_quantity": 500}),
            ("/api/ai/bot", {"enabled": "true"}),
            ("/api/ai/bot", {"enabled": True, "mode": "broker"}),
            ("/api/ai/chat", {"message": "Explain", "cash": "999999"}),
            ("/api/ai/chat", {"message": ""}),
            ("/api/ai/chat", {"message": "x" * 2001}),
            ("/api/ai/chat", {"message": "Explain", "view_mode": "recorded"}),
            ("/api/ai/chat", {"message": "Explain", "view_mode": "historical", "run_id": "missing"}),
            ("/api/ai/chat", {"message": "Explain", "run_id": "x" * 81}),
            ("/api/ai/vision", {"image": data_url(png_fixture()), "captured_ms": True}),
            ("/api/ai/vision", {"image": "x" * 2_800_001}),
        ]
        for path, payload in requests:
            with self.subTest(path=path, fields=list(payload)):
                self.assertEqual(self.client.post(path, json=payload).status_code, 422)
        self.assertEqual(self.provider.calls, [])
        self.assertEqual(self.accounts(), before)
        self.assertIsNone(self.app.state.service.provider.runner)

    def test_missing_free_key_keeps_local_app_usable_without_any_provider_request(self):
        attempts = []
        def forbidden_http(request):
            attempts.append("HTTP")
            raise AssertionError("No provider request is permitted")
        async def forbidden_socket(*args, **kwargs):
            attempts.append("WSS")
            raise AssertionError("No provider connection is permitted")
        guarded = GeminiProvider(AIConfig(), transport=httpx.MockTransport(forbidden_http), websocket_factory=forbidden_socket)
        app = create_app(Config(symbol="TEST", db_path=str(Path(self.temp.name) / "no-key.sqlite3")),
                         start_provider=False, ai_provider=guarded)
        with TestClient(app) as client:
            status = client.get("/api/ai/status").json()
            self.assertFalse(status["provider"]["available"])
            self.assertFalse(status["bot"]["enabled"])
            enabled = client.post("/api/ai/bot", json={"enabled": True}).json()
            self.assertEqual(enabled["bot"]["state"], "unavailable")
            self.assertFalse(enabled["bot"]["enabled"])
            response = client.post("/api/ai/chat", json={"message": "Explain this account"})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["detail"]["code"], "not_configured")
            with client.websocket_connect("/ws/ai/audio", headers=ORIGIN) as ws:
                error = ws.receive_json()
                self.assertEqual(error["code"], "not_configured")
                self.assertEqual(ws.receive()["type"], "websocket.close")
            self.assertTrue(client.get("/api/health").json()["ok"])
            self.assertEqual(client.get("/api/history").json()["candles"], [])
            self.assertEqual(client.get("/api/strategy").status_code, 200)
        self.assertEqual(attempts, [])

    def test_chat_and_actual_png_contract_are_read_only_and_image_retrieval_is_exact(self):
        before = self.accounts()
        response = self.client.post("/api/ai/chat", json={"message": "What is the authoritative simulated cash?"})
        self.assertEqual(response.status_code, 200)
        chat = response.json()["chat"]
        self.assertEqual([item["role"] for item in chat], ["user", "assistant"])
        call = self.provider.calls[0]
        self.assertEqual(call["purpose"], "chat")
        self.assertEqual(call["context"]["symbol"], "TEST")
        self.assertEqual(call["context"]["account"]["cash"], "10000")
        self.assertEqual(call["context"]["recent_fills"], [])
        image = png_fixture()
        response = self.client.post("/api/ai/vision", json={"image": data_url(image), "captured_ms": 123456})
        self.assertEqual(response.status_code, 200)
        record = response.json()["vision"]
        self.assertEqual(record["provider"], "TEST MOCK")
        self.assertEqual(record["image_sha256"], hashlib.sha256(image).hexdigest())
        self.assertEqual(record["captured_ms"], 123456)
        self.assertEqual((record["width"], record["height"]), (160, 120))
        self.assertEqual(self.provider.calls[-1]["purpose"], "vision")
        self.assertEqual(base64.b64decode(self.provider.calls[-1]["image"]["data"]), image)
        retrieved = self.client.get(record["image_url"])
        self.assertEqual(retrieved.status_code, 200)
        self.assertEqual(retrieved.headers["content-type"], "image/png")
        self.assertEqual(retrieved.content, image)
        self.assertEqual(self.client.get("/api/ai/vision/missing/image").status_code, 404)
        self.assertEqual(self.client.delete("/api/ai/chat").json()["chat"], [])
        self.assertEqual(self.accounts(), before)

    def test_chat_provider_failure_and_invalid_png_never_write_answers_or_change_accounts(self):
        before = self.accounts()
        self.provider.error = ProviderError("rate_limited", "DO-NOT-PUBLISH-upstream-secret")
        response = self.client.post("/api/ai/chat", json={"message": "Explain the chart"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "rate_limited")
        self.assertNotIn("DO-NOT-PUBLISH", response.text)
        self.assertEqual(self.client.get("/api/ai/status").json()["chat"], [])
        self.provider.error = None
        before_calls = len(self.provider.calls)
        valid = png_fixture()
        # Signature/dimensions alone do not make a decodable chart PNG.
        malformed = valid[:33] + b"not-a-PNG-chunk" * 24 + valid[-12:]
        for image in ("https://external.invalid/chart.png", "data:image/png;base64,%%%", data_url(valid[:-12]), data_url(malformed)):
            with self.subTest(prefix=image[:30]):
                self.assertEqual(self.client.post("/api/ai/vision", json={"image": image}).status_code, 422)
        self.assertEqual(len(self.provider.calls), before_calls)
        self.assertIsNone(self.client.get("/api/ai/status").json()["vision"])
        self.assertEqual(self.accounts(), before)

    def test_native_audio_frames_and_transcripts_relay_with_stop_audit_and_account_isolation(self):
        before = self.accounts()
        with self.client.websocket_connect("/ws/ai/audio", headers=ORIGIN) as ws:
            ready = ws.receive_json()
            self.assertEqual(ready["type"], "audio_status")
            self.assertEqual(ready["state"], "connected")
            self.assertEqual(ready["setupComplete"], {})
            self.assertEqual(ready["provider"], "TEST MOCK")
            self.assertEqual(ready["max_seconds"], 60)
            socket = self.provider.socket
            ws.send_json({"audio": {"data": SYNTHETIC_PCM, "mime_type": "audio/pcm;rate=16000"}})
            self.client.portal.call(asyncio.wait_for, socket.sent_event.wait(), 1)
            self.assertEqual(socket.sent, [{"realtimeInput": {"audio": {"data": SYNTHETIC_PCM, "mimeType": "audio/pcm;rate=16000"}}}])
            native = {"serverContent": {"inputTranscription": {"text": "TEST MOCK microphone transcript"},
                      "outputTranscription": {"text": "TEST MOCK spoken answer"},
                      "modelTurn": {"parts": [{"inlineData": {"mimeType": "audio/pcm;rate=24000", "data": SYNTHETIC_PCM}}]},
                      "turnComplete": True}, "usageMetadata": {"totalTokenCount": 9},
                      "authorization": "DO-NOT-PUBLISH-mock-credential", "request_headers": {"x-goog-api-key": "DO-NOT-PUBLISH"}}
            self.client.portal.call(socket.push, native)
            forwarded = ws.receive_json()
            self.assertEqual(forwarded, {key: native[key] for key in ("serverContent", "usageMetadata")})
            self.assertNotIn("DO-NOT-PUBLISH", json.dumps(forwarded))
            ws.send_json({"type": "stop"})
            self.assertEqual(ws.receive()["type"], "websocket.close")
        self.assert_voice_finished(socket)
        self.assertEqual(self.provider.voice_exits, 1)
        trace = [event["payload"] for event in self.audit() if event["kind"] == "voice_session"][-1]
        self.assertEqual(trace["provider_mode"], "mock")
        self.assertEqual(trace["microphone_frames"], 1)
        self.assertEqual(trace["model_audio_chunks"], 1)
        self.assertEqual(trace["input_transcript_events"], 1)
        self.assertEqual(trace["output_transcript_events"], 1)
        self.assertEqual(self.accounts(), before)

    def test_audio_origin_busy_session_and_browser_disconnect_release_resources(self):
        with self.assertRaises(WebSocketDisconnect) as caught:
            with self.client.websocket_connect("/ws/ai/audio", headers={"origin": "https://untrusted.invalid"}):
                pass
        self.assertEqual(caught.exception.code, 1008)
        self.assertEqual(self.provider.voice_calls, [])
        for _ in range(3):
            with self.client.websocket_connect("/ws/ai/audio", headers=ORIGIN) as first:
                self.assertEqual(first.receive_json()["state"], "connected")
                socket = self.provider.socket
                with self.client.websocket_connect("/ws/ai/audio", headers=ORIGIN) as second:
                    self.assertEqual(second.receive_json()["code"], "busy")
                    self.assertEqual(second.receive()["type"], "websocket.close")
                self.assertTrue(self.app.state.service.ai.voice_active)
                # Exit with a browser disconnect rather than the explicit stop message.
            self.assert_voice_finished(socket)
        self.assertEqual(self.provider.voice_exits, 3)

    def test_bad_microphone_payloads_and_rate_limit_are_rejected_before_forwarding(self):
        before = self.accounts()
        bad = [[], {"audio": {"data": "*", "mime_type": "audio/pcm;rate=16000"}},
               {"audio": {"data": base64.b64encode(b"x").decode(), "mime_type": "audio/pcm;rate=16000"}},
               {"audio": {"data": base64.b64encode(b"x" * 6402).decode(), "mime_type": "audio/pcm;rate=16000"}},
               {"audio": {"data": SYNTHETIC_PCM, "mime_type": "audio/pcm;rate=24000"}},
               {"audio": {"data": SYNTHETIC_PCM, "mime_type": "audio/pcm;rate=16000"}, "quantity": 999}]
        for payload in bad:
            with self.subTest(kind=type(payload).__name__):
                with self.client.websocket_connect("/ws/ai/audio", headers=ORIGIN) as ws:
                    self.assertEqual(ws.receive_json()["state"], "connected")
                    socket = self.provider.socket
                    ws.send_json(payload)
                    self.assertEqual(ws.receive_json()["code"], "invalid_audio")
                    self.assertEqual(ws.receive()["type"], "websocket.close")
                self.assertEqual(socket.sent, [])
                self.assert_voice_finished(socket)
        # Freeze only the relay's own rate-limit clock. Asyncio/TestClient retain
        # real clocks, so the test is independent of runner scheduling speed.
        with patch("backend.ai_audio.time", SimpleNamespace(monotonic=lambda: 1000.0)):
            with self.client.websocket_connect("/ws/ai/audio", headers=ORIGIN) as ws:
                self.assertEqual(ws.receive_json()["state"], "connected")
                socket = self.provider.socket
                frame = {"audio": {"data": SYNTHETIC_PCM, "mime_type": "audio/pcm;rate=16000"}}
                for _ in range(26):
                    ws.send_json(frame)
                self.assertEqual(ws.receive_json()["code"], "invalid_audio")
                self.assertEqual(ws.receive()["type"], "websocket.close")
        self.assertEqual(len(socket.sent), 25)
        self.assert_voice_finished(socket)
        self.assertEqual(self.accounts(), before)

    def test_upstream_setup_failure_error_and_normal_close_are_sanitized_and_cleaned_up(self):
        before = self.accounts()
        self.provider.voice_error = ProviderError("authentication_failed", "DO-NOT-PUBLISH")
        with self.client.websocket_connect("/ws/ai/audio", headers=ORIGIN) as ws:
            error = ws.receive_json()
            self.assertEqual(error["code"], "authentication_failed")
            self.assertNotIn("DO-NOT-PUBLISH", json.dumps(error))
            self.assertEqual(ws.receive()["type"], "websocket.close")
        self.assert_voice_finished()
        self.provider.voice_error = None
        for incoming in ({"error": {"message": "DO-NOT-PUBLISH"}}, _CLOSE):
            with self.client.websocket_connect("/ws/ai/audio", headers=ORIGIN) as ws:
                self.assertEqual(ws.receive_json()["state"], "connected")
                socket = self.provider.socket
                self.client.portal.call(socket.push, incoming)
                error = ws.receive_json()
                self.assertEqual(error["code"], "provider_unavailable")
                self.assertNotIn("DO-NOT-PUBLISH", json.dumps(error))
                self.assertEqual(ws.receive()["type"], "websocket.close")
            self.assert_voice_finished(socket)
        self.assertEqual(self.accounts(), before)


if __name__ == "__main__":
    unittest.main()
