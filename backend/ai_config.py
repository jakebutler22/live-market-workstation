"""Project-local, non-executing configuration for explicitly free-tier AI use."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

ROOT = Path(__file__).resolve().parents[1]
TEXT_MODELS = frozenset({"gemini-3.5-flash-lite"})
LIVE_MODELS = frozenset({"gemini-3.8-live"})
ALLOWED_ENV = frozenset({"GEMINI_API_KEY", "AI_FREE_TIER_CONFIRMED", "GEMINI_TEXT_MODEL", "GEMINI_LIVE_MODEL"})


def _local_values(path: Path) -> dict[str, str]:
    """Read only four literal assignments; no shell, interpolation or env mutation."""
    try:
        if path.stat().st_size > 16_384:
            return {}
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return {}
    values = {}
    for line in lines:
        match = re.fullmatch(r"\s*(?:export\s+)?([A-Z_]+)\s*=\s*(.*?)\s*", line)
        if not match or match[1] not in ALLOWED_ENV:
            continue
        value = match[2]
        if value[:1] in ("'", '"'):
            if len(value) < 2 or value[-1] != value[0]:
                continue
            value = value[1:-1]
        else:
            value = value.split(" #", 1)[0].rstrip()
        if "\x00" not in value:
            values[match[1]] = value
    return values


@dataclass(frozen=True)
class AIConfig:
    key: str = field(default="", repr=False)
    free_tier_confirmed: bool = False
    text_model: str = "gemini-3.5-flash-lite"
    live_model: str = "gemini-3.8-live"

    @classmethod
    def from_env(cls, env_file: str | Path | None = None,
                 environ: Mapping[str, str] | None = None) -> "AIConfig":
        values = _local_values(Path(env_file) if env_file is not None else ROOT / ".env")
        exported = os.environ if environ is None else environ
        # Even an exported empty value overrides the file. Never alter os.environ.
        values.update({name: exported[name] for name in ALLOWED_ENV if name in exported})
        return cls(key=values.get("GEMINI_API_KEY", "").strip(),
                   free_tier_confirmed=values.get("AI_FREE_TIER_CONFIRMED", "") == "1",
                   text_model=values.get("GEMINI_TEXT_MODEL", "gemini-3.5-flash-lite").strip(),
                   live_model=values.get("GEMINI_LIVE_MODEL", "gemini-3.8-live").strip())
