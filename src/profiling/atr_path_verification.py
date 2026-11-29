#!/usr/bin/env python3
# -*- coding: latin-1 -*-
"""
TASK 8 - Phase 2A.1, Step 3: ATR Call-Path Verification

Verify empirically which code path (_calculate_atr) takes for every call
site within detect_zones() using the ACTUAL XAUUSD_M15.csv dataset.

This determines whether a running-sum precomputation is SAFE for the
current implementation (i.e., whether ALL calls use the fallback path).
"""

from __future__ import annotations
import sys
import os

sys.path.insert(0, r'D:\Projects\trading_bot')

import numpy as np

# Instrumented ATR: records path taken for every call
call_log = []

import src.trading_bot.strategy.zone_detection as zd
import inspect

# Patch _calculate_atr to log every call while preserving original behavior
original_atr = zd._calculate_atr

def instrumented_atr(highs, lows, closes, period=14):
    """Wraps original ATR, logging the path taken."""
    n = len(highs)
    if n < period + 1:
        path = "FALLBACK"
    else:
        path = "NORMAL_TR_SMA"
    
    call_log.append({
        'n': n,
        'period': period,
        'path': path,
    })
    
    return original_atr(highs, lows, closes, period)

zd._calculate_atr = instrumented_atr

from src.trading_bot.backtester.historical_data import HistoricalDataLoader

print("=" * 80)
print("TASK 8 - PHASE 2A.1: ATR CALL-PATH VERIFICATION ON XAUUSD_M15.CSV")
print("=" * 80)
print()

data_dir = r'D:\Projects\trading_bot\src\historical_data'
loader = HistoricalDataLoader(data_dir=data_dir)
data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')

total_candles = len(data.candles)
print(f"Dataset: {total_candles} candles")
print()

# Run detect_zones() at the requested prefix sizes (where supported)
prefix_sizes = [100, 1000, 10000]
if total_candles < 10000:
    prefix_sizes = [min(100, total_candles), min(1000, total_candles)]

print("Running detect_zones() and logging every _calculate_atr call path...")
for size in prefix_sizes:
    if size > total_candles:
        break
    prefix = data.candles[:size]
    highs = np.array([c.high for c in prefix], dtype=float)
    lows = np.array([c.low for c in prefix], dtype=float)
    opens = np.array([c.open for c in prefix], dtype=float)
    closes = np.array([c.close for c in prefix], dtype=float)
    
    # Clear log for this run
    call_log.clear()
    
    result = zd.detect_zones(
        highs=highs,
        lows=lows,
        opens=opens,
        closes=closes,
        symbol='XAUUSD',
        timeframe='M15',
        swing_lookback=5,
        min_swing_strength=0.0,
        consolidation_threshold=3.0,
        atr_period=14,
        departure_lookback=10,
        base_confirmation_candles=2
    )
    
    fallback_count = sum(1 for c in call_log if c['path'] == 'FALLBACK')
    normal_count = sum(1 for c in call_log if c['path'] == 'NORMAL_TR_SMA')
    max_len = max(c['n'] for c in call_log) if call_log else 0
    max_period = max(c['period'] for c in call_log) if call_log else 0
    
    print(f"  prefix={size:5d} candles | "
          f"ATR calls={len(call_log):5d} | "
          f"fallback={fallback_count:5d} | "
          f"normal={normal_count:5d} | "
          f"max(input_len)={max_len:3d} | "
          f"max(period)={max_period:3d} | "
          f"zones={len(result.zones)} | "
          f"all_fallback={fallback_count == len(call_log)}")

print()

# Overall summary
if call_log:
    total_calls = len(call_log)
    fallback = sum(1 for c in call_log if c['path'] == 'FALLBACK')
    normal = sum(1 for c in call_log if c['path'] == 'NORMAL_TR_SMA')
    max_len = max(c['n'] for c in call_log)
    max_period = max(c['period'] for c in call_log)

    print("OVERALL SUMMARY:")
    print(f"  Total ATR calls observed: {total_calls}")
    print(f"  Fallback path: {fallback} ({100*fallback/total_calls:.1f}%)")
    print(f"  Normal TR+SMA path: {normal} ({100*normal/total_calls:.1f}%)")
    print(f"  Max input array length: {max_len}")
    print(f"  Max period used: {max_period}")
    print()

    if normal == 0:
        print("RESULT: ALL ATR calls use the FALLBACK path on real data.")
        print("  This means running-sum precomputation IS equivalent for the")
        print("  current detect_zones() implementation.")
    else:
        print("RESULT: SOME ATR calls use the NORMAL path.")
        print("  Running-sum precomputation would NOT be safe for those calls.")

print()
print("=" * 80)
print("VERIFICATION COMPLETE")
print("=" * 80)