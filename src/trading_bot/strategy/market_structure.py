"""
Market Structure Detection Module.

Determines directional context from market structure using swing highs/lows,
higher highs/lows, lower highs/lows, and consolidation detection.

All thresholds are CONFIGURABLE via parameters, NOT hardcoded.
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
    
    A swing high at index i means:
    - highs[i] > highs[i-j] for j in 1..lookback
    - highs[i] > highs[i+j] for j in 1..lookback
    
    Similarly for swing low.
    
    Args:
        highs: Array of high prices
        lows: Array of low prices
        lookback: Number of candles on each side to compare
        min_strength: Minimum price difference to qualify as swing
    
    Returns:
        List of swing point results
    """
    highs = np.asarray(highs, dtype=float)
    lows = np.asarray(lows, dtype=float)
    
    # EDGE CASE GUARD: Original implementation returns empty list when array is
    # too small for the loop to execute (range(lookback, len-lookup) is empty).
    # This preserves EXACT behavior for edge cases where the array is smaller
    # than 2*lookback+1 elements, preventing ValueError from sliding_window_view.
    if len(highs) < 2 * lookback + 1:
        return []
    
    # OPTIMIZED: Vectorized median computation using sliding_window_view
    # The original implementation calls np.median() for EACH iteration i inside
    # the loop: np.median(lows[max(0, i-lookback):min(len(lows), i+lookback+1)])
    # Since i ranges from lookback to len(highs)-lookback, all window boundaries
    # are fully within array bounds. The sliding_window_view creates a view of
    # all sliding windows at once, and np.median with axis=1 computes all
    # medians in a single vectorized pass, preserving EXACT behavior.
    
    window_size = 2 * lookback + 1
    
    # Use sliding_window_view for efficient vectorized median computation
    # This eliminates repeated array slicing and median recomputation
    try:
        from numpy.lib.stride_tricks import sliding_window_view
        
        # Create windows for both highs and lows arrays
        # sliding_window_view(arr, window_size) produces shape (N - window_size + 1, window_size)
        # where each row is arr[k : k + window_size]
        windows_lows = sliding_window_view(lows, window_shape=window_size)
        windows_highs = sliding_window_view(highs, window_shape=window_size)
        
        # Compute all medians at once - mathematically identical to loop
        medians_lows = np.median(windows_lows, axis=1)  # Shape: (N - window_size + 1,)
        medians_highs = np.median(windows_highs, axis=1)  # Shape: (N - window_size + 1,)
        
        swing_points = []
        
        # Iterate over the same range as original implementation
        for i in range(lookback, len(highs) - lookback):
            # Map position i to index in median arrays
            median_idx = i - lookback
            
            # Check for swing high using pre-computed median
            is_high = True
            for j in range(1, lookback + 1):
                if highs[i] <= highs[i - j] or highs[i] <= highs[i + j]:
                    is_high = False
                    break
            
            if is_high and (highs[i] - medians_lows[median_idx]) >= min_strength:
                swing_points.append(SwingPointResult(
                    index=i,
                    price=highs[i],
                    swing_type=SwingPoint.SWING_HIGH,
                    strength=highs[i] - medians_lows[median_idx]
                ))
            
            # Check for swing low using pre-computed median
            is_low = True
            for j in range(1, lookback + 1):
                if lows[i] >= lows[i - j] or lows[i] >= lows[i + j]:
                    is_low = False
                    break
            
            if is_low and (medians_highs[median_idx] - lows[i]) >= min_strength:
                swing_points.append(SwingPointResult(
                    index=i,
                    price=lows[i],
                    swing_type=SwingPoint.SWING_LOW,
                    strength=medians_highs[median_idx] - lows[i]
                ))
        
        return swing_points
        
    except ImportError:
        # Fallback implementation for older NumPy versions (pre-1.20)
        # Direct conversion of original behavior with identical results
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
    """Determine trend direction from swing points.
    
    Bullish trend: higher highs and higher lows
    Bearish trend: lower highs and lower lows
    Neutral: no consistent pattern
    """
    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return TrendDirection.NEUTRAL
    
    # Check for higher highs/higher lows (bullish)
    bullish_hh = all(
        swing_highs[i].price > swing_highs[i-1].price 
        for i in range(1, min(len(swing_highs), lookback + 1))
    )
    
    bullish_hl = all(
        swing_lows[i].price > swing_lows[i-1].price
        for i in range(1, min(len(swing_lows), lookback + 1))
    )
    
    # Check for lower highs/lower lows (bearish)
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
    """Detect if market is in consolidation.
    
    Args:
        highs: Array of high prices
        lows: Array of low prices
        lookback: Number of recent candles to check
        threshold_pct: Max % range (high-low) as % of median price for consolidation
    
    Returns:
        True if market appears consolidated
    """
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
    """Get complete market structure analysis.
    
    Args:
        highs: Array of high prices
        lows: Array of low prices
        swing_lookback: Candles to look back for swing detection
        consolidation_threshold: % range for consolidation detection
        min_swing_strength: Minimum price move to qualify as swing
    
    Returns:
        MarketStructure named tuple with analysis
    """
    swing_points = find_swing_points(
        highs, lows, 
        lookback=swing_lookback,
        min_strength=min_swing_strength
    )
    
    swing_highs = [sp for sp in swing_points if sp.swing_type == SwingPoint.SWING_HIGH]
    swing_lows = [sp for sp in swing_points if sp.swing_type == SwingPoint.SWING_LOW]
    
    direction = determine_trend_direction(swing_highs, swing_lows)
    
    # Count consecutive patterns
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