"""
Tests for ENG-8: Cross-Timeframe Data Loader Interface.

Coverage matrix (10 scenarios):
1. Valid inputs -- all three timeframes returned with correct shapes.
2. Empty datasets -- error when CSV yields no usable candles.
3. Duplicates -- duplicate timestamps deduplicated (existing loader contract).
4. Out-of-order timestamps -- chronological ordering enforced.
5. Invalid timestamps -- parse failure surfaced as error.
6. Inconsistent timeframe identity -- mismatch detected and rejected.
7. Deterministic output -- two runs produce identical structures.
8. H4 candle-close boundaries -- coverage validated at H4 boundaries.
9. Look-ahead prevention -- no future candle exposed in common_timeline mode.
10. Contract errors -- unsupported TF / alignment mode / missing mapping.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from trading_bot.backtester.historical_data import HistoricalDataError
from trading_bot.backtester.multi_tf_loader import (
    CandleArray,
    MultiTimeframeAlignmentError,
    MultiTimeframeInstrumentData,
    load_multi_timeframe_data,
    validate_multi_tf_data,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "src" / "historical_data"

CSV_HEADER = "timestamp,symbol,timeframe,open,high,low,close,volume\n"


def _csv_map(symbol):
    return {
        "H4": "{0}_H4.csv".format(symbol),
        "H1": "{0}_H1.csv".format(symbol),
        "M15": "{0}_M15.csv".format(symbol),
    }


def _load_real(symbol="EURUSD", alignment_mode="common_timeline"):
    return load_multi_timeframe_data(
        symbol=symbol,
        timeframes=["H4", "H1", "M15"],
        csv_files=_csv_map(symbol),
        alignment_mode=alignment_mode,
        data_dir=str(DATA_DIR),
    )


def _write_csv(path, rows, symbol="TEST", timeframe="M15"):
    lines = [CSV_HEADER]
    for ts, o, h, l, c, v in rows:
        lines.append("{0},{1},{2},{3},{4},{5},{6},{7}\n".format(
            ts, symbol, timeframe, o, h, l, c, v))
    path.write_text("".join(lines), encoding="utf-8")
    return path


BASE = datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc)


def _m15_rows(count, start=BASE):
    rows = []
    for i in range(count):
        ts = start + timedelta(minutes=15 * i)
        rows.append((ts.isoformat(), 100.0, 101.0, 99.0, 100.5, 1000))
    return rows


def _h1_rows(count, start=BASE):
    rows = []
    for i in range(count):
        ts = start + timedelta(minutes=60 * i)
        rows.append((ts.isoformat(), 100.0, 101.0, 99.0, 100.5, 1000))
    return rows


def _h4_rows(count, start=BASE):
    rows = []
    for i in range(count):
        ts = start + timedelta(minutes=240 * i)
        rows.append((ts.isoformat(), 100.0, 101.0, 99.0, 100.5, 1000))
    return rows


# --- Test 1: Valid inputs ---

def test_load_multi_tf_returns_all_three_timeframes():
    """All three timeframes present, non-empty and chronologically ordered."""
    data = _load_real("EURUSD")
    assert isinstance(data, MultiTimeframeInstrumentData)
    assert data.symbol == "EURUSD"
    assert data.alignment_mode == "common_timeline"
    for name, arr in (
        ("H4", data.h4_candles),
        ("H1", data.h1_candles),
        ("M15", data.m15_candles),
    ):
        assert len(arr) == 1
        assert isinstance(arr[0], CandleArray)
        assert len(arr[0].candles) > 0
        assert arr[0].candles[0].timestamp < arr[0].candles[-1].timestamp


def test_validate_multi_tf_data_passes_for_real_data():
    """validate_multi_tf_data accepts well-formed loaded data."""
    data = _load_real("EURUSD")
    ok, reason = validate_multi_tf_data(data, min_candles_per_tf=10)
    assert ok is True, "validation failed: {0}".format(reason)
    assert reason == ""


def test_all_symbols_load_successfully():
    """Every symbol with M15 data loads and aligns without error."""
    symbols = sorted({p.stem.rsplit("_", 1)[0] for p in DATA_DIR.glob("*_M15.csv")})
    assert symbols, "no sample data found"
    for symbol in symbols:
        data = _load_real(symbol)
        assert data.symbol == symbol
        assert len(data.m15_candles[0].candles) > 0


# --- Test 2: Empty datasets ---

def test_load_multi_tf_empty_csv_raises(tmp_path):
    """A CSV with no valid rows raises HistoricalDataError."""
    empty = tmp_path / "EMPTY_M15.csv"
    empty.write_text(CSV_HEADER, encoding="utf-8")
    with pytest.raises(HistoricalDataError):
        load_multi_timeframe_data(
            symbol="TEST",
            timeframes=["M15"],
            csv_files={"M15": "EMPTY_M15.csv"},
            data_dir=str(tmp_path),
        )


def test_load_multi_tf_missing_file_raises(tmp_path):
    """A missing CSV raises HistoricalDataError with a descriptive message."""
    with pytest.raises(HistoricalDataError) as exc:
        load_multi_timeframe_data(
            symbol="TEST",
            timeframes=["M15"],
            csv_files={"M15": "NOPE.csv"},
            data_dir=str(tmp_path),
        )
    assert "not found" in str(exc.value).lower()


# --- Test 3: Duplicates ---

def test_duplicate_timestamps_deduplicated(tmp_path):
    """Duplicate timestamps collapse to one candle (existing loader contract)."""
    rows = _m15_rows(5)
    rows_with_dupes = rows + [rows[2], rows[0]]
    _write_csv(tmp_path / "DUP_M15.csv", rows_with_dupes)
    data = load_multi_timeframe_data(
        symbol="TEST",
        timeframes=["M15"],
        csv_files={"M15": "DUP_M15.csv"},
        data_dir=str(tmp_path),
    )
    candles = data.m15_candles[0].candles
    timestamps = [c.timestamp for c in candles]
    assert len(timestamps) == len(set(timestamps))
    assert len(candles) == 5


# --- Test 4: Out-of-order ---

def test_out_of_order_rows_are_sorted_chronologically(tmp_path):
    """Rows supplied in reverse order are returned oldest-first."""
    rows = list(reversed(_m15_rows(6)))
    _write_csv(tmp_path / "OOO_M15.csv", rows)
    data = load_multi_timeframe_data(
        symbol="TEST",
        timeframes=["M15"],
        csv_files={"M15": "OOO_M15.csv"},
        data_dir=str(tmp_path),
    )
    candles = data.m15_candles[0].candles
    assert len(candles) == 6
    for i in range(1, len(candles)):
        assert candles[i - 1].timestamp < candles[i].timestamp


def test_chronological_ordering_enforced_for_all_timeframes():
    """Every real timeframe list is sorted oldest-first."""
    data = _load_real("EURUSD")
    for name, arr in (
        ("H4", data.h4_candles),
        ("H1", data.h1_candles),
        ("M15", data.m15_candles),
    ):
        candles = arr[0].candles
        for i in range(1, len(candles)):
            assert candles[i - 1].timestamp <= candles[i].timestamp, (
                "{0} not sorted at index {1}".format(name, i)
            )


# --- Test 5: Invalid timestamps ---

def test_invalid_timestamp_rows_are_rejected(tmp_path):
    """Rows with unparseable timestamps are skipped; valid rows survive."""
    rows = _m15_rows(4)
    bad = ("not-a-timestamp", 100.0, 101.0, 99.0, 100.5, 1000)
    _write_csv(tmp_path / "BADTS_M15.csv", [rows[0], bad, rows[1], rows[2]])
    data = load_multi_timeframe_data(
        symbol="TEST",
        timeframes=["M15"],
        csv_files={"M15": "BADTS_M15.csv"},
        data_dir=str(tmp_path),
    )
    candles = data.m15_candles[0].candles
    assert len(candles) == 3, "invalid timestamp row should be skipped"


def test_all_rows_invalid_raises(tmp_path):
    """A CSV where every timestamp is invalid raises HistoricalDataError."""
    bad_rows = [
        ("garbage", 100.0, 101.0, 99.0, 100.5, 1000),
        ("also-bad", 100.0, 101.0, 99.0, 100.5, 1000),
    ]
    _write_csv(tmp_path / "ALLBAD_M15.csv", bad_rows)
    with pytest.raises(HistoricalDataError):
        load_multi_timeframe_data(
            symbol="TEST",
            timeframes=["M15"],
            csv_files={"M15": "ALLBAD_M15.csv"},
            data_dir=str(tmp_path),
        )


# --- Test 6: Inconsistent timeframe identity ---

def test_timeframe_identity_mismatch_raises(tmp_path):
    """A CSV whose rows carry a different timeframe is rejected."""
    _write_csv(tmp_path / "X_M15.csv", _h1_rows(5), timeframe="H1")
    with pytest.raises(MultiTimeframeAlignmentError) as exc:
        load_multi_timeframe_data(
            symbol="TEST",
            timeframes=["M15"],
            csv_files={"M15": "X_M15.csv"},
            data_dir=str(tmp_path),
        )
    assert "timeframe mismatch" in str(exc.value).lower()


# --- Test 7: Deterministic output ---

def test_deterministic_output_two_runs_identical():
    """Two consecutive loads with identical inputs produce identical structures."""
    d1 = _load_real("EURUSD")
    d2 = _load_real("EURUSD")
    assert d1.symbol == d2.symbol
    assert d1.alignment_mode == d2.alignment_mode
    for name, a1, a2 in (
        ("H4", d1.h4_candles, d2.h4_candles),
        ("H1", d1.h1_candles, d2.h1_candles),
        ("M15", d1.m15_candles, d2.m15_candles),
    ):
        assert len(a1) == len(a2)
        c1, c2 = a1[0].candles, a2[0].candles
        assert len(c1) == len(c2)
        for x, y in zip(c1, c2):
            assert x.timestamp == y.timestamp
            assert (x.open, x.high, x.low, x.close, x.volume) == (
                y.open, y.high, y.low, y.close, y.volume
            )


# --- Test 8: H4 candle-close boundaries ---

def test_h4_coverage_validated_at_every_m15_candle(tmp_path):
    """Every M15 candle must be covered by an H1 and an H4 candle."""
    _write_csv(tmp_path / "CV_M15.csv", _m15_rows(20), timeframe="M15")
    _write_csv(tmp_path / "CV_H1.csv", _h1_rows(5), timeframe="H1")
    _write_csv(tmp_path / "CV_H4.csv", _h4_rows(2), timeframe="H4")
    data = load_multi_timeframe_data(
        symbol="TEST",
        timeframes=["H4", "H1", "M15"],
        csv_files={"H4": "CV_H4.csv", "H1": "CV_H1.csv", "M15": "CV_M15.csv"},
        alignment_mode="common_timeline",
        data_dir=str(tmp_path),
    )
    m15 = data.m15_candles[0].candles
    h1 = data.h1_candles[0].candles
    h4 = data.h4_candles[0].candles

    def covers(candles, minutes, ts):
        return any(
            c.timestamp <= ts < c.timestamp + timedelta(minutes=minutes)
            for c in candles
        )

    for candle in m15:
        ts = candle.timestamp
        assert covers(h1, 60, ts), "no H1 coverage at {0}".format(ts)
        assert covers(h4, 240, ts), "no H4 coverage at {0}".format(ts)


def test_missing_h4_coverage_raises_alignment_error(tmp_path):
    """A gap in H4 coverage at an M15 decision point raises an alignment error."""
    _write_csv(tmp_path / "GAP_M15.csv", _m15_rows(4))
    _write_csv(tmp_path / "GAP_H1.csv", _h1_rows(4))
    _write_csv(
        tmp_path / "GAP_H4.csv",
        _h4_rows(1, start=BASE + timedelta(hours=8)),
    )
    with pytest.raises(MultiTimeframeAlignmentError):
        load_multi_timeframe_data(
            symbol="TEST",
            timeframes=["H4", "H1", "M15"],
            csv_files={"H4": "GAP_H4.csv", "H1": "GAP_H1.csv", "M15": "GAP_M15.csv"},
            alignment_mode="common_timeline",
            data_dir=str(tmp_path),
        )


def test_h4_boundary_candle_present(tmp_path):
    """The H4 candle starting at the next 4-hour boundary exists."""
    _write_csv(tmp_path / "B_M15.csv", _m15_rows(20), timeframe="M15")
    _write_csv(tmp_path / "B_H1.csv", _h1_rows(5), timeframe="H1")
    _write_csv(tmp_path / "B_H4.csv", _h4_rows(2), timeframe="H4")
    data = load_multi_timeframe_data(
        symbol="TEST",
        timeframes=["H4", "H1", "M15"],
        csv_files={"H4": "B_H4.csv", "H1": "B_H1.csv", "M15": "B_M15.csv"},
        data_dir=str(tmp_path),
    )
    h4_timestamps = [c.timestamp for c in data.h4_candles[0].candles]
    assert BASE + timedelta(hours=4) in h4_timestamps


# --- Test 9: Look-ahead prevention ---

def test_look_ahead_prevention_common_timeline(tmp_path):
    """H1/H4 candles beyond the last M15 candle are truncated away."""
    _write_csv(tmp_path / "LA_M15.csv", _m15_rows(4), timeframe="M15")
    _write_csv(tmp_path / "LA_H1.csv", _h1_rows(5), timeframe="H1")
    _write_csv(tmp_path / "LA_H4.csv", _h4_rows(2), timeframe="H4")
    data = load_multi_timeframe_data(
        symbol="TEST",
        timeframes=["H4", "H1", "M15"],
        csv_files={"H4": "LA_H4.csv", "H1": "LA_H1.csv", "M15": "LA_M15.csv"},
        alignment_mode="common_timeline",
        data_dir=str(tmp_path),
    )
    m15_max = data.m15_candles[0].candles[-1].timestamp
    for name, arr in (("H4", data.h4_candles), ("H1", data.h1_candles)):
        for candle in arr[0].candles:
            assert candle.timestamp <= m15_max, (
                "{0} exposes future candle: {1} > {2}".format(
                    name, candle.timestamp, m15_max
                )
            )


def test_look_ahead_prevention_on_real_data():
    """Real project data passes the look-ahead assertion in common_timeline mode."""
    data = _load_real("EURUSD", alignment_mode="common_timeline")
    m15_max = data.m15_candles[0].candles[-1].timestamp
    for name, arr in (("H4", data.h4_candles), ("H1", data.h1_candles)):
        for candle in arr[0].candles:
            assert candle.timestamp <= m15_max, (
                "{0} exposes a future candle relative to the M15 range".format(name)
            )


def test_highest_resolution_keeps_native_timestamps():
    """highest_resolution mode does not truncate higher timeframes."""
    data = _load_real("EURUSD", alignment_mode="highest_resolution")
    assert data.alignment_mode == "highest_resolution"
    for name, arr in (
        ("H4", data.h4_candles),
        ("H1", data.h1_candles),
        ("M15", data.m15_candles),
    ):
        assert len(arr) == 1
        assert len(arr[0].candles) > 0


# --- Test 10: Contract errors ---

def test_unsupported_timeframe_raises_value_error():
    """An unsupported timeframe is rejected with a clear message."""
    with pytest.raises(ValueError, match="Unsupported timeframe"):
        load_multi_timeframe_data(
            symbol="EURUSD",
            timeframes=["D1"],
            csv_files={"D1": "EURUSD_D1.csv"},
            data_dir=str(DATA_DIR),
        )


def test_unsupported_alignment_mode_raises():
    """An invalid alignment mode is rejected with a clear message."""
    with pytest.raises(ValueError, match="Unsupported alignment_mode"):
        load_multi_timeframe_data(
            symbol="EURUSD",
            timeframes=["H4", "H1", "M15"],
            csv_files=_csv_map("EURUSD"),
            alignment_mode="invalid_mode",
            data_dir=str(DATA_DIR),
        )


def test_missing_csv_file_in_mapping_raises():
    """A timeframe absent from the csv_files mapping is rejected."""
    with pytest.raises(MultiTimeframeAlignmentError, match="No CSV filename"):
        load_multi_timeframe_data(
            symbol="EURUSD",
            timeframes=["H4", "H1", "M15"],
            csv_files={"H4": "EURUSD_H4.csv"},
            data_dir=str(DATA_DIR),
        )


def test_single_timeframe_load_is_supported(tmp_path):
    """Loading a single timeframe is allowed and returns a valid container."""
    _write_csv(tmp_path / "ONE_M15.csv", _m15_rows(5))
    data = load_multi_timeframe_data(
        symbol="TEST",
        timeframes=["M15"],
        csv_files={"M15": "ONE_M15.csv"},
        data_dir=str(tmp_path),
    )
    assert len(data.m15_candles) == 1
    assert data.h4_candles == []
    assert data.h1_candles == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
