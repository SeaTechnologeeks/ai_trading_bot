"""
Strategy Package - Supply & Demand Trading Strategy.

Modular architecture separating distinct responsibility layers:

- MARKET STRUCTURE: trend detection, swing point identification
- S/D DETECTION: PV (Peak/Valley) and CP (Continuation Pattern) zones
- ZONE QUALITY: raw feature extraction, configurable scoring
- FVG DETECTION: Fair Value Gap identification
- INTEGRATION: orchestration of all modules

All thresholds and weights are CONFIGURABLE via parameters or configuration files.
NO hardcoded profitability assumptions. LIVE TRADING REMAINS DISABLED.
"""

from __future__ import annotations

from .market_structure import (
    MarketStructure,
    TrendDirection,
    find_swing_points,
    determine_trend_direction,
    detect_consolidation,
    get_market_structure,
)

from .zone_detection import (
    SupplyDemandZone,
    ZoneType,
    ZoneDirection,
    ZoneStatus,
    ZoneProximity,
    ZoneBaseInfo,
    ZoneDepartureInfo,
    ZoneTestResult,
    ZoneQualityFeatures,
    ZoneDetectionResult,
)
from .zone_quality import (
    ZoneQualityEngine,
    ZoneQualityScore,
)

from .fvg import (
    FVG,
    FVGDirection,
    detect_fvg,
    detect_fvgs_from_candles,
    is_fvg_filled,
    fvg_to_zone_confluence,
)

# Export main classes for easy importing
__all__ = [
    "MarketStructure",
    "TrendDirection",
    "find_swing_points",
    "determine_trend_direction",
    "detect_consolidation",
    "get_market_structure",
    "SupplyDemandZone",
    "ZoneType",
    "ZoneDirection",
    "ZoneStatus",
    "ZoneProximity",
    "ZoneBaseInfo",
    "ZoneDepartureInfo",
    "ZoneTestResult",
    "ZoneQualityFeatures",
    "ZoneDetectionResult",
    "ZoneQualityEngine",
    "ZoneQualityScore",
    "FVG",
    "FVGDirection",
    "detect_fvg",
    "detect_fvgs_from_candles",
    "is_fvg_filled",
    "fvg_to_zone_confluence",
]