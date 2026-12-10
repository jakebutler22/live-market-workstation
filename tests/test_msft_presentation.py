"""Offline MSFT presentation regression; no Yahoo or model requests."""
import asyncio
import hashlib
import json
from pathlib import Path
import pytest

from backend.config import Config, ROOT
from backend.ai_state import Run
from backend.service import Service
from backend.strategy import StrategyConfig, StrategyEngine
from backend.trading import DATASETS


class PresentationProvider:
    mode = "mock"

    def __init__(self):
        self.messages = None

    def status(self):
        return {"available": True, "provider": "TEST MOCK", "text_model": "mock",
                "live_model": "mock", "message": "No external connection"}

    async def generate(self, context, **arguments):
        self.messages = arguments["messages"]
        assert context["symbol"] == "MSFT"
        assert context["account"]["currency"] == "USD"
        return {"text": "TEST MOCK MSFT response", "provider": "TEST MOCK", "model": "mock"}


def test_default_msft_configuration_preserves_explicit_legacy_workspace(tmp_path):
    default = Config()
    assert default.symbol == "MSFT"
    assert Path(default.db_path) == ROOT / "data" / "msft-presentation.sqlite3"
    assert default.recorded_dataset_id == "yahoo-msft"
    legacy = Config(symbol="BHP.AX")
    assert Path(legacy.db_path) == ROOT / "data" / "market.sqlite3"
    assert legacy.recorded_dataset_id == "yahoo-4-1"
    with pytest.raises(ValueError, match="own database"):
        Config(symbol="MSFT", db_path=str(ROOT / "data" / "market.sqlite3"))

    async def scenario():
        service = Service(Config(symbol="BHP.AX", db_path=str(tmp_path / "archived.sqlite3")),
                          PresentationProvider())
        try:
            assert service.trading.recording()["symbol"] == "BHP.AX"
            assert [item["id"] for item in service.trading.overview()["datasets"]] == ["yahoo-4-1", "worked-eight"]
            assert service.ai.context()["account"]["currency"] == "AUD"
        finally:
            await service.close()

    asyncio.run(scenario())


def test_restart_restores_only_matching_recorded_checkpoint_paused_without_model_calls(tmp_path, monkeypatch):
    opens, closes = [12, 12, 10, 8, 12, 14, 13], [12, 10, 8, 12, 13, 14, 10]
    bars = [{"time": index*60, "end_ms": (index+1)*60000, "open": opening,
             "high": max(opening, close), "low": min(opening, close), "close": close,
             "volume": 100, "eligible": True, "source_event_id": "test-" + str(index)}
            for index, (opening, close) in enumerate(zip(opens, closes))]
    data = {"id": "yahoo-msft", "label": "SYNTHETIC restart fixture", "symbol": "MSFT",
            "interval": 60, "timezone": "UTC", "synthetic": True, "currency": "USD",
            "source": "TEST MOCK", "bars": bars}
    data["snapshot_sha256"] = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    snapshot = tmp_path / "restart-msft.json"
    snapshot.write_text(json.dumps(data))
    monkeypatch.setitem(DATASETS, "yahoo-msft", snapshot)

    async def scenario():
        config = Config(symbol="MSFT", db_path=str(tmp_path / "restart.sqlite3"), recorded_dataset_id="yahoo-msft")
        provider = PresentationProvider()
        service = Service(config, provider)
        try:
            run = Run("synthetic-recorded-checkpoint", "recorded", "MSFT", 1)
            run.engine = StrategyEngine(StrategyConfig(fast=2, slow=3, starting_cash="1000", quantity=2, fee="1"),
                                        "MSFT", execution="next_open", run_id=run.id, defer_orders=True)
            for candle in bars:
                run.open_recorded(candle)
                signal = run.close_recorded(candle)
                if signal:
                    run.engine.authorize_signal(signal["id"], run.received_ms, run.last_event_id)
            service.ai.run, service.ai.recorded_data = run, data
            before = run.engine.result()
            assert len(before["fills"]) == 1
            assert before["account"]["quantity"] == 2
            assert run.engine._pending is not None
            with service.store.db:
                service.ai._save_run(run)
                # Exercise compatibility with the prepared pre-hash checkpoint.
                saved = json.loads(service.store.db.execute("SELECT snapshot FROM ai_runs WHERE id=?", (run.id,)).fetchone()[0])
                saved.pop("recording_sha256")
                service.store.db.execute("UPDATE ai_runs SET snapshot=? WHERE id=?", (json.dumps(saved), run.id))
                for number in range(3):
                    decision = {"id": "prior-call-" + str(number), "context": {"symbol": "MSFT"},
                                "provider_called": True, "final_action": "HOLD"}
                    service.store.db.execute("INSERT INTO ai_decisions VALUES(?,?,?,?,?)",
                                            (decision["id"], run.id, str(number), number, json.dumps(decision)))
                incompatible = json.loads(json.dumps(saved))
                incompatible.update(id="newer-wrong-recording", created_ms=2)
                incompatible["bars"][0]["close"] = 999
                service.store.db.execute("INSERT INTO ai_runs VALUES(?,?,?)",
                                        (incompatible["id"], "recorded", json.dumps(incompatible)))
        finally:
            await service.close()

        restored = Service(config, provider)
        try:
            status = restored.ai.status()
            assert status["bot"]["run_id"] == run.id
            assert status["bot"]["position"] == len(bars)
            assert status["bot"]["state"] == "paused"
            assert status["bot"]["enabled"] is False
            assert status["bot"]["calls"] == 3
            assert restored.ai.recording_task is None
            assert restored.ai.run.engine._pending is None
            assert status["account"]["fills"] == before["fills"]
            assert status["account"]["account"]["cash"] == before["account"]["cash"]
            assert status["account"]["account"]["equity"] == before["account"]["equity"]
            assert status["context"]["snapshot_sha256"] == data["snapshot_sha256"]
            assert provider.messages is None
            assert restored.store.db.execute("SELECT COUNT(*) FROM ai_runs WHERE id='newer-wrong-recording'").fetchone()[0] == 1
        finally:
            await restored.close()

    asyncio.run(scenario())


def test_selected_recording_and_assistant_history_use_one_instrument(tmp_path, monkeypatch):
    data = {"id": "yahoo-msft", "label": "SYNTHETIC MSFT isolation fixture", "symbol": "MSFT",
            "interval": 60, "timezone": "UTC", "synthetic": True, "currency": "USD",
            "source": "TEST MOCK", "provenance": "Synthetic regression; not captured Yahoo data",
            "adjustment": "None", "bars": [{"time": 60, "end_ms": 120000,
                "open": 400, "high": 402, "low": 399, "close": 401, "volume": 123,
                "eligible": True, "source_event_id": "test-msft-1"}]}
    data["snapshot_sha256"] = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    snapshot = tmp_path / "msft.json"
    snapshot.write_text(json.dumps(data))
    monkeypatch.setitem(DATASETS, "yahoo-msft", snapshot)

    async def scenario():
        provider = PresentationProvider()
        service = Service(Config(symbol="MSFT", recorded_dataset_id="yahoo-msft",
                                 db_path=str(tmp_path / "msft.sqlite3")), provider)
        try:
            db = service.store.db
            overview = service.trading.overview()
            assert [item["id"] for item in overview["datasets"]] == ["yahoo-msft"]
            assert overview["datasets"][0]["snapshot_sha256"] == data["snapshot_sha256"]
            historical = service.trading.backtest()
            assert historical["symbol"] == "MSFT"
            assert historical["account"]["currency"] == "USD"
            assert historical["dataset"]["snapshot_sha256"] == data["snapshot_sha256"]
            assert service.trading.get_run(historical["id"])["id"] == historical["id"]
            with pytest.raises(ValueError, match="selected for this presentation"):
                service.trading.backtest("yahoo-4-1")
            with db:
                archived = {"id": "archived-bhp-backtest", "symbol": "BHP.AX", "dataset": {"id": "yahoo-4-1"}}
                db.execute("INSERT INTO strategy_runs VALUES(?,?,?,?,?)",
                           (archived["id"], "backtest", "yahoo-4-1", 0, json.dumps(archived)))
                for symbol, stamp in [("MSFT", 1), ("BHP.AX", 2)]:
                    context_id = "test-" + symbol
                    record = {"id": "decision-" + symbol, "context": {"symbol": symbol}, "final_action": "HOLD"}
                    db.execute("INSERT INTO ai_decisions VALUES(?,?,?,?,?)",
                               (record["id"], "archived-" + symbol, context_id, stamp, json.dumps(record)))
                    db.execute("INSERT INTO ai_chat(created_ms,role,content,context_id) VALUES(?,?,?,?)",
                               (stamp, "assistant", "TEST MOCK past " + symbol, context_id))
                    db.execute("INSERT INTO ai_events(run_id,kind,created_ms,payload) VALUES(?,?,?,?)",
                               ("archived-" + symbol, "chat_completed", stamp,
                                json.dumps({"context": {"symbol": symbol, "context_id": context_id}})))
                    db.execute("INSERT INTO ai_analyses VALUES(?,?,?,?)",
                               ("vision-" + symbol, stamp, json.dumps({"symbol": symbol}), b"TEST MOCK"))

            assert service.trading.get_run(archived["id"]) is None
            assert db.execute("SELECT result FROM strategy_runs WHERE id=?", (archived["id"],)).fetchone() is not None
            with pytest.raises(ValueError, match="saved historical run"):
                service.ai.context("historical", archived["id"])

            status = await service.ai.control(True, "recorded")
            assert status["context"]["symbol"] == "MSFT"
            assert status["account"]["account"]["currency"] == "USD"
            assert status["bot"]["dataset_id"] == "yahoo-msft"
            assert status["bot"]["total"] == 1
            assert status["context"]["snapshot_sha256"] == data["snapshot_sha256"]
            assert [row["content"] for row in status["chat"]] == ["TEST MOCK past MSFT"]
            assert status["vision"]["symbol"] == "MSFT"
            assert [row["context"]["symbol"] for row in status["decisions"]] == ["MSFT"]
            assert db.execute("SELECT COUNT(*) FROM ai_decisions").fetchone()[0] == 2
            assert db.execute("SELECT COUNT(*) FROM ai_analyses").fetchone()[0] == 2

            # The recording is pinned at Start, even if its configured file goes away.
            snapshot.unlink()
            assert service.ai.status()["bot"]["total"] == 1
            assert service.trading.backtest()["dataset"]["snapshot_sha256"] == data["snapshot_sha256"]
            await service.ai.recording_task
            advanced = service.ai.status()
            assert advanced["bot"]["position"] == 1
            assert advanced["bot"]["state"] == "finished"
            assert advanced["chart"]["candles"][0]["close"] == 401
            await service.ai.chat("Summarize this account", "recorded")
            assert provider.messages == [{"role": "assistant", "content": "TEST MOCK past MSFT"},
                                         {"role": "user", "content": "Summarize this account"}]
            await service.ai.clear_chat()
            remaining = db.execute("SELECT content FROM ai_chat").fetchall()
            assert [row[0] for row in remaining] == ["TEST MOCK past BHP.AX"]
        finally:
            await service.close()

    asyncio.run(scenario())
