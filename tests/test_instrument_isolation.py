"""Offline unit/currency isolation check; synthetic quote, no provider traffic."""
import asyncio
import time
import pytest

from backend.ai import AIWorkstation
from backend.config import Config
from backend.service import Service


class NoNetworkProvider:
    def status(self):
        return {"available": True, "provider": "TEST MOCK", "text_model": "mock",
                "live_model": "mock-audio", "message": "Offline isolation fixture"}

    async def generate(self, *args, **kwargs):
        raise AssertionError("Currency isolation must not call a model")


@pytest.mark.parametrize("symbol", ["AAPL", "MSFT"])
def test_us_live_units_remain_separate_from_bhp_recorded_and_historical_accounts(tmp_path, monkeypatch, symbol):
    async def hold_recording(self, generation):
        # Exercise the real mode transition without advancing the fixture clock
        # into model decisions; cancellation releases this task on Stop/close.
        await asyncio.Future()

    monkeypatch.setattr(AIWorkstation, "recorded", hold_recording)

    async def scenario():
        service = Service(Config(symbol=symbol, db_path=str(tmp_path / "us-equity.sqlite3"), recorded_dataset_id="yahoo-4-1"), NoNetworkProvider())
        try:
            source_ms = time.time_ns() // 1_000_000 - 1000
            await service.ingest("quote", {"id": symbol, "time": str(source_ms), "price": 344.475}, source_ms + 100)
            status = service.status()
            assert (status["symbol"], status["price_unit"], status["volume_unit"]) == (symbol, "USD", "shares")
            assert status["expected_delay_seconds"] == 0
            assert "ASX" not in status["data_label"]
            assert service.trading.paper()["account"]["currency"] == "USD"
            live = service.ai.status()
            assert live["context"]["symbol"] == symbol
            assert live["account"]["account"]["currency"] == "USD"

            historical = service.trading.backtest("yahoo-4-1")
            assert historical["symbol"] == "BHP.AX"
            assert historical["account"]["currency"] == "AUD"
            assert service.ai.context("historical", historical["id"])["account"]["currency"] == "AUD"

            recorded = await service.ai.control(True, "recorded")
            assert recorded["context"]["symbol"] == "BHP.AX"
            assert recorded["account"]["account"]["currency"] == "AUD"
            assert service.status()["price_unit"] == "USD"
            assert service.trading.paper()["account"]["currency"] == "USD"

            await service.ai.control(False)
            live = await service.ai.control(True, "live")
            assert live["context"]["symbol"] == symbol
            assert live["account"]["account"]["currency"] == "USD"
            assert live["account"]["account"]["quantity"] == 0
            assert service.store.count() == 1
        finally:
            await service.close()

    asyncio.run(scenario())
