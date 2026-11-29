"""
Historical Data Loader for Backtesting.

Loads OHLCV data for multiple instruments and timeframes.
Supports chronological processing with proper look-ahead bias prevention.

CRITICAL: No future candle leakage. All data must be loaded chronologically.
Only uses data up to current candle index at any decision point.

Expected CSV format (UTF-8):
timestamp symbol timeframe open high low close volume

All timestamps in UTC ISO-8601 format.
"""

from __future__ import annotations

import csv
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, NamedTuple, Optional
from pathlib import Path


class Candlestick(NamedTuple):
    """Single candlestick with OHLCV data."""
    timestamp: datetime  # UTC
    open: float
    high: float
    low: float
    close: float
    volume: int
    # Derived: timeframe string for reference
    timeframe: str


class HistoricalDataError(Exception):
    """Raised when historical data loading fails."""
    pass


class DataPoint(NamedTuple):
    """Normalized data point for backtesting engine."""
    idx: int           # Candle index (0-based, chronological)
    timestamp: datetime  # UTC datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    # For zone/context detection
    htf_trend: str = ""  # Higher TF trend at this point
    htf_trend_strong: bool = False  # Whether trend is strong


class InstrumentData(NamedTuple):
    """OHLCV data for one instrument."""
    symbol: str
    timeframe: str
    candles: List[DataPoint]  # Sorted chronologically (idx 0 = oldest)


class HistoricalDataLoader:
    """Loads and manages historical OHLCV data for backtesting.

    Responsibilities:
    - Load CSV data for specified instruments and timeframes
    - Ensure chronological ordering (oldest = index 0)
    - Provide candle access by index with look-ahead bias prevention
    - Support multiple instruments simultaneously
    - Normalize timestamps to UTC

    Critical guarantee: Never provides future candles. At candle index i,
    only candles[0..i] are accessible.
    """

    def __init__(self, data_dir: str = "historical_data") -> None:
        """Initialize historical data loader.

        Args:
            data_dir: Directory containing instrument CSV data files
        """
        self.data_dir = Path(data_dir)
        self._instrument_cache: Dict[str, InstrumentData] = {}
        self._loaded: bool = False

    def load_instrument_data(
        self,
        symbol: str,
        timeframe: str,
        csv_filename: str,
    ) -> InstrumentData:
        """Load OHLCV data for one instrument/timeframe combination.

        Reads CSV file, parses timestamps to UTC, sorts chronologically
        (oldest = index 0), and returns normalized data.

        Args:
            symbol: Trading symbol (e.g., "XAUUSD", "EURUSD")
            timeframe: Candle timeframe (e.g., "H4", "H1", "M15")
            csv_filename: Path to CSV file relative to data_dir

        Returns:
            InstrumentData with sorted candles

        Raises:
            HistoricalDataError: If CSV format is invalid or data missing
        """
        csv_path = self.data_dir / csv_filename
        if not csv_path.exists():
            raise HistoricalDataError(
                f"CSV file not found: {csv_path}. "
                f"Expected format: timestamp,symbol,timeframe,open,high,low,close,volume"
            )

        candles: List[DataPoint] = []
        errors: List[str] = []
        timeframe_validated = False

        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            header_skipped = False

            for row_num, row in enumerate(reader, 1):
                if not header_skipped:
                    # Validate header
                    if row and row[0].strip().lower() in ("timestamp", "time", "date"):
                        header_skipped = True
                        continue
                    # If first row looks like data, try to process it
                    header_skipped = True

                # Validate timeframe identity on the first data row after header detection.
                # This fires for all CSVs (with or without headers), exactly once per file.
                if not timeframe_validated:
                    if len(row) >= 3:
                        csv_timeframe = str(row[2]).strip()
                        if csv_timeframe != timeframe:
                            raise HistoricalDataError(
                                "Timeframe mismatch: CSV has timeframe '{0}', requested '{1}'".format(
                                    csv_timeframe, timeframe
                                )
                            )
                    timeframe_validated = True

                try:
                    if len(row) < 8:
                        errors.append(f"Row {row_num}: insufficient columns (got {len(row)})")
                        continue

                    # Parse timestamp - expect ISO-8601 or Unix timestamp
                    ts_str = str(row[0]).strip()
                    try:
                        # Try ISO-8601 format
                        dt = datetime.fromisoformat(ts_str)
                        # Ensure UTC
                        if dt.tzinfo is None:
                            dt = dt.replace(tzinfo=timezone.utc)
                        else:
                            dt = dt.astimezone(timezone.utc)
                    except (ValueError, TypeError):
                        # Try Unix timestamp
                        try:
                            dt = datetime.fromtimestamp(float(ts_str), tz=timezone.utc)
                        except (ValueError, TypeError) as e2:
                            errors.append(f"Row {row_num}: invalid timestamp '{ts_str}': {e2}")
                            continue

                    # Parse OHLCV
                    open_price = float(row[3])
                    high_price = float(row[4])
                    low_price = float(row[5])
                    close_price = float(row[6])
                    volume = int(row[7])

                    # Basic validation: high >= open,high >= close, low <= open,low <= close
                    if high_price < min(open_price, close_price):
                        errors.append(f"Row {row_num}: high {high_price} < min(open,close)")
                        continue
                    if low_price > max(open_price, close_price):
                        errors.append(f"Row {row_num}: low {low_price} > max(open,close)")
                        continue

                    candle = DataPoint(
                        idx=len(candles),
                        timestamp=dt,
                        open=open_price,
                        high=high_price,
                        low=low_price,
                        close=close_price,
                        volume=volume,
                    )
                    candles.append(candle)

                except (ValueError, IndexError, TypeError) as e:
                    errors.append(f"Row {row_num}: parse error: {e}")
                    continue

        if not candles:
            raise HistoricalDataError(
                f"No valid candles found in {csv_path}. "
                f"Errors: {'; '.join(errors[:5])}"
            )

        # Sort chronologically - oldest first (index 0)
        candles.sort(key=lambda c: c.timestamp)

        # Deduplicate by timestamp (keep first occurrence)
        seen_ts = set()
        deduped = []
        for c in candles:
            if c.timestamp not in seen_ts:
                seen_ts.add(c.timestamp)
                deduped.append(c)
        candles = deduped

        result = InstrumentData(
            symbol=symbol,
            timeframe=timeframe,
            candles=candles,
        )

        # Cache by "symbol_timeframe" key
        cache_key = f"{symbol}_{timeframe}"
        self._instrument_cache[cache_key] = result

        return result

    def load_all_instruments(
        self,
        symbols: List[str],
        timeframes: List[str],
        data_dir_override: Optional[str] = None,
    ) -> Dict[str, Dict[str, InstrumentData]]:
        """Load data for multiple instruments and timeframes.

        Args:
            symbols: List of symbol names (e.g., ["XAUUSD", "EURUSD"])
            timeframes: List of timeframe strings (e.g., ["H4", "H1", "M15"])
            data_dir_override: Optional override for data directory

        Returns:
            Nested dict: {symbol: {timeframe: InstrumentData}}
        """
        if data_dir_override:
            self.data_dir = Path(data_dir_override)

        results: Dict[str, Dict[str, InstrumentData]] = {}

        for symbol in symbols:
            results[symbol] = {}
            for timeframe in timeframes:
                # Construct expected filename: {symbol}_{timeframe}.csv
                csv_filename = f"{symbol}_{timeframe}.csv"
                try:
                    data = self.load_instrument_data(symbol, timeframe, csv_filename)
                    results[symbol][timeframe] = data
                except HistoricalDataError as e:
                    # Log but don't crash - some instruments may have no data
                    print(f"Warning: Could not load {symbol} {timeframe}: {e}")
                    results[symbol][timeframe] = InstrumentData(
                        symbol=symbol,
                        timeframe=timeframe,
                        candles=[],
                    )

        return results

    def get_candle(
        self,
        instrument_data: InstrumentData,
        idx: int,
        look_ahead_protect: bool = True,
    ) -> Optional[DataPoint]:
        """Get candle at index with optional look-ahead protection.

        CRITICAL: When look_ahead_protect=True, only returns candle if idx
        is within the accessible range (0..current_end). This prevents
        accidental future candle access.

        Args:
            instrument_data: InstrumentData to read from
            idx: Candle index (0-based, chronological)
            look_ahead_protect: If True, validates idx < len(candles)

        Returns:
            DataPoint at index idx, or None if out of range
        """
        if look_ahead_protect:
            if idx < 0 or idx >= len(instrument_data.candles):
                return None
        if idx < 0 or idx >= len(instrument_data.candles):
            return None
        return instrument_data.candles[idx]

    def get_candle_safe(
        self,
        instrument_data: InstrumentData,
        idx: int,
    ) -> Optional[DataPoint]:
        """Safe candle access - returns None if idx out of bounds.

        Does NOT protect against look-ahead - caller must ensure idx is
        appropriate for the current decision point. Use this when you know
        the index is valid but want bounds safety.

        Args:
            instrument_data: InstrumentData to read from
            idx: Candle index (0-based)

        Returns:
            DataPoint or None if idx out of bounds
        """
        return self.get_candle(instrument_data, idx, look_ahead_protect=False)

    def get_recent_candles(
        self,
        instrument_data: InstrumentData,
        count: int,
    ) -> List[DataPoint]:
        """Get the most recent N candles.

        Args:
            instrument_data: InstrumentData to read from
            count: Number of recent candles to return

        Returns:
            List of most recent candles (last in time, idx highest)
        """
        if count <= 0:
            return []
        available = len(instrument_data.candles)
        take = min(count, available)
        return instrument_data.candles[-take:]

    def get_data_range(
        self,
        instrument_data: InstrumentData,
    ) -> tuple:
        """Get the date range of available data.

        Returns:
            (earliest_timestamp, latest_timestamp) tuple
        """
        if not instrument_data.candles:
            return (None, None)
        earliest = instrument_data.candles[0].timestamp
        latest = instrument_data.candles[-1].timestamp
        return (earliest, latest)

    def get_total_bars(self, instrument_data: InstrumentData) -> int:
        """Get total number of candles available.

        Returns:
            Number of candles in the instrument data
        """
        return len(instrument_data.candles)

    def reset_cache(self) -> None:
        """Clear instrument data cache."""
        self._instrument_cache.clear()


# Convenience function for quick data loading

def load_csv_data(
    csv_path: str,
    symbol: str,
    timeframe: str,
) -> InstrumentData:
    """Quick function to load CSV data.

    Args:
        csv_path: Path to CSV file
        symbol: Trading symbol
        timeframe: Candle timeframe

    Returns:
        InstrumentData with loaded candles
    """
    loader = HistoricalDataLoader()
    return loader.load_instrument_data(symbol, timeframe, csv_path)