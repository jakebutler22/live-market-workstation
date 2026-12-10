"""Offline four-instrument route integration; fixtures are explicitly synthetic."""
import hashlib
import json
import sqlite3

from fastapi.testclient import TestClient
from backend.config import Config, INSTRUMENTS
from backend.main import create_app
from backend.provider import YahooProvider
from backend.trading import DATASETS


class NoModel:
    mode = "mock"

    def status(self):
        return {"available": False, "provider": "TEST MOCK", "text_model": "none",
                "live_model": "none", "message": "Offline instrument-switch test"}

    async def generate(self, *args, **kwargs):
        raise AssertionError("Instrument switching must not contact a model")


def test_four_instruments_keep_capture_accounts_and_snapshot_selection_isolated(tmp_path, monkeypatch):
    async def forbid_source(*args, **kwargs):
        raise AssertionError("Disabled capture must never start Yahoo")

    monkeypatch.setattr(YahooProvider, "start", forbid_source)
    for index, (symbol, (_, identifier)) in enumerate(INSTRUMENTS.items()):
        data = {"id": identifier, "label": "SYNTHETIC switch fixture " + symbol,
                "symbol": symbol, "interval": 60, "timezone": "UTC", "synthetic": True,
                "currency": "USD", "volume_unit": "test units", "source": "TEST MOCK",
                "provenance": "Synthetic isolation test, not a Yahoo recording",
                "adjustment": "None", "bars": [{"time": 1796926200, "end_ms": 1796926260000,
                    "open": 100 + index, "high": 102 + index, "low": 99 + index,
                    "close": 101 + index, "volume": None, "eligible": True,
                    "source_event_id": "synthetic-" + symbol}]}
        data["snapshot_sha256"] = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        path = tmp_path / (symbol + ".json")
        path.write_text(json.dumps(data))
        monkeypatch.setitem(DATASETS, identifier, path)

    app = create_app(Config(symbol="MSFT", db_path=str(tmp_path / "msft-presentation.sqlite3")),
                     start_provider=False, ai_provider=NoModel())
    with TestClient(app) as client:
        original_service = app.state.service
        source_ms = 1796926201000
        client.portal.call(original_service.ingest, "quote",
                           {"id": "MSFT", "time": str(source_ms), "price": 400}, source_ms + 100)
        original_ai = client.get("/api/ai/status").json()
        original_history = client.get("/api/history").json()["candles"]

        for symbol in ("ANT", "AAPL", "BTC-USD", "MSFT"):
            switched = client.post("/api/instrument", json={"symbol": symbol})
            assert switched.status_code == 200
            assert switched.json()["symbol"] == symbol
            assert client.get("/api/status").json()["symbol"] == symbol
            assert client.get("/api/history").json()["symbol"] == symbol
            ai = client.get("/api/ai/status").json()
            assert ai["context"]["symbol"] == symbol
            assert ai["account"]["account"]["currency"] == "USD"
            assert not ai["bot"]["enabled"]
            strategy = client.get("/api/strategy").json()
            assert [item["symbol"] for item in strategy["datasets"]] == [symbol]
            result = client.post("/api/backtests", json={})
            assert result.status_code == 200
            assert result.json()["symbol"] == symbol
            assert result.json()["account"]["currency"] == "USD"
            assert result.json()["dataset"]["snapshot_sha256"] == strategy["datasets"][0]["snapshot_sha256"]
            assert client.post("/api/backtests", json={"dataset_id": "yahoo-4-1"}).status_code == 422
            assert app.state.service.provider.runner is None

        assert app.state.service is original_service
        returned_ai = client.get("/api/ai/status").json()
        assert returned_ai["bot"]["run_id"] == original_ai["bot"]["run_id"]
        assert returned_ai["account"]["account"] == original_ai["account"]["account"]
        assert client.get("/api/history").json()["candles"][0]["close"] == original_history[0]["close"]
        quotes = [item for item in client.get("/api/observations?limit=100").json()["events"] if item["kind"] == "quote"]
        assert len(quotes) == 1 and quotes[0]["payload"]["price"] == 400
        with sqlite3.connect(tmp_path / "msft-presentation.sqlite3") as persisted:
            assert persisted.execute("SELECT COUNT(*) FROM events WHERE symbol='MSFT' AND kind='quote'").fetchone()[0] == 1
        assert len(app.state.services) == 4
        assert client.post("/api/instrument", json={"symbol": "NOT-A-MARKET"}).status_code == 422
        original_service.ai.voice_active = True
        assert client.post("/api/instrument", json={"symbol": "ANT"}).status_code == 409
        assert app.state.service is original_service
        original_service.ai.voice_active = False
