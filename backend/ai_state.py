"""Strict model contract and a small causal adapter for the separate AI account."""
import base64
import copy
import hashlib
import json
import struct
import zlib
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .strategy import StrategyEngine, StrategyConfig


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, str_strip_whitespace=True)
    action: Literal["BUY", "SELL", "HOLD"]
    confidence: float = Field(ge=0, le=1)
    rationale: str = Field(min_length=1, max_length=800)
    signal_alignment: Literal["ALIGNED", "CONFLICTING", "NO_SIGNAL"]
    risk_flags: list[Literal["STALE_DATA", "PARTIAL_COVERAGE", "INSUFFICIENT_HISTORY",
                             "INSUFFICIENT_FUNDS", "POSITION_LIMIT", "UNCERTAINTY"]] = Field(max_length=6)
    symbol: str = Field(min_length=1, max_length=20)
    context_id: str = Field(min_length=1, max_length=80)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def chart_image(value):
    """Accept bounded actual PNG bytes, never a model-fetched arbitrary URL."""
    prefix = "data:image/png;base64,"
    if not isinstance(value, str) or not value.startswith(prefix) or len(value) > 2_800_000:
        raise ValueError("Capture a PNG chart image smaller than 2 MiB")
    try:
        data = base64.b64decode(value[len(prefix):], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid chart image encoding") from exc
    if len(data) < 256 or len(data) > 2_097_152 or data[:16] != b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR':
        raise ValueError("The chart image is not a complete PNG capture")
    if data[-12:] != b'\x00\x00\x00\x00IEND\xaeB`\x82':
        raise ValueError("The chart image is incomplete")
    width, height = struct.unpack(">II", data[16:24])
    if not (100 <= width <= 3000 and 100 <= height <= 2000 and width * height <= 4_000_000):
        raise ValueError("Chart capture dimensions must be between 100 pixels and 4 megapixels")
    # Decode the bounded PNG container rather than trusting its filename/header.
    position, compressed, header, ended = 8, bytearray(), None, False
    try:
        while position < len(data):
            if position+12 > len(data):
                raise ValueError
            length = struct.unpack(">I",data[position:position+4])[0]
            kind = data[position+4:position+8]
            end = position+12+length
            if length > 2_097_152 or end > len(data):
                raise ValueError
            body = data[position+8:position+8+length]
            checksum = struct.unpack(">I",data[position+8+length:end])[0]
            if zlib.crc32(kind+body)&0xffffffff != checksum:
                raise ValueError
            if position == 8 and kind != b"IHDR":
                raise ValueError
            if kind == b"IHDR":
                if header is not None or length != 13:
                    raise ValueError
                header = struct.unpack(">IIBBBBB",body)
            elif kind == b"IDAT":
                compressed.extend(body)
            elif kind == b"IEND":
                if length or end != len(data):
                    raise ValueError
                ended = True
            position = end
        if not ended or not header or not compressed:
            raise ValueError
        _,_,bits,colour,compression,filter_method,interlace = header
        channels = {0:1,2:3,4:2,6:4}.get(colour)
        if bits != 8 or not channels or compression or filter_method or interlace:
            raise ValueError
        stride = width*channels+1
        expected = stride*height
        decoder = zlib.decompressobj()
        pixels = decoder.decompress(bytes(compressed),expected+1)
        if len(pixels) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
            raise ValueError
        if any(pixels[row*stride] > 4 for row in range(height)):
            raise ValueError
    except (ValueError,zlib.error,struct.error) as exc:
        raise ValueError("The chart image contains invalid PNG data") from exc
    return data, {"mime_type":"image/png", "data":value[len(prefix):]}, {
        "image_sha256":hashlib.sha256(data).hexdigest(), "width":width,"height":height,"bytes":len(data)}


class Run:
    def __init__(self, identifier, mode, symbol, created_ms, interval_seconds=60):
        self.id, self.mode, self.symbol, self.created_ms = identifier, mode, symbol, created_ms
        self.engine = StrategyEngine(StrategyConfig(interval_seconds=interval_seconds), symbol, execution="next_open" if mode == "recorded" else "next_quote",
                                     run_id=identifier, defer_orders=True)
        self.forming = None
        self.last_source = None
        self.cursor = 0
        self.gap = False
        self.bars = []
        self.position = 0
        self.version = 0
        self.source_ms = None
        self.received_ms = None
        self.last_event_id = None
        self.mark_time = None
        self.mark_meta = {"mark_source":"No observed mark", "mark_event_id":None,
                          "mark_available_ms":None}

    def snapshot(self):
        return copy.deepcopy({"id":self.id,"mode":self.mode,"symbol":self.symbol,"created_ms":self.created_ms,
                "engine":self.engine.export_state(),"forming":self.forming,"last_source":self.last_source,
                "cursor":self.cursor,"gap":self.gap,"bars":self.bars,"position":self.position,
                "version":self.version,"source_ms":self.source_ms,"received_ms":self.received_ms,
                "last_event_id":self.last_event_id,"mark_time":self.mark_time,"mark_meta":self.mark_meta})

    @classmethod
    def restore(cls, value):
        run = cls(value["id"], value["mode"], value["symbol"], value["created_ms"],
                  value["engine"]["result"]["config"].get("interval_seconds", 60))
        run.engine = StrategyEngine.from_state(value["engine"])
        for name in ("forming","last_source","cursor","gap","bars","position","version",
                     "source_ms","received_ms","last_event_id"):
            setattr(run, name, copy.deepcopy(value[name]))
        account = run.engine._account()
        run.mark_time = value.get("mark_time",account["mark_source_ms"])
        run.mark_meta = copy.deepcopy(value.get("mark_meta",{
            "mark_source":"Earlier checkpoint · provenance unavailable" if account["mark"] is not None else "No observed mark",
            "mark_event_id":None,"mark_available_ms":None}))
        return run

    def mark(self, price, source_ms, event, basis):
        """Advance a known valuation without changing decisions or past equity.

        Aggregate marks use the interval end, not an invented last-trade time.
        Comparing the engine's mark also covers a fill/close that advanced it
        immediately before this adapter attaches its event provenance.
        """
        current = self.engine._account()["mark_source_ms"]
        known = [value for value in (current,self.mark_time) if value is not None]
        latest = max(known,default=None)
        if source_ms > event["received_ms"] or (latest is not None and source_ms < latest):
            return False
        self.engine.mark(price,source_ms)
        self.mark_time = source_ms
        self.mark_meta = {"mark_source":basis,"mark_event_id":event["id"],
                          "mark_available_ms":event["received_ms"]}
        return True

    def consume(self, event, warmup=False):
        if event["id"] <= self.cursor:
            return None, None
        self.cursor = event["id"]
        before = len(self.engine.signals)
        fill = None
        kind, payload = event["kind"], event["payload"]
        if kind == "feed" and payload.get("state") in ("paused", "unavailable"):
            self.gap = True
            self.engine.cancel_pending("market_feed_unavailable")
            if self.forming:
                self.forming["gap"] = True
        if kind == "bar" and payload.get("finalized"):
            end = payload["start_ms"] + self.engine.config.interval_seconds * 1000
            self.mark(payload["close"],end,event,"Yahoo finalized minute aggregate · interval-end mark")
        if kind == "quote":
            source = event["source_ms"]
            if event.get("supersedes_id") or (self.last_source is not None and source < self.last_source):
                return None, None
            price = payload["price"]
            bucket = source // (self.engine.config.interval_seconds * 1000) * self.engine.config.interval_seconds
            if self.forming and bucket > self.forming["time"] + self.engine.config.interval_seconds:
                self.gap = True
                self.forming["gap"] = True
                self.engine.cancel_pending("market_observation_gap")
            execution_eligible = not self.gap and not (self.forming and self.forming.get("gap"))
            if not warmup and execution_eligible:
                fill = self.engine.execute_pending(price, source, event["received_ms"], event["id"])
            if self.forming is None or bucket > self.forming["time"]:
                first = self.forming is None
                if self.forming:
                    self.engine.close_bar(self.forming, allow_trade=not warmup,
                                          confirmation_ms=event["received_ms"], event_id=event["id"])
                    self.bars.append(dict(self.forming, elapsed=True))
                    self.bars = self.bars[-600:]
                self.forming = {"time":bucket,"end_ms":(bucket+self.engine.config.interval_seconds)*1000,"open":price,"high":price,
                    "low":price,"close":price,"volume":None,"volume_source":"Unavailable from sampled quotes",
                    "eligible":not first and not self.gap,"gap":self.gap,"partial":True,
                    "source_event_id":event["id"]}
                self.gap = False
            else:
                self.forming.update(high=max(price,self.forming["high"]),low=min(price,self.forming["low"]),close=price)
            self.last_source = self.source_ms = source
            self.received_ms, self.last_event_id = event["received_ms"], event["id"]
            self.mark(price,source,event,"Yahoo sampled quote")
        if fill:
            self.version += 1
        signal = self.engine.signals[-1] if len(self.engine.signals) > before else None
        return signal, fill

    def open_recorded(self, bar):
        self.source_ms = bar["time"] * 1000
        self.received_ms = self.source_ms  # Explicit final-bar simulated availability, not original vendor receipt.
        self.last_event_id = f"recorded:{bar['time']}:open"
        fill = self.engine.open_bar(bar)
        self.mark(bar["open"],self.source_ms,{"id":self.last_event_id,"received_ms":self.received_ms},
                  "Recorded final bar · assumed open availability")
        if fill:
            self.version += 1
        return fill

    def close_recorded(self, bar):
        before = len(self.engine.signals)
        self.source_ms = self.received_ms = bar["end_ms"]
        self.last_event_id = f"recorded:{bar['time']}:close"
        self.engine.close_bar(bar, event_id=self.last_event_id)
        self.mark(bar["close"],self.source_ms,{"id":self.last_event_id,"received_ms":self.received_ms},
                  "Recorded final bar · assumed close availability")
        self.bars.append(dict(bar, elapsed=True, partial=bool(bar.get("partial", False)), revision=1,
                              price_source=bar.get("price_source", "Recorded final Yahoo bars"),
                              volume_source=bar.get("volume_source", "Recorded Yahoo interval volume")))
        self.bars = self.bars[-600:]
        self.position += 1
        return self.engine.signals[-1] if len(self.engine.signals) > before else None
