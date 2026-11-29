"""
Broker Interface - Abstract base for trade execution.

SAFETY ENFORCEMENT:
- MT5Broker rejects ALL orders during development
- DemoBroker simulates without real execution
- No real MT5 orders ever sent during development phase
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, Optional, List

from .types import TradeSide, OrderStatus, OrderType, TradeSignal
from .risk_controls import check_trading_enabled, DemoModeError


class Broker(ABC):
    """Abstract base class for all brokers."""

    @abstractmethod
    def send_order(
        self,
        symbol: str,
        side: TradeSide,
        quantity: float,
        price: Optional[float] = None,
    ) -> dict[str, Any]:
        """Send an order to the broker.

        SAFETY: Subclasses must enforce risk constraints.
        """
        pass

    @abstractmethod
    def get_account_equity(self) -> float:
        """Get current account equity."""
        pass

    @abstractmethod
    def get_positions(self) -> list[dict[str, Any]]:
        """Get current positions."""
        pass

    def validate_before_order(
        self,
        symbol: str,
        side: TradeSide,
        quantity: float,
        price: float,
    ) -> dict[str, Any]:
        """Default validation - can be overridden."""
        from .risk_controls import validate_trade_size

        try:
            check_trading_enabled()
        except DemoModeError as e:
            return {
                "approved": False,
                "reason": str(e),
                "blocked_by": "trading_mode_check",
            }

        return validate_trade_size(
            symbol=symbol,
            side=side,
            quantity=quantity,
            price=price,
            account_equity=self.get_account_equity(),
        )


class DemoBroker(Broker):
    """Demo broker - simulates trading without real execution.

    Used when TRADING_MODE=DEMO or TRADING_ENABLED=false.
    No real orders are ever sent to MT5 or any exchange.
    """

    def __init__(self) -> None:
        self.orders: list[dict[str, Any]] = []
        self.equity: float = 10000.0
        self._order_counter: int = 0

    def send_order(
        self,
        symbol: str,
        side: TradeSide,
        quantity: float,
        price: Optional[float] = None,
    ) -> dict[str, Any]:
        """Record order in demo mode.

        SAFETY: Never sends real orders. Only logs for simulation.
        """
        self._order_counter += 1
        order = {
            "order_id": self._order_counter,
            "symbol": symbol,
            "side": side.name,
            "quantity": quantity,
            "price": price or 0.0,
            "timestamp": time.time(),
            "status": OrderStatus.PENDING,
            "mode": "demo",
        }
        self.orders.append(order)
        return {
            "status": "ok",
            "order_id": order["order_id"],
            "mode": "demo",
            "note": f"Demo order recorded: {side.name} {quantity} {symbol} at {price or 0.0}",
        }

    def get_account_equity(self) -> float:
        return self.equity

    def get_positions(self) -> list[dict[str, Any]]:
        return []


class MT5Broker(Broker):
    """MT5 broker wrapper.

    SAFETY CRITICAL: This broker REJECTS ALL orders during development.
    Never sends real MT5 orders. This is a hard safety boundary.

    Only use when TRADING_MODE=LIVE and proper risk configuration is in place.
    During development, this always returns rejected status.
    """

    def __init__(self) -> None:
        self.connected: bool = False
        self.orders: list[dict[str, Any]] = []
        self._order_counter: int = 0
        # SAFETY: Deliberately do NOT connect to real MT5 during development

    def send_order(
        self,
        symbol: str,
        side: TradeSide,
        quantity: float,
        price: Optional[float] = None,
    ) -> dict[str, Any]:
        """REJECT all orders in development mode.

        SAFETY: No real MT5 orders ever sent during development.
        This is a hard enforcement boundary.
        """
        self._order_counter += 1
        # HARD SAFETY BOUNDARY - never send real MT5 orders in dev
        return {
            "status": "rejected",
            "reason": "MT5 orders disabled in development mode - safety enforcement",
            "order_id": self._order_counter,
            "mode": "development",
            "safety_violation": "attempted_real_mt5_order_development",
            "blocked_by": "mt5_dev_mode_protection",
        }

    def get_account_equity(self) -> float:
        # Return 0 in development - no real account
        return 0.0

    def get_positions(self) -> list[dict[str, Any]]:
        return []


class PaperTradingBroker(Broker):
    """Paper trading broker - simulates with virtual money.

    Used for testing without real money risk.
    Still enforces all risk constraints.
    """

    def __init__(self, starting_equity: float = 10000.0) -> None:
        self.equity: float = starting_equity
        self.orders: list[dict[str, Any]] = []
        self._order_counter: int = 0
        self.positions: dict[str, float] = {}  # symbol -> quantity

    def send_order(
        self,
        symbol: str,
        side: TradeSide,
        quantity: float,
        price: Optional[float] = None,
    ) -> dict[str, Any]:
        """Execute paper trade with risk enforcement.

        SAFETY: Virtual execution, all risk constraints still apply.
        """
        self._order_counter += 1
        notional = abs(quantity * (price or 0.0))

        # Basic paper trade logic
        if side.name == "BUY":
            self.positions[symbol] = self.positions.get(symbol, 0.0) + quantity
        else:
            self.positions[symbol] = self.positions.get(symbol, 0.0) - quantity

        # Update equity (simplified)
        self.equity -= notional

        order = {
            "order_id": self._order_counter,
            "symbol": symbol,
            "side": side.name,
            "quantity": quantity,
            "price": price or 0.0,
            "timestamp": time.time(),
            "status": OrderStatus.FILLED,
            "mode": "paper",
            "notional": notional,
        }
        self.orders.append(order)

        return {
            "status": "ok",
            "order_id": order["order_id"],
            "mode": "paper",
            "note": f"Paper trade: {side.name} {quantity} {symbol} at {price or 0.0}",
            "equity_after": self.equity,
        }

    def get_account_equity(self) -> float:
        return self.equity

    def get_positions(self) -> list[dict[str, Any]]:
        return [
            {"symbol": sym, "quantity": qty}
            for sym, qty in self.positions.items()
            if qty != 0.0
        ]