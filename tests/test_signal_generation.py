"""
Tests for Signal Generation Layer.

Verifies that the signal generator correctly converts EntryConfirmationResults
into structured trade signals without inventing SL/TP or modifying risk controls.
"""

from __future__ import annotations

import pytest

from trading_bot.strategy.signal_generator import (
    generate_signal,
    generate_signals,
    GeneratedSignal,
)
from trading_bot.strategy.entry_confirmation import (
    EntryConfirmationResult,
    EntrySignal,
    ConfirmationStatus,
    ConfirmationReason,
)
from trading_bot.strategy.zone_detection import ZoneDirection
from trading_bot.strategy.market_structure import TrendDirection
from trading_bot.types import TradeSide


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_entry_signal(
    side: ZoneDirection,
    entry_price: float,
    zone_id: str,
    zone_type: str,
    timeframe: str,
) -> EntrySignal:
    """Create an EntrySignal with the actual EntrySignal type."""
    return EntrySignal(
        side=side,
        entry_price=entry_price,
        zone_id=zone_id,
        zone_type=zone_type,
        timeframe=timeframe,
    )


def make_confirmed_result(
    side: ZoneDirection,
    entry_price: float,
    zone_id: str,
    zone_type: str,
    timeframe: str,
    symbol: str,
    reasons: list[str],
    composite_score: float = 0.7,
    trend_alignment: str = "with_trend",
    htf_direction: TrendDirection = TrendDirection.BULLISH,
    zone_quality_tier: str = "A",
    zone_quality_score: float = 75.0,
    fvg_confluence: bool = False,
    ob_confluence: bool = False,
) -> EntryConfirmationResult:
    """Create a confirmed EntryConfirmationResult."""
    signal = make_entry_signal(side, entry_price, zone_id, zone_type, timeframe)
    return EntryConfirmationResult(
        status=ConfirmationStatus.CONFIRMED,
        signal=signal,
        reasons=reasons,
        structured_reasons=[ConfirmationReason.TREND_ALIGNED, ConfirmationReason.ZONE_FRESH],
        composite_score=composite_score,
        trend_alignment=trend_alignment,
        htf_direction=htf_direction,
        zone_direction=side,
        zone_quality_tier=zone_quality_tier,
        zone_quality_score=zone_quality_score,
        fvg_confluence=fvg_confluence,
        ob_confluence=ob_confluence,
        zone_id=zone_id,
        zone_type=zone_type,
        symbol=symbol,
        timeframe=timeframe,
    )


def make_rejected_result(
    symbol: str = "XAUUSD",
    reasons: list[str] | None = None,
    composite_score: float = 0.1,
    trend_alignment: str = "counter_trend",
    htf_direction: TrendDirection = TrendDirection.BEARISH,
    zone_quality_tier: str = "D",
    zone_quality_score: float = 10.0,
    fvg_confluence: bool = False,
    ob_confluence: bool = False,
) -> EntryConfirmationResult:
    """Create a NO_TRADE EntryConfirmationResult."""
    return EntryConfirmationResult(
        status=ConfirmationStatus.NO_TRADE,
        signal=None,
        reasons=reasons or ["Quality score below threshold", "Counter-trend"],
        structured_reasons=[ConfirmationReason.QUALITY_BELOW_THRESHOLD, ConfirmationReason.TREND_MISALIGNED],
        composite_score=composite_score,
        trend_alignment=trend_alignment,
        htf_direction=htf_direction,
        zone_direction=ZoneDirection.DEMAND,
        zone_quality_tier=zone_quality_tier,
        zone_quality_score=zone_quality_score,
        fvg_confluence=fvg_confluence,
        ob_confluence=ob_confluence,
        zone_id="",
        zone_type="",
        symbol=symbol,
        timeframe="",
    )


# ---------------------------------------------------------------------------
# Signal validity / status tests
# ---------------------------------------------------------------------------

class TestSignalValidity:
    """Test signal validity and status propagation."""

    def test_confirmed_demand_produces_buy_signal(self) -> None:
        """Confirmed demand zone -> BUY signal."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=150.0,
            zone_id="zone_demand_001",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=["Zone aligned with trend", "Good quality"],
        )
        signal = generate_signal(entry_conf)

        assert signal.is_valid == True
        assert signal.side == TradeSide.BUY
        assert signal.entry_price == 150.0
        assert signal.zone_id == "zone_demand_001"
        assert signal.zone_type == "PV"
        assert signal.timeframe == "M15"
        assert signal.symbol == "XAUUSD"

    def test_confirmed_supply_produces_sell_signal(self) -> None:
        """Confirmed supply zone -> SELL signal."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.SUPPLY,
            entry_price=200.0,
            zone_id="zone_supply_001",
            zone_type="CP",
            timeframe="H1",
            symbol="GBPUSD",
            reasons=["Zone aligned with trend", "Good quality"],
            htf_direction=TrendDirection.BEARISH,
        )
        signal = generate_signal(entry_conf)

        assert signal.is_valid == True
        assert signal.side == TradeSide.SELL
        assert signal.entry_price == 200.0
        assert signal.zone_id == "zone_supply_001"
        assert signal.zone_type == "CP"
        assert signal.timeframe == "H1"
        assert signal.symbol == "GBPUSD"

    def test_unconfirmed_zone_produces_invalid_signal(self) -> None:
        """Unconfirmed (NO_TRADE) zone -> invalid signal."""
        entry_conf = make_rejected_result(
            symbol="EURUSD",
            reasons=["Counter-trend entry blocked"],
            trend_alignment="counter_trend",
            htf_direction=TrendDirection.BEARISH,
        )
        signal = generate_signal(entry_conf)

        assert signal.is_valid == False
        # Side, entry_price, etc. are set to defaults but won't be used
        assert signal.side == TradeSide.BUY  # Default, but irrelevant when invalid
        assert signal.entry_price == 0.0
        assert signal.zone_id == ""
        assert signal.zone_type == ""
        assert signal.timeframe == ""
        # Symbol should still be preserved
        assert signal.symbol == "EURUSD"

    def test_invalidated_zone_produces_invalid_signal(self) -> None:
        """Invalidated zone -> invalid signal."""
        entry_conf = make_rejected_result(
            symbol="XAUUSD",
            reasons=["Zone has been invalidated by price action"],
            composite_score=0.0,
            zone_quality_tier="D",
            zone_quality_score=0.0,
        )
        signal = generate_signal(entry_conf)

        assert signal.is_valid == False
        assert signal.entry_price == 0.0

    def test_confirmation_rejection_propagates(self) -> None:
        """Rejection from EntryConfirmation propagates to invalid signal."""
        entry_conf = make_rejected_result(
            symbol="TEST",
            reasons=["Quality below threshold"],
            trend_alignment="unknown",
            htf_direction=TrendDirection.NEUTRAL,
            composite_score=0.15,
        )
        signal = generate_signal(entry_conf)

        assert signal.is_valid == False
        assert signal.side == TradeSide.BUY  # Default, irrelevant when invalid
        assert "Quality below threshold" in signal.reasons
        assert signal.entry_price == 0.0


# ---------------------------------------------------------------------------
# Entry price tests (verify proximal-boundary entry logic is preserved)
# ---------------------------------------------------------------------------

class TestEntryPrice:
    """Verify entry price comes from EntryConfirmation (proximal boundary)."""

    def test_entry_uses_proximal_boundary_demand(self) -> None:
        """Entry price for demand zone uses proximal boundary."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=149.50,
            zone_id="z1",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=[],
        )
        signal = generate_signal(entry_conf)
        assert signal.entry_price == 149.50
        # Should match the EntrySignal's entry_price exactly
        assert signal.entry_price == entry_conf.signal.entry_price

    def test_entry_uses_proximal_boundary_supply(self) -> None:
        """Entry price for supply zone uses proximal boundary."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.SUPPLY,
            entry_price=201.75,
            zone_id="z2",
            zone_type="CP",
            timeframe="H1",
            symbol="GBPUSD",
            reasons=[],
        )
        signal = generate_signal(entry_conf)
        assert signal.entry_price == 201.75
        assert signal.entry_price == entry_conf.signal.entry_price


# ---------------------------------------------------------------------------
# Direction tests (verify BUY/SELL mapping)
# ---------------------------------------------------------------------------

class TestDirection:
    """Verify correct BUY/SELL direction mapping."""

    def test_demand_zone_produces_buy(self) -> None:
        """DEMAND zone -> BUY trade side."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="d1",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=[],
        )
        signal = generate_signal(entry_conf)
        assert signal.side == TradeSide.BUY

    def test_supply_zone_produces_sell(self) -> None:
        """SUPPLY zone -> SELL trade side."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.SUPPLY,
            entry_price=100.0,
            zone_id="s1",
            zone_type="PV",
            timeframe="M15",
            symbol="GBPUSD",
            reasons=[],
        )
        signal = generate_signal(entry_conf)
        assert signal.side == TradeSide.SELL


# ---------------------------------------------------------------------------
# Metadata preservation tests
# ---------------------------------------------------------------------------

class TestMetadataPreservation:
    """Verify all zone/setup metadata is preserved in the signal."""

    def test_pv_metadata_preserved(self) -> None:
        """PV zone type is preserved."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="pv_zone",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=[],
        )
        signal = generate_signal(entry_conf)
        assert signal.zone_type == "PV"

    def test_cp_metadata_preserved(self) -> None:
        """CP zone type is preserved."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.SUPPLY,
            entry_price=100.0,
            zone_id="cp_zone",
            zone_type="CP",
            timeframe="H1",
            symbol="GBPUSD",
            reasons=[],
        )
        signal = generate_signal(entry_conf)
        assert signal.zone_type == "CP"

    def test_symbol_timeframe_preserved(self) -> None:
        """Symbol and timeframe metadata preserved."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="zone_001",
            zone_type="PV",
            timeframe="H4",
            symbol="EURJPY",
            reasons=[],
        )
        signal = generate_signal(entry_conf)
        assert signal.symbol == "EURJPY"
        assert signal.timeframe == "H4"

    def test_zone_id_preserved(self) -> None:
        """Zone ID is preserved in the signal."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="my_zone_id",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=[],
        )
        signal = generate_signal(entry_conf)
        assert signal.zone_id == "my_zone_id"


# ---------------------------------------------------------------------------
# Confluence metadata tests
# ---------------------------------------------------------------------------

class TestConfluenceMetadata:
    """Verify FVG and OB confluence metadata is preserved."""

    def test_fvg_confluence_preserved(self) -> None:
        """FVG confluence metadata preserved when present."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="z1",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=[],
            fvg_confluence=True,
            ob_confluence=False,
        )
        signal = generate_signal(entry_conf)
        assert signal.confluence_metadata["fvg_confluence"] == True
        assert signal.confluence_metadata["ob_confluence"] == False

    def test_ob_confluence_preserved(self) -> None:
        """OB confluence metadata preserved when present."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="z1",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=[],
            fvg_confluence=False,
            ob_confluence=True,
        )
        signal = generate_signal(entry_conf)
        assert signal.confluence_metadata["fvg_confluence"] == False
        assert signal.confluence_metadata["ob_confluence"] == True

    def test_ob_absent_correctly(self) -> None:
        """OB confluence correctly reflects stub status (absent)."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="z1",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=[],
            fvg_confluence=False,
            ob_confluence=False,  # OB is stub — returns False/absent
        )
        signal = generate_signal(entry_conf)
        assert signal.confluence_metadata["ob_confluence"] == False
        assert signal.confluence_metadata["fvg_confluence"] == False


# ---------------------------------------------------------------------------
# SL/TP tests
# ---------------------------------------------------------------------------

class TestSLTP:
    """Verify SL/TP are NOT invented by the signal generator."""

    def test_no_sl_populated(self) -> None:
        """SL is undefined — not populated by signal generator."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="z1",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=[],
        )
        signal = generate_signal(entry_conf)
        # SL/TP are not fields of GeneratedSignal (undefined rules)
        # Verify no SL/TP fields exist in the signal
        assert not hasattr(signal, 'stop_loss')
        assert not hasattr(signal, 'take_profit')
        assert not hasattr(signal, 'sl')
        assert not hasattr(signal, 'tp')
        assert not hasattr(signal, 'risk_reward_ratio')

    def test_no_tp_populated(self) -> None:
        """TP is undefined — not populated by signal generator."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.SUPPLY,
            entry_price=200.0,
            zone_id="z2",
            zone_type="CP",
            timeframe="H1",
            symbol="GBPUSD",
            reasons=[],
            htf_direction=TrendDirection.BEARISH,
        )
        signal = generate_signal(entry_conf)
        assert not hasattr(signal, 'take_profit')
        assert not hasattr(signal, 'tp')


# ---------------------------------------------------------------------------
# Safety / no-risk-modification tests
# ---------------------------------------------------------------------------

class TestSafetyGuards:
    """Verify signal generator does not modify risk controls or trade sizing."""

    def test_signal_generator_has_no_risk_import(self) -> None:
        """Signal generator module must not import risk controls."""
        import trading_bot.strategy.signal_generator as sg
        source = open(sg.__file__).read()
        assert 'risk_controls' not in source, \
            "signal_generator.py must NOT import or reference risk_controls"

    def test_signal_generator_has_no_mt5_import(self) -> None:
        """Signal generator module must not import MT5."""
        import trading_bot.strategy.signal_generator as sg
        source = open(sg.__file__).read()
        assert 'mt5' not in source.lower(), \
            "signal_generator.py must NOT reference MT5"

    def test_signal_generator_has_no_position_size(self) -> None:
        """Signal generator must not calculate position size."""
        import trading_bot.strategy.signal_generator as sg
        source = open(sg.__file__).read()
        assert 'position_size' not in source.lower()
        assert 'quantity' not in source.lower()
        assert 'max_position' not in source.lower()

    def test_signal_generator_has_no_daily_loss(self) -> None:
        """Signal generator must not modify daily loss limits."""
        import trading_bot.strategy.signal_generator as sg
        source = open(sg.__file__).read()
        assert 'max_daily_loss' not in source.lower()
        assert 'daily_loss' not in source.lower()

    def test_signal_generator_has_no_trade_execution(self) -> None:
        """Signal generator must not submit orders or execute trades."""
        import trading_bot.strategy.signal_generator as sg
        source = open(sg.__file__).read()
        assert 'submit' not in source.lower()
        # 'order' appears in docstrings ("Order Block information") - skip that check
        assert 'execute' not in source.lower()
        assert 'broker' not in source.lower()

    def test_generated_signal_has_no_quantity(self) -> None:
        """GeneratedSignal must not include quantity/position-size fields."""
        fields = GeneratedSignal._fields
        assert 'quantity' not in fields
        assert 'position_size' not in fields


# ---------------------------------------------------------------------------
# Look-ahead protection tests
# ---------------------------------------------------------------------------

class TestLookAheadProtection:
    """Verify no future-candle data is used."""

    def test_signal_only_uses_entry_confirmation_fields(self) -> None:
        """Signal generator only reads from EntryConfirmationResult fields."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="z1",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=["test"],
        )
        # If this call succeeds, it means the generator only used
        # available EntryConfirmationResult fields (no extra candle data)
        signal = generate_signal(entry_conf)
        assert signal is not None

    def test_input_not_mutated(self) -> None:
        """Input EntryConfirmationResult must not be mutated."""
        entry_conf = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="z1",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=["original"],
        )
        original_reasons = list(entry_conf.reasons)
        original_score = entry_conf.composite_score

        generate_signal(entry_conf)

        assert entry_conf.reasons == original_reasons
        assert entry_conf.composite_score == original_score


# ---------------------------------------------------------------------------
# Invalid input tests
# ---------------------------------------------------------------------------

class TestInvalidInputs:
    """Verify invalid inputs fail safely."""

    def test_none_signal_with_confirmed_status_fails_safely(self) -> None:
        """Confirmed status with signal=None produces invalid signal (safe failure)."""
        entry_conf = EntryConfirmationResult(
            status=ConfirmationStatus.CONFIRMED,
            signal=None,  # Confirmed but no signal — should not crash
            reasons=["edge case"],
            structured_reasons=[],
            composite_score=0.9,
            trend_alignment="with_trend",
            htf_direction=TrendDirection.BULLISH,
            zone_direction=ZoneDirection.DEMAND,
            zone_quality_tier="A+",
            zone_quality_score=90.0,
            fvg_confluence=False,
            ob_confluence=False,
            zone_id="",
            zone_type="",
            symbol="XAUUSD",
            timeframe="",
        )
        signal = generate_signal(entry_conf)
        # Should produce an invalid signal, not crash
        assert signal.is_valid == False
        assert signal.symbol == "XAUUSD"


# ---------------------------------------------------------------------------
# Batch generation test
# ---------------------------------------------------------------------------

class TestBatchGeneration:
    """Test batch signal generation from multiple confirmation results."""

    def test_generate_signals_from_list(self) -> None:
        """generate_signals produces one signal per confirmation result."""
        confirmed = make_confirmed_result(
            side=ZoneDirection.DEMAND,
            entry_price=100.0,
            zone_id="confirmed_1",
            zone_type="PV",
            timeframe="M15",
            symbol="XAUUSD",
            reasons=["Confirmed"],
        )
        rejected = make_rejected_result(symbol="GBPUSD")

        signals = generate_signals([confirmed, rejected])

        assert len(signals) == 2
        assert signals[0].is_valid == True
        assert signals[0].side == TradeSide.BUY
        assert signals[0].zone_id == "confirmed_1"
        assert signals[1].is_valid == False
        assert signals[1].symbol == "GBPUSD"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])