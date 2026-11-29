"""Debug test for trading bot."""

import sys
sys.path.insert(0, r'C:\Users\SeaTech\.openclaw\workspace\trading_bot\src')
from trading_bot import settings as bs
from trading_bot.risk_controls import validate_trade_size
from trading_bot.types import TradeSide

print(f"Initial TRADING_MODE: {bs.TRADING_MODE}")
print(f"Initial TRADING_ENABLED: {bs.TRADING_ENABLED}")
print(f"Initial MAX_DAILY_LOSS: {bs.MAX_DAILY_LOSS}")
print(f"Initial MAX_POSITION_SIZE: {bs.MAX_POSITION_SIZE}")

# Test 1: Demo mode
bs.TRADING_MODE = 'DEMO'
bs.TRADING_ENABLED = False
result = validate_trade_size('AAPL', TradeSide.BUY, 10.0, 150.0, 10000.0)
print(f"\nTest 1 - Demo mode:")
print(f"  approved: {result['approved']}")
print(f"  reason: {result['reason']}")
assert result['approved'] is False and 'DEMO mode' in result['reason']

# Test 2: Trading disabled
bs.TRADING_MODE = 'LIVE'
bs.TRADING_ENABLED = False
result = validate_trade_size('AAPL', TradeSide.BUY, 10.0, 150.0, 10000.0)
print(f"\nTest 2 - Trading disabled:")
print(f"  approved: {result['approved']}")
print(f"  reason: {result['reason']}")
if result['approved'] is False:
    print("  PASS - Trading disabled blocks trades")
else:
    print(f"  FAIL - Expected blocked, got approved")

# Test 3: Risk limits
from trading_bot.risk_controls import get_risk_limits
limits = get_risk_limits()
print(f"\nTest 3 - Risk limits:")
print(f"  mode: {limits['trading_mode']}")
print(f"  enabled: {limits['trading_enabled']}")
print(f"  max_daily_loss: {limits['max_daily_loss']}")
print(f"  max_position_size: {limits['max_position_size']}")
if limits['trading_mode'] == 'DEMO' and limits['trading_enabled'] is False:
    print("  PASS - Default risk limits correct")
else:
    print("  FAIL")