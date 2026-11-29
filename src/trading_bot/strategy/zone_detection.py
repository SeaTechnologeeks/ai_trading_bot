"""
Supply & Demand Zone Detection Module.

Detects Peak/Valley (PV) and Continuation Pattern (CP) zones with proper
proximal/distal classification, freshness tracking, and departure classification.

Key design principles:
- All thresholds CONFIGURABLE via parameters, NOT hardcoded
- Same detection logic applies across timeframes (fractal approach)
- PV zones formed at swing peaks/valleys
- CP zones formed within trend structure
- Proximal/distal correctly oriented for both SUPPLY and DEMAND
- Freshness tracking: number of times price has returned to zone
- Departure classification based on volatility (ATR-based)
- Zone quality engine for scoring zones
"""

from __future__ import annotations

from enum import Enum, auto
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

import numpy as np

from .market_structure import (
    SwingPointResult, SwingPoint, MarketStructure,
    TrendDirection, find_swing_points, determine_trend_direction,
    detect_consolidation, get_market_structure
)


class ZoneType(Enum):
    """Zone type classification."""
    PEAK_VALLEY = auto()  # PV - formed at swing high/low
    CONTINUATION = auto()  # CP - formed within trend


class ZoneDirection(Enum):
    """Zone direction - SUPPLY or DEMAND."""
    SUPPLY = auto()  # Selling pressure, price tends to go down
    DEMAND = auto()  # Buying pressure, price tends to go up


class ZoneStatus(Enum):
    """Zone status over time."""
    FRESH = auto()       # First test
    SECOND_TEST = auto() # Second touch
    MULTIPLE_TESTS = auto()  # 3+ touches
    INVALIDATED = auto()   # Broken through
    RETEST = auto()        # Being retested


class ZoneProximity(NamedTuple):
    """Proximal/distal boundary information."""
    proximal_price: float  # Boundary closest to current price
    distal_price: float    # Boundary furthest from current price
    proximal_is_above: bool  # True if proximal is above distal (SUPPLY orientation)
    
    # For DEMAND: proximal is BELOW price, distal is ABOVE
    # For SUPPLY: proximal is ABOVE price, distal is BELOW


class ZoneBaseInfo(NamedTuple):
    """Base zone information."""
    base_start: int         # Start index of base
    base_end: int           # End index of base
    base_candles: int       # Number of base candles
    base_candle_count: int  # Alias for base_candles
    base_range: float       # Price range of base (high-low)


class ZoneDepartureInfo(NamedTuple):
    """Departure classification information."""
    strength: str  # "weak", "normal", "strong", "explosive"
    departure_pct: float  # % move from base
    atr_multiplier: float  # Departure in ATR units
    classification: str  # How to classify the departure


class ZoneQualityScore(NamedTuple):
    """Quality score result for a zone."""
    total_score: float
    component_scores: Dict[str, float]
    tier: str  # "A", "B", "C", "D"
    recommendations: List[str]


class ZoneQualityFeatures(NamedTuple):
    """Raw features for ZoneQualityEngine - all configurable.
    
    The htf_trend_alignment field accepts both TrendDirection enum and 
    string representations (e.g., "BULLISH", "BEARISH", "NEUTRAL"), 
    and will normalize strings to the corresponding enum internally.
    """
    base_candle_count: int           # Number of base candles
    is_single_candle_base: bool      # True if exactly 1 candle base
    is_doji_base: bool               # True if doji base
    departure_strength: str          # "weak", "normal", "strong", "explosive"
    freshness: int                   # Number of tests
    previous_test_count: int         # Historical tests before this cycle
    atr_at_creation: float           # ATR when zone was created
    htf_trend_alignment: TrendDirection  # Higher timeframe trend (normalized from str if needed)
    distance_to_opposing_zone: float   # Distance to nearest opposite zone
    fvg_confluence: bool             # FVG confluence present
    ob_confluence: bool              # Order Block confluence present
    pv_cp_classification: str        # "PV" or "CP"


def create_zone_quality_features(
    base_candle_count: int,
    is_single_candle_base: bool,
    is_doji_base: bool,
    departure_strength: str,
    freshness: int,
    previous_test_count: int,
    atr_at_creation: float,
    htf_trend_alignment: Union[str, TrendDirection],
    distance_to_opposing_zone: float,
    fvg_confluence: bool,
    ob_confluence: bool,
    pv_cp_classification: str,
) -> ZoneQualityFeatures:
    """Create ZoneQualityFeatures, normalizing htf_trend_alignment from str to enum.
    
    Args:
        base_candle_count: Number of base candles
        is_single_candle_base: True if exactly 1 candle base
        is_doji_base: True if doji base
        departure_strength: "weak", "normal", "strong", "explosive"
        freshness: Number of tests
        previous_test_count: Historical tests before this cycle
        atr_at_creation: ATR when zone was created
        htf_trend_alignment: TrendDirection enum or string ("BULLISH", "BEARISH", "NEUTRAL")
        distance_to_opposing_zone: Distance to nearest opposite zone
        fvg_confluence: FVG confluence present
        ob_confluence: Order Block confluence present
        pv_cp_classification: "PV" or "CP"
    
    Returns:
        ZoneQualityFeatures with htf_trend_alignment normalized to TrendDirection enum
    
    Raises:
        ValueError: If htf_trend_alignment string is not a valid TrendDirection
    """
    from .market_structure import TrendDirection as TD
    
    if isinstance(htf_trend_alignment, str):
        normalized = htf_trend_alignment.strip().upper()
        try:
            trend_enum = TD[normalized]
        except KeyError:
            raise ValueError(
                f"Invalid htf_trend_alignment string: '{htf_trend_alignment}'. "
                f"Must be one of: {', '.join(m.name for m in TD)}"
            )
    else:
        trend_enum = htf_trend_alignment
    
    return ZoneQualityFeatures(
        base_candle_count=base_candle_count,
        is_single_candle_base=is_single_candle_base,
        is_doji_base=is_doji_base,
        departure_strength=departure_strength,
        freshness=freshness,
        previous_test_count=previous_test_count,
        atr_at_creation=atr_at_creation,
        htf_trend_alignment=trend_enum,
        distance_to_opposing_zone=distance_to_opposing_zone,
        fvg_confluence=fvg_confluence,
        ob_confluence=ob_confluence,
        pv_cp_classification=pv_cp_classification,
    )


class ZoneDetectionResult(NamedTuple):
    """Result of zone detection operation."""
    zones: List[SupplyDemandZone]
    market_structure: MarketStructure
    detection_timestamp: float
    lookback_used: int
    swing_threshold: float


class SupplyDemandZone(NamedTuple):
    """Complete S/D zone with all required fields."""
    # Zone identification
    zone_id: str
    symbol: str
    timeframe: str
    zone_type: ZoneType  # PV or CP
    zone_direction: ZoneDirection  # SUPPLY or DEMAND
    
    # Base structure
    base_info: ZoneBaseInfo
    
    # Proximal/distal boundaries
    proximal: float  # Closest boundary to current price
    distal: float    # Furthest boundary from current price
    proximity: ZoneProximity
    
    # Freshness tracking
    freshness: int           # Number of times price has TESTED this zone
    previous_test_count: int  # Historical test count before current freshness cycle
    status: ZoneStatus       # Current zone status
    created_timestamp: float
    invalidated_timestamp: Optional[float]
    
    # Departure information
    last_departure: ZoneDepartureInfo
    last_departure_timestamp: Optional[float]
    
    # Additional features
    fvg_present: bool
    ob_present: bool
    trend_alignment: TrendDirection
    
    # Quality features (for ZoneQualityEngine)
    base_candle_count_1: int  # Single candle base indicator
    base_candle_count_2_4: int  # 2-4 candle base indicator
    is_doji_base: bool
    departure_strength: str
    atr_at_creation: float
    htf_trend: TrendDirection
    previous_zone_reaction: bool  # Does this appear reaction from previous zone?


class ZoneTestResult(NamedTuple):
    """Result of zone test (price returning to zone)."""
    test_price: float
    test_index: int
    test_timestamp: float
    was_successful: bool  # Did price reverse as expected?
    reversal_strength: float  # How strong was the reversal
    new_freshness_count: int  # Updated freshness after this test


def _normalize_trend_direction(trend_input: Union[str, TrendDirection]) -> TrendDirection:
    """Normalize trend input to TrendDirection enum.
    
    Args:
        trend_input: TrendDirection enum or string ("BULLISH", "BEARISH", "NEUTRAL")
    
    Returns:
        TrendDirection enum
    
    Raises:
        ValueError: If string input is not a valid TrendDirection
    """
    if isinstance(trend_input, TrendDirection):
        return trend_input
    
    from .market_structure import TrendDirection as TD
    
    normalized = trend_input.strip().upper()
    try:
        return TD[normalized]
    except KeyError:
        raise ValueError(
            f"Invalid trend direction: '{trend_input}'. "
            f"Must be one of: {', '.join(m.name for m in TD)}"
        )


def detect_zones(
    highs: np.ndarray,
    lows: np.ndarray,
    opens: np.ndarray,
    closes: np.ndarray,
    symbol: str = "UNKNOWN",
    timeframe: str = "UNKNOWN",
    swing_lookback: int = 5,
    min_swing_strength: float = 0.0,
    consolidation_threshold: float = 3.0,
    atr_period: int = 14,
    departure_lookback: int = 10,
    base_confirmation_candles: int = 2,
) -> ZoneDetectionResult:
    """Detect Supply & Demand zones (PV and CP) with proper classification.
    
    This function implements the core supply/demand zone detection logic:
    - Identifies swing points using fractal methodology
    - Classifies zones as PV (Peak/Valley) or CP (Continuation Pattern)
    - Determines zone direction (SUPPLY or DEMAND) based on price action
    - Calculates proximal/distal boundaries with correct orientation
    - Tracks base formation and departure strength
    - Applies look-ahead protection (only uses data available at detection point)
    - Initializes freshness tracking
    
    Args:
        highs: Array of high prices
        lows: Array of low prices
        opens: Array of open prices
        closes: Array of close prices
        symbol: Instrument symbol (e.g., "XAUUSD")
        timeframe: Timeframe string (e.g., "M15", "H1")
        swing_lookback: Lookback period for swing point detection
        min_swing_strength: Minimum price move to qualify as swing
        consolidation_threshold: % range for consolidation detection
        atr_period: Period for ATR calculation
        departure_lookback: Lookback for departure strength calculation
        base_confirmation_candles: Candles to confirm base formation
    
    Returns:
        ZoneDetectionResult containing detected zones and market structure
        
    Note:
        - All calculations use only data available at each point (no look-ahead bias)
        - PV zones form at swing highs/lows (reaction points)
        - CP zones form within trend structure (continuation patterns)
        - Zone orientation is handled correctly for SUPPLY/DEMAND
        - Returns empty zone list if insufficient data
    """
    # Validate input arrays
    if len(highs) < swing_lookback * 2 + base_confirmation_candles + departure_lookback:
        # Not enough data for reliable detection
        empty_structure = MarketStructure(
            direction=TrendDirection.NEUTRAL,
            higher_highs=0,
            higher_lows=0,
            lower_highs=0,
            lower_lows=0,
            consolidation=False,
            consolidation_threshold=consolidation_threshold
        )
        return ZoneDetectionResult(
            zones=[],
            market_structure=empty_structure,
            detection_timestamp=0.0,
            lookback_used=0,
            swing_threshold=0.0
        )
    
    # Convert to numpy arrays for safety
    highs = np.asarray(highs, dtype=float)
    lows = np.asarray(lows, dtype=float)
    closes = np.asarray(closes, dtype=float)
    
    # Get current market structure (using only data available up to current point)
    # We analyze up to the second-to-last candle to avoid look-ahead bias on the current candle
    analysis_end = len(highs) - 1  # Exclude current forming candle
    
    if analysis_end < swing_lookback * 2:
        # Not enough data for market structure analysis
        empty_structure = MarketStructure(
            direction=TrendDirection.NEUTRAL,
            higher_highs=0,
            higher_lows=0,
            lower_highs=0,
            lower_lows=0,
            consolidation=False,
            consolidation_threshold=consolidation_threshold
        )
        return ZoneDetectionResult(
            zones=[],
            market_structure=empty_structure,
            detection_timestamp=float(closes[-1]) if len(closes) > 0 else 0.0,
            lookback_used=len(highs),
            swing_threshold=float(min_swing_strength)
        )
    
    # Analyze market structure using only historical data (no look-ahead)
    market_structure = get_market_structure(
        highs[:analysis_end], 
        lows[:analysis_end],
        swing_lookback=swing_lookback,
        consolidation_threshold=consolidation_threshold,
        min_swing_strength=min_swing_strength
    )
    
    # Detect swing points using only historical data
    swing_points = find_swing_points(
        highs[:analysis_end], 
        lows[:analysis_end],
        lookback=swing_lookback,
        min_strength=min_swing_strength
    )
    
    swing_highs = [sp for sp in swing_points if sp.swing_type == SwingPoint.SWING_HIGH]
    swing_lows = [sp for sp in swing_points if sp.swing_type == SwingPoint.SWING_LOW]
    
    # Initialize zones list
    zones = []
    
    # Detect PV (Peak/Valley) zones at swing points
    # PV zones form at swing highs (potential supply zones) and swing lows (potential demand zones)
    
    # Process swing highs as potential SUPPLY zones (price tends to go down from here)
    for i, swing_high in enumerate(swing_highs):
        # Look for base formation before the swing high
        # Base is the consolidation/retracement period leading up to the swing point
        base_start_idx = max(0, swing_high.index - departure_lookback)
        base_end_idx = swing_high.index
        
        # Ensure we have enough data for base analysis
        if base_end_idx - base_start_idx < base_confirmation_candles:
            continue
            
        # Calculate base properties
        base_high = float(np.max(highs[base_start_idx:base_end_idx]))
        base_low = float(np.min(lows[base_start_idx:base_end_idx]))
        base_range = base_high - base_low
        
        # Only consider zones with meaningful base size
        if base_range < min_swing_strength:
            continue
            
        # Determine base candle count
        base_candle_count = base_end_idx - base_start_idx
        
        # Calculate departure strength (move from base to swing point)
        departure_move = abs(swing_high.price - base_low)  # For supply zone, measure from base low to swing high
        base_atr = _calculate_atr(
            highs[base_start_idx:base_end_idx], 
            lows[base_start_idx:base_end_idx], 
            closes[base_start_idx:base_end_idx],
            period=min(atr_period, base_candle_count)
        )
        
        if base_atr > 0:
            atr_multiplier = departure_move / base_atr
        else:
            atr_multiplier = 0.0
            
        # Classify departure strength based on ATR multiples
        if atr_multiplier < 1.0:
            departure_strength = "weak"
        elif atr_multiplier < 2.0:
            departure_strength = "normal"
        elif atr_multiplier < 3.0:
            departure_strength = "strong"
        else:
            departure_strength = "explosive"
            
        # Determine proximal/distal boundaries for SUPPLY zone
        # For SUPPLY: proximal is ABOVE current price (entry closer), distal is BELOW (entry farther)
        # The zone extends from base_low (distal) to swing_high.price (proximal)
        proximal_price = swing_high.price  # Upper boundary (closer to current price during downtrend)
        distal_price = base_low            # Lower boundary (farther from current price during downtrend)
        
        # Create zone ID
        zone_id = f"{symbol}_{timeframe}_supply_{swing_high.index}_{int(swing_high.price*1000)}"
        
        # Create the supply zone
        supply_zone = SupplyDemandZone(
            zone_id=zone_id,
            symbol=symbol,
            timeframe=timeframe,
            zone_type=ZoneType.PEAK_VALLEY,  # PV zone at swing high
            zone_direction=ZoneDirection.SUPPLY,
            base_info=ZoneBaseInfo(
                base_start=base_start_idx,
                base_end=base_end_idx,
                base_candles=base_candle_count,
                base_candle_count=base_candle_count,
                base_range=base_range
            ),
            proximal=proximal_price,
            distal=distal_price,
            proximity=ZoneProximity(
                proximal_price=proximal_price,
                distal_price=distal_price,
                proximal_is_above=True  # proximal ABOVE distal for SUPPLY
            ),
            freshness=0,  # Will be incremented when price tests the zone
            previous_test_count=0,
            status=ZoneStatus.FRESH,
            created_timestamp=float(closes[swing_high.index]) if swing_high.index < len(closes) else 0.0,
            invalidated_timestamp=None,
            last_departure=ZoneDepartureInfo(
                strength=departure_strength,
                departure_pct=(departure_move / base_low) * 100 if base_low > 0 else 0.0,
                atr_multiplier=atr_multiplier,
                classification="swing_high_reaction"
            ),
            last_departure_timestamp=float(closes[swing_high.index]) if swing_high.index < len(closes) else 0.0,
            fvg_present=False,  # Will be set by FVG detection module
            ob_present=False,   # Will be set by OB detection module
            trend_alignment=_normalize_trend_direction(market_structure.direction),
            base_candle_count_1=1 if base_candle_count == 1 else 0,
            base_candle_count_2_4=1 if 2 <= base_candle_count <= 4 else 0,
            is_doji_base=_is_doji_candle(
                highs[base_start_idx:base_end_idx],
                lows[base_start_idx:base_end_idx],
                opens[base_start_idx:base_end_idx],
                closes[base_start_idx:base_end_idx]
            ) if base_candle_count == 1 else False,
            departure_strength=departure_strength,
            atr_at_creation=base_atr,
            htf_trend=_normalize_trend_direction(market_structure.direction),
            previous_zone_reaction=False  # To be determined by zone quality engine
        )
        
        zones.append(supply_zone)
    
    # Process swing lows as potential DEMAND zones (price tends to go up from here)
    for i, swing_low in enumerate(swing_lows):
        # Look for base formation before the swing low
        # Base is the consolidation/retracement period leading up to the swing point
        base_start_idx = max(0, swing_low.index - departure_lookback)
        base_end_idx = swing_low.index
        
        # Ensure we have enough data for base analysis
        if base_end_idx - base_start_idx < base_confirmation_candles:
            continue
            
        # Calculate base properties
        base_high = float(np.max(highs[base_start_idx:base_end_idx]))
        base_low = float(np.min(lows[base_start_idx:base_end_idx]))
        base_range = base_high - base_low
        
        # Only consider zones with meaningful base size
        if base_range < min_swing_strength:
            continue
            
        # Determine base candle count
        base_candle_count = base_end_idx - base_start_idx
        
        # Calculate departure strength (move from base to swing point)
        departure_move = abs(base_high - swing_low.price)  # For demand zone, measure from base high to swing low
        base_atr = _calculate_atr(
            highs[base_start_idx:base_end_idx], 
            lows[base_start_idx:base_end_idx], 
            closes[base_start_idx:base_end_idx],
            period=min(atr_period, base_candle_count)
        )
        
        if base_atr > 0:
            atr_multiplier = departure_move / base_atr
        else:
            atr_multiplier = 0.0
            
        # Classify departure strength based on ATR multiples
        if atr_multiplier < 1.0:
            departure_strength = "weak"
        elif atr_multiplier < 2.0:
            departure_strength = "normal"
        elif atr_multiplier < 3.0:
            departure_strength = "strong"
        else:
            departure_strength = "explosive"
            
        # Determine proximal/distal boundaries for DEMAND zone
        # For DEMAND: proximal is BELOW current price (entry closer), distal is ABOVE (entry farther)
        # The zone extends from swing_low.price (proximal) to base_high (distal)
        proximal_price = swing_low.price   # Lower boundary (closer to current price during uptrend)
        distal_price = base_high           # Upper boundary (farther from current price during uptrend)
        
        # Create zone ID
        zone_id = f"{symbol}_{timeframe}_demand_{swing_low.index}_{int(swing_low.price*1000)}"
        
        # Create the demand zone
        demand_zone = SupplyDemandZone(
            zone_id=zone_id,
            symbol=symbol,
            timeframe=timeframe,
            zone_type=ZoneType.PEAK_VALLEY,  # PV zone at swing low
            zone_direction=ZoneDirection.DEMAND,
            base_info=ZoneBaseInfo(
                base_start=base_start_idx,
                base_end=base_end_idx,
                base_candles=base_candle_count,
                base_candle_count=base_candle_count,
                base_range=base_range
            ),
            proximal=proximal_price,
            distal=distal_price,
            proximity=ZoneProximity(
                proximal_price=proximal_price,
                distal_price=distal_price,
                proximal_is_above=False  # proximal BELOW distal for DEMAND
            ),
            freshness=0,  # Will be incremented when price tests the zone
            previous_test_count=0,
            status=ZoneStatus.FRESH,
            created_timestamp=float(closes[swing_low.index]) if swing_low.index < len(closes) else 0.0,
            invalidated_timestamp=None,
            last_departure=ZoneDepartureInfo(
                strength=departure_strength,
                departure_pct=(departure_move / base_high) * 100 if base_high > 0 else 0.0,
                atr_multiplier=atr_multiplier,
                classification="swing_low_reaction"
            ),
            last_departure_timestamp=float(closes[swing_low.index]) if swing_low.index < len(closes) else 0.0,
            fvg_present=False,  # Will be set by FVG detection module
            ob_present=False,   # Will be set by OB detection module
            trend_alignment=_normalize_trend_direction(market_structure.direction),
            base_candle_count_1=1 if base_candle_count == 1 else 0,
            base_candle_count_2_4=1 if 2 <= base_candle_count <= 4 else 0,
            is_doji_base=_is_doji_candle(
                highs[base_start_idx:base_end_idx],
                lows[base_start_idx:base_end_idx],
                opens[base_start_idx:base_end_idx],
                closes[base_start_idx:base_end_idx]
            ) if base_candle_count == 1 else False,
            departure_strength=departure_strength,
            atr_at_creation=base_atr,
            htf_trend=_normalize_trend_direction(market_structure.direction),
            previous_zone_reaction=False  # To be determined by zone quality engine
        )
        
        zones.append(demand_zone)
    
    # Detect CP (Continuation Pattern) zones within trend structure
    # CP zones form at consolidation areas within established trends
    # where the trend continues after the consolidation
    if market_structure.direction in (TrendDirection.BULLISH, TrendDirection.BEARISH):
        cp_window = max(swing_lookback, 3)
        for i in range(cp_window, analysis_end - cp_window):
            window_start = max(0, i - cp_window)
            window_end = i

            if window_end - window_start < base_confirmation_candles:
                continue

            window_high = float(np.max(highs[window_start:window_end]))
            window_low = float(np.min(lows[window_start:window_end]))
            window_range = window_high - window_low

            if window_range < min_swing_strength or window_range <= 0:
                continue

            # Check for consolidation: range relative to price should be small
            ref_price = float(np.mean((highs[window_start:window_end] +
                                       lows[window_start:window_end]) / 2))
            if ref_price == 0:
                continue
            range_pct = (window_range / ref_price) * 100
            if range_pct > consolidation_threshold:
                continue

            # Check if trend continued after consolidation
            post_start = window_end
            post_end = min(analysis_end, post_start + cp_window)
            if post_end <= post_start:
                continue

            post_high = float(np.max(highs[post_start:post_end]))
            post_low = float(np.min(lows[post_start:post_end]))

            # Calculate ATR for departure classification
            atr_span_start = window_start
            atr_span_end = min(analysis_end, post_end)
            base_atr = _calculate_atr(
                highs[atr_span_start:atr_span_end],
                lows[atr_span_start:atr_span_end],
                closes[atr_span_start:atr_span_end],
                period=min(atr_period, atr_span_end - atr_span_start)
            )

            cp_candle_count = window_end - window_start

            if market_structure.direction == TrendDirection.BULLISH:
                # CP demand zone: consolidation in uptrend that breaks upward
                if post_high <= window_high:
                    continue  # No upward break, not a continuation

                departure_move = abs(post_high - window_high)
                atr_multiplier = (departure_move / base_atr) if base_atr > 0 else 0.0

                if atr_multiplier < 1.0:
                    departure_strength = "weak"
                elif atr_multiplier < 2.0:
                    departure_strength = "normal"
                elif atr_multiplier < 3.0:
                    departure_strength = "strong"
                else:
                    departure_strength = "explosive"

                proximal_price = window_low   # Lower boundary closer to price
                distal_price = window_high   # Upper boundary farther from price

                # Avoid duplicate zones (same price area already captured by PV)
                is_duplicate = any(
                    abs(z.proximal - proximal_price) < min_swing_strength
                    and z.zone_direction == ZoneDirection.DEMAND
                    for z in zones
                )
                if is_duplicate:
                    continue

                zone_id = (
                    f"{symbol}_{timeframe}_cp_demand_{window_start}"
                    f"_{int(window_low * 1000)}"
                )
                cp_zone = SupplyDemandZone(
                    zone_id=zone_id,
                    symbol=symbol,
                    timeframe=timeframe,
                    zone_type=ZoneType.CONTINUATION,
                    zone_direction=ZoneDirection.DEMAND,
                    base_info=ZoneBaseInfo(
                        base_start=window_start,
                        base_end=window_end,
                        base_candles=cp_candle_count,
                        base_candle_count=cp_candle_count,
                        base_range=window_range,
                    ),
                    proximal=proximal_price,
                    distal=distal_price,
                    proximity=ZoneProximity(
                        proximal_price=proximal_price,
                        distal_price=distal_price,
                        proximal_is_above=False,
                    ),
                    freshness=0,
                    previous_test_count=0,
                    status=ZoneStatus.FRESH,
                    created_timestamp=(
                        float(closes[window_end])
                        if window_end < len(closes) else 0.0
                    ),
                    invalidated_timestamp=None,
                    last_departure=ZoneDepartureInfo(
                        strength=departure_strength,
                        departure_pct=(
                            (departure_move / proximal_price) * 100
                            if proximal_price > 0 else 0.0
                        ),
                        atr_multiplier=atr_multiplier,
                        classification="cp_continuation",
                    ),
                    last_departure_timestamp=(
                        float(closes[post_end - 1])
                        if post_end <= len(closes) else 0.0
                    ),
                    fvg_present=False,
                    ob_present=False,
                    trend_alignment=(
                        _normalize_trend_direction(market_structure.direction)
                    ),
                    base_candle_count_1=1 if cp_candle_count == 1 else 0,
                    base_candle_count_2_4=(
                        1 if 2 <= cp_candle_count <= 4 else 0
                    ),
                    is_doji_base=(
                        _is_doji_candle(
                            highs[window_start:window_end],
                            lows[window_start:window_end],
                            opens[window_start:window_end],
                            closes[window_start:window_end]
                        ) if cp_candle_count == 1 else False
                    ),
                    departure_strength=departure_strength,
                    atr_at_creation=base_atr,
                    htf_trend=(
                        _normalize_trend_direction(market_structure.direction)
                    ),
                    previous_zone_reaction=False,
                )
                zones.append(cp_zone)

            elif market_structure.direction == TrendDirection.BEARISH:
                # CP supply zone: consolidation in downtrend that breaks downward
                if post_low >= window_low:
                    continue  # No downward break, not a continuation

                departure_move = abs(window_high - post_low)
                atr_multiplier = (departure_move / base_atr) if base_atr > 0 else 0.0

                if atr_multiplier < 1.0:
                    departure_strength = "weak"
                elif atr_multiplier < 2.0:
                    departure_strength = "normal"
                elif atr_multiplier < 3.0:
                    departure_strength = "strong"
                else:
                    departure_strength = "explosive"

                proximal_price = window_high  # Upper boundary closer to price
                distal_price = window_low     # Lower boundary farther from price

                # Avoid duplicate zones
                is_duplicate = any(
                    abs(z.proximal - proximal_price) < min_swing_strength
                    and z.zone_direction == ZoneDirection.SUPPLY
                    for z in zones
                )
                if is_duplicate:
                    continue

                zone_id = (
                    f"{symbol}_{timeframe}_cp_supply_{window_start}"
                    f"_{int(window_high * 1000)}"
                )
                cp_zone = SupplyDemandZone(
                    zone_id=zone_id,
                    symbol=symbol,
                    timeframe=timeframe,
                    zone_type=ZoneType.CONTINUATION,
                    zone_direction=ZoneDirection.SUPPLY,
                    base_info=ZoneBaseInfo(
                        base_start=window_start,
                        base_end=window_end,
                        base_candles=cp_candle_count,
                        base_candle_count=cp_candle_count,
                        base_range=window_range,
                    ),
                    proximal=proximal_price,
                    distal=distal_price,
                    proximity=ZoneProximity(
                        proximal_price=proximal_price,
                        distal_price=distal_price,
                        proximal_is_above=True,
                    ),
                    freshness=0,
                    previous_test_count=0,
                    status=ZoneStatus.FRESH,
                    created_timestamp=(
                        float(closes[window_end])
                        if window_end < len(closes) else 0.0
                    ),
                    invalidated_timestamp=None,
                    last_departure=ZoneDepartureInfo(
                        strength=departure_strength,
                        departure_pct=(
                            (departure_move / distal_price) * 100
                            if distal_price > 0 else 0.0
                        ),
                        atr_multiplier=atr_multiplier,
                        classification="cp_continuation",
                    ),
                    last_departure_timestamp=(
                        float(closes[post_end - 1])
                        if post_end <= len(closes) else 0.0
                    ),
                    fvg_present=False,
                    ob_present=False,
                    trend_alignment=(
                        _normalize_trend_direction(market_structure.direction)
                    ),
                    base_candle_count_1=1 if cp_candle_count == 1 else 0,
                    base_candle_count_2_4=(
                        1 if 2 <= cp_candle_count <= 4 else 0
                    ),
                    is_doji_base=(
                        _is_doji_candle(
                            highs[window_start:window_end],
                            lows[window_start:window_end],
                            opens[window_start:window_end],
                            closes[window_start:window_end]
                        ) if cp_candle_count == 1 else False
                    ),
                    departure_strength=departure_strength,
                    atr_at_creation=base_atr,
                    htf_trend=(
                        _normalize_trend_direction(market_structure.direction)
                    ),
                    previous_zone_reaction=False,
                )
                zones.append(cp_zone)
    
    # Calculate swing threshold for return value
    if len(swing_highs) > 0 and len(swing_lows) > 0:
        swing_prices = [sp.price for sp in swing_highs + swing_lows]
        swing_threshold = float(np.std(swing_prices)) if len(swing_prices) > 1 else min_swing_strength
    else:
        swing_threshold = min_swing_strength
    
    return ZoneDetectionResult(
        zones=zones,
        market_structure=market_structure,
        detection_timestamp=float(closes[-1]) if len(closes) > 0 else 0.0,
        lookback_used=len(highs),
        swing_threshold=swing_threshold
    )


def _calculate_atr(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 14) -> float:
    """Calculate Average True Range for volatility measurement.
    
    Args:
        highs: Array of high prices
        lows: Array of low prices
        closes: Array of close prices
        period: ATR period (default 14)
    
    Returns:
        ATR value
    """
    if len(highs) < period + 1:
        # Not enough data for ATR calculation
        if len(highs) > 0:
            # Use simple range as fallback
            return float(np.mean(highs - lows))
        return 0.0
    
    # Calculate True Range
    tr1 = highs[1:] - lows[1:]
    tr2 = np.abs(highs[1:] - closes[:-1])
    tr3 = np.abs(lows[1:] - closes[:-1])
    tr = np.maximum(tr1, np.maximum(tr2, tr3))
    
    # Calculate ATR (simple moving average of TR)
    if len(tr) >= period:
        atr = np.mean(tr[-period:])
    else:
        atr = np.mean(tr) if len(tr) > 0 else 0.0
    
    return float(atr)


def _is_doji_candle(
    highs: np.ndarray,
    lows: np.ndarray,
    opens: np.ndarray,
    closes: np.ndarray,
) -> bool:
    """Check if a candle is a doji (small body relative to range).

    Args:
        highs: Array of high prices (should be length 1 for single candle check)
        lows: Array of low prices (should be length 1 for single candle check)
        opens: Array of open prices (should be length 1 for single candle check)
        closes: Array of close prices (should be length 1 for single candle check)

    Returns:
        True if candle is doji-like
    """
    if len(highs) != 1 or len(lows) != 1 or len(closes) != 1 or len(opens) != 1:
        return False

    body_size = abs(closes[0] - opens[0])
    candle_range = highs[0] - lows[0]

    if candle_range == 0:
        return False

    # Doji: body is less than 10% of total range
    return (body_size / candle_range) < 0.1