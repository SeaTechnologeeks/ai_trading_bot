#!/usr/bin/env python3
"""
Task 8 Phase 1B: Profile the REAL detect_zones() workload from signal_validation.py

This script runs the actual workload pattern from signal_validation.py where
detect_zones() is called once per candle with progressively larger historical prefixes:
  - detect_zones(idx=0, input size 1)
  - detect_zones(idx=1, input size 2)
  - detect_zones(idx=2, input size 3)
  - ...
  - detect_zones(idx=N-1, input size N)

This is the actual O(n²) workload that will be optimized.
"""

from __future__ import annotations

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

# === INSTRUMENTATION ===

# Global counters
atr_calls = 0
atr_normal_calls = 0
atr_fallback_calls = 0
atr_null_calls = 0
atr_total_time = 0.0
atr_input_sizes = []

dz_calls = 0
dz_total_time = 0.0
dz_zones_counts = []

# Track ATR calls per detect_zones invocation
atr_calls_per_dz = []
atr_time_per_dz = []

# Save originals
_orig_atr = zd._calculate_atr
_orig_dz = zd.detect_zones

# Wrap functions
def wrap_atr(highs, lows, closes, period=14):
    global atr_calls, atr_normal_calls, atr_fallback_calls, atr_null_calls
    global atr_total_time, atr_input_sizes
    
    n = len(highs)
    start = time.perf_counter()
    result = _orig_atr(highs, lows, closes, period)
    elapsed = time.perf_counter() - start
    
    atr_calls += 1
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
    global dz_calls, dz_total_time, dz_zones_counts
    
    before_atr_calls = atr_calls
    before_atr_time = atr_total_time
    
    start = time.perf_counter()
    result = _orig_dz(*args, **kwargs)
    elapsed = time.perf_counter() - start
    
    dz_calls += 1
    dz_total_time += elapsed
    dz_zones_counts.append(len(result.zones))
    
    after_atr_calls = atr_calls
    after_atr_time = atr_total_time
    
    atr_calls_per_dz.append(after_atr_calls - before_atr_calls)
    atr_time_per_dz.append(after_atr_time - before_atr_time)
    
    return result

# Install wrappers
zd._calculate_atr = wrap_atr
zd.detect_zones = wrap_detect_zones

# === MAIN ===

if __name__ == "__main__":
    # Load data
    loader = HistoricalDataLoader(data_dir=Path(__file__).parent.parent.parent / "src" / "historical_data")
    instrument_data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
    total_candles = len(instrument_data.candles)
    
    sample_n = 800
    print(f"Loading XAUUSD M15: {total_candles} candles")
    print(f"Running Phase 1B profile on first {sample_n} candles ({sample_n/total_candles*100:.2f}%)")
    print()
    
    # Memory start
    tracemalloc.start()
    baseline_mem = tracemalloc.get_traced_memory()[0]
    
    # cProfile
    profiler = cProfile.Profile()
    profiler.enable()
    
    # Execute the exact workload pattern from signal_validation.py
    t0 = time.perf_counter()
    
    for idx in range(sample_n):
        prefix = instrument_data.candles[:idx + 1]
        highs = np.array([c.high for c in prefix], dtype=float)
        lows = np.array([c.low for c in prefix], dtype=float)
        opens = np.array([c.open for c in prefix], dtype=float)
        closes = np.array([c.close for c in prefix], dtype=float)
        
        result = wrap_detect_zones(
            highs, lows, opens, closes,
            symbol='XAUUSD', timeframe='M15',
            swing_lookback=5, min_swing_strength=0.0, atr_period=14
        )
    
    wall_time = time.perf_counter() - t0
    
    profiler.disable()
    
    peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    
    # Report
    print("="*72)
    print("PHASE 1B: REAL detect_zones() WORKLOAD PROFILE")
    print("="*72)
    print()
    print(f"Command: C:\\Python314\\python.exe src\\profiling\\profile_phase1b_correct.py")
    print(f"Sample: {sample_n} candles (from {total_candles} total)")
    print(f"Wall time: {wall_time:.2f}s")
    print()
    
    print("detect_zones() statistics:")
    print(f"  Total invocations: {dz_calls}")
    print(f"  Cumulative time: {dz_total_time:.4f}s")
    print(f"  Mean time per call: {dz_total_time/dz_calls*1000:.3f}ms")
    
    if dz_zones_counts:
        zones_arr = np.array(dz_zones_counts)
        print(f"  Zones returned: min={zones_arr.min()}, max={zones_arr.max()}, "
              f"mean={zones_arr.mean():.1f}, total={zones_arr.sum()}")
        
        atr_per_dz = np.array(atr_calls_per_dz)
        print(f"  ATR calls per detect_zones: min={atr_per_dz.min()}, max={atr_per_dz.max()}, "
              f"mean={atr_per_dz.mean():.1f}, total={atr_per_dz.sum()}")
    
    print()
    print("_calculate_atr() statistics:")
    print(f"  Total invocations: {atr_calls}")
    total_atr = atr_normal_calls + atr_fallback_calls + atr_null_calls
    print(f"    Normal: {atr_normal_calls} ({atr_normal_calls/total_atr*100:.1f}%)")
    print(f"    Fallback: {atr_fallback_calls} ({atr_fallback_calls/total_atr*100:.1f}%)")
    print(f"    Null: {atr_null_calls} ({atr_null_calls/total_atr*100:.1f}%)")
    print(f"  Cumulative time: {atr_total_time:.4f}s")
    print(f"  Mean time per call: {atr_total_time/max(1,total_atr)*1000000:.2f}µs")
    
    if atr_input_sizes:
        sizes = np.array(atr_input_sizes)
        print(f"  Input sizes: min={sizes.min()}, max={sizes.max()}, mean={sizes.mean():.1f}")
    
    print()
    print("Memory: Peak", peak_mem[1]/1024/1024, "MB")
    print()
    
    print("cProfile (cumulative):")
    stream = io.StringIO()
    ps = pstats.Stats(profiler, stream=stream)
    ps.sort_stats('cumulative')
    ps.print_stats(10)
    print(stream.getvalue())
    
    print()
    print("Repeated prefix analysis:")
    total_elements = sample_n * (sample_n + 1) // 2
    repeated = (sample_n - 1) * sample_n // 2
    print(f"  Total elements scanned: {total_elements:,}")
    print(f"  Repeated elements: {repeated:,} ({repeated/total_elements*100:.1f}%)")
    
    print()
    print("Projection to full dataset (theoretical):")
    ratio = total_candles / sample_n
    print(f"  Projected detect_zones() calls: {total_candles}")
    print(f"  Projected _calculate_atr() calls: {int(atr_calls * ratio ** 2):,}")
    print(f"  Projected wall time: {wall_time * ratio ** 2:.0f}s = {wall_time * ratio ** 2 / 3600:.1f} hours")
    print()
    print("Phase 1B profile complete. Ready for Phase 2 (optimization) upon approval.")