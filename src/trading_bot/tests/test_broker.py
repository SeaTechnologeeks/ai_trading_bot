"""
Tests for broker module.

Verifies that broker safety enforcement works correctly.
"""

from __future__ import annotations

import pytest

from trading_bot.broker import DemoBroker, MT5Broker, PaperTradingBroker
from trading_bot.types import TradeSide, OrderStatus


class TestDemoBroker:
    """Test demo broker safety enforcement."""

    def test_demo_order_recorded(self) -> None:
        """Demo broker should record orders, not send them."""
        broker = DemoBroker()
        result = broker.send_order("AAPL", TradeSide.BUY, 10, 150.0)
        assert result["status"] == "ok"
        assert result["mode"] == "demo"
        assert len(broker.orders) == 1
        assert broker.orders[0]["symbol"] == "AAPL"

    def test_demo_no_real_execution(self) -> None:
        """Demo broker must never simulate real execution."""
        broker = DemoBroker()
        result = broker.send_order("AAPL", TradeSide.BUY, 10, 150.0)
        # In demo mode, no real positions should be created
        positions = broker.get_positions()
        assert len(positions) == 0


class TestMT5BrokerSafety:
    """Test MT5 broker safety - must reject all orders in development."""

    def test_mt5_rejects_all_orders(self) -> None:
        """MT5 broker must reject ALL orders during development."""
        broker = MT5Broker()
        result = broker.send_order("AAPL", TradeSide.BUY, 10, 150.0)
        assert result["status"] == "rejected"
        assert "safety_violation" in result or "development" in str(result.get("reason", "")).lower()
        assert result["mode"] == "development"

    def test_mt5_no_account_equity(self) -> None:
        """MT5 broker in development should return 0 equity."""
        broker = MT5Broker()
        equity = broker.get_account_equity()
        assert equity == 0.0

    def test_mt5_no_positions(self) -> None:
        """MT5 broker in development should return no positions."""
        broker = MT5Broker()
        positions = broker.get_positions()
        assert len(positions) == 0


class TestPaperTradingBroker:
    """Test paper trading broker - virtual execution with risk enforcement."""

    def test_paper_trade_executes(self) -> None:
        """Paper trader should execute virtual trades."""
        broker = PaperTradingBroker()
        result = broker.send_order("AAPL", TradeSide.BUY, 10, 150.0)
        assert result["status"] in ("ok", "filled")
        assert result["mode"] == "paper"

    def test_paper_trade_updates_equity(self) -> None:
        """Paper trader should update equity."""
        broker = PaperTradingBroker()
        initial = broker.get_account_equity()
        broker.send_order("AAPL", TradeSide.BUY, 10, 150.0)
        final = broker.get_account_equity()
        # 10 * 150 = 1500 deducted from equity
        assert final == initial - 1500.0

    def test_paper_positions_tracked(self) -> None:
        """Paper trader should track positions."""
        broker = PaperTradingBroker()
        broker.send_order("AAPL", TradeSide.BUY, 10, 150.0)
        broker.send_order("AAPL", TradeSide.SELL, 5, 155.0)
        positions = broker.get_positions()
        assert len(positions) >= 1
        # Should have some AAPL position
        aapl_pos = [p for p in positions if p["symbol"] == "AAPL"]
        assert len(aapl_pos) >= 1
        # Net: bought 10, sold 5 = long 5
        assert aapl_pos[0]["quantity"] == 5.0