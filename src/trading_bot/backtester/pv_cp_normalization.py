"""
PV/CP Normalized Calculation Engine.

Normalized movement calculations using ATR and percentage distance
for 1-candle and 2-4 candle bases.

CRITICAL: This module provides NORMALIZED calculations only.
It does NOT determine trade entries, exits, or position sizes.
All normalized values are pure analytics for backtesting and comparison.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, NamedTuple, Optional
import numpy as np


class BaseSize(NamedTuple):
    """Base size classification."""
    size_label: str       # "1-candle", "2-candle", "3-candle", "4-candle", "5+candle"
    candle_count: int     # Exact number of candles
    is_single: bool       # True if exactly 1 candle
    is_small_range: bool  # True if 2-4 candles
    is_large_range: bool  # True if 5+ candles


class NormalizedCalculation(NamedTuple):
    """Result of normalized PV/CP calculation."""
    base_size: BaseSize
    atr_at_base: float    # ATR value at base formation
    atr_multiplier: float # Departure in ATR units
    percentage_move: float # % move from base start
    price_distance: float  # Absolute price distance from base
    normalized_score: float # 0-100 normalized quality score
    confidence: str       # "low", "medium", "high"
    classification: str   # "PV" or "CP" classification detail


class PVCPNormalization:
    """Engine for PV/CP normalized movement calculations.
    
    Provides normalized calculations using ATR, percentage movement,
    and price distance for comparative analysis of various strategy
    parameters across different base sizes.
    
    Normalization method:
    - All movements expressed as ATR multiples
    - Percentage moves relative to base candle range
    - Price distances normalized to base size
    """
    
    def __init__(self, atr_period: int = 14) -> None:
        """Initialize normalization engine.
        
        Args:
            atr_period: ATR calculation period (default 14)
        """
        self.atr_period = atr_period
    
    def classify_base_size(self, candle_count: int) -> BaseSize:
        """Classify base into size category."""
        if candle_count <= 1:
            return BaseSize(
                size_label="1-candle",
                candle_count=candle_count,
                is_single=True,
                is_small_range=False,
                is_large_range=False,
            )
        elif candle_count <= 4:
            return BaseSize(
                size_label=f"{candle_count}-candle",
                candle_count=candle_count,
                is_single=False,
                is_small_range=True,
                is_large_range=False,
            )
        else:
            return BaseSize(
                size_label="5+candle",
                candle_count=candle_count,
                is_single=False,
                is_small_range=False,
                is_large_range=True,
            )
    
    def calculate_atr(self, highs: np.ndarray, lows: np.ndarray, 
                       closes: np.ndarray, start_idx: int, 
                       lookback: int = None) -> float:
        """Calculate ATR for a given lookback period.
        
        TR = max(high - low, |high - prev_close|, |low - prev_close|
        ATR = SMA of TR values over the period
        
        Args:
            highs: Array of high prices
            lows: Array of low prices
            closes: Array of close prices
            start_idx: Index to start calculation from
            lookback: ATR period (uses self.atr_period if None)
            
        Returns:
            ATR value at the given index
        """
        if lookback is None:
            lookback = self.atr_period
        
        if start_idx < lookback or start_idx >= len(highs):
            return 0.0
        
        # True Range calculations
        tr_values = []
        for i in range(start_idx - lookback + 1, start_idx + 1):
            if i < 0 or i >= len(highs):
                continue
                
            # Current candle TR
            tr1 = highs[i] - lows[i]
            
            # |High - previous close|
            if i > 0:
                tr2 = abs(highs[i] - closes[i - 1])
            else:
                tr2 = highs[i] - lows[i]
            
            # |Low - previous close|
            if i > 0:
                tr3 = abs(lows[i] - closes[i - 1])
            else:
                tr3 = lows[i] - highs[i]  # won't be used if negative
            
            tr_values.append(max(tr1, tr2, tr3))
        
        if not tr_values or len(tr_values) < 2:
            return 0.0
        
        # Simple moving average of TR
        atr = float(np.mean(tr_values[-lookback:]))
        return atr
    
    def calculate_percentage_move(self, base_start_price: float, 
                                   base_end_price: float,
                                   base_range: float) -> float:
        """Calculate percentage move from base start.
        
        Args:
            base_start_price: Price at base start
            base_end_price: Price at base end (departure point)
            base_range: Base candle range (high-low)
            
        Returns:
            Percentage move from base start (can be positive or negative)
        """
        if base_range == 0:
            return 0.0
        
        move = base_end_price - base_start_price
        pct_move = (move / base_range) * 100.0
        return pct_move
    
    def calculate_price_distance(self, base_start_price: float,
                                  departure_price: float,
                                  base_range: float) -> float:
        """Calculate price distance from base start to departure point.
        
        Args:
            base_start_price: Price at base start
            departure_price: Price at departure (entry trigger)
            base_range: Base candle range (high-low)
            
        Returns:
            Absolute price distance
        """
        distance = abs(departure_price - base_start_price)
        return distance
    
    def normalize_departure(self, base_start: float, base_end: float,
                            departure_price: float, atr_value: float,
                            base_candle_count: int) -> NormalizedCalculation:
        """Full normalized departure calculation.
        
        This is the core method - calculates all normalized metrics
        for a zone departure.
        
        Args:
            base_start: Price at base start
            base_end: Price at base end
            departure_price: Price at departure trigger
            atr_value: ATR value at time of departure
            base_candle_count: Number of candles in base
            
        Returns:
            NormalizedCalculation with all normalized metrics
        """
        # Classify base size
        base_size = self.classify_base_size(base_candle_count)
        
        # Base range (high - low of base candles)
        base_range = abs(base_end - base_start)
        if base_range == 0:
            base_range = 1.0  # Avoid division by zero
        
        # ATR at base formation
        atr_at_base = atr_value if atr_value and atr_value > 0 else 0.001
        
        # Percentage move from base start to departure
        pct_move = self.calculate_percentage_move(base_start, departure_price, base_range)
        
        # Price distance
        price_distance = self.calculate_price_distance(base_start, departure_price, base_range)
        
        # ATR multiplier (departure in ATR units)
        # Distance from base start to departure in ATR multiples
        if atr_at_base > 0:
            atr_multiplier = price_distance / atr_at_base
        else:
            atr_multiplier = price_distance / 0.001  # Fallback
        
        # Normalized quality score (0-100)
        # Higher ATR multiples and larger percentage moves generally 
        # indicate stronger zones, but this is calibrated through backtesting
        normalized_score = self._compute_normalized_score(
            atr_multiplier, pct_move, base_size
        )
        
        # Confidence classification
        confidence = self._classify_confidence(normalized_score, atr_multiplier)
        
        # PV/CP classification detail
        # PV zones typically have explosive departures; CP typically have strong but consistent
        classification = self._classify_pv_cp(pct_move, atr_multiplier, base_size)
        
        return NormalizedCalculation(
            base_size=base_size,
            atr_at_base=atr_at_base,
            atr_multiplier=round(atr_multiplier, 3),
            percentage_move=round(pct_move, 2),
            price_distance=round(price_distance, 5),
            normalized_score=round(normalized_score, 2),
            confidence=confidence,
            classification=classification,
        )
    
    def _compute_normalized_score(self, atr_multiplier: float, 
                                    pct_move: float,
                                    base_size: BaseSize) -> float:
        """Compute normalized quality score 0-100.
        
        PLACEHOLDER formula - will be calibrated through backtesting.
        Higher ATR multiples and larger % moves generally score higher,
        but base size and context matter.
        """
        # Base contribution based on base size
        size_base = {
            "1-candle": 25.0,
            "2-candle": 15.0,
            "3-candle": 12.0,
            "4-candle": 10.0,
            "5+candle": 5.0,
        }.get(base_size.size_label, 5.0)
        
        # ATR multiplier contribution (capped)
        atr_contribution = min(atr_multiplier * 10, 30.0)  # 3 ATR = 30 points
        
        # Percentage move contribution
        pct_contribution = min(abs(pct_move) * 0.5, 25.0)  # 50% move = 25 points
        
        raw_score = size_base + atr_contribution + pct_contribution
        
        # Normalize to 0-100
        return min(100.0, max(0.0, raw_score))
    
    def _classify_confidence(self, score: float, atr_multiplier: float) -> str:
        """Classify confidence level."""
        if score >= 70 and atr_multiplier >= 2.0:
            return "high"
        elif score >= 40 and atr_multiplier >= 1.0:
            return "medium"
        else:
            return "low"
    
    def _classify_pv_cp(self, pct_move: float, atr_multiplier: float,
                         base_size: BaseSize) -> str:
        """Classify departure as PV or CP characteristics.
        
        PLACEHOLDER classification - empirical determination through backtesting.
        
        PV (Peak/Valley) zones typically:
        - Form at swing peaks/valleys
        - Often have explosive departures
        - 1-candle PV bases are common
        
        CP (Continuation) zones typically:
        - Form within trend structure
        - Often have strong but sustained moves
        - Multi-candle bases more common
        """
        is_single_candle = base_size.is_single
        
        # Explosive move with single candle → likely PV
        if pct_move > 3.0 and atr_multiplier > 2.0 and is_single_candle:
            return "PV-explosive-single"
        
        # Strong move, multi-candle → could be CP continuation
        if pct_move > 2.0 and atr_multiplier > 1.5 and not is_single_candle:
            return "CP-strong-multi"
        
        # Moderate move
        if 1.0 < pct_move <= 2.0 and 0.5 < atr_multiplier <= 1.5:
            return "CP-moderate"
        
        # Weak or unclear
        return "unclassified"
    
    def compare_base_sizes(self, calculations: List[NormalizedCalculation]) -> Dict[str, Any]:
        """Compare normalized calculations across different base sizes.
        
        Args:
            calculations: List of NormalizedCalculation results
            
        Returns:
            Dict with comparison statistics across base sizes
        """
        if not calculations:
            return {"message": "No calculations to compare"}
        
        # Group by base size
        by_size: Dict[str, List[NormalizedCalculation]] = {}
        for calc in calculations:
            label = calc.base_size.size_label
            if label not in by_size:
                by_size[label] = []
            by_size[label].append(calc)
        
        comparison = {}
        for size_label, calcs in by_size.items():
            count = len(calcs)
            avg_score = sum(c.normalized_score for c in calcs) / count
            avg_atr_mult = sum(c.atr_multiplier for c in calcs) / count
            avg_pct = sum(c.percentage_move for c in calcs) / count
            avg_mae_mfe = sum(abs(c.price_distance) for c in calcs) / count
            
            # Confidence distribution
            conf_counts: Dict[str, int] = {"low": 0, "medium": 0, "high": 0}
            for c in calcs:
                conf_counts[c.confidence] = conf_counts.get(c.confidence, 0) + 1
            
            # PV/CP distribution
            pv_cp_counts: Dict[str, int] = {}
            for c in calcs:
                pv_cp_counts[c.classification] = pv_cp_counts.get(c.classification, 0) + 1
            
            comparison[size_label] = {
                "count": count,
                "avg_normalized_score": round(avg_score, 2),
                "avg_atr_multiplier": round(avg_atr_mult, 3),
                "avg_percentage_move": round(avg_pct, 2),
                "avg_price_distance": round(avg_mae_mfe, 5),
                "confidence_distribution": conf_counts,
                "pv_cp_distribution": pv_cp_counts,
            }
        
        return comparison
    
    def generate_comparison_report(self, calculations: List[NormalizedCalculation]) -> str:
        """Generate a textual comparison report.
        
        Args:
            calculations: List of NormalizedCalculation results
            
        Returns:
            Formatted comparison report string
        """
        if not calculations:
            return "No calculations to report."
        
        comparison = self.compare_base_sizes(calculations)
        
        lines = [
            "=" * 60,
            "PV/CP NORMALIZED CALCULATION REPORT",
            "=" * 60,
            f"Total calculations: {len(calculations)}",
            "",
            "Comparison by base size:",
            "-" * 60,
        ]
        
        for size_label in ["1-candle", "2-candle", "3-candle", "4-candle", "5+candle"]:
            if size_label in comparison:
                c = comparison[size_label]
                lines.append(
                    f"  {size_label}: {c['count']} setups, "
                    f"avg score={c['avg_normalized_score']}, "
                    f"avg ATR mult={c['avg_atr_multiplier']}, "
                    f"avg % move={c['avg_percentage_move']}, "
                    f"confidence: {c['confidence_distribution']}"
                )
        
        lines.extend([
            "",
            "Overall statistics:",
            f"  High confidence: {sum(c.confidence == 'high' for calc in calculations)}/{len(calculations)}",
            f"  Medium confidence: {sum(c.confidence == 'medium' for calc in calculations)}/{len(calculations)}",
            f"  Low confidence: {sum(c.confidence == 'low' for calc in calculations)}/{len(calculations)}",
            "",
            "=" * 60,
        ])
        
        return "\n".join(lines)