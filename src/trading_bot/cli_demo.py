"""
CLI demo mode - safe testing without real trading.

Usage:
    python -m trading_bot.cli_demo --check
    python -m trading_bot.cli_demo --simulate BUY 10 AAPL 150.0
    python -m trading_bot.cli_demo --risk-limits
"""

from __future__ import annotations

import sys
from . import settings
from .risk_controls import get_risk_limits, validate_signal, DemoModeError
from .types import TradeSide, TradeSignal


def main() -> None:
    from .cli_main import cli_main as main_original

    # Re-run main
    main_original()


def check_risk() -> None:
    """Check current risk status."""
    try:
        limits = get_risk_limits()
        print("=" * 60)
        print("Risk Limits Status")
        print("=" * 60)
        for key, value in limits.items():
            print(f"  {key}: {value}")
        print()

        # Test validation rejected in DEMO mode
        from .types import TradeSignal
        signal = TradeSignal(
            symbol="AAPL",
            side=TradeSide.BUY,
            quantity=10.0,
            price=150.0,
        )
        result = validate_signal(signal, account_equity=10000.0)
        print("Signal validation (should be rejected in DEMO):")
        print(f"  approved: {result['approved']}")
        print(f"  reason: {result['reason']}")
        print()

        if not result["approved"]:
            print("✓ Correctly blocked in DEMO mode")
        else:
            print("✗ Unexpected: signal approved in DEMO mode")

    except DemoModeError as e:
        print(f"✓ DEMO mode active: {e}")
    except Exception as e:
        print(f"✗ Error: {e}")


def simulate_trade(side_str: str, quantity: float, symbol: str, price: float) -> None:
    """Simulate a trade and show risk validation."""
    from .types import TradeSide

    side_map = {"BUY": TradeSide.BUY, "SELL": TradeSide.SELL}
    side = side_map.get(side_str.upper(), TradeSide.BUY)

    signal = TradeSignal(
        symbol=symbol,
        side=side,
        quantity=quantity,
        price=price,
    )

    try:
        from .risk_controls import check_trading_enabled
        check_trading_enabled()
    except DemoModeError as e:
        print(f"✓ Trade blocked: DEMO mode - {e}")
        return

    from .risk_controls import validate_signal
    result = validate_signal(signal, account_equity=10000.0)

    print("=" * 60)
    print("Trade Simulation Result")
    print("=" * 60)
    print(f"  Symbol: {result['symbol']}")
    print(f"  Side: {result['side']}")
    print(f"  Suggested quantity: {result['suggested_quantity']}")
    print(f"  Max allowed: {result['max_allowed']}")
    print(f"  Approved: {result['approved']}")
    print(f"  Reason: {result['reason']}")
    if result["warnings"]:
        print(f"  Warnings: {result['warnings']}")
    print()


def risk_limits() -> None:
    """Display risk limits."""
    limits = get_risk_limits()
    print("Current Risk Limits:")
    print(f"  Trading mode: {limits['trading_mode']}")
    print(f"  Trading enabled: {limits['trading_enabled']}")
    print(f"  Max daily loss: {limits['max_daily_loss']}")
    print(f"  Max position size: {limits['max_position_size']}")
    print(f"  Risk engine enabled: {limits['risk_engine_enabled']}")


def main_cli() -> None:
    """Entry point for CLI demo."""
    import sys

    args = sys.argv[1:]

    if not args:
        print("Usage:")
        print("  python -m trading_bot.cli_demo --check")
        print("  python -m trading_bot.cli_demo --simulate BUY 10 AAPL 150.0")
        print("  python -m trading_bot.cli_demo --risk-limits")
        print("  python -m trading_bot.cli_demo --help")
        return

    command = args[0].lower()

    if command in ("--check", "-c"):
        check_risk()
    elif command in ("--risk-limits", "-r"):
        risk_limits()
    elif command in ("--simulate", "-s") and len(args) >= 5:
        side_str = args[1]
        try:
            quantity = float(args[2])
        except ValueError:
            print(f"✗ Invalid quantity: {args[2]}")
            return
        symbol = args[3]
        try:
            price = float(args[4])
        except ValueError:
            print(f"✗ Invalid price: {args[4]}")
            return
        simulate_trade(side_str, quantity, symbol, price)
    elif command in ("--help", "-h"):
        print("""
Trading Bot CLI Demo Mode

Commands:
  --check, -c       Check risk status and validation
  --risk-limits, -r  Display current risk limits
  --simulate, -s    Simulate a trade (demo only)
    Usage: --simulate BUY|SELL QUANTITY SYMBOL PRICE
  --help, -h        Show this help message

Safety:
  - All trades blocked in DEMO mode
  - Risk limits enforced by risk_controls module
  - LLM never directly determines trade size
  - MAX_DAILY_LOSS cannot be overridden
        """)
    else:
        print(f"✗ Unknown command: {command}")
        print("Use --help for available commands")


if __name__ == "__main__":
    main_cli()