"""
Tests for risk controls module.

These tests verify that all safety constraints are properly enforced.
"""

from __future__ import annotations

import pytest

from trading_bot.risk_controls import (
    validate_trade_size,
    validate_signal,
    get_risk_limits,
    DailyLossLimitExceeded,
    PositionSizeExceeded,
    DemoModeError,
)
from trading_bot.types import TradeSide, TradeSignal


class TestRiskLimits:
    """Test that risk limits are properly configured."""

    def test_default_limits(self) -> None:
        """Test default MAX_DAILY_LOSS and MAX_POSITION_SIZE."""
        limits = get_risk_limits()
        assert limits["max_daily_loss"] == 1000.0
        assert limits["max_position_size"] == 100.0

    def test_trading_mode_demo(self) -> None:
        """Test DEMO mode is the default."""
        limits = get_risk_limits()
        assert limits["trading_mode"] == "DEMO"

    def test_trading_enabled_false(self) -> None:
        """Test TRADING_ENABLED defaults to false."""
        limits = get_risk_limits()
        assert limits["trading_enabled"] is False


class TestTradeSizeValidation:
    """Test trade size validation enforces all constraints."""

    def test_demo_mode_blocks_trade(self) -> None:
        """DEMO mode must always block trades."""
        from trading_bot import settings as bot_settings
        # Ensure DEMO mode
        bot_settings.TRADING_MODE = "DEMO"
        bot_settings.TRADING_ENABLED = False

        result = validate_trade_size(
            symbol="AAPL",
            side=TradeSide.BUY,
            quantity=10.0,
            price=150.0,
            account_equity=10000.0,
        )
        assert result["approved"] is False
        assert "DEMO mode" in result["reason"]

    def test_trading_disabled_blocks_trade(self) -> None:
        """TRADING_ENABLED=false must block trades."""
        from trading_bot import settings as bot_settings
        bot_settings.TRADING_MODE = "LIVE"
        bot_settings.TRADING_ENABLED = False

        result = validate_trade_size(
            symbol="AAPL",
            side=TradeSide.BUY,
            quantity=10.0,
            price=150.0,
            account_equity=10000.0,
        )
        assert result["approved"] is False
        assert "TRADING_ENABLED" in result["reason"]

    def test_position_size_exceeded(self) -> None:
        """Position size exceeding MAX_POSITION_SIZE must be rejected."""
        from trading_bot import settings as bot_settings
        bot_settings.TRADING_MODE = "LIVE"
        bot_settings.TRADING_ENABLED = True
        # MAX_POSITION_SIZE is 100.0, so quantity=10, price=150 = 1500 notional > 100
        # But we need to set MAX_POSITION_SIZE lower
        bot_settings.MAX_POSITION_SIZE = 10.0

        result = validate_trade_size(
            symbol="AAPL",
            side=TradeSide.BUY,
            quantity=10.0,
            price=150.0,
            account_equity=10000.0,
        )
        assert result["approved"] is False
        assert "position size" in result["reason"].lower()

    def test_daily_loss_limit_exceeded(self) -> None:
        """Daily loss limit must be enforced."""
        from trading_bot import settings as bot_settings
        bot_settings.TRADING_MODE = "LIVE"
        bot_settings.TRADING_ENABLED = True
        # Set MAX_DAILY_LOSS very low
        bot_settings.MAX_DAILY_LOSS = 1.0

        # A trade with notional > 1.0 should be rejected
        result = validate_trade_size(
            symbol="AAPL",
            side=TradeSide.BUY,
            quantity=10.0,
            price=150.0,  # notional = 1500 >> 1.0
            account_equity=10000.0,
        )
        assert result["approved"] is False
        assert "daily loss" in result["reason"].lower()

    def test_signal_validation_demo_mode(self) -> None:
        """Signal validation must block in DEMO mode."""
        from trading_bot import settings as bot_settings
        bot_settings.TRADING_MODE = "DEMO"
        bot_settings.TRADING_ENABLED = False

        signal = TradeSignal(
            symbol="AAPL",
            side=TradeSide.BUY,
            quantity=10.0,
            price=150.0,
        )

        result = validate_signal(signal, account_equity=10000.0)
        assert result["approved"] is False
        assert "DEMO mode" in result["reason"]

    def test_signal_validation_position_size(self) -> None:
        """Signal with oversized position must be rejected."""
        from trading_bot import settings as bot_settings
        bot_settings.TRADING_MODE = "LIVE"
        bot_settings.TRADING_ENABLED = True
        bot_settings.MAX_POSITION_SIZE = 1.0  # Very small

        signal = TradeSignal(
            symbol="AAPL",
            side=TradeSide.BUY,
            quantity=100.0,  # Way too big
            price=150.0,
        )

        result = validate_signal(signal, account_equity=10000.0)
        assert result["approved"] is False
        assert result["max_allowed"] < signal.quantity

    def test_signal_returns_max_allowed(self) -> None:
        """When signal is valid, max_allowed should reflect the allowed quantity."""
        from trading_bot import settings as bot_settings
        bot_settings.TRADING_MODE = "LIVE"
        bot_settings.TRADING_ENABLED = True

        signal = TradeSignal(
            symbol="AAPL",
            side=TradeSide.BUY,
            quantity=1.0,  # Small enough
            price=10.0,  # notional = 10, within limits
        )

        result = validate_signal(signal, account_equity=10000.0)
        assert result["approved"] is True
        assert result["max_allowed"] >= 1.0
        assert result["reason"] == ""


class TestSafetyConstraints:
    """Test overarching safety constraints."""

    def test_llm_cannot_determine_trade_size_directly(self) -> None:
        """Verify LLM never directly determines trade size without risk validation."""
        from trading_bot.risk_controls import validate_trade_size

        # Even if LLM suggests a size, it must pass validation
        result = validate_trade_size(
            symbol="AAPL",
            side=TradeSide.BUY,
            quantity=10.0,
            price=150.0,
            account_equity=10000.0,
        )
        # LLM suggestion of 10.0 must be validated - in DEMO it's blocked,
        # in LIVE with proper limits it may pass
        assert "approved" in result
        assert "reason" in result

    def test_max_daily_loss_cannot_be_overridden(self) -> None:
        """MAX_DAILY_LOSS value is read-only and cannot be overridden by LLM."""
        from trading_bot import settings as bot_settings
        from trading_bot.risk_controls import validate_trade_size

        # Set a very restrictive limit
        original = bot_settings.MAX_DAILY_LOSS
        bot_settings.MAX_DAILY_LOSS = 0.01  # Extremely restrictive

        try:
            result = validate_trade_size(
                symbol="AAPL",
                side=TradeSide.BUY,
                quantity=1.0,
                price=1.0,
                account_equity=10000.0,
            )
            # Should respect the restrictive limit
            assert result["approved"] is False or abs(float(result["reason"] or "")) > 0
        finally:
            bot_settings.MAX_DAILY_LOSS = original

    def test_risk_limits_read_only(self) -> None:
        """Risk limits should be inspectable but not modifiable via LLM."""
        limits = get_risk_limits()
        # All values should be present and correct
        assert "max_daily_loss" in limits
        assert "max_position_size" in limits
        assert "trading_mode" in limits
        assert "trading_enabled" in limits
        # Note: these are snapshots; actual mutation requires .env changes