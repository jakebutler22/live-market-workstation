import asyncio
import os
from pathlib import Path
from contextlib import asynccontextmanager
import anyio
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect, HTTPException, Response
from pydantic import BaseModel, Field
from typing import Literal
from .config import Config, INSTRUMENTS
from .service import Service
from .replay import Replay
from .trading import batch_indicators
from .ai_provider import ProviderError
from .ai_audio import register_audio
from .provider import now_ms


class EmptyRequest(BaseModel):
    model_config = {"extra":"forbid","str_strip_whitespace":True}


class BotRequest(EmptyRequest):
    enabled: bool = Field(strict=True)
    mode: Literal["live","recorded"] = "live"


class InstrumentRequest(EmptyRequest):
    symbol: Literal["MSFT", "ANT", "AAPL", "BTC-USD", "QQQ"]


class ViewRequest(EmptyRequest):
    view_mode: Literal["live","recorded","historical"] = "live"
    run_id: str | None = Field(None,max_length=80)


class ChatRequest(ViewRequest):
    message: str = Field(min_length=1,max_length=2000)


class VisionRequest(ViewRequest):
    image: str = Field(max_length=2_800_000)
    captured_ms: int | None = Field(None,ge=0,strict=True)


class BacktestRequest(BaseModel):
    dataset_id: Literal["yahoo-4-1", "worked-eight", "yahoo-msft", "yahoo-ant", "yahoo-aapl", "yahoo-btc-usd", "yahoo-qqq-5m"] | None = None
    fast: int | None = Field(None, ge=1, le=199, strict=True)
    slow: int | None = Field(None, ge=2, le=200, strict=True)
    start_ms: int | None = Field(None, ge=0, strict=True)
    end_ms: int | None = Field(None, ge=0, strict=True)


class IndicatorRequest(BaseModel):
    candles: list[dict] = Field(default_factory=list, max_length=600)
    fast: int = Field(5, ge=1, le=199, strict=True)
    slow: int = Field(20, ge=2, le=200, strict=True)
    interval_seconds: Literal[60, 300] = 60


def create_app(config=None, start_provider=None, ai_provider=None):
    config = config or Config()
    if start_provider is None:
        start_provider = os.getenv("CAPTURE_ENABLED", "1") != "0"

    @asynccontextmanager
    async def lifespan(app):
        app.state.service = Service(config,ai_provider)
        app.state.services = {config.symbol: app.state.service}
        app.state.instrument_lock = asyncio.Lock()
        if start_provider:
            await app.state.service.start()
        yield
        for service in app.state.services.values():
            await service.close()

    app = FastAPI(title="Live Market Workstation · Assignments 4.1 / 4.2", lifespan=lifespan)

    register_audio(app)

    @app.post("/api/instrument")
    async def select_instrument(request: InstrumentRequest):
        # One active source, bounded cached workspaces. Accounts/databases and
        # recordings remain separate; switching never relabels another symbol.
        async with app.state.instrument_lock:
            old = app.state.service
            if request.symbol == old.config.symbol:
                return old.status()
            if old.status().get("paper_run", {}).get("enabled"):
                raise HTTPException(409, "The QQQ paper run is active; stop it before switching instruments")
            if getattr(old.ai, "voice_active", False):
                raise HTTPException(409, "Stop the voice session before changing instruments")
            target = app.state.services.get(request.symbol)
            if target is None:
                name = "qqq-5m.sqlite3" if request.symbol == "QQQ" else f"{request.symbol.lower()}-presentation.sqlite3"
                path = Path(config.db_path).parent / name
                target = Service(Config(symbol=request.symbol, db_path=str(path), recorded_dataset_id=INSTRUMENTS[request.symbol][1], interval_seconds=300 if request.symbol == "QQQ" else 60,
                                        paper_start_ms=None, paper_end_ms=None, paper_run_id=None,
                                        paper_only=request.symbol == "QQQ", regular_session_only=False), ai_provider)
                app.state.services[request.symbol] = target
            await old.ai.close()  # Cancel pending model/execution work, retain checkpoint.
            await old.provider.stop()
            await old.set_feed("paused", "Workspace switched to another instrument")
            if old.ticker:
                old.ticker.cancel()
                await asyncio.gather(old.ticker, return_exceptions=True)
                old.ticker = None
            app.state.service = target
            for queue in tuple(old.clients):
                if queue.full():
                    queue.get_nowait()
                queue.put_nowait({"type": "resync"})
            if start_provider:
                await target.start()
            return target.status()

    @app.get("/api/ai/status")
    async def ai_status():
        return app.state.service.ai.status()

    @app.post("/api/ai/bot")
    async def ai_bot(request: BotRequest):
        return await app.state.service.ai.control(request.enabled,request.mode)

    @app.post("/api/ai/decision")
    async def ai_decision(request: EmptyRequest):
        return await app.state.service.ai.evaluate()

    async def assistant_call(call):
        try:
            return await call
        except ProviderError as exc:
            raise HTTPException(503,{"code":exc.code,"message":exc.message}) from exc
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc

    @app.post("/api/ai/chat")
    async def ai_chat(request: ChatRequest):
        return await assistant_call(app.state.service.ai.chat(request.message,request.view_mode,request.run_id))

    @app.delete("/api/ai/chat")
    async def clear_ai_chat():
        return await app.state.service.ai.clear_chat()

    @app.post("/api/ai/vision")
    async def ai_vision(request: VisionRequest):
        return await assistant_call(app.state.service.ai.vision(request.image,request.view_mode,request.run_id,request.captured_ms))

    @app.get("/api/ai/vision/{analysis_id}/image")
    async def vision_image(analysis_id: str):
        row = app.state.service.store.db.execute("SELECT image FROM ai_analyses WHERE id=?",(analysis_id,)).fetchone()
        if row is None:
            raise HTTPException(404,"Chart capture not found")
        return Response(bytes(row[0]),media_type="image/png",headers={"Cache-Control":"private, max-age=3600"})

    @app.get("/api/strategy")
    async def strategy():
        return app.state.service.trading.overview()

    @app.get("/api/paper-run")
    async def paper_run():
        service = app.state.service
        run = service.status().get("paper_run")
        if run is None:
            raise HTTPException(404, "No scheduled paper run in this workspace")
        paper = service.trading.paper()
        return {**run, "server_now_ms": now_ms(), "account": paper["account"],
                "summary": paper["summary"], "strategy_run_id": paper["id"], "real_money": False}

    @app.post("/api/paper-run/stop")
    async def stop_paper_run(request: EmptyRequest):
        service = app.state.service
        if not service.config.paper_run_id:
            raise HTTPException(409, "No scheduled paper run in this workspace")
        await service.ingest("paper_control", {"action": "finish", "run_id": service.trading.run_id})
        return await paper_run()

    @app.get("/api/chart-indicators")
    async def chart_indicators():
        # Read-only corrected chart history. Capture outages do not erase known
        # finalized vendor prices; issued quote-based decisions remain frozen.
        service = app.state.service
        engine = service.store.engine
        interval = service.config.interval_seconds
        bars = [{**event["payload"], "time": bucket // 1000, "end_ms": bucket + interval * 1000,
                 "elapsed": True, "eligible": True, "source_event_id": event["id"]}
                for bucket, event in sorted(engine.bars.items())
                if event["payload"].get("finalized") and bucket + interval * 1000 <= engine.clock_ms][-600:]
        return {"symbol": service.config.symbol, "points": batch_indicators(bars, 5, 20, interval),
                "config": {"fast": 5, "slow": 20, "interval_seconds": interval},
                "basis": "Chart SMA uses finalized Yahoo closes; original quote-based paper decisions remain unchanged."}

    @app.post("/api/backtests")
    async def backtest(request: BacktestRequest):
        try:
            return app.state.service.trading.backtest(request.dataset_id, request.fast, request.slow,
                                                     request.start_ms, request.end_ms)
        except (ValueError, TypeError) as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/backtests/{run_id}")
    async def backtest_result(run_id: str):
        result = app.state.service.trading.get_run(run_id)
        if not result:
            raise HTTPException(404, "Saved backtest not found")
        return result

    @app.post("/api/indicators")
    async def indicators(request: IndicatorRequest):
        try:
            points = batch_indicators(request.candles, request.fast, request.slow, request.interval_seconds)
            return {"points":points,"signals":[],"fills":[],"config":{"fast":request.fast,"slow":request.slow,"interval_seconds":request.interval_seconds}}
        except (ValueError, TypeError, KeyError) as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/status")
    async def status():
        return app.state.service.status()

    @app.get("/api/health")
    async def health():
        return {"ok":True,"sqlite":"ready","upstream":app.state.service.status()["state"]}

    @app.get("/api/history")
    async def history(limit:int=Query(360,ge=1,le=600)):
        return {"symbol":app.state.service.config.symbol,"interval":app.state.service.config.interval_seconds,"candles":app.state.service.store.history(limit)}

    @app.get("/api/observations")
    async def observations(limit:int=Query(20,ge=1,le=100)):
        return {"events":app.state.service.store.events(limit)}

    @app.get("/api/replay")
    async def replay_info():
        events = app.state.service.store.events()
        return Replay(events,app.state.service.config.symbol,app.state.service.status()).meta()

    @app.post("/api/feed/pause")
    async def pause():
        await app.state.service.provider.stop()
        await app.state.service.set_feed("paused","Controlled upstream interruption; local browser/backend connection stays active")
        return app.state.service.status()

    @app.post("/api/feed/resume")
    async def resume():
        await app.state.service.provider.stop()
        await app.state.service.provider.start()
        return app.state.service.status()

    def allowed(ws):
        return ws.headers.get("origin") in (None,"http://127.0.0.1:5173","http://localhost:5173","http://127.0.0.1:5174","http://localhost:5174","http://127.0.0.1:4173","http://localhost:4173")

    @app.websocket("/ws/live")
    async def live(ws:WebSocket):
        if not allowed(ws):
            await ws.close(code=1008)
            return
        await ws.accept()
        service = app.state.service
        queue = asyncio.Queue(maxsize=256)
        # Registration + snapshot occur before yielding, eliminating the HTTP/snapshot race.
        service.clients.add(queue)
        paper = service.trading.paper()
        snapshot = {"type":"snapshot","mode":"live","candles":service.store.history(),"status":service.status(),
                    "strategy":paper,"indicators":{k:paper[k] for k in ("points","signals","fills","config")}}
        reader = asyncio.create_task(ws.receive_text())
        next_message = None
        try:
            await ws.send_json(snapshot)
            while True:
                next_message = asyncio.create_task(queue.get())
                done,_ = await asyncio.wait({reader,next_message},return_when=asyncio.FIRST_COMPLETED)
                if reader in done:
                    # Surface disconnect first; the finally block collects the
                    # queue waiter under its cancellation shield.
                    reader.result()
                    if next_message not in done:
                        next_message.cancel()
                        with anyio.CancelScope(shield=True):
                            await asyncio.gather(next_message,return_exceptions=True)
                    reader = asyncio.create_task(ws.receive_text())
                if next_message in done:
                    message = next_message.result()
                    if message["type"] == "resync":
                        await ws.close(code=1013,reason="Slow client; reconnect for saved snapshot")
                        break
                    await ws.send_json(message)
        except (WebSocketDisconnect,RuntimeError):
            pass
        finally:
            service.clients.discard(queue)
            # A disconnect can cancel this route through AnyIO while it waits
            # for asyncio children. Shield cleanup so the receiver/queue task
            # is always collected and the subscriber is removed immediately.
            pending = [task for task in (reader,next_message) if task is not None]
            for task in pending:
                task.cancel()
            with anyio.CancelScope(shield=True):
                await asyncio.gather(*pending,return_exceptions=True)

    @app.websocket("/ws/replay")
    async def replay(ws:WebSocket):
        if not allowed(ws):
            await ws.close(code=1008)
            return
        await ws.accept()
        # Freeze this recording at connection; later live writes cannot leak into it.
        recording = app.state.service.store.events()
        try:
            await Replay(recording,app.state.service.config.symbol,app.state.service.status()).serve(ws)
        except (WebSocketDisconnect,RuntimeError,ValueError):
            pass

    return app


app = create_app()
