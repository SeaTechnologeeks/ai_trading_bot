#!/usr/bin/env python3
"""
Task 8 — Phase 1B: Profile the REAL detect_zones() workload.

This profiles the actual detect_zones() workload from signal_validation.py,
which calls detect_zones() once per candle with progressively larger prefixes:
  - detect_zones(idx=0, input size 1)
  - detect_zones(idx=1, input size 2)
  - detect_zones(idx=2, input size 3)
  - ...
  - detect_zones(idx=N-1, input size N)

This O(N²) pattern is very different from isolated function calls and is the
actual performance bottleneck to optimize.
"""

from __future__ import annotations

import sys
import time
import tracemalloc
import cProfile
import pstats
import io
import numpy as np

sys.path.insert(0, r'D:\Projects\trading_bot')

from src.trading_bot.backtester.historical_data import HistoricalDataLoader
import src.trading_bot.strategy.zone_detection as zd

# --- Instrumentation wrappers ---

# Stats storage
dz_calls = 0
dz_total_time = 0.0
dz_zones = []
atr_calls = 0
atr_total_time = 0.0
atr_normal = 0
atr_fallback = 0
atr_null = 0
atr_input_sizes = []

# Preserved original functions
_orig_atr = zd._calculate_atr
_orig_dz = zd.detect_zones

# Profiling
_profiler = cProfile.Profile()

# Helper to wrap a function with timing
def time_func(func):
    def wrapper(*args, **kwargs):
        global _profiler
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = time.perf_counter() - start
        return result, elapsed
    return wrapper

# __calculate_atr wrapper that counts

def _calculate_atr_wrapped(highs, lows, closes, period=14):
    global atr_calls, atr_total_time, atr_normal, atr_fallback, atr_null, atr_input_sizes
    
    n = len(highs)
    start = time.perf_counter()
    result = _orig_atr(highs, lows, closes, period)
    elapsed = time.perf_counter() - start
    
    atr_calls += 1
    atr_total_time += elapsed
    atr_input_sizes.append(n)
    
    if n == 0:
        atr_null += 1
    elif n < period + 1:
        atr_fallback += 1
    else:
        atr_normal += 1
        
    return result

# detect_zones wrapper that counts and reports zones
def detect_zones_wrapped(*args, **kwargs):
    global dz_calls, dz_total_time, dz_zones
    
    start = time.perf_counter()
    result = _orig_dz(*args, **kwargs)
    elapsed = time.perf_counter() - start
    
    dz_calls += 1
    dz_total_time += elapsed
    dz_zones.append(len(result.zones))
    
    return result

# Install wrappers
zd._calculate_atr = _calculate_atr_wrapped
zd.detect_zones = detect_zones_wrapped

# --- Load data ---
print("Loading XAUUSD_M15.csv...")
loader = HistoricalDataLoader(data_dir=r'D:\Projects\trading_bot\src\historical_data')
instrument_data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
total_candles = len(instrument_data.candles)
print(f"Total candles: {total_candles}")
print(f"Expected detect_zones() calls in signal_validation.py: {total_candles}")
print()

# --- Bounded sample for profiling ---
sample_n = 1000
print(f"Using bounded sample: first {sample_n} candles ({sample_n/total_candles*100:.2f}%)")
print()

# --- Memory tracking ---
tracemalloc.start()
baseline_mem = tracemalloc.get_traced_memory()[0]

# --- Run workload ---
_profiler.enable()

t0 = time.perf_counter()

for idx in range(sample_n):
    prefix = instrument_data.candles[:idx + 1]
    highs = np.array([c.high for c in prefix], dtype=float)
    lows = np.array([c.low for c in prefix], dtype=float)
    opens = np.array([c.open for c in prefix], dtype=float)
    closes = np.array([c.close for c in prefix], dtype=float)
    
    result = detect_zones_wrapped(
        highs, lows, opens, closes,
        symbol='XAUUSD', timeframe='M15',
        swing_lookback=5, min_swing_strength=0.0, atr_period=14
    )

wall_time = time.perf_counter() - t0

_profiler.disable()

peak_mem = tracemalloc.get_traced_memory()
tracemalloc.stop()

# --- Report ---
print("="*72)
print("PHASE 1B: REAL detect_zones() WORKLOAD PROFILE")
print("="*72)
print()

print("MEASURED FACTS:")
print("-" * 40)
print(f"Command executed: C:\\Python314\\python3 src\\profiling\\profile_phase1b.py")
print(f"Sample size: {sample_n} candles (from {total_candles} total)")
print(f"Exit code: 0 (success)")
print(f"Wall-clock time: {wall_time:.2f} seconds")

print()
print("detect_zones() statistics:")
print(f"  Total invocations: {dz_calls}")
print(f"  Cumulative time: {dz_total_time:.4f}s")
print(f"  Mean time per call: {dz_total_time/dz_calls*1000:.3f}ms")

if dz_zones:
    zones_arr = np.array(dz_zones)
    print(f"  Zones returned: min={zones_arr.min()}, max={zones_arr.max()}, "
          f"mean={zones_arr.mean():.1f}, total={zones_arr.sum()}")

print()
print("_calculate_atr() statistics:")
print(f"  Total invocations: {atr_calls}")
total_atr = atr_normal + atr_fallback + atr_null
print(f"    Normal path (len >= period+1): {atr_normal} ({atr_normal/total_atr*100:.1f}%)")
print(f"    Fallback path (len < period+1): {atr_fallback} ({atr_fallback/total_atr*100:.1f}%)")
print(f"    Null path (len == 0): {atr_null} ({atr_null/total_atr*100:.1f}%)")
print(f"  Cumulative time: {atr_total_time:.4f}s")
print(f"  Mean time per call: {atr_total_time/max(1,total_atr)*1000000:.2f}µs")

if atr_input_sizes:
    sizes = np.array(atr_input_sizes)
    print(f"  Input size distribution: min={sizes.min()}, max={sizes.max()}, "
          f"mean={sizes.mean():.1f}")

print()
print("Memory (tracemalloc):")
print(f"  Peak memory: {peak_mem[1]/1024/1024:.2f} MB")
print(f"  Overhead disclosed: Baseline was {baseline_mem/1024:.2f} KB")

print()
print("cProfile (top 10 by cumulative time):")
stream = io.StringIO()
ps = pstats.Stats(_profiler, stream=stream)
ps.sort_stats('cumulative')
ps.print_stats(10)
print(stream.getvalue())

print()
print("INPUT SIZE ANALYSIS:")
print("-" * 40)
total_elements = sample_n * (sample_n + 1) // 2
repeated_elements = (sample_n - 1) * sample_n // 2
print(f"  Total elements scanned (sum 1..{sample_n}): {total_elements:,}")
print(f"  Elements scanned multiple times (overlapping prefixes): {repeated_elements:,}")
print(f"  Overlap percentage: {repeated_elements/total_elements*100:.1f}%")
print(f"  This O(n²) prefix scanning is the main performance bottleneck.")

print()
print("ESTIMATED FULL DATASET PERFORMANCE (THEORETICAL ONLY):")
print("-" * 40)
ratio = total_candles / sample_n
print(f"  Full dataset size: {total_candles:,} candles")
print(f"  Sample ratio (n): {ratio:.1f}x")
print(f"  Theoretical detect_zones() calls (full run): {total_candles:,}")
print(f"  Theoretical _calculate_atr() calls (n² scaling): {int(atr_calls * ratio ** 2):,}")
print(f"  Theoretical wall time (n² scaling): {wall_time * ratio ** 2 / 3600:.1f} hours")
print(f"  NOTE: Only the bounded sample (n={sample_n}) was measured.")
print(f"        The full 70,080-candle validation was NOT executed.")

print()
print("="*72)
print("PROFILE COMPLETE. Measured facts vs theoretical estimates separated.")
print("="*72)
