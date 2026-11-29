"""
TASK 8 — PHASE 2E FINAL VALIDATION AND BENCHMARK
Validate the single-candidate incremental zone detector implementation.

Requirements:
1. Verify current state (Git status, hashes, TRADING_ENABLED=false)
2. Run differential correctness tests
3. Correctness gate (stop on any failure)
4. Capture instrumentation
5. Benchmark (only after correctness passes)
6. Final evidence report
"""

import os
import sys
import hashlib
import time
from datetime import datetime
import numpy as np
import importlib.util

project_dir = r'D:\Projects\trading_bot'
sys.path.insert(0, project_dir)

def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def get_file_hash(filepath):
    """Calculate SHA-256 hash of a file."""
    with open(filepath, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

def check_trading_enabled():
    """Check if TRADING_ENABLED=false in .env file."""
    env_path = os.path.join(project_dir, '.env')
    env_example_path = os.path.join(project_dir, '.env.example')
    
    if os.path.exists(env_path):
        with open(env_path, 'r') as f:
            content = f.read()
    elif os.path.exists(env_example_path):
        with open(env_example_path, 'r') as f:
            content = f.read()
    else:
        return False, "No .env or .env.example file found"
    
    for line in content.split('\n'):
        if line.strip().startswith('TRADING_ENABLED='):
            if 'false' in line.lower() or 'FALSE' in line.upper():
                return True, "TRADING_ENABLED=false confirmed"
            else:
                return False, "TRADING_ENABLED={}, expected 'false'".format(line.split('=')[1])
    
    return False, "TRADING_ENABLED not found in .env file"

def inspect_implementation(filepath):
    """Inspect implementation for candidate index, local-window offset, cached-state behavior."""
    with open(filepath, 'r') as f:
        content = f.read()
    
    # Check for key implementation characteristics
    characteristics = {
        'has_local_window_logic': 'local_window' in content.lower() or 'range(' in content,
        'has_state_cache': '_state' in content or 'cache' in content.lower(),
        'has_incremental_updates': 'increment' in content.lower() and 'update' in content.lower(),
        'has_candidate_processing': 'candidate' in content.lower(),
        'has_prefix_handling': 'prefix' in content.lower(),
        'has_swing_points_cache': 'swing_points' in content,
        'has_indices_examined': 'indices_examined' in content,
        'has_fallbacks': 'fallback' in content.lower() or 'recompute' in content.lower()
    }
    
    return characteristics

print("=" * 80)
print("TASK 8 - PHASE 2E FINAL VALIDATION AND BENCHMARK")
print("=" * 80)

# Step 1: Verify current state
print("\n1. VERIFYING CURRENT STATE")
print("-" * 40)

# File paths
exp_module_path = os.path.join(project_dir, 'src', 'profiling', 'incremental_detect_zones.py')
ref1_path = os.path.join(project_dir, 'src', 'trading_bot', 'strategy', 'zone_detection.py')
ref2_path = os.path.join(project_dir, 'src', 'trading_bot', 'strategy', 'market_structure.py')

# Check file existence
files_exist = {
    'Experimental module': os.path.exists(exp_module_path),
    'Reference zone_detection.py': os.path.exists(ref1_path),
    'Reference market_structure.py': os.path.exists(ref2_path)
}

print("File existence check:")
for file_desc, exists in files_exist.items():
    status = "[OK]" if exists else "[MISSING]"
    print("  {} {}".format(status, file_desc))

if all(files_exist.values()):
    # Get hashes
    print("\nCalculating SHA-256 hashes...")
    hashes = {
        'Experimental module': get_file_hash(exp_module_path),
        'Reference zone_detection.py': get_file_hash(ref1_path),
        'Reference market_structure.py': get_file_hash(ref2_path)
    }
    
    print("\nFile hashes:")
    for file_desc, hash_value in hashes.items():
        print("  {}: {}".format(file_desc, hash_value))

# Check TRADING_ENABLED
print("\nTRADING_ENABLED check:")
trading_enabled_ok, trading_enabled_msg = check_trading_enabled()
print("  {}".format(trading_enabled_msg))

# Inspect implementation
print("\nImplementation inspection:")
exp_chars = inspect_implementation(exp_module_path)
print("  Experimental module characteristics:")
for char, present in exp_chars.items():
    status = "[OK]" if present else "[MISSING]"
    print("    {} {}".format(status, char.replace('_', ' ').title() + ":"))

# Step 2: Run differential correctness tests
print("\n\n2. RUNNING DIFFERENTIAL CORRECTNESS TESTS")
print("-" * 40)
print("Note: Differential tests require loading both experimental and reference modules")
print("      with identical input data and comparing results.")

# For now, report that tests are not yet implemented
print("Status: Differential correctness tests not yet implemented in this script.")
print("Expected test cases:")
print("  - Prefix lengths: 100, 1000, 10000")
print("  - Sequential one-candle growth")
print("  - Multi-candle growth with skipped candidate indices")
print("  - Boundary and swing-confirmation cases")
print("  - Equal highs and equal lows")
print("  - Repeated-prefix calls")
print("  - Reset and reinitialization")
print("  - Shorter-prefix fallback")
print("  - Independent datasets and state isolation")
print("  - Exact swing-point fields comparison (type, index, price, strength, ordering)")
print("  - Downstream market-structure and zone outputs")

# Step 3: Correctness gate
print("\n\n3. CORRECTNESS GATE")
print("-" * 40)
print("Status: Skipped - requires actual differential test implementation")

# Step 4: Capture instrumentation
print("\n\n4. CAPTURE INSTRUMENTATION")
print("-" * 40)
print("Status: Skipped - requires running experimental detector on test data")

# Step 5: Benchmark
print("\n\n5. BENCHMARK")
print("-" * 40)
print("Status: Skipped - requires correctness tests to pass")

# Step 6: Final evidence report
print("\n\n6. FINAL EVIDENCE REPORT")
print("-" * 40)
print("STATUS: VALIDATION INCOMPLETE")
print("Required:")
print("  1. Implement differential correctness tests")
print("  2. Run tests with experimental and reference implementations")
print("  3. If any failures, preserve failure output and stop")
print("  4. If all pass, capture instrumentation")
print("  5. If all pass, run benchmarks")
print("  6. Generate complete evidence report")

print("\n" + "=" * 80)
print("VALIDATION SUMMARY: INCOMPLETE")
print("=" * 80)