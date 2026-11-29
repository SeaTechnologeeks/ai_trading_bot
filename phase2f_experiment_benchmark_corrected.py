#!/usr/bin/env python3
"""
Phase 2F Controlled Swing-Point Optimization Experiment Benchmark (CORRECTED)
Runs 30 measured repetitions after warm-up on equivalent workloads
- FALLBACK COUNTERS FIXED: Tracks delta (change in count), not cumulative value
"""
import sys
import hashlib
import time
import numpy as np
import csv
from datetime import datetime

sys.path.insert(0, r'D:\Projects\trading_bot')

# === OUTPUT FILE FOR RAW MEASUREMENTS ===
RAW_OUTPUT_FILE = r'D:\Projects\trading_bot\benchmark_raw_measurements.csv'

def write_raw_row(row_data):
    """Append a row to the raw measurements CSV file."""
    with open(RAW_OUTPUT_FILE, 'a', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(row_data)

# === 1. Verify Reference File Hashes ===
print("=" * 80)
print("PHASE 2F -- CORRECTED BENCHMARK (Post-Correctness)")
print("=" * 80)
print(f"Timestamp: {datetime.now().isoformat()}")

def get_file_hash(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

hash_ref_zd = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\zone_detection.py')
hash_ref_ms = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\market_structure.py')
hash_exp_inc = get_file_hash(r'D:\Projects\trading_bot\src\profiling\incremental_detect_zones.py')

expected_zd = "9640cff65872bfaafcbecb4af342be2be4b51a9682df1989d4abb898de952779"
expected_ms = "6e153c9942d5b2faf7fcda06eb16cdc07e5afa237de41982a789018acbf5ce65"
expected_inc = "38aea9eeed2ad7069e12b04158566ca91b66d6a15340a4db5d856281a1c0ea7f"

print(f"\n1. REFERENCE FILE HASH VERIFICATION")
print("-" * 40)
print(f"   zone_detection.py:   {hash_ref_zd} [{'PASS' if hash_ref_zd == expected_zd else 'FAIL'}]")
print(f"   market_structure.py: {hash_ref_ms} [{'PASS' if hash_ref_ms == expected_ms else 'FAIL'}]")
print(f"   incremental.py:      {hash_exp_inc} [{'PASS' if hash_exp_inc == expected_inc else 'FAIL'}]")

if hash_ref_zd != expected_zd or hash_ref_ms != expected_ms or hash_exp_inc != expected_inc:
    print("CRITICAL: Reference hash mismatch -- ABORTING")
    sys.exit(1)

print("   All reference hashes VERIFIED")

# === 2. Load Data ===
print(f"\n2. LOADING DATA")
print("-" * 40)
try:
    from src.trading_bot.backtester.historical_data import HistoricalDataLoader
    loader = HistoricalDataLoader(data_dir=r'D:\Projects\trading_bot\src\historical_data')
    data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
    
    highs = np.array([c.high for c in data.candles], dtype=float)
    lows = np.array([c.low for c in data.candles], dtype=float)
    opens = np.array([c.open for c in data.candles], dtype=float)
    closes = np.array([c.close for c in data.candles], dtype=float)
    
    n_candles = len(highs)
    print(f"   Data loaded: {n_candles} candles")
except Exception as e:
    print(f"Error loading data: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# === 3. Import Implementations ===
print(f"\n3. IMPORTING IMPLEMENTATIONS")
print("-" * 40)
try:
    from src.profiling.incremental_detect_zones import IncrementalZoneDetector, reset_all_detectors
    from src.trading_bot.strategy.zone_detection import detect_zones as ref_detect_zones
    print("   Implementations imported successfully")
except Exception as e:
    print(f"Error importing: {e}")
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

# === 5. CORRECTED BENCHMARK: Full Recompute Reference (Pre-Opt vs Post-Opt Comparison) ===
print(f"\n4. FULL RECOMPUTE REFERENCE BENCHMARK (Pre-Opt: Full Recompute at Each Prefix)")
print("-" * 40)

# Initialize CSV with headers
with open(RAW_OUTPUT_FILE, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow([
        'category', 'iteration', 'prefix', 'time_ms', 'zones_count', 
        'f_type', 'fallbacks_this_call', 'indices_examined_this_call',
        'init_fallbacks', 'total_fallbacks_after_call'
    ])

reference_results = []
ref_prefixes = [100, 500, 1000]  # Full recompute at each

for prefix in ref_prefixes:
    print(f"   Reference full recompute at prefix {prefix}...")
    
    # Warm-up
    for i in range(5):
        _ = ref_detect_zones(highs[:prefix], lows[:prefix], opens[:prefix], closes[:prefix], **params)
    
    # Measurement: 30 repetitions
    times = []
    zones_list = []
    for i in range(30):
        start = time.perf_counter()
        result = ref_detect_zones(highs[:prefix], lows[:prefix], opens[:prefix], closes[:prefix], **params)
        elapsed = (time.perf_counter() - start) * 1000
        times.append(elapsed)
        zones_list.append(len(result.zones))
        
        # Write raw row for full recompute (f_type='full_recompute')
        write_raw_row([
            'reference_full', i+1, prefix, elapsed, len(result.zones),
            'full_recompute', 1, 0,  # full_recompute always has 1 fallback, 0 incremental indices
            0, 1
        ])
    
    reference_results.append({
        'prefix': prefix,
        'avg_ms': np.mean(times),
        'median_ms': np.median(times),
        'std_ms': np.std(times),
        'min_ms': np.min(times),
        'max_ms': np.max(times),
        'zones': int(np.mean(zones_list)),
        'times': times.copy()
    })
    
    print(f"   Prefix {prefix}: avg={reference_results[-1]['avg_ms']:.3f}ms, "
          f"std={reference_results[-1]['std_ms']:.3f}ms, zones={reference_results[-1]['zones']}")

# === 6. CORRECTED: Incremental Implementation with Delta Fallbacks ===
print(f"\n5. INCREMENTAL BENCHMARK (Corrected Fallback Tracking)")
print("-" * 40)

# --- Sequential Workload: 100 -> 200 (100 incremental updates) ---
print("   Testing sequential growth 100->200 (100 updates, 30 runs)...")

seq_per_update_times = []
seq_total_times = []
seq_indices_delta = []
seq_fallbacks_delta = []

for run in range(30):
    det = IncrementalZoneDetector()
    prev_fallbacks = 0
    prev_indices = 0
    
    # Warm-up: 3 calls (prefixes 100, 101, 102)
    for i in range(3):
        _ = det.detect_zones(
            highs[:100+i], lows[:100+i], opens[:100+i], closes[:100+i], **params
        )
        prev_fallbacks = det._state.get('full_recompute_fallbacks', 0)
        prev_indices = det._state.get('indices_examined', 0)
    
    # Measurement: 100 updates (prefixes 101 to 200)
    run_times = []
    run_fallbacks = 0
    run_indices = 0
    
    for p in range(101, 201):
        start = time.perf_counter()
        _ = det.detect_zones(highs[:p], lows[:p], opens[:p], closes[:p], **params)
        elapsed = (time.perf_counter() - start) * 1000
        run_times.append(elapsed)
        
        # CORRECTED: Track delta, not cumulative
        current_fallbacks = det._state.get('full_recompute_fallbacks', 0)
        current_indices = det._state.get('indices_examined', 0)
        delta_fallbacks = current_fallbacks - prev_fallbacks
        delta_indices = current_indices - prev_indices
        
        run_fallbacks += delta_fallbacks
        run_indices += delta_indices
        
        # Write raw row for each sequential update
        write_raw_row([
            'sequential_update', run+1, p, elapsed, '', 
            'incremental', delta_fallbacks, max(0, delta_indices),
            prev_fallbacks, current_fallbacks
        ])
        
        prev_fallbacks = current_fallbacks
        prev_indices = current_indices
    
    seq_per_update_times.append(np.mean(run_times))
    seq_total_times.append(np.sum(run_times))
    seq_fallbacks_delta.append(run_fallbacks)
    seq_indices_delta.append(run_indices)

# --- Multi-candle jump: 500 -> 1000 ---
print("   Testing multi-candle jump 500->1000 (30 runs)...")

multi_times = []
multi_fallbacks = []
multi_indices = []

for run in range(30):
    det = IncrementalZoneDetector()
    prev_fallbacks = 0
    
    # Initialize at prefix 500
    _ = det.detect_zones(highs[:500], lows[:500], opens[:500], closes[:500], **params)
    prev_fallbacks = det._state.get('full_recompute_fallbacks', 0)
    
    # Jump to prefix 1000
    start = time.perf_counter()
    _ = det.detect_zones(highs[:1000], lows[:1000], opens[:1000], closes[:1000], **params)
    elapsed = (time.perf_counter() - start) * 1000
    
    current_fallbacks = det._state.get('full_recompute_fallbacks', 0)
    current_indices = det._state.get('indices_examined', 0)
    delta_fallbacks = current_fallbacks - prev_fallbacks
    delta_indices = current_indices - prev_fallbacks
    
    multi_times.append(elapsed)
    multi_fallbacks.append(delta_fallbacks)
    multi_indices.append(delta_indices)
    
    # Write raw row for multi-candle jump
    write_raw_row([
        'multi_candle', run+1, '500->1000', elapsed, '',
        'incremental_jump', delta_fallbacks, delta_indices,
        prev_fallbacks, current_fallbacks
    ])

# === 7. Summary ===
print(f"\n6. BENCHMARK SUMMARY")
print("-" * 40)

print("   REFERENCE (Full Recompute at Each Prefix):")
for rr in reference_results:
    print(f"   Prefix {rr['prefix']:5d}: avg={rr['avg_ms']:.3f}ms, "
          f"median={rr['median_ms']:.3f}ms, std={rr['std_ms']:.3f}ms, "
          f"min={rr['min_ms']:.3f}ms, max={rr['max_ms']:.3f}ms")

print("\n   INCREMENTAL (CORRECTED FALLBACK COUNTERS):")

# Sequential summary
avg_seq_update = np.mean(seq_per_update_times)
total_seq_time = np.mean(seq_total_times)
avg_seq_fallbacks = np.mean(seq_fallbacks_delta)
avg_seq_indices = np.mean(seq_indices_delta)

print(f"   Sequential 100->200: avg={avg_seq_update:.3f}ms/update, "
      f"total={total_seq_time:.3f}ms, fallbacks={avg_seq_fallbacks:.2f}/run, indices={avg_seq_indices:.0f}")

# Multi-candle summary
avg_multi = np.mean(multi_times)
avg_multi_fallbacks = np.mean(multi_fallbacks)
avg_multi_indices = np.mean(multi_indices)

print(f"   Multi-candle 500->1000: {avg_multi:.3f}ms, fallbacks={avg_multi_fallbacks:.2f}, indices={avg_multi_indices:.0f}")

# === 8. FAIR PERFORMANCE COMPARISON ===
print(f"\n7. FAIR PERFORMANCE COMPARISON")
print("-" * 40)

# Compare sequential: Reference would need 100 full recomputes
# But reference is measured at prefixes 100, 500, 1000
# Fair comparison: compare equal work

# Option 1: Reference full recompute at prefix 200 vs Incremental sequential 100->200
# Reference prefix 200 not directly measured; interpolate between 100 and 500
ref_100 = reference_results[0]['avg_ms']  # 100
ref_500 = reference_results[1]['avg_ms']  # 500

# Estimate reference at prefix 200: linear interpolation (rough approximation)
ref_200_est = ref_100 + (ref_500 - ref_100) * (200 - 100) / (500 - 100)

# For fair comparison: total time for a work unit
# Reference equivalent: 1 full recompute at prefix 200 estimated
# Incremental: 100 updates = total_seq_time

print(f"   Reference estimated at prefix 200: {ref_200_est:.3f}ms")
print(f"   Incremental sequential 100 updates: {total_seq_time:.3f}ms")

# Compare: How much faster is incremental for 100 sequential updates?
# vs 100 full recomputes (but we only have 1 ref measurement at 200)
# Better comparison: per-update incremental vs reference per-prefix
speedup_per_update = ref_200_est / avg_seq_update if avg_seq_update > 0 else 0

print(f"   Estimated speedup (ref prefix 200 / incremental per-update): {speedup_per_update:.2f}x")

# Multi-candle comparison
ref_500_to_1000_diff = ref_500 - (ref_100 + ref_500 + reference_results[2]['avg_ms'])/3  # rough
# Better: compare direct measurements
# Reference 500: 9.463ms, 1000: 19.827ms
ref_500_val = reference_results[1]['avg_ms']
ref_1000_val = reference_results[2]['avg_ms']
ref_jump_est = ref_1000_val - ref_500_val  # cost of going from 500 to 1000 via reference

speedup_multi = ref_jump_est / avg_multi if avg_multi > 0 else 0
print(f"   Reference 500->1000 cost (estimates): ref_1000 - ref_500 = {ref_1000_val - ref_500_val:.3f}ms")
print(f"   Incremental 500->1000: {avg_multi:.3f}ms")
print(f"   Estimated speedup: {speedup_multi:.2f}x")

# === 9. Fallback Counter Verification ===
print(f"\n8. FALLBACK COUNTER ANALYSIS (CORRECTED)")
print("-" * 40)

print("   Sequential 100->200 (per run):")
print(f"   Expected fallbacks: ~2 (1 init at prefix 100, 1 data-shrink at p=101)")
print(f"   Measured avg: {avg_seq_fallbacks:.2f}")
print(f"   RESULT: {'MATCH' if abs(avg_seq_fallbacks - 2.0) < 0.5 else 'DEVIATION'}")

print(f"\n   Multi-candle 500->1000:")
print(f"   Expected fallbacks: 1 (init at prefix 500)")
print(f"   Measured avg: {avg_multi_fallbacks:.2f}")
print(f"   RESULT: {'MATCH' if abs(avg_multi_fallbacks - 1.0) < 0.5 else 'MISMATCH'}")

# === 10. Final Summary ===
print("\n" + "=" * 80)
print("BENCHMARK COMPLETE (CORRECTED)")
print("=" * 80)
print(f"Raw measurements saved to: {RAW_OUTPUT_FILE}")
print(f"Exit code: 0")
print("=" * 80)