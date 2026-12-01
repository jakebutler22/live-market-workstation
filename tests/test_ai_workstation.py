"""Offline TEST MOCK provider evidence, never proof of a live AI/audio service."""
import asyncio
import base64
import copy
import hashlib
import json
import sqlite3
import struct
import zlib
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from backend.ai import AIWorkstation
from backend.ai_provider import ProviderError
from backend.ai_state import Run
from backend.config import Config
from backend.service import Service
from backend.strategy import StrategyConfig, StrategyEngine


class Clock:
    def __init__(self):self.value=1_000_000
    def __call__(self):return self.value
    def advance(self,ms):self.value+=ms


class MockProvider:
    """Explicit offline fixture: every invocation captures the actual input."""
    mode="mock"
    def __init__(self, action="BUY", mutate=None, error=None, blocked=False):
        self.action,self.mutate,self.error=action,mutate,error
        self.calls=[];self.entered=asyncio.Event();self.release=asyncio.Event()
        if not blocked:self.release.set()
    def status(self):
        return {"available":True,"provider":"TEST MOCK","text_model":"mock-decision-v1",
                "live_model":"mock-audio-v1","mode":"mock","message":"Offline fixture; no provider traffic"}
    async def generate(self,context,**kwargs):
        self.calls.append({"context":copy.deepcopy(context),**copy.deepcopy(kwargs)})
        self.entered.set();await self.release.wait()
        if self.error:raise self.error
        proposal={"action":self.action,"confidence":.7,"rationale":"Labeled offline strategy test.",
                  "signal_alignment":"ALIGNED","risk_flags":[],"symbol":context["symbol"],
                  "context_id":context["context_id"]}
        if self.mutate:proposal=self.mutate(proposal)
        text=json.dumps(proposal) if kwargs.get("purpose")=="decision" else "Offline response grounded in the supplied test snapshot."
        if isinstance(proposal,str):text=proposal
        return {"text":text,"provider":"TEST MOCK","model":"mock-decision-v1",
                "request_id":f"mock-request-{len(self.calls)}","usage":{"input_tokens":10,"output_tokens":10}}


def worked_bars():
    opens=[12,12,10,8,12,14,11,10];closes=[12,10,8,12,13,11,9,9]
    return [{"time":i*60,"end_ms":(i+1)*60000,"open":o,"high":max(o,c),"low":min(o,c),"close":c,"volume":100}
            for i,(o,c)in enumerate(zip(opens,closes))]


@asynccontextmanager
async def workstation(provider=None,cash="1000",count=5):
    clock=Clock();service=Service(Config(symbol="BHP.AX",db_path=":memory:"))
    ai=AIWorkstation(service,provider=provider or MockProvider(),clock=clock)
    if hasattr(service,"ai"):service.ai=ai
    run=Run("mock-recorded-run","recorded","BHP.AX",clock())
    run.engine=StrategyEngine(StrategyConfig(fast=2,slow=3,starting_cash=cash,quantity=2,fee="1"),
        "BHP.AX",execution="next_open",run_id=run.id,defer_orders=True)
    ai.run=run;ai.enabled=True;ai.generation=1;ai.state="watching"
    for bar in worked_bars()[:count]:
        run.open_recorded(bar);run.close_recorded(bar)
    with ai.db:ai._save_run(run)
    try:yield ai,service,clock
    finally:
        ai.db.execute("DROP TRIGGER IF EXISTS reject_ai_save")
        await ai.close();service.store.close()


def checked(ai):return ai.decisions()[0]


def advance_bar(ai,bar):
    with ai.transaction():
        fill=ai.run.open_recorded(bar)
        if fill:ai._attach_fill(fill)
        ai._reconcile_orders()
        signal=ai.run.close_recorded(bar)
    return signal,fill


def test_aligned_buy_sell_orders_fill_only_at_later_opens_and_reconcile_known_account():
    async def scenario():
        provider=MockProvider()
        async with workstation(provider)as(ai,service,clock):
            await ai.evaluate();buy=checked(ai)
            assert buy["provider_mode"]=="mock" and buy["provider"]=="TEST MOCK"
            assert buy["validation"]["status"]=="APPROVED" and buy["final_action"]=="BUY_PENDING"
            assert ai.run.engine.result()["fills"]==[]
            assert ai.run.engine.result()["account"]["cash"]=="1000"
            _,fill=advance_bar(ai,worked_bars()[5])
            assert fill["price"]=="14" and fill["cash_after"]=="971"
            buy=checked(ai)
            assert buy["final_action"]=="BUY" and buy["fill_id"]==fill["id"]
            assert buy["account_after"]["quantity"]==2
            advance_bar(ai,worked_bars()[6]);provider.action="SELL"
            await ai.evaluate();sell=checked(ai)
            assert sell["validation"]["status"]=="APPROVED" and sell["final_action"]=="SELL_PENDING"
            _,fill=advance_bar(ai,worked_bars()[7])
            account=ai.run.engine.result()["account"]
            assert fill["price"]=="10" and fill["cash_after"]=="990"
            assert account["equity"]=="990" and account["realized_pnl"]=="-10"
            assert account["unrealized_pnl"]=="0" and account["fees"]=="2" and account["quantity"]==0
            assert checked(ai)["final_action"]=="SELL"
            assert len(provider.calls)==2
            assert all(call["purpose"]=="decision" and call["schema"]["additionalProperties"]is False for call in provider.calls)
            assert service.trading.paper()["account"]["cash"]=="10000"  # Separate baseline paper.
    asyncio.run(scenario())


def test_hold_and_conflicting_or_risk_flagged_proposals_do_not_execute():
    async def scenario():
        cases=[(MockProvider("HOLD"),"HELD","HOLD"),
               (MockProvider("SELL"),"SKIPPED","SKIPPED"),
               (MockProvider(mutate=lambda p:{**p,"risk_flags":["UNCERTAINTY"]}),"SKIPPED","SKIPPED")]
        for provider,status,final in cases:
            async with workstation(provider)as(ai,_,__):
                before=ai.run.engine.result()["account"]
                await ai.evaluate()
                assert checked(ai)["validation"]["status"]==status
                assert checked(ai)["final_action"]==final
                assert ai.run.engine.result()["account"]==before
                assert ai.run.engine.execute_pending(14,300000,300000,"later-open")is None
                assert ai.run.engine.result()["fills"]==[]
    asyncio.run(scenario())


@pytest.mark.parametrize("mutation",[
    lambda p:'{"action":',
    lambda p:{k:v for k,v in p.items()if k!="rationale"},
    lambda p:{**p,"extra_order_quantity":100000},
    lambda p:{**p,"confidence":float("nan")},
    lambda p:{**p,"confidence":1.1},
    lambda p:{**p,"action":"LEVERAGED_BUY"},
    lambda p:{**p,"symbol":"OTHER"},
    lambda p:{**p,"context_id":"unrelated-context"},
])
def test_untrusted_model_schema_instrument_and_context_are_rejected(mutation):
    async def scenario():
        async with workstation(MockProvider(mutate=mutation))as(ai,_,__):
            before=ai.run.engine.result()["account"]
            await ai.evaluate()
            assert checked(ai)["validation"]["status"]=="REJECTED"
            assert checked(ai)["final_action"]=="SKIPPED"
            assert ai.run.engine.result()["account"]==before
            assert ai.run.engine.result()["fills"]==[]
    asyncio.run(scenario())


@pytest.mark.parametrize("code",["timeout","rate_limited","provider_unavailable"])
def test_provider_failure_is_recorded_without_replacement_decision_or_account_change(code):
    async def scenario():
        async with workstation(MockProvider(error=ProviderError(code)))as(ai,_,__):
            before=ai.run.engine.result()["account"]
            await ai.evaluate();record=checked(ai)
            assert record["validation"]["status"]=="SKIPPED" and record["proposed"]is None
            assert record["final_action"]=="SKIPPED"
            assert ai.run.engine.result()["account"]==before
            assert len(ai.provider.calls)==1
    asyncio.run(scenario())


@pytest.mark.parametrize("change",["ttl","new_completed_bar","account_version","pause"])
def test_pending_model_response_is_rechecked_against_time_market_account_and_pause(change):
    async def scenario():
        provider=MockProvider(blocked=True)
        async with workstation(provider)as(ai,service,clock):
            pending=asyncio.create_task(ai.evaluate())
            await asyncio.wait_for(provider.entered.wait(),1)
            if change=="ttl":clock.advance(30001)
            elif change=="new_completed_bar":advance_bar(ai,worked_bars()[5])
            elif change=="account_version":ai.run.version+=1
            else:await ai.control(False)
            provider.release.set();await asyncio.wait_for(pending,1)
            record=checked(ai)
            assert record["validation"]["status"]=="SKIPPED"
            reason=record["validation"]["reason"].lower()
            assert {"ttl":"validity","new_completed_bar":"superseded","account_version":"account changed","pause":"paused"}[change]in reason
            assert ai.run.engine.result()["account"]["quantity"]==0
            assert ai.run.engine.result()["fills"]==[]
            assert all(order["status"]!="pending"for order in ai.run.engine.orders)
    asyncio.run(scenario())


def test_duplicate_requests_share_one_reserved_decision_and_one_provider_call():
    async def scenario():
        provider=MockProvider(blocked=True)
        async with workstation(provider)as(ai,_,__):
            first=asyncio.create_task(ai.evaluate());await asyncio.wait_for(provider.entered.wait(),1)
            await asyncio.wait_for(ai.evaluate(),1)
            assert len(provider.calls)==1 and len(ai.decisions())==1
            provider.release.set();await asyncio.wait_for(first,1)
            await ai.evaluate()
            assert len(provider.calls)==1 and len(ai.decisions())==1
            assert len(ai.run.engine.orders)==1 and ai.run.engine.orders[0]["status"]=="pending"
    asyncio.run(scenario())


def test_third_budgeted_decision_can_approve_but_a_fourth_never_calls_provider():
    async def scenario():
        provider=MockProvider()
        async with workstation(provider)as(ai,_,__):
            await ai.evaluate()
            advance_bar(ai,worked_bars()[5]);advance_bar(ai,worked_bars()[6])
            provider.action="SELL";await ai.evaluate();advance_bar(ai,worked_bars()[7])
            advance_bar(ai,{"time":480,"end_ms":540000,"open":9,"close":12})
            provider.action="BUY";await ai.evaluate()
            assert ai.calls==3 and len(provider.calls)==3
            assert checked(ai)["validation"]["status"]=="APPROVED"
            assert checked(ai)["final_action"]=="BUY_PENDING"
            # Compact last-decision grounding must not recursively embed old
            # contexts as each successive model request is persisted.
            context=provider.calls[-1]["context"]
            assert "context" not in context["last_decision"]
            assert len(json.dumps(context).encode())<65536
            advance_bar(ai,{"time":540,"end_ms":600000,"open":15,"close":14})
            advance_bar(ai,{"time":600,"end_ms":660000,"open":14,"close":8})
            provider.action="SELL";await ai.evaluate()
            assert len(provider.calls)==3
            assert checked(ai)["validation"]["status"]=="SKIPPED"
            assert "limit"in checked(ai)["validation"]["reason"].lower()
    asyncio.run(scenario())


def test_price_jump_at_fill_rejects_affordability_and_updates_the_decision_trace():
    async def scenario():
        async with workstation(cash="27")as(ai,_,__):
            await ai.evaluate()
            assert checked(ai)["final_action"]=="BUY_PENDING"  # 13*2+1 is affordable.
            _,fill=advance_bar(ai,worked_bars()[5])  # 14*2+1 is not affordable.
            assert fill is None
            assert checked(ai)["final_action"]=="SKIPPED"
            assert "insufficient_cash"in checked(ai)["validation"]["reason"]
            account=ai.run.engine.result()["account"]
            assert account["cash"]==account["equity"]=="27"
            assert account["quantity"]==0 and account["fees"]=="0"
    asyncio.run(scenario())


def test_live_freshness_checks_source_age_receipt_age_feed_and_signal_confirmation():
    async def scenario():
        for condition in ("healthy_delayed","old_source","old_receipt","unavailable","old_signal"):
            async with workstation()as(ai,service,clock):
                # Labeled synthetic live-mode metadata exercises server checks;
                # this is not a real Yahoo observation/provider call.
                clock.value=1_500_000;ai.run.mode="live";ai.run.cursor=10
                ai.run.source_ms=300000;ai.run.received_ms=clock()-1000
                ai.run.engine.signals[-1]["confirmation_ms"]=clock()-1000
                service.state="receiving"
                if condition=="old_source":ai.run.source_ms-=31000
                elif condition=="old_receipt":ai.run.received_ms=clock()-45001
                elif condition=="unavailable":service.state="unavailable"
                elif condition=="old_signal":ai.run.engine.signals[-1]["confirmation_ms"]=clock()-30001
                await ai.evaluate()
                if condition=="healthy_delayed":
                    assert checked(ai)["validation"]["status"]=="APPROVED"
                    assert len(ai.provider.calls)==1
                else:
                    assert checked(ai)["validation"]["status"]=="SKIPPED"
                    assert ai.provider.calls==[]
    asyncio.run(scenario())


def test_disabled_insufficient_cash_missing_history_and_provisional_conditions_skip_before_provider():
    async def scenario():
        for condition in ("disabled","insufficient_cash","no_signal","provisional"):
            async with workstation(cash="26" if condition=="insufficient_cash" else "1000",count=2 if condition=="no_signal" else 5)as(ai,_,__):
                if condition=="disabled":ai.enabled=False
                elif condition=="provisional":ai.run.engine.points[-1]["confirmed"]=False
                before=ai.run.engine.result()["account"]
                await ai.evaluate();record=checked(ai)
                assert record["validation"]["status"]=="SKIPPED"
                assert ai.provider.calls==[] and ai.run.engine.result()["account"]==before
                assert ai.run.engine.result()["fills"]==[]
    asyncio.run(scenario())


def test_sql_failure_restores_memory_and_rolls_back_order_and_audit_writes():
    async def scenario():
        async with workstation()as(ai,_,__):
            before=copy.deepcopy(ai.run.snapshot())
            count=ai.db.execute("SELECT COUNT(*) FROM ai_events").fetchone()[0]
            ai.db.execute("CREATE TRIGGER reject_ai_save BEFORE INSERT ON ai_runs BEGIN SELECT RAISE(ABORT,'test injected save failure'); END")
            with pytest.raises(sqlite3.IntegrityError):
                with ai.transaction():
                    ai.run.engine.authorize_signal(ai.run.engine.signals[-1]["id"],300000,"approval-cursor")
                    ai._event("test_only",{"note":"This audit insertion must also roll back"})
            assert ai.run.snapshot()==before
            saved=json.loads(ai.db.execute("SELECT snapshot FROM ai_runs WHERE id=?",(ai.run.id,)).fetchone()[0])
            assert saved==before
            assert ai.db.execute("SELECT COUNT(*) FROM ai_events").fetchone()[0]==count
            assert ai.enabled is False and ai.state=="error"
            assert ai.run.engine.result()["account"]["cash"]=="1000"
    asyncio.run(scenario())


def png_capture():
    """Valid generated TEST image; never presented as a rendered chart/live proof."""
    width,height=160,120
    rows=[]
    for y in range(height):rows.append(b"\0"+b"".join(bytes((x%256,y%256,(x+y)%256))for x in range(width)))
    def chunk(kind,data):return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(rows)))+chunk(b"IEND",b"")


def test_grounded_chat_is_read_only_bounded_and_vision_receives_and_persists_exact_image_bytes():
    async def scenario():
        provider=MockProvider()
        async with workstation(provider)as(ai,service,clock):
            before=ai.run.engine.export_state();market_count=service.store.count()
            for i in range(22):
                clock.advance(61000)
                await ai.chat(f"TEST question {i}: what is simulated cash?",view_mode="recorded")
            assert ai.run.engine.export_state()==before and service.store.count()==market_count
            assert ai.db.execute("SELECT COUNT(*) FROM ai_chat").fetchone()[0]==40
            assert max(len(call["messages"])for call in provider.calls)==11
            context=provider.calls[-1]["context"]
            assert context["account"]["cash"]=="1000" and context["symbol"]=="BHP.AX"
            assert len(context["recent_completed_candles"])<=30 and len(context["recent_fills"])<=5
            assert len(json.dumps(context).encode())<65536
            image=png_capture();encoded="data:image/png;base64,"+base64.b64encode(image).decode()
            await ai.vision(encoded,view_mode="recorded",captured_ms=clock())
            call=provider.calls[-1]
            assert call["purpose"]=="vision" and call["image"]["mime_type"]=="image/png"
            assert base64.b64decode(call["image"]["data"])==image
            row=ai.db.execute("SELECT payload,image FROM ai_analyses").fetchone();record=json.loads(row["payload"])
            assert bytes(row["image"])==image and record["image_sha256"]==hashlib.sha256(image).hexdigest()
            assert record["width"]==160 and record["height"]==120
            assert ai.run.engine.export_state()==before and service.store.count()==market_count
            await ai.clear_chat();assert ai.db.execute("SELECT COUNT(*) FROM ai_chat").fetchone()[0]==0
    asyncio.run(scenario())


RESTART_BASE = int(datetime(2026,11,30,14,30,tzinfo=timezone.utc).timestamp()*1000)


def file_service(path,provider,clock):
    service=Service(Config(symbol="BHP.AX",db_path=str(path)),ai_provider=provider)
    service.ai.clock=clock
    service.state="receiving"
    return service


async def captured_quote(service,clock,minute,second,price):
    """Synthetic accepted observation through actual Service/Store/AI adapters."""
    source=RESTART_BASE+minute*60000+second*1000
    clock.value=source+1200000
    return await service.ingest("quote",{"id":"BHP.AX","time":str(source),"price":price},clock())


async def prepare_live_pending(service,clock):
    run=service.ai.live
    run.engine=StrategyEngine(StrategyConfig(fast=2,slow=3,starting_cash="1000",quantity=2,fee="1"),
                             "BHP.AX",execution="next_quote",run_id=run.id,defer_orders=True)
    with service.store.db:service.ai._save_run(run)
    # Initial captured minute is excluded. The next five eligible closes are
    # 12,10,8,12,13: below -> equal -> confirmed UP when minute 6 arrives.
    for minute,price in enumerate((12,12,10,8,12,13)):
        await captured_quote(service,clock,minute,1,price)
        await captured_quote(service,clock,minute,59,price)
    await service.ai.control(True,mode="live")
    event,_=await captured_quote(service,clock,6,1,14)
    assert service.ai.task is not None
    await asyncio.wait_for(service.ai.task,1)
    assert checked(service.ai)["final_action"]=="BUY_PENDING"
    assert service.ai.run.engine.result()["fills"]==[]
    return event


def test_sqlite_live_ai_restart_preserves_filled_decision_ledger_chart_and_account_without_recalling_model(tmp_path):
    async def scenario():
        path=tmp_path/"ai-live-restart.sqlite3"
        clock=Clock();clock.value=RESTART_BASE+1200000
        provider=MockProvider();service=None
        with patch("backend.service.now_ms",clock):
            try:
                service=file_service(path,provider,clock)
                await prepare_live_pending(service,clock)
                event,_=await captured_quote(service,clock,6,2,15)
                before=service.ai.status()
                assert before["decisions"][0]["final_action"]=="BUY"
                assert before["account"]["account"]["cash"]=="969"
                assert before["account"]["account"]["quantity"]==2
                assert before["account"]["fills"][0]["event_id"]==event["id"]
                assert len(provider.calls)==1
                counts={table:service.store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                        for table in ("events","ai_decisions","ai_events")}
                baseline=service.trading.paper()
                await service.close();service=None

                restarted_provider=MockProvider()
                service=file_service(path,restarted_provider,clock)
                after=service.ai.status()
                assert after["bot"]["enabled"]is False and after["bot"]["state"]=="stopped"
                for key in ("account","chart","decisions"):
                    assert after[key]==before[key],key
                assert service.trading.paper()==baseline
                assert service.store.db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
                for table,count in counts.items():
                    assert service.store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]==count
                assert restarted_provider.calls==[]
                # Deliver already-saved observations again, including the fill
                # event: the coordinator cursor makes them no-ops.
                for saved in service.store.events():service.ai.on_market(saved)
                assert service.ai.status()["account"]==before["account"]
                assert service.ai.status()["chart"]==before["chart"]
                assert restarted_provider.calls==[]
                # Even explicit enable/evaluate cannot issue a second decision
                # for the old, already-reserved signal after process restart.
                await service.ai.control(True,mode="live")
                await service.ai.evaluate()
                assert restarted_provider.calls==[]
                assert len(service.ai.decisions())==1
                assert len(service.ai.run.engine.result()["fills"])==1
            finally:
                if service is not None:await service.close()
    asyncio.run(scenario())


@pytest.mark.parametrize("graceful_shutdown",[True,False],ids=["normal-close","checkpointed-process-interruption"])
def test_sqlite_restart_cancels_unfilled_ai_work_and_disabled_next_quote_cannot_fill_it(tmp_path,graceful_shutdown):
    async def scenario():
        path=tmp_path/"ai-pending-restart.sqlite3"
        clock=Clock();clock.value=RESTART_BASE+1200000
        provider=MockProvider();service=None
        with patch("backend.service.now_ms",clock):
            try:
                service=file_service(path,provider,clock)
                await prepare_live_pending(service,clock)
                before=service.ai.status()["account"]["account"]
                decision=checked(service.ai)
                assert decision["validation"]["status"]=="APPROVED"
                assert service.ai.run.engine.orders[0]["status"]=="pending"
                if graceful_shutdown:
                    await service.close()
                else:
                    # No provider/capture tasks are running; close only SQLite
                    # to model a process interruption after its committed
                    # approval checkpoint, before normal AI shutdown cleanup.
                    service.store.close()
                service=None

                restarted_provider=MockProvider()
                service=file_service(path,restarted_provider,clock)
                restored=service.ai.status()
                assert restored["bot"]["enabled"]is False
                assert restored["account"]["account"]==before
                assert restored["account"]["orders"][0]["status"]=="cancelled"
                assert restored["decisions"][0]["id"]==decision["id"]
                assert restored["decisions"][0]["final_action"]=="SKIPPED"
                assert "restart"in restored["decisions"][0]["validation"]["reason"].lower()
                assert restarted_provider.calls==[]
                await captured_quote(service,clock,6,2,15)
                account=service.ai.run.engine.result()["account"]
                assert account["cash"]=="1000" and account["quantity"]==0 and account["fees"]=="0"
                assert service.ai.run.engine.result()["fills"]==[]
                assert restarted_provider.calls==[]
                assert service.store.db.execute("SELECT COUNT(*) FROM ai_decisions").fetchone()[0]==1
                assert service.store.db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
            finally:
                if service is not None:await service.close()
    asyncio.run(scenario())


@pytest.mark.parametrize("interruption",["unavailable","paused","missing_minutes"])
def test_live_ai_gap_invalidates_approval_before_a_recovery_quote_can_execute(tmp_path,interruption):
    async def scenario():
        path=tmp_path/"ai-gap.sqlite3";clock=Clock();clock.value=RESTART_BASE+1200000
        service=None
        with patch("backend.service.now_ms",clock):
            try:
                service=file_service(path,MockProvider(),clock)
                await prepare_live_pending(service,clock)
                ai=service.ai;before=ai.run.engine.result()["account"]
                assert checked(ai)["final_action"]=="BUY_PENDING"
                if interruption!="missing_minutes":
                    await service.ingest("feed",{"state":interruption,"detail":"Induced offline test interruption"},clock())
                    assert ai.run.engine.orders[-1]["status"]=="cancelled"
                    assert checked(ai)["final_action"]=="SKIPPED"
                    minute,second=6,2
                else:
                    minute,second=9,1
                await captured_quote(service,clock,minute,second,15)
                assert ai.run.engine.result()["fills"]==[]
                assert ai.run.engine.result()["account"]["cash"]==before["cash"]
                assert ai.run.engine.result()["account"]["quantity"]==0
                assert ai.run.engine.orders[-1]["status"]=="cancelled"
                assert checked(ai)["final_action"]=="SKIPPED"
                assert ai.run.forming["gap"]is True
                # A later quote in the recovery interval remains non-executable.
                await captured_quote(service,clock,minute,second+1,16)
                assert ai.run.engine.result()["fills"]==[]
                assert len(ai.provider.calls)==1
            finally:
                if service is not None:await service.close()
    asyncio.run(scenario())
