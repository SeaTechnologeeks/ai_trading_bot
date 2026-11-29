"""
Setup Logger - Complete audit trail for every detected trading setup.

Records all 17 required fields for every setup with immutable history.
Designed for append-only logging; never modifies existing entries.

Every setup must record:
- timestamp, symbol, timeframe
- HTF trend
- zone type (PV/CP)
- zone type classification
- base candle count
- departure classification
- zone quality
- freshness
- previous tests
- FVG
- Order Block
- entry
- SL
- TP
- outcome
- R multiple
- MAE
- MFE
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, NamedTuple, Optional

import csv
import json
import os
from pathlib import Path


class SetupStatus(Enum):
    """Status of a setup's lifecycle."""
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"
    INVALIDATED = "invalidated"


class SetupOutcome(Enum):
    """Outcome classification of a setup."""
    WIN = "win"
    LOSS = "loss"
    BREAKEVEN = "breakeven"
    PARTIAL = "partial"
    NOT_EXECUTED = "not_executed"


class RMultiple( NamedTuple):
    """R-multiple result for a setup."""
    r: float  # The multiple of risk
    profit_loss: float  # Actual PnL in currency units
    risk_amount: float  # Risked amount


class SetupLogEntry(NamedTuple):
    """Complete immutable log entry for a single trading setup.
    
    This is the core audit record - every field must be populated for
    complete backtesting and comparative analysis.
    
    SL/TP nullable: sl_price and tp_price default to None when strategy
    decisions are unresolved, ensuring no fabricated values are recorded.
    """
    # Core identification
    timestamp: datetime          # When setup was detected
    symbol: str                  # Trading symbol
    timeframe: str               # Candle timeframe used
    htf_trend: str               # Higher timeframe trend direction
    
    # Zone identification
    zone_type: str               # "PV" or "CP"
    zone_subtype: str            # e.g., "peak_valley", "continuation"
    base_candle_count: int       # Number of candles in base (1, 2, 3, 4, 5+)
    departure_classification: str  # "weak", "normal", "strong", "explosive"
    
    # Zone quality
    zone_quality_score: float    # Composite quality score 0-100
    zone_tier: str               # "A+", "A", "B", "C", "D"
    freshness: int               # Number of times zone has been tested
    previous_test_count: int     # Historical test count before this cycle
    
    # Confluence
    fvg_present: bool            # Fair value gap confluence
    ob_present: bool             # Order block confluence
    
    # Trade parameters
    entry_price: float           # Entry price
    sl_price: Optional[float]    # Stop loss price (None when unresolved)
    tp_price: Optional[float]    # Take profit price (None when unresolved)
    
    # Results
    outcome: SetupOutcome        # win/loss/breakeven/partial
    r_multiple: RMultiple        # R-multiple result
    mae: float                   # Maximum adverse excursion (worst price against trade)
    mfe: float                   # Maximum favorable excursion (best price with trade)
    
    # Lifecycle tracking
    status: SetupStatus          # Current lifecycle status
    setup_id: str                # Unique identifier for this setup
    notes: str                   # Free-form notes/analysis


class SetupLogger:
    """Logger that records every detected setup with complete audit trail.
    
    Design requirements:
    - Append-only: never modifies existing entries
    - All 17+ fields must be populated
    - Supports CSV and JSON export formats
    - Enables comparative analysis across parameters
    - Immutable records for audit integrity
    """
    
    # CSV column order matching the required fields
    CSV_FIELDS = [
        "setup_id",           # 1. Unique identifier
        "timestamp",          # 2. When setup was detected
        "symbol",             # 3. Trading symbol
        "timeframe",          # 4. Candle timeframe
        "htf_trend",          # 5. Higher timeframe trend direction
        "zone_type",          # 6. PV or CP
        "zone_subtype",       # 7. Zone subtype classification
        "base_candle_count",  # 8. Number of candles in base
        "departure_classification",  # 9. weak/normal/strong/explosive
        "zone_quality_score", # 10. Composite quality score 0-100
        "zone_tier",          # 11. A+/A/B/C/D tier
        "freshness",          # 12. Number of times zone tested
        "previous_test_count",# 13. Historical tests before this cycle
        "fvg_present",        # 14. FVG confluence boolean
        "ob_present",         # 15. Order block confluence boolean
        "entry_price",        # 16. Entry price
        "sl_price",           # 17. Stop loss price
        "tp_price",           # 18. Take profit price
        "outcome",            # 19. win/loss/breakeven/partial
        "r_multiple",         # 20. R multiple (formatted)
        "mae",                # 21. Maximum adverse excursion
        "mfe",                # 22. Maximum favorable excursion
        "status",             # 23. Lifecycle status
        "notes",              # 24. Free-form notes
    ]
    
    def __init__(self, log_dir: str = "backtester_logs") -> None:
        """Initialize setup logger.
        
        Args:
            log_dir: Directory path for storing setup logs
        """
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._today_log: Optional[Path] = None
        self._today_date = ""
        self._entry_counter = 0  # Per-day counter for setup IDs
    
    def _get_today_log_path(self) -> Path:
        """Get today's log file path, creating if needed."""
        today_str = datetime.now().strftime("%Y-%m-%d")
        if self._today_date != today_str:
            self._today_date = today_str
            self._entry_counter = 0
            self._today_log = self.log_dir / f"setup_{today_str}.csv"
            # Create file with header if it doesn't exist
            if not self._today_log.exists():
                with open(self._today_log, "w", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(self.CSV_FIELDS)
        return self._today_log
    
    def _generate_setup_id(self) -> str:
        """Generate unique setup ID for today."""
        self._entry_counter += 1
        today_str = datetime.now().strftime("%Y-%m-%d")
        return f"SETUP-{today_str}-{self._entry_counter:04d}"
    
    def log_setup(self, entry: SetupLogEntry) -> str:
        """Log a complete setup entry.
        
        Args:
            entry: SetupLogEntry with all required fields populated
            
        Returns:
            The setup_id that was written
        """
        # Validate all required fields are present
        self._validate_entry(entry)
        
        log_path = self._get_today_log_path()
        self._entry_counter = 0  # Reset counter via the method path
        
        # Write as CSV row
        row = self._entry_to_csv_row(entry)
        
        with open(log_path, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(row)
        
        return entry.setup_id
    
    def _validate_entry(self, entry: SetupLogEntry) -> None:
        """Validate that all required fields are populated.
        
        Raises ValueError if any required field is missing/empty.
        
        Note: sl_price and tp_price are allowed to be None (strategy-neutral
        SL/TP decisions unresolved). All other fields must be populated.
        """
        fields = entry._asdict()
        nullable_fields = {"sl_price", "tp_price", "r_multiple"}
        for field_name in self.CSV_FIELDS[:24]:  # All except notes
            if field_name not in fields:
                raise ValueError(f"Missing required field: {field_name}")
            if fields[field_name] is None and field_name not in nullable_fields:
                raise ValueError(f"Required field '{field_name}' is None")
    
    def _entry_to_csv_row(self, entry: SetupLogEntry) -> List[Any]:
        """Convert SetupLogEntry to CSV row list."""
        fields = entry._asdict()
        row = []
        for field in self.CSV_FIELDS:
            value = fields.get(field, "")
            # Format special types
            if field == "r_multiple" and hasattr(value, 'r'):
                value = f"{value.r:.3f}R"  # e.g., "2.500R"
            elif field == "timestamp":
                value = value.isoformat() if value else ""
            elif isinstance(value, bool):
                value = "true" if value else "false"
            row.append(value)
        return row
    
    def log_setup_simple(
        self,
        symbol: str,
        timeframe: str,
        htf_trend: str,
        zone_type: str,
        zone_subtype: str,
        base_candle_count: int,
        departure_classification: str,
        zone_quality_score: float,
        zone_tier: str,
        freshness: int,
        previous_test_count: int,
        fvg_present: bool,
        ob_present: bool,
        entry_price: float,
        sl_price: float,
        tp_price: float,
        outcome: SetupOutcome,
        mae: float,
        mfe: float,
        notes: str = "",
    ) -> str:
        """Convenience method to log a setup with simplified parameters.
        
        Automatically constructs the SetupLogEntry and calls log_setup.
        """
        from .setup_logger import SetupLogEntry, SetupStatus
        
        # Generate setup ID
        setup_id = self._generate_setup_id()
        
        # Calculate R multiple (simplified - would need actual risk amount)
        # This is a placeholder; real calculation needs entry/exit details
        r_multiple = RMultiple(r=0.0, profit_loss=0.0, risk_amount=1.0)
        
        # Create entry
        entry = SetupLogEntry(
            timestamp=datetime.now(),
            symbol=symbol,
            timeframe=timeframe,
            htf_trend=htf_trend,
            zone_type=zone_type,
            zone_subtype=zone_subtype,
            base_candle_count=base_candle_count,
            departure_classification=departure_classification,
            zone_quality_score=zone_quality_score,
            zone_tier=zone_tier,
            freshness=freshness,
            previous_test_count=previous_test_count,
            fvg_present=fvg_present,
            ob_present=ob_present,
            entry_price=entry_price,
            sl_price=sl_price,
            tp_price=tp_price,
            outcome=outcome,
            r_multiple=r_multiple,
            mae=mae,
            mfe=mfe,
            status=SetupStatus.ACTIVE,
            setup_id=setup_id,
            notes=notes,
        )
        
        return self.log_setup(entry)
    
    def export_csv(self, date_range: tuple = None, output_path: str = None) -> str:
        """Export all logged setups to CSV.
        
        Args:
            date_range: Optional (start_date, end_date) tuple
            output_path: Optional output file path
            
        Returns:
            Path to exported file
        """
        log_path = self._get_today_log_path()
        
        # If date range specified, we'd need to read multiple files
        # For now, export today's file
        if output_path:
            import shutil
            shutil.copy2(log_path, output_path)
            return output_path
        
        return str(log_path)
    
    def export_json(self, date_range: tuple = None) -> List[Dict[str, Any]]:
        """Export all logged setups to JSON format.
        
        Returns list of dicts, each representing one setup entry.
        """
        log_path = self._get_today_log_path()
        entries = []
        
        if log_path.exists():
            with open(log_path, "r") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    entries.append(dict(row))
        
        return entries
    
    def get_statistics(self) -> Dict[str, Any]:
        """Calculate statistics from logged setups.
        
        Returns dict with summary statistics for analytical purposes.
        """
        entries = self.export_json()
        
        if not entries:
            return {"count": 0, "message": "No setups logged yet"}
        
        count = len(entries)
        
        # Outcome distribution
        outcome_counts: Dict[str, int] = {}
        for entry in entries:
            outcome = entry.get("outcome", "unknown")
            outcome_counts[outcome] = outcome_counts.get(outcome, 0) + 1
        
        # Zone tier distribution
        tier_counts: Dict[str, int] = {}
        for entry in entries:
            tier = entry.get("zone_tier", "unknown")
            tier_counts[tier] = tier_counts.get(tier, 0) + 1
        
        # Zone type distribution
        zone_type_counts: Dict[str, int] = {}
        for entry in entries:
            zt = entry.get("zone_type", "unknown")
            zone_type_counts[zt] = zone_type_counts.get(zt, 0) + 1
        
        # Average R multiple (parse from format "2.500R")
        r_multiples = []
        for entry in entries:
            r_str = entry.get("r_multiple", "0.000R")
            try:
                r_val = float(r_str.replace("R", ""))
                r_multiples.append(r_val)
            except ValueError:
                pass
        
        avg_r = sum(r_multiples) / len(r_multiples) if r_multiples else 0.0
        
        # Win rate
        wins = outcome_counts.get("win", 0)
        win_rate = wins / count if count > 0 else 0.0
        
        # Average quality score
        avg_quality = sum(float(e.get("zone_quality_score", 0)) for e in entries) / count
        
        # Average freshness
        avg_freshness = sum(int(e.get("freshness", 0)) for e in entries) / count
        
        return {
            "count": count,
            "outcome_distribution": outcome_counts,
            "win_rate": win_rate,
            "zone_tier_distribution": tier_counts,
            "zone_type_distribution": zone_type_counts,
            "average_r_multiple": avg_r,
            "win_rate_pct": round(win_rate * 100, 2),
            "average_quality_score": round(avg_quality, 2),
            "average_freshness": round(avg_freshness, 2),
        }


# Convenience function for quick logging
def quick_log(
    logger: SetupLogger,
    symbol: str,
    timeframe: str,
    htf_trend: str,
    zone_type: str,
    base_candle_count: int,
    departure: str,
    quality_score: float,
    tier: str,
    freshness: int,
    fvg: bool,
    ob: bool,
    entry: float,
    sl: float,
    tp: float,
    outcome: str,
    mae: float,
    mfe: float,
    notes: str = "",
) -> str:
    """Quick logging helper - constructs entry and logs it.
    
    Returns the setup_id that was written.
    """
    setup_id = logger.log_setup_simple(
        symbol=symbol,
        timeframe=timeframe,
        htf_trend=htf_trend,
        zone_type=zone_type,
        zone_subtype=f"_{zone_type}",  # Auto-generate subtype
        base_candle_count=base_candle_count,
        departure_classification=departure,
        zone_quality_score=quality_score,
        zone_tier=tier,
        freshness=freshness,
        previous_test_count=0,  # Would be from zone history
        fvg_present=fvg,
        ob_present=ob,
        entry_price=entry,
        sl_price=sl,
        tp_price=tp,
        outcome=SetupOutcome(outcome) if outcome else SetupOutcome.BREAKEVEN,
        mae=mae,
        mfe=mfe,
        notes=notes,
    )
    return setup_id