#!/usr/bin/env python3
"""
Phase 2E Validation - Re-run after fix to incremental_detect_zones.py
The fix: moved state update (`self._state['prefix_size'] = n`) to AFTER
the incremental swing-point computation uses the previous state.
"""
import sys
sys.path.insert(0, r'D:\Projects\trading_bot')

import hashlib
import time
import numpy as np

# --- Step 1: Verify hashes (before) ---
print("=" * 80)
print("STEP 1: Pre-test hash verification")
print("=" * 80)

def file_hash(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

exp_hash_before = file_hash(r'D:\Projects\trading_bot/src/profiling/incremental_detect_zones.py')
ref_zd_hash_before = file_hash(r'D:\Projects\trading_bot/src/trading_bot/strategy/zone_detection.py')
ref_ms_hash_before = file_hash(r'D:\Projects\trading_bot/src/trading_bot/strategy/market_structure.py')

print(f"  Experimental:  {exp_hash_before}")
print(f"  Reference ZD:  {ref_zd_hash_before}")
print(f"  Reference MS:  {ref_ms_hash_before}")

# --- Load data ---
print("\nLoading data...")
from src.trading_bot.backtester.historical_data import HistoricalDataLoader
loader = HistoricalDataLoader()
data = loader.load_csv('src/historical_data/XAUUSD_M15.csv')

highs = np.array(data['high'].values, dtype=float)
lows = np.array(data['low'].values, dtype=float)
opens = np.array(data['open'].values, dtype=float)
closes = np.array(data['close'].values, dtype=float)

print(f"Data loaded: {len(highs)} rows")

# --- Import both implementations ---
from src.profiling.incremental_detect_zones import (
    IncrementalZoneDetector, detect_zones_incremental, reset_all_detectors
)
from src.trading_bot.strategy.zone_detection import detect_zones as ref_detect_zones

# --- Step 2: Differential correctness tests ---
print("\n" + "=" * 80)
print("STEP 2: Differential correctness tests")
print("=" * 80)

test_results = []

# Test 1: Prefix lengths 100, 1000, 10000 (full dataset call)
print("\n--- Test 1: Full dataset calls (prefix 100, 1000, 10000) ---")
for prefix in [100, 1000, 10000]:
    reset_all_detectors()
    ref_result = ref_detect_zones(
        highs[:prefix], lows[:prefix], opens[:prefix], closes[:prefix],
        swing_lookback=5, min_swing_strength=0.0,
        consolidation_threshold=3.0, atr_period=14,
        departure_lookback=10, base_confirmation_candles=2
    )
    ref_zones = len(ref_result.zones)

    reset_all_detectors()
    exp_result = detect_zones_incremental(
        highs[:prefix], lows[:prefix], opens[:prefix], closes[:prefix],
        swing_lookback=5, min_swing_strength=0.0,
        consolidation_threshold=3.0, atr_period=14,
        departure_lookback=10, base_confirmation_candles=2
    )
    exp_zones = len(exp_result.zones)

    match = "PASS" if ref_zones == exp_zones else "FAIL"
    print(f"  Prefix {prefix}: ref={ref_zones} zones, exp={exp_zones} zones -> {match}")
    test_results.append(("Prefix {}".format(prefix), ref_zones, exp_zones, match))

# Test 2: Sequential one-candle growth
print("\n--- Test 2: Sequential one-candle growth (prefix 100 to 110) ---")
reset_all_detectors()
sequential_pass = True
for size in range(100, 111):
    ref_result = ref_detect_zones(
        highs[:size], lows[:size], opens[:size], closes[:size],
        swing_lookback=5, min_swing_strength=0.0,
        consolidation_threshold=3.0, atr_period=14,
        departure_lookback=10, base_confirmation_candles=2
    )
    ref_zones = len(ref_result.zones)

    exp_result = detect_zones_incremental(
        highs[:size], lows[:size], opens[:size], closes[:size],
        swing_lookback=5, min_swing_strength=0.0,
        consolidation_threshold=3.0, atr_period=14,
        departure_lookback=10, base_confirmation_candles=2
    )
    exp_zones = len(exp_result.zones)

    match = "PASS" if ref_zones == exp_zones else "FAIL"
    if ref_zones != exp_zones:
        sequential_pass = False
        print(f"  Size {size}: ref={ref_zones}, exp={exp_zones} -> {match}")

if sequential_pass:
    print(f"  All 11 sequential calls passed - incremental state maintained correctly")
test_results.append(("Sequential incremental", "varies", "varies", "PASS" if sequential_pass else "FAIL"))

# Test 3: Multi-candle growth
print("\n--- Test 3: Multi-candle growth (100 to 1000 in steps of 100) ---")
reset_all_detectors()
multi_pass = True
for size in range(100, 1001, 100):
    ref_result = ref_detect_zones(
        highs[:size], lows[:size], opens[:size], closes[:size],
        swing_lookback=5, min_swing_strength=0.0,
        consolidation_threshold=3.0, atr_period=14,
        departure_lookback=10, base_confirmation_candles=2
    )
    exp_result = detect_zones_incremental(
        highs[:size], lows[:size], opens[:size], closes[:size],
        swing_lookback=5, min_swing_strength=0.0,
        consolidation_threshold=3.0, atr_period=14,
        departure_lookback=10, base_confirmation_candles=2
    )
    ref_zones = len(ref_result.zones)
    exp_zones = len(exp_result.zones)
    match = "PASS" if ref_zones == exp_zones else "FAIL"
    if ref_zones != exp_zones:
        multi_pass = False
        print(f"  Size {size}: ref={ref_zones}, exp={exp_zones} -> {match}")

if multi_pass:
    print(f"  All 10 multi-candle calls passed")
test_results.append(("Multi-candle growth", "varies", "varies", "PASS" if multi_pass else "FAIL"))

# Test 4: Reset and reinitialization
print("\n--- Test 4: Reset and reinitialization ---")
reset_all_detectors()
exp_result = detect_zones_incremental(
    highs[:100], lows[:100], opens[:100], closes[:100],
    swing_lookback=5, min_swing_strength=0.0
)
reset_all_detectors()  # Reset state
exp_result2 = detect_zones_incremental(
    highs[:100], lows[:100], opens[:100], closes[:100],
    swing_lookback=5, min_swing_strength=0.0
)
ref_result = ref_detect_zones(
    highs[:100], lows[:100], opens[:100], closes[:100],
    swing_lookback=5, min_swing_strength=0.0
)
zones1 = len(exp_result.zones)
zones2 = len(exp_result2.zones)
zones_ref = len(ref_result.zones)
match = "PASS" if zones1 == zones2 == zones_ref else "FAIL"
print(f"  First call: {zones1} zones, After reset: {zones2} zones, Reference: {zones_ref} zones -> {match}")
test_results.append(("Reset/reinit", zones_ref, zones1, match))

# Test 5: State isolation (independent datasets)
print("\n--- Test 5: State isolation (different prefixes) ---")
reset_all_detectors()
exp_100 = detect_zones_incremental(
    highs[:100], lows[:100], opens[:100], closes[:100],
    swing_lookback=5, min_swing_strength=0.0
)
# Now call with a completely different prefix size
exp_50 = detect_zones_incremental(
    highs[:50], lows[:50], opens[:50], closes[:50],
    swing_lookback=5, min_swing_strength=0.0
)
ref_50 = ref_detect_zones(
    highs[:50], lows[:50], opens[:50], closes[:50],
    swing_lookback=5, min_swing_strength=0.0
)
zones_50_exp = len(exp_50.zones)
zones_50_ref = len(ref_50.zones)
match = "PASS" if zones_50_exp == zones_50_ref else "FAIL"
print(f"  After prefix-100 call, prefix-50 call: exp={zones_50_exp}, ref={zones_50_ref} -> {match}")
test_results.append(("State isolation", zones_50_ref, zones_50_exp, match))

# --- Step 3: Summary ---
print("\n" + "=" * 80)
print("VALIDATION SUMMARY")
print("=" * 80)
all_pass = True
for name, ref_val, exp_val, status in test_results:
    print(f"  {name}: ref={ref_val}, exp={exp_val} -> {status}")
    if status != "PASS":
        all_pass = False

print(f"\nOverall: {'ALL TESTS PASSED' if all_pass else 'VALIDATION FAILED'}")

# --- Step 4: Post-test hash verification ---
print("\n" + "=" * 80)
print("Post-test hash verification")
print("=" * 80)
exp_hash_after = file_hash(r'D:\Projects\trading_bot/src/profiling/incremental_detect_zones.py')
ref_zd_hash_after = file_hash(r'D:\Projects\trading_bot/src/trading_bot/strategy/zone_detection.py')
ref_ms_hash_after = file_hash(r'D:\Projects\trading_bot/src/trading_bot/strategy/market_structure.py')

print(f"  Experimental:  {exp_hash_after}")
print(f"  Reference ZD:  {ref_zd_hash_after}")
print(f"  Reference MS:  {ref_ms_hash_after}")

print(f"\n  Experimental changed: {exp_hash_before != exp_hash_after}")
print(f"  Reference ZD unchanged: {ref_zd_hash_before == ref_zd_hash_after}")
print(f"  Reference MS unchanged: {ref_ms_hash_before == ref_ms_hash_after}")

sys.exit(0 if all_pass else 1)
