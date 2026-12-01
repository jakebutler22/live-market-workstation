"""Synthetic mark provenance and real disposable SQLite rollback regressions."""
import asyncio
import copy
from datetime import datetime, timezone
import json

from backend.ai_state import Run
from backend.config import Config
from backend.service import Service

BASE = int(datetime(2026,11,30,14,30,tzinfo=timezone.utc).timestamp()*1000)


def quote(identifier,source,price):
    return {"id":identifier,"kind":"quote","source_ms":source,"received_ms":source+1200000,
            "supersedes_id":None,"payload":{"price":price}}


def bar(identifier,start,close,received=None,finalized=True):
    return {"id":identifier,"kind":"bar","source_ms":start,
            "received_ms":start+1260000 if received is None else received,
            "payload":{"start_ms":start,"close":close,"finalized":finalized}}


def test_current_ai_mark_has_monotonic_source_and_exact_event_availability_provenance():
    run=Run("mark-test","live","BHP.AX",BASE)
    run.consume(quote(1,BASE+45000,100))
    original=copy.deepcopy(run.snapshot())
    assert run.mark_meta=={"mark_source":"Yahoo sampled quote","mark_event_id":1,
                           "mark_available_ms":BASE+1245000}
    assert run.engine._account()["mark"]=="100"
    run.consume(bar(2,BASE-60000,50))  # End precedes the newer accepted quote.
    assert run.mark_meta==original["mark_meta"]
    assert run.engine._account()["mark"]=="100"
    run.consume(bar(3,BASE+60000,110,received=BASE+119999))  # End not yet known at receipt.
    assert run.mark_meta==original["mark_meta"]
    assert run.engine._account()["mark"]=="100"
    run.consume(bar(4,BASE+60000,110))
    assert run.engine._account()["mark"]=="110"
    assert run.mark_time==BASE+120000
    assert run.mark_meta=={"mark_source":"Yahoo finalized minute aggregate · interval-end mark",
                           "mark_event_id":4,"mark_available_ms":BASE+1320000}
    run.consume(quote(5,BASE+125000,111))
    newer=copy.deepcopy(run.mark_meta)
    run.consume(bar(6,BASE+60000,999))  # A later receipt/revision cannot rewind quote source time.
    assert run.engine._account()["mark"]=="111" and run.mark_meta==newer
    run.consume(bar(7,BASE+120000,120))
    run.consume(bar(8,BASE+120000,121,received=BASE+1500000))
    assert run.engine._account()["mark"]=="121"  # Equal-source later revision is a known current mark.
    assert run.mark_meta["mark_event_id"]==8 and run.mark_meta["mark_available_ms"]==BASE+1500000
    assert run.engine.result()["fills"]==[]
    restored=Run.restore(json.loads(json.dumps(run.snapshot())))
    assert restored.snapshot()==run.snapshot()
    assert restored.mark_meta==run.mark_meta
    frozen=run.snapshot()
    run.forming["close"]=222
    run.bars[0]["close"]=333
    run.mark_meta["mark_source"]="test mutation"
    assert frozen["forming"]["close"]==111
    assert frozen["bars"][0]["close"]==100
    assert frozen["mark_meta"]["mark_source"]!="test mutation"


def test_recorded_mark_metadata_discloses_assumed_availability_and_old_checkpoints_do_not_invent_ids():
    run=Run("recorded-mark-test","recorded","BHP.AX",BASE)
    candle={"time":BASE//1000,"end_ms":BASE+60000,"open":100,"high":103,"low":99,"close":102,"volume":10}
    run.open_recorded(candle)
    assert run.engine._account()["mark"]=="100"
    assert run.mark_meta=={"mark_source":"Recorded final bar · assumed open availability",
                           "mark_event_id":f"recorded:{BASE//1000}:open","mark_available_ms":BASE}
    run.close_recorded(candle)
    assert run.engine._account()["mark"]=="102"
    assert run.mark_meta=={"mark_source":"Recorded final bar · assumed close availability",
                           "mark_event_id":f"recorded:{BASE//1000}:close","mark_available_ms":BASE+60000}
    old=run.snapshot();old.pop("mark_time");old.pop("mark_meta")
    restored=Run.restore(old)
    assert restored.mark_time==BASE+60000
    assert restored.mark_meta=={"mark_source":"Earlier checkpoint · provenance unavailable",
                                "mark_event_id":None,"mark_available_ms":None}
    restored.consume(bar(1,BASE-60000,1))
    assert restored.engine._account()["mark"]=="102"
    assert restored.mark_meta["mark_event_id"]is None
    empty=Run("old-empty","live","BHP.AX",BASE).snapshot()
    empty.pop("mark_time");empty.pop("mark_meta")
    assert Run.restore(empty).mark_meta["mark_source"]=="No observed mark"


def test_failed_ai_sql_checkpoint_restores_forming_candle_and_provenance_while_market_capture_survives(tmp_path):
    async def scenario():
        path=tmp_path/"ai-rollback-forming.sqlite3"
        service=Service(Config(symbol="BHP.AX",db_path=str(path)))
        try:
            await service.ingest("quote",{"id":"BHP.AX","time":str(BASE+1000),"price":100},BASE+1201000)
            before=copy.deepcopy(service.ai.live.snapshot())
            assert before["forming"]["close"]==100
            service.store.db.execute("CREATE TRIGGER reject_ai_checkpoint BEFORE INSERT ON ai_runs BEGIN SELECT RAISE(ABORT,'offline injected checkpoint failure'); END")
            await service.ingest("quote",{"id":"BHP.AX","time":str(BASE+2000),"price":120},BASE+1202000)
            assert service.ai.live.snapshot()==before
            assert service.ai.live.forming["close"]==100
            assert service.ai.live.mark_meta["mark_event_id"]==1
            saved=json.loads(service.store.db.execute("SELECT snapshot FROM ai_runs WHERE id=?",(service.ai.live.id,)).fetchone()[0])
            assert saved==before
            assert service.store.count()==2  # Market transaction remains durable and independent.
            assert service.ai.enabled is False and service.ai.state=="error"
            assert service.store.db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        finally:
            service.store.db.execute("DROP TRIGGER IF EXISTS reject_ai_checkpoint")
            await service.close()
        restarted=Service(Config(symbol="BHP.AX",db_path=str(path)))
        try:
            # Startup recovers the durable second observation from the old cursor
            # without recreating an AI request or rewriting the failed snapshot.
            assert restarted.ai.live.cursor==2
            assert restarted.ai.live.forming["close"]==120
            assert restarted.ai.live.mark_meta["mark_event_id"]==2
            assert restarted.ai.live.mark_meta["mark_available_ms"]==BASE+1202000
            assert restarted.ai.enabled is False
            assert restarted.store.db.execute("SELECT COUNT(*) FROM ai_decisions").fetchone()[0]==0
        finally:await restarted.close()
    asyncio.run(scenario())
