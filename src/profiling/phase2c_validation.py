#!/usr/bin/env python3
"""
Phase 2C Validation Script

Differential tests for incremental_detect_zones.py validation.
Tests at prefix sizes 100, 1000, 10000.
Sequential growth test.
State isolation test.
Benchmark measurements.
"""

import sys
sys.path.insert(0, 'D:/Projects/trading_bot')

import numpy as np
import csv
import time
import tracemalloc
from src.trading_bot.strategy.zone_detection import detect_zones as reference_detect_zones
from src.profiling.incremental_detect_zones import IncrementalZoneDetector, reset_all_detectors

# Load real data
print('Loading XAUUSD_M15.csv...')
highs_l, lows_l, opens_l, closes_l = [], [], [], []
with open('D:/Projects/trading_bot/src/historical_data/XAUUSD_M15.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        highs_l.append(float(row['high']))
        lows_l.append(float(row['low']))
        opens_l.append(float(row['open']))
        closes_l.append(float(row['close']))

HIGH = np.array(highs_l, dtype=float)
LOW = np.array(lows_l, dtype=float)
OPEN = np.array(opens_l, dtype=float)
CLOSE = np.array(closes_l, dtype=float)
TOTAL_CANDLES = len(HIGH)
print(f'Loaded {TOTAL_CANDLES} candles')

# Configuration
SWING_LOOKBACK = 5
MIN_STRENGTH = 0.0
CONSOL_THRESHOLD = 3.0
ATR_PERIOD = 14
DEPARTURE_LOOKBACK = 10
BASE_CONF = 2

def compare_zone_fields(rz, oz):
    """Compare all fields of two zones. Returns mismatch count."""
    mismatches = 0
    
    # Basic fields
    if rz.zone_id != oz.zone_id: mismatches += 1
    if rz.symbol != oz.symbol: mismatches += 1
    if rz.timeframe != oz.timeframe: mismatches += 1
    if rz.zone_type != oz.zone_type: mismatches += 1
    if rz.zone_direction != oz.zone_direction: mismatches += 1
    if rz.proximal != oz.proximal: mismatches += 1
    if rz.distal != oz.distal: mismatches += 1
    if rz.freshness != oz.freshness: mismatches += 1
    if rz.previous_test_count != oz.previous_test_count: mismatches += 1
    if rz.status != oz.status: mismatches += 1
    if abs(rz.created_timestamp - oz.created_timestamp) > 1e-10: mismatches += 1
    if rz.invalidated_timestamp != oz.invalidated_timestamp: mismatches += 1
    if rz.fvg_present != oz.fvg_present: mismatches += 1
    if rz.ob_present != oz.ob_present: mismatches += 1
    if rz.base_candle_count_1 != oz.base_candle_count_1: mismatches += 1
    if rz.base_candle_count_2_4 != oz.base_candle_count_2_4: mismatches += 1
    if rz.is_doji_base != oz.is_doji_base: mismatches += 1
    if rz.departure_strength != oz.departure_strength: mismatches += 1
    if abs(rz.atr_at_creation - oz.atr_at_creation) > 1e-10: mismatches += 1
    if rz.previous_zone_reaction != oz.previous_zone_reaction: mismatches += 1
    
    # Proximity fields
    if rz.proximity.proximal_price != oz.proximity.proximal_price: mismatches += 1
    if rz.proximity.distal_price != oz.proximity.distal_price: mismatches += 1
    if rz.proximity.proximal_is_above != oz.proximity.proximal_is_above: mismatches += 1
    
    # Last departure fields
    if rz.last_departure.strength != oz.last_departure.strength: mismatches += 1
    if abs(rz.last_departure.departure_pct - oz.last_departure.departure_pct) > 1e-10: mismatches += 1
    if abs(rz.last_departure.atr_multiplier - oz.last_departure.atr_multiplier) > 1e-10: mismatches += 1
    if rz.last_departure.classification != oz.last_departure.classification: mismatches += 1
    
    # Base info fields
    if rz.base_info.base_start != oz.base_info.base_start: mismatches += 1
    if rz.base_info.base_end != oz.base_info.base_end: mismatches += 1
    if rz.base_info.base_candles != oz.base_info.base_candles: mismatches += 1
    if abs(rz.base_info.base_range - oz.base_info.base_range) > 1e-10: mismatches += 1
    
    return mismatches

print('\n' + '='*60)
print('PHASE 2C DIFFERENTIAL VALIDATION')
print('='*60)

# TEST 1: Prefix 100
print('\n--- TEST 1: Prefix 100 ---')
n = 100
ref_r = reference_detect_zones(HIGH[:n], LOW[:n], OPEN[:n], CLOSE[:n],
    symbol='XAUUSD', timeframe='M15', swing_lookback=SWING_LOOKBACK,
    min_swing_strength=MIN_STRENGTH, consolidation_threshold=CONSOL_THRESHOLD,
    atr_period=ATR_PERIOD, departure_lookback=DEPARTURE_LOOKBACK,
    base_confirmation_candles=BASE_CONF)

det = IncrementalZoneDetector(symbol='XAUUSD', timeframe='M15')
opt_r = det.detect_zones(HIGH[:n], LOW[:n], OPEN[:n], CLOSE[:n],
    swing_lookback=SWING_LOOKBACK, min_swing_strength=MIN_STRENGTH,
    consolidation_threshold=CONSOL_THRESHOLD, atr_period=ATR_PERIOD,
    departure_lookback=DEPARTURE_LOOKBACK, base_confirmation_candles=BASE_CONF)

total_mismatches = 0
for i in range(min(len(ref_r.zones), len(opt_r.zones))):
    mismatches = compare_zone_fields(ref_r.zones[i], opt_r.zones[i])
    total_mismatches += mismatches

print(f'  Ref zones: {len(ref_r.zones)}, Opt zones: {len(opt_r.zones)}')
print(f'  Total mismatches: {total_mismatches}')
print(f'  Market structure match: {ref_r.market_structure == opt_r.market_structure}')
print(f'  Result: {"PASS" if total_mismatches == 0 else "FAIL"}')

# TEST 2: Prefix 1000
print('\n--- TEST 2: Prefix 1000 ---')
n = 1000
det2 = IncrementalZoneDetector(symbol='XAUUSD', timeframe='M15')
ref_r2 = reference_detect_zones(HIGH[:n], LOW[:n], OPEN[:n], CLOSE[:n],
    symbol='XAUUSD', timeframe='M15', swing_lookback=SWING_LOOKBACK,
    min_swing_strength=MIN_STRENGTH, consolidation_threshold=CONSOL_THRESHOLD,
    atr_period=ATR_PERIOD, departure_lookback=DEPARTURE_LOOKBACK,
    base_confirmation_candles=BASE_CONF)

opt_r2 = det2.detect_zones(HIGH[:n], LOW[:n], OPEN[:n], CLOSE[:n],
    swing_lookback=SWING_LOOKBACK, min_swing_strength=MIN_STRENGTH,
    consolidation_threshold=CONSOL_THRESHOLD, atr_period=ATR_PERIOD,
    departure_lookback=DEPARTURE_LOOKBACK, base_confirmation_candles=BASE_CONF)

total_mismatches_1k = 0
for i in range(min(len(ref_r2.zones), len(opt_r2.zones))):
    mismatches = compare_zone_fields(ref_r2.zones[i], opt_r2.zones[i])
    total_mismatches_1k += mismatches

print(f'  Ref zones: {len(ref_r2.zones)}, Opt zones: {len(opt_r2.zones)}')
print(f'  Total mismatches: {total_mismatches_1k}')
print(f'  Market structure match: {ref_r2.market_structure == opt_r2.market_structure}')
print(f'  Result: {"PASS" if total_mismatches_1k == 0 else "FAIL"}')

# TEST 3: Prefix 10000
print('\n--- TEST 3: Prefix 10000 ---')
n = 10000
det3 = IncrementalZoneDetector(symbol='XAUUSD', timeframe='M15')
ref_r3 = reference_detect_zones(HIGH[:n], LOW[:n], OPEN[:n], CLOSE[:n],
    symbol='XAUUSD', timeframe='M15', swing_lookback=SWING_LOOKBACK,
    min_swing_strength=MIN_STRENGTH, consolidation_threshold=CONSOL_THRESHOLD,
    atr_period=ATR_PERIOD, departure_lookback=DEPARTURE_LOOKBACK,
    base_confirmation_candles=BASE_CONF)

opt_r3 = det3.detect_zones(HIGH[:n], LOW[:n], OPEN[:n], CLOSE[:n],
    swing_lookback=SWING_LOOKBACK, min_swing_strength=MIN_STRENGTH,
    consolidation_threshold=CONSOL_THRESHOLD, atr_period=ATR_PERIOD,
    departure_lookback=DEPARTURE_LOOKBACK, base_confirmation_candles=BASE_CONF)

total_mismatches_10k = 0
for i in range(min(len(ref_r3.zones), len(opt_r3.zones))):
    mismatches = compare_zone_fields(ref_r3.zones[i], opt_r3.zones[i])
    total_mismatches_10k += mismatches

print(f'  Ref zones: {len(ref_r3.zones)}, Opt zones: {len(opt_r3.zones)}')
print(f'  Total mismatches: {total_mismatches_10k}')
print(f'  Market structure match: {ref_r3.market_structure == opt_r3.market_structure}')
print(f'  Result: {"PASS" if total_mismatches_10k == 0 else "FAIL"}')

# TEST 4: Sequential Prefix Growth
print('\n--- TEST 4: Sequential Prefix Growth (100->200) ---')
det4 = IncrementalZoneDetector(symbol='XAUUSD', timeframe='M15')
growth_pass = True

for n in [100, 150, 200]:
    ref_r = reference_detect_zones(HIGH[:n], LOW[:n], OPEN[:n], CLOSE[:n],
        symbol='XAUUSD', timeframe='M15', swing_lookback=SWING_LOOKBACK,
        min_swing_strength=MIN_STRENGTH, consolidation_threshold=CONSOL_THRESHOLD,
        atr_period=ATR_PERIOD, departure_lookback=DEPARTURE_LOOKBACK,
        base_confirmation_candles=BASE_CONF)
    
    opt_r = det4.detect_zones(HIGH[:n], LOW[:n], OPEN[:n], CLOSE[:n],
        swing_lookback=SWING_LOOKBACK, min_swing_strength=MIN_STRENGTH,
        consolidation_threshold=CONSOL_THRESHOLD, atr_period=ATR_PERIOD,
        departure_lookback=DEPARTURE_LOOKBACK, base_confirmation_candles=BASE_CONF)
    
    zone_match = len(ref_r.zones) == len(opt_r.zones)
    struct_match = ref_r.market_structure == opt_r.market_structure
    
    if not zone_match or not struct_match:
        growth_pass = False
        print(f'  MISMATCH at n={n}: ref={len(ref_r.zones)}, opt={len(opt_r.zones)}')
    
    print(f'  n={n}: zones_match={zone_match}, struct_match={struct_match}')

print(f'  Result: {"PASS" if growth_pass else "FAIL"}')

# TEST 5: State Reset
print('\n--- TEST 5: State Reset and Reinitialization ---')
det5 = IncrementalZoneDetector(symbol='XAUUSD', timeframe='M15')

ref_r = reference_detect_zones(HIGH[:200], LOW[:200], OPEN[:200], CLOSE[:200],
    symbol='XAUUSD', timeframe='M15', swing_lookback=SWING_LOOKBACK,
    min_swing_strength=MIN_STRENGTH, consolidation_threshold=CONSOL_THRESHOLD,
    atr_period=ATR_PERIOD, departure_lookback=DEPARTURE_LOOKBACK,
    base_confirmation_candles=BASE_CONF)

opt_r1 = det5.detect_zones(HIGH[:200], LOW[:200], OPEN[:200], CLOSE[:200],
    swing_lookback=SWING_LOOKBACK, min_swing_strength=MIN_STRENGTH,
    consolidation_threshold=CONSOL_THRESHOLD, atr_period=ATR_PERIOD,
    departure_lookback=DEPARTURE_LOOKBACK, base_confirmation_candles=BASE_CONF)

det5.reset()

opt_r2 = det5.detect_zones(HIGH[:200], LOW[:200], OPEN[:200], CLOSE[:200],
    swing_lookback=SWING_LOOKBACK, min_swing_strength=MIN_STRENGTH,
    consolidation_threshold=CONSOL_THRESHOLD, atr_period=ATR_PERIOD,
    departure_lookback=DEPARTURE_LOOKBACK, base_confirmation_candles=BASE_CONF)

reset_ok = len(opt_r1.zones) == len(opt_r2.zones) == len(ref_r.zones)
print(f'  After reset: zones={len(opt_r1.zones)} -> {len(opt_r2.zones)} (expected={len(ref_r.zones)})')
print(f'  Result: {"PASS" if reset_ok else "FAIL"}')

# TEST 6: Independent Datasets
print('\n--- TEST 6: Independent Datasets Consecutively ---')
det6 = IncrementalZoneDetector(symbol='TEST', timeframe='M15')

r1_ref = reference_detect_zones(HIGH[:300], LOW[:300], OPEN[:300], CLOSE[:300],
    symbol='TEST', timeframe='M15', swing_lookback=SWING_LOOKBACK,
    min_swing_strength=MIN_STRENGTH, consolidation_threshold=CONSOL_THRESHOLD,
    atr_period=ATR_PERIOD, departure_lookback=DEPARTURE_LOOKBACK,
    base_confirmation_candles=BASE_CONF)

r1_opt = det6.detect_zones(HIGH[:300], LOW[:300], OPEN[:300], CLOSE[:300],
    swing_lookback=SWING_LOOKBACK, min_swing_strength=MIN_STRENGTH,
    consolidation_threshold=CONSOL_THRESHOLD, atr_period=ATR_PERIOD,
    departure_lookback=DEPARTURE_LOOKBACK, base_confirmation_candles=BASE_CONF)

r2_ref = reference_detect_zones(HIGH[300:600], LOW[300:600], OPEN[300:600], CLOSE[300:600],
    symbol='TEST', timeframe='M15', swing_lookback=SWING_LOOKBACK,
    min_swing_strength=MIN_STRENGTH, consolidation_threshold=CONSOL_THRESHOLD,
    atr_period=ATR_PERIOD, departure_lookback=DEPARTURE_LOOKBACK,
    base_confirmation_candles=BASE_CONF)

r2_opt = det6.detect_zones(HIGH[300:600], LOW[300:600], OPEN[300:600], CLOSE[300:600],
    swing_lookback=SWING_LOOKBACK, min_swing_strength=MIN_STRENGTH,
    consolidation_threshold=CONSOL_THRESHOLD, atr_period=ATR_PERIOD,
    departure_lookback=DEPARTURE_LOOKBACK, base_confirmation_candles=BASE_CONF)

ind_ok = (len(r1_opt.zones) == len(r1_ref.zones) and 
          len(r2_opt.zones) == len(r2_ref.zones))
print(f'  Dataset 1 (0-300): ref={len(r1_ref.zones)}, opt={len(r1_opt.zones)}, match={len(r1_ref.zones)==len(r1_opt.zones)}')
print(f'  Dataset 2 (300-600): ref={len(r2_ref.zones)}, opt={len(r2_opt.zones)}, match={len(r2_ref.zones)==len(r2_opt.zones)}')
print(f'  Result: {"PASS" if ind_ok else "FAIL"}')

# BENCHMARK
print('\n' + '='*60)
print('BENCHMARK: Reference vs Optimized (prefix 10000)')
print('='*60)

n = 10000

# Reference benchmark
print('\nBenchmarking reference...')
tracemalloc.start()
start_ref = time.perf_counter()
ref_result = reference_detect_zones(HIGH[:n], LOW[:n], OPEN[:n], CLOSE[:n],
    symbol='XAUUSD', timeframe='M15', swing_lookback=SWING_LOOKBACK,
    min_swing_strength=MIN_STRENGTH, consolidation_threshold=CONSOL_THRESHOLD,
    atr_period=ATR_PERIOD, departure_lookback=DEPARTURE_LOOKBACK,
    base_confirmation_candles=BASE_CONF)
end_ref = time.perf_counter()
mem_ref = tracemalloc.get_traced_memory()[1] / 1024 / 1024
tracemalloc.stop()
time_ref = end_ref - start_ref
print(f'  Reference: {time_ref:.3f}s, {mem_ref:.2f}MB peak')

# Optimized benchmark
print('\nBenchmarking optimized...')
det_bench = IncrementalZoneDetector(symbol='XAUUSD', timeframe='M15')
tracemalloc.start()
start_opt = time.perf_counter()
opt_result = det_bench.detect_zones(HIGH[:n], LOW[:n], OPEN[:n], CLOSE[:n],
    swing_lookback=SWING_LOOKBACK, min_swing_strength=MIN_STRENGTH,
    consolidation_threshold=CONSOL_THRESHOLD, atr_period=ATR_PERIOD,
    departure_lookback=DEPARTURE_LOOKBACK, base_confirmation_candles=BASE_CONF)
end_opt = time.perf_counter()
mem_opt = tracemalloc.get_traced_memory()[1] / 1024 / 1024
tracemalloc.stop()
time_opt = end_opt - start_opt
print(f'  Optimized: {time_opt:.3f}s, {mem_opt:.2f}MB peak')

speedup = time_ref / time_opt if time_opt > 0 else float('inf')
mem_reduction = (1 - mem_opt / mem_ref) * 100 if mem_ref > 0 else 0

print(f'\n  Speedup: {speedup:.2f}x')
print(f'  Memory reduction: {mem_reduction:.1f}%')

# Summary
print('\n' + '='*60)
print('VALIDATION SUMMARY')
print('='*60)
all_pass = (total_mismatches == 0 and total_mismatches_1k == 0 and 
            total_mismatches_10k == 0 and growth_pass and reset_ok and ind_ok)
print(f'All tests passed: {all_pass}')
if not all_pass:
    print(f'  Test 1 (prefix 100): {"PASS" if total_mismatches == 0 else "FAIL"}')
    print(f'  Test 2 (prefix 1000): {"PASS" if total_mismatches_1k == 0 else "FAIL"}')
    print(f'  Test 3 (prefix 10000): {"PASS" if total_mismatches_10k == 0 else "FAIL"}')
    print(f'  Test 4 (sequential growth): {"PASS" if growth_pass else "FAIL"}')
    print(f'  Test 5 (state reset): {"PASS" if reset_ok else "FAIL"}')
    print(f'  Test 6 (independent datasets): {"PASS" if ind_ok else "FAIL"}')