#!/usr/bin/env python3
"""
Phase 2F Controlled Swing-Point Optimization Experiment Benchmark
Runs 30 measured repetitions after warm-up on equivalent workloads
"""
import sys
import hashlib
import time
import numpy as np

sys.path.insert(0, r'D:\Projects\trading_bot')

print("=" * 80)
print("PHASE 2F — EXPERIMENT BENCHMARK (Post-Correctness)")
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

# === 5. Experiment Benchmark: Reference Implementation ===
print("\n6. EXPERIMENT BENCHMARK: REFERENCE IMPLEMENTATION")
print("-" * 40)

reference_results = []
ref_candle_prefixes = [100, 500, 1000]

for prefix in ref_candle_prefixes:
    if prefix > n_candles:
        print(f"   Prefix {prefix} exceeds data size ({n_candles}) -- skipping")
        continue
    
    print(f"   Testing reference prefix {prefix}...")
    
    # Warm-up phase: 5 iterations
    for i in range(5):
        _ = ref_detect_zones(
            highs[:prefix], lows[:prefix], opens[:prefix], closes[:prefix], **params
        )
    
    # Measurement phase: 30 repetitions
    times = []
    zones_list = []
    for i in range(30):
        start = time.perf_counter()
        result = ref_detect_zones(
            highs[:prefix], lows[:prefix], opens[:prefix], closes[:prefix], **params
        )
        elapsed = (time.perf_counter() - start) * 1000  # ms
        times.append(elapsed)
        zones_list.append(len(result.zones))
    
    avg_time = np.mean(times)
    median_time = np.median(times)
    std_time = np.std(times)
    min_time = np.min(times)
    max_time = np.max(times)
    avg_zones = np.mean(zones_list)
    
    reference_results.append({
        'prefix': prefix,
        'avg_ms': avg_time,
        'median_ms': median_time,
        'std_ms': std_time,
        'min_ms': min_time,
        'max_ms': max_time,
        'avg_zones': avg_zones,
        'times': times.copy()  # Save raw measurements
    })
    
    print(f"   Prefix {prefix}: avg={avg_time:.3f}ms, median={median_time:.3f}ms")
    print(f"      std={std_time:.3f}ms, min={min_time:.3f}ms, max={max_time:.3f}ms")
    print(f"      zones={int(avg_zones)}")

# === 6. Experiment Benchmark: Incremental Implementation ===
print("\n7. EXPERIMENT BENCHMARK: INCREMENTAL IMPLEMENTATION")
print("-" * 40)

experiment_results = []

# Sequential growth: 100 -> 200 (100 updates)
print("   Testing sequential growth 100->200 (100 incremental updates)...")

# Warm-up: 5 iterations of the full sequence
det_warmup = IncrementalZoneDetector()
for i in range(5):
    # Warm up with smaller sequence
    _ = det_warmup.detect_zones(
        highs[:100], lows[:100], opens[:100], closes[:100], **params
    )
    for p in range(101, 106):  # Just a few updates for warm-up
        _ = det_warmup.detect_zones(
            highs[:p], lows[:p], opens[:p], closes[:p], **params
        )

# Measurement: 30 repetitions of 100->200 sequential updates
seq_times_per_update = []  # Average time per update across runs
seq_total_times = []       # Total time for 100 updates
seq_indices_per_run = []   # indices_examined per full run
seq_fallbacks_per_run = [] # full_recompute_fallbacks per full run

for run in range(30):
    det = IncrementalZoneDetector()
    
    # Warm-up iterations within each run (3 updates)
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
    seq_times_per_update.append(avg_update)
    seq_total_times.append(np.sum(update_times))
    seq_indices_per_run.append(total_indices)
    seq_fallbacks_per_run.append(total_fallbacks)

avg_seq_time_per_update = np.mean(seq_times_per_update)
median_seq_time_per_update = np.median(seq_times_per_update)
std_seq_time_per_update = np.std(seq_times_per_update)
min_seq_time_per_update = np.min(seq_times_per_update)
max_seq_time_per_update = np.max(seq_times_per_update)
avg_total_time = np.mean(seq_total_times)
avg_indices_per_run = np.mean(seq_indices_per_run)
avg_fallbacks_per_run = np.mean(seq_fallbacks_per_run)

experiment_results.append({
    'test': 'sequential_100to200',
    'avg_ms_per_update': avg_seq_time_per_update,
    'median_ms_per_update': median_seq_time_per_update,
    'std_ms_per_update': std_seq_time_per_update,
    'min_ms_per_update': min_seq_time_per_update,
    'max_ms_per_update': max_seq_time_per_update,
    'avg_total_ms': avg_total_time,
    'avg_indices_examined': avg_indices_per_run,
    'avg_fallbacks': avg_fallbacks_per_run,
    'raw_times_per_update': seq_times_per_update.copy(),
    'raw_total_times': seq_total_times.copy()
})

print(f"   Sequential 100->200: avg={avg_seq_time_per_update:.3f}ms per update")
print(f"      median={median_seq_time_per_update:.3f}ms, std={std_seq_time_per_update:.3f}ms")
print(f"      min={min_seq_time_per_update:.3f}ms, max={max_seq_time_per_update:.3f}ms")
print(f"      avg total time (100 updates): {avg_total_time:.3f}ms")
print(f"      avg indices_examined: {avg_indices_per_run:.0f}, avg fallbacks: {avg_fallbacks_per_run:.0f}")

# Multi-candle growth: 500 -> 1000
print("\n   Testing multi-candle growth 500->1000...")

# Warm-up: 5 iterations
det_warmup2 = IncrementalZoneDetector()
for i in range(5):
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

experiment_results.append({
    'test': 'multi_candle_500to1000',
    'avg_ms': avg_multi_time,
    'median_ms': median_multi_time,
    'std_ms': std_multi_time,
    'min_ms': min_multi_time,
    'max_ms': max_multi_time,
    'avg_indices_examined': avg_multi_indices,
    'avg_fallbacks': avg_multi_fallbacks,
    'raw_times': multi_times.copy()
})

print(f"   Multi-candle 500->1000: {avg_multi_time:.3f}ms")
print(f"      median={median_multi_time:.3f}ms, std={std_multi_time:.3f}ms")
print(f"      min={min_multi_time:.3f}ms, max={max_multi_time:.3f}ms")
print(f"      avg indices_examined: {avg_multi_indices:.0f}, avg fallbacks: {avg_multi_fallbacks:.0f}")

# === 8. Summary Report ===
print("\n8. EXPERIMENT SUMMARY")
print("-" * 40)

print("   REFERENCE IMPLEMENTATION:")
for rr in reference_results:
    print(f"   Prefix {rr['prefix']:5d}: avg={rr['avg_ms']:.3f}ms, median={rr['median_ms']:.3f}ms, "
          f"std={rr['std_ms']:.3f}ms, min={rr['min_ms']:.3f}ms, max={rr['max_ms']:.3f}ms, zones={int(rr['avg_zones'])}")

print("\n   INCREMENTAL IMPLEMENTATION:")
for er in experiment_results:
    if er['test'] == 'sequential_100to200':
        print(f"   {er['test']:25s}: avg={er['avg_ms_per_update']:.3f}ms/update, "
              f"median={er['median_ms_per_update']:.3f}ms/update, "
              f"std={er['std_ms_per_update']:.3f}ms/update, "
              f"min={er['min_ms_per_update']:.3f}ms/update, max={er['max_ms_per_update']:.3f}ms/update")
        print(f"         total time (100 updates): {er['avg_total_ms']:.3f}ms")
        print(f"         indices_examined: {er['avg_indices_examined']:.0f}, fallbacks: {er['avg_fallbacks']:.0f}")
    else:
        print(f"   {er['test']:25s}: avg={er['avg_ms']:.3f}ms, median={er['median_ms']:.3f}ms, "
              f"std={er['std_ms']:.3f}ms, min={er['min_ms']:.3f}ms, max={er['max_ms']:.3f}ms")
        print(f"         indices_examined: {er['avg_indices_examined']:.0f}, fallbacks: {er['avg_fallbacks']:.0f}")

# === 9. Performance Comparison ===
print("\n9. PERFORMANCE COMPARISON")
print("-" * 40)

# Compare sequential per-update time with reference equivalent
# Reference: average time for prefixes 100,500,1000,10000 / 4
ref_avg_time = np.mean([rr['avg_ms'] for rr in reference_results])
exp_avg_seq_time = experiment_results[0]['avg_ms_per_update']  # sequential test

speedup_per_update = ref_avg_time / exp_avg_seq_time if exp_avg_seq_time > 0 else 0

print(f"   Reference average prefix time: {ref_avg_time:.3f}ms")
print(f"   Experimental avg per update:   {exp_avg_seq_time:.3f}ms")
print(f"   Speedup (per update):          {speedup_per_update:.2f}×")

# Compare multi-candle time
ref_500_to_1000_approx = reference_results[2]['avg_ms'] - reference_results[1]['avg_ms']  # 1000 - 500
exp_multi_time = experiment_results[1]['avg_ms']

if exp_multi_time > 0:
    speedup_multi = ref_500_to_1000_approx / exp_multi_time
    print(f"   Reference 500→1000 approx:   {ref_500_to_1000_approx:.3f}ms")
    print(f"   Experimental 500→1000:       {exp_multi_time:.3f}ms")
    print(f"   Speedup (500→1000):          {speedup_multi:.2f}×")

# === 10. Save Raw Data for Report ===
print("\n10. PREPARING EXPERIMENT REPORT DATA")
print("-" * 40)

# Collect all raw data for the final report
experiment_data = {
    'reference_results': reference_results,
    'experiment_results': experiment_results,
    'speedup_per_update': speedup_per_update,
    'timestamp': time.time()
}

print("   Raw timing data collected for report generation")
print("   Ready to generate PHASE_2F_EXPERIMENT_REPORT.md")

print("\n" + "=" * 80)
print("EXPERIMENT BENCHMARK COMPLETE")
print("=" * 80)