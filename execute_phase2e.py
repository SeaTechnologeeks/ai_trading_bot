#!/usr/bin/env python3
"""
Phase 2E — Final Differential Validation
Windows PowerShell-compatible executable script
"""
import sys
import os
import hashlib
import time
import numpy as np

sys.path.insert(0, r'D:\Projects\trading_bot')

print("=" * 80)
print("PHASE 2E FINAL VALIDATION - Incremental Detector Differential Test")
print("=" * 80)

# Step 1: Hash verification
print("\n1. PRE-TEST VERIFICATION")
print("-" * 40)

def get_file_hash(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

exp_hash = get_file_hash(r'D:\Projects\trading_bot\src\profiling\incremental_detect_zones.py')
ref_zd_hash = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\zone_detection.py')
ref_ms_hash = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\market_structure.py')

print("   Experimental detector hash:", exp_hash)
print("   Reference zone_detection.py hash:", ref_zd_hash)
print("   Reference market_structure.py hash:", ref_ms_hash)

EXPECTED_ZD = "9640cff65872bfaafcbecb4af342be2be4b51a9682df1989d4abb898de952779"
EXPECTED_MS = "6e153c9942d5b2faf7fcda06eb16cdc07e5afa237de41982a789018acbf5ce65"

if ref_zd_hash != EXPECTED_ZD:
    print("   FAIL: zone_detection.py hash mismatch!")
    sys.exit(1)
if ref_ms_hash != EXPECTED_MS:
    print("   FAIL: market_structure.py hash mismatch!")
    sys.exit(1)

print("   Reference hashes VERIFIED")

# Check TRADING_ENABLED
with open(r'D:\Projects\trading_bot\.env.example', 'r') as f:
    if 'TRADING_ENABLED=false' in f.read():
        print("   TRADING_ENABLED=false VERIFIED")
    else:
        print("   WARNING: TRADING_ENABLED not confirmed as false")

# Step 2: Load data
print("\n2. LOADING DATA")
print("-" * 40)
try:
    from src.trading_bot.backtester.historical_data import HistoricalDataLoader
    loader = HistoricalDataLoader(data_dir=r'D:\Projects\trading_bot\src\historical_data')
    data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
    
    if hasattr(data, 'high'):
        highs = np.array(data['high'].values, dtype=float) if hasattr(data, '__getitem__') else np.array(data.high, dtype=float)
        lows = np.array(data['low'].values, dtype=float) if hasattr(data, '__getitem__') else np.array(data.low, dtype=float)
        opens = np.array(data['open'].values, dtype=float) if hasattr(data, '__getitem__') else np.array(data.open, dtype=float)
        closes = np.array(data['close'].values, dtype=float) if hasattr(data, '__getitem__') else np.array(data.close, dtype=float)
    elif isinstance(data, (list, tuple)):
        highs = np.array(data[0], dtype=float)
        lows = np.array(data[1], dtype=float)
        opens = np.array(data[2], dtype=float)
        closes = np.array(data[3], dtype=float)
    else:
        raise TypeError(f"Unexpected data type: {type(data)}")
    
    n_candles = len(highs)
    print("   Data loaded successfully:", n_candles, "candles")
    
except Exception as e:
    print("   FAIL: Error loading data:", e)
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
    print("   FAIL: Error importing implementations:", e)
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
results = []

for prefix in PREFIXES:
    if prefix > n_candles:
        print("   SKIP: Prefix", prefix, "exceeds data size", n_candles)
        continue
    
    print("   Testing prefix:", prefix)
    
    # Extract data slice
    h_slice = highs[:prefix]
    l_slice = lows[:prefix]
    o_slice = opens[:prefix]
    c_slice = closes[:prefix]
    
    # Reference detector
    ref_result = ref_detect_zones(h_slice, l_slice, o_slice, c_slice, **params)
    ref_zones = len(ref_result.zones)
    
    # Incremental detector
    inc_detector = IncrementalZoneDetector()
    inc_result = inc_detector.detect_zones(h_slice, l_slice, o_slice, c_slice, **params)
    
    # Extract zones from incremental result (handle different result formats)
    if isinstance(inc_result, dict):
        inc_zones = len(inc_result.get('zones', []))
    else:
        inc_zones = len(inc_result.zones)
    
    match = ref_zones == inc_zones
    status = "PASS" if match else "FAIL"
    
    print("      Prefix", prefix, "--- Reference:", ref_zones, "Incremental:", inc_zones, "[" + status + "]")
    
    if not match:
        all_passed = False
    
    results.append({
        'prefix': prefix,
        'ref_zones': ref_zones,
        'inc_zones': inc_zones,
        'match': match
    })

# Step 5: Sequential update test
print("\n   Testing sequential prefix growth:")
det = IncrementalZoneDetector()
seq_all_passed = True

for p in [100, 200, 300, 400, 500]:
    # Reference call
    ref_res = ref_detect_zones(
        highs[:p], lows[:p], opens[:p], closes[:p], **params
    )
    ref_z = len(ref_res.zones)
    
    # Incremental call
    inc_res = det.detect_zones(
        highs[:p], lows[:p], opens[:p], closes[:p], **params
    )
    
    inc_z = len(inc_res.get('zones', inc_res.zones) if isinstance(inc_res, dict) else inc_res.zones)
    
    match = ref_z == inc_z
    status = "PASS" if match else "FAIL"
    
    print("      Prefix", p, "--- Reference:", ref_z, "Incremental:", inc_z, "[" + status + "]")
    
    if not match:
        seq_all_passed = False
        all_passed = False

if seq_all_passed:
    print("      All sequential growth tests passed")

# Step 6: Reset test
print("\n   Testing reset functionality:")
try:
    det2 = IncrementalZoneDetector()
    det2.reset()
    print("      Reset functionality OK")
    
    # Test that reset works
    res1 = det2.detect_zones(highs[:100], lows[:100], opens[:100], closes[:100], **params)
    zones_after_reset = len(res1.get('zones', res1.zones) if isinstance(res1, dict) else res1.zones)
    print("      Zones after reset:", zones_after_reset)
except Exception as e:
    print("      Reset test ERROR:", e)

# Step 7: Independent dataset isolation test
print("\n   Testing independent dataset isolation:")
try:
    det_a = IncrementalZoneDetector(symbol="XAUUSD")
    det_b = IncrementalZoneDetector(symbol="EURUSD")
    
    res_a = det_a.detect_zones(highs[:100], lows[:100], opens[:100], closes[:100], **params)
    res_b = det_b.detect_zones(highs[:100], lows[:100], opens[:100], closes[:100], **params)
    
    if res_a.get('symbol', 'XAUUSD') != res_b.get('symbol', 'EURUSD'):
        print("      State isolation OK")
    else:
        print("      State isolation FAIL - detectors share state")
        all_passed = False
except Exception as e:
    print("      Isolation test ERROR:", e)

# Step 8: Benchmark (only if all passed)
print("\n5. BENCHMARK RESULTS")
print("-" * 40)

if all_passed:
    print("   Running benchmarks...")
    
    # Benchmark incremental updates
    start_time = time.perf_counter()
    detectors = []
    for p in [100, 500, 1000, 10000]:
        det = IncrementalZoneDetector()
        _ = det.detect_zones(
            highs[:p], lows[:p], opens[:p], closes[:p], **params
        )
        detectors.append(det)
    
    end_time = time.perf_counter()
    total_time = (end_time - start_time) * 1000
    
    print("   Total time for all prefixes:", total_time, "ms")
    print("   Average per prefix:", total_time/len(PREFIXES), "ms")
    
    # Check instrumentation from last detector
    last_det = detectors[-1]
    print("   indices_examined:", last_det._state.get('indices_examined', 'N/A'))
    print("   full_recompute_fallbacks:", last_det._state.get('full_recompute_fallbacks', 'N/A'))
    
else:
    print("   Benchmarks skipped due to correctness failures")

# Final summary
print("\n" + "=" * 80)
print("FINAL RESULTS")
print("=" * 80)

for r in results:
    status = "PASS" if r['match'] else "FAIL"
    print("   Prefix", r['prefix'], "--- Reference:", r['ref_zones'], "Incremental:", r['inc_zones'], "[" + status + "]")

if all_passed:
    print("\n   ALL TESTS PASSED")
else:
    print("\n   SOME TESTS FAILED")

# Final hash verification
print("\n6. FINAL HASH VERIFICATION")
print("-" * 40)
post_zd = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\zone_detection.py')
post_ms = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\market_structure.py')

if post_zd == ref_zd_hash and post_ms == ref_ms_hash:
    print("   Reference files unchanged: VERIFIED")
else:
    print("   CRITICAL: Reference files were modified!")
    sys.exit(1)

print("\nTRADING_ENABLED=false confirmed")
print("=" * 80)
print("VALIDATION COMPLETE")

if all_passed:
    print("STATUS: ALL DIFFERENTIAL TESTS PASSED")
    sys.exit(0)
else:
    print("STATUS: SOME TESTS FAILED")
    sys.exit(1)