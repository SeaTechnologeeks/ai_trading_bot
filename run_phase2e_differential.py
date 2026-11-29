#!/usr/bin/env python3
"""
Phase 2E Differential Validation - Standalone Test Script
Tests incremental_detect_zones.py vs reference zone_detection.py
"""
import sys
import hashlib
import time
import numpy as np

sys.path.insert(0, r'D:\Projects\trading_bot')

print("=" * 80)
print("PHASE 2E DIFFERENTIAL VALIDATION")
print("=" * 80)

# Step 1: Hash verification BEFORE testing
print("\n1. PRE-TEST HASH VERIFICATION")
print("-" * 40)

def get_file_hash(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

ref_zd_hash_before = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\zone_detection.py')
ref_ms_hash_before = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\market_structure.py')
exp_hash_before = get_file_hash(r'D:\Projects\trading_bot\src\profiling\incremental_detect_zones.py')

print(f"   Reference zone_detection.py: {ref_zd_hash_before}")
print(f"   Reference market_structure.py: {ref_ms_hash_before}")
print(f"   Experimental incremental_detect_zones.py: {exp_hash_before}")

EXPECTED_ZD = "9640cff65872bfaafcbecb4af342be2be4b51a9682df1989d4abb898de952779"
EXPECTED_MS = "6e153c9942d5b2faf7fcda06eb16cdc07e5afa237de41982a789018acbf5ce65"

if ref_zd_hash_before != EXPECTED_ZD:
    print("   FAIL: zone_detection.py hash mismatch!")
    print(f"   Expected: {EXPECTED_ZD}")
    print(f"   Got: {ref_zd_hash_before}")
    sys.exit(1)

if ref_ms_hash_before != EXPECTED_MS:
    print("   FAIL: market_structure.py hash mismatch!")
    print(f"   Expected: {EXPECTED_MS}")
    print(f"   Got: {ref_ms_hash_before}")
    sys.exit(1)

print("   Reference hashes VERIFIED - match expected values")

# Check TRADING_ENABLED
print("\n   Checking TRADING_ENABLED configuration:")
for env_file in [r'D:\Projects\trading_bot\.env', r'D:\Projects\trading_bot\.env.example']:
    try:
        with open(env_file, 'r') as f:
            content = f.read()
            for line in content.split('\n'):
                if 'TRADING_ENABLED' in line:
                    print(f"   {env_file}: {line.strip()}")
    except FileNotFoundError:
        print(f"   {env_file}: not found")

# Step 2: Load data
print("\n2. LOADING DATA")
print("-" * 40)
try:
    from src.trading_bot.backtester.historical_data import HistoricalDataLoader, InstrumentData
    loader = HistoricalDataLoader(data_dir=r'D:\Projects\trading_bot\src\historical_data')
    data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
    
    # Data is InstrumentData with .candles list
    # Extract OHLCV from candles
    n_candles = len(data.candles)
    print(f"   Data loaded: InstrumentData with {n_candles} candles")
    
    # Extract all OHLC arrays from candles
    highs = np.array([c.high for c in data.candles], dtype=float)
    lows = np.array([c.low for c in data.candles], dtype=float)
    opens = np.array([c.open for c in data.candles], dtype=float)
    closes = np.array([c.close for c in data.candles], dtype=float)
    
    n_candles = len(highs)
    print(f"   Extracted arrays: {n_candles} elements")
    print(f"   High range: {highs.min():.2f} to {highs.max():.2f}")
    
except Exception as e:
    print(f"   FAIL: Error loading data: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Step 3: Import implementations
print("\n3. IMPORTING IMPLEMENTATIONS")
print("-" * 40)
try:
    from src.profiling.incremental_detect_zones import (
        IncrementalZoneDetector, reset_all_detectors
    )
    from src.trading_bot.strategy.zone_detection import detect_zones as ref_detect_zones
    print("   Implementations imported successfully")
except Exception as e:
    print(f"   FAIL: Error importing implementations: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test parameters (standard)
params = {
    'swing_lookback': 5,
    'min_swing_strength': 0.0,
    'consolidation_threshold': 3.0,
    'atr_period': 14,
    'departure_lookback': 10,
    'base_confirmation_candles': 2
}

# Step 4: Differential correctness tests
print("\n4. DIFFERENTIAL CORRECTNESS TESTS")
print("-" * 40)

PREFIXES = [100, 500, 1000, 10000]
all_passed = True
test_results = []

for prefix in PREFIXES:
    if prefix > n_candles:
        print(f"\n   [SKIP] Prefix {prefix} exceeds data size ({n_candles})")
        test_results.append({
            'prefix': prefix, 'status': 'SKIPPED',
            'reason': f'Data size {n_candles} < prefix {prefix}'
        })
        continue
    
    print(f"\n   Testing prefix {prefix}:")
    
    # Extract data slice
    h_slice = highs[:prefix]
    l_slice = lows[:prefix]
    o_slice = opens[:prefix]
    c_slice = closes[:prefix]
    
    # Reference detector (fresh call each time)
    try:
        ref_result = ref_detect_zones(h_slice, l_slice, o_slice, c_slice, **params)
        ref_zones = len(ref_result.zones)
        ref_swings_count = ref_result.lookback_used
        print(f"      Reference: {ref_zones} zones, lookback_used={ref_swings_count}")
    except Exception as e:
        print(f"      Reference ERROR: {e}")
        ref_zones = -1
        ref_result = None
    
    # Incremental detector (fresh detector each time)
    try:
        inc_detector = IncrementalZoneDetector()
        inc_result = inc_detector.detect_zones(h_slice, l_slice, o_slice, c_slice, **params)
        
        # Handle result format
        if isinstance(inc_result, dict):
            inc_zones = len(inc_result.get('zones', []))
        else:
            inc_zones = len(inc_result.zones)
        
        print(f"      Incremental: {inc_zones} zones")
        
        # Check instrumentation
        if hasattr(inc_detector, '_state'):
            state = inc_detector._state
            print(f"      indices_examined: {state.get('indices_examined', 'N/A')}")
            print(f"      full_recompute_fallbacks: {state.get('full_recompute_fallbacks', 'N/A')}")
            print(f"      update_timing_ms: {state.get('update_timing_ms', 'N/A')}")
    except Exception as e:
        print(f"      Incremental ERROR: {e}")
        import traceback
        traceback.print_exc()
        inc_zones = -1
        inc_result = None
    
    # Compare
    if ref_zones == inc_zones:
        print(f"      MATCH: {ref_zones} zones (both implementations agree)")
        test_results.append({
            'prefix': prefix, 'status': 'PASS',
            'ref_zones': ref_zones, 'inc_zones': inc_zones
        })
    else:
        print(f"      MISMATCH: Reference {ref_zones} vs Incremental {inc_zones}")
        all_passed = False
        test_results.append({
            'prefix': prefix, 'status': 'FAIL',
            'ref_zones': ref_zones, 'inc_zones': inc_zones,
            'mismatch': True
        })

# Additional tests: Sequential, multi-candle, reset, isolation
print("\n5. ADDITIONAL TESTS")
print("-" * 40)

# Test 5a: Sequential single-candle growth
print("\n   a) Sequential single-candle growth:")
det_seq = IncrementalZoneDetector()
seq_passed = True
for p in range(100, 201):
    ref_res = ref_detect_zones(
        highs[:p], lows[:p], opens[:p], closes[:p], **params
    )
    inc_res = det_seq.detect_zones(
        highs[:p], lows[:p], opens[:p], closes[:p], **params
    )
    
    ref_z = len(ref_res.zones)
    inc_z = len(inc_res.get('zones', inc_res.zones) if isinstance(inc_res, dict) else inc_res.zones)
    
    if ref_z != inc_z:
        print(f"      MISMATCH at prefix {p}: ref={ref_z}, inc={inc_z}")
        seq_passed = False
        all_passed = False
        break  # Stop at first failure

if seq_passed:
    print("      Sequential growth test PASSED (100-200 candles)")

# Reset and continue
det_seq.reset()
print("      Reset after sequential test: OK")

# Test 5b: Multi-candle growth
print("\n   b) Multi-candle growth (500 to 1000):")
det_multi = IncrementalZoneDetector()
# First call at 500
res500 = det_multi.detect_zones(
    highs[:500], lows[:500], opens[:500], closes[:500], **params
)
# Then call at 1000 (should reuse state)
res1000 = det_multi.detect_zones(
    highs[:1000], lows[:1000], opens[:1000], closes[:1000], **params
)
ref_500 = ref_detect_zones(highs[:500], lows[:500], opens[:500], closes[:500], **params)
ref_1000 = ref_detect_zones(highs[:1000], lows[:1000], opens[:1000], closes[:1000], **params)

ref_500_z = len(ref_500.zones)
inc_500_z = len(res500.get('zones', res500.zones) if isinstance(res500, dict) else res500.zones)
ref_1000_z = len(ref_1000.zones)
inc_1000_z = len(res1000.get('zones', res1000.zones) if isinstance(res1000, dict) else res1000.zones)

print(f"      Prefix 500: ref={ref_500_z}, inc={inc_500_z}")
print(f"      Prefix 1000: ref={ref_1000_z}, inc={inc_1000_z}")
if ref_500_z == inc_500_z and ref_1000_z == inc_1000_z:
    print("      Multi-candle growth test PASSED")
else:
    print("      Multi-candle growth test FAILED")
    all_passed = False

# Test 5c: Repeated calls with same prefix
print("\n   c) Repeated calls with unchanged prefix:")
det_repeat = IncrementalZoneDetector()
res1 = det_repeat.detect_zones(highs[:500], lows[:500], opens[:500], closes[:500], **params)
res2 = det_repeat.detect_zones(highs[:500], lows[:500], opens[:500], closes[:500], **params)
z1 = len(res1.get('zones', res1.zones) if isinstance(res1, dict) else res1.zones)
z2 = len(res2.get('zones', res2.zones) if isinstance(res2, dict) else res2.zones)
if z1 == z2:
    print(f"      Repeated calls consistent: {z1} zones both times")
else:
    print(f"      FAIL: Repeated calls inconsistent: {z1} vs {z2}")
    all_passed = False

# Test 5d: Reset and reinitialize
print("\n   d) Reset and reinitialization:")
det_reset = IncrementalZoneDetector()
res_initial = det_reset.detect_zones(highs[:300], lows[:300], opens[:300], closes[:300], **params)
det_reset.reset()
res_after_reset = det_reset.detect_zones(highs[:300], lows[:300], opens[:300], closes[:300], **params)
z_init = len(res_initial.get('zones', res_initial.zones) if isinstance(res_initial, dict) else res_initial.zones)
z_reset = len(res_after_reset.get('zones', res_after_reset.zones) if isinstance(res_after_reset, dict) else res_after_reset.zones)
if z_init == z_reset:
    print(f"      Reset test PASSED: {z_init} == {z_reset}")
else:
    print(f"      Reset test FAILED: {z_init} != {z_reset}")
    all_passed = False

# Test 5e: Boundary condition - equal highs/lows
print("\n   e) Boundary conditions - equal highs/lows:")
# Create synthetic data with equal highs/lows
equal_highs = np.array([1.0, 2.0, 2.0, 3.0, 3.0, 3.0, 4.0, 5.0, 5.0, 6.0] * 100)
equal_lows = np.array([0.5, 1.0, 1.0, 2.0, 2.0, 2.0, 3.0, 4.0, 4.0, 5.0] * 100)
equal_opens = np.array([0.6, 1.8, 1.9, 2.5, 2.8, 2.9, 3.8, 4.5, 4.6, 5.5] * 100)
equal_closes = np.array([0.8, 1.5, 1.6, 2.3, 2.5, 2.6, 3.5, 4.2, 4.3, 5.3] * 100)

ref_eq = ref_detect_zones(equal_highs, equal_lows, equal_opens, equal_closes, **params)
det_eq = IncrementalZoneDetector()
inc_eq = det_eq.detect_zones(equal_highs, equal_lows, equal_opens, equal_closes, **params)

ref_eq_z = len(ref_eq.zones)
inc_eq_z = len(inc_eq.get('zones', inc_eq.zones) if isinstance(inc_eq, dict) else inc_eq.zones)
if ref_eq_z == inc_eq_z:
    print(f"      Boundary test PASSED: {ref_eq_z} zones both")
else:
    print(f"      Boundary test FAILED: ref={ref_eq_z}, inc={inc_eq_z}")
    all_passed = False

# Test 5f: Independent dataset isolation
print("\n   f) Independent dataset state isolation:")
det_iso1 = IncrementalZoneDetector(symbol="XAUUSD")
det_iso2 = IncrementalZoneDetector(symbol="EURUSD")

# Run different prefixes on each
res_iso1 = det_iso1.detect_zones(highs[:100], lows[:100], opens[:100], closes[:100], **params)
res_iso2 = det_iso2.detect_zones(highs[:500], lows[:500], opens[:500], closes[:500], **params)

# Now run 100 again on det_iso2 - should give same as 100-candle result
res_iso2_recheck = det_iso2.detect_zones(highs[:100], lows[:100], opens[:100], closes[:100], **params)
z1 = len(res_iso1.get('zones', res_iso1.zones) if isinstance(res_iso1, dict) else res_iso1.zones)
z2_recheck = len(res_iso2_recheck.get('zones', res_iso2_recheck.zones) if isinstance(res_iso2_recheck, dict) else res_iso2_recheck.zones)
if z1 == z2_recheck:
    print(f"      Isolation test PASSED: both produce {z1} zones")
else:
    print(f"      Isolation test FAILED: {z1} vs {z2_recheck}")
    all_passed = False

# Step 5: Summarize test results
print("\n6. TEST SUMMARY")
print("-" * 40)

for r in test_results:
    if r['status'] == 'PASS':
        print(f"   Prefix {r['prefix']:5d}: PASS (ref={r['ref_zones']}, inc={r['inc_zones']})")
    elif r['status'] == 'SKIP' or r['status'] == 'SKIPPED':
        print(f"   Prefix {r['prefix']:5d}: SKIPPED ({r.get('reason', 'data too small')})")
    else:
        print(f"   Prefix {r['prefix']:5d}: FAIL (ref={r['ref_zones']}, inc={r['inc_zones']})")

print(f"\n   Overall correctness: {'ALL PASSED' if all_passed else 'FAILURES DETECTED'}")

# Step 6: Hash verification AFTER testing
print("\n7. POST-TEST HASH VERIFICATION")
print("-" * 40)
ref_zd_hash_after = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\zone_detection.py')
ref_ms_hash_after = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\market_structure.py')

if ref_zd_hash_after == ref_zd_hash_before and ref_ms_hash_after == ref_ms_hash_before:
    print("   Reference files UNCHANGED after testing: VERIFIED")
else:
    print("   CRITICAL: Reference files were modified during testing!")
    print(f"   zone_detection.py: before={ref_zd_hash_before}, after={ref_zd_hash_after}")
    print(f"   market_structure.py: before={ref_ms_hash_before}, after={ref_ms_hash_after}")

# Final status
print("\n" + "=" * 80)
if all_passed:
    print("PHASE 2E VALIDATION: ALL TESTS PASSED")
    sys.exit(0)
else:
    print("PHASE 2E VALIDATION: FAILURES DETECTED")
    print("Benchmarks skipped due to test failures.")
    sys.exit(1)
print("=" * 80)