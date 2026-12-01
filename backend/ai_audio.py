"""Local, bounded bidirectional native-audio relay. Permanent keys stay server-side."""
import asyncio
import base64
import binascii
import json
import time
import uuid
import anyio
from contextlib import AsyncExitStack
from fastapi import WebSocket, WebSocketDisconnect
from .ai_provider import ProviderError

ORIGINS = {"http://127.0.0.1:5173","http://localhost:5173","http://127.0.0.1:5174",
           "http://localhost:5174","http://127.0.0.1:4173","http://localhost:4173"}


def register_audio(app):
    @app.websocket("/ws/ai/audio")
    async def audio(ws: WebSocket):
        if ws.headers.get("origin") not in ORIGINS | {None}:
            await ws.close(code=1008)
            return
        await ws.accept()
        ai = app.state.service.ai
        counts = {"microphone_frames":0,"model_audio_chunks":0,"input_transcript_events":0,"output_transcript_events":0}
        session_id = "voice-"+uuid.uuid4().hex[:16]
        acquired = False
        tasks = []
        context = None
        stack = AsyncExitStack()
        try:
            if not ai.provider.status()["available"]:
                raise ProviderError("not_configured")
            if getattr(ai,"voice_active",False):
                await ws.send_json({"type":"error","code":"busy","message":"A voice session is already active"})
                return
            ai.voice_active, acquired = True,True
            context = ai.context()
            upstream = await stack.enter_async_context(ai.provider.voice(context))
            await ws.send_json({"type":"audio_status","state":"connected","setupComplete":{},
                "provider":ai.provider.status()["provider"],"model":ai.provider.status()["live_model"],
                "context_id":context["context_id"],"session_id":session_id,"max_seconds":60})

            async def microphone():
                stamps = []
                while True:
                    raw = await ws.receive_text()
                    if len(raw) > 14000:
                        raise ValueError("Audio frame exceeded the input limit")
                    value = json.loads(raw)
                    if not isinstance(value,dict):
                        raise ValueError("Expected an audio message object")
                    if value.get("type") == "stop":
                        return
                    chunk = value.get("audio",{})
                    if not isinstance(chunk,dict) or set(value) != {"audio"} or set(chunk) != {"data","mime_type"} or chunk["mime_type"] != "audio/pcm;rate=16000":
                        raise ValueError("Unsupported audio message")
                    decoded = base64.b64decode(chunk["data"],validate=True)
                    if not 0 < len(decoded) <= 6400 or len(decoded)%2:
                        raise ValueError("Expected bounded PCM16 microphone frames")
                    stamp = time.monotonic()
                    stamps[:] = [t for t in stamps if stamp-t<1]
                    if len(stamps) >= 25:
                        raise ValueError("Microphone frame rate exceeded the local limit")
                    stamps.append(stamp)
                    await upstream.send(json.dumps({"realtimeInput":{"audio":{"data":chunk["data"],"mimeType":chunk["mime_type"]}}}))
                    counts["microphone_frames"] += 1

            async def speaker():
                async for raw in upstream:
                    if len(raw) > 2_097_152:
                        raise ValueError("Provider audio message exceeded the limit")
                    value = json.loads(raw)
                    if "error" in value:
                        raise ProviderError("provider_unavailable")
                    content = value.get("serverContent",value.get("server_content",{}))
                    counts["input_transcript_events"] += int(bool(content.get("inputTranscription")))
                    counts["output_transcript_events"] += int(bool(content.get("outputTranscription")))
                    for part in content.get("modelTurn",{}).get("parts",[]):
                        if part.get("inlineData",{}).get("mimeType","").startswith("audio/pcm"):
                            counts["model_audio_chunks"] += 1
                    # Authentication and upstream headers never reach the browser.
                    safe = {key:value[key] for key in ("serverContent","server_content","goAway","usageMetadata") if key in value}
                    if safe:
                        await ws.send_json(safe)
                raise ProviderError("provider_unavailable")

            async def refresh_context():
                while True:
                    await asyncio.sleep(8)
                    current = ai.context()
                    await upstream.send(json.dumps({"clientContent":{"turns":[{"role":"user","parts":[{
                        "text":"Updated authoritative workstation data, not a request for speech: "+json.dumps(current,allow_nan=False)}]}],"turnComplete":False}}))

            tasks = [asyncio.create_task(microphone()),asyncio.create_task(speaker()),asyncio.create_task(refresh_context())]
            done,_ = await asyncio.wait(tasks,timeout=60,return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
            if not done:
                await ws.send_json({"type":"audio_status","state":"disconnected","message":"The 60-second free-tier session ended"})
        except ProviderError as exc:
            try:
                await ws.send_json({"type":"error","code":exc.code,"message":exc.message})
            except (WebSocketDisconnect,RuntimeError):
                pass
        except (WebSocketDisconnect,asyncio.CancelledError):
            pass
        except (ValueError,TypeError,KeyError,binascii.Error):
            try:
                await ws.send_json({"type":"error","code":"invalid_audio","message":"Audio session stopped because a message was invalid"})
            except (WebSocketDisconnect,RuntimeError):
                pass
        except Exception:
            try:
                await ws.send_json({"type":"error","code":"audio_unavailable","message":"The live audio connection ended unexpectedly"})
            except (WebSocketDisconnect,RuntimeError):
                pass
        finally:
            with anyio.CancelScope(shield=True):
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
                try:
                    await stack.aclose()
                except Exception:
                    pass
                if acquired:
                    ai.voice_active = False
                    try:
                        with ai.db:
                            ai._event("voice_session",{"session_id":session_id,"context_id":context["context_id"] if context else None,
                                "provider":ai.provider.status()["provider"],"model":ai.provider.status()["live_model"],
                                "provider_mode":getattr(ai.provider,"mode","live"),**counts},run_id=context["run_id"] if context else None)
                    except Exception:
                        pass
                try:
                    await ws.close()
                except (WebSocketDisconnect,RuntimeError):
                    pass
