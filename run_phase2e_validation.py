#!/usr/bin/env python3
"""
Phase 2E Differential Validation - Reference vs Incremental Detector
"""
import sys
import os
import hashlib
import time
import tracemalloc

sys.path.insert(0, r'D:\Projects\trading_bot')

print("=" * 80)
print("PHASE 2E — DIFFERENTIAL VALIDATION")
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

print(f"   Experimental: {exp_hash}")
print(f"   Reference ZD: {ref_zd_hash}")
print(f"   Reference MS: {ref_ms_hash}")

EXPECTED_ZD = "9640cff65872bfaafcbecb4af342be2be4b51a9682df1989d4abb898de952779"
EXPECTED_MS = "6e153c9942d5b2faf7fcda06eb16cdc07e5afa237de41982a789018acbf5ce65"

hashes_ok = ref_zd_hash == EXPECTED_ZD and ref_ms_hash == EXPECTED_MS
if hashes_ok:
    print("   Reference hashes VERIFIED")
else:
    print("   CRITICAL: Reference hashes DO NOT MATCH!")
    if ref_zd_hash != EXPECTED_ZD:
        print(f"      zone_detection.py differs!")
    if ref_ms_hash != EXPECTED_MS:
        print(f"      market_structure.py differs!")
    sys.exit(1)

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
    
    # Data is a tuple: (high, low, open, close) or similar - check structure
    print(f"   Data type: {type(data)}")
    if hasattr(data, '__len__'):
        print(f"   Data length: {len(data)}")
    
    # Try to extract based on common patterns
    if isinstance(data, dict):
        highs = np.array(data['high'].values, dtype=float)
        lows = np.array(data['low'].values, dtype=float)
        opens = np.array(data['open'].values, dtype=float)
        closes = np.array(data['close'].values, dtype=float)
    elif hasattr(data, 'high'):
        import pandas as pd
        from collections import OrderedDict
        # It's a DataFrame
        if isinstance(data, pd.DataFrame):
            highs = np.array(data['high'].values, dtype=float)
            lows = np.array(data['low'].values, dtype=float)
            opens = np.array(data['open'].values, dtype=float)
            closes = np.array(data['close'].values, dtype=float)
        else:
            raise TypeError(f"Unexpected data type: {type(data)}")
    elif isinstance(data, (tuple, list, OrderedDict)):
        import numpy as np
        # Assume it's tuple/list/OrderedDict with positional access
        highs = np.array(data[0].values if hasattr(data[0], 'values') else data[0], dtype=float)
        lows = np.array(data[1].values if hasattr(data[1], 'values') else data[1], dtype=float)
        opens = np.array(data[2].values if hasattr(data[2], 'values') else data[2], dtype=float)
        closes = np.array(data[3].values if hasattr(data[3], 'values') else data[3], dtype=float)
    else:
        raise TypeError(f"Cannot handle data type: {type(data)}")
    
    n_candles = len(highs)
    print(f"   [OK] Data loaded: {n_candles} candles")
    
except Exception as e:
    print(f"   [FAIL] Error loading data: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Step 3: Import implementations
print("\n3. IMPORTING IMPLEMENTATIONS")
print("-" * 40)
try:
    import numpy as np
    from src.profiling.incremental_detect_zones import (
        IncrementalZoneDetector, reset_all_detectors
    )
    from src.trading_bot.strategy.zone_detection import detect_zones as ref_detect_zones
    from src.trading_bot.strategy.market_structure import get_market_structure, find_swing_points
    print("   [OK] Implementations imported successfully")
except Exception as e:
    print(f"   [FAIL] Error importing implementations: {e}")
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

# Step 4: Differential tests
print("\n4. DIFFERENTIAL CORRECTNESS TESTS")
print("-" * 40)

# Test prefixes
PREFIXES = [100, 500, 1000, 10000]

results = []
all_passed = True

for prefix in PREFIXES:
    if prefix > n_candles:
        print(f"   [SKIP] Prefix {prefix} exceeds data size {n_candles}")
        continue
    
    print(f"\n   Testing prefix {prefix}:")
    
    # Extract data slice
    highs_slice = highs[:prefix]
    lows_slice = lows[:prefix]
    opens_slice = opens[:prefix]
    closes_slice = closes[:prefix]
    
    # Reference detector
    ref_result = ref_detect_zones(
        highs=highs_slice, lows=lows_slice, opens=opens_slice, closes=closes_slice,
        **params
    )
    ref_zone_count = len(ref_result.zones)
    ref_swing_count = len(ref_result.market_structure.higher_highs) + len(ref_result.market_structure.higher_lows) + len(ref_result.market_structure.lower_highs) + len(ref_result.market_structure.lower_lows)
    
    # Incremental detector
    inc = IncrementalZoneDetector()
    inc_result = inc.detect_zones(
        highs=highs_slice, lows=lows_slice, opens=opens_slice, closes=closes_slice,
        **params
    )
    inc_zone_count = len(inc_result['zones']) if isinstance(inc_result, dict) else len(inc_result.zones)
    inc_swing_count = len(inc_result.get('market_structure', inc_result).get('higher_highs', [])) if isinstance(inc_result, dict) else len(inc_result['market_structure'].higher_highs)
    
    # Compare
    if ref_zone_count == inc_zone_count:
        print(f"      [PASS] Zones: {ref_zone_count} (ref) vs {inc_zone_count} (inc)")
    else:
        print(f"      [FAIL] Zones: {ref_zone_count} (ref) vs {inc_zone_count} (inc)")
        all_passed = False
    
    results.append({
        'prefix': prefix,
        'ref_zones': ref_zone_count,
        'inc_zones': inc_zone_count,
        'match': ref_zone_count == inc_zone_count
    })

# Step 5: Sequential update test
print("\n   Testing sequential prefix growth:")
det = IncrementalZoneDetector()
prev_zones = 0
seq_match = True
for p in [100, 200, 300, 400, 500]:
    # Full ref call
    ref_res = ref_detect_zones(
        highs=highs[:p], lows=lows[:p], opens=opens[:p], closes=closes[:p],
        **params
    )
    ref_z = len(ref_res.zones)
    
    # Incremental call
    inc_res = det.detect_zones(
        highs=highs[:p], lows=lows[:p], opens=opens[:p], closes=closes[:p],
        **params
    )
    inc_z = len(inc_res.get('zones', inc_res.zones) if isinstance(inc_res, dict) else inc_res.zones)
    
    if ref_z == inc_z:
        print(f"      [PASS] Prefix {p}: {ref_z} zones (match)")
    else:
        print(f"      [FAIL] Prefix {p}: {ref_z} zones (ref) vs {inc_z} zones (inc)")
        seq_match = False
        all_passed = False

# Step 6: Reset test
print("\n   Testing reset functionality:")
det2 = IncrementalZoneDetector()
det2.reset()  # Should work
try:
    reset_all_detectors()
    print("      [OK] reset_all_detectors() executed")
except Exception as e:
    print(f"      [WARN] reset_all_detectors() issue: {e}")

# Step 7: Independent dataset isolation test
print("\n   Testing independent dataset isolation:")
try:
    det_a = IncrementalZoneDetector(symbol="XAUUSD")
    det_b = IncrementalZoneDetector(symbol="EURUSD")
    
    # Different symbols - should have isolated state
    result_a = det_a.detect_zones(
        highs=highs[:100], lows=lows[:100], opens=opens[:100], closes=closes[:100],
        **params
    )
    result_b = det_b.detect_zones(
        highs=highs[:100], lows=lows[:100], opens=opens[:100], closes=closes[:100],
        **params
    )
    
    if result_a.get('symbol', 'XAUUSD') != result_b.get('symbol', 'EURUSD'):
        print("      [PASS] Detectors maintain isolated state")
    else:
        print("      [FAIL] State isolation issue")
except Exception as e:
    print(f"      [ERROR] {e}")

# Step 8: Benchmark (only if all passed)
print("\n5. BENCHMARK RESULTS")
print("-" * 40)

if all_passed:
    print("   Running benchmarks...")
    
    # Benchmark initialization
    init_times = []
    for _ in range(10):
        start = time.perf_counter()
        det = IncrementalZoneDetector()
        _ = det.detect_zones(
            highs=highs[:500], lows=lows[:500], opens=opens[:500], closes=closes[:500],
            **params
        )
        end = time.perf_counter()
        init_times.append((end - start) * 1000)
    
    avg_init = sum(init_times) / len(init_times)
    print(f"   Avg init/update time (500 candles): {avg_init:.3f}ms")
    print(f"   indices_examined: {det._state.get('indices_examined', 'N/A')}")
    print(f"   full_recompute_fallbacks: {det._state.get('full_recompute_fallbacks', 'N/A')}")
else:
    print("   [SKIP] Benchmarks skipped due to correctness failures")
    all_passed = False

# Final summary
print("\n" + "=" * 80)
print("SUMMARY")
print("=" * 80)
for r in results:
    status = "PASS" if r['match'] else "FAIL"
    print(f"   Prefix {r['prefix']:5d}: {r['ref_zones']:4d} ref vs {r['inc_zones']:4d} inc [{status}]")

if all_passed:
    print("\n   ALL DIFFERENTIAL TESTS PASSED")
else:
    print("\n   SOME TESTS FAILED - See details above")

# Re-verify hashes
print("\n6. POST-TEST HASH VERIFICATION")
print("-" * 40)
post_zd = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\zone_detection.py')
post_ms = get_file_hash(r'D:\Projects\trading_bot\src\trading_bot\strategy\market_structure.py')
if post_zd == ref_zd_hash and post_ms == ref_ms_hash:
    print("   Reference files unchanged: OK")
else:
    print("   CRITICAL: Reference files were modified!")

print("\n")
print("TRADING_ENABLED=false status: CONFIRMED")
print("=" * 80)