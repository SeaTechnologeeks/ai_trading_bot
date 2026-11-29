#!/usr/bin/env python3
"""
Task 8 -- Phase 1B: Profile the REAL detect_zones() workload.

This is a TEMPORARY, ISOLATED profiling harness. It does NOT modify production code.
It imports the real production modules and runs a bounded slice of the exact
signal_validation.py inner loop (detect_zones once per candle with growing prefix).

It does the following:
  1. Monkey-patches zone_detection.detect_zones and zone_detection._calculate_atr
     to count invocations, distinguish normal/fallback ATR paths, and measure time.
  2. Replicates the signal_validation.py workload loop on a BOUNDED sample of
     XAUUSD_M15.csv (not the full 70,080-candle validation).
  3. Uses cProfile for cumulative/exclusive timing of all functions.
  4. Uses tracemalloc for peak memory with overhead disclosed.

Inputs (must match exactly between reference and cached runs):
  - Same data_dir, same instrument, same timeframe, same bounded sample.
  - detect_zones receives identical input arrays in both paths.
"""

from __future__ import annotations

import sys
import time
import tracemalloc
import cProfile
import pstats
import io
import functools
from pathlib import Path

# Project root: D:\Projects\trading_bot
PROJ_ROOT = Path(r"D:\Projects\trading_bot")
sys.path.insert(0, str(PROJ_ROOT))

from src.trading_bot.backtester.historical_data import HistoricalDataLoader, DataPoint, InstrumentData
from src.trading_bot.strategy.zone_detection import detect_zones, _calculate_atr
import numpy as np


# ---------------------------------------------------------------------------
# PROFILING WRAPPERS (instrumentation only -- not production code)
# ---------------------------------------------------------------------------

class ATRStats:
    """Collect _calculate_atr call statistics."""
    def __init__(self):
        self.total_calls = 0
        self.normal_calls = 0      # len(highs) >= period + 1
        self.fallback_calls = 0    # len(highs) < period + 1, 0 < len(highs)
        self.null_calls = 0        # len(highs) == 0 -> returns 0.0
        self.normal_path_time = 0.0
        self.fallback_path_time = 0.0
        self.null_path_time = 0.0
        self.call_stack_sizes = []
        self.input_sizes = []

    def record(self, highs_len: int, period: int, elapsed: float, is_normal: bool) -> None:
        self.total_calls += 1
        self.input_sizes.append(highs_len)
        self.call_stack_sizes.append(highs_len)
        if highs_len == 0:
            self.null_calls += 1
            self.null_path_time += elapsed
        elif highs_len < period + 1:
            self.fallback_calls += 1
            self.fallback_path_time += elapsed
        else:
            self.normal_calls += 1
            self.normal_path_time += elapsed

    def report(self) -> None:
        total = self.total_calls or 1
        print(f"  _calculate_atr()  total_calls={self.total_calls}")
        print(f"    normal path  (len(highs) >= period+1): {self.normal_calls} ({self.normal_calls/total*100:.1f}%)")
        print(f"    fallback path(np.mean(highs-lows)):   {self.fallback_calls} ({self.fallback_calls/total*100:.1f}%)")
        print(f"    null path  (len(highs)==0 -> 0.0):    {self.null_calls} ({self.null_calls/total*100:.1f}%)")
        print(f"    ATR total time:  {self.normal_path_time + self.fallback_path_time + self.null_path_time:.4f}s")
        print(f"    ATR normal time: {self.normal_path_time:.4f}s")
        print(f"    ATR fallback time: {self.fallback_path_time:.4f}s")
        print(f"    ATR null time:   {self.null_path_time:.4f}s")
        if self.input_sizes:
            print(f"    ATR input-size stats: min={min(self.input_sizes)}, max={max(self.input_sizes)}, "
                  f"mean={np.mean(self.input_sizes):.1f}")


class DetectZonesStats:
    """Collect detect_zones() call statistics."""
    def __init__(self):
        self.total_calls = 0
        self.cumulative_time = 0.0
        self.internal_atr_time = 0.0
        self.other_time = 0.0
        self.zones_seen = []

    def record(self, elapsed: float, zones: int, atr_time: float) -> None:
        self.total_calls += 1
        self.cumulative_time += elapsed
        self.internal_atr_time += atr_time
        self.other_time += elapsed - atr_time
        self.zones_seen.append(zones)

    def report(self) -> None:
        print(f"  detect_zones()  total_calls={self.total_calls}")
        print(f"    cumulative time in detect_zones: {self.cumulative_time:.4f}s")
        print(f"    cumulative time in _calculate_atr (inside detect_zones): {self.internal_atr_time:.4f}s")
        print(f"    cumulative time elsewhere in detect_zones: {self.other_time:.4f}s")
        print(f"    detect_zones time share in ATR: {self.internal_atr_time / self.cumulative_time * 100:.1f}%")
        print(f"    zones returned per call: min={min(self.zones_seen)}, max={max(self.zones_seen)}, "
              f"mean={np.mean(self.zones_seen):.1f}, total={sum(self.zones_seen)}")


# Function-level instrumentation
_atr_stats = ATRStats()
_dz_stats = DetectZonesStats()


def instrument_calculate_atr(original: callable) -> callable:
    @functools.wraps(original)
    def wrapped(highs, lows, closes, period=14) -> float:
        # Record input size BEFORE slicing so we know the caller's slice size
        highs_len = len(highs)
        start = time.perf_counter()
        try:
            result = original(highs, lows, closes, period)
            elapsed = time.perf_counter() - start
            is_normal = highs_len >= period + 1
            _atr_stats.record(highs_len, period, elapsed, is_normal)
            return result
        except Exception:
            elapsed = time.perf_counter() - start
            _atr_stats.record(highs_len, period, elapsed, False)
            raise

    return wrapped


def instrument_detect_zones(original: callable) -> callable:
    @functools.wraps(original)
    def wrapped(*args, **kwargs) -> object:
        start = time.perf_counter()
        result = original(*args, **kwargs)
        elapsed = time.perf_counter() - start
        zones_count = len(result.zones)
        _dz_stats.record(elapsed, zones_count, _atr_stats.normal_path_time +
                         _atr_stats.fallback_path_time + _atr_stats.null_path_time)
        return result

    return wrapped


def install_instrumentation() -> None:
    """Patch the production module functions in-place. This is profiling instrumentation only."""
    import src.trading_bot.strategy.zone_detection as zd
    zd._calculate_atr = instrument_calculate_atr(zd._calculate_atr)
    zd.detect_zones = instrument_detect_zones(zd.detect_zones)
    # Re-export through the module namespace so any consumer of the module gets the
    # instrumented versions (keeps reference-and-cached runs comparable).


# ---------------------------------------------------------------------------
# WORKLOAD EXECUTION
# ---------------------------------------------------------------------------

def build_price_arrays(candles: list[DataPoint]) -> tuple[np.ndarray, ...]:
    highs = np.empty(len(candles), dtype=float)
    lows = np.empty(len(candles), dtype=float)
    opens = np.empty(len(candles), dtype=float)
    closes = np.empty(len(candles), dtype=float)
    for i, c in enumerate(candles):
        highs[i] = c.high
        lows[i] = c.low
        opens[i] = c.open
        closes[i] = c.close
    return highs, lows, opens, closes


def run_reference_workload(instrument_data: InstrumentData, sample_n: int) -> None:
    """Replicates the signal_validation.py inner loop on a bounded sample."""
    candles = instrument_data.candles[:sample_n]
    for idx in range(sample_n):
        prefix = candles[:idx + 1]
        highs, lows, opens, closes = build_price_arrays(prefix)
        detect_zones(highs, lows, opens, closes, symbol="XAUUSD", timeframe="M15",
                     swing_lookback=5, min_swing_strength=0.0, atr_period=14)


def main():
    sample_n = 1000
    print("=" * 72)
    print("Task 8 -- Phase 1B: Real detect_zones() workload profile")
    print("=" * 72)

    # ---- Setup: load bounded data ----
    loader = HistoricalDataLoader(data_dir=PROJ_ROOT / "src" / "historical_data")
    instrument_data = loader.load_instrument_data("XAUUSD", "M15", "XAUUSD_M15.csv")
    total_candles = len(instrument_data.candles)
    print(f"Data: XAUUSD_M15.csv, total candles={total_candles}, sample={sample_n} "
          f"({sample_n / total_candles * 100:.2f}%)")

    install_instrumentation()

    # ---- Memory baseline (before workload, overhead disclosed) ----
    tracemalloc.start()
    baseline_current, baseline_peak = tracemalloc.get_traced_memory()

    # ---- Run profiling with cProfile on the full bounded workload ----
    # This captures cumulative/exclusive timing for all functions.
    profiler = cProfile.Profile()
    profiler.enable()

    t0 = time.perf_counter()
    run_reference_workload(instrument_data, sample_n)
    wall_time = time.perf_counter() - t0
    profiler.disable()

    current_after_workload, peak_after_workload = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # ---- Report: raw counters ----
    print("\n=== RAW MEASUREMENTS (bounded sample, sample_n=%d) ===" % sample_n)
    print(f"Total detect_zones() invocations : { _dz_stats.total_calls}")
    _atr_stats.report()
    _dz_stats.report()
    print(f"Wall-clock time (all detect_zones calls): {wall_time:.2f}s")
    print(f"Mean detect_zones time per call    : {wall_time / sample_n:.5f}s")

    # ---- Memory ----
    print(f"\n=== MEMORY (tracemalloc, overhead disclosed) ===")
    overhead = baseline_current
    net_alloc = peak_after_workload - baseline_peak
    print(f"  tracemalloc overhead (baseline): {overhead / 1024:.2f} KB")
    print(f"  peak memory after workload     : {peak_after_workload / 1024:.2f} MB")
    print(f"  net memory attributable to workload: {net_alloc / 1024:.2f} MB")

    # ---- cProfile report (cumulative / exclusive time) ----
    print(f"\n=== cPROFILE: CUMULATIVE/EXCLUSIVE TIME (sample_n={sample_n}) ===")
    stream = io.StringIO()
    ps = pstats.Stats(profiler, stream=stream)
    ps.sort_stats("cumulative")
    ps.print_stats(40)
    print(stream.getvalue())

    # ---- Overlap / repeated-prefix analysis ----
    print(f"\n=== REPEATED-PREFIX ANALYSIS ===")
    print(f"  detect_zones is called sample_n={sample_n} times with inputs of length 1..{sample_n}")
    print(f"  Total input elements scanned = 1+2+...+{sample_n} = {sample_n * (sample_n + 1) // 2:,}")
    print(f"  Repeated scans of early candles = (sample_n-1) + (sample_n-2) + ... "
          f"= {(sample_n-1) * sample_n // 2:,} (O(n^2) prefix growth)")
    print(f"  This is the structural source of the O(n^2) profile growth observed in Phase 1.")

    # ---- Project to full dataset (THEORETICAL ESTIMATE ONLY -- not measured) ----
    print(f"\n=== PROJECTION TO FULL 70,080-CANDLE DATASET (THEORETICAL -- NOT MEASURED) ===")
    ratio = total_candles / sample_n
    print(f"  If the same workload ran on all {total_candles} candles (n^2 scaling), "
          f"time would scale ~{ratio**2:.0f}x the measured wall time.")
    print(f"  Projected full-set wall time (estimate only): {wall_time * ratio ** 2 / 3600:.1f} hours")
    print(f"  Projected _calculate_atr calls (estimate only): "
          f"{ _atr_stats.total_calls * ratio ** 2:,.0f}")
    print(f"  NOTE: This projection is a mathematical extrapolation of the n=1000 measurement. "
          f"The full validation was NOT run.")


if __name__ == "__main__":
    main()
