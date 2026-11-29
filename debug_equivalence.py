#!/usr/bin/env python
"""Debug script to understand equivalence test failures."""

import sys
sys.path.insert(0, r'D:\Projects\trading_bot')

import numpy as np
from src.trading_bot.strategy.market_structure_original import (
    find_swing_points as find_swing_points_original,
    SwingPointResult, SwingPoint
)

from src.trading_bot.strategy.market_structure_optimized import (
    find_swing_points as find_swing_points_optimized,
)

def debug_small_test():
    """Run a small test to see what's happening."""
    # Create small test arrays
    highs = np.array([10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0], dtype=float)
    lows = np.array([5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0], dtype=float)
    lookback = 5
    min_strength = 0.0
    
    print("Input arrays:")
    print(f"  highs: {highs}")
    print(f"  lows:  {lows}")
    print(f"  lookback: {lookback}")
    print()
    
    # Get results from both implementations
    orig_results = find_swing_points_original(highs, lows, lookback, min_strength)
    opt_results = find_swing_points_optimized(highs, lows, lookback, min_strength)
    
    print(f"Original results: {len(orig_results)} swing points")
    print(f"Optimized results: {len(opt_results)} swing points")
    print()
    
    # Compare each result
    for i, (orig, opt) in enumerate(zip(orig_results, opt_results)):
        print(f"Comparison {i}:")
        print(f"  Original:   index={orig.index}, price={orig.price}, type={orig.swing_type.name}, strength={orig.strength}")
        print(f"  Optimized:  index={opt.index}, price={opt.price}, type={opt.swing_type.name}, strength={opt.strength}")
        
        # Check each field
        index_match = orig.index == opt.index
        price_match = orig.price == opt.price
        type_match = orig.swing_type == opt.swing_type
        strength_match = abs(orig.strength - opt.strength) < 1e-10
        
        print(f"  Matches:    index={index_match}, price={price_match}, type={type_match}, strength={strength_match}")
        
        if not (index_match and price_match and type_match and strength_match):
            print(f"  *** MISMATCH FOUND ***")
            return False
        print()
    
    print("All comparisons passed!")
    return True

def debug_median_calculation():
    """Debug the median calculation specifically."""
    highs = np.array([10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0], dtype=float)
    lows = np.array([5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0], dtype=float)
    lookback = 5
    
    print("Median calculation debug:")
    print(f"Array length: {len(highs)}")
    print(f"Lookback: {lookback}")
    print(f"Loop range: {lookback} to {len(highs)-1-lookback}")
    print()
    
    from numpy.lib.stride_tricks import sliding_window_view
    
    # Test manual median calculation for a few positions
    for i in [lookback, lookback + 1, lookback + 2]:  # First few iterations
        print(f"Position i={i}:")
        
        # Original calculation
        low_start = max(0, i - lookback)
        low_end = min(len(lows), i + lookback + 1)
        low_window = lows[low_start:low_end]
        orig_median = np.median(low_window)
        
        print(f"  Low window indices: [{low_start}:{low_end}]")
        print(f"  Low window values: {low_window}")
        print(f"  Original median: {orig_median}")
        
        # Optimized calculation
        window_size = 2 * lookback + 1
        windows_lows = sliding_window_view(lows, window_shape=window_size)
        opt_median = np.median(windows_lows[i - lookback])
        
        print(f"  View window index: {i - lookback}")
        print(f"  View window values: {windows_lows[i - lookback]}")
        print(f"  Optimized median: {opt_median}")
        print(f"  Match: {np.isclose(orig_median, opt_median)}")
        print()

if __name__ == '__main__':
    print("=" * 60)
    print("DEBUGGING EQUIVALENCE TEST")
    print("=" * 60)
    
    debug_median_calculation()
    print("=" * 60)
    debug_small_test()