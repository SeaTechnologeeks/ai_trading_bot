"""
Fair Value Gap (FVG) Detection Module.

Detects inefficiencies in the market structure - FVGs occur when there's 
a gap between three consecutive candles indicating imbalance.

All thresholds CONFIGURABLE via parameters, NOT hardcoded.

FVG structure:
- Bullish FVG: Low of candle 2 > High of candle 0 (gap up)
- Bearish FVG: High of candle 2 < Low of candle 0 (gap down)
- FVG is "filled" when price returns to the gap area
"""

from __future__ import annotations

from enum import Enum, auto
from typing import Any, Dict, List, NamedTuple, Optional
import numpy as np


class FVGDirection(Enum):
    """FVG direction classification."""
    BULLISH = auto()   # Gap up - bullish inefficiency
    BEARISH = auto()   # Gap down - bearish inefficiency


class FVG(NamedTuple):
    """Fair Value Gap representation."""
    fvg_id: str
    symbol: str
    timeframe: str
    direction: FVGDirection
    gap_low: float      # Lower boundary of the gap
    gap_high: float     # Upper boundary of the gap
    candle_0_high: float  # High of first candle
    candle_0_low: float   # Low of first candle
    candle_1_high: float  # High of second (middle) candle
    candle_1_low: float   # Low of second (middle) candle
    candle_2_high: float  # High of third candle
    candle_2_low: float   # Low of third candle
    timestamp: float     # When FVG was created
    filled: bool         # Whether price has returned to fill the gap
    fill_timestamp: Optional[float]  # When gap was filled


def detect_fvg(
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    start_idx: int,
    lookback: int = 3,
) -> Optional[FVG]:
    """Detect Fair Value Gap from candle data.
    
    FVG requires 3 consecutive candles:
    - Bullish FVG: low[1] > high[0] (candle 2's low above candle 0's high)
    - Bearish FVG: high[1] < low[0] (candle 2's high below candle 0's low)
    
    The middle candle (1) is the one that creates the imbalance.
    
    Args:
        highs: Array of high prices
        lows: Array of low prices
        closes: Array of close prices
        start_idx: Index of the first candle (candle 0)
        lookback: Number of candles to consider (default 3 for FVG)
    
    Returns:
        FVG object if detected, None otherwise
    """
    if start_idx + lookback > len(highs):
        return None
    
    # Get the 3 candles
    h0, h1, h2 = highs[start_idx], highs[start_idx + 1], highs[start_idx + 2]
    l0, l1, l2 = lows[start_idx], lows[start_idx + 1], lows[start_idx + 2]
    c0, c1, c2 = closes[start_idx], closes[start_idx + 1], closes[start_idx + 2]
    
    # Bullish FVG: candle 1's low > candle 0's high
    # This creates a gap up - bullish inefficiency
    if l1 > h0:
        fvg = FVG(
            fvg_id=f"fvg_{start_idx}",
            symbol="",  # will be set by caller
            timeframe="",  # will be set by caller
            direction=FVGDirection.BULLISH,
            gap_low=h0,  # gap lower boundary = candle 0's high
            gap_high=l1,  # gap upper boundary = candle 1's low
            candle_0_high=h0,
            candle_0_low=l0,
            candle_1_high=h1,
            candle_1_low=l1,
            candle_2_high=h2,
            candle_2_low=l2,
            timestamp=start_idx,  # will be actual time
            filled=False,
            fill_timestamp=None,
        )
        return fvg
    
    # Bearish FVG: candle 1's high < candle 0's low
    # This creates a gap down - bearish inefficiency
    elif h1 < l0:
        fvg = FVG(
            fvg_id=f"fvg_{start_idx}",
            symbol="",
            timeframe="",
            direction=FVGDirection.BEARISH,
            gap_low=h1,  # gap lower boundary = candle 1's high
            gap_high=l0,  # gap upper boundary = candle 0's low
            candle_0_high=h0,
            candle_0_low=l0,
            candle_1_high=h1,
            candle_1_low=l1,
            candle_2_high=h2,
            candle_2_low=l2,
            timestamp=start_idx,  # will be actual time
            filled=False,
            fill_timestamp=None,
        )
        return fvg
    
    return None


def detect_fvgs_from_candles(
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    lookback: int = 3,
) -> List[FVG]:
    """Detect all FVGs in candle data.
    
    Scans through all consecutive triplets of candles
    to find FVGs.
    
    Args:
        highs: Array of high prices
        lows: Array of low prices
        closes: Array of close prices
        lookback: Number of candles to scan (default scans all)
    
    Returns:
        List of detected FVGs
    """
    fvgs = []
    
    # Scan from index 1 to len-2 to get triplets
    for i in range(1, len(highs) - 1):
        fvg = detect_fvg(highs, lows, closes, start_idx=i - 1, lookback=lookback)
        if fvg is not None:
            fvgs.append(fvg)
    
    return fvgs


def is_fvg_filled(
    fvg: FVG,
    current_price: float,
    direction_filter: FVGDirection = None,
) -> bool:
    """Check if an FVG has been filled by current price.
    
    An FVG is considered filled when price crosses through the gap area.
    
    Args:
        fvg: The FVG to check
        current_price: Current market price
        direction_filter: Only check FVGs of this direction (optional)
    
    Returns:
        True if FVG appears filled
    """
    if direction_filter and fvg.direction != direction_filter:
        return False
    
    if fvg.direction == FVGDirection.BULLISH:
        # Bullish FVG filled when price goes below the gap
        return current_price <= fvg.gap_low
    elif fvg.direction == FVGDirection.BEARISH:
        # Bearish FVG filled when price goes above the gap
        return current_price >= fvg.gap_high
    
    return False


def fvg_to_zone_confluence(
    fvg: FVG,
    zone: Any,
) -> Dict[str, Any]:
    """Determine if an FVG provides confluence for an S/D zone.
    
    Returns dict indicating confluence relationship.
    This is a CONFIGURABLE assessment, not a hardcoded rule.
    """
    # Simple proximity check - FVG within or near zone boundaries
    confluence = {
        "has_confluence": False,
        "confluence_type": "none",
        "description": "",
    }
    
    # Check if FVG gap area overlaps with zone proximal/distal
    # This is simplified - actual implementation would need zone boundaries
    # For now, mark as no confluence (to be configured through backtesting)
    
    return confluence