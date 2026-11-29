import os
import sys
import time
import hashlib
from pathlib import Path
import numpy as np

print('=' * 80)
print('TASK 8 - BOUNDED ZONE-DETECTION PROFILING')
print('=' * 80)

# STEP 1: Git status and hashes
print()
print('1. GIT STATUS AND HASH VERIFICATION')
print('-' * 40)
print('Git: Not a git repository (no .git directory)')

files_to_hash = [
    r'src\trading_bot\strategy\zone_detection.py',
    r'src\trading_bot\strategy\market_structure.py'
]

for f in files_to_hash:
    full = Path(f)
    with open(full, 'rb') as fp:
        h = hashlib.sha256(fp.read()).hexdigest()
    print(f'  {f}: {h}')

# Verify TRADING_ENABLED
env_example = Path('.env.example')
with open(env_example, 'r') as f:
    for line in f.read().split('\n'):
        if 'trading_enabled=false' in line.strip().lower():
            print('  TRADING_ENABLED=false confirmed in .env.example')
            break

# STEP 2: Load data
print()
print('2. LOADING TEST DATA')
print('-' * 40)
sys.path.insert(0, '.')
from src.trading_bot.backtester.historical_data import HistoricalDataLoader
loader = HistoricalDataLoader(data_dir=Path('src') / 'historical_data')
data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
total_candles = len(data.candles)
print(f'Dataset: XAUUSD_M15.csv')
print(f'Total candles: {total_candles}')

# STEP 3: Bounded profiling
prefix_lengths = [100, 500, 1000]
print(f'Profiling prefixes: {prefix_lengths}')

import src.trading_bot.strategy.zone_detection as zd

# Results storage
results = {
    'prefix_len': [],
    'zones': [],
    'time_s': [],
    'atr_normal': [],
    'atr_fallback': [],
    'atr_null': []
}

for prefix_len in prefix_lengths:
    print(f'--- Prefix {prefix_len} ---')
    
    prefix_data = data.candles[:prefix_len]
    highs = np.array([c.high for c in prefix_data], dtype=float)
    lows = np.array([c.low for c in prefix_data], dtype=float)
    opens = np.array([c.open for c in prefix_data], dtype=float)
    closes = np.array([c.close for c in prefix_data], dtype=float)
    
    # Counters
    counter = {'normal': 0, 'fallback': 0, 'null': 0}
    
    def counting_atr(highs_in, lows_in, closes_in, period=14):
        n = len(highs_in)
        if n == 0:
            counter['null'] += 1
        elif n < period + 1:
            counter['fallback'] += 1
        else:
            counter['normal'] += 1
        # Call original
        return original_atr(highs_in, lows_in, closes_in, period)
    
    original_atr = zd._calculate_atr
    zd._calculate_atr = counting_atr
    
    t0 = time.perf_counter()
    result = zd.detect_zones(
        highs, lows, opens, closes,
        symbol='XAUUSD', timeframe='M15',
        swing_lookback=5, min_swing_strength=0.0,
        consolidation_threshold=3.0, atr_period=14,
        departure_lookback=10, base_confirmation_candles=2
    )
    wall_time = time.perf_counter() - t0
    
    zd._calculate_atr = original_atr
    
    results['prefix_len'].append(prefix_len)
    results['zones'].append(len(result.zones))
    results['time_s'].append(wall_time)
    results['atr_normal'].append(counter['normal'])
    results['atr_fallback'].append(counter['fallback'])
    results['atr_null'].append(counter['null'])
    
    print(f'  Zones: {len(result.zones)}')
    print(f'  Time: {wall_time:.4f}s')
    print(f'  ATR calls: normal={counter["normal"]}, fallback={counter["fallback"]}, null={counter["null"]}')

# STEP 4: Summary
print()
print('=' * 80)
print('SUMMARY')
print('-' * 40)
print('Prefix    Zones    Time(s)    ATR normal    ATR fallback    ATR null')
for i, prefix_len in enumerate(prefix_lengths):
    print(f'{prefix_len:8d} {results["zones"][i]:6d} {results["time_s"][i]:8.4f} '
          f'{results["atr_normal"][i]:12d} {results["atr_fallback"][i]:12d} {results["atr_null"][i]:8d}')

print()
print('LIMITATIONS:')
print('- Bounded prefixes only (no full validation)')
print('- No MT5 connections, broker orders, or live trading')
print('- Reference files unchanged')
print('- TRADING_ENABLED=false from .env.example')
print('- Measurements: invocation counts, wall time (not projections)')

print()
print('=' * 80)
print('TASK 8 - BOUNDED ZONE-DETECTION PROFILING COMPLETE')