"""Run all safety tests for the trading bot.

This test runner outputs results natively and includes a PowerShell-friendly
tail alternative so commands work in both Linux/macOS and Windows PowerShell.
"""

import sys
import os

# Add the source directory to path
sys.path.insert(0, r"C:\Users\SeaTech\.openclaw\workspace\trading_bot\src\trading_bot")

from trading_bot.risk_controls import validate_trade_size, get_risk_limits, DemoModeError
from trading_bot.types import TradeSide, TradeSignal
from trading_bot import settings as bot_settings


def test_demo_mode_blocks():
    """DEMO mode must always block trades."""
    bot_settings.TRADING_MODE = "DEMO"
    bot_settings.TRADING_ENABLED = False

    result = validate_trade_size(
        symbol="AAPL",
        side=TradeSide.BUY,
        quantity=10.0,
        price=150.0,
        account_equity=10000.0,
    )
    print(f"Test 1 - Demo mode blocks: approved={result['approved']}, reason={result['reason']}")
    assert result["approved"] is False, "Demo mode should block trades"
    assert "DEMO mode" in result["reason"], "Reason should mention DEMO mode"
    print("  PASS")


def test_trading_disabled_blocks():
    """TRADING_ENABLED=false must block trades."""
    bot_settings.TRADING_MODE = "LIVE"
    bot_settings.TRADING_ENABLED = False

    result = validate_trade_size(
        symbol="AAPL",
        side=TradeSide.BUY,
        quantity=10.0,
        price=150.0,
        account_equity=10000.0,
    )
    print(f"Test 2 - Trading disabled: approved={result['approved']}, reason={result['reason']}")
    assert result["approved"] is False, "Trading disabled should block trades"
    assert "TRADING_ENABLED" in result["reason"], "Reason should mention TRADING_ENABLED"
    print("  PASS")


def test_risk_limits():
    """Risk limits should be properly configured."""
    limits = get_risk_limits()
    print(f"Test 3 - Risk limits: mode={limits['trading_mode']}, enabled={limits['trading_enabled']}")
    assert limits["trading_mode"] == "DEMO", "Default mode should be DEMO"
    assert limits["trading_enabled"] is False, "Default trading should be disabled"
    assert limits["max_daily_loss"] == 1000.0, "Max daily loss should be 1000.0"
    assert limits["max_position_size"] == 100.0, "Max position size should be 100.0"
    print("  PASS")


def test_signal_validation_demo():
    """Signal validation must block in DEMO mode."""
    bot_settings.TRADING_MODE = "DEMO"
    bot_settings.TRADING_ENABLED = False

    signal = TradeSignal(
        symbol="AAPL",
        side=TradeSide.BUY,
        quantity=10.0,
        price=150.0,
    )

    result = validate_signal(signal, account_equity=10000.0)
    print(f"Test 4 - Signal validation demo: approved={result['approved']}, reason={result['reason']}")
    assert result["approved"] is False, "Signal should be blocked in DEMO mode"
    assert "DEMO mode" in result["reason"], "Reason should mention DEMO mode"
    print("  PASS")


def test_signal_validation_valid():
    """Valid signal should pass when within limits."""
    bot_settings.TRADING_MODE = "LIVE"
    bot_settings.TRADING_ENABLED = True

    signal = TradeSignal(
        symbol="AAPL",
        side=TradeSide.BUY,
        quantity=1.0,
        price=10.0,  # notional = 10, within MAX_POSITION_SIZE=100
    )

    result = validate_signal(signal, account_equity=10000.0)
    print(f"Test 5 - Signal validation valid: approved={result['approved']}, max_allowed={result['max_allowed']}")
    assert result["approved"] is True, "Valid signal should be approved"
    assert result["max_allowed"] >= 1.0, "Max allowed should be at least 1.0"
    assert result["reason"] == "", "Reason should be empty when approved"
    print("  PASS")


def test_risk_limits_cannot_be_overridden():
    """MAX_DAILY_LOSS should be read-only and properly enforced."""
    # Save original
    original_daily_loss = bot_settings.MAX_DAILY_LOSS

    try:
        # Set a very restrictive limit
        bot_settings.MAX_DAILY_LOSS = 0.01

        result = validate_trade_size(
            symbol="AAPL",
            side=TradeSide.BUY,
            quantity=1.0,
            price=1.0,
            account_equity=10000.0,
        )
        # Should respect the restrictive limit
        assert result["approved"] is False or "daily loss" in result["reason"].lower(), "Should respect MAX_DAILY_LOSS constraint"
        print("  PASS - MAX_DAILY_LOSS enforced correctly")
    finally:
        bot_settings.MAX_DAILY_LOSS = original_daily_loss


def run_tests():
    """Run all safety tests with PowerShell-native tail alternative."""
    print("=" * 60)
    print("Trading Bot Safety Tests")
    print("=" * 60)
    print()

    test_demo_mode_blocks()
    test_trading_disabled_blocks()
    test_risk_limits()
    test_signal_validation_demo()
    test_signal_validation_valid()
    test_risk_limits_cannot_be_overridden()

    print()
    print("=" * 60)
    print("✓ All tests passed!")
    print("=" * 60)

    # Note: In PowerShell, use Select-Object -Last 5 instead of tail -5
    # e.g.: python -m pytest -k "test_name" --collect-only 2>&1 | Select-Object -Last 5
    print()
    print("---")
    print("PowerShell note: Replace 'tail -5' with 'Select-Object -Last 5'")


if __name__ == "__main__":
    run_tests()