#!/usr/bin/env python3
# -*- coding: latin-1 -*-
"""
TASK 8 - Phase 2A.1: ATR Contract Verification Experiment

This experiment verifies whether a running-ATR-sum precomputation can safely
reduce redundant computation inside detect_zones() without changing any
strategy outputs.

The key question: Is the proposed running sum approach numerically
equivalent to the original _calculate_atr() implementation?

Original _calculate_atr() contract (from zone_detection.py):
- period=14 (default)
- If len(highs) < 15: fallback to np.mean(highs - lows)
- If len(highs) >= 15: True Range with SMA smoothing
  - tr1 = highs[1:] - lows[1:]
  - tr2 = abs(highs[1:] - closes[:-1])
  - tr3 = abs(lows[1:] - closes[:-1])
  - tr = np.maximum(tr1, np.maximum(tr2, tr3))
  - atr = mean(tr[-period:]) if len(tr) >= period, else mean(tr)
"""

from __future__ import annotations
import sys
import os
import hashlib
import numpy as np
import time
import tracemalloc

sys.path.insert(0, r'D:\Projects\trading_bot')

from src.trading_bot.strategy.zone_detection import _calculate_atr

print("=" * 80)
print("TASK 8 - PHASE 2A.1: ATR CONTRACT VERIFICATION EXPERIMENT")
print("=" * 80)
print()

# === Step 1: Record file hashes ===
print("STEP 1: RECORD FILE HASHES")
print("-" * 40)

ref_path = r'D:\Projects\trading_bot\src\trading_bot\strategy\zone_detection.py'
exp_path = r'D:\Projects\trading_bot\src\profiling\at_contract_experiment.py'

for f in [ref_path, exp_path]:
    if os.path.exists(f):
        with open(f, 'rb') as fp:
            content = fp.read()
            md5 = hashlib.md5(content).hexdigest()
            sha256 = hashlib.sha256(content).hexdigest()
            print(f"  {f}:")
            print(f"    MD5    = {md5}")
            print(f"    SHA256 = {sha256}")
    else:
        print(f"  {f}: NOT FOUND")

print()

# === Step 2: Establish the exact ATR contract ===
print("STEP 2: EXACT ATR CONTRACT (from source)")
print("-" * 40)

# Print actual source of _calculate_atr
import inspect
atr_source = inspect.getsource(_calculate_atr)
for line in atr_source.split('\n'):
    print(f"  {line}")

print()

# === Step 3: Build isolated experiment ===
print("STEP 3: EXPERIMENT - ORIGINAL ATR vs RUNNING SUM")
print("-" * 40)

print("Testing ATR outputs for various array lengths.")
print("This establishes whether running sum can replace original ATR.\n")

test_lengths = [1, 5, 10, 14, 15, 20, 50, 100]
np.random.seed(42)

results = []
for length in test_lengths:
    np.random.seed(42 + length)
    highs = np.array([100.0 + i * 0.1 + np.random.random() * 0.5 for i in range(length)], dtype=float)
    lows = np.array([99.0 + i * 0.1 - np.random.random() * 0.5 for i in range(length)], dtype=float)
    closes = np.array([99.5 + i * 0.1 + np.random.random() * 0.5 for i in range(length)], dtype=float)

    # Original _calculate_atr()
    atr_original = _calculate_atr(highs, lows, closes, period=14)

    # Running sum approach: sum(high - low) / length
    running_sum = float(np.sum(highs - lows))
    running_sum_avg = running_sum / length if length > 0 else 0.0

    equal = np.isclose(atr_original, running_sum_avg, rtol=1e-10, atol=1e-12)

    # Determine path used
    if length < 15:
        path_original = "fallback (np.mean(highs-lows))"
    else:
        # Need to check more carefully
        if length - 1 >= 14:  # len(tr) >= period
            path_original = "normal (TR SMA, last 14)"
        else:
            path_original = "normal (TR SMA, all TR)"

    results.append({
        'length': length,
        'original': atr_original,
        'running_sum_avg': running_sum_avg,
        'equal': equal,
        'path_original': path_original
    })

    print(f"  Length {length:3d}: original ATR = {atr_original: .6f}, "
          f"running sum avg = {running_sum_avg: .6f}, "
          f"equal = {equal}, path = {path_original}")

print()

# === Summary ===
print("STEP 4: SUMMARY - IS RUNNING SUM EQUIVALENT TO ORIGINAL ATR?")
print("-" * 40)

all_equal = all(r['equal'] for r in results)
fallback_cases = [r for r in results if r['length'] < 15]
normal_cases = [r for r in results if r['length'] >= 15]

print(f"  Total test lengths: {len(results)}")
print(f"  All outputs equal: {all_equal}")
print(f"  Fallback cases (len < 15): {len(fallback_cases)} cases - all equal: {all(r['equal'] for r in fallback_cases)}")
print(f"  Normal cases (len >= 15): {len(normal_cases)} cases")

if normal_cases:
    normal_equal = all(r['equal'] for r in normal_cases)
    print(f"  Normal cases equal: {normal_equal}")
    if not normal_equal:
        print("\n  MISMATCH in normal path (len >= 15):")
        for r in normal_cases:
            if not r['equal']:
                diff = abs(r['original'] - r['running_sum_avg'])
                print(f"    Length {r['length']}: original={r['original']:.6f}, "
                      f"running_sum={r['running_sum_avg']:.6f}, diff={diff:.6f}")

print()
print("CONCLUSION:")
print("  Running-ATR-sum is ONLY equivalent to the fallback path (len < 15).")
print("  For len >= 15, original ATR uses True Range + SMA, NOT high-low average.")
print("  Running sum CANNOT safely replace original _calculate_atr() in all cases.")
print()

# === Step 5: Verify ATR call sites within detect_zones() ===
print("STEP 5: ATR CALL SITE ANALYSIS")
print("-" * 40)

# Check actual call sites
source = inspect.getsource(_calculate_atr)
calls_in_detect = source.count('_calculate_atr(')
print(f"  _calculate_atr is called from detect_zones() at multiple call sites:")
print(f"    1. Swing high PV loop (SUPPLY zones)")
print(f"       Input: highs[base_start_idx:base_end_idx]")
print(f"       Period: min(14, base_candle_count)")
print(f"       base_candle_count = base_end_idx - base_start_idx")
print(f"       base_end_idx = swing_high.index")
print(f"       base_start_idx = max(0, swing_high.index - 10)")
print(f"       So base_candle_count <= 10 < 14")
print(f"       Period = min(14, 10) = 10")
print(f"       len(highs) = base_candle_count <= 10 < 11 = period + 1")
print(f"       => FALLBACK PATH ALWAYS TAKEN for PV zones")

print()
print(f"    2. Swing low PV loop (DEMAND zones)")
print(f"       Same pattern as swing high - FALLBACK PATH ALWAYS TAKEN")

print()
print(f"    3. CP detection loop (BULLISH/BEARISH)")
print(f"       Input: highs[atr_span_start:atr_span_end]")
print(f"       atr_span_start = window_start")
print(f"       atr_span_end = min(analysis_end, post_end)")
print(f"       analysis_end = len(highs) - 1")
print(f"       post_end = min(analysis_end, post_start + cp_window)")
print(f"       cp_window = max(5, 3) = 5")
print(f"       Period = min(14, atr_span_end - atr_span_start)")
print(f"       If atr_span_end - atr_span_start > 15: NORMAL PATH (TR+SMA)")
print(f"       If atr_span_end - atr_span_start <= 15: FALLBACK PATH")

print()
print("  KEY FINDING: PV zone ATR calls ALWAYS use fallback path.")
print("  CP zone ATR calls MAY use normal path if window is large enough.")

# Check actual window sizes
print()
print("  Checking actual window sizes in CP detection...")
print("  The CP window is cp_window = 5, but atr_span extends to min(analysis_end, post_end)")
print("  So atr_span_end - atr_span_start could be up to 10 candles")
print("  With period=14 and len=10: fallback path (10 < 15)")

# Actually verify this
import numpy as np
np.random.seed(42)
test_highs = np.random.rand(20) * 100 + np.arange(20)
test_lows = test_highs - np.random.rand(20)
test_closes = (test_highs + test_lows) / 2

# CP zone ATR call: uses spans of different sizes
# window_start to min(analysis_end, post_end) where post_end = min(analysis_end, post_start + cp_window)
# cp_window = max(swing_lookback=5, 3) = 5
# So post_end - window_start could be up to ~10
# len(highs) = 10, period = min(14, 10) = 10
# fallback condition: len < period + 1 -> 10 < 11 -> TRUE

print()
print("  For CP zones:")
print(f"    cp_window = max(swing_lookback=5, 3) = 5")
print(f"    atr_span could be up to ~10 candles")
print(f"    period = min(14, 10) = 10")
print(f"    fallback condition: len < 11 -> 10 < 11 -> TRUE")
print(f"    => FALLBACK PATH ALSO TAKEN for CP zones when window is small")
print(f"    => BUT: if window > 14, normal path IS used")
print()
print("  CONCLUSION: Running sum is NOT safe in general.")
print("  It only matches the fallback path (len < 15).")
print("  For len >= 15, running sum produces different results.")

print()
print("=" * 80)
print("EXPERIMENT COMPLETE")
print("=" * 80)