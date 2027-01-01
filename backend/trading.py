"""4.2 adapters: immutable decision inputs, durable paper view, isolated final-bar runs."""
import hashlib
import json
import copy
from pathlib import Path
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo
from .strategy import StrategyConfig, StrategyEngine, run_backtest, batch_indicators
from .config import instrument_metadata

ROOT = Path(__file__).resolve().parents[1]
DATASETS = {"yahoo-4-1": ROOT / "fixtures/historical/bhp-4-1.json",
            "yahoo-msft": ROOT / "fixtures/historical/msft-presentation.json",
            "yahoo-qqq-5m": ROOT / "fixtures/historical/qqq-5m.json",
            "yahoo-ant": ROOT / "fixtures/historical/ant-presentation.json",
            "yahoo-aapl": ROOT / "fixtures/historical/aapl-presentation.json",
            "yahoo-btc-usd": ROOT / "fixtures/historical/btc-usd-presentation.json",
            "worked-eight": ROOT / "fixtures/worked-eight.json"}


def dataset(identifier):
    if identifier not in DATASETS:
        raise ValueError("Unknown dataset. Choose a published snapshot.")
    data = json.loads(DATASETS[identifier].read_text())
    actual = hashlib.sha256(json.dumps({k:v for k,v in data.items() if k != "snapshot_sha256"},
                                      sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if actual != data.get("snapshot_sha256"):
        raise ValueError("Historical snapshot checksum mismatch; do not reuse its run identity")
    return data


def metadata(data):
    return {k: v for k, v in data.items() if k != "bars"} | {
        "bar_count": len(data["bars"]),
        "start_ms": data["bars"][0]["time"] * 1000 if data["bars"] else None,
        "end_ms": data["bars"][-1]["end_ms"] if data["bars"] else None}


def regular_session_ms(timestamp_ms):
    """Regular Nasdaq hours for the authorized Dec31–Jan7 paper week.

    The next-week closure is New Year's Day, Jan1 2027; weekends never qualify.
    This is not a general exchange-calendar implementation for future runs.
    """
    stamp = datetime.fromtimestamp(timestamp_ms / 1000, timezone.utc).astimezone(ZoneInfo("America/New_York"))
    return stamp.weekday() < 5 and stamp.date().isoformat() not in {"2026-12-25", "2027-01-01"} and time(9, 30) <= stamp.time() < time(16)


class Trading:
    """Rebuild paper state from original market-event ID order, never corrected latest candles.

    A next-interval quote confirms the previous sampled interval. That same quote
    cannot fill the new decision. Only a subsequent accepted, non-late quote can.
    Vendor backfill and corrections never rewrite an already issued paper decision.
    """
    def __init__(self, store, recorded_dataset_id="yahoo-4-1", interval_seconds=60,
                 paper_start_ms=None, paper_end_ms=None, regular_session_only=False):
        self.store = store
        if isinstance(interval_seconds, bool) or interval_seconds not in (60, 300):
            raise ValueError("Paper candle interval must be 60 or 300 seconds")
        if paper_start_ms is not None and (type(paper_start_ms) is not int or paper_start_ms < 0):
            raise ValueError("paper_start_ms must be a nonnegative integer")
        if paper_end_ms is not None and (type(paper_end_ms) is not int or paper_end_ms <= (paper_start_ms or 0)):
            raise ValueError("paper_end_ms must follow the paper start")
        self.paper_start_ms, self.paper_end_ms = paper_start_ms, paper_end_ms
        self.regular_session_only = bool(regular_session_only)
        self.interval_seconds = interval_seconds
        self.interval_ms = interval_seconds * 1000
        self.run_id = "paper-v1" if interval_seconds == 60 else "paper-5m-v1"
        self.recorded_dataset_id = recorded_dataset_id
        self._recording = dataset(recorded_dataset_id)
        if getattr(store, "interval_seconds", 60) != interval_seconds:
            raise ValueError("Paper strategy interval must match its capture database")
        if recorded_dataset_id != "yahoo-4-1" and self._recording.get("interval", 60) != interval_seconds:
            raise ValueError("Recorded session interval must match the paper strategy interval")
        if recorded_dataset_id != "yahoo-4-1" and self._recording["symbol"] != store.symbol:
            raise ValueError("Recorded session must match the live presentation symbol")
        store.db.executescript("""
        CREATE TABLE IF NOT EXISTS strategy_runs (
          id TEXT PRIMARY KEY, kind TEXT NOT NULL, snapshot_id TEXT NOT NULL,
          last_event_id INTEGER NOT NULL, result TEXT NOT NULL);
        """)
        restricted = paper_start_ms is not None or paper_end_ms is not None or regular_session_only
        authorization = (self.run_id, store.symbol, interval_seconds, paper_start_ms, paper_end_ms, int(regular_session_only))
        if restricted:
            store.db.execute("""CREATE TABLE IF NOT EXISTS paper_authorizations (
                run_id TEXT PRIMARY KEY, symbol TEXT NOT NULL, interval_seconds INTEGER NOT NULL,
                start_ms INTEGER, end_ms INTEGER, regular_session_only INTEGER NOT NULL)""")
        # Omitting previously saved restrictions is also a configuration change;
        # it cannot turn the same captured run into an unbounded paper account.
        if store.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='paper_authorizations'").fetchone():
            previous = store.db.execute("SELECT * FROM paper_authorizations WHERE run_id=?", (self.run_id,)).fetchone()
            if previous is not None and tuple(previous) != authorization:
                raise ValueError("Saved paper authorization differs; use a new database for a new run")
        if restricted:
            with store.db:
                store.db.execute("INSERT OR IGNORE INTO paper_authorizations VALUES(?,?,?,?,?,?)", authorization)
        self.engine = StrategyEngine(StrategyConfig(interval_seconds=interval_seconds), store.symbol, execution="next_quote", run_id=self.run_id)
        self.cursor = 0
        self.forming = None
        self.last_source = None
        self.capture_gap = False
        self.mark_meta = {"mark_source": "No observed mark", "mark_event_id": None, "mark_available_ms": None}
        self.mark_time = None
        for event in store.events():
            self.consume(event, persist=False)
        self.save()

    def consume(self, event, persist=True):
        if event["id"] <= self.cursor:
            return
        self.cursor = event["id"]
        kind = event["kind"]
        if kind == "paper_control" and event["payload"].get("action") == "finish" and event["payload"].get("run_id") == self.run_id:
            self.engine.cancel_pending("authorized_paper_run_finished")
            self.engine.finish()
            if persist:
                self.save()
            return
        if self.engine._finished or (self.paper_end_ms is not None and event["received_ms"] >= self.paper_end_ms):
            self._exclude_quote("paper_authorization_ended")
            if persist:
                self.save()
            return
        if kind == "quote" and (event.get("supersedes_id") or
                (self.last_source is not None and event["source_ms"] < self.last_source)):
            # A correction/late historical quote is not a loss of today's feed.
            # It may revise chart history but cannot cancel a current order or
            # alter its original quote-based signal, mark or forming interval.
            self.engine.ignore("Late quote/correction retained in market log; issued paper decisions unchanged", event_id=event["id"])
            if persist:
                self.save()
            return
        if kind == "quote" and not self._quote_allowed(event):
            self._exclude_quote("outside_authorized_session")
            if persist:
                self.save()
            return
        if kind == "bar" and event["payload"].get("finalized"):
            self.mark(event["payload"]["close"], event["payload"]["start_ms"]+self.interval_ms, event,
                      "Yahoo finalized minute aggregate · interval-end mark" if self.interval_seconds == 60 else "Yahoo finalized 5-minute aggregate · interval-end mark")
        if kind == "feed" and event["payload"].get("state") in ("paused", "unavailable"):
            if self.regular_session_only:
                self.engine.cancel_pending("market_feed_unavailable")
            self.capture_gap = True
            if self.forming:
                self.forming["gap"] = True
        if kind == "quote":
            source = event["source_ms"]
            price = event["payload"]["price"]
            bucket = source // self.interval_ms * self.interval_seconds
            if self.regular_session_only and self.forming and bucket > self.forming["time"] + self.interval_seconds:
                self._exclude_quote("market_observation_gap")
            # Pending decisions predate this quote. New decisions below carry
            # this event ID and cannot retroactively execute at its price.
            if not self.regular_session_only or not self.capture_gap:
                self.engine.execute_pending(price, source, event["received_ms"], event["id"])
            if self.forming is None or bucket > self.forming["time"]:
                first = self.forming is None
                if self.forming:
                    self.engine.close_bar(self.forming, confirmation_ms=event["received_ms"], event_id=event["id"])
                self.forming = {"time": bucket, "end_ms": (bucket+self.interval_seconds)*1000,
                                "open": price, "high": price, "low": price, "close": price,
                                "volume": None, "eligible": not first and not self.capture_gap,
                                "gap": self.capture_gap, "source_event_id": event["id"]}
                self.capture_gap = False
            else:
                self.forming["high"] = max(price, self.forming["high"])
                self.forming["low"] = min(price, self.forming["low"])
                self.forming["close"] = price
            self.last_source = source
            self.mark(price, source, event, "Yahoo sampled quote")
        if persist:
            self.save()

    def _exclude_quote(self, reason):
        self.engine.cancel_pending(reason)
        self.capture_gap = True
        if self.forming:
            self.forming["gap"] = True

    def _quote_allowed(self, event):
        source, received = event["source_ms"], event["received_ms"]
        if self.paper_start_ms is not None and (source < self.paper_start_ms or received < self.paper_start_ms):
            return False
        if self.paper_end_ms is not None and (source >= self.paper_end_ms or received >= self.paper_end_ms):
            return False
        if self.regular_session_only:
            if not 0 <= received-source <= 30000:
                return False  # Stale/future source data cannot execute unattended orders.
            hours = event["payload"].get("raw", {}).get("market_hours")
            return not isinstance(hours, bool) and hours in (1, "1", "REGULAR") and regular_session_ms(source) and regular_session_ms(received)
        return True

    def paper(self):
        result = self.engine.result()
        result["account"]["currency"] = instrument_metadata(self.store.symbol)["currency"]
        result["account"]["quantity_unit"] = "BTC" if self.store.symbol == "BTC-USD" else "shares"
        result["account"].update(self.mark_meta)
        if self.paper_start_ms is not None or self.paper_end_ms is not None or self.regular_session_only:
            result["authorization"] = {"start_ms": self.paper_start_ms, "end_ms": self.paper_end_ms,
                "regular_session_only": self.regular_session_only, "interval_seconds": self.interval_seconds,
                "source_hours_required": "REGULAR" if self.regular_session_only else None}
        return result | {"id": self.run_id, "mode": "SIMULATED PAPER",
            "last_event_id": self.cursor, "forming_excluded": True,
            "basis": "Original captured quote availability order; sampled quote closes. First partial interval/gaps excluded. The first next-interval quote confirms; a later quote fills. Corrected chart history can differ from frozen decision inputs.",
            "forming": self.forming, "recording_start_ms": self.store.db.execute(
                "SELECT MIN(received_ms) FROM events WHERE symbol=? AND kind='quote'", (self.store.symbol,)).fetchone()[0]}

    def mark(self, price, source_ms, event, basis):
        # Known bar valuations may advance a stale quote mark, but never create
        # decisions/fills or alter earlier immutable account snapshots.
        if source_ms <= event["received_ms"] and (self.mark_time is None or source_ms >= self.mark_time):
            self.engine.mark(price, source_ms)
            self.mark_time = source_ms
            self.mark_meta = {"mark_source": basis, "mark_event_id": event["id"],
                              "mark_available_ms": event["received_ms"]}

    def save(self):
        result = self.paper()
        with self.store.db:
            self.store.db.execute("INSERT OR REPLACE INTO strategy_runs VALUES(?,?,?,?,?)",
                (self.run_id, "paper", "original-capture-availability", self.cursor, json.dumps(result)))

    def recording(self):
        """One pinned snapshot supplies both the AI replay and its backtest."""
        return copy.deepcopy(self._recording)

    def overview(self):
        result = self.paper()
        identifiers = ("yahoo-4-1", "worked-eight") if self.recorded_dataset_id == "yahoo-4-1" else (self.recorded_dataset_id,)
        return {"paper": result, "datasets": [metadata(self.recording() if key == self.recorded_dataset_id else dataset(key)) for key in identifiers],
                "chart": {k: result[k] for k in ("points", "signals", "fills", "config")}}

    def backtest(self, identifier=None, fast=None, slow=None, start_ms=None, end_ms=None):
        identifier = identifier or self.recorded_dataset_id
        if self.recorded_dataset_id != "yahoo-4-1" and identifier != self.recorded_dataset_id:
            raise ValueError("Use the recorded session selected for this presentation")
        data = self.recording() if identifier == self.recorded_dataset_id else dataset(identifier)
        synthetic = data["synthetic"]
        config = StrategyConfig(fast=fast if fast is not None else (2 if synthetic else 5),
            slow=slow if slow is not None else (3 if synthetic else 20),
            starting_cash="1000" if synthetic else "10000", quantity=2 if synthetic else 10, fee="1",
            interval_seconds=data.get("interval", 60))
        parameters = {"snapshot": data["snapshot_sha256"], "strategy_version": "4.2-v1",
                      "config":config.as_dict(), "fast": config.fast, "slow": config.slow,
                      "start_ms": start_ms, "end_ms": end_ms}
        run_id = "bt-" + hashlib.sha256(json.dumps(parameters, sort_keys=True).encode()).hexdigest()[:20]
        row = self.store.db.execute("SELECT result FROM strategy_runs WHERE id=?", (run_id,)).fetchone()
        if row:
            return json.loads(row[0])
        result = run_backtest(data["bars"], config, data["symbol"], run_id=run_id, start_ms=start_ms, end_ms=end_ms)
        result["account"]["currency"] = data["currency"]
        result["account"]["quantity_unit"] = "BTC" if data["symbol"] == "BTC-USD" else "shares"
        result.update({"id": run_id, "mode": "HISTORICAL · SIMULATED", "dataset": metadata(data),
                       "bars": data["bars"], "parameters": parameters})
        with self.store.db:
            self.store.db.execute("INSERT INTO strategy_runs VALUES(?,?,?,?,?)",
                (run_id, "backtest", identifier, 0, json.dumps(result)))
        return result

    def get_run(self, run_id):
        row = self.store.db.execute("SELECT result FROM strategy_runs WHERE id=? AND kind='backtest'", (run_id,)).fetchone()
        result = json.loads(row[0]) if row else None
        if result and self.recorded_dataset_id != "yahoo-4-1" and result.get("dataset", {}).get("id") != self.recorded_dataset_id:
            return None
        return result
