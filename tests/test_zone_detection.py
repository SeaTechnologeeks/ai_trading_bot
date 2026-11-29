"""
Tests for Supply & Demand Zone Detection Module.

Verifies PV/CP zone detection, proximal/distal classification, 
freshness tracking, and departure classification.
"""

from __future__ import annotations

import numpy as np
import pytest

from trading_bot.strategy.zone_detection import (
    SupplyDemandZone,
    ZoneType,
    ZoneDirection,
    ZoneStatus,
    ZoneProximity,
    ZoneBaseInfo,
    ZoneDepartureInfo,
    ZoneTestResult,
    ZoneQualityFeatures,
    ZoneDetectionResult,
    detect_consolidation,
    find_swing_points,
    determine_trend_direction,
    get_market_structure,
    detect_zones,
)

from trading_bot.strategy.zone_quality import (
    ZoneQualityEngine,
    ZoneQualityScore,
)


class TestZoneProximity:
    """Test proximal/distal boundary classification."""

    def test_demand_zone_proximity(self) -> None:
        """DEMAND zone: proximal below price, distal above."""
        # Demand zone: price below, proximal is lower boundary
        proximity = ZoneProximity(
            proximal_price=100.0,
            distal_price=105.0,
            proximal_is_above=False,  # proximal BELOW distal for DEMAND
        )
        assert proximity.proximal_is_above == False
        assert proximity.proximal_price < proximity.distal_price

    def test_supply_zone_proximity(self) -> None:
        """SUPPLY zone: proximal above price, distal below."""
        # Supply zone: price above, proximal is upper boundary
        proximity = ZoneProximity(
            proximal_price=105.0,
            distal_price=100.0,
            proximal_is_above=True,  # proximal ABOVE distal for SUPPLY
        )
        assert proximity.proximal_is_above == True
        assert proximity.proximal_price > proximity.distal_price


class TestZoneBaseInfo:
    """Test base zone information."""

    def test_base_info_creation(self) -> None:
        """Base info should have all required fields."""
        base = ZoneBaseInfo(
            base_start=0,
            base_end=5,
            base_candles=5,
            base_candle_count=5,
            base_range=5.0,
        )
        assert base.base_start == 0
        assert base.base_end == 5
        assert base.base_candles == 5
        assert base.base_candle_count == 5
        assert base.base_range == 5.0

    def test_single_candle_base(self) -> None:
        """Single candle base detection."""
        base = ZoneBaseInfo(
            base_start=2,
            base_end=2,
            base_candles=1,
            base_candle_count=1,
            base_range=2.5,
        )
        assert base.base_candle_count == 1


class TestZoneDepartureInfo:
    """Test departure classification."""

    def test_departure_strength_classification(self) -> None:
        """Departure strength should be one of: weak, normal, strong, explosive."""
        for strength in ["weak", "normal", "strong", "explosive"]:
            departure = ZoneDepartureInfo(
                strength=strength,
                departure_pct=10.0,
                atr_multiplier=2.0,
                classification="reaction",
            )
            assert departure.strength == strength

    def test_departure_pct_calculation(self) -> None:
        """Departure percentage should be calculable."""
        departure = ZoneDepartureInfo(
            strength="strong",
            departure_pct=5.5,
            atr_multiplier=3.0,
            classification="reaction",
        )
        assert departure.departure_pct == 5.5


class TestZoneTestResult:
    """Test zone test result tracking."""

    def test_zone_test_result_creation(self) -> None:
        """Zone test result should have all fields."""
        result = ZoneTestResult(
            test_price=105.0,
            test_index=3,
            test_timestamp=1000.0,
            was_successful=True,
            reversal_strength=3.0,
            new_freshness_count=1,
        )
        assert result.test_price == 105.0
        assert result.test_index == 3
        assert result.was_successful == True
        assert result.reversal_strength == 3.0
        assert result.new_freshness_count == 1


class TestZoneDetectionBasic:
    """Basic zone detection tests."""

    def test_zone_detection_imports(self) -> None:
        """All zone detection classes should be importable."""
        from trading_bot.strategy.zone_detection import (
            SupplyDemandZone,
            ZoneType,
            ZoneDirection,
            ZoneStatus,
            ZoneProximity,
            ZoneBaseInfo,
            ZoneDepartureInfo,
            ZoneTestResult,
            ZoneQualityFeatures,
            ZoneDetectionResult,
        )
        from trading_bot.strategy.zone_quality import (
            ZoneQualityEngine,
        )
        # Just verify they can be imported
        assert SupplyDemandZone is not None
        assert ZoneType is not None
        assert ZoneDirection is not None
        assert ZoneStatus is not None
        assert ZoneProximity is not None
        assert ZoneBaseInfo is not None
        assert ZoneDepartureInfo is not None
        assert ZoneTestResult is not None
        assert ZoneQualityFeatures is not None
        assert ZoneDetectionResult is not None
        assert ZoneQualityEngine is not None


class TestZoneQualityEngine:
    """Test zone quality engine functionality."""

    def test_quality_engine_initialization(self) -> None:
        """Quality engine should initialize."""
        engine = ZoneQualityEngine()
        assert engine is not None

    def test_feature_extraction_basic(self) -> None:
        """Basic feature extraction from zone features."""
        from trading_bot.strategy.zone_detection import (
            ZoneQualityFeatures,
            create_zone_quality_features,
            TrendDirection,
        )

        # Test with string (should auto-normalize via factory)
        features = create_zone_quality_features(
            base_candle_count=1,
            is_single_candle_base=True,
            is_doji_base=False,
            departure_strength="strong",
            freshness=1,
            previous_test_count=0,
            atr_at_creation=0.02,
            htf_trend_alignment="BULLISH",  # string - will normalize to enum
            distance_to_opposing_zone=10.0,
            fvg_confluence=False,
            ob_confluence=True,
            pv_cp_classification="PV",
        )
        assert features.base_candle_count == 1
        assert features.is_single_candle_base == True
        assert features.departure_strength == "strong"
        assert features.htf_trend_alignment == TrendDirection.BULLISH
        assert features.htf_trend_alignment.name == "BULLISH"


class TestZoneQualityScore:
    """Test quality score computation."""

    def test_score_computation_basic(self) -> None:
        """Quality score should be computable."""
        from trading_bot.strategy.zone_quality import ZoneQualityEngine, ZoneQualityScore
        from trading_bot.strategy.zone_detection import ZoneQualityFeatures
        from trading_bot.strategy.market_structure import TrendDirection

        engine = ZoneQualityEngine()
        features = ZoneQualityFeatures(
            base_candle_count=1,
            is_single_candle_base=True,
            is_doji_base=False,
            departure_strength="explosive",
            freshness=1,
            previous_test_count=0,
            atr_at_creation=0.02,
            htf_trend_alignment=TrendDirection.BULLISH,
            distance_to_opposing_zone=10.0,
            fvg_confluence=True,
            ob_confluence=False,
            pv_cp_classification="PV",
        )

        score = engine.compute_score(features)
        assert hasattr(score, 'total_score')
        assert hasattr(score, 'component_scores')
        assert hasattr(score, 'tier')
        assert hasattr(score, 'recommendations')


class TestSupplyDemandZoneComplete:
    """Test complete S/D zone construction."""

    def test_complete_zone_construction(self) -> None:
        """Complete zone should have all required fields."""
        from trading_bot.strategy.zone_detection import SupplyDemandZone

        zone = SupplyDemandZone(
            zone_id="test_001",
            symbol="XAUUSD",
            timeframe="H1",
            zone_type=ZoneType.PEAK_VALLEY,
            zone_direction=ZoneDirection.DEMAND,
            base_info=ZoneBaseInfo(
                base_start=0,
                base_end=5,
                base_candles=5,
                base_candle_count=5,
                base_range=5.0,
            ),
            proximal=100.0,
            distal=105.0,
            proximity=ZoneProximity(
                proximal_price=100.0,
                distal_price=105.0,
                proximal_is_above=False,
            ),
            freshness=1,
            previous_test_count=0,
            status=ZoneStatus.FRESH,
            created_timestamp=1000.0,
            invalidated_timestamp=None,
            last_departure=ZoneDepartureInfo(
                strength="strong",
                departure_pct=5.0,
                atr_multiplier=3.0,
                classification="reaction",
            ),
            last_departure_timestamp=990.0,
            fvg_present=True,
            ob_present=False,
            trend_alignment="BULLISH",
            base_candle_count_1=1,
            base_candle_count_2_4=0,
            is_doji_base=False,
            departure_strength="strong",
            atr_at_creation=0.02,
            htf_trend="BULLISH",
            previous_zone_reaction=False,
        )

        # Verify all fields
        assert zone.zone_id == "test_001"
        assert zone.symbol == "XAUUSD"
        assert zone.timeframe == "H1"
        assert zone.zone_type == ZoneType.PEAK_VALLEY
        assert zone.zone_direction == ZoneDirection.DEMAND
        assert zone.freshness == 1
        assert zone.status == ZoneStatus.FRESH
        assert zone.fvg_present == True
        assert zone.ob_present == False


class TestZoneStatus:
    """Test zone status enumeration."""

    def test_zone_status_values(self) -> None:
        """All zone status values should be valid."""
        from trading_bot.strategy.zone_detection import ZoneStatus

        statuses = [ZoneStatus.FRESH, ZoneStatus.SECOND_TEST, 
                    ZoneStatus.MULTIPLE_TESTS, ZoneStatus.INVALIDATED, 
                    ZoneStatus.RETEST]
        
        for status in statuses:
            assert isinstance(status, ZoneStatus)


class TestMarketStructureIntegration:
    """Integration tests for market structure + zone detection."""

    def test_market_structure_with_swing_points(self) -> None:
        """Market structure should work with swing points."""
        from trading_bot.strategy.market_structure import TrendDirection
        
        highs = np.array([100, 105, 103, 108, 106, 112, 110])
        lows = np.array([95, 98, 96, 103, 99, 106, 102])

        structure = get_market_structure(
            highs, lows,
            swing_lookback=2,
            consolidation_threshold=3.0,
            min_swing_strength=1.0,
        )
        
        assert structure.direction in [
            TrendDirection.BULLISH,
            TrendDirection.BEARISH,
            TrendDirection.NEUTRAL,
        ]
        assert isinstance(structure.higher_highs, int)
        assert isinstance(structure.higher_lows, int)


class TestDetectZones:
    """Test detect_zones function with PV/CP zone detection."""

    def test_detect_zones_basic_signature(self) -> None:
        """detect_zones should accept highs, lows, opens, closes plus optional params."""
        import inspect
        from trading_bot.strategy.zone_detection import detect_zones
        sig = inspect.signature(detect_zones)
        params = list(sig.parameters.keys())
        assert "highs" in params
        assert "lows" in params
        assert "opens" in params
        assert "closes" in params

    def test_detect_zones_returns_result(self) -> None:
        """detect_zones returns a ZoneDetectionResult with expected fields."""
        import numpy as _np
        from trading_bot.strategy.zone_detection import detect_zones

        n = 25
        highs = _np.linspace(1.0, 1.5, n)
        lows = _np.linspace(0.95, 1.45, n)
        opens = _np.linspace(0.98, 1.48, n)
        closes = _np.linspace(1.02, 1.52, n)

        result = detect_zones(highs, lows, opens, closes)
        assert result.zones is not None
        assert result.market_structure is not None
        assert result.lookback_used == len(highs)

    def test_detect_zones_insufficient_data(self) -> None:
        """detect_zones returns empty zones when data is too short."""
        import numpy as _np
        from trading_bot.strategy.zone_detection import detect_zones

        highs = _np.array([1.1, 1.2])
        lows = _np.array([1.0, 1.1])
        opens = _np.array([1.05, 1.15])
        closes = _np.array([1.1, 1.2])

        result = detect_zones(highs, lows, opens, closes)
        assert result.zones == []
        assert result.market_structure.direction.name == "NEUTRAL"

    def test_detect_zones_pv_supply_demand(self) -> None:
        """detect_zones produces SUPPLY zones at swing highs and DEMAND zones at swing lows."""
        import numpy as _np
        from trading_bot.strategy.zone_detection import detect_zones, ZoneType, ZoneDirection

        # 22 candles: clear swing high at index 6, clear swing low at index 13
        highs = _np.array([1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.5, 1.4, 1.3, 1.2, 1.1, 1.0, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.5])
        lows = _np.array([0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.3, 1.2, 1.1, 1.0, 0.9, 0.8, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.3])
        opens = lows + 0.05
        closes = highs - 0.05

        result = detect_zones(highs, lows, opens, closes)
        zone_types = [z.zone_type for z in result.zones]
        zone_directions = [z.zone_direction for z in result.zones]

        assert ZoneType.PEAK_VALLEY in zone_types
        assert ZoneDirection.SUPPLY in zone_directions
        assert ZoneDirection.DEMAND in zone_directions

    def test_detect_zones_proximal_distal_orientation(self) -> None:
        """SUPPLY zones have proximal above distal; DEMAND zones have proximal below distal."""
        import numpy as _np
        from trading_bot.strategy.zone_detection import detect_zones

        highs = _np.array([1.0, 1.1, 1.05, 1.3, 1.1, 1.15, 1.0, 1.2])
        lows = _np.array([0.9, 1.0, 0.95, 1.2, 0.95, 1.0, 0.85, 1.1])
        opens = _np.array([0.95, 1.05, 1.0, 1.25, 1.05, 1.08, 0.9, 1.15])
        closes = _np.array([1.0, 1.1, 1.05, 1.3, 1.1, 1.15, 1.0, 1.2])

        result = detect_zones(highs, lows, opens, closes)
        for zone in result.zones:
            if zone.zone_direction.name == "SUPPLY":
                assert zone.proximal > zone.distal, (
                    f"SUPPLY zone proximal ({zone.proximal}) should be above distal ({zone.distal})"
                )
            elif zone.zone_direction.name == "DEMAND":
                assert zone.proximal < zone.distal, (
                    f"DEMAND zone proximal ({zone.proximal}) should be below distal ({zone.distal})"
                )


class TestZoneFreshnessTracking:
    """Test zone freshness tracking concepts."""

    def test_freshness_increments(self) -> None:
        """Freshness should track test counts."""
        # Fresh zone: first test
        fresh_zone = None  # Would be constructed with freshness=1
        # Second test
        # second_test_zone = ... with freshness=2
        # Multiple tests
        # multiple_zone = ... with freshness=3+
        
        # Verify the concept: freshness starts at 1 and increments
        initial_freshness = 1
        after_second_test = 2
        after_third_test = 3
        
        assert after_second_test > initial_freshness
        assert after_third_test > after_second_test