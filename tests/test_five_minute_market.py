"""Synthetic five-minute edge cases; no Yahoo/model requests or live databases."""
import io
import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from backend.market import CandleEngine, normalize_bar
from backend.provider import YahooProvider
from backend.replay import Replay
from backend.store import Store


BASE = 1796913000000  # 2026-12-10 14:30 UTC, aligned to five minutes.


def quote(store, second, price, received=None, **kwargs):
    return store.append("quote", {"id": "QQQ", "price": price,
        "time": str(BASE + second * 1000)}, BASE + (second if received is None else received) * 1000,
        source="SYNTHETIC TEST", **kwargs)


def aggregate(**fields):
    return {"start_ms": BASE, "open":100, "high":105, "low":97, "close":103,
            "volume":700, "finalized":True, **fields}


def test_five_minute_ohlcv_boundary_duplicate_late_correction_and_restart(tmp_path):
    path = tmp_path / "five-minute.sqlite3"
    store = Store(path, "QQQ", 300)
    quote(store, 10, 100, 12)
    endpoint, _ = quote(store, 299, 103)
    low, _ = quote(store, 130, 98, 299.2)  # Late arrival is ordered by source time.
    quote(store, 105, 105, 299.3)
    assert len(store.history()) == 1 and not store.history()[0]["elapsed"]
    duplicate, changes = quote(store, 299, 103, 299.5)
    assert duplicate is None and changes == [] and store.count() == 4
    quote(store, 300, 107)  # [14:30, 14:35), then [14:35, 14:40).
    first, second = store.history()
    assert [first[k] for k in ("open", "high", "low", "close")] == [100, 105, 98, 103]
    assert first["end_ms"] == BASE + 300000 and first["elapsed"]
    assert second["time"] * 1000 == BASE + 300000 and not second["elapsed"]
    assert first["volume"] is None and first["quote_count"] == 4
    corrected, _ = quote(store, 130, 97, 301, supersedes_id=low["id"])
    assert corrected["supersedes_id"] == low["id"]
    assert store.history()[0]["low"] == 97 and store.history()[0]["elapsed"]
    before, _ = store.append("bar", aggregate(), BASE + 302000, source="SYNTHETIC TEST")
    after, _ = store.append("bar", aggregate(close=104, volume=720), BASE + 303000,
                            source="SYNTHETIC TEST")
    assert after["supersedes_id"] == before["id"] and after["revision"] == 2
    candle = store.history()[0]
    assert [candle[k] for k in ("open", "high", "low", "close", "volume")] == [100, 105, 97, 104, 720]
    assert candle["price_source"] == "Yahoo 5m aggregate"
    assert candle["volume_source"] == "Yahoo 5m reconciliation"
    assert not candle["partial"] and candle["last_quote_event_id"] == corrected["id"]
    assert store.events()[1]["id"] == endpoint["id"]
    assert store.events()[2]["payload"]["price"] == 98  # Original revision is immutable.
    saved = store.history()
    event_count = store.count()
    store.close()
    restored = Store(path, "QQQ", 300)
    assert restored.history() == restored.engine.history() == saved
    assert restored.count() == event_count
    restored.close()
    with pytest.raises(ValueError, match="different candle interval"):
        Store(path, "QQQ", 60)


def test_five_minute_replay_retains_recorded_clock_revisions_and_state_isolation():
    store = Store(":memory:", "QQQ", 300)
    try:
        quote(store, 10, 100, 12)
        quote(store, 280, 103, 281)
        store.append("clock", {"at_ms":BASE+300000}, BASE+300000, source="SYNTHETIC TEST")
        quote(store, 150, 97, 301)
        store.append("bar", aggregate(), BASE+302000, source="SYNTHETIC TEST")
        store.append("bar", aggregate(close=104, volume=720), BASE+303000, source="SYNTHETIC TEST")
        original = store.events()
        saved = store.history()
        expected = {}
        for row in store.db.execute("SELECT event_id,candle FROM candle_versions ORDER BY event_id,start_ms"):
            expected.setdefault(row["event_id"], []).append(json.loads(row["candle"]))
        replay = Replay(original, "QQQ", {"interval":300})
        first = replay.step()
        assert replay.status_data["interval"] == 300
        assert first["candles"][0]["end_ms"] == BASE+300000
        assert not first["candles"][0]["elapsed"]  # Today's wall clock never closes replay.
        output = [first]
        for event in original[1:]:
            result = replay.step()
            assert result["event"] == event
            assert result["candles"] == expected.get(event["id"], [])
            output.append(result)
        assert replay.engine.history() == saved and replay.state == "finished"
        replay.reset()
        assert replay.engine.interval_seconds == 300 and replay.status_data["interval"] == 300
        assert [replay.step() for _ in original] == output
        assert store.events() == original and store.history() == saved
    finally:
        store.close()


def test_five_minute_provider_requests_correct_interval_and_preserves_volume_semantics():
    stamps = [BASE//1000, BASE//1000+300, BASE//1000+360, BASE//1000+600]
    payload = {"chart":{"result":[{"meta":{"regularMarketTime":stamps[-1]+1,
        "regularMarketVolume":1000}, "timestamp":stamps,
        "indicators":{"quote":[{"open":[100]*4,"high":[105]*4,"low":[97]*4,
            "close":[103]*4,"volume":[700,None,999,0]}]}}]}}
    provider = YahooProvider(SimpleNamespace(config=SimpleNamespace(symbol="QQQ", interval_seconds=300)))
    with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(payload).encode())) as opened:
        bars = provider.fetch_bars()
    assert "interval=5m" in opened.call_args.args[0].full_url
    assert [bar["start_ms"] for bar in bars] == [BASE, BASE+300000, BASE+600000]
    assert [bar["volume"] for bar in bars] == [700, None, 0]
    assert [bar["finalized"] for bar in bars] == [True, True, False]
    assert normalize_bar(aggregate(), 300)["volume"] == 700
    with pytest.raises(ValueError, match="UTC candle interval boundary"):
        normalize_bar(aggregate(start_ms=BASE+60000), 300)
    for invalid in (0, 61, 120, True):
        with pytest.raises(ValueError):
            CandleEngine(invalid)


def test_minute_only_partial_counter_is_not_silently_reused_for_five_minute_candles():
    store = Store(":memory:", "QQQ", 300)
    try:
        for second, counter in [(10, 1000), (240, 2000)]:
            store.append("quote", {"id":"QQQ", "price":100, "time":str(BASE+second*1000),
                                   "day_volume":str(counter)}, BASE+(second+1)*1000)
        candle = store.history()[0]
        assert candle["volume"] is None and "volume_partial" not in candle
    finally:
        store.close()


def test_initialization_command_uses_the_configured_interval(tmp_path, monkeypatch):
    import runpy
    import backend.config as configuration
    path = tmp_path / "initialized-qqq.sqlite3"
    config = configuration.Config(symbol="QQQ", db_path=str(path), interval_seconds=300,
                                  paper_run_id=None, paper_start_ms=None, paper_end_ms=None)
    monkeypatch.setattr(configuration, "Config", lambda: config)
    runpy.run_module("scripts.init_db", run_name="__main__")
    restored = Store(path, "QQQ", 300)
    try:
        assert restored.count() == 0
        assert restored.db.execute("SELECT interval_seconds FROM market_intervals WHERE symbol='QQQ'").fetchone()[0] == 300
    finally:
        restored.close()
