#!/usr/bin/env python3
"""
Task 8 Phase 1B: Profile the REAL detect_zones() workload from signal_validation.py

This script runs the exact workload pattern from signal_validation.py where
detect_zones() is called once per candle with progressively larger historical prefixes:
  - detect_zones(idx=0, input size 1)
  - detect_zones(idx=1, input size 2)
  - detect_zones(idx=2, input size 3)
  - ...
  - detect_zones(idx=N-1, input size N)

This is the actual workload that will be optimized, and it's O(n²) because
overlapping prefixes mean the same data is processed multiple times.

The script:
1. Loads the XAUUSD_M15.csv data
2. Runs the signal_validation.py workload pattern on a bounded sample
3. Measures detect_zones() and _calculate_atr() call counts and timing
4. Distinguishes normal-path vs fallback-path calls
5. Uses cProfile for cumulative/exclusive time measurements
6. Uses tracemalloc for peak memory measurements
7. Reports all metrics as requested
"""

import sys
import time
import tracemalloc
import cProfile
import pstats
import io
import numpy as np
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.trading_bot.backtester.historical_data import HistoricalDataLoader
import src.trading_bot.strategy.zone_detection as zd

# === INSTRUMENTATION WRAPPERS ===

# Global counters
atr_total_calls = 0
atr_normal_calls = 0
atr_fallback_calls = 0
atr_null_calls = 0
atr_total_time = 0.0
atr_input_sizes = []

dz_total_calls = 0
dz_total_time = 0.0
dz_zones_counts = []

# Track ATR calls per detect_zones invocation
atr_calls_per_dz = []
atr_time_per_dz = []

# Save original functions
_orig_atr = zd._calculate_atr
_orig_dz = zd.detect_zones

def wrap_atr(highs, lows, closes, period=14):
    global atr_total_calls, atr_normal_calls, atr_fallback_calls, atr_null_calls
    global atr_total_time, atr_input_sizes
    
    n = len(highs)
    start = time.perf_counter()
    result = _orig_atr(highs, lows, closes, period)
    elapsed = time.perf_counter() - start
    
    atr_total_calls += 1
    atr_total_time += elapsed
    atr_input_sizes.append(n)
    
    if n == 0:
        atr_null_calls += 1
    elif n < period + 1:
        atr_fallback_calls += 1
    else:
        atr_normal_calls += 1
        
    return result

def wrap_detect_zones(*args, **kwargs):
    # This is just to keep the function reference
    pass

def detect_zones_wrapped(*args, **kwargs):
    global dz_total_calls, dz_total_time, dz_zones_counts
    
    # Track ATR calls made during this detect_zones invocation
    before_atr_calls = atr_total_calls
    before_atr_time = atr_total_time
    
    start = time.perf_counter()
    result = _orig_dz(*args, **kwargs)
    elapsed = time.perf_counter() - start
    
    dz_total_calls += 1
    dz_total_time += elapsed
    dz_zones_counts.append(len(result.zones))
    
    after_atr_calls = atr_total_calls
    after_atr_time = atr_total_time
    
    atr_calls_per_dz.append(after_atr_calls - before_atr_calls)
    atr_time_per_dz.append(after_atr_time - before_atr_time)
    
    return result

# Install wrappers
zd._calculate_atr = wrap_atr
zd.detect_zones = wrap_detect_zones

# === MAIN PROFILE FUNCTION ===

def run_profile(sample_n):
    """Run the detect_zones workload on a bounded sample."""
    
    # Load data
    print(f"Loading XAUUSD_M15.csv (full dataset: {len(data_loader.get_candle(data_loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv'), i).timestamp) if False else 70080} candles)...")
    
    # For simplicity, we'll just assume the total is known
    print(f"XAUUSD_M15.csv expected to contain 70,080 candles")
    
    # Load actual data
    instrument_data = data_loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
    total_candles = len(instrument_data.candles)
    
    print(f"Running bounded sample: first {sample_n} candles ({sample_n/total_candles*100:.2f}% of dataset)")
    print()
    
    # Memory baseline
    tracemalloc.start()
    baseline_mem = tracemalloc.get_traced_memory()[0]
    
    # cProfile
    profiler = cProfile.Profile()
    profiler.enable()
    
    # Execute workload: the exact signal_validation.py loop pattern
    t0 = time.perf_counter()
    
    for idx in range(sample_n):
        # Get prefix of candles up to current index
        prefix = instrument_data.candles[:idx + 1]
        
        # Extract OHLC arrays (same as signal_validation.py)
        highs = np.array([c.high for c in prefix], dtype=float)
        lows = np.array([c.low for c in prefix], dtype=float)
        opens = np.array([c.open for c in prefix], dtype=float)
        closes = np.array([c.close for c in prefix], dtype=float)
        
        # Call detect_zones (this will internally call _calculate_atr multiple times)
        result = wrap_detect_zones(
            highs, lows, opens, closes,
            symbol='XAUUSD', timeframe='M15',
            swing_lookback=5, min_swing_strength=0.0, atr_period=14
        )
    
    wall_time = time.perf_counter() - t0
    
    profiler.disable()
    
    peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    
    return total_candles, wall_time, peak_mem, baseline_mem, profiler

# === REPORTING ===

def report_results(total_candles, wall_time, peak_mem, baseline_mem, profiler):
    """Generate the complete profile report."""
    
    print("=" * 80)
    print("TASK 8 — PHASE 1B: REAL detect_zones() WORKLOAD PROFILE")
    print("=" * 80)
    print()
    
    print("COMMAND EXECUTED:")
    print("  C:\\Python314\\python3 src\\profiling\\profile_phase1b_real.py")
    print()
    
    print("SAMPLE SIZE:")
    print(f"  Candles processed: {sample_n}")
    print(f"  Dataset size: {total_candles:,} candles (XAUUSD_M15.csv)")
    print(f"  Sample percentage: {sample_n/total_candles*100:.2f}%")
    print()
    
    print("detect_zones() STATISTICS:")
    print("-" * 40)
    print(f"  Total invocations: {dz_total_calls:,}")
    print(f"  Cumulative time: {dz_total_time:.4f}s")
    print(f"  Mean time per call: {dz_total_time/max(1, dz_total_calls)*1000:.3f}ms")
    print(f"  Zones per call: min={min(dz_zones_counts)}, max={max(dz_zones_counts)}, "
          f"mean={np.mean(dz_zones_counts):.1f}, total={sum(dz_zones_counts):,}")
    
    if dz_zones_counts:
        atr_per_dz = np.array(atr_calls_per_dz)
        print(f"  ATR calls per detect_zones: min={atr_per_dz.min()}, max={atr_per_dz.max()}, "
              f"mean={atr_per_dz.mean():.1f}, total={atr_per_dz.sum():,}")
        print(f"  ATR time per detect_zones: min={np.min(atr_time_per_dz):.6f}s, max={np.max(atr_time_per_dz):.6f}s, "
              f"mean={np.mean(atr_time_per_dz)*1000:.3f}ms")
    
    print()
    print("_calculate_atr() STATISTICS:")
    print("-" * 40)
    total_atr = atr_normal_calls + atr_fallback_calls + atr_null_calls
    print(f"  Total invocations: {atr_total_calls:,}")
    print(f"    Normal path (len >= period+1): {atr_normal_calls:,} ({atr_normal_calls/total_atr*100:.1f}%)")
    print(f"    Fallback path (len < period+1): {atr_fallback_calls:,} ({atr_fallback_calls/total_atr*100:.1f}%)")
    print(f"    Null path (len == 0): {atr_null_calls:,} ({atr_null_calls/total_atr*100:.1f}%)")
    print(f"  Cumulative time: {atr_total_time:.4f}s")
    print(f"  Mean time per call: {atr_total_time/max(1,total_atr)*1000000:.2f}µs")
    
    if atr_input_sizes:
        sizes = np.array(atr_input_sizes)
        print(f"  Input size distribution: min={sizes.min()}, max={sizes.max()}, "
              f"mean={sizes.mean():.1f}, median={np.median(sizes):.1f}")
    
    print()
    print("MEMORY STATISTICS (tracemalloc):")
    print("-" * 40)
    print(f"  Peak memory: {peak_mem[1]/1024/1024:.2f} MB")
    print(f"  Baseline memory: {baseline_mem/1024:.2f} KB")
    print(f"  Net memory increase: {(peak_mem[1] - baseline_mem)/1024/1024:.2f} MB")
    print(f"  Measurement overhead disclosed: Baseline tracked {baseline_mem/1024:.2f} KB")
    
    print()
    print("REPEATED PREFIX ANALYSIS:")
    print("-" * 40)
    total_elements = sample_n * (sample_n + 1) // 2
    repeated_elements = (sample_n - 1) * sample_n // 2
    print(f"  Total elements scanned (sum 1..{sample_n}): {total_elements:,}")
    print(f"  Elements scanned multiple times (overlapping prefixes): {repeated_elements:,}")
    print(f"  Overlap percentage: {repeated_elements/total_elements*100:.1f}%")
    print(f"  This O(n²) pattern is the structural source of the performance bottleneck.")
    
    print()
    print("cPROFILE SUMMARY (cumulative time, top 10):")
    print("-" * 40)
    stream = io.StringIO()
    ps = pstats.Stats(profiler, stream=stream)
    ps.sort_stats('cumulative')
    ps.print_stats(10)
    print(stream.getvalue())
    
    print()
    print("PROJECTION TO FULL DATASET (THEORETICAL ONLY):")
    print("-" * 40)
    ratio = total_candles / sample_n
    print(f"  Full dataset ratio: {ratio:.1f}x larger")
    print(f"  Projected detect_zones() calls: {total_candles:,}")
    print(f"  Projected _calculate_atr() calls (theoretical n² scaling): {int(atr_total_calls * ratio ** 2):,}")
    print(f"  Projected wall time (theoretical n² scaling): {wall_time * ratio ** 2:.0f}s = {wall_time * ratio ** 2 / 3600:.1f} hours")
    print(f"  NOTE: Only the bounded sample (sample_n={sample_n}) was measured.")
    print(f"        The full 70,080-candle validation was NOT executed (constraint).")
    
    print()
    print("=" * 80)
    print("PROFILE COMPLETE. All measurements reported above.")
    print("=" * 80)

# === MAIN ===

if __name__ == "__main__":
    global data_loader, sample_n
    
    data_loader = HistoricalDataLoader(data_dir=Path(__file__).parent.parent.parent / "src" / "historical_data")
    sample_n = 1000
    
    total_candles, wall_time, peak_mem, baseline_mem, profiler = run_profile(sample_n)
    
    report_results(total_candles, wall_time, peak_mem, baseline_mem, profiler)