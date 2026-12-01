"""Independent offline regressions for historical grounding and truthful AI traces."""
import asyncio
import copy
import json
import time
import unittest
from contextlib import asynccontextmanager

from backend.ai_state import Run
from backend.config import Config
from backend.service import Service
from backend.strategy import StrategyConfig, StrategyEngine

HISTORY_START = 1_794_265_200_000
HISTORY_END = HISTORY_START + 300_000  # End after the fifth published worked bar.


class ReviewClock:
    def __init__(self):
        self.value = 1_000_000
    def __call__(self):
        return self.value


class ReviewProvider:
    """MOCK only: no credentials, external connections or real model claims."""
    mode = "mock"
    def __init__(self, blocked=False):
        self.calls = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        if not blocked:
            self.release.set()
    def status(self):
        return {"available": True, "provider": "TEST MOCK INDEPENDENT REVIEW", "text_model": "mock-review",
                "live_model": "mock-none", "message": "Offline regression fixture"}
    async def generate(self, context, **arguments):
        self.calls.append({"context": copy.deepcopy(context), **copy.deepcopy(arguments)})
        self.entered.set()
        await self.release.wait()
        proposal = {"action": "BUY", "confidence": .7, "rationale": "TEST MOCK known crossover fixture.",
                    "signal_alignment": "ALIGNED", "risk_flags": [], "symbol": context["symbol"],
                    "context_id": context["context_id"]}
        return {"text": json.dumps(proposal), "provider": "TEST MOCK INDEPENDENT REVIEW", "model": "mock-review",
                "request_id": "mock-independent-review", "usage": {"totalTokenCount": 1}}


@asynccontextmanager
async def fixture(provider=None, with_signal=False):
    provider = provider or ReviewProvider()
    service = Service(Config(symbol="TEST", db_path=":memory:"), ai_provider=provider)
    clock = ReviewClock()
    ai = service.ai
    ai.clock = clock
    if with_signal:
        run = Run("TEST-MOCK-REVIEW-RECORDED", "recorded", "TEST", clock())
        run.engine = StrategyEngine(StrategyConfig(fast=2, slow=3, starting_cash="1000", quantity=2, fee="1"),
                                    "TEST", execution="next_open", run_id=run.id, defer_orders=True)
        # Hand-specified prices: down initialization, equality, then one UP.
        opens, closes = [12, 12, 10, 8, 12], [12, 10, 8, 12, 13]
        for index, (opening, close) in enumerate(zip(opens, closes)):
            bar = {"time": index*60, "end_ms": (index+1)*60000, "open": opening,
                   "high": max(opening, close), "low": min(opening, close), "close": close, "volume": 100}
            run.open_recorded(bar)
            run.close_recorded(bar)
        ai.run, ai.enabled, ai.generation, ai.state = run, True, 1, "watching"
        with ai.db:
            ai._save_run(run)
    try:
        yield ai, service, clock
    finally:
        await service.close()


class ContextRegressionTests(unittest.TestCase):
    def test_bounded_historical_context_never_exposes_future_snapshot_tail_or_live_provenance(self):
        async def scenario():
            async with fixture() as (ai, service, clock):
                ai.live.last_event_id = "unrelated-live-source"
                ai.live.version = 99
                cases = [("worked-eight", 13, None, "SYNTHETIC fixture"),
                         ("yahoo-4-1", 59.779998779296875, 6, "Yahoo Finance v8 chart endpoint through 4.1 provider")]
                for dataset_id, expected_close, expected_event, expected_source in cases:
                    with self.subTest(dataset=dataset_id):
                        historical = service.trading.backtest(dataset_id, end_ms=HISTORY_END)
                        context = ai.context("historical", historical["id"])
                        self.assertEqual(context["mode"], "historical")
                        self.assertEqual(context["run_id"], historical["id"])
                        self.assertEqual(context["source_ms"], HISTORY_END)
                        self.assertEqual(context["received_ms"], HISTORY_END)
                        self.assertEqual(context["last_observed_price"], expected_close)
                        self.assertEqual(context["source_ms"], historical["account"]["mark_source_ms"])
                        self.assertEqual(context["source_event_id"], expected_event)
                        self.assertIsNone(context["account_version"])
                        self.assertEqual(context["source"], expected_source)
                        self.assertEqual(len(context["recent_completed_candles"]), 5)
                        self.assertTrue(all(bar["end_ms"] <= HISTORY_END for bar in context["recent_completed_candles"]))
                        self.assertEqual(context["latest_point"]["time"], HISTORY_START//1000 + 240)
                        self.assertEqual(context["snapshot_sha256"], historical["dataset"]["snapshot_sha256"])
                        self.assertNotEqual(historical["bars"][-1]["end_ms"], HISTORY_END,
                                            "The fixture intentionally contains future bars outside this run")
                self.assertEqual(ai.provider.calls, [])
        asyncio.run(scenario())

    def test_historical_financial_and_source_fields_remain_isolated_while_live_quotes_advance(self):
        async def scenario():
            async with fixture() as (ai, service, clock):
                historical = service.trading.backtest("worked-eight", end_ms=HISTORY_END)
                before = ai.context("historical", historical["id"])
                source = int(time.time()*1000)
                clock.value = source + 100
                await service.ingest("quote", {"id": "TEST", "time": str(source), "price": 999}, source+10)
                self.assertEqual(ai.live.forming["close"], 999)
                self.assertIsNotNone(ai.live.last_event_id)
                ai.live.version += 17
                after = ai.context("historical", historical["id"])
                stable = ("run_id", "symbol", "source", "source_ms", "received_ms", "source_event_id", "account_version",
                          "last_observed_price", "snapshot_sha256", "recent_completed_candles", "latest_point", "indicators",
                          "account", "recent_fills", "strategy", "signal", "previous_signal")
                self.assertEqual({key: before[key] for key in stable}, {key: after[key] for key in stable})
                self.assertEqual(after["account"]["mark"], "13")
                self.assertEqual(after["last_observed_price"], 13)
                self.assertIsNone(after["source_event_id"], "Synthetic history cannot borrow a live Yahoo receipt ID")
                self.assertEqual(ai.provider.calls, [])
        asyncio.run(scenario())

    def test_local_rate_budget_rejection_does_not_claim_a_provider_call(self):
        async def scenario():
            async with fixture(with_signal=True) as (ai, service, clock):
                before = ai.run.engine.result()["account"]
                ai.call_times = [clock()] * 6
                result = await ai.evaluate()
                decision = ai.decisions()[0]
                self.assertFalse(decision["provider_called"])
                self.assertIn("Local free-tier safeguard", decision["validation"]["reason"])
                self.assertNotIn("provider's free-tier quota", decision["validation"]["reason"])
                self.assertEqual(decision["provider_mode"], "mock")
                self.assertEqual(decision["validation"]["status"], "SKIPPED")
                self.assertEqual(decision["final_action"], "SKIPPED")
                self.assertIsNone(decision["proposed"])
                self.assertNotIn("provider_request_id", decision)
                self.assertEqual(ai.provider.calls, [])
                self.assertEqual(ai.run.engine.result()["account"], before)
                self.assertEqual(result["account"]["fills"], [])
                self.assertTrue(all(order["status"] != "pending" for order in result["account"]["orders"]))
        asyncio.run(scenario())

    def test_model_response_after_order_cancellation_is_skipped_without_rollback_error(self):
        async def scenario():
            provider = ReviewProvider(blocked=True)
            async with fixture(provider, with_signal=True) as (ai, service, clock):
                before = ai.run.engine.result()["account"]
                pending = asyncio.create_task(ai.evaluate())
                await asyncio.wait_for(provider.entered.wait(), 1)
                original_generation, original_version = ai.generation, ai.run.version
                cancelled = ai.run.engine.cancel_pending("TEST MOCK source outage while model was responding")
                self.assertEqual(len(cancelled), 1)
                # No bot-generation/account-version change: specifically exercise
                # revalidation of the underlying order's active state.
                self.assertEqual((ai.generation, ai.run.version), (original_generation, original_version))
                provider.release.set()
                result = await asyncio.wait_for(pending, 1)
                decision = ai.decisions()[0]
                self.assertTrue(decision["provider_called"])
                self.assertEqual(decision["validation"]["status"], "SKIPPED")
                self.assertIn("cancelled", decision["validation"]["reason"].lower())
                self.assertEqual(decision["final_action"], "SKIPPED")
                self.assertEqual(len(provider.calls), 1)
                self.assertEqual(result["bot"]["state"], "watching")
                self.assertIsNone(result["bot"]["error"])
                self.assertEqual(ai.run.engine.result()["account"], before)
                self.assertEqual(result["account"]["fills"], [])
                self.assertTrue(all(order["status"] == "cancelled" for order in result["account"]["orders"]))
        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
