"""
Settings - Environment configuration loaded from .env file.
"""

from __future__ import annotations

import os
from typing import Final


# ---------------------------------------------------------------------------
# Defaults (can be overridden via .env or environment)
# ---------------------------------------------------------------------------

TRADING_MODE: Final[str] = os.getenv("TRADING_MODE", "DEMO")
TRADING_ENABLED: Final[bool] = os.getenv("TRADING_ENABLED", "false").lower() == "true"
MAX_DAILY_LOSS: Final[float] = float(os.getenv("MAX_DAILY_LOSS", "1000.0"))
MAX_POSITION_SIZE: Final[float] = float(os.getenv("MAX_POSITION_SIZE", "100.0"))
RISK_ENGINE_ENABLED: Final[bool] = os.getenv("RISK_ENGINE_ENABLED", "true").lower() == "true"

# Derived: enforce DEMO mode overrides
if TRADING_MODE == "DEMO":
    TRADING_ENABLED = False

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