"""Manual tests for trading bot safety controls."""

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
    assert result["approved"] is False
    assert "DEMO mode" in result["reason"]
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
    assert result["approved"] is False
    assert "TRADING_ENABLED" in result["reason"]
    print("  PASS")


def test_risk_limits():
    """Risk limits should be properly configured."""
    limits = get_risk_limits()
    print(f"Test 3 - Risk limits: {limits}")
    assert limits["trading_mode"] == "DEMO"
    assert limits["trading_enabled"] is False
    assert limits["max_daily_loss"] == 1000.0
    assert limits["max_position_size"] == 100.0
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
    assert result["approved"] is False
    assert "DEMO mode" in result["reason"]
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
    assert result["approved"] is True
    assert result["max_allowed"] >= 1.0
    assert result["reason"] == ""
    print("  PASS")


if __name__ == "__main__":
    test_demo_mode_blocks()
    test_trading_disabled_blocks()
    test_risk_limits()
    test_signal_validation_demo()
    test_signal_validation_valid()
    print("\n✓ All manual tests passed!")