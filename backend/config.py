import os
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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
    if symbol in ("AAPL", "MSFT"):
        return {"currency": "USD", "price_unit": "USD", "volume_unit": "shares",
                "expected_delay_seconds": 0, "data_label": "Nasdaq · Yahoo sampled quotes · USD"}
    return {"currency": "quote currency", "price_unit": "quote units", "volume_unit": "vendor units",
            "expected_delay_seconds": 0, "data_label": "Yahoo source · verify exchange delay"}


@dataclass(frozen=True)
class Config:
    symbol: str = validate_symbol(os.getenv("SYMBOL", "MSFT"))
    db_path: str | None = os.getenv("DATABASE_PATH")
    recorded_dataset_id: str | None = os.getenv("RECORDED_DATASET")
    stale_seconds: int = 30
    max_attempts: int = 5

    def __post_init__(self):
        symbol = validate_symbol(self.symbol)
        object.__setattr__(self, "symbol", symbol)
        if self.db_path is None:
            name = "msft-presentation.sqlite3" if symbol == "MSFT" else "market.sqlite3"
            object.__setattr__(self, "db_path", str(ROOT / "data" / name))
        if self.recorded_dataset_id is None:
            object.__setattr__(self, "recorded_dataset_id", "yahoo-msft" if symbol == "MSFT" else "yahoo-4-1")
        if symbol == "MSFT" and Path(self.db_path).resolve() == ROOT / "data" / "market.sqlite3":
            raise ValueError("MSFT must use its own database; preserve the archived BHP capture")
