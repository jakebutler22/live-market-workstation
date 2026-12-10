"""Freeze finalized MSFT bars from this app's real capture, without writing SQLite.

Run once to create the shared recorded-AI/backtest input. A published snapshot
must not be overwritten: its checksum identifies the experiment.
"""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from backend.config import ROOT
from backend.market import CandleEngine
from backend.store import Store


def main():
    target = ROOT / "fixtures/historical/msft-presentation.json"
    if target.exists():
        raise SystemExit("Snapshot already exists; keep its immutable recording identity.")
    path = ROOT / "data/msft-presentation.sqlite3"
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        db.execute("BEGIN")
        rows = db.execute("SELECT * FROM events WHERE symbol='MSFT' ORDER BY id").fetchall()
        events = [Store.decode(row) for row in rows]
    finally:
        db.close()
    engine = CandleEngine()
    for event in events:
        engine.apply(event)
    bars = []
    for candle in engine.history(600):
        vendor = engine.bars.get(candle["time"] * 1000)
        if not vendor or not vendor["payload"]["finalized"] or not candle["elapsed"]:
            continue
        bars.append(candle | {"source_event_id": vendor["id"],
            "original_received_ms": vendor["received_ms"], "original_source_ms": vendor["source_ms"],
            "eligible": not candle["gap"], "recorded_capture_gap": candle["gap"]})
    if len(bars) < 20:
        raise SystemExit("Need at least 20 genuinely captured finalized MSFT bars.")
    data = {"id": "yahoo-msft", "label": "Yahoo MSFT · recorded live session", "symbol": "MSFT",
        "interval": 60, "timezone": "UTC", "synthetic": False, "currency": "USD", "volume_unit": "shares",
        "source": "Yahoo Finance · this application's MSFT SQLite capture",
        "source_url": "https://query1.finance.yahoo.com/v8/finance/chart/MSFT?interval=1m&range=1d&includePrePost=false",
        "provenance": "Read-only frozen snapshot of finalized Yahoo bars from the same MSFT capture as LIVE. Recorded AI and backtest assume final prices available at interval close; original vendor revision timing is not replayed. Original receipt times and event IDs are retained. Partial observed counter volumes are lower bounds, not full interval volume.",
        "adjustment": "Raw Yahoo OHLC; no application adjustment.",
        "recording_cutoff_event_id": events[-1]["id"],
        "recording_cutoff_received_ms": events[-1]["received_ms"],
        "recording_frozen_utc": datetime.now(timezone.utc).isoformat(), "bars": bars}
    data["snapshot_sha256"] = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    target.write_text(json.dumps(data, indent=2) + "\n")
    print(json.dumps({"path": str(target), "bars": len(bars), "snapshot_sha256": data["snapshot_sha256"],
                      "volume_known": sum(bar["volume"] is not None for bar in bars),
                      "volume_partial": sum(bool(bar.get("volume_partial")) for bar in bars)}))


if __name__ == "__main__":
    main()
