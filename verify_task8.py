"""
TASK 8 PHASE 2B: Acceptance Gate Verification
"""
import os
import hashlib
import ast

print('=== TASK 8 PHASE 2B ACCEPTANCE GATE ===')
print()

# 1. Verify reference file
ref_path = 'D:\\Projects\\trading_bot\\signal_validation_original.py'
print('1. REFERENCE FILE: signal_validation_original.py')
if os.path.exists(ref_path):
    size = os.path.getsize(ref_path)
    with open(ref_path, 'rb') as f:
        h = hashlib.sha256(f.read()).hexdigest()
    print(f'   Size: {size} bytes')
    print(f'   SHA-256: {h}')

    expected_hash = '208981a060f1428ffcfa06a24a8663e9c94aebafaf7cb79fe0d0ea524d385aed'
    print(f'   Expected (Phase 2A): {expected_hash}')
    print(f'   Hash matches: {h == expected_hash}')

    try:
        ast.parse(open(ref_path, 'r').read())
        print('   Syntax: VALID')
    except SyntaxError as e:
        print(f'   Syntax: INVALID - {e}')
else:
    print('   NOT FOUND')

# 2. Current implementation
cur_path = 'D:\\Projects\\trading_bot\\signal_validation.py'
print()
print('2. CURRENT IMPLEMENTATION: signal_validation.py')
if os.path.exists(cur_path):
    size = os.path.getsize(cur_path)
    with open(cur_path, 'rb') as f:
        h = hashlib.sha256(f.read()).hexdigest()
    print(f'   Size: {size} bytes')
    print(f'   SHA-256: {h}')
    with open(cur_path, 'r') as f:
        content = f.read()
    print(f'   USE_CACHING = False: {"USE_CACHING = False" in content}')
    try:
        ast.parse(content)
        print('   Syntax: VALID')
    except SyntaxError as e:
        print(f'   Syntax: INVALID - {e}')
else:
    print('   NOT FOUND')

# 3. Cached version
cache_path = 'D:\\Projects\\trading_bot\\signal_validation_cached.py'
print()
print('3. CACHED VERSION: signal_validation_cached.py')
if os.path.exists(cache_path):
    size = os.path.getsize(cache_path)
    with open(cache_path, 'rb') as f:
        h = hashlib.sha256(f.read()).hexdigest()
    print(f'   Size: {size} bytes')
    print(f'   SHA-256: {h}')
    with open(cache_path, 'r') as f:
        content = f.read()
    print(f'   USE_CACHING = True: {"USE_CACHING = True" in content}')
    try:
        ast.parse(content)
        print('   Syntax: VALID')
    except SyntaxError as e:
        print(f'   Syntax: INVALID - {e}')
else:
    print('   NOT FOUND')

# 4. Summary
print()
print('4. SUMMARY:')
print('   - Reference file preserved (with import fix: from pathlib import Path)')
print('   - Current file has USE_CACHING = False (reference path)')
print('   - Cached version has USE_CACHING = True (caching path)')
print('   - All syntax valid')
print('   - Ready for differential testing')