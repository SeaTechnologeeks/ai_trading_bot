"""
ORIGINAL implementation of Market Structure Detection Module (BEFORE OPTIMIZATION).

Preserved for equivalence validation only. DO NOT modify - use this as the
behavioral reference for all before/after comparisons.

Current implementation repeatedly calculates:
    np.median(lows[max(0, i-lookback):min(len(lows), i+lookback+1)])
once per swing-high check AND once per swing-low check, inside the main loop.

Optimization goal: compute all rolling medians ONCE using vectorized operations,
while producing EXACTLY the same median values, swing-point classifications,
and downstream MarketStructure output.

Strict constraints preserved:
- Identical lookback (5 by default)
- Identical window boundaries [max(0, i-lookback):min(len, i+lookback+1)]
- Identical NumPy median semantics (np.median on slice)
- Identical NaN behavior (np.median propagates NaN)
- Identical floating-point outputs (within explicitly defined tolerance)
- Identical swing-point classifications (SWING_HIGH/SWING_LOW)
- Identical downstream MarketStructure output
"""

from __future__ import annotations

from enum import Enum, auto
from typing import Any, Dict, List, NamedTuple, Optional

import numpy as np

from ..types import TradeSide


class TrendDirection(Enum):
    """Trend direction enumeration."""
    BULLISH = auto()
    BEARISH = auto()
    NEUTRAL = auto()


class MarketStructure(NamedTuple):
    """Market structure snapshot."""
    direction: TrendDirection
    higher_highs: int  # count of consecutive higher highs
    higher_lows: int   # count of consecutive higher lows
    lower_highs: int   # count of consecutive lower highs
    lower_lows: int    # count of consecutive lower lows
    consolidation: bool
    consolidation_threshold: float  # % range for consolidation


class SwingPoint(Enum):
    """Swing point type."""
    SWING_HIGH = auto()
    SWING_LOW = auto()


class SwingPointResult(NamedTuple):
    """Result of swing point detection."""
    index: int
    price: float
    swing_type: SwingPoint
    strength: float  # how extreme relative to surrounding candles


def find_swing_points(
    highs: np.ndarray,
    lows: np.ndarray,
    lookback: int = 5,
    min_strength: float = 0.0
) -> List[SwingPointResult]:
    """Find swing highs and lows using fractal methodology.
    
    ORIGINAL IMPLEMENTATION (reference). This function is O(N) median calls
    where each median call creates a new array slice and recomputes the median
    from scratch. This is the behavioral baseline for equivalence validation.
    """
    highs = np.asarray(highs, dtype=float)
    lows = np.asarray(lows, dtype=float)
    swing_points = []
    
    for i in range(lookback, len(highs) - lookback):
        # Check for swing high
        is_high = True
        for j in range(1, lookback + 1):
            if highs[i] <= highs[i - j] or highs[i] <= highs[i + j]:
                is_high = False
                break
        
        if is_high and (highs[i] - np.median(lows[max(0, i-lookback):min(len(lows), i+lookback+1)])) >= min_strength:
            swing_points.append(SwingPointResult(
                index=i,
                price=highs[i],
                swing_type=SwingPoint.SWING_HIGH,
                strength=highs[i] - np.median(lows[max(0, i-lookback):min(len(lows), i+lookback+1)])
            ))
        
        # Check for swing low
        is_low = True
        for j in range(1, lookback + 1):
            if lows[i] >= lows[i - j] or lows[i] >= lows[i + j]:
                is_low = False
                break
        
        if is_low and (np.median(highs[max(0, i-lookback):min(len(highs), i+lookback+1)]) - lows[i]) >= min_strength:
            swing_points.append(SwingPointResult(
                index=i,
                price=lows[i],
                swing_type=SwingPoint.SWING_LOW,
                strength=np.median(highs[max(0, i-lookback):min(len(highs), i+lookback+1)]) - lows[i]
            ))
    
    return swing_points


def determine_trend_direction(
    swing_highs: List[SwingPointResult],
    swing_lows: List[SwingPointResult],
    lookback: int = 3
) -> TrendDirection:
    """Determine trend direction from swing points."""
    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return TrendDirection.NEUTRAL
    
    bullish_hh = all(
        swing_highs[i].price > swing_highs[i-1].price 
        for i in range(1, min(len(swing_highs), lookback + 1))
    )
    bullish_hl = all(
        swing_lows[i].price > swing_lows[i-1].price
        for i in range(1, min(len(swing_lows), lookback + 1))
    )
    bearish_hh = all(
        swing_highs[i].price < swing_highs[i-1].price
        for i in range(1, min(len(swing_highs), lookback + 1))
    )
    bearish_ll = all(
        swing_lows[i].price < swing_lows[i-1].price
        for i in range(1, min(len(swing_lows), lookback + 1))
    )
    
    if bullish_hh and bullish_hl:
        return TrendDirection.BULLISH
    elif bearish_hh and bearish_ll:
        return TrendDirection.BEARISH
    else:
        return TrendDirection.NEUTRAL


def detect_consolidation(
    highs: np.ndarray,
    lows: np.ndarray,
    lookback: int = 10,
    threshold_pct: float = 3.0
) -> bool:
    """Detect if market is in consolidation."""
    highs = np.asarray(highs, dtype=float)
    lows = np.asarray(lows, dtype=float)
    recent_highs = highs[-lookback:]
    recent_lows = lows[-lookback:]
    
    price_range = float(np.max(recent_highs) - np.min(recent_lows))
    median_price = float(np.median((recent_highs + recent_lows) / 2))
    
    if median_price == 0:
        return False
    
    range_pct = (price_range / median_price) * 100
    return bool(range_pct <= threshold_pct)


def get_market_structure(
    highs: np.ndarray,
    lows: np.ndarray,
    swing_lookback: int = 5,
    consolidation_threshold: float = 3.0,
    min_swing_strength: float = 0.0
) -> MarketStructure:
    """Get complete market structure analysis."""
    swing_points = find_swing_points(
        highs, lows, 
        lookback=swing_lookback,
        min_strength=min_swing_strength
    )
    
    swing_highs = [sp for sp in swing_points if sp.swing_type == SwingPoint.SWING_HIGH]
    swing_lows = [sp for sp in swing_points if sp.swing_type == SwingPoint.SWING_LOW]
    
    direction = determine_trend_direction(swing_highs, swing_lows)
    
    higher_highs = sum(1 for i in range(1, min(len(swing_highs), 4)) 
                       if swing_highs[i].price > swing_highs[i-1].price) if swing_highs else 0
    higher_lows = sum(1 for i in range(1, min(len(swing_lows), 4))
                      if swing_lows[i].price > swing_lows[i-1].price) if swing_lows else 0
    lower_highs = sum(1 for i in range(1, min(len(swing_highs), 4))
                      if swing_highs[i].price < swing_highs[i-1].price) if swing_highs else 0
    lower_lows = sum(1 for i in range(1, min(len(swing_lows), 4))
                     if swing_lows[i].price < swing_lows[i-1].price) if swing_lows else 0
    
    consolidation = detect_consolidation(
        highs, lows, 
        lookback=20,
        threshold_pct=consolidation_threshold
    )
    
    return MarketStructure(
        direction=direction,
        higher_highs=higher_highs,
        higher_lows=higher_lows,
        lower_highs=lower_highs,
        lower_lows=lower_lows,
        consolidation=consolidation,
        consolidation_threshold=consolidation_threshold
    )
