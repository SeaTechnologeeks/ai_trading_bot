"""
TASK 8 — Phase 2B Acceptance Gate: Fix __future__ import ordering issue

The reference file has `USE_CACHING = False` before `from __future__ import annotations`,
which is a syntax error in Python (future imports must come before other statements).

This script moves `from __future__ import annotations` to the correct position
(after the docstring, before all other imports).
"""
import os

def fix_future_import(filepath):
    with open(filepath, 'r') as f:
        content = f.read()
    
    lines = content.split('\n')
    
    # Find the module docstring end
    doc_end = 0
    if content.startswith('"""'):
        # Find closing docstring
        end_idx = content.find('"""', 3)
        if end_idx != -1:
            # Find the line after the closing docstring
            doc_end = content[:end_idx+3].count('\n')
    
    # Find USE_CACHING line
    usecaching_line = None
    future_import_line = None
    for i, line in enumerate(lines):
        if 'USE_CACHING = ' in line and not line.strip().startswith('#'):
            usecaching_line = i
        if 'from __future__ import annotations' in line:
            future_import_line = i
    
    print(f'File: {os.path.basename(filepath)}')
    print(f'Docstring ends at line: {doc_end}')
    print(f'USE_CACHING line: {usecaching_line}')
    print(f'__future__ import line: {future_import_line}')
    
    if usecaching_line is not None and future_import_line is not None:
        # Swap: move USE_CACHING to after the future import
        # Actually, move the future import to before USE_CACHING
        if usecaching_line < future_import_line:
            # Future import needs to come before USE_CACHING
            usecaching_content = lines[usecaching_line]
            future_import_content = lines[future_import_line]
            
            # Remove the future import line
            lines.pop(future_import_line)
            # Insert it before the USE_CACHING line (which may have shifted by 1)
            usecaching_idx = usecaching_line
            lines.insert(usecaching_idx, future_import_content)
            
            # Also add the USE_CACHING comment + line if needed
            # Actually, the USE_CACHING is already there, we just need to swap the import
            
            new_content = '\n'.join(lines)
            with open(filepath, 'w') as f:
                f.write(new_content)
            print('  FIXED: Moved __future__ import before USE_CACHING')
        else:
            print('  NOT NEEDED: __future__ is already before USE_CACHING')

if __name__ == '__main__':
    files = [
        'D:\\Projects\\trading_bot\\signal_validation_original.py',
        'D:\\Projects\\trading_bot\\signal_validation_cached.py',
    ]
    
    for f in files:
        if os.path.exists(f):
            fix_future_import(f)
            print()
