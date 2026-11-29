#!/usr/bin/env python
"""Fix candle.get() calls in execution_simulator.py"""

import sys
sys.path.insert(0, '.\\src')

with open('.\\src\\trading_bot\\backtester\\execution_simulator.py', 'r') as f:
    content = f.read()

# Replace all candle.get("high", 0.0) with candle.high  
content = content.replace('candle.get("high", 0.0)', 'candle.high')
content = content.replace('candle.get("low", 0.0)', 'candle.low')
content = content.replace('candle.get("open", 0.0)', 'candle.open')
content = content.replace('candle.get("close", 0.0)', 'candle.close')

# Fix walrus operator lines  
content = content.replace('(high := candle.get("high", 0.0)', '(high := candle.high)')
content = content.replace('(low := candle.get("low", 0.0)', '(low := candle.low)')

with open('.\\src\\trading_bot\\backtester\\execution_simulator.py', 'w') as f:
    f.write(content)

print('Fixed all candle.get() calls in execution_simulator.py')