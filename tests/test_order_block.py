"""
Tests for Order Block (OB) Detection Module.

CRITICAL: These tests verify the STUB INTERFACE behavior only.
They do NOT test detection logic because the detection criteria
are UNDEFINED per STRATEGY_SPEC.md.

Tests cover:
- Type structure (OrderBlock, OrderBlockDirection, OrderBlockResult)
- Input validation (invalid/insufficient input)
- Look-ahead protection (detection_index parameter)
- No mutation of source candle data
- Stub returns empty results (not inventing detection rules)
- is_ob_filled helper (deterministic, no detection logic)
- ob_to_zone_confluence helper (deterministic overlap check)
- Duplicate prevention concept (interface supports deduplication)

NOTE: Tests for "valid OB detection" and "multiple OBs" are marked
as UNDEFINED_RULES because the specification does not define what
constitutes a valid OB or how multiple OBs should be detected.
"""

from __future__ import annotations

import copy

import numpy as np
import pytest

from trading_bot.strategy.ob_detection import (
    OrderBlock,
    OrderBlockDirection,
    OrderBlockResult,
    detect_order_blocks,
    is_ob_filled,
    ob_to_zone_confluence,
)


class TestOrderBlockDirection:
    """Test OrderBlockDirection enum."""

    def test_direction_values(self) -> None:
        """Both BULLISH and BEARISH directions must exist."""
        assert OrderBlockDirection.BULLISH is not None
        assert OrderBlockDirection.BEARISH is not None
        assert OrderBlockDirection.BULLISH != OrderBlockDirection.BEARISH

    def test_direction_names(self) -> None:
        """Direction names must be BULLISH and BEARISH."""
        assert OrderBlockDirection.BULLISH.name == "BULLISH"
        assert OrderBlockDirection.BEARISH.name == "BEARISH"


class TestOrderBlock:
    """Test OrderBlock NamedTuple structure."""

    def test_order_block_creation(self) -> None:
        """OrderBlock must be constructible with all required fields."""
        ob = OrderBlock(
            ob_id="ob_test_001",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BULLISH,
            ob_low=100.0,
            ob_high=105.0,
            candle_0_high=103.0,
            candle_0_low=100.0,
            candle_1_high=105.0,
            candle_1_low=102.0,
            timestamp=1000.0,
            filled=False,
            fill_timestamp=None,
        )
        assert ob.ob_id == "ob_test_001"
        assert ob.symbol == "XAUUSD"
        assert ob.timeframe == "H1"
        assert ob.direction == OrderBlockDirection.BULLISH
        assert ob.ob_low == 100.0
        assert ob.ob_high == 105.0
        assert ob.filled is False
        assert ob.fill_timestamp is None

    def test_order_block_boundaries(self) -> None:
        """OB boundaries must have low <= high."""
        ob = OrderBlock(
            ob_id="ob_test_002",
            symbol="XAUUSD",
            timeframe="M15",
            direction=OrderBlockDirection.BEARISH,
            ob_low=105.0,
            ob_high=110.0,
            candle_0_high=110.0,
            candle_0_low=107.0,
            candle_1_high=108.0,
            candle_1_low=105.0,
            timestamp=2000.0,
            filled=False,
            fill_timestamp=None,
        )
        assert ob.ob_low <= ob.ob_high

    def test_order_block_bearish_direction(self) -> None:
        """Bearish OB must use OrderBlockDirection.BEARISH."""
        ob = OrderBlock(
            ob_id="ob_test_003",
            symbol="GBPUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BEARISH,
            ob_low=1.20,
            ob_high=1.25,
            candle_0_high=1.25,
            candle_0_low=1.22,
            candle_1_high=1.23,
            candle_1_low=1.20,
            timestamp=3000.0,
            filled=False,
            fill_timestamp=None,
        )
        assert ob.direction == OrderBlockDirection.BEARISH

    def test_order_block_immutability(self) -> None:
        """OrderBlock is a NamedTuple and must be immutable."""
        ob = OrderBlock(
            ob_id="ob_test_004",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BULLISH,
            ob_low=100.0,
            ob_high=105.0,
            candle_0_high=103.0,
            candle_0_low=100.0,
            candle_1_high=105.0,
            candle_1_low=102.0,
            timestamp=4000.0,
            filled=False,
            fill_timestamp=None,
        )
        with pytest.raises(AttributeError):
            ob.ob_low = 101.0


class TestOrderBlockResult:
    """Test OrderBlockResult NamedTuple."""

    def test_result_creation(self) -> None:
        """OrderBlockResult must be constructible with empty order_blocks."""
        result = OrderBlockResult(
            order_blocks=[],
            detection_timestamp=1000.0,
            lookback_used=50,
            candles_scanned=49,
        )
        assert result.order_blocks == []
        assert result.detection_timestamp == 1000.0
        assert result.lookback_used == 50
        assert result.candles_scanned == 49

    def test_result_with_blocks(self) -> None:
        """OrderBlockResult must hold a list of OrderBlocks."""
        ob = OrderBlock(
            ob_id="ob_test",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BULLISH,
            ob_low=100.0,
            ob_high=105.0,
            candle_0_high=103.0,
            candle_0_low=100.0,
            candle_1_high=105.0,
            candle_1_low=102.0,
            timestamp=1000.0,
            filled=False,
            fill_timestamp=None,
        )
        result = OrderBlockResult(
            order_blocks=[ob],
            detection_timestamp=1000.0,
            lookback_used=50,
            candles_scanned=49,
        )
        assert len(result.order_blocks) == 1
        assert result.order_blocks[0].ob_id == "ob_test"


class TestDetectOrderBlocks:
    """Test detect_order_blocks stub interface.

    NOTE: These tests verify the STUB behavior — empty results,
    input validation, and look-ahead protection. They do NOT
    verify detection logic because the detection criteria are
    UNDEFINED per STRATEGY_SPEC.md.
    """

    def test_basic_signature(self) -> None:
        """detect_order_blocks must accept highs, lows, opens, closes."""
        import inspect
        sig = inspect.signature(detect_order_blocks)
        params = list(sig.parameters.keys())
        assert "highs" in params
        assert "lows" in params
        assert "opens" in params
        assert "closes" in params

    def test_returns_result_type(self) -> None:
        """detect_order_blocks must return an OrderBlockResult."""
        highs = np.array([1.0, 1.1, 1.2, 1.3, 1.4])
        lows = np.array([0.9, 1.0, 1.1, 1.2, 1.3])
        opens = np.array([0.95, 1.05, 1.15, 1.25, 1.35])
        closes = np.array([1.0, 1.1, 1.2, 1.3, 1.4])

        result = detect_order_blocks(highs, lows, opens, closes)
        assert isinstance(result, OrderBlockResult)

    def test_stub_returns_empty(self) -> None:
        """Stub must return empty order_blocks (detection not implemented)."""
        highs = np.array([1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6])
        lows = np.array([0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5])
        opens = np.array([0.95, 1.05, 1.15, 1.25, 1.35, 1.45, 1.55])
        closes = np.array([1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6])

        result = detect_order_blocks(highs, lows, opens, closes)
        assert result.order_blocks == []

    def test_invalid_empty_input(self) -> None:
        """Empty input arrays must raise ValueError."""
        with pytest.raises(ValueError, match="must not be empty"):
            detect_order_blocks(
                np.array([]), np.array([]), np.array([]), np.array([])
            )

    def test_invalid_inconsistent_lengths(self) -> None:
        """Inconsistent array lengths must raise ValueError."""
        highs = np.array([1.0, 2.0, 3.0])
        lows = np.array([1.0, 2.0])  # different length
        opens = np.array([1.0, 2.0, 3.0])
        closes = np.array([1.0, 2.0, 3.0])

        with pytest.raises(ValueError, match="Inconsistent array lengths"):
            detect_order_blocks(highs, lows, opens, closes)

    def test_insufficient_data(self) -> None:
        """Single candle must return empty result (not enough for any OB pattern)."""
        highs = np.array([1.0])
        lows = np.array([0.9])
        opens = np.array([0.95])
        closes = np.array([1.0])

        result = detect_order_blocks(highs, lows, opens, closes)
        assert result.order_blocks == []

    def test_lookahead_protection(self) -> None:
        """detection_index limits candles available for detection."""
        highs = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        lows = np.array([0.9, 1.9, 2.9, 3.9, 4.9])
        opens = np.array([0.95, 1.95, 2.95, 3.95, 4.95])
        closes = np.array([1.0, 2.0, 3.0, 4.0, 5.0])

        result = detect_order_blocks(
            highs, lows, opens, closes,
            symbol="XAUUSD",
            timeframe="H1",
            lookback=3,
            detection_index=2,  # Only first 3 candles available
        )
        assert result.candles_scanned == 2
        assert result.order_blocks == []

    def test_lookahead_no_future_candles_used(self) -> None:
        """detection_index must not consume future candles."""
        highs = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        lows = np.array([0.9, 1.9, 2.9, 3.9, 4.9])
        opens = np.array([0.95, 1.95, 2.95, 3.95, 4.95])
        closes = np.array([1.0, 2.0, 3.0, 4.0, 5.0])

        # With a detection_index in the middle of the data,
        # only candles up to that index should be scanned.
        result = detect_order_blocks(
            highs, lows, opens, closes,
            detection_index=1,
        )
        assert result.candles_scanned == 1
        assert result.order_blocks == []

    def test_default_lookback_not_exceeded(self) -> None:
        """lookback should cap the number of candles scanned."""
        n = 200
        highs = np.linspace(1.0, 2.0, n)
        lows = np.linspace(0.9, 1.9, n)
        opens = np.linspace(0.95, 1.95, n)
        closes = np.linspace(1.0, 2.0, n)

        result = detect_order_blocks(
            highs, lows, opens, closes,
            lookback=50,
        )
        assert result.lookback_used == 50

    def test_no_mutation_of_source_candle_data(self) -> None:
        """detect_order_blocks must not mutate the input arrays."""
        original = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        highs = copy.deepcopy(original)
        lows = copy.deepcopy(original)
        opens = copy.deepcopy(original)
        closes = copy.deepcopy(original)

        detect_order_blocks(highs, lows, opens, closes)

        assert np.array_equal(highs, original)
        assert np.array_equal(lows, original)
        assert np.array_equal(opens, original)
        assert np.array_equal(closes, original)

    def test_deterministic_result(self) -> None:
        """Same inputs must always produce the same result."""
        highs = np.array([1.0, 1.1, 1.2, 1.3, 1.4])
        lows = np.array([0.9, 1.0, 1.1, 1.2, 1.3])
        opens = np.array([0.95, 1.05, 1.15, 1.25, 1.35])
        closes = np.array([1.0, 1.1, 1.2, 1.3, 1.4])

        result1 = detect_order_blocks(highs, lows, opens, closes)
        result2 = detect_order_blocks(highs, lows, opens, closes)

        assert result1 == result2


class TestIsObFilled:
    """Test is_ob_filled helper function."""

    def test_bullish_ob_filled_when_below(self) -> None:
        """Bullish OB is filled when price goes below the OB range."""
        ob = OrderBlock(
            ob_id="ob_test",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BULLISH,
            ob_low=100.0,
            ob_high=105.0,
            candle_0_high=103.0,
            candle_0_low=100.0,
            candle_1_high=105.0,
            candle_1_low=102.0,
            timestamp=1000.0,
            filled=False,
            fill_timestamp=None,
        )
        assert not is_ob_filled(ob, 106.0)  # above range — not filled
        assert not is_ob_filled(ob, 100.0)  # at range boundary — not filled (strict)
        assert is_ob_filled(ob, 99.0)  # below range — filled

    def test_bearish_ob_filled_when_above(self) -> None:
        """Bearish OB is filled when price goes above the OB range."""
        ob = OrderBlock(
            ob_id="ob_test",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BEARISH,
            ob_low=100.0,
            ob_high=105.0,
            candle_0_high=105.0,
            candle_0_low=100.0,
            candle_1_high=103.0,
            candle_1_low=98.0,
            timestamp=1000.0,
            filled=False,
            fill_timestamp=None,
        )
        assert not is_ob_filled(ob, 99.0)  # below range — not filled
        assert not is_ob_filled(ob, 105.0)  # at range boundary — not filled (strict)
        assert is_ob_filled(ob, 106.0)  # above range — filled


class TestObToZoneConfluence:
    """Test ob_to_zone_confluence helper function.

    NOTE: The OVERLAP CHECK is deterministic; the SCORING
    (how much weight this confluence contributes) is UNDEFINED_RULE
    per STRATEGY_SPEC.md.
    """

    def test_no_zone_proximal_distal(self) -> None:
        """Object without proximal/distal must return no confluence."""
        ob = OrderBlock(
            ob_id="ob_test",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BULLISH,
            ob_low=100.0,
            ob_high=105.0,
            candle_0_high=103.0,
            candle_0_low=100.0,
            candle_1_high=105.0,
            candle_1_low=102.0,
            timestamp=1000.0,
            filled=False,
            fill_timestamp=None,
        )
        result = ob_to_zone_confluence(ob, object())
        assert result["has_confluence"] is False

    def test_confluence_on_overlap(self) -> None:
        """OB overlapping zone range should indicate confluence."""
        ob = OrderBlock(
            ob_id="ob_test",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BULLISH,
            ob_low=100.0,
            ob_high=105.0,
            candle_0_high=103.0,
            candle_0_low=100.0,
            candle_1_high=105.0,
            candle_1_low=102.0,
            timestamp=1000.0,
            filled=False,
            fill_timestamp=None,
        )
        zone = type("Zone", (), {"proximal": 102.0, "distal": 108.0})()

        result = ob_to_zone_confluence(ob, zone)
        assert result["has_confluence"] is True
        assert result["confluence_type"] == "overlap"
        assert "overlap_pct" in result
        assert result["overlap_pct"] > 0

    def test_no_confluence_when_disjoint(self) -> None:
        """OB disjoint from zone range should indicate no confluence."""
        ob = OrderBlock(
            ob_id="ob_test",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BULLISH,
            ob_low=100.0,
            ob_high=105.0,
            candle_0_high=103.0,
            candle_0_low=100.0,
            candle_1_high=105.0,
            candle_1_low=102.0,
            timestamp=1000.0,
            filled=False,
            fill_timestamp=None,
        )
        zone = type("Zone", (), {"proximal": 110.0, "distal": 120.0})()

        result = ob_to_zone_confluence(ob, zone)
        assert result["has_confluence"] is False
        assert result["confluence_type"] == "none"


class TestDuplicationPrevention:
    """Test deduplication concept at the interface level.

    NOTE: The DETECTION of duplicates is UNDEFINED_RULE per
    STRATEGY_SPEC.md (no duplicate prevention logic is implemented
    in the stub). This test verifies the interface CAN support it.
    """

    def test_result_can_hold_multiple_blocks(self) -> None:
        """OrderBlockResult can hold multiple detected blocks."""
        ob1 = OrderBlock(
            ob_id="ob_1",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BULLISH,
            ob_low=100.0,
            ob_high=105.0,
            candle_0_high=103.0,
            candle_0_low=100.0,
            candle_1_high=105.0,
            candle_1_low=102.0,
            timestamp=1000.0,
            filled=False,
            fill_timestamp=None,
        )
        ob2 = OrderBlock(
            ob_id="ob_2",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BEARISH,
            ob_low=200.0,
            ob_high=205.0,
            candle_0_high=205.0,
            candle_0_low=202.0,
            candle_1_high=203.0,
            candle_1_low=200.0,
            timestamp=2000.0,
            filled=False,
            fill_timestamp=None,
        )
        result = OrderBlockResult(
            order_blocks=[ob1, ob2],
            detection_timestamp=2000.0,
            lookback_used=1000,
            candles_scanned=999,
        )
        assert len(result.order_blocks) == 2
        assert result.order_blocks[0].ob_id == "ob_1"
        assert result.order_blocks[1].ob_id == "ob_2"

    def test_unique_ob_ids(self) -> None:
        """OrderBlock ids must be unique strings."""
        ob1 = OrderBlock(
            ob_id="ob_a",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BULLISH,
            ob_low=100.0,
            ob_high=105.0,
            candle_0_high=103.0,
            candle_0_low=100.0,
            candle_1_high=105.0,
            candle_1_low=102.0,
            timestamp=1000.0,
            filled=False,
            fill_timestamp=None,
        )
        ob2 = OrderBlock(
            ob_id="ob_b",
            symbol="XAUUSD",
            timeframe="H1",
            direction=OrderBlockDirection.BEARISH,
            ob_low=200.0,
            ob_high=205.0,
            candle_0_high=205.0,
            candle_0_low=202.0,
            candle_1_high=203.0,
            candle_1_low=200.0,
            timestamp=2000.0,
            filled=False,
            fill_timestamp=None,
        )
        assert ob1.ob_id != ob2.ob_id

    def test_duplicate_prevention_interface_support(self) -> None:
        """The stub interface returns a list that CAN be deduplicated.

        NOTE: The actual DUPLICATE DETECTION LOGIC is UNDEFINED_RULE
        per STRATEGY_SPEC.md (criterion for what counts as a duplicate
        OB is not specified). This test verifies the interface structure
        supports deduplication by the caller once the rule is defined.
        """
        result = OrderBlockResult(
            order_blocks=[],
            detection_timestamp=1000.0,
            lookback_used=0,
            candles_scanned=0,
        )
        # Interface supports deduplication via unique ob_id
        # (implementation to be defined by Bafo per UNDEFINED_RULE)
        assert isinstance(result.order_blocks, list)


# UNDEFINED_RULES MARKED TESTS
# ---------------------------------------------------------------------------
# The following test categories CANNOT be implemented deterministically
# because the STRATEGY_SPEC does not define the required rules.
# ---------------------------------------------------------------------------
#
# [UNDEFINED_RULE] "valid OB detection" - The spec does not define:
#   - What candle pattern constitutes an OB (UNDEFINED_RULE #1)
#   - How boundaries are calculated (UNDEFINED_RULE #2)
#   - Strength thresholds (UNDEFINED_RULE #3)
#   Therefore no deterministic "valid OB detection" test can be written.
#
# [UNDEFINED_RULE] "bullish/bearish direction detection" - The spec
#   does not define how a bullish vs bearish OB is identified from
#   candle data, only the resulting direction enum value.
#
# [UNDEFINED_RULE] "OB boundaries" - The spec does not define how
#   ob_low/ob_high should be derived from candles.
#
# [UNDEFINED_RULE] "multiple OBs" - The spec does not define how
#   multiple OBs are detected or how overlapping OBs are handled.
#
# [UNDEFINED_RULE] "interaction with the relevant zone" - The spec
#   does not define priority rules when an OB coincides with an
#   S/D zone (UNDEFINED_RULE #4) or how OBs integrate with the zone
#   system (UNDEFINED_RULE #5).
#
# If any future implementation defines these rules, the tests above
# should be upgraded from placeholder/interface tests to real
# deterministic behavior tests.
# ---------------------------------------------------------------------------
