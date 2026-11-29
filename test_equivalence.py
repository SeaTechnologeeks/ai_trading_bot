#!/usr/bin/env python
"""
Comprehensive A/B Equivalence Test Suite for find_swing_points() optimization.

Compares the ORIGINAL implementation (market_structure_original.py) against
the OPTIMIZED implementation (market_structure.py) on XAUUSD H4, H1, M15.

CRITICAL: Since SwingPoint enums are defined in different modules, comparisons
are done by string name to avoid enum identity mismatches.
"""

import os
import sys
import time
import json
import tracemalloc
from pathlib import Path

import numpy as np

sys.path.insert(0, r'D:\Projects\trading_bot')

# Import original (reference) implementation
from src.trading_bot.strategy.market_structure_original import (
    find_swing_points as find_swing_points_orig,
    get_market_structure as get_market_structure_orig,
    SwingPoint as SwingPoint_orig
)

# Import optimized (current) implementation
from src.trading_bot.strategy.market_structure import (
    find_swing_points as find_swing_points_opt,
    get_market_structure as get_market_structure_opt,
    SwingPoint as SwingPoint_opt,
)


def load_csv_data(filepath: str) -> tuple:
    """Load high and low prices from CSV file."""
    data = np.genfromtxt(filepath, delimiter=',', skip_header=1, usecols=(4, 5))
    highs = data[:, 0]
    lows = data[:, 1]
    return highs, lows


def swing_point_to_dict(sp):
    """Convert swing point to comparable dict (handles enum from different modules)."""
    return {
        'index': sp.index,
        'price': float(sp.price),
        'swing_type': sp.swing_type.name,  # Compare by name string
        'strength': float(sp.strength),
    }


def market_structure_to_dict(ms):
    """Convert MarketStructure to comparable dict."""
    return {
        'direction': ms.direction.name if ms.direction else None,
        'higher_highs': ms.higher_highs,
        'higher_lows': ms.higher_lows,
        'lower_highs': ms.lower_highs,
        'lower_lows': ms.lower_lows,
        'consolidation': ms.consolidation,
        'consolidation_threshold': ms.consolidation_threshold,
    }


def compare_median_values(highs, lows, lookback=5):
    """Compare every median value between original and optimized."""
    window_size = 2 * lookback + 1
    from numpy.lib.stride_tricks import sliding_window_view

    # Original: compute each median individually
    original_medians_lows = []
    original_medians_highs = []
    for i in range(lookback, len(highs) - lookback):
        median_low = np.median(lows[i-lookback:i+lookback+1])
        median_high = np.median(highs[i-lookback:i+lookback+1])
        original_medians_lows.append(median_low)
        original_medians_highs.append(median_high)
    original_medians_lows = np.array(original_medians_lows)
    original_medians_highs = np.array(original_medians_highs)

    # Optimized: vectorized via sliding_window_view
    windows_lows = sliding_window_view(lows, window_shape=window_size)
    windows_highs = sliding_window_view(highs, window_shape=window_size)
    optimized_medians_lows = np.median(windows_lows, axis=1)
    optimized_medians_highs = np.median(windows_highs, axis=1)

    # Comparison
    lows_exact = np.array_equal(original_medians_lows, optimized_medians_lows)
    highs_exact = np.array_equal(original_medians_highs, optimized_medians_highs)

    if not lows_exact:
        lows_max_diff = float(np.max(np.abs(original_medians_lows - optimized_medians_lows)))
    else:
        lows_max_diff = 0.0

    if not highs_exact:
        highs_max_diff = float(np.max(np.abs(original_medians_highs - optimized_medians_highs)))
    else:
        highs_max_diff = 0.0

    return {
        'lows_exact_equal': bool(lows_exact),
        'highs_exact_equal': bool(highs_exact),
        'lows_max_diff': lows_max_diff,
        'highs_max_diff': highs_max_diff,
        'total_comparisons': len(original_medians_lows)
    }


def test_one_dataset(name, filepath, lookback=5, min_strength=0.0):
    """Run full A/B equivalence test on one dataset."""
    print(f"\n{'='*60}")
    print(f"Testing: {name}")
    print(f"{'='*60}")

    highs, lows = load_csv_data(filepath)
    print(f"Candles: {len(highs)}, Lookback: {lookback}, Window size: {2*lookback+1}")

    # Median value comparison
    median_results = compare_median_values(highs, lows, lookback)
    print(f"\nMedian Values:")
    print(f"  Lows exact equality: {median_results['lows_exact_equal']}")
    print(f"  Highs exact equality: {median_results['highs_exact_equal']}")
    if not median_results['lows_exact_equal']:
        print(f"  Lows max diff: {median_results['lows_max_diff']:.2e}")
    if not median_results['highs_exact_equal']:
        print(f"  Highs max diff: {median_results['highs_max_diff']:.2e}")

    # Swing point comparison
    orig_sp = find_swing_points_orig(highs, lows, lookback, min_strength)
    opt_sp = find_swing_points_opt(highs, lows, lookback, min_strength)

    print(f"\nSwing Points:")
    print(f"  Original count: {len(orig_sp)}")
    print(f"  Optimized count: {len(opt_sp)}")

    counts_match = len(orig_sp) == len(opt_sp)
    print(f"  Counts match: {counts_match}")

    all_match = True
    mismatches = []

    for idx, (orig, opt) in enumerate(zip(orig_sp, opt_sp)):
        o = swing_point_to_dict(orig)
        p = swing_point_to_dict(opt)
        if o != p:
            all_match = False
            diff_fields = [k for k in o if o[k] != p[k]]
            mismatches.append(f"Mismatch at {idx}: {diff_fields} orig={o} opt={p}")

    print(f"  All points match: {all_match}")
    if mismatches:
        print(f"  First 5 mismatches:")
        for m in mismatches[:5]:
            print(f"    {m}")

    # MarketStructure comparison
    orig_ms = get_market_structure_orig(highs, lows, lookback, 3.0, min_strength)
    opt_ms = get_market_structure_opt(highs, lows, lookback, 3.0, min_strength)

    print(f"\nMarketStructure:")
    o_ms = market_structure_to_dict(orig_ms)
    p_ms = market_structure_to_dict(opt_ms)
    ms_matches = {}
    for k in o_ms:
        ms_matches[k] = o_ms[k] == p_ms[k]
        print(f"  {k} match: {ms_matches[k]}")

    ms_all_match = all(ms_matches.values())

    fully_equivalent = (median_results['lows_exact_equal'] and
                        median_results['highs_exact_equal'] and
                        counts_match and all_match and ms_all_match)

    print(f"\n{'='*60}")
    print(f"FULL EQUIVALENCE: {'PASSED' if fully_equivalent else 'FAILED'}")
    print(f"{'='*60}")

    return {
        'dataset': name,
        'candles': len(highs),
        'median_results': median_results,
        'swing_point_count_match': counts_match,
        'swing_points_original': len(orig_sp),
        'swing_points_optimized': len(opt_sp),
        'swing_point_mismatches': mismatches[:5],
        'market_structure_matches': ms_matches,
        'fully_equivalent': fully_equivalent,
        'stop_flag': not fully_equivalent
    }


def benchmark_runtime(name, filepath, lookback=5, min_strength=0.0, iterations=3):
    """Benchmark original vs optimized runtime."""
    highs, lows = load_csv_data(filepath)

    # Warm up
    find_swing_points_orig(highs, lows, lookback, min_strength)
    find_swing_points_opt(highs, lows, lookback, min_strength)

    # Benchmark original
    original_times = []
    for _ in range(iterations):
        start = time.perf_counter()
        find_swing_points_orig(highs, lows, lookback, min_strength)
        end = time.perf_counter()
        original_times.append(end - start)

    # Benchmark optimized
    optimized_times = []
    for _ in range(iterations):
        start = time.perf_counter()
        find_swing_points_opt(highs, lows, lookback, min_strength)
        end = time.perf_counter()
        optimized_times.append(end - start)

    original_avg = np.mean(original_times)
    optimized_avg = np.mean(optimized_times)
    speedup = original_avg / optimized_avg if optimized_avg > 0 else 0

    print(f"\nRuntime Benchmark ({iterations} iterations):")
    print(f"  Original avg: {original_avg*1000:.2f} ms")
    print(f"  Optimized avg: {optimized_avg*1000:.2f} ms")
    print(f"  Speedup: {speedup:.2f}x")

    return {
        'original_avg_ms': float(original_avg * 1000),
        'optimized_avg_ms': float(optimized_avg * 1000),
        'speedup': float(speedup)
    }


def benchmark_memory(name, filepath, lookback=5, min_strength=0.0):
    """Benchmark memory usage."""
    highs, lows = load_csv_data(filepath)

    tracemalloc.start()
    find_swing_points_orig(highs, lows, lookback, min_strength)
    _, peak_orig = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    tracemalloc.start()
    find_swing_points_opt(highs, lows, lookback, min_strength)
    _, peak_opt = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print(f"\nMemory Usage:")
    print(f"  Original peak: {peak_orig / 1024:.2f} KB")
    print(f"  Optimized peak: {peak_opt / 1024:.2f} KB")

    return {
        'original_peak_kb': peak_orig / 1024,
        'optimized_peak_kb': peak_opt / 1024
    }


def main():
    """Run full equivalence test suite."""
    data_dir = Path(r'D:\Projects\trading_bot\src\historical_data')

    datasets = [
        ('XAUUSD_H4', 'XAUUSD_H4.csv'),
        ('XAUUSD_H1', 'XAUUSD_H1.csv'),
        ('XAUUSD_M15', 'XAUUSD_M15.csv'),
    ]

    results = {}
    stop_flag = False

    for name, filename in datasets:
        filepath = data_dir / filename
        if not filepath.exists():
            print(f"WARNING: {filepath} not found, skipping")
            results[name] = {'error': 'file not found'}
            continue

        result = test_one_dataset(name, str(filepath))
        results[name] = {
            'median': result['median_results'],
            'swing_points': {
                'count_match': result['swing_point_count_match'],
                'original_count': result['swing_points_original'],
                'optimized_count': result['swing_points_optimized'],
                'fully_equivalent': result['fully_equivalent']
            },
            'market_structure': result['market_structure_matches'],
            'fully_equivalent': result['fully_equivalent']
        }

        if result['stop_flag']:
            stop_flag = True
            print(f"\nSTOPPING: {name} failed equivalence test")
            break

        results[name]['benchmark'] = benchmark_runtime(name, str(filepath))
        results[name]['memory'] = benchmark_memory(name, str(filepath))

    output_path = Path(r'D:\Projects\trading_bot\equivalence_results.json')
    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2, default=str)

    print(f"\n{'='*60}")
    print(f"FINAL SUMMARY")
    print(f"{'='*60}")
    print(f"Results saved to: {output_path}")

    all_passed = all(r.get('fully_equivalent', False) for r in results.values())
    print(f"All equivalence tests: {'PASSED' if all_passed else 'FAILED'}")

    if stop_flag:
        print("\nSTOP FLAG RAISED")

    return results, stop_flag


if __name__ == '__main__':
    results, stop_flag = main()
    sys.exit(1 if stop_flag else 0)