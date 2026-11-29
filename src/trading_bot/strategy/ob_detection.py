"""
Order Block (OB) Detection Module.

ARCHITECTURE STATUS: INTERFACE DEFINED — DETECTION LOGIC NOT IMPLEMENTED.

Per STRATEGY_SPEC.md, Order Block detection is listed as a separate
architecture layer ("FVG / ORDER BLOCK"), and the backtesting requirements
specify logging "Order Block present/absent" per setup.

However, the specification does NOT mechanically define:
- What distinguishes a valid OB from market noise
- The candle count / pattern criteria for OB formation
- How OB boundaries are calculated
- Whether OBs are integrated into the S/D zone system or separate
- Priority rules when both OB and S/D/FVG exist at the same location

These are explicitly marked as [UNDEFINED_RULE] in STRATEGY_SPEC.md and
must be defined through backtesting, NOT invented here.

This module provides:
1. The canonical OrderBlock type (parallel to FVG for consistency)
2. A documented detect_order_blocks() interface stub
3. Helper functions (is_ob_filled, ob_to_zone_confluence) as documented stubs
4. Clear markers for every rule that requires Bafo's definition

DO NOT use detect_order_blocks() for trading decisions until the
detection criteria have been explicitly defined and approved.
"""

from __future__ import annotations

from enum import Enum, auto
from typing import Any, Dict, List, NamedTuple, Optional

import numpy as np


class OrderBlockDirection(Enum):
    """Order Block direction classification.

    BULLISH OB: buying pressure area where institutional orders are
                expected to push price upward
    BEARISH OB: selling pressure area where institutional orders are
                expected to push price downward
    """
    BULLISH = auto()
    BEARISH = auto()


class OrderBlock(NamedTuple):
    """Order Block representation.

    STRUCTURE PARALLEL TO FVG for consistency across the confluence layer.
    All fields are deterministic and derived from candle data.

    NOTE: The detection criteria for WHAT constitutes a valid Order Block
    is UNDEFINED per STRATEGY_SPEC.md. This type defines the OUTPUT shape
    only — the detection logic is a documented stub.
    """
    ob_id: str
    symbol: str
    timeframe: str
    direction: OrderBlockDirection
    ob_low: float          # Lower boundary of the OB range
    ob_high: float         # Upper boundary of the OB range
    candle_0_high: float   # High of first candle in OB formation
    candle_0_low: float    # Low of first candle in OB formation
    candle_1_high: float   # High of second candle in OB formation
    candle_1_low: float    # Low of second candle in OB formation
    timestamp: float       # When OB was created (candle index)
    filled: bool           # Whether price has returned to fill the OB
    fill_timestamp: Optional[float]  # When OB was filled


class OrderBlockResult(NamedTuple):
    """Result of Order Block detection operation."""
    order_blocks: List[OrderBlock]
    detection_timestamp: float
    lookback_used: int
    candles_scanned: int


# ---------------------------------------------------------------------------
# UNDEFINED_RULES — Detection criteria NOT defined by STRATEGY_SPEC.md
# ---------------------------------------------------------------------------
#
# The following rules are REQUIRED for a complete OB detection implementation
# but are NOT specified. They are marked here so Bafo can define them
# explicitly rather than having them invented:
#
# UNDEFINED_RULE #1: OB formation candle pattern
#   - How many consecutive candles define an OB? (2? 3?)
#   - What close-to-range relationship triggers an OB?
#   - Common (NOT approved) patterns: 2-candle breakout, 3-candle engulfing
#
# UNDEFINED_RULE #2: OB boundary calculation
#   - Is the OB range the first candle's high/low? The body? The wick?
#   - Should the range include or exclude the breakout candle?
#
# UNDEFINED_RULE #3: Minimum OB strength / volume filter
#   - What departure move (in ATR or %) qualifies as a valid OB?
#   - Should weak consolidations be excluded?
#
# UNDEFINED_RULE #4: OB priority vs S/D zone vs FVG
#   - When an OB overlaps an S/D zone, which takes precedence?
#   - Should OBs that coincide with FVGs be treated differently?
#
# UNDEFINED_RULE #5: OB integration with S/D zone system
#   - Should OBs be separate objects or embedded into SupplyDemandZone?
#   - Currently: SupplyDemandZone has ob_present: bool field
#
# ---------------------------------------------------------------------------


def detect_order_blocks(
    highs: np.ndarray,
    lows: np.ndarray,
    opens: np.ndarray,
    closes: np.ndarray,
    symbol: str = "UNKNOWN",
    timeframe: str = "UNKNOWN",
    lookback: int = 50,
    detection_index: Optional[int] = None,
) -> OrderBlockResult:
    """DETECT ORDER BLOCKS — STUB INTERFACE.

    THIS FUNCTION IS A DOCUMENTED STUB. It does NOT implement Order Block
    detection because the detection criteria are UNDEFINED per STRATEGY_SPEC.md.

    The function signature and return type are defined so that the
    integration layer (EntryConfirmation, backtester) can reference this
    interface. Once Bafo defines the OB detection rules, the implementation
    can be filled in without changing the interface.

    Args:
        highs: Array of high prices (must be 1D float array)
        lows: Array of low prices (must be 1D float array)
        opens: Array of open prices (must be 1D float array)
        closes: Array of close prices (must be 1D float array)
        symbol: Instrument symbol (e.g., "XAUUSD")
        timeframe: Timeframe string (e.g., "M15", "H1")
        lookback: Maximum number of candles to scan
        detection_index: If provided, only candles up to this index are
                         considered available (look-ahead protection).
                         If None, uses len(highs) - 1.

    Returns:
        OrderBlockResult with empty order_blocks list.

    Raises:
        ValueError: If input arrays have inconsistent lengths or are empty.
    """
    # --- Input validation (deterministic, no detection logic) ---
    n = len(highs)
    if n == 0:
        raise ValueError("Input arrays must not be empty")
    if not (len(lows) == n and len(opens) == n and len(closes) == n):
        raise ValueError(
            f"Inconsistent array lengths: highs={n}, "
            f"lows={len(lows)}, opens={len(opens)}, closes={len(closes)}"
        )

    # --- Look-ahead protection ---
    # Only candles up to detection_index (or the last complete candle)
    # are considered available at decision time.
    if detection_index is None:
        effective_end = n - 1  # exclude the currently-forming candle
    else:
        effective_end = min(detection_index, n - 1)

    if effective_end < 1:
        # Not enough candles for any OB pattern (even the simplest 2-candle)
        return OrderBlockResult(
            order_blocks=[],
            detection_timestamp=float(closes[effective_end]) if effective_end >= 0 else 0.0,
            lookback_used=0,
            candles_scanned=0,
        )

    # --- STUB: Detection logic not implemented ---
    # Per STRATEGY_SPEC.md [UNDEFINED_RULE] Order Block detection criteria,
    # the formation pattern, boundary calculation, and strength thresholds
    # are NOT defined. Returning empty results rather than inventing rules.
    #
    # TODO: Implement once Bafo defines:
    #   - OB formation candle pattern (UNDEFINED_RULE #1)
    #   - OB boundary calculation (UNDEFINED_RULE #2)
    #   - Minimum OB strength filter (UNDEFINED_RULE #3)

    return OrderBlockResult(
        order_blocks=[],
        detection_timestamp=float(closes[effective_end]),
        lookback_used=min(lookback, effective_end),
        candles_scanned=effective_end,
    )


def is_ob_filled(
    ob: OrderBlock,
    current_price: float,
) -> bool:
    """Check if an Order Block has been filled by current price.

    An OB is considered filled when price crosses through the OB range.
    This is a deterministic helper — the fill detection logic itself
    is straightforward; what's UNDEFINED is whether "filled" should
    invalidate the OB or trigger a retest opportunity.

    Args:
        ob: The OrderBlock to check
        current_price: Current market price

    Returns:
        True if price has crossed through the OB range
    """
    if ob.direction == OrderBlockDirection.BULLISH:
        # Bullish OB filled when price goes below the OB range
        return current_price < ob.ob_low
    elif ob.direction == OrderBlockDirection.BEARISH:
        # Bearish OB filled when price goes above the OB range
        return current_price > ob.ob_high
    return False


def ob_to_zone_confluence(
    ob: OrderBlock,
    zone: Any,
) -> Dict[str, Any]:
    """Determine if an Order Block provides confluence for an S/D zone.

    Returns dict indicating confluence relationship.
    This is a CONFIGURABLE assessment, not a hardcoded rule.

    NOTE: The confluence SCORING (how much weight an OB overlapping
    a zone contributes) is UNDEFINED per STRATEGY_SPEC.md. This function
    returns a binary overlap indicator only.

    [UNDEFINED_RULE: OB confluence scoring]
    - What weight does OB confluence carry vs FVG confluence vs zone quality?
    - Does OB confluence at the same location as FVG confluence stack or cap?
    """
    confluence: Dict[str, Any] = {
        "has_confluence": False,
        "confluence_type": "none",
        "description": "",
    }

    # Check if OB range overlaps with zone proximal/distal range
    if hasattr(zone, 'proximal') and hasattr(zone, 'distal'):
        zone_low = min(zone.proximal, zone.distal)
        zone_high = max(zone.proximal, zone.distal)
        ob_low = min(ob.ob_low, ob.ob_high)
        ob_high = max(ob.ob_low, ob.ob_high)

        # Simple overlap check
        if ob_high >= zone_low and ob_low <= zone_high:
            overlap = min(ob_high, zone_high) - max(ob_low, zone_low)
            zone_range = zone_high - zone_low
            if zone_range > 0:
                overlap_pct = overlap / zone_range
                confluence["has_confluence"] = True
                confluence["confluence_type"] = "overlap"
                confluence["overlap_pct"] = overlap_pct
                confluence["description"] = (
                    f"OB ({ob.ob_id}) overlaps zone by {overlap_pct:.1%}"
                )

    return confluence


# Version/tracking
__version__ = "1.0.0-stub"
__undefined_rules__ = {
    "ob_formation_pattern": "UNDEFINED_RULE #1 — candle pattern not specified",
    "ob_boundary_calculation": "UNDEFINED_RULE #2 — range calculation not specified",
    "ob_strength_threshold": "UNDEFINED_RULE #3 — minimum strength not specified",
    "ob_priority_vs_fvg_sd": "UNDEFINED_RULE #4 — priority rules not specified",
    "ob_integration_with_zones": "UNDEFINED_RULE #5 — integration approach not specified",
    "ob_confluence_scoring": "UNDEFINED_RULE — confluence weight not specified",
}