"""Application-owned, checked simulated decisions and read-only assistant context."""
import asyncio
import base64
import copy
import json
import time
import uuid
from contextlib import contextmanager
from decimal import Decimal
from pydantic import ValidationError
from .ai_provider import GeminiProvider, ProviderError
from .ai_state import Run, Proposal, chart_image, fingerprint
from .config import instrument_metadata


def now_ms():
    return time.time_ns() // 1_000_000


SCHEMA = """
CREATE TABLE IF NOT EXISTS ai_runs(id TEXT PRIMARY KEY, mode TEXT NOT NULL, snapshot TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ai_decisions(id TEXT PRIMARY KEY, run_id TEXT NOT NULL, context_key TEXT NOT NULL,
  created_ms INTEGER NOT NULL, payload TEXT NOT NULL, UNIQUE(run_id,context_key));
CREATE TABLE IF NOT EXISTS ai_events(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL,
  kind TEXT NOT NULL, created_ms INTEGER NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ai_chat(id INTEGER PRIMARY KEY AUTOINCREMENT, created_ms INTEGER NOT NULL,
  role TEXT NOT NULL, content TEXT NOT NULL, context_id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ai_analyses(id TEXT PRIMARY KEY, created_ms INTEGER NOT NULL,
  payload TEXT NOT NULL, image BLOB NOT NULL);
"""


class PaperOnlyProvider:
    async def generate(self, *args, **kwargs):
        raise ProviderError("paper_only")

    def status(self):
        return {"available": False, "provider": "Disabled for unattended paper trading",
                "message": "The scheduled QQQ run uses the deterministic SMA strategy; model calls are disabled.",
                "text_model": None, "live_model": None, "mode": "disabled"}


class AIWorkstation:
    def __init__(self, service, provider=None, clock=now_ms):
        self.service, self.db, self.clock = service, service.store.db, clock
        self.provider = provider or (PaperOnlyProvider() if getattr(service.config, "paper_only", False) else GeminiProvider())
        self.db.executescript(SCHEMA)
        self.enabled, self.generation, self.calls = False, 0, 0
        self.state, self.error = "stopped", None
        self.task = None
        self.recording_task = None
        self.recorded_data = None
        self.call_times = []
        self.created_ms = self.clock()
        identifier = f"ai-live:{service.config.symbol}:v1"
        row = self.db.execute("SELECT snapshot FROM ai_runs WHERE id=?", (identifier,)).fetchone()
        if row:
            self.live = Run.restore(json.loads(row[0]))
            self.live.engine.cancel_pending("restart_requires_explicit_enable")
            # Recover observations captured after the most recent AI checkpoint without old model calls.
            for event in service.store.events():
                self.live.consume(event, warmup=True)
        else:
            self.live = Run(identifier,"live",service.config.symbol,self.created_ms, service.config.interval_seconds)
            for event in service.store.events():
                self.live.consume(event,warmup=True)
            self.live.engine.cancel_pending("recorded_warmup_only")
        self.run = self.live
        with self.db:
            self._save_run(self.live)
            # No pending request/order survives a process restart as executable.
            for row in self.db.execute("SELECT id,payload FROM ai_decisions").fetchall():
                record = json.loads(row["payload"])
                if record.get("final_action") in ("EVALUATING","BUY_PENDING","SELL_PENDING"):
                    record.update(final_action="SKIPPED",validation={"status":"SKIPPED","reason":"Process restarted; explicit enable required"})
                    self._write_decision(record)
            self._restore_presentation_recording()

    def _save_run(self, run):
        snapshot = run.snapshot()
        if run.mode == "recorded" and self.recorded_data:
            snapshot["recording_sha256"] = self.recorded_data["snapshot_sha256"]
        self.db.execute("INSERT OR REPLACE INTO ai_runs VALUES(?,?,?)",(run.id,run.mode,json.dumps(snapshot,allow_nan=False)))

    def _restore_presentation_recording(self):
        """Restore a verified presentation checkpoint for viewing, never execution."""
        if not self._presentation_symbol():
            return
        recording = self.service.trading.recording()
        rows = self.db.execute("""SELECT snapshot FROM ai_runs WHERE mode='recorded'
            ORDER BY json_extract(snapshot,'$.created_ms') DESC,rowid DESC""").fetchall()
        fields = ("source_event_id", "time", "end_ms", "open", "high", "low", "close", "volume")
        for row in rows:
            saved = json.loads(row[0])
            position = saved.get("position", 0)
            if saved.get("symbol") != recording["symbol"] or not 0 < position <= len(recording["bars"]):
                continue
            if saved.get("recording_sha256", recording["snapshot_sha256"]) != recording["snapshot_sha256"]:
                continue
            # Older checkpoints predate an explicit snapshot hash. Verify every
            # retained bar against its exact position in the selected snapshot.
            expected = recording["bars"][max(0, position-600):position]
            captured = saved.get("bars", [])
            if len(captured) != len(expected) or any(
                    any(left.get(key) != right.get(key) for key in fields)
                    for left, right in zip(captured, expected)):
                continue
            restored = Run.restore(saved)
            restored.engine.cancel_pending("restart_requires_explicit_enable")
            self.recorded_data, self.run, self.state = recording, restored, "paused"
            self.calls = self.db.execute("""SELECT COUNT(*) FROM ai_decisions WHERE run_id=?
                AND json_extract(payload,'$.provider_called')=1""", (restored.id,)).fetchone()[0]
            self._save_run(restored)
            self._event("restored", {"recording_sha256": recording["snapshot_sha256"],
                                     "position": restored.position, "automation_enabled": False})
            return

    def _event(self, kind, payload, run_id=None):
        self.db.execute("INSERT INTO ai_events(run_id,kind,created_ms,payload) VALUES(?,?,?,?)",
                        (run_id or self.run.id,kind,self.clock(),json.dumps(payload,allow_nan=False)))

    @contextmanager
    def transaction(self):
        before = self.run.snapshot()
        try:
            with self.db:
                yield
                self._save_run(self.run)
        except Exception:
            restored = Run.restore(before)
            if self.run.mode == "live":
                self.live = restored
            self.run = restored
            self.enabled = False
            self.error = "SQLite update failed; no partial AI account change was saved"
            self.state = "error"
            raise

    def _write_decision(self, value):
        self.db.execute("UPDATE ai_decisions SET payload=? WHERE id=?",(json.dumps(value,allow_nan=False),value["id"]))

    def decisions(self, run_id=None):
        clauses, values = [], []
        if run_id is not None:
            clauses.append("run_id=?")
            values.append(run_id)
        symbol = self._presentation_symbol()
        if symbol:
            clauses.append("json_extract(payload,'$.context.symbol')=?")
            values.append(symbol)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        rows = self.db.execute("SELECT payload FROM ai_decisions"+where+" ORDER BY created_ms DESC,rowid DESC LIMIT 30", values).fetchall()
        return [json.loads(row[0]) for row in rows]

    def _presentation_symbol(self):
        # Preserve the submitted legacy workspace, while a configured single-
        # instrument presentation hides archived foreign records without deleting them.
        return self.service.config.symbol if getattr(self.service.config,"recorded_dataset_id","yahoo-4-1") != "yahoo-4-1" else None

    def _chat_rows(self, limit=40):
        symbol = self._presentation_symbol()
        where = ""
        values = []
        if symbol:
            where = """ WHERE EXISTS (SELECT 1 FROM ai_events e WHERE e.kind='chat_completed'
                AND json_extract(e.payload,'$.context.context_id')=c.context_id
                AND json_extract(e.payload,'$.context.symbol')=?)"""
            values.append(symbol)
        values.append(limit)
        return self.db.execute("SELECT c.role,c.content,c.context_id,c.created_ms FROM ai_chat c"+where+
                               " ORDER BY c.id DESC LIMIT ?", values).fetchall()

    def _vision_row(self):
        symbol = self._presentation_symbol()
        where = " WHERE json_extract(payload,'$.symbol')=?" if symbol else ""
        return self.db.execute("SELECT payload FROM ai_analyses"+where+" ORDER BY created_ms DESC,rowid DESC LIMIT 1",
                               (symbol,) if symbol else ()).fetchone()

    def _account(self, run=None):
        run = run or self.run
        result = run.engine.result()
        result["account"]["currency"] = instrument_metadata(run.symbol)["currency"]
        result["account"]["quantity_unit"] = "BTC" if run.symbol == "BTC-USD" else "shares"
        buys = [fill for fill in result["fills"] if fill["side"] == "BUY"]
        result["account"]["average_entry_price"] = buys[-1]["price"] if buys and result["account"]["quantity"] else None
        result["account"]["buying_power"] = result["account"]["cash"]
        result["account"].update(run.mark_meta)
        result["id"], result["mode"] = run.id, f"SIMULATED AI · {run.mode.upper()}"
        return result

    def context(self, view_mode=None, run_id=None):
        run = self.run
        historical = self.service.trading.get_run(run_id) if view_mode == "historical" and run_id else None
        if view_mode == "historical" and historical is None:
            raise ValueError("Select a saved historical run before asking about it")
        if view_mode == "recorded" and run.mode != "recorded":
            raise ValueError("No active recorded AI session")
        if view_mode == "live" and run.mode != "live":
            run = self.live
        result = historical or self._account(run)
        mode = "historical" if historical else run.mode
        if historical:
            # Stored backtests retain the input snapshot; reveal only bars known
            # to this bounded run's final mark, never the snapshot's future tail.
            known_end = result["account"].get("mark_source_ms")
            bars = [bar for bar in historical["bars"] if known_end is not None and bar["end_ms"] <= known_end]
        else:
            bars = run.bars
        points = result.get("points",[])
        point = points[-1] if points else None
        signal = result["signals"][-1] if result["signals"] else None
        feed = self.service.status()
        stamp = self.clock()
        source_ms = (bars[-1]["end_ms"] if bars else None) if historical else run.source_ms
        received_ms = source_ms if historical or mode == "recorded" else run.received_ms
        clock = source_ms if mode in ("recorded","historical") else stamp
        latest_decisions = self.decisions(result.get("id",run.id))
        latest_decision = {key:latest_decisions[0].get(key) for key in ("id","run_id","mode","proposed","validation","final_action","fill_id","created_ms")} if latest_decisions else None
        context = {"mode":mode,"run_id":result.get("id",run.id),"symbol":historical["symbol"] if historical else run.symbol,
            "account_scope":"Saved deterministic SMA backtest; this historical run does not use model decisions." if historical else "Separate AI-guided SIMULATED account: confirmed SMA signals require model approval and backend checks. The original automatic SMA paper ledger runs independently and is never changed by this account.",
            "interval_seconds":historical["dataset"].get("interval",60) if historical else run.engine.config.interval_seconds,"source":("SYNTHETIC fixture" if historical["dataset"].get("synthetic") else historical["dataset"].get("source","Yahoo Finance")) if historical else "Yahoo Finance",
            "snapshot_sha256":historical["dataset"].get("snapshot_sha256") if historical else self.recorded_data.get("snapshot_sha256") if mode == "recorded" and self.recorded_data else None,
            "source_ms":source_ms,"received_ms":received_ms,
            "last_observed_price":run.forming["close"] if mode == "live" and run.forming else bars[-1]["close"] if bars else None,
            "source_event_id":(bars[-1].get("source_event_id") if bars else None) if historical else run.last_event_id,"candle_key":point["time"] if point else None,
            "age_seconds":max(0,(clock-source_ms)/1000) if source_ms is not None else None,
            "feed_status":"recorded" if mode != "live" else feed["state"],
            "expected_delay_seconds":0 if mode != "live" else feed["expected_delay_seconds"],
            "availability_basis":"Final recorded bars assumed available at close; original vendor revision timing not reconstructed" if mode != "live" else "Original sampled quote availability; source and receipt clocks remain distinct",
            "created_ms":stamp,"recent_completed_candles":bars[-30:],"latest_point":point,
            "signal":signal,"previous_signal":result["signals"][-2] if len(result["signals"])>1 else None,
            "indicators":{"fast_period":result["config"]["fast"],"slow_period":result["config"]["slow"],
                          "fast":point.get("fast_exact") if point else None,"slow":point.get("slow_exact") if point else None,
                          "forming_excluded":True},"account":result["account"],"account_version":None if historical else run.version,
            "recent_fills":result["fills"][-5:],"strategy":{"permitted_actions":["BUY","SELL","HOLD"],
                "quantity":result["config"]["quantity"],"fee":result["config"]["fee"],"max_position":result["config"]["quantity"],
                "rule":"UP+aligned BUY while flat; DOWN+aligned SELL while long. Otherwise HOLD. Application chooses size. No leverage, shorting, tools or real-money execution."},
            "automation":{"enabled":self.enabled and self.run.id == result.get("id",run.id),"generation":self.generation,"state":self.state,"active_run_id":self.run.id},
            "last_decision":latest_decision}
        # The ID identifies this exact bounded context. It is never a provider-supplied identifier.
        context["context_id"] = "ctx-"+fingerprint(context)[:32]
        return context

    def status(self):
        result = self._account()
        candles = list(self.run.bars[-600:])
        if self.run.mode == "live" and self.run.forming:
            candles.append(dict(self.run.forming,elapsed=False))
        latest_vision = self._vision_row()
        chats = self._chat_rows()
        return {"provider":self.provider.status(),"bot":{"enabled":self.enabled,"mode":self.run.mode,"state":self.state,
                "error":self.error,"run_id":self.run.id,"position":self.run.position,
                "total":len((self.recorded_data or self.service.trading.recording())["bars"]) if self.run.mode == "recorded" else None,
                "dataset_id":self.recorded_data["id"] if self.run.mode == "recorded" and self.recorded_data else None,
                "calls":self.calls,"max_decisions":3},"account":result,"decisions":self.decisions(),
                "chart":{"candles":candles,**{k:result[k] for k in ("points","signals","fills","config")}},
                "context":self.context(),"chat":[dict(row) for row in reversed(chats)],
                "vision":json.loads(latest_vision[0]) if latest_vision else None,"error":self.error}

    async def publish(self):
        await self.service.broadcast({"type":"ai","ai":self.status()})

    def on_market(self, event):
        # Live account keeps receiving while an isolated recorded session is displayed.
        current = self.run
        self.run = self.live
        try:
            with self.transaction():
                signal, fill = self.live.consume(event)
                if fill:
                    self._attach_fill(fill)
                self._reconcile_orders()
                if self.enabled and current.mode == "live" and self.calls >= 3 and self.run.engine._pending is None and (self.task is None or self.task.done()):
                    self.enabled,self.state = False,"paused"
                    self.generation += 1
                if signal and self.enabled and current.mode == "live":
                    self.schedule()
        finally:
            updated = self.run
            self.live = updated
            self.run = updated if current.mode == "live" else current

    def _attach_fill(self, fill):
        rows = self.db.execute("SELECT payload FROM ai_decisions WHERE run_id=?",(self.run.id,)).fetchall()
        for row in rows:
            record = json.loads(row[0])
            if record.get("order_id") == fill["order_id"]:
                record.update(fill_id=fill["id"],final_action=fill["side"],account_after=self._account()["account"])
                self._write_decision(record)
                self._event("fill",{"decision_id":record["id"],"fill":fill,"account":record["account_after"]})

    def _reconcile_orders(self):
        orders = {order["id"]:order for order in self.run.engine.orders}
        for row in self.db.execute("SELECT payload FROM ai_decisions WHERE run_id=?",(self.run.id,)).fetchall():
            record = json.loads(row[0])
            order = orders.get(record.get("order_id"))
            if order and order["status"] in ("rejected","cancelled","expired") and record["final_action"] in ("EVALUATING","BUY_PENDING","SELL_PENDING"):
                record.update(final_action="SKIPPED",validation={"status":"SKIPPED","reason":order.get("reason") or order["status"]},account_after=self._account()["account"])
                self._write_decision(record)
                self._event("execution_skipped",{"decision_id":record["id"],"order":order})

    def schedule(self):
        if not self.task or self.task.done():
            self.task = asyncio.create_task(self.evaluate())

    async def control(self, enabled, mode="live"):
        async with self.service.lock:
            self.generation += 1
            self.enabled = False
            with self.transaction():
                cancelled = self.run.engine.cancel_pending("automation_paused")
                self._reconcile_orders()
                self._event("control",{"enabled":False,"cancelled":cancelled})
            if self.recording_task:
                self.recording_task.cancel()
                self.recording_task = None
            if not enabled:
                self.state = "paused"
            else:
                if not self.provider.status()["available"]:
                    self.state, self.error = "unavailable", self.provider.status()["message"]
                else:
                    if mode == "recorded":
                        self.recorded_data = self.service.trading.recording()
                        self.run = Run("ai-recorded-"+uuid.uuid4().hex[:16],"recorded",self.recorded_data["symbol"],self.clock(), self.recorded_data.get("interval", 60))
                    else:
                        self.run = self.live
                    self.enabled,self.calls,self.state,self.error = True,0,"watching",None
                    with self.transaction():
                        self.run.engine.cancel_pending("only_new_signals_after_enable")
                        self._event("control",{"enabled":True,"mode":mode,"generation":self.generation})
                    if mode == "recorded":
                        self.recording_task = asyncio.create_task(self.recorded(self.generation))
        await self.publish()
        return self.status()

    async def recorded(self, generation):
        bars = (self.recorded_data or self.service.trading.recording())["bars"]
        try:
            for bar in bars:
                if not self.enabled or generation != self.generation:
                    return
                async with self.service.lock:
                    with self.transaction():
                        fill = self.run.open_recorded(bar)
                        if fill:
                            self._attach_fill(fill)
                        self._reconcile_orders()
                        signal = self.run.close_recorded(bar)
                        self._event("recorded_bar",{"time":bar["time"],"source_event_id":bar.get("source_event_id")})
                await self.publish()
                if signal:
                    await self.evaluate()  # Replay clock pauses; no next open is visible during model latency.
                if self.calls >= 3 and not self.run.engine._pending:
                    break
                await asyncio.sleep(.12)
            async with self.service.lock:
                if generation == self.generation:
                    self.enabled = False
                    with self.transaction():
                        self.run.engine.cancel_pending("recorded_session_checkpoint_or_end")
                        self._event("stop",{"reason":"Three-decision free-tier cap or recording ended"})
                    self.state = "finished" if self.run.position == len(bars) else "paused"
            await self.publish()
        except asyncio.CancelledError:
            pass
        except Exception:
            self.enabled,self.state,self.error = False,"error","Recorded session stopped; inspect provider or database status"
            await self.publish()

    def _reason(self, context, signal, *, require_enabled=True, check_budget=True):
        if require_enabled and not self.enabled:
            return "Automation is disabled"
        if not self.provider.status()["available"]:
            return self.provider.status()["message"]
        if signal is None or context.get("latest_point") is None:
            return "No confirmed crossover is available"
        point = context["latest_point"]
        if not point.get("confirmed") or not point.get("eligible") or point.get("slow") is None:
            return "A completed eligible candle and full SMA history are required"
        if point["time"] != signal["time"]:
            return "The crossover is no longer the latest completed interval"
        if context["mode"] == "live":
            age = context["age_seconds"]
            receipt = context["received_ms"]
            if context["feed_status"] != "receiving" or age is None or age > context["expected_delay_seconds"] + 30:
                return "Live source is unavailable or stale"
            if receipt is None or not 0 <= self.clock() - receipt <= 45_000:
                return "No recent accepted quote has been received"
            if not 0 <= self.clock()-signal["confirmation_ms"] <= 30_000:
                return "The confirmed signal is too old for a new model decision"
        account = context["account"]
        if signal["direction"] == "UP":
            if account["quantity"]:
                return "Already holding a position; no pyramiding"
            mark = account.get("mark")
            if mark is None or Decimal(mark) <= 0:
                return "No finite positive price is available"
            cost = Decimal(mark)*self.run.engine.config.quantity+Decimal(self.run.engine.config.fee)
            if Decimal(account["cash"]) < cost:
                return "Insufficient cash including the execution fee"
        elif not account["quantity"]:
            return "No position to sell; shorting is disabled"
        if check_budget and self.calls >= 3:
            return "Three-decision free-tier session limit reached"
        return None

    def _budget(self):
        stamp = self.clock()
        self.call_times = [value for value in self.call_times if stamp-value < 60_000]
        if len(self.call_times) >= 6:
            raise ProviderError("local_rate_limited")
        self.call_times.append(stamp)

    async def evaluate(self):
        async with self.service.lock:
            context = self.context()
            signal = context["signal"]
            context_key = signal["id"] if signal else "no-signal:"+str(self.run.last_event_id)
            existing = self.db.execute("SELECT payload FROM ai_decisions WHERE run_id=? AND context_key=?",
                                       (self.run.id,context_key)).fetchone()
            if existing:
                return self.status()
            identifier = "decision-"+uuid.uuid4().hex
            reason = self._reason(context,signal)
            record = {"id":identifier,"run_id":self.run.id,"signal_id":signal["id"] if signal else None,
                "context_id":context["context_id"],"context":context,"created_ms":self.clock(),"mode":self.run.mode,
                "provider_mode":getattr(self.provider,"mode","live"),"provider_called":False,"provider":self.provider.status()["provider"],
                "model":self.provider.status()["text_model"],"proposed":None,
                "validation":{"status":"SKIPPED" if reason else "EVALUATING","reason":reason},
                "final_action":"SKIPPED" if reason else "EVALUATING","order_id":signal.get("order_id") if signal else None,
                "fill_id":None,"account_before":context["account"],"account_after":context["account"]}
            with self.transaction():
                self.db.execute("INSERT INTO ai_decisions VALUES(?,?,?,?,?)",
                    (identifier,self.run.id,context_key,record["created_ms"],json.dumps(record,allow_nan=False)))
                self._event("decision_requested",{"decision_id":identifier,"context_id":context["context_id"],"reason":reason})
                if reason and signal:
                    for order in self.run.engine.orders:
                        if order["signal_id"] == signal["id"] and order["status"] == "awaiting_decision":
                            order.update(status="skipped",reason=reason)
            if reason:
                self.error = reason
                result = self.status()
            else:
                generation,run_id,version = self.generation,self.run.id,self.run.version
                self.state = "evaluating"
                self.calls += 1
                result = None
        await self.publish()
        if result is not None:
            return result
        proposed, failure, response = None,None,None
        try:
            self._budget()
            with self.db:
                record["provider_called"] = True
                self._write_decision(record)
            response = await self.provider.generate(context,purpose="decision",schema=Proposal.model_json_schema())
            proposed = Proposal.model_validate_json(response["text"]).model_dump()
        except ProviderError as exc:
            failure = ("SKIPPED",exc.message)
        except (ValidationError,ValueError,TypeError,KeyError):
            failure = ("REJECTED","Model output did not match the strict decision schema")
        except asyncio.CancelledError:
            failure = ("SKIPPED","Model request was cancelled; no order was authorized")
        except Exception:
            failure = ("SKIPPED","Model service failed; no replacement response was invented")
        async with self.service.lock:
            row = self.db.execute("SELECT payload FROM ai_decisions WHERE id=?",(identifier,)).fetchone()
            record = json.loads(row[0])
            record["proposed"] = proposed
            record["response_received_ms"] = self.clock()
            if response:
                record.update(provider=response.get("provider",record["provider"]),model=response.get("model",record["model"]),
                              provider_request_id=response.get("request_id"),usage=response.get("usage"))
            reason = None
            if generation != self.generation or not self.enabled or run_id != self.run.id:
                reason = "Automation was paused or the active session changed while the model was responding"
            elif self.clock()-context["created_ms"] > 30_000:
                reason = "Decision response exceeded its 30-second validity window"
            elif version != self.run.version:
                reason = "The account changed while the model was responding"
            elif not any(order["signal_id"] == signal["id"] and order["status"] == "awaiting_decision" for order in self.run.engine.orders):
                reason = "The signal order was cancelled or is no longer awaiting a decision"
            else:
                fresh = self.context()
                if fresh["latest_point"] is None or fresh["latest_point"]["time"] != context["latest_point"]["time"]:
                    reason = "A newer completed candle superseded this context"
                else:
                    reason = self._reason(fresh,signal,check_budget=False)
            if failure:
                status,reason = failure
            elif reason:
                status = "SKIPPED"
            elif proposed["context_id"] != context["context_id"] or proposed["symbol"] != context["symbol"]:
                status,reason = "REJECTED","Model response belongs to a different instrument or context"
            elif proposed["action"] == "HOLD":
                status,reason = "HELD","Model returned HOLD; no order was created"
            elif proposed["signal_alignment"] != "ALIGNED" or proposed["action"] != ("BUY" if signal["direction"] == "UP" else "SELL"):
                status,reason = "SKIPPED","Model recommendation conflicts with the confirmed SMA strategy"
            elif proposed["risk_flags"]:
                status,reason = "SKIPPED","Model reported risk flags: "+", ".join(proposed["risk_flags"])
            else:
                status,reason = "APPROVED","Validated; waiting for a subsequent eligible execution event"
            with self.transaction():
                record["validation"] = {"status":status,"reason":reason}
                if status == "APPROVED":
                    approved_ms = self.clock() if self.run.mode == "live" else self.run.received_ms
                    order = self.run.engine.authorize_signal(signal["id"],approved_ms,self.run.cursor if self.run.mode == "live" else self.run.last_event_id)
                    record["final_action"] = order["side"]+"_PENDING"
                    record["activation_event_id"] = self.run.cursor if self.run.mode == "live" else self.run.last_event_id
                    self.run.version += 1
                else:
                    record["final_action"] = "HOLD" if status == "HELD" else "SKIPPED"
                    if self.run.id == run_id:
                        for order in self.run.engine.orders:
                            if order["signal_id"] == signal["id"] and order["status"] == "awaiting_decision":
                                order.update(status="skipped",reason=reason)
                record["account_after"] = self._account()["account"] if self.run.id == run_id else record["account_before"]
                self._write_decision(record)
                self._event("decision_checked",{"decision_id":identifier,"validation":record["validation"],"proposed":proposed,
                                                "order_id":record["order_id"],"final_action":record["final_action"]},run_id=record["run_id"])
            self.state = "watching" if self.enabled else "paused"
            self.error = failure[1] if failure else None
        await self.publish()
        return self.status()

    async def chat(self, message, view_mode="live", run_id=None):
        context = self.context(view_mode,run_id)
        rows = self._chat_rows(10)
        messages = [{key:row[key] for key in ("role","content")} for row in reversed(rows)] + [{"role":"user","content":message}]
        self._budget()
        response = await self.provider.generate(context,purpose="chat",messages=messages)
        async with self.service.lock:
            with self.db:
                for role,content in [("user",message),("assistant",response["text"])]:
                    self.db.execute("INSERT INTO ai_chat(created_ms,role,content,context_id) VALUES(?,?,?,?)",
                                    (self.clock(),role,content,context["context_id"]))
                if not self._presentation_symbol():
                    self.db.execute("DELETE FROM ai_chat WHERE id NOT IN (SELECT id FROM ai_chat ORDER BY id DESC LIMIT 40)")
                self._event("chat_completed",{"context":context,"provider":response["provider"],"model":response["model"],
                    "provider_request_id":response.get("request_id"),"usage":response.get("usage"),
                    "provider_mode":getattr(self.provider,"mode","live")},run_id=context["run_id"])
        await self.publish()
        return self.status()

    async def clear_chat(self):
        async with self.service.lock:
            with self.db:
                symbol = self._presentation_symbol()
                if symbol:
                    self.db.execute("""DELETE FROM ai_chat WHERE context_id IN (SELECT json_extract(payload,'$.context.context_id')
                        FROM ai_events WHERE kind='chat_completed' AND json_extract(payload,'$.context.symbol')=?)""", (symbol,))
                else:
                    self.db.execute("DELETE FROM ai_chat")
        return self.status()

    async def vision(self, image, view_mode="live", run_id=None, captured_ms=None):
        data,payload,meta = chart_image(image)
        context = self.context(view_mode,run_id)
        context["image_metadata"] = {**meta,"captured_ms":captured_ms,
            "legend":"Candles; fast solid blue SMA; slow dashed gold SMA; aligned volume when known; arrows=crossovers, squares=simulated fills",
            "interpretation_rule":"Describe visible image evidence separately from exact numerical context. This analysis is read-only."}
        self._budget()
        response = await self.provider.generate(context,purpose="vision",image=payload)
        identifier = "vision-"+uuid.uuid4().hex
        record = {"id":identifier,"text":response["text"],"provider":response["provider"],"model":response["model"],
            "context_id":context["context_id"],"context":context,"run_id":context["run_id"],
            "provider_request_id":response.get("request_id"),"usage":response.get("usage"),
            "provider_mode":getattr(self.provider,"mode","live"),
            "captured_ms":captured_ms,"mode":context["mode"],"symbol":context["symbol"],
            "created_ms":self.clock(),"image_url":f"/api/ai/vision/{identifier}/image",**meta}
        async with self.service.lock:
            with self.db:
                self.db.execute("INSERT INTO ai_analyses VALUES(?,?,?,?)",(identifier,record["created_ms"],json.dumps(record),data))
        await self.publish()
        return self.status()

    async def close(self):
        self.enabled = False
        self.generation += 1
        tasks = [task for task in (self.task,self.recording_task) if task and not task.done()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        with self.db:
            self.live.engine.cancel_pending("application_shutdown")
            self._save_run(self.live)
            if self.run.mode != "live":
                self.run.engine.cancel_pending("application_shutdown")
                self._save_run(self.run)
