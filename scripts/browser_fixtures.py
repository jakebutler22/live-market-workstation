"""Explicit offline browser-test providers. Never imported by the production app."""
import hashlib
import json
from contextlib import asynccontextmanager
from backend.ai_provider import ProviderError


class BrowserProvider:
    mode = "mock"
    def __init__(self):
        self.requests = []

    def status(self):
        return {"provider":"TEST MOCK · no network","mode":"mock","available":True,
                "configured":True,"free_tier_confirmed":False,"text_model":"mock-browser-v1",
                "live_model":"mock-audio-failure-v1","message":"Offline fixture; no live model requests"}

    async def generate(self, context, *, purpose, messages=None, image=None, schema=None):
        record = {"purpose":purpose,"context":context,"image_sha256":None}
        if image:
            import base64
            data = base64.b64decode(image["data"],validate=True)
            record.update(image_sha256=hashlib.sha256(data).hexdigest(),image_bytes=len(data))
        self.requests.append(record)
        if messages and "test provider failure" in messages[-1]["content"].lower():
            raise ProviderError("provider_unavailable")
        if purpose == "decision":
            action = "BUY" if context["signal"]["direction"] == "UP" else "SELL"
            text = json.dumps({"action":action,"confidence":.7,"rationale":"TEST MOCK: aligns with the recorded confirmed crossover.",
                              "signal_alignment":"ALIGNED","risk_flags":[],"symbol":context["symbol"],"context_id":context["context_id"]})
        elif purpose == "vision":
            text = "TEST MOCK image receipt: actual PNG chart bytes arrived. This fixture is not live vision interpretation."
        else:
            account = context["account"]
            text = f"TEST MOCK grounded response: {context['symbol']}, {context['mode']}, cash {account['cash']}, quantity {account['quantity']}. No live model request."
        return {"text":text,"provider":"TEST MOCK · no network","model":"mock-browser-v1","request_id":f"fixture-{len(self.requests)}","usage":{}}

    @asynccontextmanager
    async def voice(self, context):
        raise ProviderError("provider_unavailable")
        yield  # Async context-manager protocol; deliberately never a fake live voice session.
