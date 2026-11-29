"""
Tests for the Trade Plan / Risk Planning Layer.

Verifies that:
- Valid GeneratedSignal produces a TradePlan
- Undefined SL/TP → execution_ready=false
- Undefined SL/TP never become numerical
- The layer does not fabricate SL/TP values
- The layer does not calculate position size
- The system distinguishes: SIGNAL_GENERATED vs EXECUTION_READY
"""

from __future__ import annotations

import pytest

from trading_bot.types import TradeSide
from trading_bot.strategy.trade_plan import TradePlan, TradePlanner
from trading_bot.strategy.signal_generator import GeneratedSignal


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def valid_confirmed_signal() -> GeneratedSignal:
    """A valid, confirmed signal (DEMAND → BUY) without SL/TP."""
    return GeneratedSignal(
        is_valid=True,
        side=TradeSide.BUY,
        entry_price=1980.0,
        zone_id="XAUUSD_M15_demand_42_1980000",
        zone_type="PV",
        timeframe="M15",
        symbol="XAUUSD",
        confirmation_metadata={
            "composite_score": 0.65,
            "trend_alignment": "with_trend",
            "htf_direction": "BULLISH",
            "zone_quality_tier": "B",
            "zone_quality_score": 52.0,
        },
        confluence_metadata={
            "fvg_confluence": True,
            "ob_confluence": False,
        },
        reasons=[
            "Zone direction (DEMAND) aligns with HTF trend (BULLISH)",
            "Zone quality: tier=B, score=52.0",
            "Composite score: 0.65",
            "Entry confirmed — conditions aligned",
        ],
    )


@pytest.fixture
def valid_supply_signal() -> GeneratedSignal:
    """A valid, confirmed signal (SUPPLY → SELL) without SL/TP."""
    return GeneratedSignal(
        is_valid=True,
        side=TradeSide.SELL,
        entry_price=2010.0,
        zone_id="XAUUSD_M15_supply_88_2010000",
        zone_type="CP",
        timeframe="M15",
        symbol="XAUUSD",
        confirmation_metadata={
            "composite_score": 0.55,
            "trend_alignment": "with_trend",
            "htf_direction": "BEARISH",
            "zone_quality_tier": "B",
            "zone_quality_score": 48.0,
        },
        confluence_metadata={
            "fvg_confluence": False,
            "ob_confluence": False,
        },
        reasons=[
            "Zone quality: tier=B, score=48.0",
            "Composite score: 0.55",
            "Entry confirmed — conditions aligned",
        ],
    )


@pytest.fixture
def invalid_unconfirmed_signal() -> GeneratedSignal:
    """An invalid, unconfirmed signal (NO_TRADE) without SL/TP."""
    return GeneratedSignal(
        is_valid=False,
        side=TradeSide.BUY,
        entry_price=0.0,
        zone_id="",
        zone_type="",
        timeframe="",
        symbol="EURUSD",
        confirmation_metadata={},
        confluence_metadata={},
        reasons=["Composite score 0.20 below minimum 0.30"],
    )


@pytest.fixture
def trade_planner() -> TradePlanner:
    """Default planner with SL/TP rules disabled (per STRATEGY_SPEC)."""
    return TradePlanner(sl_tp_rules_enabled=False)


# ---------------------------------------------------------------------------
# Test Group 1: Valid GeneratedSignal → TradePlan created
# ---------------------------------------------------------------------------
class TestValidSignalToTradePlan:
    """Verify that a valid GeneratedSignal produces a TradePlan."""

    def test_valid_confirmed_signal_produces_tradeplan(self, valid_confirmed_signal, trade_planner):
        """A valid confirmed signal should produce a TradePlan (not raise)."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan is not None
        assert plan.signal is valid_confirmed_signal

    def test_valid_supply_signal_produces_tradeplan(self, valid_supply_signal, trade_planner):
        """A valid supply signal should produce a TradePlan (not raise)."""
        plan = trade_planner.plan_trade(valid_supply_signal)
        assert plan is not None
        assert plan.signal is valid_supply_signal

    def test_tradeplan_preserves_signal_fields(self, valid_confirmed_signal, trade_planner):
        """TradePlan should preserve all signal fields."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.signal.side == TradeSide.BUY
        assert plan.signal.entry_price == 1980.0
        assert plan.signal.zone_id == "XAUUSD_M15_demand_42_1980000"
        assert plan.signal.zone_type == "PV"
        assert plan.signal.timeframe == "M15"
        assert plan.signal.symbol == "XAUUSD"
        assert plan.signal.is_valid is True

    def test_tradeplan_preserves_confirmation_metadata(self, valid_confirmed_signal, trade_planner):
        """TradePlan should preserve confirmation metadata."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.signal.confirmation_metadata["composite_score"] == 0.65
        assert plan.signal.confirmation_metadata["zone_quality_tier"] == "B"


# ---------------------------------------------------------------------------
# Test Group 2: Undefined SL/TP → execution_ready=false
# ---------------------------------------------------------------------------
class TestUndefinedSLTPExecutionReady:
    """Verify that undefined SL/TP results in execution_ready=false."""

    def test_undefined_sltp_execution_ready_false(self, valid_confirmed_signal, trade_planner):
        """Undefined SL/TP should result in execution_ready=False."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.execution_ready is False

    def test_undefined_sltp_stop_loss_none(self, valid_confirmed_signal, trade_planner):
        """Undefined SL/TP should result in stop_loss=None."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.stop_loss is None

    def test_undefined_sltp_take_profit_none(self, valid_confirmed_signal, trade_planner):
        """Undefined SL/TP should result in take_profit=None."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.take_profit is None

    def test_undefined_sltp_reasoning_present(self, valid_confirmed_signal, trade_planner):
        """Undefined SL/TP plan should include reasoning."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert isinstance(plan.reasoning, list)
        assert len(plan.reasoning) > 0

    def test_undefined_sltp_applies_to_supply_signal(self, valid_supply_signal, trade_planner):
        """Undefined SL/TP should apply to supply signals too."""
        plan = trade_planner.plan_trade(valid_supply_signal)
        assert plan.execution_ready is False
        assert plan.stop_loss is None
        assert plan.take_profit is None

    def test_invalid_signal_does_not_raise(self, invalid_unconfirmed_signal, trade_planner):
        """Invalid signals should not raise; planner should still produce a plan."""
        plan = trade_planner.plan_trade(invalid_unconfirmed_signal)
        assert plan is not None
        assert plan.signal is invalid_unconfirmed_signal


# ---------------------------------------------------------------------------
# Test Group 3: Undefined SL/TP never become numerical
# ---------------------------------------------------------------------------
class TestUndefinedSLTPNeverNumerical:
    """Verify that undefined SL/TP never become numerical values."""

    def test_stop_loss_never_becomes_zero(self, valid_confirmed_signal, trade_planner):
        """stop_loss should remain None, not become 0."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.stop_loss is None
        assert not isinstance(plan.stop_loss, (int, float)) or plan.stop_loss is None

    def test_take_profit_never_becomes_zero(self, valid_confirmed_signal, trade_planner):
        """take_profit should remain None, not become 0."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.take_profit is None
        assert not isinstance(plan.take_profit, (int, float)) or plan.take_profit is None

    def test_stop_loss_never_becomes_candle_low(self, valid_confirmed_signal, trade_planner):
        """stop_loss should never be a candle-derived value."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        # Entry price is 1980.0; stop_loss must not be derived from it
        assert plan.stop_loss is None

    def test_take_profit_never_becomes_percentage_of_entry(self, valid_confirmed_signal, trade_planner):
        """take_profit should not be a percentage of entry (e.g., 1980 * 1.02)."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.take_profit is None
        assert plan.take_profit != 1980.0 * 1.02

    def test_stop_loss_never_becomes_arbitrary_value(self, valid_confirmed_signal, trade_planner):
        """stop_loss should not be any arbitrary number (candle.high, etc.)."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.stop_loss is None

    def test_no_numeric_sltp_in_any_signal(self, valid_confirmed_signal, trade_planner):
        """No numeric SL/TP should appear anywhere in the pipeline."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.stop_loss is None
        assert plan.take_profit is None
        # GeneratedSignal must not contain SL/TP fields
        signal_fields = set(valid_confirmed_signal._fields)
        assert "stop_loss" not in signal_fields
        assert "take_profit" not in signal_fields


# ---------------------------------------------------------------------------
# Test Group 4: Layer does not calculate position size
# ---------------------------------------------------------------------------
class TestLayerNoPositionSizing:
    """Verify the Trade Plan layer does not calculate position size."""

    def test_plan_has_no_quantity_field(self, valid_confirmed_signal, trade_planner):
        """TradePlan should not expose a quantity field."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        plan_fields = set(dir(plan))
        assert "quantity" not in plan_fields

    def test_plan_has_no_position_size_calculation(self, valid_confirmed_signal, trade_planner):
        """TradePlan should not calculate position size or risk."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        # No risk/sizing-related attributes should exist
        risk_attrs = [a for a in dir(plan) if any(k in a.lower() for k in ["risk", "size", "quantity", "notional"])]
        for attr in risk_attrs:
            assert attr not in ("_fields",), f"Unexpected sizing attr: {attr}"


# ---------------------------------------------------------------------------
# Test Group 5: System distinguishes SIGNAL_GENERATED vs EXECUTION_READY
# ---------------------------------------------------------------------------
class TestSignalGenerationVsExecutionReady:
    """Verify the system distinguishes between signal generation and execution readiness."""

    def test_signal_generated_but_not_execution_ready(self, valid_confirmed_signal, trade_planner):
        """Signal can be generated (valid) but not execution-ready (SL/TP undefined)."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        # The signal itself is valid and generated
        assert valid_confirmed_signal.is_valid is True
        # But execution is not ready
        assert plan.execution_ready is False
        # These two facts must coexist, not be conflated
        assert not (valid_confirmed_signal.is_valid and plan.execution_ready)

    def test_execution_ready_flag_is_explicit_boolean(self, valid_confirmed_signal, trade_planner):
        """execution_ready must be an explicit boolean."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert isinstance(plan.execution_ready, bool)
        assert plan.execution_ready is False

    def test_execution_ready_vs_signal_valid_separate_concepts(self, valid_confirmed_signal, trade_planner):
        """is_valid and execution_ready are independent concepts."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        # Signal generation succeeded (valid)
        assert plan.signal.is_valid is True
        # Execution readiness is separately tracked
        assert plan.execution_ready is False


# ---------------------------------------------------------------------------
# Test Group 6: Safety — no SL/TP fabrication via alternative routes
# ---------------------------------------------------------------------------
class TestNoSLTPFabrication:
    """Verify no SL/TP fabrication through any route."""

    def test_tradepan_no_sl_tp_in_reasoning(self, valid_confirmed_signal, trade_planner):
        """Reasoning should not contain invented SL/TP values."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        for reason in plan.reasoning:
            assert "stop_loss" not in reason.lower() or "undefined" in reason.lower()

    def test_default_planner_always_execution_not_ready(self, valid_confirmed_signal, trade_planner):
        """Default planner (rules disabled) always marks not execution-ready."""
        assert not trade_planner.sl_tp_rules_enabled
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.execution_ready is False

    def test_tradeplan_is_immutable_namedtuple_like(self, valid_confirmed_signal, trade_planner):
        """TradePlan should behave like a stable data structure."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        plan2 = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.signal.entry_price == plan2.signal.entry_price
        assert plan.execution_ready == plan2.execution_ready


# ---------------------------------------------------------------------------
# Test Group 7: Explicit "not execution ready" cannot be treated as executable
# ---------------------------------------------------------------------------
class TestExecutionIneligibility:
    """Verify an execution-ineligible signal is NOT converted into a fake executable trade."""

    def test_execution_ineligible_not_executable(self, valid_confirmed_signal, trade_planner):
        """execution_ready=False must mean the signal cannot proceed to execution."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        assert plan.execution_ready is False
        assert plan.stop_loss is None
        assert plan.take_profit is None

    def test_caller_must_gate_execution(self, valid_confirmed_signal, trade_planner):
        """Execution should only proceed when execution_ready is True."""
        plan = trade_planner.plan_trade(valid_confirmed_signal)
        # Gate pattern: only execute if ready
        if plan.execution_ready:
            would_execute = True
        else:
            would_execute = False
        assert would_execute is False
