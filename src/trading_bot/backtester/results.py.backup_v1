"""
Backtest Results Module.

Stores and manages backtest execution results.
Handles metric computation, trade storage, and results comparison.

CRITICAL: No look-ahead bias. All metrics computed from completed/trade
data only - no future information used.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any, Dict, List, NamedTuple, Optional
from pathlib import Path


class TradeResult(NamedTuple):
    """Result of a single trade execution."""
    trade_id: str
    symbol: str
    timeframe: str
    entry_index: int
    exit_index: int
    entry_timestamp: datetime
    exit_timestamp: datetime
    side: str  # "BUY" or "SELL"
    entry_price: float
    exit_price: float
    lot_size: float
    pnl: float  # Profit or loss in currency units
    pnl_pct: float  # Profit or loss as percentage of risk
    reason: str  # "TP_HIT", "SL_HIT", "TIME_EXIT", etc.
    # Derived metrics
    held_candles: int  # Number of candles trade was open
    # Safety flags
    was_safe: bool  # Whether trade passed all risk controls
    # Optional fields with defaults (must come after non-default fields)
    zone_id: Optional[str] = None
    fvg_id: Optional[str] = None


class BacktestResults(NamedTuple):
    """Complete backtest run results.

    Immutable container for all backtest output.
    Created once per backtest run and cannot be modified.
    """

    run_id: str
    start_time: datetime
    end_time: datetime
    config: Any  # BacktestConfig
    # Trade list (ordered by execution)
    trades: List[TradeResult]
    # Summary metrics
    total_trades: int
    winning_trades: int
    losing_trades: int
    total_pnl: float
    total_pnl_pct: float
    gross_profit: float
    gross_loss: float
    # Performance metrics
    win_rate: float  # winning_trades / total_trades
    avg_win: float  # avg pnl of winning trades
    avg_loss: float  # avg pnl of losing trades
    profit_factor: float  # gross_profit / gross_loss (if gross_loss > 0)
    expectancy: float  # expected value per trade
    # Daily breakdown
    daily_results: Dict[str, Dict[str, Any]]  # date -> {trades, pnl, wins, losses}
    # Zone/confluence analysis
    zone_quality_dist: Dict[str, int]  # tier -> count of zones
    # Risk control stats
    risk_violations: int  # trades that violated risk rules
    # Timestamps
    created_at: datetime


class ResultsAccumulator:
    """Accumulates trade results during a backtest run.

    Thread-safe-ish: intended for single-threaded backtest execution.
    Collects TradeResult objects as they complete, then produces
    BacktestResults at the end.

    Critical: Does NOT compute look-ahead dependent metrics.
    All pnl is P&L actually realized at trade exit.
    """

    def __init__(self, run_id: str, config: Any) -> None:
        """Initialize results accumulator.

        Args:
            run_id: Unique identifier for this backtest run
            config: BacktestConfig instance
        """
        self.run_id = run_id
        self.config = config
        self.trades: List[TradeResult] = []
        self._daily_data: Dict[str, Dict[str, Any]] = {}
        self._zone_tiers: Dict[str, int] = {}
        self._risk_violations = 0
        self._start_time: Optional[datetime] = None
        self._end_time: Optional[datetime] = None

    def add_trade(self, trade: TradeResult) -> None:
        """Add a completed trade to the accumulator.

        Args:
            trade: TradeResult to add
        """
        self.trades.append(trade)

        # Update daily tracking
        date_key = trade.entry_timestamp.strftime("%Y-%m-%d")
        if date_key not in self._daily_data:
            self._daily_data[date_key] = {
                "trades": 0,
                "pnl": 0.0,
                "wins": 0,
                "losses": 0,
            }
        daily = self._daily_data[date_key]
        daily["trades"] += 1
        daily["pnl"] += trade.pnl
        if trade.pnl > 0:
            daily["wins"] += 1
        else:
            daily["losses"] += 1

        # Track zone quality
        if trade.zone_id is not None:
            # Zone quality would be looked up separately;
            # for now track by zone presence
            pass

    def set_times(self, start: datetime, end: datetime) -> None:
        """Set the start and end timestamps for the run.

        Args:
            run_start: Backtest start time
            run_end: Backtest end time
        """
        self._start_time = start
        self._end_time = end

    def set_zone_quality(self, tier_dist: Dict[str, int]) -> None:
        """Set zone quality distribution.

        Args:
            tier_dist: Dict mapping quality tier ("A","B","C","D") to count
        """
        self._zone_tiers = tier_dist

    def set_risk_violations(self, count: int) -> None:
        """Set the number of risk control violations.

        Args:
            count: Number of trades that violated risk rules
        """
        self._risk_violations = count

    def compute_metrics(self) -> BacktestResults:
        """Compute complete results metrics from accumulated trades.

        CRITICAL: All metrics derived from realized trade P&L only.
        No look-ahead bias. Win/loss determined by actual exit prices.

        Returns:
            BacktestResults with all computed metrics

        Raises:
            ValueError: If no trades were recorded
        """
        if not self.trades:
            raise ValueError("Cannot compute metrics: no trades recorded")

        total_trades = len(self.trades)
        winning_trades = [t for t in self.trades if t.pnl > 0]
        losing_trades = [t for t in self.trades if t.pnl <= 0]

        total_pnl = sum(t.pnl for t in self.trades)
        total_pnl_pct = sum(t.pnl_pct for t in self.trades) / total_trades

        gross_profit = sum(t.pnl for t in winning_trades)
        gross_loss = abs(sum(t.pnl for t in losing_trades))

        win_rate = len(winning_trades) / total_trades if total_trades > 0 else 0.0

        avg_win = gross_profit / len(winning_trades) if winning_trades else 0.0
        avg_loss = gross_loss / len(losing_trades) if losing_trades else 0.0

        # Profit factor: gross_profit / gross_loss
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

        # Expectancy: (win_rate * avg_win) - ((1 - win_rate) * avg_loss)
        expectancy = (win_rate * avg_win) - ((1 - win_rate) * avg_loss) if avg_loss else 0.0

        # Daily results
        daily_results = dict(self._daily_data)

        # Zone quality distribution
        zone_quality_dist = dict(self._zone_tiers) if self._zone_tiers else {"A": 0, "B": 0, "C": 0, "D": 0}

        return BacktestResults(
            run_id=self.run_id,
            start_time=self._start_time or datetime.now(tz=self._start_time.tz),
            end_time=self._end_time or datetime.now(tz=self._start_time.tz),
            config=self.config,
            trades=self.trades,
            total_trades=total_trades,
            winning_trades=len(winning_trades),
            losing_trades=len(losing_trades),
            total_pnl=total_pnl,
            total_pnl_pct=total_pnl_pct,
            gross_profit=gross_profit,
            gross_loss=gross_loss,
            win_rate=win_rate,
            avg_win=avg_win,
            avg_loss=avg_loss,
            profit_factor=profit_factor,
            expectancy=expectancy,
            daily_results=daily_results,
            zone_quality_dist=zone_quality_dist,
            risk_violations=self._risk_violations,
            created_at=datetime.now(tz=self._start_time.tz) if self._start_time else datetime.now(),
        )


# Convenience function for quick results creation

def create_results_from_trades(
    run_id: str,
    trades: List[Dict[str, Any]],
    config: Any,
    start_time: datetime,
    end_time: datetime,
) -> BacktestResults:
    """Create BacktestResults from trade dicts (legacy format conversion).

    Converts the dict-based trade format from older backtest runs
    into the new TradeResult NamedTuple format, then computes metrics.

    Args:
        run_id: Unique run identifier
        trades: List of trade dicts with expected keys
        config: BacktestConfig
        start_time: Backtest start datetime
        end_time: Backtest end datetime

    Returns:
        BacktestResults with computed metrics
    """
    trade_results: List[TradeResult] = []

    for i, trade_dict in enumerate(trades):
        trade_result = TradeResult(
            trade_id=f"{run_id}_trade_{i:04d}",
            symbol=trade_dict.get("symbol", "UNKNOWN"),
            timeframe=trade_dict.get("timeframe", "UNKNOWN"),
            entry_index=trade_dict.get("entry_index", 0),
            exit_index=trade_dict.get("exit_index", 0),
            entry_timestamp=datetime.fromisoformat(
                trade_dict["entry_timestamp"]
            ) if isinstance(trade_dict.get("entry_timestamp"), str) else trade_dict["entry_timestamp"],
            exit_timestamp=datetime.fromisoformat(
                trade_dict["exit_timestamp"]
            ) if isinstance(trade_dict.get("exit_timestamp"), str) else trade_dict["exit_timestamp"],
            side=trade_dict.get("side", "BUY"),
            entry_price=trade_dict.get("entry_price", 0.0),
            exit_price=trade_dict.get("exit_price", 0.0),
            lot_size=trade_dict.get("lot_size", 1.0),
            pnl=trade_dict.get("pnl", 0.0),
            pnl_pct=trade_dict.get("pnl_pct", 0.0),
            reason=trade_dict.get("reason", "UNKNOWN"),
            zone_id=trade_dict.get("zone_id"),
            fvg_id=trade_dict.get("fvg_id"),
            held_candles=trade_dict.get("held_candles", 0),
            was_safe=trade_dict.get("was_safe", True),
        )
        trade_results.append(trade_result)

    accumulator = ResultsAccumulator(run_id, config)
    accumulator.trades = trade_results
    accumulator.set_times(start_time, end_time)
    return accumulator.compute_metrics()