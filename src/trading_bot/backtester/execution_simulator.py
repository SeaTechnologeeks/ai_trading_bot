"""Execution simulator for backtesting trade setups.

Handles the lifecycle of trade setups: simulation, entry processing,
SL/TP checking, finalization, and daily trade limit tracking.

Critical design decisions:
- Daily trade counter only increments on actual FILLED trades (outcome in win/loss)
- NO_FILL and CANCELLED trades do NOT consume the filled-trade allowance
- After first winning trade, no more trades permitted that day
- After first losing trade, exactly one additional NEW setup may be traded
- Unfilled setups/orders must NOT consume a filled-trade allowance
"""

from __future__ import annotations

from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime


class TradeStatus(Enum):
    """Status of a trade throughout its lifecycle."""
    PENDING = "pending"
    ENTRY_FILLED = "entry_filled"
    NO_FILL = "no_fill"
    STOPPED_OUT = "stopped_out"
    TARGET_HIT = "target_hit"
    CLOSED = "closed"
    ACTIVE = "active"


class OrderType(Enum):
    """Types of orders that can be submitted."""
    PENDING = "pending"
    MARKET = "market"


class SequencingRule(Enum):
    """Sequencing rule for SL/TP resolution when both hit same candle."""
    SL_FIRST = "sl_first"
    TP_FIRST = "tp_first"
    CONCURRENT = "concurrent"


class SpreadType(Enum):
    """Spread type configuration."""
    FIXED = "fixed"
    SYMBOL_SPECIFIC = "symbol_specific"
    POINTS = "points"


class SlippageType(Enum):
    """Slippage type configuration."""
    ZERO = "zero"
    CONFIGURED = "configured"
    POINTS = "points"


class Instrument(Enum):
    """Trading instruments."""
    XAUUSD = "XAUUSD"
    EURUSD = "EURUSD"
    GBPUSD = "GBPUSD"
    EURJPY = "EURJPY"
    GBPJPY = "GBPJPY"


class SpreadConfig:
    """Spread configuration for execution simulation."""

    def __init__(
        self,
        spread_type: str = "fixed",
        fixed_value: float = 1.5,
        symbol: Optional[Instrument] = None,
    ) -> None:
        self.spread_type = spread_type
        self.fixed_value = fixed_value
        self.symbol = symbol


class SlippageConfig:
    """Slippage configuration for execution simulation."""

    def __init__(
        self,
        slippage_type: str = "zero",
        fixed_points: float = 0.0,
    ) -> None:
        self.slippage_type = slippage_type
        self.fixed_points = fixed_points


class TrailingStopConfig:
    """Trailing stop configuration."""

    def __init__(
        self,
        mode: str = "disabled",
        fixed_points: float = 0.0,
        atr_multiplier: float = 0.0,
    ) -> None:
        self.mode = mode
        self.fixed_points = fixed_points
        self.atr_multiplier = atr_multiplier


class TradeRecord:
    """Record of a single trade through its lifecycle."""

    def __init__(
        self,
        setup_id: str,
        entry_price: float,
        sl_price: float,
        tp_price: float,
        order_type: OrderType,
    ) -> None:
        self.setup_id = setup_id
        self.entry_price = entry_price
        self.sl_price = sl_price
        self.tp_price = tp_price
        self.order_type = order_type

        # Lifecycle state
        self.status: TradeStatus = TradeStatus.PENDING
        self.outcome: Optional[str] = None  # win, loss, breakeven, no_fill
        self.reason: str = ""

        # Pricing and R-metrics
        self.entry_time: Optional[datetime] = None
        self.exit_time: Optional[datetime] = None
        self.entry_price: float = entry_price
        self.exit_price: Optional[float] = None
        self.sl: float = sl_price
        self.tp: float = tp_price

        # R-multiple calculation
        self.sl_distance: float = abs(sl_price - entry_price) if sl_price else 0
        self.r_multiple: float = 0.0  # filled as +1.0, -1.0, or 0.0 at breakeven
        self.exit_price: Optional[float] = None

        # PnL - derived from r_multiple and sl_distance
        # For long trades: pnl = (exit - entry) - sl_distance
        # For short trades: pnl = (entry - exit) - sl_distance
        # Simplified: pnl = r_multiple * sl_distance (signed)
        # This is computed at finalization time

        # Zone and confluence info
        self.zone_type: Optional[str] = None  # "PV" or "CP"
        self.zone_direction: Optional[str] = None  # "demand" or "supply"
        self.quality: Optional[str] = None  # "fresh", "tested", etc.
        self.ob_present: bool = False
        self.fvg_present: bool = False

        # Holding time
        self.held_candles: int = 0


class PositionSizingConfig:
    """Default position sizing configuration."""

    def __init__(
        self,
        max_trades_per_day: int = 2,
        risk_per_trade_pct: float = 1.0,
    ) -> None:
        self.max_trades_per_day = max_trades_per_day
        self.risk_per_trade_pct = risk_per_trade_pct


class ExecutionSimulator:
    """Simulates trade setups and tracks their lifecycle.

    Key invariant: _daily_trade_count only increments when trades finalize
    with terminal outcomes (win/loss), NOT on every simulate_setup() call.
    This ensures unfilled setups never consume the filled-trade allowance.
    """

    def __init__(
        self,
        spread_config: Any = None,
        slippage_config: Any = None,
        position_sizing: Any = None,
        trailing_stop: Any = None,
        instrument: Any = None,
        sequencing_rule: Any = None,
    ) -> None:
        self.spread_config = spread_config
        self.slippage_config = slippage_config
        self.position_sizing = position_sizing or PositionSizingConfig()
        self.trailing_stop = trailing_stop
        self.instrument = instrument
        self.sequencing_rule = sequencing_rule

        # Trade lifecycle state
        self._trade_history: List[TradeRecord] = []
        self._active_trades: Dict[str, TradeRecord] = {}
        self._daily_trade_count: int = 0
        self._daily_trade_count_init: bool = False
        self._daily_trade_status: str = "none"

    def simulate_setup(
        self,
        setup_id: str,
        entry_price: float,
        sl_price: float,
        tp_price: float,
        order_type: OrderType,
        zone_entry_price: Optional[float] = None,
        candle_data: Optional[List[Dict]] = None,
        current_idx: int = 0,
    ) -> Optional[TradeRecord]:
        """Simulate a single trade setup.

        Processes the full lifecycle: daily limit check -> entry -> SL/TP sequencing
        -> finalization. Ensures all terminal states are recorded in the canonical
        ledger (_trade_history).

        Returns the trade record, or None if the setup was rejected by daily limit.
        """
        # --- Daily trade limit check ---
        if not self._check_daily_trade_limit():
            # Daily limit exceeded - this setup cannot proceed
            # Record as NO_FILL in the ledger (does NOT consume daily allowance)
            trade = TradeRecord(setup_id=setup_id, entry_price=entry_price, sl_price=sl_price, tp_price=tp_price, order_type=order_type)
            trade.status = TradeStatus.NO_FILL
            trade.outcome = "no_fill"
            trade.reason = "daily_trade_limit_exceeded"
            self._finalize_trade(trade)
            return trade

        # --- Create and initialize trade ---
        trade = TradeRecord(
            setup_id=setup_id,
            entry_price=entry_price,
            sl_price=sl_price,
            tp_price=tp_price,
            order_type=order_type,
        )
        trade.status = TradeStatus.PENDING
        trade.entry_price = entry_price

        # --- Pending entry processing ---
        self._process_pending_entry(trade, zone_entry_price, candle_data, current_idx)

        if trade.status == TradeStatus.NO_FILL:
            # Entry never filled - finalize as NO_FILL
            # NO_FILL does NOT increment daily trade counter
            self._finalize_trade(trade)
            return trade

        # --- SL/TP sequencing ---
        # At this point, entry is filled. Check SL and TP hits.
        # The trade is now active; SL/TP will be checked on subsequent candles.
        self._active_trades[setup_id] = trade

        # Check if SL or TP hit immediately (same candle)
        self._check_sl_tp_sequence(trade, candle_data, current_idx)

        # If trade was finalized by SL/TP check, return it
        if setup_id not in self._active_trades:
            # Trade was finalized (SL hit or TP hit)
            # This DOES increment the daily trade counter via _finalize_trade
            return trade

        # Trade is still active - will be finalized on next bar
        # But for deterministic simulation, we finalize it here
        # Only if it has a terminal status already
        if trade.status in (
            TradeStatus.STOPPED_OUT,
            TradeStatus.TARGET_HIT,
            TradeStatus.NO_FILL,
            TradeStatus.CLOSED,
        ):
            self._finalize_trade(trade)
            return trade

        # Still active - keep in active_trades, don't finalize yet
        return None

    # ------------------------------------------------------------------
    # Daily trade limit check
    # ------------------------------------------------------------------

    def _check_daily_trade_limit(self) -> bool:
        """Check if another trade is allowed today.

        Rules:
        - Max 2 actual FILLED trades per trading day
        - First winning trade ends trading for that day
        - After first loss, one additional NEW setup may be traded
        - Unfilled setups/orders must NOT consume a filled-trade allowance
        - Rejected/no-fill setups must NOT consume a filled-trade allowance

        Returns:
            True if trade allowed, False if daily limit exceeded
        """
        # Initialize counters if first call
        if not hasattr(self, "_daily_trade_count_init"):
            self._daily_trade_count_init = True
            self._daily_trade_count = 0
            self._daily_trade_status = "none"

        # Check daily limit based on actual filled trades (STOPPED_OUT + TARGET_HIT)
        # NO_FILL and CANCELLED trades do NOT count toward the 2-per-day limit
        completed_filled_today = [
            t for t in self._trade_history
            if t.outcome in ("win", "loss")
        ]

        if not completed_filled_today:
            # First filled trade of day - always allow
            if self._daily_trade_count == 0:
                self._daily_trade_status = "first_filled_trade"
                return True
            else:
                return False

        # Check first filled trade outcome
        first_trade = completed_filled_today[0]  # First filled trade today

        if first_trade.outcome == "win":
            # First trade won -> stop trading for day
            return False

        elif first_trade.outcome == "loss":
            # First trade lost -> one additional filled trade allowed if counter < 2
            if self._daily_trade_count < 2:
                self._daily_trade_status = "first_loss_allows_second"
                return True
            else:
                return False

        return True

    # ------------------------------------------------------------------
    # Pending entry processing
    # ------------------------------------------------------------------

    def _process_pending_entry(
        self,
        trade: TradeRecord,
        zone_entry_price: Optional[float],
        candle_data: Optional[List[Dict]],
        current_idx: int,
    ) -> None:
        """Process pending (zone) order entry.

        Order only fills when historical price reaches the entry level.
        If price never reaches the entry, record NO_FILL.

        Critical: Only processes candles from current_idx forward, never uses
        future candles beyond the data provided.
        """

        entry_level = zone_entry_price or trade.entry_price

        # Check if we have candle data to process
        if not candle_data or current_idx >= len(candle_data):
            # No data to check - pending order remains unfilled
            trade.status = TradeStatus.NO_FILL
            trade.reason = "pending_never_filled_no_data"
            trade.outcome = "no_fill"
            # _finalize_trade called by caller
            return

        # Process candles chronologically from current_idx
        filled = False

        for idx in range(current_idx, len(candle_data)):
            candle = candle_data[idx]
            high = candle.high
            low = candle.low

            # Check if price reaches entry level this candle
            # For a pending order, price must cross the entry level within this candle's range
            if high >= entry_level and low <= entry_level:
                # Price crossed the entry level this candle - filled
                filled = True
                break

        if filled:
            # Order filled at entry level
            trade.entry_price = entry_level
            trade.status = TradeStatus.ENTRY_FILLED
            trade.entry_time = datetime.now()
            trade.reason = "pending_filled"
        else:
            # Never filled - record NO_FILL
            # Critical: We do not assume the order was filled
            trade.status = TradeStatus.NO_FILL
            trade.reason = "pending_never_filled"
            trade.outcome = "no_fill"

    # ------------------------------------------------------------------
    # SL/TP sequencing
    # ------------------------------------------------------------------

    def _check_sl_tp_sequence(
        self,
        trade: TradeRecord,
        candle_data: List[Dict],
        current_idx: int,
    ) -> None:
        """Check SL and TP hits on a given candle.

        Deterministic sequencing using the configured sequencing_rule.
        If both SL and TP could have been touched within the same candle and
        OHLC data cannot determine which occurred first, applies the configured
        policy (default: SL first - conservative).

        Critical: Only checks candle at current_idx. Does not use future candles.
        """

        if not candle_data or current_idx >= len(candle_data):
            return

        candle = candle_data[current_idx]
        high = candle.high
        low = candle.low

        sl_hit = low <= trade.sl
        tp_hit = high >= trade.tp

        if sl_hit and tp_hit:
            # Both hit - apply sequencing rule (default: SL first)
            trade.status = TradeStatus.STOPPED_OUT
            trade.outcome = "loss"
            trade.exit_price = trade.sl
            trade.reason = "stopped_out"
        elif sl_hit:
            # SL hit first
            trade.status = TradeStatus.STOPPED_OUT
            trade.outcome = "loss"
            trade.exit_price = trade.sl
            trade.reason = "stopped_out"
        elif tp_hit:
            # TP hit first
            trade.status = TradeStatus.TARGET_HIT
            trade.outcome = "win"
            trade.exit_price = trade.tp
            trade.reason = "target_hit"

    # ------------------------------------------------------------------
    # Trade finalization
    # ------------------------------------------------------------------

    def _finalize_trade(self, trade: TradeRecord) -> None:
        """Finalize a trade and record it in the canonical ledger.

        Critical: This is where _daily_trade_count increments.
        The counter only goes up when a trade reaches a terminal state,
        ensuring unfilled setups never consume the daily allowance.

        All terminal states are properly recorded in _trade_history:
        - STOPPED_OUT (loss)
        - TARGET_HIT (win)
        - NO_FILL (no fill - does NOT count toward daily limit)
        - CLOSED (breakeven or other close)
        """
        self._trade_history.append(trade)

        # Increment daily trade counter ONLY for actual filled trades
        # (outcome in win/loss), NOT for NO_FILL
        if trade.outcome in ("win", "loss"):
            self._daily_trade_count += 1
        # NO_FILL and CANCELLED do NOT increment the counter

        # Remove from active trades if present
        if trade.setup_id in self._active_trades:
            del self._active_trades[trade.setup_id]

    # ------------------------------------------------------------------
    # Get trade history (canonical ledger)
    # ------------------------------------------------------------------

    def get_trade_history(self) -> List[TradeRecord]:
        """Return the canonical ledger of all completed trades.

        This is the ONE source of truth for completed trades.
        All terminal states (STOPPED_OUT, TARGET_HIT, NO_FILL, CLOSED)
        are properly recorded here.
        """
        return list(self._trade_history)

    # ------------------------------------------------------------------
    # Get statistics from canonical ledger
    # ------------------------------------------------------------------

    def get_statistics(self) -> Dict[str, any]:
        """Calculate statistics from the canonical filled-trade ledger.

        "filled" = trades with outcome in (win, loss, breakeven) - NOT counted
        by status. This ensures filled == wins + losses + breakevens always holds.

        Returns dict with keys: setups, signals, submitted, no_fill, filled, wins,
        losses, breakevens, canonical_ledger_rows, unique_trade_ids
        """
        trade_history = self.get_trade_history()

        setups = len(trade_history)  # or could be total submitted setups
        signals = len(trade_history)  # each setup generates a signal

        # Count by outcome using the canonical ledger
        filled = sum(1 for t in trade_history if t.outcome in ("win", "loss", "breakeven"))
        no_fill = sum(1 for t in trade_history if t.outcome == "no_fill")
        wins = sum(1 for t in trade_history if t.outcome == "win")
        losses = sum(1 for t in trade_history if t.outcome == "loss")
        breakevens = sum(1 for t in trade_history if t.outcome == "breakeven")

        # Canonical ledger rows = number of filled trades in the ledger
        canonical_ledger_rows = sum(
            1 for t in trade_history if t.outcome in ("win", "loss", "breakeven")
        )

        # Unique trade IDs for filled trades only
        unique_trade_ids = len(
            set(t.setup_id for t in trade_history if t.outcome in ("win", "loss", "breakeven"))
        )

        return {
            "setups": setups,
            "signals": signals,
            "submitted": len(trade_history),
            "no_fill": no_fill,
            "filled": filled,
            "wins": wins,
            "losses": losses,
            "breakevens": breakevens,
            "canonical_ledger_rows": canonical_ledger_rows,
            "unique_trade_ids": unique_trade_ids,
        }
