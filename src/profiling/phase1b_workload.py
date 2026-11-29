#!/usr/bin/env python3
"""
Phase 1B: Profile the REAL detect_zones() workload (the signal_validation.py loop pattern).
Bounded sample, no production code changes.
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

# --- Instrumentation: wrap functions to collect statistics ---

# Stats containers
atr_total = 0
atr_normal = 0
atr_fallback = 0
atr_null = 0
atr_total_time = 0.0
atr_input_sizes = []

dz_total = 0
dz_total_time = 0.0
dz_zones_per_call = []

# Track ATR calls made during each detect_zones invocation
# We'll use a per-call counter by recording the atr_total before/after detect_zones
_orig_atr = zd._calculate_atr
_orig_dz = zd.detect_zones

_atr_times = []  # time spent in each atr call
_atr_paths = []  # 'normal', 'fallback', or 'null' for each call

def instrumented_atr(highs, lows, closes, period=14):
    global atr_total, atr_normal, atr_fallback, atr_null, atr_total_time
    n = len(highs)
    if isinstance(highs, np.ndarray):
        n = highs.shape[0]
    start = time.perf_counter()
    result = _orig_atr(highs, lows, closes, period)
    elapsed = time.perf_counter() - start
    atr_total += 1
    atr_total_time += elapsed
    atr_input_sizes.append(n)
    if n == 0:
        atr_null += 1
        _atr_paths.append('null')
    elif n < period + 1:
        atr_fallback += 1
        _atr_paths.append('fallback')
    else:
        atr_normal += 1
        _atr_paths.append('normal')
    _atr_times.append(elapsed)
    return result

# Per-call tracking for detect_zones
_dz_atr_counts = []  # number of ATR calls inside each detect_zones call
_dz_atr_times = []   # time spent in ATR inside each detect_zones call

def instrumented_dz(*args, **kwargs):
    global dz_total, dz_total_time
    atr_before = atr_total
    atr_time_before = atr_total_time
    start = time.perf_counter()
    result = _orig_dz(*args, **kwargs)
    elapsed = time.perf_counter() - start
    dz_total += 1
    dz_total_time += elapsed
    dz_zones_per_call.append(len(result.zones))
    atr_after = atr_total
    atr_time_after = atr_total_time
    _dz_atr_counts.append(atr_after - atr_before)
    _dz_atr_times.append(atr_time_after - atr_time_before)
    return result

# Install wrappers
zd._calculate_atr = instrumented_atr
zd.detect_zones = instrumented_dz

# --- Load data ---
print("Loading XAUUSD M15 data...")
loader = HistoricalDataLoader(data_dir=r'D:\Projects\trading_bot\src\historical_data')
data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
total_candles = len(data.candles)
print(f"Total candles in dataset: {total_candles}")
print(f"Expected detect_zones calls in full run: {total_candles}")
print()

# --- Bounded sample ---
sample_n = 800
print(f"Bounded sample: first {sample_n} candles ({sample_n/total_candles*100:.2f}% of dataset)")

# Memory tracking
tracemalloc.start()

# cProfile
profiler = cProfile.Profile()
profiler.enable()

# Execute the workload (the exact pattern from signal_validation.py)
t0 = time.perf_counter()
for idx in range(sample_n):
    prefix = data.candles[:idx + 1]
    highs = np.array([c.high for c in prefix], dtype=float)
    lows = np.array([c.low for c in prefix], dtype=float)
    opens = np.array([c.open for c in prefix], dtype=float)
    closes = np.array([c.close for c in prefix], dtype=float)
    zd.detect_zones(highs, lows, opens, closes,
                    symbol='XAUUSD', timeframe='M15',
                    swing_lookback=5, min_swing_strength=0.0, atr_period=14)
wall_time = time.perf_counter() - t0

profiler.disable()

peak_mem = tracemalloc.get_traced_memory()
tracemalloc.stop()

# --- Report ---
print()
print("="*72)
print("PHASE 1B BASELINE PROFILE — REAL signal_validation.py worklOAD")
print("="*72)
print(f"Sample: {sample_n} candles (from {total_candles} total)")
print(f"Command: C:\\Python314\\python.exe src\\profiling\\phase1b_workload.py")
print()

print("--- detect_zones() ---")
print(f"  Total invocations: {dz_total}")
print(f"  Total cumulative time: {dz_total_time:.4f}s")
print(f"  Wall-clock time (loop overhead included): {wall_time:.4f}s")
print(f"  Mean time per call: {dz_total_time/dz_total*1000:.4f}ms")

zones_arr = np.array(dz_zones_per_call)
print(f"  Zones returned: min={zones_arr.min()}, max={zones_arr.max()}, "
      f"mean={zones_arr.mean():.1f}, total={zones_arr.sum()}")

atr_per_dz = np.array(_dz_atr_counts)
print(f"  ATR calls per detect_zones: min={atr_per_dz.min()}, max={atr_per_dz.max()}, "
      f"mean={atr_per_dz.mean():.1f}, total={atr_per_dz.sum()}")

print()
print("--- _calculate_atr() ---")
print(f"  Total invocations: {atr_total}")
print(f"  Total cumulative time: {atr_total_time:.4f}s")
print(f"  Normal-path calls (len >= period+1): {atr_normal}")
print(f"  Fallback-path calls (0 < len < period+1): {atr_fallback}")
print(f"  Null-path calls (len == 0): {atr_null}")
print(f"  Mean time per call: {atr_total_time/max(1,atr_total)*1000000:.2f}us")

if atr_input_sizes:
    sizes = np.array(atr_input_sizes)
    print(f"  Input size distribution: min={sizes.min()}, max={sizes.max()}, "
          f"mean={sizes.mean():.1f}, p50={np.median(sizes):.1f}")

print()
print("--- Memory (tracemalloc) ---")
print(f"  Peak memory: {peak_mem[1]/1024/1024:.2f} MB")
print(f"  Current at end: {peak_mem[0]/1024/1024:.2f} MB")
print(f"  NOTE: tracemalloc adds measurement overhead (per-allocation metadata)")

print()
print("--- Repeated Prefix Processing ---")
total_elements = sample_n * (sample_n + 1) // 2
repeated = (sample_n - 1) * sample_n // 2
print(f"  Total array elements scanned (sum 1..{sample_n}): {total_elements:,}")
print(f"  Elements re-scanned (overlapping prefixes): {repeated:,} ({repeated/total_elements*100:.1f}%)")
print(f"  This O(n^2) prefix growth is the dominant structural cost.")

print()
print("--- cProfile Top 15 (cumulative time) ---")
stream = io.StringIO()
ps = pstats.Stats(profiler, stream=stream)
ps.sort_stats('cumulative')
ps.print_stats(15)
print(stream.getvalue())

# Projection to full dataset (THEORETICAL ONLY -- not measured)
print("--- Projection to full dataset (THEORETICAL, NOT MEASURED) ---")
ratio = total_candles / sample_n
print(f"  Full dataset ratio (n): {ratio:.1f}x")
print(f"  Projected detect_zones() calls (if full run): {total_candles}")
print(f"  Projected _calculate_atr() calls (theoretical n^2): "
      f"{int(atr_total * ratio ** 2):,}")
print(f"  Projected wall time (theoretical n^2 scaling): "
      f"{wall_time * ratio ** 2:.0f}s = {wall_time * ratio ** 2 / 3600:.1f} hours")
print(f"  NOTE: This is a mathematical extrapolation. The full 70,080-candle")
print(f"        validation was NOT executed (constraint: bounded sample only).")

print()
print("RESULT: Profiling complete. Measured facts vs estimates clearly separated.")
print("        No optimization implemented. Awaiting approval.")
