"""
ENG-8 Cross-Timeframe Data Loader Interface Implementation
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, List, Literal, NamedTuple, Optional

from trading_bot.backtester.historical_data import (
    HistoricalDataError,
    HistoricalDataLoader,
    InstrumentData,
    DataPoint,
)

TIMEFRAME_DURATION_MINUTES: Dict[str, int] = {
    "M15": 15,
    "H1": 60,
    "H4": 240,
}

VALID_ALIGNMENT_MODES = ("common_timeline", "highest_resolution")


class CandleArray(NamedTuple):
    """Array of candles for one timeframe."""
    candles: List[DataPoint]


class MultiTimeframeAlignmentError(HistoricalDataError):
    """Raised when multi-timeframe timelines cannot be aligned."""
    pass


class MultiTimeframeInstrumentData(NamedTuple):
    """Container for multi-timeframe candle data for one symbol."""
    symbol: str
    h4_candles: List[CandleArray]
    h1_candles: List[CandleArray]
    m15_candles: List[CandleArray]
    alignment_mode: Literal["common_timeline", "highest_resolution"]


def load_multi_timeframe_data(
    symbol: str,
    timeframes: List[str],
    csv_files: Dict[str, str],
    alignment_mode: str = "common_timeline",
    data_dir: str = "historical_data",
) -> MultiTimeframeInstrumentData:
    """Load OHLCV data for multiple timeframes of a single instrument."""
    loader = HistoricalDataLoader(data_dir=data_dir)
    resolved_timeframes = list(timeframes)
    requested_timeframes = set(resolved_timeframes)  # Track requested timeframes for alignment

    supported = set(TIMEFRAME_DURATION_MINUTES.keys())
    for tf in resolved_timeframes:
        if tf not in supported:
            raise ValueError("Unsupported timeframe '{0}'. Supported: {1}".format(tf, sorted(supported)))

    if alignment_mode not in VALID_ALIGNMENT_MODES:
        raise ValueError("Unsupported alignment_mode '{0}'. Use: {1}".format(alignment_mode, VALID_ALIGNMENT_MODES))

    instrument_data_map: Dict[str, InstrumentData] = {}

    for tf in resolved_timeframes:
        if tf not in csv_files:
            raise MultiTimeframeAlignmentError("No CSV filename for timeframe '{0}'".format(tf))
        csv_filename = csv_files[tf]
        try:
            data = loader.load_instrument_data(symbol, tf, csv_filename)
        except HistoricalDataError as e:
            # Translate timeframe mismatch errors to MultiTimeframeAlignmentError
            if "timeframe mismatch" in str(e).lower():
                raise MultiTimeframeAlignmentError(str(e)) from e
            raise HistoricalDataError("Failed to load {0} {1} from {2}: {3}".format(symbol, tf, csv_filename, e)) from e
        instrument_data_map[tf] = data

    if alignment_mode == "common_timeline":
        instrument_data_map = _align_common_timeline(instrument_data_map, requested_timeframes)

    return MultiTimeframeInstrumentData(
        symbol=symbol,
        h4_candles=_wrap_candles(instrument_data_map.get("H4")),
        h1_candles=_wrap_candles(instrument_data_map.get("H1")),
        m15_candles=_wrap_candles(instrument_data_map.get("M15")),
        alignment_mode=alignment_mode,
    )


def _wrap_candles(data: Optional[InstrumentData]) -> List[CandleArray]:
    """Wrap InstrumentData candles into a CandleArray."""
    if data is None or not data.candles:
        return []
    return [CandleArray(candles=list(data.candles))]


def _align_common_timeline(
    instrument_data_map: Dict[str, InstrumentData],
    requested_timeframes: Optional[set] = None,
) -> Dict[str, InstrumentData]:
    """Align all timeframes to the M15 timestamp grid.

    Walk each higher-timeframe candle list once with a pointer so that
    the total work is O(total candles) regardless of M15 count.

    Args:
        instrument_data_map: Map of timeframe -> InstrumentData
        requested_timeframes: Set of timeframes that were explicitly requested.
            If provided, a requested timeframe that is empty after truncation
            will raise an alignment error. If not provided, skips the check.
    """
    result = dict(instrument_data_map)
    m15_data = result.get("M15")
    if m15_data is None or not m15_data.candles:
        return result

    # The M15 candles are already sorted chronologically (loader guarantee).
    m15_candles = m15_data.candles
    m15_max_ts = m15_candles[-1].timestamp

    # Truncate H1 and H4 to not extend past the latest M15 candle (look-ahead prevention).
    for tf in ("H1", "H4"):
        data = result.get(tf)
        if data is None:
            continue
        # Walk once with a pointer to find the last candle not later than m15_max_ts.
        truncated: List[DataPoint] = []
        for candle in data.candles:
            if candle.timestamp <= m15_max_ts:
                truncated.append(candle)
            else:
                break  # candles are sorted; stop at first out-of-range
        # Update result with truncated data
        if len(truncated) != len(data.candles):
            result[tf] = data._replace(candles=truncated)

    # Validate that every M15 candle has a covering H1 and H4 candle.
    # Two-pointer walk: for each timeframe, advance the candle index monotonically.
    for tf in ("H1", "H4"):
        # First, check if this timeframe was requested but is now empty after truncation
        if requested_timeframes is not None and tf in requested_timeframes:
            data = result.get(tf)
            if data is None or not data.candles:
                raise MultiTimeframeAlignmentError(
                    "Cannot align: {0} missing or empty after truncation".format(tf)
                )
        # Skip timeframes that were not requested or are empty
        data = result.get(tf)
        if data is None or not data.candles:
            continue
        candles = data.candles
        # candles are sorted ascending; we walk them once forward.
        idx = 0
        n = len(candles)
        for m15_candle in m15_candles:
            decision_ts = m15_candle.timestamp
            # Advance idx until candle covers decision_ts.
            while idx < n and candles[idx].timestamp <= decision_ts:
                # Check if this candle covers decision_ts.
                # A candle of duration D covers decision_ts if start <= decision_ts < start + D
                duration = timedelta(minutes=TIMEFRAME_DURATION_MINUTES[tf])
                if decision_ts < candles[idx].timestamp + duration:
                    # Covered — move to next M15 candle (idx stays or advances naturally).
                    break
                idx += 1
            else:
                # Exhausted candles without finding coverage
                raise MultiTimeframeAlignmentError("No {0} covers M15 at {1}".format(tf, decision_ts.isoformat()))

    return result


def validate_multi_tf_data(data: MultiTimeframeInstrumentData, min_candles_per_tf: int = 1) -> tuple:
    """Validate multi-timeframe data meets minimum quality."""
    if not data:
        return False, "no data provided"
    for tf_name, candle_list in (("H4", data.h4_candles), ("H1", data.h1_candles), ("M15", data.m15_candles)):
        total = sum(len(ca.candles) for ca in candle_list) if candle_list else 0
        if total < min_candles_per_tf:
            return False, "{0}: only {1} candles (need >= {2})".format(tf_name, total, min_candles_per_tf)
    if data.alignment_mode not in VALID_ALIGNMENT_MODES:
        return False, "invalid alignment_mode: {0}".format(data.alignment_mode)
    return True, ""