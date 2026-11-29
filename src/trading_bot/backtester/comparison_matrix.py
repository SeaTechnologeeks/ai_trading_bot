"""
Comparison Matrix - Enables comparative analysis of strategy parameters.

Supports comparative analysis across all requested dimensions:
- PV vs CP (1 candle vs 2-4 candle bases)
- A+ vs decent departures
- With-trend vs counter-trend
- Fresh vs previously tested zones
- OB confluence vs no OB
- FVG confluence vs no FVG

This matrix enables systematic strategy optimization and parameter tuning
without overlapping into risk engine or execution module responsibilities.
"""

from __future__ import annotations

from typing import Any, Dict, List, NamedTuple, Optional
from collections import defaultdict


class ComparisonCategory(NamedTuple):
    """Category for comparison grouping."""
    base_size: str          # "1-candle", "2-candle", "3-candle", "4-candle", "5+candle"
    departure_tier: str     # "A+", "A", "B", "C", "D"
    trend_alignment: str    # "with-trend", "counter-trend"
    confluence: str         # "with-OB", "no-OB", "with-FVG", "no-FVG"
    zone_type: str          # "PV", "CP"
    
    # Derived comparison key
    comparison_key: str     # Unified key for grouping
    
    # Display name
    display_name: str


class ComparisonEntry(NamedTuple):
    """Single comparison entry with all relevant data."""
    category: ComparisonCategory
    setup_count: int       # Number of setups in this category
    win_count: int         # Wins
    loss_count: int        # Losses
    breakeven_count: int   # Breakevens
    total_r: float         # Sum of R multiples
    avg_r: float           # Average R multiple
    profit_loss: float     # Total PnL in currency units
    avg_quality_score: float  # Average zone quality
    avg_freshness: float    # Average freshness
    mae_avg: float          # Average maximum adverse excursion
    mfe_avg: float          # Average maximum favorable excursion


class ComparisonMatrix:
    """Matrix enabling comparative analysis of strategy parameters.
    
    Supports grouping and aggregation across all dimensions specified in
    the requirements, enabling systematic strategy comparison and optimization.
    
    Comparison dimensions:
    - PV vs CP
    - 1-candle vs 2-4 candle bases vs 5+candle
    - A+ vs A vs B vs C vs D quality tiers
    - With-trend vs counter-trend
    - Fresh (1 test) vs previously tested (2+ tests)
    - OB confluence vs no OB
    - FVG confluence vs no FVG
    """
    
    def __init__(self) -> None:
        """Initialize empty comparison matrix."""
        self._entries: Dict[str, ComparisonEntry] = {}
        self._category_counts: Dict[str, int] = defaultdict(int)
    
    def add_setup(self, entry: Any) -> None:  # SetupLogEntry
        """Add a setup log entry to the comparison matrix.
        
        Args:
            entry: SetupLogEntry with all required fields
        """
        fields = entry._asdict()
        
        # Determine comparison category
        category = self._determine_category(fields)
        key = category.comparison_key
        
        if key in self._entries:
            existing = self._entries[key]
            # Increment counts
            self._entries[key] = ComparisonEntry(
                category=category,
                setup_count=existing.setup_count + 1,
                win_count=(existing.win_count if hasattr(existing, 'win_count') else 0) + (1 if fields.get("outcome") == "win" else 0),
                loss_count=(existing.loss_count if hasattr(existing, 'loss_count') else 0) + (1 if fields.get("outcome") == "loss" else 0),
                breakeven_count=(existing.breakeven_count if hasattr(existing, 'breakeven_count') else 0) + (1 if fields.get("outcome") == "breakeven" else 0),
                total_r=(
                    (existing.total_r if hasattr(existing, 'total_r') else 0.0) 
                    + (float(fields.get("r_multiple", "0.0R").replace("R", "")) 
                       if fields.get("r_multiple") else 0.0)
                ),
                avg_quality_score=(
                    (existing.avg_quality_score if hasattr(existing, 'avg_quality_score') else 0.0) 
                    + float(fields.get("zone_quality_score", 0))
                ),
                avg_freshness=(
                    (existing.avg_freshness if hasattr(existing, 'avg_freshness') else 0.0) 
                    + int(fields.get("freshness", 0))
                ),
                mae_avg=(
                    (existing.mae_avg if hasattr(existing, 'mae_avg') else 0.0) 
                    + float(fields.get("mae", 0))
                ),
                mfe_avg=(
                    (existing.mfe_avg if hasattr(existing, 'mfe_avg') else 0.0) 
                    + float(fields.get("mfe", 0))
                ),
            )
            # Recalculate averages
            self._recalculate_averages(key)
        else:
            # First entry in this category
            r_multiple_str = fields.get("r_multiple", "0.0R")
            r_val = float(r_multiple_str.replace("R", "")) if r_multiple_str else 0.0
            
            self._entries[key] = ComparisonEntry(
                category=category,
                setup_count=1,
                win_count=1 if fields.get("outcome") == "win" else 0,
                loss_count=1 if fields.get("outcome") == "loss" else 0,
                breakeven_count=1 if fields.get("outcome") == "breakeven" else 0,
                total_r=r_val,
                avg_r=r_val,
                profit_loss=0.0,  # Would need currency PnL tracking
                avg_quality_score=float(fields.get("zone_quality_score", 0)),
                avg_freshness=float(fields.get("freshness", 0)),
                mae_avg=float(fields.get("mae", 0)),
                mfe_avg=float(fields.get("mfe", 0)),
            )
    
    def _determine_category(self, fields: Dict[str, Any]) -> ComparisonCategory:
        """Determine the comparison category from setup fields."""
        # base_candle_count
        base_count = int(fields.get("base_candle_count", 1))
        if base_count <= 1:
            base_size = "1-candle"
        elif base_count <= 4:
            base_size = f"{base_count}-candle"
        else:
            base_size = "5+candle"
        
        # zone_tier
        zone_tier = fields.get("zone_tier", "C")
        
        # htf_trend vs outcome for trend alignment
        htf_trend = str(fields.get("htf_trend", "")).lower()
        outcome = str(fields.get("outcome", "")).lower()
        
        # Simplified trend alignment: if outcome matches htf direction, it's "with-trend"
        # This is a heuristic - real alignment needs trend direction analysis
        if htf_trend and outcome:
            # If both are present, determine alignment
            if htf_trend in ["bullish"] and outcome in ["win"]:
                trend_alignment = "with-trend"
            elif htf_trend in ["bearish"] and outcome in ["win"]:
                trend_alignment = "with-trend"
            elif htf_trend in ["bullish"] and outcome in ["loss"]:
                trend_alignment = "counter-trend"
            elif htf_trend in ["bearish"] and outcome in ["loss"]:
                trend_alignment = "counter-trend"
            else:
                trend_alignment = "mixed"
        else:
            trend_alignment = "unknown"
        
        # Confluence
        fvg_present = fields.get("fvg_present", False)
        ob_present = fields.get("ob_present", False)
        
        confluence = "no-OB/FVG"
        if ob_present and not fvg_present:
            confluence = "with-OB"
        elif not ob_present and fvg_present:
            confluence = "with-FVG"
        elif ob_present and fvg_present:
            confluence = "with-OB/FVG"
        
        # Zone type
        zone_type = str(fields.get("zone_type", "PV")).upper()
        if zone_type not in ("PV", "CP"):
            zone_type = "PV"  # Default
        
        # departure classification - map to tier
        departure = str(fields.get("departure_classification", "normal")).lower()
        if departure in ("strong", "explosive"):
            departure_tier = "A+"
        elif departure in ("normal",):
            departure_tier = "A"
        elif departure == "weak":
            departure_tier = "C"
        else:
            departure_tier = "B"
        
        # Freshness
        freshness = int(fields.get("freshness", 0))
        if freshness <= 1:
            freshness_label = "fresh"
        else:
            freshness_label = "previously-tested"
        
        # Build comparison key
        comparison_key = f"{base_size}|{departure_tier}|{trend_alignment}|{confluence}|{zone_type}|{freshness_label}"
        
        return ComparisonCategory(
            base_size=base_size,
            departure_tier=departure_tier,
            trend_alignment=trend_alignment,
            confluence=confluence,
            zone_type=zone_type,
            comparison_key=comparison_key,
            display_name=self._build_display_name(
                base_size, departure_tier, trend_alignment, confluence, zone_type
            ),
        )
    
    def _build_display_name(
        self,
        base_size: str,
        departure_tier: str,
        trend_alignment: str,
        confluence: str,
        zone_type: str,
    ) -> str:
        """Build human-readable display name."""
        parts = []
        parts.append(f"Base:{base_size}")
        parts.append(f"Tier:{departure_tier}")
        parts.append(f"Trend:{trend_alignment}")
        parts.append(f"Confluence:{confluence}")
        parts.append(f"Type:{zone_type}")
        return " | ".join(parts)
    
    def _recalculate_averages(self, key: str) -> None:
        """Recalculate averages for a category after incrementing."""
        entry = self._entries.get(key)
        if entry is None:
            return
        
        cat = entry.category
        count = entry.setup_count
        
        if count > 0:
            # Recalculate avg_r
            if entry.total_r > 0:
                entry = ComparisonEntry(
                    category=entry.category,
                    setup_count=count,
                    win_count=entry.win_count,
                    loss_count=entry.loss_count,
                    breakeven_count=entry.breakeven_count,
                    total_r=entry.total_r,
                    avg_r=round(entry.total_r / count, 3),
                    profit_loss=entry.profit_loss,
                    avg_quality_score=round(
                        entry.avg_quality_score / count, 2
                    ),
                    avg_freshness=round(
                        entry.avg_freshness / count, 2
                    ),
                    mae_avg=round(entry.mae_avg / count, 2),
                    mfe_avg=round(entry.mfe_avg / count, 2),
                )
                self._entries[key] = entry
    
    def get_summary(self) -> Dict[str, ComparisonEntry]:
        """Get all comparison entries with summary statistics."""
        return dict(self._entries)
    
    def get_ranked_categories(
        self,
        rank_by: str = "win_rate",
        min_samples: int = 5,
    ) -> List[tuple]:
        """Get categories ranked by performance metric.
        
        Args:
            rank_by: Metric to rank by ("win_rate", "avg_r", "avg_quality", "profit_loss")
            min_samples: Minimum number of setups in category to include
            
        Returns:
            List of (category, entry) tuples ranked by the metric
        """
        entries = list(self._entries.items())
        
        # Filter by minimum samples
        filtered = [
            (key, entry) for key, entry in entries
            if entry.setup_count >= min_samples
        ]
        
        # Sort by win rate or other metric
        def get_sort_key(item):
            key_name, entry = item
            count = entry.setup_count
            if count < min_samples:
                return -999  # Push to bottom
            
            if rank_by == "win_rate":
                if entry.win_count + entry.loss_count + entry.breakeven_count > 0:
                    return entry.win_count / (entry.win_count + entry.loss_count + entry.breakeven_count)
                return 0.0
            elif rank_by == "avg_r":
                return entry.avg_r if entry.avg_r else 0.0
            elif rank_by == "avg_quality":
                return entry.avg_quality_score if entry.avg_quality_score else 0.0
            elif rank_by == "profit_loss":
                return entry.profit_loss if entry.profit_loss else 0.0
            return 0.0
        
        filtered.sort(key=get_sort_key, reverse=True)
        return filtered
    
    def to_dataframe_dict(self) -> Dict[str, List[Any]]:
        """Convert to dictionary suitable for pandas DataFrame."""
        entries = list(self._entries.values())
        
        return {
            "category": [e.category.display_name for e in entries],
            "setup_count": [e.setup_count for e in entries],
            "win_count": [e.win_count for e in entries],
            "loss_count": [e.loss_count for e in entries],
            "breakeven_count": [e.breakeven_count for e in entries],
            "win_rate": [
                e.win_count / (e.win_count + e.loss_count + e.breakeven_count)
                if (e.win_count + e.loss_count + e.breakeven_count) > 0
                else 0.0
                for e in entries
            ],
            "avg_r": [e.avg_r for e in entries],
            "profit_loss": [e.profit_loss for e in entries],
            "avg_quality_score": [e.avg_quality_score for e in entries],
            "avg_freshness": [e.avg_freshness for e in entries],
            "mae_avg": [e.mae_avg for e in entries],
            "mfe_avg": [e.mfe_avg for e in entries],
        }


# Convenience functions

def create_default_categories() -> List[ComparisonCategory]:
    """Create a grid of all possible comparison categories.
    
    Returns list of ComparisonCategory covering all dimension combinations.
    """
    base_sizes = ["1-candle", "2-candle", "3-candle", "4-candle", "5+candle"]
    departure_tiers = ["A+", "A", "B", "C", "D"]
    trend_alignments = ["with-trend", "counter-trend"]
    confluences = ["no-OB/FVG", "with-OB", "with-FVG", "with-OB/FVG"]
    zone_types = ["PV", "CP"]
    
    categories = []
    for base in base_sizes:
        for tier in departure_tiers:
            for trend in trend_alignments:
                for confluence in confluences:
                    for ztype in zone_types:
                        cat = ComparisonCategory(
                            base_size=base,
                            departure_tier=tier,
                            trend_alignment=trend,
                            confluence=confluence,
                            zone_type=ztype,
                            comparison_key=f"{base}|{tier}|{trend}|{confluence}|{ztype}",
                            display_name=f"Base:{base} | Tier:{tier} | Trend:{trend} | Conf:{confluence} | Type:{ztype}",
                        )
                        categories.append(cat)
    
    return categories


def quick_compare(
    matrix: ComparisonMatrix,
    dimension: str,
    value: str,
) -> Dict[str, Any]:
    """Quick comparison filter for a specific dimension.
    
    Args:
        matrix: ComparisonMatrix instance
        dimension: Dimension to filter by ("base_size", "departure_tier", "trend_alignment", "confluence", "zone_type")
        value: Value to filter for
        
    Returns:
        Dict with filtered statistics
    """
    entries = matrix.get_summary()
    filtered = {
        key: entry for key, entry in entries.items()
        if entry.category.__getattribute__(dimension) == value
    }
    
    total_setups = sum(e.setup_count for e in filtered.values())
    total_wins = sum(e.win_count for e in filtered.values())
    total_losses = sum(e.loss_count for e in filtered.values())
    total_breakevens = sum(e.breakeven_count for e in filtered.values())
    
    return {
        "dimension": dimension,
        "filter_value": value,
        "total_setups": total_setups,
        "total_wins": total_wins,
        "total_losses": total_losses,
        "total_breakevens": total_breakevens,
        "win_rate": total_wins / total_setups if total_setups > 0 else 0.0,
        "avg_r": sum(e.avg_r * e.setup_count for e in filtered.values()) / total_setups if total_setups > 0 else 0.0,
        "entries": len(filtered),
    }