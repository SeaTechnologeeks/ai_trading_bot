#!/usr/bin/env python3
"""
Phase 2E Benchmark - Run after all correctness tests pass
"""
import sys
import time
import numpy as np

sys.path.insert(0, r'D:\Projects\trading_bot')

print("=" * 80)
print("PHASE 2E BENCHMARK")
print("=" * 80)

# Load data
from src.trading_bot.backtester.historical_data import HistoricalDataLoader
loader = HistoricalDataLoader(data_dir=r'D:\Projects\trading_bot\src\historical_data')
data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')

highs = np.array([c.high for c in data.candles], dtype=float)
lows = np.array([c.low for c in data.candles], dtype=float)
opens = np.array([c.open for c in data.candles], dtype=float)
closes = np.array([c.close for c in data.candles], dtype=float)

print(f"Data: {len(highs)} candles")

# Import implementations
from src.profiling.incremental_detect_zones import IncrementalZoneDetector, reset_all_detectors
from src.trading_bot.strategy.zone_detection import detect_zones as ref_detect_zones

params = {
    'swing_lookback': 5,
    'min_swing_strength': 0.0,
    'consolidation_threshold': 3.0,
    'atr_period': 14,
    'departure_lookback': 10,
    'base_confirmation_candles': 2
}

# Benchmark reference: full computation at each prefix
print("\n1. REFERENCE BENCHMARK (full recompute at each prefix)")
print("-" * 40)
ref_times = []
for prefix in [100, 500, 1000, 10000]:
    start = time.perf_counter()
    _ = ref_detect_zones(
        highs[:prefix], lows[:prefix], opens[:prefix], closes[:prefix], **params
    )
    elapsed = (time.perf_counter() - start) * 1000
    ref_times.append(elapsed)
    print(f"   Prefix {prefix}: {elapsed:.3f}ms")

total_ref = sum(ref_times)
print(f"   Total reference time: {total_ref:.3f}ms")
print(f"   Avg per prefix: {total_ref/len(ref_times):.3f}ms")

# Benchmark incremental: initialization + sequential updates
print("\n2. INCREMENTAL BENCHMARK")
print("-" * 40)

# Initialize at 100
print("   Initialization at prefix 100:")
init_times = []
for _ in range(10):
    det = IncrementalZoneDetector()
    start = time.perf_counter()
    _ = det.detect_zones(
        highs[:100], lows[:100], opens[:100], closes[:100], **params
    )
    elapsed = (time.perf_counter() - start) * 1000
    init_times.append(elapsed)

avg_init = sum(init_times) / len(init_times)
print(f"   Avg init time (10 runs): {avg_init:.3f}ms")
print(f"   indices_examined: {det._state.get('indices_examined', 0)}")
print(f"   full_recompute_fallbacks: {det._state.get('full_recompute_fallbacks', 0)}")

# Sequential updates 101..200
print("\n   Sequential updates 101..200 (100 increments):")
det_seq = IncrementalZoneDetector()
_ = det_seq.detect_zones(highs[:100], lows[:100], opens[:100], closes[:100], **params)

update_times = []
for p in range(101, 201):
    start = time.perf_counter()
    _ = det_seq.detect_zones(
        highs[:p], lows[:p], opens[:p], closes[:p], **params
    )
    elapsed = (time.perf_counter() - start) * 1000
    update_times.append(elapsed)

avg_update = sum(update_times) / len(update_times)
total_update = sum(update_times)
print(f"   Total 100 updates: {total_update:.3f}ms")
print(f"   Avg per update: {avg_update:.3f}ms")
print(f"   Min: {min(update_times):.3f}ms, Max: {max(update_times):.3f}ms")
print(f"   indices_examined: {det_seq._state.get('indices_examined', 0)}")
print(f"   full_recompute_fallbacks: {det_seq._state.get('full_recompute_fallbacks', 0)}")

# Multi-candle growth 500 -> 1000
print("\n   Multi-candle growth 500 -> 1000:")
det_multi = IncrementalZoneDetector()
_ = det_multi.detect_zones(highs[:500], lows[:500], opens[:500], closes[:500], **params)

start = time.perf_counter()
_ = det_multi.detect_zones(
    highs[:1000], lows[:1000], opens[:1000], closes[:1000], **params
)
multi_time = (time.perf_counter() - start) * 1000
print(f"   Time for 500->1000 growth: {multi_time:.3f}ms")
print(f"   indices_examined: {det_multi._state.get('indices_examined', 0)}")
print(f"   full_recompute_fallbacks: {det_multi._state.get('full_recompute_fallbacks', 0)}")

# Full sequence: 100 -> 500 -> 1000 -> 10000
print("\n   Full sequence 100 -> 500 -> 1000 -> 10000:")
det_full = IncrementalZoneDetector()
_ = det_full.detect_zones(highs[:100], lows[:100], opens[:100], closes[:100], **params)

full_update_times = []
for p in [500, 1000, 10000]:
    start = time.perf_counter()
    _ = det_full.detect_zones(
        highs[:p], lows[:p], opens[:p], closes[:p], **params
    )
    elapsed = (time.perf_counter() - start) * 1000
    full_update_times.append(elapsed)

print(f"   100->500: {full_update_times[0]:.3f}ms")
print(f"   500->1000: {full_update_times[1]:.3f}ms")
print(f"   1000->10000: {full_update_times[2]:.3f}ms")
print(f"   Total incremental updates: {sum(full_update_times):.3f}ms")
print(f"   Avg incremental update: {sum(full_update_times)/len(full_update_times):.3f}ms")
print(f"   indices_examined: {det_full._state.get('indices_examined', 0)}")
print(f"   full_recompute_fallbacks: {det_full._state.get('full_recompute_fallbacks', 0)}")

# Speedup calculation (comparable workload)
# Reference does full recompute at each of 4 prefixes = 4 full computations
# Incremental does 1 init + 3 updates
print("\n3. SPEEDUP COMPARISON")
print("-" * 40)
ref_full_workload = sum(ref_times)  # 4 full computations
inc_full_workload = avg_init + sum(full_update_times)  # 1 init + 3 updates
speedup = ref_full_workload / inc_full_workload if inc_full_workload > 0 else float('inf')
print(f"   Reference (4 full): {ref_full_workload:.3f}ms")
print(f"   Incremental (1 init + 3 updates): {inc_full_workload:.3f}ms")
print(f"   Speedup factor: {speedup:.2f}x")

print("\n" + "=" * 80)
print("BENCHMARK COMPLETE")
print("=" * 80)