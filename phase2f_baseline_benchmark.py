#!/usr/bin/env python3
"""
Phase 2F Controlled Swing-Point Optimization Baseline Benchmark
Establishes reproducible baseline before optimization implementation
"""
import sys
import hashlib
import time
import numpy as np

sys.path.insert(0, r'D:\Projects\trading_bot')

print("=" * 80)
print("PHASE 2F -- BASELINE BENCHMARK (Pre-Optimization)")
print("=" * 80)

# === 1. Verify Reference File Hashes ===
print("\n1. REFERENCE FILE HASH VERIFICATION")
print("-" * 40)

def get_file_hash(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

hash_ref_zd = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\zone_detection.py')
hash_ref_ms = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\market_structure.py')
hash_exp_inc = get_file_hash(r'D:\Projects\trading_bot\src\profiling\incremental_detect_zones.py')

expected_zd = "9640cff65872bfaafcbecb4af342be2be4b51a9682df1989d4abb898de952779"
expected_ms = "6e153c9942d5b2faf7fcda06eb16cdc07e5afa237de41982a789018acbf5ce65"
expected_inc = "38aea9eeed2ad7069e12b04158566ca91b66d6a15340a4db5d856281a1c0ea7f"

print(f"   zone_detection.py:   {hash_ref_zd} [{'PASS' if hash_ref_zd == expected_zd else 'FAIL'}]")
print(f"   market_structure.py: {hash_ref_ms} [{'PASS' if hash_ref_ms == expected_ms else 'FAIL'}]")
print(f"   incremental.py:      {hash_exp_inc} [{'PASS' if hash_exp_inc == expected_inc else 'FAIL'}]")

if hash_ref_zd != expected_zd or hash_ref_ms != expected_ms or hash_exp_inc != expected_inc:
    print("CRITICAL: Reference hash mismatch -- ABORTING")
    sys.exit(1)

print("   All reference hashes VERIFIED")

# === 2. Load Data ===
print("\n2. LOADING DATA")
print("-" * 40)
try:
    from src.trading_bot.backtester.historical_data import HistoricalDataLoader
    loader = HistoricalDataLoader(data_dir=r'D:\Projects\trading_bot\src\historical_data')
    data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
    
    # Extract OHLC arrays from candles
    highs = np.array([c.high for c in data.candles], dtype=float)
    lows = np.array([c.low for c in data.candles], dtype=float)
    opens = np.array([c.open for c in data.candles], dtype=float)
    closes = np.array([c.close for c in data.candles], dtype=float)
    
    n_candles = len(highs)
    print(f"   Data loaded: {n_candles} candles (sufficient for all test prefixes)")
    
except Exception as e:
    print(f"Error loading data: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# === 3. Import Implementations ===
print("\n3. IMPORTING IMPLEMENTATIONS")
print("-" * 40)
try:
    from src.profiling.incremental_detect_zones import IncrementalZoneDetector, reset_all_detectors
    from src.trading_bot.strategy.zone_detection import detect_zones as ref_detect_zones
    print("   Implementations imported successfully")
except Exception as e:
    print(f"Error importing implementations: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# === 4. Test Parameters ===
params = {
    'swing_lookback': 5,
    'min_swing_strength': 0.0,
    'consolidation_threshold': 3.0,
    'atr_period': 14,
    'departure_lookback': 10,
    'base_confirmation_candles': 2
}

# === 5. Baseline Benchmark: Reference Implementation ===
print("\n4. BASELINE BENCHMARK: REFERENCE IMPLEMENTATION")
print("-" * 40)

reference_times = []
ref_candle_prefixes = [100, 500, 1000]

for prefix in ref_candle_prefixes:
    if prefix > n_candles:
        print(f"   Prefix {prefix} exceeds data size ({n_candles}) -- skipping")
        continue
    
    print(f"   Testing reference prefix {prefix}...")
    
    # Warm-up phase
    for i in range(3):
        _ = ref_detect_zones(
            highs[:prefix], lows[:prefix], opens[:prefix], closes[:prefix], **params
        )
    
    # Measurement phase: 30 repetitions
    times = []
    for i in range(30):
        start = time.perf_counter()
        _ = ref_detect_zones(
            highs[:prefix], lows[:prefix], opens[:prefix], closes[:prefix], **params
        )
        elapsed = (time.perf_counter() - start) * 1000  # ms
        times.append(elapsed)
    
    avg_time = np.mean(times)
    median_time = np.median(times)
    std_time = np.std(times)
    min_time = np.min(times)
    max_time = np.max(times)
    
    reference_times.append({
        'prefix': prefix,
        'avg_ms': avg_time,
        'median_ms': median_time,
        'std_ms': std_time,
        'min_ms': min_time,
        'max_ms': max_time
    })
    
    ref_results = ref_detect_zones(
        highs[:prefix], lows[:prefix], opens[:prefix], closes[:prefix], **params
    )
    ref_zones = len(ref_results.zones)
    
    print(f"   Prefix {prefix}: avg={avg_time:.3f}ms, median={median_time:.3f}ms")
    print(f"      std={std_time:.3f}ms, min={min_time:.3f}ms, max={max_time:.3f}ms")
    print(f"      zones={ref_zones}")

# === 6. Baseline Benchmark: Incremental Implementation ===
print("\n5. BASELINE BENCHMARK: INCREMENTAL IMPLEMENTATION")
print("-" * 40)

incremental_results = []

# Sequential growth: 100 -> 200 (100 updates)
print("   Testing sequential growth 100->200 (100 incremental updates)...")

# Warm-up
det_warmup = IncrementalZoneDetector()
for i in range(3):
    _ = det_warmup.detect_zones(
        highs[:100], lows[:100], opens[:100], closes[:100], **params
    )

# Measurement: 30 repetitions of 100->200 sequential updates
seq_times = []
seq_indices = []
seq_fallbacks = []

for run in range(30):
    det = IncrementalZoneDetector()
    
    # Warm-up iterations within each run
    for i in range(3):
        _ = det.detect_zones(
            highs[:100 + i], lows[:100 + i], opens[:100 + i], closes[:100 + i], **params
        )
    
    # 100 incremental updates (101->200)
    update_times = []
    total_indices = 0
    total_fallbacks = 0
    
    for p in range(101, 201):
        start = time.perf_counter()
        _ = det.detect_zones(
            highs[:p], lows[:p], opens[:p], closes[:p], **params
        )
        elapsed = (time.perf_counter() - start) * 1000
        update_times.append(elapsed)
        total_indices += det._state.get('indices_examined', 0)
        total_fallbacks += det._state.get('full_recompute_fallbacks', 0)
    
    avg_update = np.mean(update_times)
    seq_times.append(avg_update)
    seq_indices.append(total_indices)
    seq_fallbacks.append(total_fallbacks)

avg_seq_time = np.mean(seq_times)
median_seq_time = np.median(seq_times)
std_seq_time = np.std(seq_times)
min_seq_time = np.min(seq_times)
max_seq_time = np.max(seq_times)
avg_indices = np.mean(seq_indices)
avg_fallbacks = np.mean(seq_fallbacks)

incremental_results.append({
    'test': 'sequential_100to200',
    'avg_ms': avg_seq_time,
    'median_ms': median_seq_time,
    'std_ms': std_seq_time,
    'min_ms': min_seq_time,
    'max_ms': max_seq_time,
    'avg_indices_examined': avg_indices,
    'avg_fallbacks': avg_fallbacks
})

print(f"   Sequential 100->200: avg={avg_seq_time:.3f}ms per update")
print(f"      median={median_seq_time:.3f}ms, std={std_seq_time:.3f}ms")
print(f"      min={min_seq_time:.3f}ms, max={max_seq_time:.3f}ms")
print(f"      avg indices_examined: {avg_indices:.0f}, avg fallbacks: {avg_fallbacks:.0f}")

# Multi-candle growth: 500 -> 1000
print("\n   Testing multi-candle growth 500->1000...")

# Warm-up
det_warmup2 = IncrementalZoneDetector()
_ = det_warmup2.detect_zones(
    highs[:500], lows[:500], opens[:500], closes[:500], **params
)

# Measurement: 30 runs
multi_times = []
multi_indices = []
multi_fallbacks = []

for run in range(30):
    det = IncrementalZoneDetector()
    _ = det.detect_zones(
        highs[:500], lows[:500], opens[:500], closes[:500], **params
    )
    
    start = time.perf_counter()
    _ = det.detect_zones(
        highs[:1000], lows[:1000], opens[:1000], closes[:1000], **params
    )
    elapsed = (time.perf_counter() - start) * 1000
    
    multi_times.append(elapsed)
    multi_indices.append(det._state.get('indices_examined', 0))
    multi_fallbacks.append(det._state.get('full_recompute_fallbacks', 0))

avg_multi_time = np.mean(multi_times)
median_multi_time = np.median(multi_times)
std_multi_time = np.std(multi_times)
min_multi_time = np.min(multi_times)
max_multi_time = np.max(multi_times)
avg_multi_indices = np.mean(multi_indices)
avg_multi_fallbacks = np.mean(multi_fallbacks)

incremental_results.append({
    'test': 'multi_candle_500to1000',
    'avg_ms': avg_multi_time,
    'median_ms': median_multi_time,
    'std_ms': std_multi_time,
    'min_ms': min_multi_time,
    'max_ms': max_multi_time,
    'avg_indices_examined': avg_multi_indices,
    'avg_fallbacks': avg_multi_fallbacks
})

print(f"   Multi-candle 500->1000: {avg_multi_time:.3f}ms")
print(f"      median={median_multi_time:.3f}ms, std={std_multi_time:.3f}ms")
print(f"      min={min_multi_time:.3f}ms, max={max_multi_time:.3f}ms")
print(f"      avg indices_examined: {avg_multi_indices:.0f}, avg fallbacks: {avg_multi_fallbacks:.0f}")

# === 7. Baseline Summary ===
print("\n6. BASELINE SUMMARY")
print("-" * 40)

print("   REFERENCE IMPLEMENTATION:")
for rt in reference_times:
    print(f"   Prefix {rt['prefix']:5d}: avg={rt['avg_ms']:.3f}ms, median={rt['median_ms']:.3f}ms, "
          f"std={rt['std_ms']:.3f}ms, min={rt['min_ms']:.3f}ms, max={rt['max_ms']:.3f}ms")

print("\n   INCREMENTAL IMPLEMENTATION:")
for ir in incremental_results:
    print(f"   {ir['test']:25s}: avg={ir['avg_ms']:.3f}ms, median={ir['median_ms']:.3f}ms, "
          f"std={ir['std_ms']:.3f}ms, min={ir['min_ms']:.3f}ms, max={ir['max_ms']:.3f}ms")
    print(f"         indices_examined: {ir['avg_indices_examined']:.0f}, fallbacks: {ir['avg_fallbacks']:.0f}")

print("\n" + "=" * 80)
print("BASELINE BENCHMARK COMPLETE")
print("=" * 80)