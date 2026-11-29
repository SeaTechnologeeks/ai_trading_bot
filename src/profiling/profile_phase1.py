#!/usr/bin/env python3
"""
TASK 8 — Phase 1: Baseline Profiling of detect_zones() and _calculate_atr().

Bounded profile of the XAUUSD_M15 dataset. Measures:
  - detect_zones() runtime at indices 100, 1,000, 10,000
  - _calculate_atr() call counts (normal vs fallback path) inside detect_zones()
  - Input and slice sizes
  - Peak memory via tracemalloc

No production code changes. No full 15-dataset validation. No MT5.
"""

from __future__ import annotations

import sys
import time
import tracemalloc
import numpy as np
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.trading_bot.backtester.historical_data import HistoricalDataLoader
import src.trading_bot.strategy.zone_detection as zd

# Save original functions
_orig_atr = zd._calculate_atr
_orig_dz = zd.detect_zones

# Counters
atr_calls = 0
atr_normal = 0
atr_fallback = 0
atr_null = 0

dz_calls = 0
dz_time = 0.0
dz_zones = []

def wrap_atr(highs, lows, closes, period=14):
    global atr_calls, atr_normal, atr_fallback, atr_null
    n = len(highs)
    result = _orig_atr(highs, lows, closes, period)
    if n == 0:
        atr_null += 1
    elif n < period + 1:
        atr_fallback += 1
    else:
        atr_normal += 1
    atr_calls += 1
    return result

def wrap_dz(*args, **kwargs):
    global dz_calls, dz_time, dz_zones
    start = time.perf_counter()
    result = _orig_dz(*args, **kwargs)
    dz_calls += 1
    dz_time += time.perf_counter() - start
    dz_zones.append(len(result.zones))
    return result

zd._calculate_atr = wrap_atr
zd.detect_zones = wrap_dz

# --- Load data ---
loader = HistoricalDataLoader(data_dir=Path(__file__).parent.parent.parent / "src" / "historical_data")
data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
total = len(data.candles)
print(f"Loaded XAUUSD_M15.csv: {total} candles")

# --- Profile at required indices ---
for idx in [100, 1000, 10000]:
    if idx >= total:
        break
    prefix = data.candles[:idx]
    highs = np.array([c.high for c in prefix], dtype=float)
    lows = np.array([c.low for c in prefix], dtype=float)
    opens = np.array([c.open for c in prefix], dtype=float)
    closes = np.array([c.close for c in prefix], dtype=float)

    tracemalloc.start()
    t0 = time.perf_counter()
    result = wrap_dz(highs, lows, opens, closes,
                     symbol='XAUUSD', timeframe='M15',
                     swing_lookback=5, min_swing_strength=0.0, atr_period=14)
    wall = time.perf_counter() - t0
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    print(f"\n--- detect_zones() at input size {idx:,} ({idx/total*100:.2f}% of dataset) ---")
    print(f"  detect_zones calls:      1")
    print(f"  _calculate_atr calls:    {atr_calls} (normal={atr_normal}, "
          f"fallback={atr_fallback}, null={atr_null})")
    print(f"  Runtime:                 {wall:.4f}s")
    print(f"  Peak memory:             {peak/1024/1024:.2f} MB")
    print(f"  Zones returned:          {len(result.zones)}")
    print(f"  ATR time share (est):    {atr_calls/idx*100:.0f} ATR calls per input element")

    # Reset counters for next measurement
    atr_calls = atr_normal = atr_fallback = atr_null = 0
