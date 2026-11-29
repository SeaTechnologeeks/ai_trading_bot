"""
Trade Analyzer - Trade outcome tracking and analytics.

Calculates performance metrics directly from trade history.
Provides comprehensive analytics including win rate, average R,
expectancy, profit factor, drawdowns, consecutive streaks, and
holding time analysis.

All metrics computed from actual trade records - no downstream derivation required.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, NamedTuple, Optional


class PerformanceMetrics(NamedTuple):
    """Named tuple for performance metrics output."""
    total_trades: int
    filled_trades: int
    no_fill_trades: int
    wins: int
    losses: int
    breakevens: int
    partial_exits: int
    win_rate: float
    average_r: float
    total_r: float
    expectancy: float
    profit_factor: float
    maximum_drawdown: float
    maximum_consecutive_losses: int
    maximum_consecutive_wins: int
    average_holding_time: float
    total_pnl: float
    trades_per_day: float
    trades_per_month: float


class TradeAnalyzer:
    """Analyzer that calculates performance metrics from trade history.

    Computes all required metrics directly from trade records without
    requiring downstream derivation. Supports instrument-specific pip
    handling and configurable spread/slippage effects.

    Metrics calculated:
    - Basic counts: total, filled, no-fill, wins/losses/breakevens/partials
    - Derived rates: win rate, average R, expectancy, profit factor
    - Risk metrics: maximum drawdown, consecutive streaks
    - Temporal metrics: average holding time, trades/day, trades/month
    """

    def __init__(self) -> None:
        """Initialize trade analyzer."""
        pass

    def analyze(self, trade_history: List[Any]) -> PerformanceMetrics:
        """Analyze trade history and compute performance metrics.

        Args:
            trade_history: List of trade records (TradeRecord or dict-like)

        Returns:
            PerformanceMetrics named tuple with all computed metrics
        """
        if not trade_history:
            return PerformanceMetrics(
                total_trades=0,
                filled_trades=0,
                no_fill_trades=0,
                wins=0,
                losses=0,
                breakevens=0,
                partial_exits=0,
                win_rate=0.0,
                average_r=0.0,
                total_r=0.0,
                expectancy=0.0,
                profit_factor=1.0,
                maximum_drawdown=0.0,
                maximum_consecutive_losses=0,
                maximum_consecutive_wins=0,
                average_holding_time=0.0,
                total_pnl=0.0,
                trades_per_day=0.0,
                trades_per_month=0.0,
            )

        count = len(trade_history)

        # Convert to dict-like if needed
        trades = []
        for t in trade_history:
            if hasattr(t, '_asdict'):
                # NamedTuple
                d = t._asdict()
                trades.append(d)
            elif isinstance(t, dict):
                trades.append(t)
            else:
                # Try to convert
                trades.append(self._trade_to_dict(t))

        # Basic counts - use outcome-based counting for consistency with execution simulator
        # filled = all trades with outcome win/loss/breakeven (not no_fill)
        # NO_FILL trades are NOT counted as filled
        filled = sum(1 for t in trades if t.get("outcome") in ("win", "loss", "breakeven"))
        no_fill = sum(1 for t in trades if t.get("outcome") == "no_fill")
        wins = sum(1 for t in trades if t.get("outcome") == "win")
        losses = sum(1 for t in trades if t.get("outcome") == "loss")
        breakevens = sum(1 for t in trades if t.get("outcome") == "breakeven")
        partials = sum(1 for t in trades if t.get("outcome") == "partial")

        # Win rate (based on filled trades only)
        win_rate = wins / filled if filled > 0 else 0.0

        # Average R multiple and total R
        r_multiples = []
        for t in trades:
            r = t.get("r_multiple", 0.0)
            if r is not None and isinstance(r, (int, float)):
                r_multiples.append(float(r))

        avg_r = sum(r_multiples) / len(r_multiples) if r_multiples else 0.0
        total_r = sum(r_multiples)

        # Expectancy: expected value per trade
        expectancy = total_r / count if count > 0 else 0.0

        # Profit factor: gross gains / gross losses
        gross_wins = sum(t.get("pnl", 0.0) for t in trades if t.get("pnl", 0.0) > 0)
        gross_losses = abs(sum(t.get("pnl", 0.0) for t in trades if t.get("pnl", 0.0) < 0))
        profit_factor = gross_wins / gross_losses if gross_losses > 0 else (
            float('inf') if gross_wins > 0 else 1.0
        )

        # Maximum drawdown (running PnL peak-to-trough)
        max_dd, running_pnl, peak = self._calculate_max_drawdown(trades)

        # Consecutive streaks
        max_consec_losses, max_consec_wins = self._calculate_consecutive_streaks(trades)

        # Average holding time
        holding_times = []
        for t in trades:
            ht = t.get("holding_time_bars", 0)
            if ht and ht > 0:
                holding_times.append(float(ht))
        avg_holding_time = sum(holding_times) / len(holding_times) if holding_times else 0.0

        # Total PnL
        total_pnl = sum(t.get("pnl", 0.0) for t in trades)

        # Trades per day and per month (approximate based on date span)
        trades_per_day, trades_per_month = self._calculate_trades_per_timeframe(trades)

        return PerformanceMetrics(
            total_trades=count,
            filled_trades=filled,
            no_fill_trades=no_fill,
            wins=wins,
            losses=losses,
            breakevens=breakevens,
            partial_exits=partials,
            win_rate=round(win_rate, 4),
            average_r=round(avg_r, 4),
            total_r=round(total_r, 4),
            expectancy=round(expectancy, 4),
            profit_factor=round(profit_factor, 4) if profit_factor != float('inf') else float('inf'),
            maximum_drawdown=round(max_dd, 4),
            maximum_consecutive_losses=max_consec_losses,
            maximum_consecutive_wins=max_consec_wins,
            average_holding_time=round(avg_holding_time, 2),
            total_pnl=round(total_pnl, 4),
            trades_per_day=round(trades_per_day, 2),
            trades_per_month=round(trades_per_month, 2),
        )

    def _trade_to_dict(self, trade: Any) -> Dict[str, Any]:
        """Convert a trade object to dict, handling NamedTuples and objects."""
        if hasattr(trade, '_asdict'):
            return trade._asdict()
        elif hasattr(trade, '__dict__'):
            return trade.__dict__
        elif isinstance(trade, dict):
            return trade
        else:
            # Try common attribute names
            d = {}
            for attr in ["setup_id", "status", "entry_price", "exit_price",
                         "sl_price", "tp_price", "pnl", "r_multiple",
                         "outcome", "holding_time_bars"]:
                if hasattr(trade, attr):
                    d[attr] = getattr(trade, attr)
            return d

    def _calculate_max_drawdown(self, trades: List[Dict]) -> Tuple[float, float, float]:
        """Calculate maximum drawdown from equity curve.

        Returns:
            (max_drawdown, running_pnl, peak) tuple
        """
        running_pnl = 0.0
        peak = 0.0
        max_dd = 0.0

        for t in trades:
            pnl = t.get("pnl", 0.0) or 0.0
            running_pnl += pnl
            if running_pnl > peak:
                peak = running_pnl
            dd = peak - running_pnl
            max_dd = max(max_dd, dd)

        return max_dd, running_pnl, peak

    def _calculate_consecutive_streaks(self, trades: List[Dict]) -> Tuple[int, int]:
        """Calculate maximum consecutive wins and losses.

        Returns:
            (max_consecutive_losses, max_consecutive_wins) tuple
        """
        max_consec_losses = 0
        max_consec_wins = 0
        current_losses = 0
        current_wins = 0

        for t in trades:
            outcome = t.get("outcome", "")
            if outcome == "win":
                current_wins += 1
                current_losses = 0
                max_consec_wins = max(max_consec_wins, current_wins)
            elif outcome == "loss":
                current_losses += 1
                current_wins = 0
                max_consec_losses = max(max_consec_losses, current_losses)
            else:
                # Breakeven or other - reset both
                current_wins = 0
                current_losses = 0

        return max_consec_losses, max_consec_wins

    def _calculate_trades_per_timeframe(
        self, trades: List[Dict]
    ) -> Tuple[float, float]:
        """Calculate approximate trades per day and per month.

        Uses date span of trade history for approximation.

        Returns:
            (trades_per_day, trades_per_month) tuple
        """
        if not trades:
            return 0.0, 0.0

        # Get date range
        dates = []
        for t in trades:
            # Try various date fields
            for date_key in ["entry_time", "exit_time", "timestamp", "date"]:
                if date_key in t and t[date_key]:
                    val = t[date_key]
                    if isinstance(val, datetime):
                        dates.append(val)
                    elif isinstance(val, str):
                        try:
                            dates.append(datetime.fromisoformat(val))
                        except (ValueError, TypeError):
                            pass
                    break

        if len(dates) < 2:
            # Can't calculate timeframe, return defaults
            return float(len(trades)), float(len(trades) * 30 / 365 * 1)

        # Calculate span in days
        date_min = min(dates)
        date_max = max(dates)
        days_span = max(1, (date_max - date_min).days)

        # Calculate per day
        trades_per_day = len(trades) / days_span

        # Calculate per month (average)
        months_span = days_span / 30.44  # average days per month
        trades_per_month = len(trades) / max(1, months_span)

        return trades_per_day, trades_per_month


# Convenience function for quick analysis

def quick_analyze(trade_history: List[Any]) -> Dict[str, Any]:
    """Quick analysis of trade history.

    Args:
        trade_history: List of trade records

    Returns:
        Dict with key performance metrics
    """
    analyzer = TradeAnalyzer()
    metrics = analyzer.analyze(trade_history)

    return {
        "total_trades": metrics.total_trades,
        "filled_trades": metrics.filled_trades,
        "no_fill_trades": metrics.no_fill_trades,
        "wins": metrics.wins,
        "losses": metrics.losses,
        "breakevens": metrics.breakevens,
        "partial_exits": metrics.partial_exits,
        "win_rate": metrics.win_rate,
        "average_r": metrics.average_r,
        "total_r": metrics.total_r,
        "expectancy": metrics.expectancy,
        "profit_factor": metrics.profit_factor,
        "maximum_drawdown": metrics.maximum_drawdown,
        "maximum_consecutive_losses": metrics.maximum_consecutive_losses,
        "maximum_consecutive_wins": metrics.maximum_consecutive_wins,
        "average_holding_time": metrics.average_holding_time,
        "total_pnl": metrics.total_pnl,
        "trades_per_day": metrics.trades_per_day,
        "trades_per_month": metrics.trades_per_month,
    }