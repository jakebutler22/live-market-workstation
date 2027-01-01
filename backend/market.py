"""Pure deterministic candle reducer. No networking, wall clock or database access."""
from __future__ import annotations
import math
from collections import defaultdict

INTERVAL_MS = 60_000


def finite(value, name, positive=False):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric")
    value = float(value)
    if not math.isfinite(value) or (positive and value <= 0):
        raise ValueError(f"invalid {name}")
    return value


def normalize_quote(raw, symbol, received_ms):
    if raw.get("id") != symbol:
        raise ValueError("unexpected source symbol")
    # yfinance protobuf int64 values are strings. Yahoo time is Unix milliseconds.
    source_ms = int(raw.get("time", 0))
    if source_ms < 946684800000 or source_ms > received_ms + 300_000:
        raise ValueError("source time missing, invalid or implausibly future")
    return {"price": finite(raw.get("price"), "price", True), "source_ms": source_ms,
            "raw": raw}


def interval_milliseconds(interval_seconds):
    if type(interval_seconds) is not int or interval_seconds not in (60, 300):
        raise ValueError("candle interval must be 60 or 300 seconds")
    return interval_seconds * 1000


def normalize_bar(raw, interval_seconds=60):
    interval_ms = interval_milliseconds(interval_seconds)
    start = int(raw["start_ms"])
    if start % interval_ms:
        raise ValueError("bar start must be a UTC candle interval boundary")
    result = {"start_ms": start, "finalized": bool(raw.get("finalized", True))}
    for key in ("open", "high", "low", "close"):
        result[key] = finite(raw[key], key, True)
    if result["high"] < max(result["open"], result["close"], result["low"]) or result["low"] > min(result["open"], result["close"]):
        raise ValueError("inconsistent OHLC")
    volume = raw.get("volume")
    result["volume"] = None if volume is None else finite(volume, "volume")
    if result["volume"] is not None and result["volume"] < 0:
        raise ValueError("negative volume")
    if "reported_volume" in raw:
        reported = raw["reported_volume"]
        if reported is not None and finite(reported, "reported_volume") < 0:
            raise ValueError("negative reported volume")
        result["reported_volume"] = reported
    if "volume_quality" in raw:
        reason = raw["volume_quality"]
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 180 or result["volume"] is not None:
            raise ValueError("invalid unavailable-volume quality reason")
        result["volume_quality"] = reason
    return result


def observed_counter_volume(quotes):
    """MSFT-only lower bound over the observed span inside one UTC minute.

    Never borrow a prior minute's baseline. Yahoo rounds quote times to seconds;
    discard ambiguous increments inside the first and last timestamp groups.
    Cross-time decreases remain unknown. Only current accepted revisions enter.
    """
    if not quotes or any(event.get("symbol") != "MSFT" for event in quotes):
        return None
    states = {}
    available = 0
    for event in quotes:
        raw = event["payload"].get("raw", {})
        if "day_volume" not in raw:
            continue
        value = raw["day_volume"]
        if isinstance(value, str) and value.isdecimal() and len(value) <= 20:
            value = int(value)
        if type(value) is not int or not 0 <= value <= 2**63-1:
            return None
        stamp = event["source_ms"]
        group = states.setdefault(stamp, {})
        # Same counter/time can accompany different prices. Keep a stable
        # recorded identity for each exact value without assigning tick order.
        if value not in group or event["id"] < group[value]["id"]:
            group[value] = event
        available = max(available, event["received_ms"])
    ordered = [states[stamp] for stamp in sorted(states)]
    if len(ordered) < 2 or any(min(right) < max(left) for left, right in zip(ordered, ordered[1:])):
        return None
    baseline = max(ordered[0])
    endpoint = min(ordered[-1])
    first, last = ordered[0][baseline], ordered[-1][endpoint]
    return {"volume": endpoint-baseline, "baseline": baseline, "endpoint": endpoint,
            "baseline_source_ms": first["source_ms"], "endpoint_source_ms": last["source_ms"],
            "baseline_event_id": first["id"], "endpoint_event_id": last["id"],
            "baseline_counter_range": [min(ordered[0]), max(ordered[0])],
            "endpoint_counter_range": [min(ordered[-1]), max(ordered[-1])],
            "available_ms": available}


class CandleEngine:
    """Events applied in stored availability/ID order; prices sorted by source time/hash."""
    def __init__(self, interval_seconds=60):
        self.interval_seconds = interval_seconds
        self.interval_ms = interval_milliseconds(interval_seconds)
        self.clock_ms = 0
        self.quotes = defaultdict(dict)
        self.bars = {}
        self.events = {}
        self.candles = {}
        self.gap_buckets = set()
        self.gap = False
        self.first_quote_receipt = {}

    def apply(self, event):
        self.clock_ms = max(self.clock_ms, event["received_ms"])
        kind, payload, event_id = event["kind"], event["payload"], event["id"]
        affected = set()
        # The recording's clock, never today's clock, closes replay intervals.
        for bucket, candle in self.candles.items():
            if not candle["elapsed"] and bucket + self.interval_ms <= self.clock_ms:
                affected.add(bucket)
        if kind == "quote":
            bucket = event["source_ms"] // self.interval_ms * self.interval_ms
            prior = self.events.get(event.get("supersedes_id"))
            if prior:
                old = prior["source_ms"] // self.interval_ms * self.interval_ms
                self.quotes[old].pop(prior["id"], None)
                affected.add(old)
            self.quotes[bucket][event_id] = event
            self.first_quote_receipt.setdefault(bucket, event["source_ms"])
            affected.add(bucket)
            if self.gap:
                self.gap_buckets.add(bucket)
        elif kind == "bar":
            bucket = payload["start_ms"]
            self.bars[bucket] = event
            affected.add(bucket)
        elif kind == "feed":
            if payload["state"] in ("unavailable", "paused"):
                self.gap = True
                latest_quote = max((e for e in self.events.values() if e["kind"] == "quote"), key=lambda e:e["id"], default=None)
                if latest_quote:
                    last_bucket = latest_quote["source_ms"] // self.interval_ms * self.interval_ms
                    self.gap_buckets.add(last_bucket)
                    affected.add(last_bucket)
                for bucket, candle in self.candles.items():
                    if not candle["elapsed"]:
                        self.gap_buckets.add(bucket)
                        affected.add(bucket)
            elif payload["state"] == "receiving":
                # Recovery quote was already marked using its source-time bucket.
                self.gap = False
        self.events[event_id] = event
        changes = []
        for bucket in sorted(affected):
            candle = self._candle(bucket)
            old = self.candles.get(bucket)
            if candle is None:
                continue
            comparable = {k: v for k, v in candle.items() if k not in ("revision", "last_event_id")}
            previous = {k: v for k, v in (old or {}).items() if k not in ("revision", "last_event_id")}
            if comparable != previous:
                candle["revision"] = (old or {}).get("revision", 0) + 1
                candle["last_event_id"] = event_id
                self.candles[bucket] = candle
                changes.append(candle.copy())
        return changes

    def _candle(self, bucket):
        quotes = sorted(self.quotes[bucket].values(), key=lambda e: (e["source_ms"], e["fingerprint"]))
        bar = self.bars.get(bucket)
        elapsed = bucket + self.interval_ms <= self.clock_ms
        if not quotes and not bar:
            return None
        official = bar and ((elapsed and bar["payload"]["finalized"]) or not quotes)
        if official:
            prices = {k: bar["payload"][k] for k in ("open", "high", "low", "close")}
        else:
            values = [e["payload"]["price"] for e in quotes]
            prices = {"open": values[0], "high": max(values), "low": min(values), "close": values[-1]}
        quality = bar["payload"].get("volume_quality") if bar else None
        candle = {"time": bucket // 1000, "end_ms": bucket + self.interval_ms, **prices,
                "volume": bar["payload"]["volume"] if bar else None,
                "volume_source": f"unavailable · {quality}" if quality else f"Yahoo {self.interval_seconds // 60}m reconciliation" if bar else "unavailable",
                "volume_event_id": bar["id"] if bar else None,
                "volume_asof_ms": bar["received_ms"] if bar else None,
                "price_source": f"Yahoo {self.interval_seconds // 60}m aggregate" if official else "sampled Yahoo quotes",
                "elapsed": elapsed, "partial": not bool(official and elapsed and bar["payload"]["finalized"]),
                "capture_midinterval": bool(quotes and self.first_quote_receipt[bucket] > bucket),
                "gap": bucket in self.gap_buckets, "quote_count": len(quotes),
                "last_quote_event_id": max((e["id"] for e in quotes), default=None)}
        if quality:
            candle["volume_quality"] = quality
        if self.interval_seconds == 60 and candle["volume"] is None and (observed := observed_counter_volume(quotes)) is not None:
            candle["volume"] = observed.pop("volume")
            candle["volume_source"] = "Yahoo observed counter change · partial minute"
            candle["volume_partial"] = True
            candle["partial"] = True
            candle["volume_counter"] = observed
            if bar:
                candle["vendor_volume_event_id"] = bar["id"]
            if quality:
                candle["vendor_volume_quality"] = quality
            candle["volume_event_id"] = observed["endpoint_event_id"]
            candle["volume_asof_ms"] = max(observed["available_ms"], bar["received_ms"] if bar else 0)
        return candle

    def history(self, limit=600):
        return [self.candles[k].copy() for k in sorted(self.candles)[-limit:]]
