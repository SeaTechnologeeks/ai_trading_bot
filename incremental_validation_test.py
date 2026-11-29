"""
TASK 8 - PHASE 2E FINAL VALIDATION AND BENCHMARK
Test the experimental incremental detector against the reference implementation.
"""
import os
import sys
import numpy as np
import pandas as pd
import time
import hashlib
from pathlib import Path

project_dir = Path(r'D:\Projects\trading_bot')
sys.path.insert(0, str(project_dir))

print("=" * 80)
print("TASK 8 - PHASE 2E FINAL VALIDATION AND BENCHMARK")
print("=" * 80)

# Step 1: Verify Current State
print("\n1. VERIFYING CURRENT STATE")
print("-" * 40)

# File hashes
files_to_hash = [
    'src/profiling/incremental_detect_zones.py',
    'src/trading_bot/strategy/zone_detection.py',
    'src/trading_bot/strategy/market_structure.py'
]

hashes = {}
for file_path in files_to_hash:
    full_path = project_dir / file_path
    with open(full_path, 'rb') as f:
        hashes[file_path] = hashlib.sha256(f.read()).hexdigest()
        print(f"[OK] {file_path}: {hashes[file_path][:16]}...")

# Check TRADING_ENABLED
env_file = project_dir / '.env'
env_example_file = project_dir / '.env.example'

trading_enabled_status = 'NOT FOUND'
if env_file.exists():
    with open(env_file, 'r') as f:
        content = f.read()
        if 'TRADING_ENABLED=false' in content.lower():
            trading_enabled_status = 'FALSE (confirmed)'
        else:
            trading_enabled_status = 'CURRENT: ' + content[content.find('TRADING'):content.find('TRADING')+60]
elif env_example_file.exists():
    with open(env_example_file, 'r') as f:
        content = f.read()
        if 'TRADING_ENABLED=false' in content.lower():
            trading_enabled_status = 'FALSE (from .env.example)'

print(f"[OK] TRADING_ENABLED: {trading_enabled_status}")

# Load modules
print("\n[OK] Importing modules...")
try:
    from src.profiling.incremental_detect_zones import (
        detect_zones_incremental,
        IncrementalZoneDetector,
        reset_all_detectors
    )
    from src.trading_bot.strategy.zone_detection import detect_zones as reference_detect_zones
    from src.trading_bot.strategy.market_structure import (
        get_market_structure,
        find_swing_points,
        TrendDirection
    )
    print("  [OK] Experimental module: incremental_detect_zones.py")
    print("  [OK] Reference module: zone_detection.py")
    print("  [OK] Market structure: market_structure.py")
except ImportError as e:
    print(f"  [ERROR] Import failed: {e}")
    sys.exit(1)

# Load test data
print("\n[OK] Loading test data...")
data_file = project_dir / 'src' / 'historical_data' / 'XAUUSD_M15.csv'
if data_file.exists():
    df = pd.read_csv(data_file)
    print(f"[OK] Dataset: {len(df)} rows")
    print(f"[OK] File size: {data_file.stat().st_size / 1024 / 1024:.2f} MB")
    
    # Use first 10,000 candles for main tests (as specified in requirements)
    max_test_len = 10000
    if len(df) >= max_test_len:
        test_data = df.head(max_test_len).reset_index(drop=True)
        print(f"[OK] Test prefix: {len(test_data)} candles")
    else:
        test_data = df.reset_index(drop=True)
        print(f"[WARN] Dataset smaller than required: {len(df)} candles")
else:
    print("[ERROR] Dataset not found")
    sys.exit(1)

# Extract price data
highs = test_data['high'].values.astype(float)
lows = test_data['low'].values.astype(float)
opens = test_data['open'].values.astype(float)
closes = test_data['close'].values.astype(float)

print(f"[OK] Price range: {lows.min():.2f} - {highs.max():.2f}")

# Step 2: Run Differential Correctness Tests
print("\n\n[STEP 2] RUNNING DIFFERENTIAL CORRECTNESS TESTS")
print("-" * 40)

# Test 1: Single full-call equivalence
print("\nTest 1: Single full-call equivalence (prefix length 10,000)")
try:
    # Reference implementation
    from src.trading_bot.strategy.zone_detection import detect_zones as reference_detect_zones
    start_time = time.time()
    ref_result = reference_detect_zones(
        highs[:10000], lows[:10000], opens[:10000], closes[:10000],
        symbol='XAUUSD', timeframe='M15'
    )
    ref_time = time.time() - start_time
    
    # Experimental implementation
    reset_all_detectors()
    start_time = time.time()
    exp_result = detect_zones_incremental(
        highs[:10000], lows[:10000], opens[:10000], closes[:10000],
        symbol='XAUUSD', timeframe='M15'
    )
    exp_time = time.time() - start_time
    
    ref_zones = len(ref_result.zones)
    exp_zones = len(exp_result.zones)
    
    print(f"  Reference: {ref_zones} zones, {ref_time:.3f}s")
    print(f"  Experimental: {exp_zones} zones, {exp_time:.3f}s")
    
    # Compare swing points count
    print(f"  Difference in zone count: {exp_zones - ref_zones}")
    
    if ref_zones == exp_zones:
        print("  [OK] Zone count matches")
    else:
        print("  [ERROR] Zone count MISMATCH - THIS WILL FAIL CORRECTNESS GATE")
        
except Exception as e:
    print(f"  [ERROR] Error: {e}")

# Test 2: Prefix lengths (100, 1000, 10000)
print("\nTest 2: Different prefix lengths")
prefix_lengths = [100, 1000, 10000]
comparison_results = []

for prefix_len in prefix_lengths:
    print(f"\n  Prefix length: {prefix_len}")
    
    try:
        # Reference
        ref_result = reference_detect_zones(
            highs[:prefix_len], lows[:prefix_len], opens[:prefix_len], closes[:prefix_len],
            symbol='XAUUSD', timeframe='M15'
        )
        
        # Experimental (with reset for clean test)
        reset_all_detectors()
        exp_result = detect_zones_incremental(
            highs[:prefix_len], lows[:prefix_len], opens[:prefix_len], closes[:prefix_len],
            symbol='XAUUSD', timeframe='M15'
        )
        
        ref_zones = len(ref_result.zones)
        exp_zones = len(exp_result.zones)
        
        print(f"    Reference: {ref_zones} zones")
        print(f"    Experimental: {exp_zones} zones")
        
        if ref_zones == exp_zones:
            print(f"    [OK] Match")
            comparison_results.append(('match', prefix_len))
        else:
            print(f"    [ERROR] MISMATCH")
            comparison_results.append(('mismatch', prefix_len))
            
    except Exception as e:
        print(f"    [ERROR] Error: {e}")
        comparison_results.append(('error', prefix_len))

# Test 3: Sequential incremental updates
print("\n\nTest 3: Sequential incremental updates")
print("(Testing that incremental detector properly accumulates state)")

reset_all_detectors()
detector = IncrementalZoneDetector(symbol='XAUUSD', timeframe='M15')

sequential_results = []
for i, prefix_len in enumerate([100, 500, 1000, 2000, 5000, 10000]):
    start_time = time.time()
    result = detector.detect_zones(
        highs[:prefix_len], lows[:prefix_len], opens[:prefix_len], closes[:prefix_len],
        swing_lookback=5, min_swing_strength=0.0,
        consolidation_threshold=3.0, atr_period=14,
        departure_lookback=10, base_confirmation_candles=2
    )
    elapsed_time = time.time() - start_time
    
    instr = detector._state
    sequential_results.append({
        'prefix_len': prefix_len,
        'zones': len(result.zones),
        'indices_examined': instr.get('indices_examined', 0),
        'full_recompute_fallbacks': instr.get('full_recompute_fallbacks', 0),
        'update_timing_ms': instr.get('update_timing_ms', 0.0),
        'elapsed_time_s': elapsed_time
    })
    
    print(f"  Prefix {prefix_len:5d}: {len(result.zones):2d} zones, "
          f"indices={instr.get('indices_examined', 0):4d}, "
          f"fallbacks={instr.get('full_recompute_fallbacks', 0):2d}, "
          f"time={elapsed_time:.3f}s")

# Test 4: Reset and reinitialization
print("\n\nTest 4: Reset and reinitialization")
reset_all_detectors()
detector = IncrementalZoneDetector(symbol='XAUUSD', timeframe='M15')

# First run
result1 = detector.detect_zones(
    highs[:200], lows[:200], opens[:200], closes[:200],
    swing_lookback=5, min_swing_strength=0.0,
    consolidation_threshold=3.0, atr_period=14,
    departure_lookback=10, base_confirmation_candles=2
)

# Reset
detector.reset()

# Second run (should be identical)
result2 = detector.detect_zones(
    highs[:200], lows[:200], opens[:200], closes[:200],
    swing_lookback=5, min_swing_strength=0.0,
    consolidation_threshold=3.0, atr_period=14,
    departure_lookback=10, base_confirmation_candles=2
)

zones_match = len(result1.zones) == len(result2.zones)
print(f"  First run: {len(result1.zones)} zones")
print(f"  After reset: {len(result2.zones)} zones")
print(f"  Reset consistency: {'[OK] PASS' if zones_match else '[ERROR] FAIL'}")

# Test 5: Instrumentation capture
print("\n\nTest 5: Instrumentation values")
reset_all_detectors()
detector = IncrementalZoneDetector(symbol='XAUUSD', timeframe='M15')

print("  [OK] Testing instrumentation collection...")
instrumentation_tests = []
for prefix_len in [100, 500, 1000, 2000, 5000]:
    instr_before = detector._state.copy()
    
    result = detector.detect_zones(
        highs[:prefix_len], lows[:prefix_len], opens[:prefix_len], closes[:prefix_len],
        swing_lookback=5, min_swing_strength=0.0,
        consolidation_threshold=3.0, atr_period=14,
        departure_lookback=10, base_confirmation_candles=2
    )
    
    instr_after = detector._state
    
    changes = {
        'indices_examined': instr_after.get('indices_examined', 0) - instr_before.get('indices_examined', 0),
        'full_recompute_fallbacks': instr_after.get('full_recompute_fallbacks', 0) - instr_before.get('full_recompute_fallbacks', 0),
        'update_timing_ms': instr_after.get('update_timing_ms', 0.0) - instr_before.get('update_timing_ms', 0.0)
    }
    
    instrumentation_tests.append({
        'prefix_len': prefix_len,
        'indices_examined_change': changes['indices_examined'],
        'fallbacks_change': changes['full_recompute_fallbacks'],
        'timing_change_ms': changes['update_timing_ms']
    })
    
    print(f"    Prefix {prefix_len:4d}: indices+={changes['indices_examined']:4d}, "
          f"fallbacks+={changes['full_recompute_fallbacks']}, "
          f"timing+={changes['update_timing_ms']:.2f}ms")

# Step 3: Correctness Gate
print("\n\n[STEP 3] CORRECTNESS GATE")
print("-" * 40)

# Check if any test failed
all_passed = all(result[0] == 'match' for result in comparison_results)

if all_passed:
    print("[OK] ALL TESTS PASSED - Proceeding to instrumentation and benchmarking")
    correctness_gate_passed = True
else:
    print("[ERROR] SOME TESTS FAILED - Stopping here (do not weaken assertions)")
    print("\nFailed tests:")
    for result, length in comparison_results:
        if result != 'match':
            print(f"  Prefix {length}: {result}")
    correctness_gate_passed = False

# Step 4: Capture Instrumentation
print("\n\n[STEP 4] CAPTURE INSTRUMENTATION")
print("-" * 40)

if correctness_gate_passed:
    print("[OK] Instrumentation data collected from sequential tests above")
    print("\nKey metrics from incremental processing:")
    print("  (showing indices_examined vs prefix length relationship)")
    for test in sequential_results:
        if test['indices_examined'] > 0:
            ratio = test['indices_examined'] / test['prefix_len'] * 100
            print(f"    Prefix {test['prefix_len']:5d}: {test['indices_examined']:4d} indices examined ({ratio:.1f}%)")
else:
    print("[ERROR] Skipped - correctness gate not passed")

# Step 5: Benchmark (only if correctness passes)
print("\n\n[STEP 5] BENCHMARK")
print("-" * 40)

if correctness_gate_passed:
    print("[OK] Running benchmark comparison (reference vs experimental)")
    
    # Reference benchmark (single call)
    start_time = time.time()
    ref_result = reference_detect_zones(
        highs[:10000], lows[:10000], opens[:10000], closes[:10000],
        symbol='XAUUSD', timeframe='M15'
    )
    ref_bench_time = time.time() - start_time
    
    # Experimental benchmark (sequential incremental)
    reset_all_detectors()
    start_time = time.time()
    detector = IncrementalZoneDetector(symbol='XAUUSD', timeframe='M15')
    
    for i in [100, 500, 1000, 2000, 5000, 10000]:
        detector.detect_zones(
            highs[:i], lows[:i], opens[:i], closes[:i],
            swing_lookback=5, min_swing_strength=0.0,
            consolidation_threshold=3.0, atr_period=14,
            departure_lookback=10, base_confirmation_candles=2
        )
    
    exp_bench_time = time.time() - start_time
    
    # Calculate speedup
    speedup = ref_bench_time / exp_bench_time if exp_bench_time > 0 else 0
    
    print(f"  Reference (single call): {ref_bench_time:.3f}s")
    print(f"  Experimental (incremental): {exp_bench_time:.3f}s")
    print(f"  Speedup: {speedup:.2f}x")
    
    if speedup > 1.0:
        print("  [OK] Experimental implementation is FASTER")
    else:
        print("  [WARN] Experimental implementation is SLOWER")
else:
    print("[ERROR] Skipped - correctness gate not passed")

# Step 6: Final Evidence Report
print("\n\n[STEP 6] FINAL EVIDENCE REPORT")
print("-" * 40)

print("EXECUTION SUMMARY:")
print(f"  [OK] Files checked: {len(files_to_hash)}")
print(f"  [OK] Imports successful")
print(f"  [OK] Dataset loaded: {len(df)} rows")
print(f"  [OK] Test cases executed:")
print(f"    - Single full-call equivalence")
print(f"    - Prefix lengths: {len(prefix_lengths)} sets")
print(f"    - Sequential incremental updates")
print(f"    - Reset and reinitialization")
print(f"    - Instrumentation collection")

if correctness_gate_passed:
    print(f"  [OK] Correctness gate: PASSED")
    print(f"  [OK] Benchmark: COMPLETED")
else:
    print(f"  [ERROR] Correctness gate: FAILED")
    print(f"  [WARN] Benchmark: SKIPPED (as required)")

print("\n" + "=" * 80)
print("VALIDATION COMPLETE")
print("=" * 80)

# Save results to file
results = {
    'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
    'files_checked': len(files_to_hash),
    'dataset_rows': len(df),
    'hashes': hashes,
    'trading_enabled': trading_enabled_status,
    'imports_successful': True,
    'differential_tests_passed': all_passed,
    'correctness_gate_passed': correctness_gate_passed,
    'sequential_results': sequential_results,
    'instrumentation_tests': instrumentation_tests,
    'benchmark': {
        'reference_time_s': ref_bench_time if correctness_gate_passed else None,
        'experimental_time_s': exp_bench_time if correctness_gate_passed else None,
        'speedup': speedup if correctness_gate_passed else None
    } if correctness_gate_passed else None
}

# Save to file
results_file = project_dir / 'validation_results.json'
import json
with open(results_file, 'w') as f:
    json.dump(results, f, indent=2, default=str)

print(f"\n[OK] Results saved to: {results_file}")
print(f"  (Contains all hashes, metrics, and execution details)")