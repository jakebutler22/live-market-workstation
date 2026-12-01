"""Synthetic 4.3 gate/checkpoint checks; no models, market feed or canonical DB."""
from copy import deepcopy
from decimal import Decimal
import json

import pytest

from backend.strategy import StrategyConfig, StrategyEngine, run_backtest


def bars():
    opens = [12, 12, 10, 8, 12, 14, 11, 10]
    closes = [12, 10, 8, 12, 13, 11, 9, 9]
    return [{"time": i*60, "end_ms": (i+1)*60000, "open": opening,
             "high": max(opening, close), "low": min(opening, close),
             "close": close, "volume":100}
            for i, (opening, close) in enumerate(zip(opens, closes))]


def config():
    return StrategyConfig(fast=2, slow=3, starting_cash="1000", quantity=2, fee="1")


def deferred():
    return StrategyEngine(config(), "TEST", execution="next_quote", run_id="ai-test", defer_orders=True)


def feed(engine, count):
    for index, bar in enumerate(bars()[:count]):
        engine.close_bar(bar, event_id=index+1)


def buy_position(engine):
    feed(engine,5)
    signal=engine.result()["signals"][0]
    engine.authorize_signal(signal["id"],300000,100)
    return engine.execute_pending(14,300001,300001,101)


def reconciles(account):
    cash, value, equity, realized, unrealized = [Decimal(account[key]) for key in
        ("cash","position_value","equity","realized_pnl","unrealized_pnl")]
    assert equity == cash + value
    assert equity - 1000 == realized + unrealized
    if not account["quantity"]:
        assert unrealized == 0


def test_deferred_signal_has_no_executable_order_until_approval_and_requires_a_new_quote():
    engine=deferred();feed(engine,5)
    before=engine.result();signal=before["signals"][0]
    assert before["orders"][0]["status"]=="awaiting_decision"
    assert before["orders"][0]["reason"]=="ai_approval_required"
    assert engine.execute_pending(14,300001,300001,99) is None
    assert engine.result()["account"]==before["account"]
    order=engine.authorize_signal(signal["id"],300010,100)
    assert order["status"]=="pending" and order["submitted_ms"]==300010
    assert order["confirmation_event_id"]==100 and order["approval_event_id"]==100
    # These prices are all already consumed by the approval watermark. Even a
    # caller supplying a later receipt time cannot make them eligible execution.
    for event_id in (99,100,"100",None,"unordered"):
        assert engine.execute_pending(14,300020,300020,event_id) is None
    assert engine.execute_pending(14,300020,300009,101) is None
    assert engine.result()["account"]==before["account"]
    fill=engine.execute_pending(14,300020,300020,101)
    assert fill["cash_after"]=="971" and fill["quantity_after"]==2
    assert fill["event_id"]==101 and fill["available_ms"]==300020
    assert engine.execute_pending(14,300021,300021,102) is None
    assert len(engine.result()["fills"])==1
    reconciles(engine.result()["account"])


def test_authorization_validation_is_atomic_and_preserves_outside_range_skips():
    engine=deferred();feed(engine,5)
    signal=engine.result()["signals"][0]["id"]
    before=engine.export_state()
    for arguments,reason in [((signal,299999,100),"approval_precedes_confirmation"),
                             ((signal,300000,4),"approval_event_precedes_confirmation"),
                             ((signal,300000,None),"approval_event_cursor_required"),
                             ((signal,300000,100,0),"quantity_outside_position_limit"),
                             ((signal,300000,100,3),"quantity_outside_position_limit"),
                             ((signal,300000,100,True),"quantity_outside_position_limit")]:
        with pytest.raises(ValueError,match=reason):engine.authorize_signal(*arguments)
        assert engine.export_state()==before
    engine.authorize_signal(signal,300000,100)
    after=engine.export_state()
    with pytest.raises(ValueError,match="signal_not_awaiting_decision"):
        engine.authorize_signal(signal,300000,100)
    assert engine.export_state()==after
    outside=deferred()
    for index,bar in enumerate(bars()[:5]):outside.close_bar(bar,allow_trade=False,event_id=index+1)
    assert outside.result()["orders"][0]["status"]=="skipped"
    assert outside.result()["orders"][0]["reason"]=="outside_selected_trading_range"


def test_pause_cancels_awaiting_and_approved_work_without_erasing_fills():
    awaiting=deferred();feed(awaiting,5)
    cancelled=awaiting.cancel_pending("automation_paused")
    assert len(cancelled)==1 and cancelled[0]["status"]=="cancelled"
    assert awaiting.execute_pending(14,300001,300001,100) is None
    with pytest.raises(ValueError,match="signal_not_awaiting_decision"):
        awaiting.authorize_signal(cancelled[0]["signal_id"],300000,99)
    pending=deferred();feed(pending,5)
    pending.authorize_signal(pending.signals[0]["id"],300000,100)
    before=pending.result()["account"]
    pending.cancel_pending("automation_paused")
    assert pending.execute_pending(14,300001,300001,101) is None
    assert pending.result()["account"]==before
    filled=deferred();buy_position(filled)
    for index,bar in enumerate(bars()[5:7],start=6):filled.close_bar(bar,event_id=index)
    old_fills=deepcopy(filled.result()["fills"])
    filled.cancel_pending("automation_paused")
    assert filled.result()["fills"]==old_fills
    assert filled.result()["account"]["quantity"]==2
    assert filled.result()["orders"][0]["status"]=="filled"
    assert filled.result()["orders"][1]["status"]=="cancelled"


def test_partial_sale_allocates_entry_fee_basis_once_and_round_trip_waits_for_flat():
    engine=deferred();buy_position(engine)
    for index,bar in enumerate(bars()[5:7],start=6):engine.close_bar(bar,event_id=index)
    sell=engine.result()["signals"][-1]
    engine.authorize_signal(sell["id"],420000,200,quantity=1)
    fill=engine.execute_pending(10,420001,420001,201)
    account=engine.result()["account"]
    # Original basis is 2*14 + 1 fee = 29. One share gets 14.5 basis;
    # proceeds 10 - 1 fee = 9, realized -5.5; remaining basis 14.5.
    assert fill["quantity"]==1
    assert {key:account[key] for key in ("cash","quantity","cost_basis","realized_pnl","unrealized_pnl","equity","fees")} == {
        "cash":"980","quantity":1,"cost_basis":"14.5","realized_pnl":"-5.5",
        "unrealized_pnl":"-4.5","equity":"990","fees":"2"}
    assert Decimal(account["cost_basis"])/account["quantity"]==Decimal("14.5")
    assert engine.result()["summary"]["round_trips"]==0
    reconciles(account)
    engine.close_bar(bars()[7],event_id=8)
    for index,close in enumerate((12,14,8),start=8):
        engine.close_bar({"time":index*60,"open":close,"close":close},event_id=index+1)
        if engine.signals[-1]["direction"]=="UP":
            with pytest.raises(ValueError,match="already_long_no_pyramiding"):
                engine.authorize_signal(engine.signals[-1]["id"],(index+1)*60000,250)
    final_sell=engine.signals[-1]
    assert final_sell["direction"]=="DOWN"
    engine.authorize_signal(final_sell["id"],660000,300)
    engine.execute_pending(12,660001,660001,301)
    account=engine.result()["account"]
    assert account["cash"]==account["equity"]=="991"
    assert account["quantity"]==0 and account["cost_basis"]=="0"
    assert account["realized_pnl"]=="-9" and account["fees"]=="3"
    assert engine.result()["summary"]["round_trips"]==1
    reconciles(account)


def test_json_checkpoint_restores_equality_memory_pending_reference_and_future_fills_exactly():
    engine=deferred();feed(engine,4)
    warmup=json.loads(json.dumps(engine.export_state()))
    restored=StrategyEngine.from_state(warmup)
    assert restored.defer_orders is True and restored.export_state()==warmup
    # Bar 4 is equality: the prior nonzero BELOW relationship must survive.
    for target in (engine,restored):target.close_bar(bars()[4],event_id=5)
    assert restored.result()==engine.result()
    assert restored.signals[0]["direction"]=="UP"
    for target in (engine,restored):target.authorize_signal(target.signals[0]["id"],300010,100)
    checkpoint=json.loads(json.dumps(restored.export_state()))
    restarted=StrategyEngine.from_state(checkpoint)
    assert restarted.export_state()==checkpoint
    for target in (engine,restarted):
        target.execute_pending(14,300020,300020,101)
        for index,bar in enumerate(bars()[5:7],start=6):target.close_bar(bar,event_id=index)
        target.authorize_signal(target.signals[-1]["id"],420010,200)
        target.execute_pending(10,420020,420020,201)
        target.close_bar(bars()[7],event_id=8)
    assert restarted.export_state()==engine.export_state()
    # Correct re-binding is observable: filling mutates the order in orders[],
    # not a detached private copy restored from JSON.
    assert all(order["status"]=="filled" for order in restarted.orders)
    assert restarted.result()["account"]["equity"]=="990"
    assert restarted.result()["summary"]["round_trips"]==1


def test_checkpoint_rejects_corrupted_derived_state_and_preserves_automatic_4_2_economics():
    engine=StrategyEngine(config())
    for bar in bars():engine.open_bar(bar);engine.close_bar(bar)
    snapshot=json.loads(json.dumps(engine.export_state()))
    restored=StrategyEngine.from_state(snapshot)
    assert restored.defer_orders is False
    assert restored.export_state()==snapshot
    result=run_backtest(bars(),config())
    assert result["account"]["equity"]=="990" and result["account"]["realized_pnl"]=="-10"
    assert result["summary"]["round_trips"]==1 and result["summary"]["fills"]==2
    for mutation in ("cash","pending","schema"):
        corrupted=deepcopy(snapshot)
        if mutation=="cash":corrupted["private"]["cash"]="999999"
        elif mutation=="pending":corrupted["private"]["pending_order_id"]="not-an-order"
        else:corrupted["schema_version"]=99
        with pytest.raises(ValueError):StrategyEngine.from_state(corrupted)
