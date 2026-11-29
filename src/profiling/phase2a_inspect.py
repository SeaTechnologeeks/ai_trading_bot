#!/usr/bin/env python3
"""
TASK 8 - Phase 2A: Inspect and Design - O(n²) Repeated-Prefix Optimization

This script thoroughly inspects the codebase to establish:
1. Which calculations can safely reuse results between consecutive candle prefixes
2. Which must be recalculated when a new candle arrives
3. Dependency graph for incremental updates
4. Invalidation conditions

The goal is to design a safe incremental approach that preserves the reference
implementation's observable behavior exactly.
"""

from __future__ import annotations
import sys
import os
import hashlib
import numpy as np
from pathlib import Path

sys.path.insert(0, r'D:\Projects\trading_bot')

from src.trading_bot.backtester.historical_data import HistoricalDataLoader
import src.trading_bot.strategy.zone_detection as zd
import src.trading_bot.strategy.market_structure as ms
import inspect

print("=" * 80)
print("TASK 8 - PHASE 2A: INSPECT AND DESIGN")
print("=" * 80)
print()

# === Record file hashes ===
print("1. RECORDING FILE HASHES")
print("-" * 40)
files_to_hash = [
    'src/trading_bot/strategy/zone_detection.py',
    'src/trading_bot/strategy/market_structure.py',
    'src/trading_bot/strategy/zone_quality.py',
    'src/trading_bot/strategy/fvg.py',
    'src/trading_bot/strategy/entry_confirmation.py',
    'src/trading_bot/strategy/signal_generator.py',
    'signal_validation.py',
    'signal_validation_cached.py',
    'src/trading_bot/backtester/historical_data.py',
]
for f in files_to_hash:
    if os.path.exists(f):
        with open(f, 'rb') as fp:
            md5 = hashlib.md5(fp.read()).hexdigest()
            print(f"  {f}: MD5={md5}")
    else:
        print(f"  {f}: NOT FOUND")
print()

# === 2. INSPECT detect_zones() dependency structure ===
print("2. ANALYZING detect_zones() INTERNAL DEPENDENCIES")
print("-" * 40)

# Get source code
source = inspect.getsource(zd.detect_zones)

# Extract key function calls and their dependencies
dependencies = {
    'find_swing_points': 'market_structure.find_swing_points()',
    'get_market_structure': 'market_structure.get_market_structure()',
    '_calculate_atr': 'zone_detection._calculate_atr()',
}

for func, dep in dependencies.items():
    present = func in source
    print(f"  {func}: {'PRESENT' if present else 'ABSENT'} -> {dep}")

print()

# Check _calculate_atr implementation details
print("3. _calculate_atr() FALLBACK ANALYSIS")
print("-" * 40)
source_atr = inspect.getsource(zd._calculate_atr)
# Extract the fallback condition
for line in source_atr.split('\n'):
    if 'len(highs)' in line.lower() or 'period' in line.lower() or 'np.mean' in line.lower():
        print(f"  {line.strip()}")
print()

# === 4. Analyze the O(n²) prefix scan pattern ===
print("4. ANALYZING THE O(n²) PREFIX SCAN PATTERN")
print("-" * 40)

print("""Pattern replicated from signal_validation.py:
   for idx in range(total_bars):
       prefix = instrument_data.candles[:idx + 1]      # grows: 1, 2, 3, ..., N
       highs = np.array([c.high for c in prefix], dtype=float)
       lows = np.array([c.low for c in prefix], dtype=float)
       opens = np.array([c.open for c in prefix], dtype=float)
       closes = np.array([c.close for c in prefix], dtype=float)
       result = detect_zones(highs, lows, opens, closes, ...)

This means detect_zones() is called with input sizes 1, 2, 3, ..., N.
Each call processes data that overlaps heavily with the previous call.""")

print()
print("OVERLAP ANALYSIS:")
print("  Total elements scanned (sum 1..N): N*(N+1)/2")
print("  New elements added each iteration: 1 (just the new candle)")
print("  Repeated elements: (N*(N+1)/2) - N = N*(N-1)/2")
print("  Overlap percentage: (N-1)/N * 100% -> 100% as N grows")
print()

# === 5. Dependency mapping for incremental updates ===
print("5. DEPENDENCY MAP FOR INCREMENTAL UPDATES")
print("-" * 40)

print("""KEY INSIGHT: detect_zones() has the following internal dependencies:

1. find_swing_points(highs, lows, lookback=5, min_strength=0.0)
   - Takes highs/lows arrays of current prefix length
   - Returns swing highs/lows from fractal detection
   - CAN be incremental: when prefix grows by 1, only the new candle
     needs to be checked against existing swing points

2. get_market_structure(highs, lows, ...)
   - Uses find_swing_points internally
   - Returns trend direction and counts
   - CAN be incremental if swing points are cached/incrementally updated

3. _calculate_atr(highs, lows, closes, period=14)
   - Always falls to fallback: np.mean(highs - lows) when len < period+1
   - NORMAL PATH (true TR + SMA) is unreachable with default params
   - Even on normal path: ATR depends ONLY on current prefix data
   - Can be cached: ATR for prefix of size k reuses most data from size k-1

4. Zone quality features extraction
   - Depends on zone.base_info, zone.last_departure, etc.
   - Zone properties change as prefix grows
   - Must be recalculated but features have internal structure

5. Signal generation
   - Final output: depends on ALL above
   - Must produce identical output to reference""")

print()
print("6. DESIGN CONCLUSIONS")
print("-" * 40)

print("""OPTIMIZATION STRATEGY: Incremental Prefix Processing

CORE IDEA: When moving from prefix size k to k+1 (adding one candle),
incrementally update internal state rather than recomputing from scratch.

WHAT CAN BE INCREMENTALLY UPDATED:
  ✓ Swing point detection: Only the new candle at index k needs
     checking against existing swing points. Old swing points remain
     valid unless the new candle invalidates them.
  ✓ Market structure: Can be incrementally updated from swing points
  ✓ ATR fallback: Even though it's np.mean(highs-lowss), we can
     maintain a running sum: sum_k+1 = sum_k + (high[k] - low[k])
     This makes ATR O(1) per step instead of O(k)
  ✓ FVG tracking: New candle may create/destroy FVGs; track active FVGs

WHAT MUST BE RE-EVALUATED (but can use cached results):
  ✓ Swing high/low detection: New candle might create new swing points
       or invalidate existing ones; check only the new candle's vicinity
  ✓ Zone base formation: Base uses departure_lookback=10 candles before
     the swing point; when prefix grows, base boundaries may shift
  ✓ Zone freshness/counting: Each test of a zone increments freshness;
     this is inherently sequential and must be tracked

WHAT CANNOT BE Incrementally Updated (must recompute, but from cached data):
  ✓ Full zone detection from scratch on each prefix size — but we can
     cache the base formation data and only update what changes

KEY OBSERVATION from profiling:
  - 99.8% of elements re-scanned is the dominant cost
  - ATR is 0.20% of wall time — optimizing it yields marginal benefit
  - The REAL win is in avoiding redundant swing point and market structure
    recomputation across overlapping prefixes

SAFE APPROACH:
  1. Keep reference implementation entirely unchanged (no modifications)
  2. Create an optimized path that:
     a. Caches swing points from previous prefix
     b. Incrementally updates when new candle arrives
     c. Caches ATR running sum
     d. Caches FVG state
  3. Validate equivalence on bounded sequences before any benchmarking
  4. Never modify the reference algorithm or its outputs""")

print()

# === 7. Summarize and save design notes ===
print("7. DESIGN NOTES SUMMARY")
print("-" * 40)
print("""Design Principle: Incremental Prefix Processing with Caching

PHASE 2A DESIGN SUMMARY:

1. PRIMARY OPTIMIZATION TARGET: O(n²) prefix redundancy
   - 99.8% of elements re-scanned across 800-candle workload
   - Each prefix of size k shares k-1 elements with prefix of size k-1
   - Goal: Avoid re-scanning the overlapping portion

2. CANDIDATE OPTIMIZATIONS (in order of expected impact):
   a. Incremental swing point updates: Check only new candle against
      existing swing points; O(1) per step instead of O(k)
   b. Running sum for ATR fallback: Maintain sum(highs - lows) incrementally
      Instead of recomputing from each prefix -> O(1) per step
   c. Incremental FVG tracking: Track active FVGs; new candle may add/remove
   d. Cached market structure: Reuse swing points to avoid recomputation

3. WHAT NOT TO OPTIMIZE:
   - Reference implementation unchanged
   - Strategy rules, zone boundaries, zone IDs, quality tiers
   - Freshness counting (inherently sequential)
   - Signal generation logic
   - Any output that must match reference exactly

4. VALIDATION REQUIREMENTS (Phase 2B):
   - Differential tests on bounded sequences (not full 15-dataset)
   - Verify zone IDs, deduplication, output ordering match reference
   - Test candle sequences that: confirm swings, invalidate zones, change quality
   - Run existing regression suite
   - Benchmark only after differential tests pass

5. CONSTRAINTS CHECKLIST:
   ✓ No production code changes to reference files
   ✓ Changes in isolated module only
   ✓ TRADING_ENABLED=false maintained
   ✓ No MT5 connections or broker orders
   ✓ No strategy/risk-parameter changes
   ✓ No full 15-dataset validation during implementation
   ✓ Document all limitations and untested outputs

6. NEXT IMMEDIATE STEPS (Phase 2B):
   - Implement incremental swing point update logic
   - Implement running sum for ATR fallback
   - Create differential test suite
   - Validate equivalence on sample sequences
   - Measure runtime improvement on same inputs

The design preserves the reference implementation exactly while providing
an optimized path that can be validated and benchmarked.""")
)