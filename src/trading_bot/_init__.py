"""
Core settings module - preserves existing configuration.
Environment variables are loaded from .env file.
MT5 credentials should NEVER be hardcoded.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Final

# ---------------------------------------------------------------------------
# Base paths
# ---------------------------------------------------------------------------
BASE_DIR: Final[Path] = Path(__file__).resolve().parent.parent
ENV_PATH: Final[Path] = BASE_DIR / ".env"

# ---------------------------------------------------------------------------
# Trading configuration (from environment, never hardcoded)
# ---------------------------------------------------------------------------

TRADING_MODE: Final[str] = os.getenv("TRADING_MODE", "DEMO")
TRADING_ENABLED: Final[bool] = os.getenv("TRADING_ENABLED", "false").lower() == "true"
MAX_DAILY_LOSS: Final[float] = float(os.getenv("MAX_DAILY_LOSS", "1000.0"))
MAX_POSITION_SIZE: Final[float] = float(os.getenv("MAX_POSITION_SIZE", "100.0"))
RISK_ENGINE_ENABLED: Final[bool] = os.getenv("RISK_ENGINE_ENABLED", "true").lower() == "true"

# Derived: enforce DEMO mode overrides
if TRADING_MODE == "DEMO":
    TRADING_ENABLED = False

# MT5 connection settings (from environment - never committed to source)
MT5_LOGIN: str = os.getenv("MT5_LOGIN", "")
MT5_PASSWORD: str = os.getenv("MT5_PASSWORD", "")
MT5_SERVER: str = os.getenv("MT5_SERVER", "")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
LOG_DIR: Final[Path] = BASE_DIR / "logs"
DATA_DIR: Final[Path] = BASE_DIR / "data"

# ---------------------------------------------------------------------------
# Risk controls exports
# ---------------------------------------------------------------------------
from .risk_controls import validate_signal  # noqa: F401

# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate() -> list[str]:
    """Validate settings and return list of warnings/errors."""
    issues: list[str] = []

    if TRADING_MODE not in ("DEMO", "LIVE", "PAPER"):
        issues.append(f"Invalid TRADING_MODE: {TRADING_MODE!r}")

    if MAX_DAILY_LOSS <= 0:
        issues.append(f"MAX_DAILY_LOSS must be positive: {MAX_DAILY_LOSS!r}")

    if MAX_POSITION_SIZE <= 0:
        issues.append(f"MAX_POSITION_SIZE must be positive: {MAX_POSITION_SIZE!r}")

    if TRADING_MODE == "DEMO" and TRADING_ENABLED:
        issues.append("DEMO mode cannot have TRADING_ENABLED=true")

    return issues