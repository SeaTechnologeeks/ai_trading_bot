"""
TASK 8 — PHASE 2B: Differential Equivalence Test (FIXED PATH)
Compares cached implementation vs reference on XAUUSD_M15 with strict equality checks.
Uses correct data directory: src\historical_data
"""
import sys
import os
import importlib.util
import hashlib
from datetime import datetime, timezone

project_dir = r'D:\Projects\trading_bot'
sys.path.insert(0, project_dir)
os.chdir(project_dir)

def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def extract_signals(module):
    """Extract validation signals from module state."""
    signals = []
    for name in dir(module):
        obj = getattr(module, name)
        if isinstance(obj, list):
            for item in obj:
                if hasattr(item, '_fields') and item._fields == module.ValidationSignal._fields:
                    signals.append(item)
    return signals

# --- Load both implementations ---
# Reference: signal_validation_original.py (must keep USE_CACHING=False)
ref_module = load_module('signal_validation_original.py', 'signal_validation_original')

# Cached: signal_validation_cached.py (USE_CACHING=True)
cached_module = load_module('signal_validation_cached.py', 'signal_validation_cached')

print('=== DIFFERENTIAL EQUIVALENCE TEST (FIXED PATH) ===')
print(f'Reference hash: {hashlib.sha256(open("signal_validation_original.py","rb").read()).hexdigest()}')
print(f'Cached hash:    {hashlib.sha256(open("signal_validation_cached.py","rb").read()).hexdigest()}')
print()

# Run reference first
print('Running reference implementation (USE_CACHING=False)...')
ref_validator = ref_module.HistoricalSignalValidator()
# Fix the data directory to point to src\historical_data
ref_validator.historical_loader.data_dir = os.path.join(project_dir, 'src', 'historical_data')
ref_validator.run_validation(['XAUUSD'], ['M15'])
ref_signals = extract_signals(ref_module)
print(f'Reference signals: {len(ref_signals)}')

# Run cached second
print('Running cached implementation (USE_CACHING=True)...')
cached_validator = cached_module.HistoricalSignalValidator()
# Fix the data directory to point to src\historical_data
cached_validator.historical_loader.data_dir = os.path.join(project_dir, 'src', 'historical_data')
cached_validator.run_validation(['XAUUSD'], ['M15'])
cached_signals = extract_signals(cached_module)
print(f'Cached signals: {len(cached_signals)}')
print()

# Compare
print('=== COMPARISON ===')
if len(ref_signals) != len(cached_signals):
    print(f'FAIL: Signal count mismatch - reference: {len(ref_signals)}, cached: {len(cached_signals)}')
else:
    print(f'Signal count matches: {len(ref_signals)}')
    all_match = True
    for i, (ref, cached) in enumerate(zip(ref_signals, cached_signals)):
        if ref != cached:
            print(f'MISMATCH at signal {i}:')
            print(f'  Reference: {ref}')
            print(f'  Cached:    {cached}')
            all_match = False
    if all_match:
        print('ALL SIGNALS MATCH EXACTLY')
    else:
        print('DIFFERENCES FOUND')

print()
print('=== TEST COMPLETE ===')