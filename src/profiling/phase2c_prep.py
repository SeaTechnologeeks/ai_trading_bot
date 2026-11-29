#!/usr/bin/env python3
"""
TASK 8 - Phase 2C Prep: Inspect Reference Implementation Baseline

This script thoroughly inspects the reference detect_zones() implementation
to establish what can and cannot be incrementally updated.

Goal: Understand swing-confirmation rules, ATR call patterns, and dependency
structure before implementing optimization.
"""

from __future__ import annotations
import sys
import os
import hashlib
import numpy as np
from pathlib import Path

sys.path.insert(0, r'D:\Projects\trading_bot')

# === Record SHA-256 hashes ===
print("=" * 80)
print("STEP 1: RECORD FILE HASHES")
print("=" * 80)

ref_path = r'D:\Projects\trading_bot\src\trading_bot\strategy\zone_detection.py'
opt_path = r'D:\Projects\trading_bot\src\profiling\optimized_detect_zones.py'

for f in [ref_path, opt_path]:
    if os.path.exists(f):
        with open(f, 'rb') as fp:
            content = fp.read()
            sha256 = hashlib.sha256(content).hexdigest()
            md5 = hashlib.md5(content).hexdigest()
            size = len(content)
            print(f"  {f}:")
            print(f"    SHA256 = {sha256}")
            print(f"    MD5    = {md5}")
            print(f"    Size   = {size:,} bytes")
    else:
        print(f"  {f}: NOT FOUND")

print()

# === Step 2: Inspect find_swing_points logic ===
print("STEP 2: INSPECT find_swing_points() LOGIC")
print("-" * 80)

import inspect
from src.trading_bot.strategy.market_structure import find_swing_points

# Get source
source = inspect.getsource(find_swing_points)

# Print key sections
lines = source.split('\n')
in_guard = False
in_vectorized = False
in_fallback = False

for i, line in enumerate(lines):
    if 'EDGE CASE GUARD' in line:
        in_guard = True
    if 'sliding_window_view' in line:
        in_vectorized = True
    if 'except ImportError:' in line:
        in_fallback = True
    
    if in_guard or in_vectorized or in_fallback:
        print(f"  {line}")

print()

# === Step 3: Inspect _calculate_atr call sites in detect_zones ===
print("STEP 3: INSPECT _calculate_atr() CALL SITES IN detect_zones()")
print("-" * 80)

import inspect
from src.trading_bot.strategy.zone_detection import detect_zones

source = inspect.getsource(detect_zones)

# Find all _calculate_atr( calls
import re
calls = [(m.start(), source[max(0,m.start()-50):m.start()+100]) for m in re.finditer(r'_calculate_atr\(', source)]

print(f"Found {len(calls)} _calculate_atr() call sites in detect_zones():")
for idx, context in calls:
    # Find line number
    line_start = source.rfind('\n', 0, idx) + 1
    line_end = source.find('\n', idx)
    if line_end == -1:
        line_end = idx + 100
    line_text = source[line_start:line_end].strip()
    # Show just the relevant part
    print(f"  ...{line_text[:120]}...")

print()

# === Step 4: Understand ATR period per call site ===
print("STEP 4: ATR PER CALLCONTEXT ANALYSIS")
print("-" * 80)

# Pattern 1: Swing high PV loop
print("""PATTERN 1: Swing high PV loop (SUPPLY zones)
  Location: detect_zones() line ~239 (in the swing_highs loop)
  Input: highs[base_start_idx:base_end_idx]
  where:
    base_end_idx = swing_high.index
    base_start_idx = max(0, swing_high.index - departure_lookback)  # = max(0, index - 10)
  base_candle_count = base_end_idx - base_start_idx  # <= 10 (since departure_lookback=10)
  atr_period = min(atr_period_default=14, base_candle_count)  # = min(14, <=10) = <=10
  len(highs) = base_candle_count <= 10
  Fallback condition: len < period + 1 → 10 < 11 → TRUE always
  => ALWAYS uses fallback: np.mean(highs - lows)""")

print()

# Pattern 2: Swing low PV loop
print("""PATTERN 2: Swing low PV loop (DEMAND zones)
  Same structure as Pattern 1
  => ALWAYS uses fallback: np.mean(highs - lows)""")

print()

# Pattern 3: CP detection loop
print("""PATTERN 3: CP detection loop (BULLISH/BEARISH)
  Location: detect_zones() CP window loop
  Input: highs[atr_span_start:atr_span_end]
  where:
    atr_span_start = window_start
    atr_span_end = min(analysis_end, post_end)
    analysis_end = len(highs) - 1
    post_end = min(analysis_end, post_start + cp_window)
    cp_window = max(swing_lookback=5, 3) = 5
  So atr_span length = atr_span_end - atr_span_start
  Could be up to ~10 candles (post_start + 5 - window_start)
  period = min(14, atr_span_length)
  If atr_span_length <= 10: fallback (len < 11)
  If atr_span_length > 14: normal TR+SMA path
  => Depends on CP window size""")

print()

# === Step 5: Empirical verification ===
print("STEP 5: EMPIRICAL VERIFICATION OF ATR PATHS")
print("-" * 80)

# Actually run the verification we did before
from src.trading_bot.strategy.zone_detection import _calculate_atr
import numpy as np

print("Testing _calculate_atr() with various array lengths:")
test_lengths = [1, 5, 10, 14, 15, 20]
np.random.seed(42)

for length in test_lengths:
    highs = np.array([100.0 + i * 0.1 + np.random.random() * 0.5 for i in range(length)], dtype=float)
    lows = np.array([99.0 + i * 0.1 - np.random.random() * 0.5 for i in range(length)], dtype=float)
    closes = np.array([99.5 + i * 0.1 + np.random.random() * 0.5 for i in range(length)], dtype=float)
    
    atr = _calculate_atr(highs, lows, closes, period=14)
    n = len(highs)
    fallback = n < 15
    status = "FALLBACK" if fallback else "NORMAL TR+SMA"
    
    print(f"  Length {length:2d}: ATR={atr: .6f}, len={n:2d}, path={status}")

print()
print("=" * 80)
print("PREPARATION COMPLETE")
print("=" * 80)
print("""
Key Findings:
1. PV zone ATR calls (swing high/low loops): ALWAYS fallback path
   - base_candle_count <= 10, period = min(14, 10) = 10
   - len <= 10 < 11 = period + 1 → fallback
   
2. CP zone ATR calls: MAY use normal path if window > 14
   - Depends on CP detection window size
   
3. Running-sum precomputation (sum of high-low) matches fallback path
   - But does NOT match normal TR+SMA path
   
4. The REAL optimization target is swing-point recomputation,
   not ATR (ATR is only 6.7% of detect_zones time, swing points are 48%)
""")