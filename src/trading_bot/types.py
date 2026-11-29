"""
Type definitions for the trading bot.

All type hints are used to ensure type safety and prevent
LLM-driven type confusion attacks.
"""

from __future__ import annotations

from enum import Enum, auto
from typing import Optional


class TradeSide(Enum):
    """Enum for trade sides."""

    BUY = auto()
    SELL = auto()


class OrderStatus(Enum):
    """Enum for order status."""

    PENDING = auto()
    FILLED = auto()
    CANCELLED = auto()
    REJECTED = auto()
    REJECTED_RISK = auto()  # Rejected by risk engine


class OrderType(Enum):
    """Enum for order types."""

    MARKET = auto()
    LIMIT = auto()
    STOP = auto()


class TradeSignal:
    """Represents a trade signal received from LLM or other source.

    CRITICAL: This class does NOT determine trade size or risk limits.
    The signal may suggest parameters, but final validation is always
    performed by the risk engine.
    """

    __slots__ = ("symbol", "side", "quantity", "price", "timestamp")

    def __init__(
        self,
        symbol: str,
        side: TradeSide,
        quantity: float,
        price: float,
        timestamp: Optional[float] = None,
    ) -> None:
        self.symbol = symbol
        self.side = side
        self.quantity = quantity  # SUGGESTED - subject to risk validation
        self.price = price
        self.timestamp = timestamp or __import__("time").time()

    def __repr__(self) -> str:
        return (
            f"TradeSymbol={self.symbol!r}, "
            f"Side={self.side.name}, "
            f"Quantity={self.quantity!r}, "
            f"Price={self.price!r})"
        )


class RiskReport:
    """Report from risk engine validation."""

    __slots__ = (
        "approved",
        "reason",
        "suggested_quantity",
        "max_allowed",
        "symbol",
        "side",
        "warnings",
    )

    def __init__(
        self,
        approved: bool,
        reason: str,
        suggested_quantity: float,
        max_allowed: float,
        symbol: str,
        side: TradeSide,
        warnings: list[str],
    ) -> None:
        self.approved = approved
        self.reason = reason
        self.suggested_quantity = suggested_quantity
        self.max_allowed = max_allowed
        self.symbol = symbol
        self.side = side
        self.warnings = warnings

    def __repr__(self) -> str:
        return (
            f"RiskReport(approved={self.approved}, "
            f"reason='{self.reason[:50] if self.reason else ''}', "
            f"symbol={self.symbol!r}, "
            f"max_allowed={self.max_allowed})"
        )