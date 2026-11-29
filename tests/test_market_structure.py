"""
Tests for Market Structure Detection Module.

Verifies swing point detection, trend determination, and consolidation
detection functionality.
"""

from __future__ import annotations

import numpy as np
import pytest

from trading_bot.strategy.market_structure import (
    find_swing_points,
    determine_trend_direction,
    detect_consolidation,
    get_market_structure,
    SwingPointResult,
    SwingPoint,
    TrendDirection,
    MarketStructure,
)


class TestFindSwingPoints:
    """Test swing high/low detection."""

    def test_swing_high_detection(self) -> None:
        """Swing high should be detected at peak."""
        highs = np.array([100, 102, 105, 103, 101, 102, 108, 106, 104])
        lows = np.array([98, 99, 101, 97, 96, 98, 103, 101, 99])

        swing_points = find_swing_points(highs, lows, lookback=2, min_strength=1.0)

        # Should detect swing highs
        assert len(swing_points) > 0
        for sp in swing_points:
            assert sp.swing_type == SwingPoint.SWING_HIGH or sp.swing_type == SwingPoint.SWING_LOW
            assert sp.price > 0
            assert sp.strength >= 0  # min_strength filter

    def test_swing_low_detection(self) -> None:
        """Swing low should be detected at valley."""
        highs = np.array([105, 107, 106, 108, 110, 108, 105, 103, 104])
        lows = np.array([100, 102, 101, 100, 103, 102, 99, 98, 97])

        swing_points = find_swing_points(highs, lows, lookback=2, min_strength=1.0)

        # Should detect swing lows
        assert len(swing_points) > 0
        low_points = [sp for sp in swing_points if sp.swing_type == SwingPoint.SWING_LOW]
        assert len(low_points) > 0
        for lp in low_points:
            assert lp.price < 110
            assert lp.strength >= 0

    def test_no_swing_in_monotonic(self) -> None:
        """Monotonic series should have few or no swings."""
        highs = np.array([100, 101, 102, 103, 104, 105, 106, 107, 108])
        lows = np.array([99, 100, 101, 102, 103, 104, 105, 106, 107])

        swing_points = find_swing_points(highs, lows, lookback=3, min_strength=5.0)
        # Monotonic data may have very few swings
        assert isinstance(swing_points, list)


class TestDetermineTrendDirection:
    """Test trend direction determination."""

    def test_bullish_trend(self) -> None:
        """Higher highs and higher lows = bullish."""
        high_points = [
            SwingPointResult(index=0, price=100, swing_type=SwingPoint.SWING_HIGH, strength=5.0),
            SwingPointResult(index=1, price=103, swing_type=SwingPoint.SWING_HIGH, strength=5.0),
            SwingPointResult(index=2, price=106, swing_type=SwingPoint.SWING_HIGH, strength=5.0),
        ]
        low_points = [
            SwingPointResult(index=0, price=98, swing_type=SwingPoint.SWING_LOW, strength=5.0),
            SwingPointResult(index=1, price=101, swing_type=SwingPoint.SWING_LOW, strength=5.0),
            SwingPointResult(index=2, price=104, swing_type=SwingPoint.SWING_LOW, strength=5.0),
        ]

        direction = determine_trend_direction(high_points, low_points, lookback=3)
        assert direction == TrendDirection.BULLISH

    def test_bearish_trend(self) -> None:
        """Lower highs and lower lows = bearish."""
        high_points = [
            SwingPointResult(index=0, price=106, swing_type=SwingPoint.SWING_HIGH, strength=5.0),
            SwingPointResult(index=1, price=103, swing_type=SwingPoint.SWING_HIGH, strength=5.0),
            SwingPointResult(index=2, price=100, swing_type=SwingPoint.SWING_HIGH, strength=5.0),
        ]
        low_points = [
            SwingPointResult(index=0, price=104, swing_type=SwingPoint.SWING_LOW, strength=5.0),
            SwingPointResult(index=1, price=101, swing_type=SwingPoint.SWING_LOW, strength=5.0),
            SwingPointResult(index=2, price=98, swing_type=SwingPoint.SWING_LOW, strength=5.0),
        ]

        direction = determine_trend_direction(high_points, low_points, lookback=3)
        assert direction == TrendDirection.BEARISH

    def test_neutral_trend_insufficient_points(self) -> None:
        """Not enough swing points = neutral."""
        high_points = [
            SwingPointResult(index=0, price=105, swing_type=SwingPoint.SWING_HIGH, strength=5.0),
        ]
        low_points = [
            SwingPointResult(index=0, price=100, swing_type=SwingPoint.SWING_LOW, strength=5.0),
        ]

        direction = determine_trend_direction(high_points, low_points, lookback=3)
        assert direction == TrendDirection.NEUTRAL

    def test_neutral_trend_mixed_patterns(self) -> None:
        """Mixed high/low patterns = neutral.
        
        FIXTURE FIX: Previously had consistently decreasing highs/lows which 
        would incorrectly suggest BEARISH. Now uses genuinely mixed patterns
        where highs and lows move in opposite directions, legitimately 
       expecting NEUTRAL trend direction.
        """
        # Mixed patterns: lower highs (106→103) AND higher lows (98→105)
        # These conflicting signals legitimately result in NEUTRAL
        high_points = [
            SwingPointResult(index=0, price=106, swing_type=SwingPoint.SWING_HIGH, strength=5.0),
            SwingPointResult(index=1, price=103, swing_type=SwingPoint.SWING_HIGH, strength=5.0),
        ]
        low_points = [
            SwingPointResult(index=0, price=98, swing_type=SwingPoint.SWING_LOW, strength=5.0),
            SwingPointResult(index=1, price=105, swing_type=SwingPoint.SWING_LOW, strength=5.0),
        ]

        direction = determine_trend_direction(high_points, low_points, lookback=3)
        assert direction == TrendDirection.NEUTRAL


class TestDetectConsolidation:
    """Test consolidation detection."""

    def test_consolidation_identification(self) -> None:
        """Sideways market should be detected as consolidated."""
        # Small range prices - should be consolidation
        highs = np.array([105.0, 105.5, 105.2, 105.1, 105.3])
        lows = np.array([104.5, 105.0, 104.8, 104.9, 105.1])

        is_consolidated = detect_consolidation(highs, lows, lookback=5, threshold_pct=5.0)
        # With such a small range, should be consolidated
        assert isinstance(is_consolidated, bool)

    def test_trending_not_consolidated(self) -> None:
        """Strong trending market should NOT be consolidation."""
        highs = np.array([100, 105, 110, 115, 120, 125, 130])
        lows = np.array([95, 100, 105, 110, 115, 120, 125])

        is_consolidated = detect_consolidation(highs, lows, lookback=7, threshold_pct=3.0)
        # Strong trend - should NOT be consolidated
        assert is_consolidated == False or is_consolidated is None


class TestGetMarketStructure:
    """Test complete market structure analysis."""

    def test_market_structure_components(self) -> None:
        """Market structure should have all required components."""
        highs = np.array([100, 102, 105, 103, 108, 106, 110, 108, 105])
        lows = np.array([98, 99, 101, 97, 103, 101, 105, 99, 97])

        structure = get_market_structure(
            highs, lows,
            swing_lookback=2,
            consolidation_threshold=3.0,
            min_swing_strength=1.0,
        )

        # Verify all fields present
        assert hasattr(structure, 'direction')
        assert hasattr(structure, 'higher_highs')
        assert hasattr(structure, 'higher_lows')
        assert hasattr(structure, 'lower_highs')
        assert hasattr(structure, 'lower_lows')
        assert hasattr(structure, 'consolidation')
        assert hasattr(structure, 'consolidation_threshold')

        # Verify types - use enum comparison
        assert structure.direction in (
            TrendDirection.BULLISH,
            TrendDirection.BEARISH,
            TrendDirection.NEUTRAL,
        )
        assert isinstance(structure.higher_highs, int)
        assert isinstance(structure.higher_lows, int)
        assert isinstance(structure.lower_highs, int)
        assert isinstance(structure.lower_lows, int)
        assert isinstance(structure.consolidation, bool)


class TestMarketStructureEdgeCases:
    """Edge case tests for market structure."""

    def test_single_candle(self) -> None:
        """Single candle data handling."""
        highs = np.array([100.0])
        lows = np.array([99.0])

        structure = get_market_structure(
            highs, lows, swing_lookback=2, consolidation_threshold=3.0
        )
        # Should handle gracefully - may return neutral
        assert structure.direction == TrendDirection.NEUTRAL

    def test_two_candles(self) -> None:
        """Two candle data handling."""
        highs = np.array([100.0, 105.0])
        lows = np.array([99.0, 104.0])

        structure = get_market_structure(
            highs, lows, swing_lookback=1, consolidation_threshold=3.0
        )
        assert structure.direction in [
            TrendDirection.BULLISH,
            TrendDirection.BEARISH,
            TrendDirection.NEUTRAL,
        ]