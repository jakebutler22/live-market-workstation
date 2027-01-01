import os
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTRUMENTS = {"MSFT": ("Microsoft", "yahoo-msft"), "ANT": ("Anthropic", "yahoo-ant"),
               "AAPL": ("Apple", "yahoo-aapl"), "BTC-USD": ("Bitcoin", "yahoo-btc-usd"),
               "QQQ": ("Invesco QQQ Trust", "yahoo-qqq-5m")}


def validate_symbol(value):
    value = value.upper().strip()
    if not re.fullmatch(r"[A-Z0-9^][A-Z0-9.^=\-]{0,19}", value):
        raise ValueError("SYMBOL must be a Yahoo symbol, 1–20 letters/digits . ^ = -")
    return value


def instrument_metadata(symbol):
    """Verified display units for the supported presentation instruments.

    Zero expected delay is not a promise of exchange-complete or zero-latency
    data. Source timestamps and measured age remain visible independently.
    """
    if symbol == "BHP.AX":
        return {"currency": "AUD", "price_unit": "AUD", "volume_unit": "shares",
                "expected_delay_seconds": 1200, "data_label": "ASX · 20 min delayed · AUD"}
    if symbol in ("AAPL", "MSFT", "ANT", "QQQ"):
        return {"currency": "USD", "price_unit": "USD", "volume_unit": "shares",
                "expected_delay_seconds": 0, "data_label": "Nasdaq · Yahoo sampled quotes · USD"}
    if symbol == "BTC-USD":
        return {"currency": "USD", "price_unit": "USD", "volume_unit": "unverified vendor units",
                "expected_delay_seconds": 0, "data_label": "Bitcoin / USD · Yahoo sampled quotes · volume unavailable"}
    return {"currency": "quote currency", "price_unit": "quote units", "volume_unit": "vendor units",
            "expected_delay_seconds": 0, "data_label": "Yahoo source · verify exchange delay"}


@dataclass(frozen=True)
class Config:
    symbol: str = validate_symbol(os.getenv("SYMBOL", "MSFT"))
    db_path: str | None = os.getenv("DATABASE_PATH")
    recorded_dataset_id: str | None = os.getenv("RECORDED_DATASET")
    stale_seconds: int = 30
    max_attempts: int = 5
    interval_seconds: int | None = os.getenv("INTERVAL_SECONDS")
    paper_run_id: str | None = os.getenv("PAPER_RUN_ID")
    paper_start_ms: int | None = os.getenv("PAPER_START_MS")
    paper_end_ms: int | None = os.getenv("PAPER_END_MS")
    regular_session_only: bool = os.getenv("PAPER_REGULAR_ONLY", "0") == "1"
    paper_only: bool = os.getenv("PAPER_ONLY", "0") == "1"

    def __post_init__(self):
        symbol = validate_symbol(self.symbol)
        object.__setattr__(self, "symbol", symbol)
        interval = int(self.interval_seconds) if self.interval_seconds is not None else (300 if symbol == "QQQ" else 60)
        if interval not in (60, 300) or (symbol == "QQQ" and interval != 300):
            raise ValueError("Supported candle intervals are 60 or 300 seconds; QQQ uses 300")
        object.__setattr__(self, "interval_seconds", interval)
        for field in ("paper_start_ms", "paper_end_ms"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, int(value))
        if (self.paper_start_ms is None) != (self.paper_end_ms is None):
            raise ValueError("Paper run needs both a start and an end time")
        if self.paper_end_ms is not None:
            if not self.paper_run_id or self.paper_end_ms <= self.paper_start_ms:
                raise ValueError("Paper run needs an identity and an end after its start")
            if symbol != "QQQ" or interval != 300 or not self.paper_only or not self.regular_session_only:
                raise ValueError("The unattended run requires QQQ/5m, paper-only, regular-session execution")
        if self.db_path is None:
            name = "qqq-5m.sqlite3" if symbol == "QQQ" else f"{symbol.lower()}-presentation.sqlite3" if symbol in INSTRUMENTS else "market.sqlite3"
            object.__setattr__(self, "db_path", str(ROOT / "data" / name))
        if self.recorded_dataset_id is None:
            object.__setattr__(self, "recorded_dataset_id", INSTRUMENTS[symbol][1] if symbol in INSTRUMENTS else "yahoo-4-1")
        if symbol in INSTRUMENTS and Path(self.db_path).resolve() == ROOT / "data" / "market.sqlite3":
            raise ValueError("Selected instrument must use its own database; preserve the archived BHP capture")
