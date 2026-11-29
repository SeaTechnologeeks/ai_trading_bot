#!/usr/bin/env python3
"""Profile detect_zones() and _calculate_atr() functions with timing and memory measurements."""

import sys
import time
import tracemalloc
from pathlib import Path

# Add the project root to path
sys.path.insert(0, str(Path(__file__).parent))

from src.trading_bot.strategy.zone_detection import detect_zones, _calculate_atr
import numpy as np

# Global counters for function calls
call_counts = {
    'detect_zones': 0,
    '_calculate_atr': 0,
}

def profile_function(func_name, func, *args, **kwargs):
    """Count function calls and measure execution time and memory."""
    call_counts[func_name] += 1
    
    # Start memory tracing
    tracemalloc.start()
    
    start_time = time.perf_counter()
    result = func(*args, **kwargs)
    end_time = time.perf_counter()
    
    # Get memory stats
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    
    elapsed = end_time - start_time
    
    print(f"Function: {func_name}")
    print(f"  Calls: {call_counts[func_name]}")
    print(f"  Time: {elapsed:.4f}s")
    print(f"  Memory: {current / 1024 / 1024:.2f} MB current, {peak / 1024 / 1024:.2f} MB peak")
    print()
    return result, elapsed, current, peak


def test_detect_zones():
    """Test detect_zones with different indices."""
    print("=== Testing detect_zones() ===")
    
    # Load historical data for XAUUSD M15
    from src.trading_bot.backtester.historical_data import HistoricalDataLoader
    loader = HistoricalDataLoader(data_dir='D:/Projects/trading_bot/src/historical_data')
    
    # Load XAUUSD M15 data
    try:
        data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
        total_bars = len(data.candles)
        print(f"Loaded XAUUSD_M15.csv with {total_bars} candles")
    except Exception as e:
        print(f"Error loading data: {e}")
        return
    
    # Test with different indices
    indices = [100, 1000, 10000]
    for idx in indices:
        if idx < total_bars:
            highs = np.array([c.high for c in data.candles[:idx]], dtype=float)
            lows = np.array([c.low for c in data.candles[:idx]], dtype=float)
            opens = np.array([c.open for c in data.candles[:idx]], dtype=float)
            closes = np.array([c.close for c in data.candles[:idx]], dtype=float)
            
            result, elapsed, current, peak = profile_function(
                'detect_zones', detect_zones,
                highs, lows, opens, closes,
                symbol='XAUUSD', timeframe='M15',
                swing_lookback=5, min_swing_strength=0.0,
                atr_period=14
            )
            print(f"  detect_zones(idx={idx}): {len(result.zones)} zones found")
        else:
            print(f"  detect_zones(idx={idx}): skipped (not enough data)")


def test_calculate_atr():
    """Test _calculate_atr function."""
    print("=== Testing _calculate_atr() ===")
    
    # Create sample data for ATR calculation
    # Using the first few candles from our loaded data
    sample_highs = np.array([100.0, 101.0, 102.0, 103.0, 104.0, 105.0, 106.0, 107.0, 108.0, 109.0], dtype=float)
    sample_lows = np.array([99.0, 98.0, 97.0, 96.0, 95.0, 94.0, 93.0, 92.0, 91.0, 90.0], dtype=float)
    sample_closes = np.array([100.5, 101.5, 102.5, 103.5, 104.5, 105.5, 106.5, 107.5, 108.5, 109.5], dtype=float)
    
    # Test with different periods
    periods = [5, 10, 14, 20]
    for period in periods:
        result, elapsed, current, peak = profile_function(
            '_calculate_atr', _calculate_atr,
            sample_highs, sample_lows, sample_closes, period=period
        )
        print(f"  _calculate_atr(period={period}): ATR = {result}")


if __name__ == "__main__":
    print("Starting profile of detect_zones() and _calculate_atr()\n")
    
    # Profile detect_zones
    test_detect_zones()
    
    print("\n" + "="*60)
    print("Testing _calculate_atr()\n")
    test_calculate_atr()