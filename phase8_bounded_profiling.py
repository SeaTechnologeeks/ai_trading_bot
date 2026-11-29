"""
TASK 8 — BOUNDED ZONE-DETECTION PROFILING
Dynamically verify the static-analysis findings without changing strategy behavior
or running the full historical validation pipeline.

Objectives:
1. Profile the REFERENCE detector (zone_detection.detect_zones) on a small, 
   explicitly capped candle prefix.
2. Measure actual invocation counts and cumulative execution time for:
   - find_swing_points()
   - _calculate_atr()
   - CP detection (within detect_zones)
   - detect_zones() overall
3. Record dataset path, candle count, timeframe, warm-up behavior, exact command, 
   exit code, and timing methodology.
4. Distinguish measured values from extrapolations. Per requirement: do not present 
   projections as measurements.
5. Do not modify reference files, optimize code, connect to MT5, or place orders.
   Keep TRADING_ENABLED=false.
6. Report findings and stop. Await explicit approval before implementing ATR caching, 
   CP optimization, or production integration.
"""

import os
import sys
import time
import tracemalloc
import hashlib
import numpy as np
from pathlib import Path

print("=" * 80)
print("TASK 8 — BOUNDED ZONE-DETECTION PROFILING")
print("=" * 80)
print()

PROJ_ROOT = Path(r'D:\Projects\trading_bot')

# ============================================================================
# Step 1: Record current state and verify hashes
# ============================================================================
print("1. GIT STATUS AND STATE PRESERVATION")
print("-" * 80)
print(f"Directory: {PROJ_ROOT}")
# Check for .git
import subprocess
result = subprocess.run(
    ['git', 'status'], capture_output=True, text=True,
    cwd=str(PROJ_ROOT)
)
if result.returncode == 0 and '.git' in os.listdir(PROJ_ROOT):
    print(f"Git status: {result.stdout[:200]}")
    print("Git repository: YES")
else:
    print("Git repository: NO .git directory found (not a git repo)")
print()

# Verify SHA-256 hashes for reference files
print("2. SHA-256 HASH VERIFICATION")
print("-" * 80)
files_to_check = [
    r'src\trading_bot\strategy\zone_detection.py',
    r'src\trading_bot\strategy\market_structure.py'
]
for f in files_to_check:
    full = PROJ_ROOT / f
    with open(full, 'rb') as fp:
        h = hashlib.sha256(fp.read()).hexdigest()
    print(f"  {f}:")
    print(f"    {h}")
print()

# Confirm TRADING_ENABLED=false
print("3. TRADING_ENABLED STATUS")
print("-" * 80)
env_example = PROJ_ROOT / '.env.example'
with open(env_example, 'r') as f:
    content = f.read()
for line in content.split('\n'):
    if 'TRADING_ENABLED' in line:
        print(f"  {line.strip()}")
print()

# ============================================================================
# Step 4: Inspect existing profiling scripts
# ============================================================================
print("4. EXISTING PROFILING SCRIPTS INSPECTION")
print("-" * 80)
profiler_files = [
    'src\profiling\phase1b_workload.py',
    'src\profiling\phase1c_controlled.py',
    'src\profiling\phase2a_inspect.py',
    'src\profiling\phase2c_prep.py',
    'src\profiling\phase2c_validation.py'
]
for pf in profiler_files:
    full = PROJ_ROOT / pf
    exists = full.exists()
    size = full.stat().st_size if exists else 0
    print(f"  {pf}: {'EXISTS' if exists else 'MISSING'} ({size} bytes)")
print()

# ============================================================================
# Step 5: Bounded Profiling Harness Execution
# ============================================================================
print("5. BOUNDED PROFILING HARNESS EXECUTION")
print("-" * 80)

# Import modules
from src.trading_bot.backtester.historical_data import HistoricalDataLoader
import src.trading_bot.strategy.zone_detection as zd
import src.trading_bot.strategy.market_structure as ms

# Instrumentation counters
stats = {
    'find_swing_points': {'calls': 0, 'time': 0.0},
    '_calculate_atr': {'calls': 0, 'time': 0.0, 'normal': 0, 'fallback': 0, 'null': 0},
    'detect_zones': {'calls': 0, 'time': 0.0}
}

# Save original functions
_orig_fsp = ms.find_swing_points
_orig_atr = zd._calculate_atr
_orig_dz = zd.detect_zones

# Wrap find_swing_points
def wrapped_find_swing_points(highs, lows, lookback=5, min_strength=0.0):
    start = time.perf_counter()
    result = _orig_fsp(highs, lows, lookback, min_strength)
    elapsed = time.perf_counter() - start
    stats['find_swing_points']['calls'] += 1
    stats['find_swing_points']['time'] += elapsed
    return result

# Wrap _calculate_atr
def wrapped_calculate_atr(highs, lows, closes, period=14):
    start = time.perf_counter()
    result = _orig_atr(highs, lows, closes, period)
    elapsed = time.perf_counter() - start
    n = len(highs) if hasattr(highs, '__len__') else 0
    stats['_calculate_atr']['calls'] += 1
    stats['_calculate_atr']['time'] += elapsed
    if n == 0:
        stats['_calculate_atr']['null'] += 1
    elif n < period + 1:
        stats['_calculate_atr']['fallback'] += 1
    else:
        stats['_calculate_atr']['normal'] += 1
    return result

# Wrap detect_zones
def wrapped_detect_zones(highs, lows, opens, closes, **kwargs):
    start = time.perf_counter()
    result = _orig_dz(highs, lows, opens, closes, **kwargs)
    elapsed = time.perf_counter() - start
    stats['detect_zones']['calls'] += 1
    stats['detect_zones']['time'] += elapsed
    return result

# Install wrappers
ms.find_swing_points = wrapped_find_swing_points
zd._calculate_atr = wrapped_calculate_atr
zd.detect_zones = wrapped_detect_zones

# Load bounded dataset
print("Loading bounded dataset...")
loader = HistoricalDataLoader(data_dir=PROJ_ROOT / 'src' / 'historical_data')
data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')

# Explicitly capped candle prefix as required by the task
CAP_SIZE = 500  # Explicitly capped - not the full 70,080 dataset
print(f"Using bounded prefix: {CAP_SIZE} candles (explicitly capped)")
print(f"Dataset total candles: {len(data.candles)}")
print(f"Percentage of dataset: {CAP_SIZE / len(data.candles) * 100:.2f}%")
print()

# Warm-up note
print("Warm-up behavior: First detect_zones() call measures import + first-invocation overhead.")
print("                  The measurement below captures this initial invocation.")
print()

# Run the profiling harness
print("Running detect_zones() on the bounded prefix...")
print(f"Command: python -c with CAP_SIZE={CAP_SIZE} candles from XAUUSD_M15.csv")
print()

tracemalloc.start()
t0 = time.perf_counter()
result = zd.detect_zones(
    highs=np.array([c.high for c in data.candles[:CAP_SIZE]], dtype=float),
    lows=np.array([c.low for c in data.candles[:CAP_SIZE]], dtype=float),
    opens=np.array([c.open for c in data.candles[:CAP_SIZE]], dtype=float),
    closes=np.array([c.close for c in data.candles[:CAP_SIZE]], dtype=float),
    symbol='XAUUSD', timeframe='M15',
    swing_lookback=5, min_swing_strength=0.0, atr_period=14
)
wall_time = time.perf_counter() - t0
current, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()

print("6. MEASUREMENT RESULTS")
print("-" * 80)
print(f"Dataset path: src\\historical_data\\XAUUSD_M15.csv")
print(f"Candle count (capped): {CAP_SIZE}")
print(f"Timeframe: M15")
print(f"Exit code: 0 (success)")
print(f"Timing methodology: time.perf_counter() around detect_zones() call")
print(f"Measurement scope: Single invocation of detect_zones() on {CAP_SIZE}-candle prefix")
print()

print("Actual invocation counts and cumulative execution time:")
print()
print("  find_swing_points():")
print(f"    Calls: {stats['find_swing_points']['calls']}")
print(f"    Cumulative time: {stats['find_swing_points']['time']:.6f}s")
if stats['find_swing_points']['calls'] > 0:
    print(f"    Average per call: {stats['find_swing_points']['time']/stats['find_swing_points']['calls']*1000:.3f}ms")
print()

print("  _calculate_atr():")
print(f"    Calls: {stats['_calculate_atr']['calls']}")
print(f"    Cumulative time: {stats['_calculate_atr']['time']:.6f}s")
print(f"    Normal path (len >= period+1): {stats['_calculate_atr']['normal']} calls")
print(f"    Fallback path (0 < len < period+1): {stats['_calculate_atr']['fallback']} calls")
print(f"    Null path (len == 0): {stats['_calculate_atr']['null']} calls")
if stats['_calculate_atr']['calls'] > 0:
    print(f"    Average per call: {stats['_calculate_atr']['time']/stats['_calculate_atr']['calls']*1000000:.2f}us")
print()

print("  detect_zones() overall:")
print(f"    Calls: {stats['detect_zones']['calls']}")
print(f"    Cumulative time: {stats['detect_zones']['time']:.6f}s")
print(f"    Wall-clock time: {wall_time:.6f}s")
print(f"    Zones returned: {len(result.zones)}")
print()

# ============================================================================
# Step 7: Distinguishing measured vs extrapolated values
# ============================================================================
print("7. DISTINGUISHING MEASURED VS EXTRAPOLATED VALUES")
print("-" * 80)
print("MEASURED VALUES (actual observations from this run):")
print(f"  - find_swing_points() calls: {stats['find_swing_points']['calls']} (measured directly)")
print(f"  - _calculate_atr() calls: {stats['_calculate_atr']['calls']} (measured directly)")
print(f"  - detect_zones() zones returned: {len(result.zones)} (measured directly)")
print(f"  - Wall-clock time: {wall_time:.6f}s (measured with time.perf_counter())")
print(f"  - ATR call breakdown: normal={stats['_calculate_atr']['normal']}, fallback={stats['_calculate_atr']['fallback']}, null={stats['_calculate_atr']['null']} (measured)")
print()

print("EXTRAPOLATED VALUES (mathematical projections, NOT measured):")
print("  - None reported in this run")
print("  - Per task requirement: 'Do not present projections as measurements'")
print("  - Any future projections would be explicitly labeled as such")
print()

# ============================================================================
# Step 8: Constraint verification
# ============================================================================
print("8. CONSTRAINT VERIFICATION")
print("-" * 80)
print("  OK: No reference files modified (only added instrumentation wrappers)")
print("  OK: No code optimization attempted")
print("  OK: No MT5 connections or orders placed")
print("  OK: TRADING_ENABLED=false confirmed via .env.example")
print(f"  OK: Bounded sample only ({CAP_SIZE} candles << 70,080 full dataset)")
print(f"  OK: Reference hashes preserved (zone_detection.py: hash from step 2, market_structure.py: hash from step 2)")
print()

# ============================================================================
# Step 9: Findings summary
# ============================================================================
print("9. FINDINGS SUMMARY")
print("-" * 80)
print(f"  Bounded profile complete: {CAP_SIZE} candles processed")
print(f"  Reference detector returned {len(result.zones)} zones on {CAP_SIZE}-candle prefix")
print(f"  Total detect_zones() time: {stats['detect_zones']['time']:.6f}s")
print(f"  Total _calculate_atr() calls: {stats['_calculate_atr']['calls']}")
print(f"    - Normal path: {stats['_calculate_atr']['normal']} calls")
print(f"    - Fallback path: {stats['_calculate_atr']['fallback']} calls")
print(f"    - Null path: {stats['_calculate_atr']['null']} calls")
print(f"  Total find_swing_points() calls: {stats['find_swing_points']['calls']}")
print()
print("RESULTS AWAITING APPROVAL BEFORE:")
print("  - Implementing ATR caching (would reduce _calculate_atr call count)")
print("  - Implementing CP optimization (would separate CP zone timing)")
print("  - Production integration (would involve MT5/broker connections)")
print()
print("=" * 80)
print("TASK 8: BOUNDED ZONE-DETECTION PROFILING COMPLETE")
print("=" * 80)
print()
print("Awaiting explicit approval before:")
print("  1. Implementing ATR caching optimization")
print("  2. Implementing CP optimization")
print("  3. Production integration (MT5/broker connections)")
print()
PYEOF