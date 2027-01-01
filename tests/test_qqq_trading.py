"""Synthetic five-minute accounting/session cases; not live provider proof."""
import copy
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import pytest

from backend.store import Store
from backend.strategy import StrategyConfig, StrategyEngine
from backend.trading import DATASETS, Trading, dataset, regular_session_ms

BASE = int(datetime(2026, 12, 31, 14, 30, tzinfo=timezone.utc).timestamp()*1000)


def quote(store, trading, bucket, second, price, *, received_ms=None, market_hours=1, supersedes_id=None):
    source = BASE + bucket*300000 + second*1000
    event, _ = store.append("quote", {"id":"QQQ", "time":source,"price":price,
                            "market_hours":market_hours}, received_ms if received_ms is not None else source+100, supersedes_id=supersedes_id)
    if event:
        trading.consume(event)
    return event


def test_five_minute_confirmation_requires_a_later_quote_for_fill():
    store = Store(":memory:", "QQQ", interval_seconds=300)
    trading = Trading(store, "yahoo-qqq-5m", interval_seconds=300)
    trading.engine = StrategyEngine(StrategyConfig(fast=2, slow=3, starting_cash="1000",
        quantity=2, fee="1", interval_seconds=300), "QQQ", execution="next_quote", run_id=trading.run_id)
    try:
        for bucket, price in enumerate([12, 12, 10, 8, 12, 13]):
            quote(store, trading, bucket, 1, price)
            quote(store, trading, bucket, 299, price)
        trigger = quote(store, trading, 6, 0, 14)
        pending = trading.paper()
        assert pending["id"] == "paper-5m-v1" and pending["config"]["interval_seconds"] == 300
        assert pending["points"][-1]["fast"] == 12.5
        assert pending["points"][-1]["slow"] == 11
        assert pending["orders"][0]["status"] == "pending"
        assert pending["signals"][0]["event_id"] == trigger["id"]
        assert pending["account"]["cash"] == "1000" and not pending["fills"]
        execution = quote(store, trading, 6, 1, 15)
        fill = trading.paper()["fills"][0]
        assert fill["event_id"] == execution["id"] > trigger["id"]
        assert fill["price"] == "15" and fill["cash_after"] == "969"
        assert trading.forming["time"] == (BASE+6*300000)//1000
        assert trading.forming["end_ms"] == BASE+7*300000
    finally:
        store.close()


def test_five_minute_paper_reconstructs_identical_account_and_interval_after_restart(tmp_path):
    path = tmp_path/"qqq.sqlite3"
    store = Store(path, "QQQ", interval_seconds=300)
    trading = Trading(store, "yahoo-qqq-5m", interval_seconds=300)
    for bucket in range(45):
        price = 650+10*math.sin(bucket/4)
        quote(store,trading,bucket,1,price)
        quote(store,trading,bucket,299,price+.01)
    expected = trading.paper()
    assert expected["config"]["interval_seconds"] == 300
    assert expected["fills"]
    count = store.count()
    store.close()
    restored_store = Store(path, "QQQ", interval_seconds=300)
    try:
        restored = Trading(restored_store,"yahoo-qqq-5m",interval_seconds=300)
        assert restored.paper() == expected
        assert restored_store.count() == count
        assert restored_store.db.execute("SELECT id FROM strategy_runs WHERE kind='paper'").fetchone()[0] == "paper-5m-v1"
    finally:
        restored_store.close()


def test_regular_session_and_authorization_cancel_pending_without_afterhours_or_expired_fills():
    store = Store(":memory:", "QQQ", interval_seconds=300)
    deadline = BASE+7*86400000
    trading = Trading(store,"yahoo-qqq-5m",300,BASE,deadline,True)
    trading.engine = StrategyEngine(StrategyConfig(fast=2,slow=3,starting_cash="1000",quantity=2,
        fee="1",interval_seconds=300),"QQQ",execution="next_quote",run_id=trading.run_id)
    try:
        before = quote(store,trading,-1,299,999)  # Source predates authorization.
        assert trading.paper()["account"]["mark"] is None
        for bucket, price in enumerate([12,12,10,8,12,13]):
            quote(store,trading,bucket,1,price)
            quote(store,trading,bucket,299,price)
        trigger = quote(store,trading,6,0,14)
        assert trading.paper()["orders"][0]["status"] == "pending"
        # A source-marked postmarket quote cannot fill even inside wall-clock regular hours.
        quote(store,trading,6,1,15,market_hours=2)
        result = trading.paper()
        assert result["orders"][0]["status"] == "cancelled" and not result["fills"]
        assert result["account"]["cash"] == "1000" and result["account"]["fees"] == "0"
        mark = result["account"]["mark"]
        quote(store,trading,6,2,777,market_hours=True)
        quote(store,trading,78,0,888)  # Claimed regular flag cannot bypass16:00ETclose.
        quote(store,trading,288,0,999)  # Claimed regular flag cannot bypassJan1holiday.
        assert trading.paper()["account"]["mark"] == mark
        quote(store,trading,6,3,1000,received_ms=deadline)  # Available only at deadline.
        assert trading.paper()["account"]["mark"] == mark
        assert trading.cursor > trigger["id"] > before["id"]
        assert regular_session_ms(BASE)
        assert not regular_session_ms(BASE+390*60000)  # 16:00 ET belongs outside session.
        assert not regular_session_ms(BASE+86400000)  # Jan1,2027 holiday.
        assert not regular_session_ms(BASE+2*86400000)  # Saturday.
        assert not regular_session_ms(BASE+3*86400000)  # Sunday.
    finally:
        store.close()


def test_finish_control_is_persisted_and_does_not_force_liquidation(tmp_path):
    path = tmp_path/"ended.sqlite3"
    store = Store(path,"QQQ",interval_seconds=300)
    end = BASE+7*86400000
    trading = Trading(store,"yahoo-qqq-5m",300,BASE,end,True)
    quote(store,trading,0,1,650)
    event, _ = store.append("paper_control", {"action":"finish","run_id":"paper-5m-v1"},end)
    trading.consume(event)
    expected = trading.paper()
    assert expected["summary"]["finished"] and expected["account"]["quantity"] == 0
    assert not expected["fills"] and expected["account"]["cash"] == "10000"
    store.close()
    reopened = Store(path,"QQQ",interval_seconds=300)
    try:
        restored = Trading(reopened,"yahoo-qqq-5m",300,BASE,end,True)
        assert restored.paper() == expected
    finally:
        reopened.close()


def test_unattended_pending_order_cannot_fill_on_first_quote_after_a_gap():
    for cause in ("feed", "missing_bucket", "stale_quote"):
        store = Store(":memory:", "QQQ", interval_seconds=300)
        trading = Trading(store, "yahoo-qqq-5m", 300, BASE, BASE+7*86400000, True)
        trading.engine = StrategyEngine(StrategyConfig(fast=2, slow=3, starting_cash="1000", quantity=2,
            fee="1", interval_seconds=300), "QQQ", execution="next_quote", run_id=trading.run_id)
        try:
            for bucket, price in enumerate([12,12,10,8,12,13]):
                quote(store,trading,bucket,1,price)
                quote(store,trading,bucket,299,price)
            quote(store,trading,6,0,14)
            assert trading.paper()["orders"][0]["status"] == "pending"
            if cause == "feed":
                event, _ = store.append("feed", {"state":"unavailable"}, BASE+6*300000+1000)
                trading.consume(event)
                quote(store,trading,6,2,15)
            elif cause == "missing_bucket":
                quote(store,trading,8,0,15)
            else:
                quote(store,trading,6,1,15,received_ms=BASE+6*300000+32000)
            result = trading.paper()
            assert result["orders"][0]["status"] == "cancelled"
            assert not result["fills"] and result["account"]["cash"] == "1000"
        finally:
            store.close()


def test_five_minute_backtest_retains_independently_supplied_eight_bar_accounting(tmp_path,monkeypatch):
    source = json.loads((Path(__file__).resolve().parents[1]/"fixtures/worked-eight.json").read_text())
    data = copy.deepcopy(source)
    data.update(id="yahoo-qqq-5m",symbol="QQQ",interval=300,label="SYNTHETIC five-minute accounting fixture")
    for index, bar in enumerate(data["bars"]):
        bar["time"] = BASE//1000+index*300
        bar["end_ms"] = BASE+(index+1)*300000
    data.pop("snapshot_sha256")
    data["snapshot_sha256"] = hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    path = tmp_path/"synthetic.json";path.write_text(json.dumps(data))
    monkeypatch.setitem(DATASETS,"yahoo-qqq-5m",path)
    store = Store(":memory:","QQQ",interval_seconds=300)
    try:
        trading = Trading(store,"yahoo-qqq-5m",interval_seconds=300)
        before = trading.paper()
        result = trading.backtest()
        assert result["config"]["interval_seconds"] == 300
        assert result["account"]["equity"] == "990"
        assert result["account"]["realized_pnl"] == "-10"
        assert result["account"]["quantity"] == 0
        assert result["summary"]["fees"] == "2" and result["summary"]["fills"] == 2
        assert result["summary"]["round_trips"] == 1
        assert result["fills"][0]["price"] == "14" and result["fills"][1]["price"] == "10"
        assert result["fills"][0]["execution_ms"] == BASE+5*300000
        assert result["fills"][1]["execution_ms"] == BASE+7*300000
        assert trading.paper() == before and store.count() == 0
        assert trading.backtest() == result
    finally:
        store.close()


def test_saved_week_authorization_cannot_be_removed_or_extended_on_restart(tmp_path):
    path = tmp_path/"pinned.sqlite3"
    end = BASE+7*86400000
    store = Store(path,"QQQ",interval_seconds=300)
    trading = Trading(store,"yahoo-qqq-5m",300,BASE,end,True)
    quote(store,trading,0,1,650)
    expected = trading.paper()
    store.close()
    reopened = Store(path,"QQQ",interval_seconds=300)
    try:
        for args in [(None,None,False),(BASE,end+86400000,True),(BASE,end,False)]:
            with pytest.raises(ValueError,match="Saved paper authorization differs"):
                Trading(reopened,"yahoo-qqq-5m",300,*args)
        restored = Trading(reopened,"yahoo-qqq-5m",300,BASE,end,True)
        assert restored.paper() == expected
    finally:
        reopened.close()


def test_late_quotes_and_corrections_cannot_cancel_current_pending_order_or_rewrite_its_inputs():
    store = Store(":memory:","QQQ",interval_seconds=300)
    trading = Trading(store,"yahoo-qqq-5m",300,BASE,BASE+7*86400000,True)
    trading.engine = StrategyEngine(StrategyConfig(fast=2,slow=3,starting_cash="1000",quantity=2,
        fee="1",interval_seconds=300),"QQQ",execution="next_quote",run_id=trading.run_id)
    try:
        previous = None
        for bucket,price in enumerate([12,12,10,8,12,13]):
            quote(store,trading,bucket,1,price)
            previous = quote(store,trading,bucket,299,price)
        trigger = quote(store,trading,6,0,14)
        before = copy.deepcopy(trading.paper())
        forming = copy.deepcopy(trading.forming)
        assert before["orders"][0]["status"] == "pending"
        quote(store,trading,5,299,999,received_ms=BASE+6*300000+40000,supersedes_id=previous["id"])
        quote(store,trading,4,200,888,received_ms=BASE+6*300000+41000)
        after = trading.paper()
        for key in ("orders","signals","fills","equity","account"):
            assert after[key] == before[key]
        assert trading.forming == forming and not trading.capture_gap
        execution = quote(store,trading,6,42,15)
        fill = trading.paper()["fills"][0]
        assert fill["event_id"] == execution["id"] > trigger["id"]
        assert fill["price"] == "15" and fill["cash_after"] == "969"
    finally:
        store.close()
