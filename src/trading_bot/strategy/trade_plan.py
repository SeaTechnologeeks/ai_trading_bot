"""
Trade Planning Layer.

Separates strategy signal generation from trade/risk planning.
Consumes GeneratedSignal from SignalGenerator and produces execution-ready
trade plans when SL/TP rules are defined, or marks signals as not execution-ready
when SL/TP remain undefined (per STRATEGY_SPEC).

This layer does NOT invent SL/TP rules - it applies them when defined via
configuration, or leaves signals non-executable when rules remain undefined.
"""

from __future__ import annotations

from typing import List, Optional

from .signal_generator import GeneratedSignal


class TradePlan:
    """Represents a trade plan derived from a signal, including SL/TP planning.

    Attributes:
        signal: The original GeneratedSignal from the strategy layer
        execution_ready: Whether the signal has defined SL/TP and can be executed
        stop_loss: Defined stop loss price (None = undefined per STRATEGY_SPEC)
        take_profit: Defined take profit price (None = undefined per STRATEGY_SPEC)
        reasoning: Human-readable justification for the plan
    """

    def __init__(
        self,
        signal: GeneratedSignal,
        execution_ready: bool,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
        reasoning: Optional[List[str]] = None
    ) -> None:
        self.signal = signal
        self.execution_ready = execution_ready
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.reasoning = reasoning or []


class TradePlanner:
    """Plans trades from signals, applying SL/TP rules when defined.

    When SL/TP rules are undefined (per STRATEGY_SPEC), all plans are
    marked as not execution-ready. This layer does not invent SL/TP rules -
    it expects them to be provided via configuration when defined.
    """

    def __init__(self, sl_tp_rules_enabled: bool = False) -> None:
        """Initialize the Trade Planner.

        Args:
            sl_tp_rules_enabled: Whether SL/TP rules are defined via configuration.
                                False = rules undefined (STRATEGY_SPEC UNDEFINED_RULES)
                                True = rules defined and configurable
        """
        self.sl_tp_rules_enabled = sl_tp_rules_enabled
        # In practice, when sl_tp_rules_enabled=True, actual rules would be loaded
        # from configuration files or environment variables, not hardcoded here.

    def plan_trade(self, signal: GeneratedSignal) -> TradePlan:
        """Create a trade plan from a signal.

        If SL/TP rules are undefined (per STRATEGY_SPEC), returns a plan that is
        not execution-ready. Does not invent SL/TP values.

        Args:
            signal: GeneratedSignal from SignalGenerator

        Returns:
            TradePlan with execution_ready=False when SL/TP undefined
        """
        if not self.sl_tp_rules_enabled:
            return TradePlan(
                signal=signal,
                execution_ready=False,
                stop_loss=None,
                take_profit=None,
                reasoning=["SL/TP rules undefined - not execution ready per STRATEGY_SPEC"]
            )

        # Future: when SL/TP rules are enabled and configured, apply them here
        # This branch remains unimplemented to avoid inventing SL/TP rules
        # Actual SL/TP calculation would come from configured rules, not this layer
        raise NotImplementedError(
            "SL/TP rule application not implemented - "
            "would load configured rules when sl_tp_rules_enabled=True"
        )