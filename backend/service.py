import asyncio
import time
from .store import Store
from .provider import YahooProvider, now_ms
from .trading import Trading, regular_session_ms
from .ai import AIWorkstation
from .config import instrument_metadata


class Service:
    def __init__(self, config, ai_provider=None):
        self.config = config
        self.store = Store(config.db_path, config.symbol, getattr(config, "interval_seconds", 60))
        self.trading = Trading(self.store, config.recorded_dataset_id,
                               interval_seconds=self.store.interval_seconds,
                               paper_start_ms=getattr(config, "paper_start_ms", None),
                               paper_end_ms=getattr(config, "paper_end_ms", None),
                               regular_session_only=getattr(config, "regular_session_only", False))
        self.state = "connecting"
        self.error = None
        self.volume_error = None
        self.clients = set()
        self.provider = YahooProvider(self)
        self.ticker = None
        self.lock = asyncio.Lock()
        self.last_duration_ms = None
        self.ai = AIWorkstation(self,ai_provider)

    def status(self):
        latest_row = self.store.db.execute("SELECT * FROM events WHERE symbol=? AND kind='quote' ORDER BY id DESC LIMIT 1", (self.config.symbol,)).fetchone()
        latest = self.store.decode(latest_row) if latest_row else None
        quote_count, latest_source = self.store.db.execute("SELECT COUNT(*),MAX(source_ms) FROM events WHERE symbol=? AND kind='quote'", (self.config.symbol,)).fetchone()
        instrument = instrument_metadata(self.config.symbol)
        delay = instrument["expected_delay_seconds"]
        state = self.state
        if state == "receiving" and latest_source and now_ms()-latest_source > (self.config.stale_seconds+delay)*1000:
            state = "stale"
        result = {"symbol": self.config.symbol, "interval":self.store.interval_seconds, "source":"Yahoo Finance",
                "state":state, "upstream_state":self.state,
                "expected_delay_seconds":delay, "data_label":instrument["data_label"],
                "price_unit":instrument["price_unit"], "volume_unit":instrument["volume_unit"],
                "last_source_ms": latest_source, "last_received_ms":latest["received_ms"] if latest else None,
                "last_event_id":latest["id"] if latest else None,
                "event_count":self.store.count(), "quote_count":quote_count,
                "duplicate_count":self.store.duplicates, "error":self.error,
                "volume_status": self.volume_error or f"Yahoo {self.store.interval_seconds // 60}m reconciliation · up to 30s polling lag; vendor delay additional",
                "processing_ms":self.last_duration_ms,
                "database":"data/market.sqlite3" if self.config.db_path.endswith("data/market.sqlite3") else "configured SQLite database"}
        capture_running = bool(self.provider.runner and not self.provider.runner.done())
        result["capture_running"] = capture_running
        end = getattr(self.config, "paper_end_ms", None)
        if end is not None:
            start = getattr(self.config, "paper_start_ms", None)
            clock = now_ms()
            finished = self.trading.engine._finished
            enabled = (start is None or clock >= start) and clock < end and not finished
            result["paper_run"] = {"id": getattr(self.config, "paper_run_id", "qqq-5m-week"),
                "symbol": self.config.symbol, "interval_seconds": self.store.interval_seconds,
                "start_ms": start, "end_ms": end, "enabled": enabled,
                "state": "completed" if finished else "expired" if clock >= end else "scheduled" if start is not None and clock < start else "waiting_regular_session" if getattr(self.config, "regular_session_only", False) and not regular_session_ms(clock) else "running",
                "capture_running": capture_running,
                "regular_session_only": getattr(self.config, "regular_session_only", False),
                "execution": "SIMULATED PAPER"}
        return result

    async def start(self):
        if getattr(self.config, "paper_end_ms", None) is not None and self.store.count():
            await self.set_feed("unavailable", "Scheduled capture restarted; observation coverage must warm up again")
        self.ticker = asyncio.create_task(self.clock_loop())
        await self.provider.start()

    async def close(self):
        await self.ai.close()
        await self.provider.stop()
        if self.ticker:
            self.ticker.cancel()
            await asyncio.gather(self.ticker,return_exceptions=True)
        self.store.close()

    async def ingest(self, kind, payload, received=None):
        started = time.perf_counter()
        async with self.lock:
            event, candles = self.store.append(kind,payload,received or now_ms())
            if event:
                self.trading.consume(event)
                try:
                    self.ai.on_market(event)
                except Exception:
                    self.ai.enabled = False
                    self.ai.state = "error"
                    self.ai.error = "AI persistence failed; market capture continues independently"
                self.last_duration_ms = round((time.perf_counter()-started)*1000,3)
                paper = self.trading.paper()
                await self.broadcast({"type":"update","event":event,"candles":candles,"status":self.status(),
                    "strategy":paper,"indicators":{k:paper[k] for k in ("points","signals","fills","config")}})
                if self.ai.enabled or kind == "quote":
                    await self.ai.publish()
            return event, candles

    async def set_feed(self,state,error):
        self.state,self.error = state,error
        await self.ingest("feed", {"state":state,"detail":error})
        await self.broadcast_status()

    async def broadcast_status(self):
        await self.broadcast({"type":"status","status":self.status()})

    async def broadcast(self, message):
        # Slow browsers cannot block capture. Bounded queues require a fresh snapshot
        # when overflow closes that browser; records remain durable in SQLite.
        for queue in tuple(self.clients):
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                self.clients.discard(queue)
                while not queue.empty():
                    queue.get_nowait()
                queue.put_nowait({"type":"resync"})

    async def clock_loop(self):
        while True:
            await asyncio.sleep(1)
            clock = now_ms()
            if any(not c["elapsed"] and c["end_ms"]<=clock for c in self.store.engine.candles.values()):
                await self.ingest("clock", {"at_ms":clock},clock)
            await self.broadcast_status()
