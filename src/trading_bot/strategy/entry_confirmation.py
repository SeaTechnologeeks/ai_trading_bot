"""
Entry Confirmation Layer.

Integrates S/D zone detection with market structure, FVG confluence,
and zone quality scoring to produce structured entry confirmation results.

CRITICAL DESIGN PRINCIPLES:
- Does NOT determine trade size or risk limits (risk_controls.py handles that)
- Does NOT enable live trading (TRADING_ENABLED remains false)
- Does NOT hardcode profitability assumptions
- Does NOT change strategy rules or thresholds
- All weights and thresholds are CONFIGURABLE

Architecture responsibility:
    Receives: SupplyDemandZone + MarketStructure + optional FVG/OB data
    Produces: EntryConfirmationResult (confirmed OR no_trade)
    The result informs the orchestrator; actual trade execution/validation
    is delegated to risk_controls.py

This module is a SEPARATE layer per STRATEGY_SPEC.md Architecture Separation.
It does NOT embed detection logic (zone_detection.py) or quality scoring
(zone_quality.py) — it orchestrates them.
"""

from __future__ import annotations

from enum import Enum, auto
from typing import Any, Dict, List, NamedTuple, Optional

import numpy as np

from .market_structure import (
    TrendDirection,
    MarketStructure,
)
from .zone_detection import (
    ZoneType,
    ZoneDirection,
    ZoneStatus,
    SupplyDemandZone,
    ZoneDetectionResult,
)
from .fvg import (
    FVG,
    FVGDirection,
    is_fvg_filled,
)
from .zone_quality import ZoneQualityEngine


class ConfirmationStatus(Enum):
    """Result status of entry confirmation."""
    CONFIRMED = auto()     # Conditions aligned for potential entry
    NO_TRADE = auto()      # Conditions not aligned; no entry signal


class ConfirmationReason(Enum):
    """Structured reasons why confirmation succeeds or fails."""
    # Success reasons
    TREND_ALIGNED = auto()          # Zone direction aligns with HTF trend
    ZONE_FRESH = auto()             # Zone is fresh or well-tested
    CONFIDENCE_HIGH = auto()        # Quality score above threshold

    # Failure reasons
    TREND_MISALIGNED = auto()       # Counter-trend with strict config
    ZONE_INVALIDATED = auto()       # Zone broken previously
    QUALITY_BELOW_THRESHOLD = auto()  # Quality score too low
    CONFLUENCE_MISSING = auto()     # Required confluence not found
    NO_SETUP = auto()               # No zone available for given direction


class EntrySignal(NamedTuple):
    """Entry signal derived from confirmation result.

    This is NOT a trade instruction — the risk engine (risk_controls.py)
    validates all actual trade parameters.
    """
    side: ZoneDirection       # BUY (DEMAND) or SELL (SUPPLY)
    entry_price: float        # Suggested entry at zone proximal
    zone_id: str              # Source zone identifier
    zone_type: str            # "PV" or "CP"
    timeframe: str            # Timeframe of the confirming zone


class EntryConfirmationResult(NamedTuple):
    """Structured result from the Entry Confirmation Layer.

    The orchestrator uses this to decide whether to proceed to
    the risk engine for validation.
    """
    status: ConfirmationStatus
    signal: Optional[EntrySignal]   # Present only when CONFIRMED
    reasons: List[str]               # Human-readable justification chain
    structured_reasons: List[ConfirmationReason]  # Machine-parseable
    composite_score: float          # 0.0–1.0 weighted combination
    trend_alignment: str            # "with_trend", "counter_trend", "neutral"
    htf_direction: TrendDirection
    zone_direction: ZoneDirection
    zone_quality_tier: str          # "A+", "A", "B", "C", "D"
    zone_quality_score: float       # raw score from ZoneQualityEngine
    fvg_confluence: bool            # whether FVG overlaps zone
    ob_confluence: bool             # whether OB overlaps zone (OB not yet implemented, placeholder)
    zone_id: str
    zone_type: str
    symbol: str
    timeframe: str

    @property
    def confirmed(self) -> bool:
        """Convenience property for boolean check."""
        return self.status == ConfirmationStatus.CONFIRMED


class EntryConfirmationConfig(NamedTuple):
    """Configurable parameters for the Entry Confirmation Layer.

    All values are PLACEHOLDERS to be tuned through backtesting.
    No profitability assumptions are encoded here.
    """
    # Minimum composite score (0.0–1.0) for confirmation
    min_composite_score: float = 0.3
    # Minimum zone quality tier (numeric: A+=0.9, A=0.7, B=0.5, C=0.3, D=0.0)
    min_quality_threshold: float = 0.5
    # Whether counter-trend entries require higher confirmation
    require_with_trend: bool = True
    # FVG confluence requirement
    require_fvg_confluence: bool = False
    # OB confluence requirement (OB module not yet implemented — placeholder)
    require_ob_confluence: bool = False
    # Weights for composite score (must sum to 1.0)
    trend_weight: float = 0.4
    quality_weight: float = 0.4
    confluence_weight: float = 0.2


class EntryConfirmation:
    """Entry Confirmation engine.

    Combines zone detection results with market structure and confluence
    data to produce structured entry confirmation results.

    This is a SEPARATE layer — it does NOT contain detection logic.
    It consumes outputs from zone_detection, market_structure, and fvg modules.

    Safety:
    - Does NOT execute trades
    - Does NOT modify risk controls
    - Does NOT change trading strategy rules
    - TRADING_ENABLED must remain false
    """

    def __init__(
        self,
        config: Optional[EntryConfirmationConfig] = None,
        quality_engine: Optional[ZoneQualityEngine] = None,
    ) -> None:
        """Initialize the Entry Confirmation engine.

        Args:
            config: Configuration parameters (all configurable, not hardcoded)
            quality_engine: Optional ZoneQualityEngine instance (created if None)
        """
        self.config = config or EntryConfirmationConfig()
        self.quality_engine = quality_engine or ZoneQualityEngine()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def confirm_entry(
        self,
        zone: SupplyDemandZone,
        market_structure: MarketStructure,
        current_price: float,
        fvg_zones: Optional[List[FVG]] = None,
        ob_zones: Optional[List[Any]] = None,
        opposing_zones: Optional[List[SupplyDemandZone]] = None,
    ) -> EntryConfirmationResult:
        """Evaluate a single zone for entry confirmation.

        Args:
            zone: The detected S/D zone to evaluate
            market_structure: Current market structure (provides HTF trend direction)
            current_price: Current market price
            fvg_zones: Optional list of detected FVGs for confluence check
            ob_zones: Optional list of detected order blocks (not yet implemented — placeholder)
            opposing_zones: Optional opposing zones for distance calculation

        Returns:
            EntryConfirmationResult with status, signal, and reasoning
        """
        reasons: List[str] = []
        structured: List[ConfirmationReason] = []

        # --- Step 1: Check zone status validity ---
        if zone.status.name == "INVALIDATED":
            reasons.append("Zone has been invalidated by price action")
            structured.append(ConfirmationReason.ZONE_INVALIDATED)
            return self._build_result(
                status=ConfirmationStatus.NO_TRADE,
                zone=zone,
                market_structure=market_structure,
                reasons=reasons,
                structured=structured,
                composite_score=0.0,
                trend_alignment="unknown",
                htf_direction=market_structure.direction,
                zone_quality_tier="D",
                zone_quality_score=0.0,
                fvg_confluence=False,
                ob_confluence=False,
                signal=None,
            )

        # --- Step 2: Trend alignment ---
        trend_alignment = self._assess_trend_alignment(zone, market_structure)
        with_trend = trend_alignment == "with_trend"

        if with_trend:
            reasons.append(
                f"Zone direction ({zone.zone_direction.name}) aligns with "
                f"HTF trend ({market_structure.direction.name})"
            )
            structured.append(ConfirmationReason.TREND_ALIGNED)
        else:
            reasons.append(
                f"Zone direction ({zone.zone_direction.name}) does not align with "
                f"HTF trend ({market_structure.direction.name}) — {trend_alignment}"
            )
            structured.append(ConfirmationReason.TREND_MISALIGNED)

            if self.config.require_with_trend:
                reasons.append("Counter-trend entry blocked by config: require_with_trend=True")
                structured.append(ConfirmationReason.NO_SETUP)
                return self._build_result(
                    status=ConfirmationStatus.NO_TRADE,
                    zone=zone,
                    market_structure=market_structure,
                    reasons=reasons,
                    structured=structured,
                    composite_score=0.0,
                    trend_alignment=trend_alignment,
                    htf_direction=market_structure.direction,
                    zone_quality_tier="D",
                    zone_quality_score=0.0,
                    fvg_confluence=False,
                    ob_confluence=False,
                    signal=None,
                )

        # --- Step 3: Zone quality scoring ---
        features = self.quality_engine.extract_features(
            zone=zone,
            market_structure=market_structure,
            current_price=current_price,
            opposing_zones=opposing_zones or [],
        )
        quality_score = self.quality_engine.compute_score(features)

        reasons.append(
            f"Zone quality: tier={quality_score.tier}, "
            f"score={quality_score.total_score:.1f}"
        )
        structured.append(ConfirmationReason.CONFIDENCE_HIGH)

        if quality_score.total_score / 100.0 < self.config.min_quality_threshold:
            reasons.append(
                f"Quality score {quality_score.total_score:.1f} below threshold "
                f"{self.config.min_quality_threshold * 100:.0f}"
            )
            structured.append(ConfirmationReason.QUALITY_BELOW_THRESHOLD)

        # --- Step 4: FVG confluence ---
        fvg_conf = self._check_fvg_confluence(zone, fvg_zones or [])
        if fvg_conf:
            reasons.append(f"FVG confluence detected at zone")
            structured.append(ConfirmationReason.TREND_ALIGNED)
        else:
            reasons.append("No FVG confluence at zone")
            if self.config.require_fvg_confluence:
                reasons.append("FVG confluence required by config — blocking entry")
                structured.append(ConfirmationReason.CONFLUENCE_MISSING)
                return self._build_result(
                    status=ConfirmationStatus.NO_TRADE,
                    zone=zone,
                    market_structure=market_structure,
                    reasons=reasons,
                    structured=structured,
                    composite_score=0.0,
                    trend_alignment=trend_alignment,
                    htf_direction=market_structure.direction,
                    zone_quality_tier=quality_score.tier,
                    zone_quality_score=quality_score.total_score,
                    fvg_confluence=False,
                    ob_confluence=False,
                    signal=None,
                )

        # --- Step 5: OB confluence (placeholder — OB not yet implemented) ---
        ob_conf = self._check_ob_confluence(zone, ob_zones or [])
        if ob_conf:
            reasons.append("OB confluence detected at zone")
        else:
            reasons.append("No OB confluence (OB layer not yet implemented)")

        # --- Step 6: Freshness assessment ---
        if zone.freshness >= 1:
            reasons.append(f"Zone freshness: {zone.freshness} test(s)")
            structured.append(ConfirmationReason.ZONE_FRESH)

        # --- Step 7: Compute composite score ---
        trend_score = self._trend_alignment_score(trend_alignment)
        quality_norm = quality_score.total_score / 100.0
        confluence_score = 1.0 if (fvg_conf or ob_conf) else 0.5
        # Simple presence bonus, not a profitability assumption

        composite = (
            trend_score * self.config.trend_weight +
            quality_norm * self.config.quality_weight +
            confluence_score * self.config.confluence_weight
        )

        reasons.append(f"Composite score: {composite:.2f}")

        # --- Step 8: Final decision ---
        if composite >= self.config.min_composite_score:
            signal = EntrySignal(
                side=zone.zone_direction,
                entry_price=zone.proximal,
                zone_id=zone.zone_id,
                zone_type="PV" if zone.zone_type == ZoneType.PEAK_VALLEY else "CP",
                timeframe=zone.timeframe,
            )
            reasons.append("Entry confirmed — conditions aligned")
            return self._build_result(
                status=ConfirmationStatus.CONFIRMED,
                zone=zone,
                market_structure=market_structure,
                reasons=reasons,
                structured=structured,
                composite_score=composite,
                trend_alignment=trend_alignment,
                htf_direction=market_structure.direction,
                zone_quality_tier=quality_score.tier,
                zone_quality_score=quality_score.total_score,
                fvg_confluence=fvg_conf,
                ob_confluence=ob_conf,
                signal=signal,
            )
        else:
            reasons.append(
                f"Composite score {composite:.2f} below minimum "
                f"{self.config.min_composite_score}"
            )
            return self._build_result(
                status=ConfirmationStatus.NO_TRADE,
                zone=zone,
                market_structure=market_structure,
                reasons=reasons,
                structured=structured,
                composite_score=composite,
                trend_alignment=trend_alignment,
                htf_direction=market_structure.direction,
                zone_quality_tier=quality_score.tier,
                zone_quality_score=quality_score.total_score,
                fvg_confluence=fvg_conf,
                ob_confluence=ob_conf,
                signal=None,
            )

    def confirm_from_detection_result(
        self,
        detection_result: ZoneDetectionResult,
        current_price: float,
        htf_trend: Optional[TrendDirection] = None,
        fvg_zones: Optional[List[FVG]] = None,
        ob_zones: Optional[List[Any]] = None,
    ) -> List[EntryConfirmationResult]:
        """Run confirmation on all zones from a detection result.

        Args:
            detection_result: Output from detect_zones()
            current_price: Current market price
            htf_trend: Optional override for HTF trend (uses detection result's
                       market_structure if not provided)
            fvg_zones: Optional FVGs for confluence check
            ob_zones: Optional order blocks (placeholder)

        Returns:
            List of EntryConfirmationResult, one per zone
        """
        market_structure = detection_result.market_structure

        # If htf_trend override provided, create a modified structure
        if htf_trend is not None and htf_trend != market_structure.direction:
            market_structure = MarketStructure(
                direction=htf_trend,
                higher_highs=market_structure.higher_highs,
                higher_lows=market_structure.higher_lows,
                lower_highs=market_structure.lower_highs,
                lower_lows=market_structure.lower_lows,
                consolidation=market_structure.consolidation,
                consolidation_threshold=market_structure.consolidation_threshold,
            )

        results: List[EntryConfirmationResult] = []

        # Separate zones by direction for opposing zone calculation
        demand_zones = [z for z in detection_result.zones
                        if z.zone_direction == ZoneDirection.DEMAND]
        supply_zones = [z for z in detection_result.zones
                        if z.zone_direction == ZoneDirection.SUPPLY]

        for zone in detection_result.zones:
            opposing = supply_zones if zone.zone_direction == ZoneDirection.DEMAND else demand_zones
            result = self.confirm_entry(
                zone=zone,
                market_structure=market_structure,
                current_price=current_price,
                fvg_zones=fvg_zones,
                ob_zones=ob_zones,
                opposing_zones=opposing,
            )
            results.append(result)

        return results

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _assess_trend_alignment(
        self,
        zone: SupplyDemandZone,
        market_structure: MarketStructure,
    ) -> str:
        """Assess whether zone direction aligns with market trend.

        - DEMAND zones are "with_trend" in BULLISH trends (buying pressure)
        - SUPPLY zones are "with_trend" in BEARISH trends (selling pressure)
        - NEUTRAL trend → treated as "neutral" alignment

        [UNDEFINED_RULE: HTF trend alignment computation]
        - How to determine "with-trend" vs "counter-trend"?
        - What HTF constitutes the trend (D1? W1?)?
        - Implementation uses the provided market_structure direction —
          actual HTF selection must be configured through backtesting.
        """
        direction = market_structure.direction

        if direction == TrendDirection.NEUTRAL:
            return "neutral"

        if zone.zone_direction == ZoneDirection.DEMAND:
            return "with_trend" if direction == TrendDirection.BULLISH else "counter_trend"
        elif zone.zone_direction == ZoneDirection.SUPPLY:
            return "with_trend" if direction == TrendDirection.BEARISH else "counter_trend"

        return "neutral"

    def _trend_alignment_score(self, alignment: str) -> float:
        """Convert trend alignment to a numeric score (0.0–1.0).

        PLACEHOLDER — will be tuned through backtesting.
        No profitability assumption encoded.
        """
        mapping = {
            "with_trend": 1.0,
            "neutral": 0.5,
            "counter_trend": 0.3,
            "unknown": 0.0,
        }
        return mapping.get(alignment, 0.0)

    def _check_fvg_confluence(
        self,
        zone: SupplyDemandZone,
        fvg_list: List[FVG],
    ) -> bool:
        """Check if any FVG overlaps with the zone boundaries.

        Confluence exists when an FVG gap falls within or near
        the zone's proximal-distal range.

        [UNDEFINED_RULE: FVG priority vs S/D zone priority]
        - Confluence scoring between FVG and zones is configurable.
        - This is a binary overlap check — scoring weights are placeholders.
        """
        if not fvg_list:
            return False

        zone_low = min(zone.proximal, zone.distal)
        zone_high = max(zone.proximal, zone.distal)
        overlap_threshold = abs(zone_high - zone_low) * 0.5  # 50% of zone range

        for fvg in fvg_list:
            # Check if FVG gap overlaps with zone range
            gap_low = min(fvg.gap_low, fvg.gap_high)
            gap_high = max(fvg.gap_low, fvg.gap_high)
            overlap = self._range_overlap(zone_low, zone_high, gap_low, gap_high)
            if overlap >= overlap_threshold:
                return True
            # Also check proximity (FVG within 1 zone-range distance)
            if abs(fvg.gap_low - zone_low) < overlap_threshold or \
               abs(fvg.gap_high - zone_high) < overlap_threshold:
                return True

        return False

    def _check_ob_confluence(
        self,
        zone: SupplyDemandZone,
        ob_list: List[Any],
    ) -> bool:
        """Check if any Order Block overlaps with the zone.

        [UNDEFINED_RULE: Order Block detection criteria]
        - What distinguishes a valid OB from market noise?
        - Should OBs be integrated into the S/D zone system or separate?
        - OB module is NOT yet implemented. This returns False as a placeholder.
        """
        # OB detection not yet implemented per STRATEGY_SPEC UNDEFINED_RULES
        # Return False — no confluence detected (no OB module to check against)
        return False

    @staticmethod
    def _range_overlap(a_low: float, a_high: float,
                       b_low: float, b_high: float) -> float:
        """Calculate overlap amount between two ranges.

        Returns 0.0 if no overlap.
        """
        if a_high < b_low or b_high < a_low:
            return 0.0
        return min(a_high, b_high) - max(a_low, b_low)

    def _build_result(
        self,
        status: ConfirmationStatus,
        zone: SupplyDemandZone,
        market_structure: MarketStructure,
        reasons: List[str],
        structured: List[ConfirmationReason],
        composite_score: float,
        trend_alignment: str,
        htf_direction: TrendDirection,
        zone_quality_tier: str,
        zone_quality_score: float,
        fvg_confluence: bool,
        ob_confluence: bool,
        signal: Optional[EntrySignal],
    ) -> EntryConfirmationResult:
        """Build a structured EntryConfirmationResult."""
        return EntryConfirmationResult(
            status=status,
            signal=signal,
            reasons=reasons,
            structured_reasons=structured,
            composite_score=composite_score,
            trend_alignment=trend_alignment,
            htf_direction=htf_direction,
            zone_direction=zone.zone_direction,
            zone_quality_tier=zone_quality_tier,
            zone_quality_score=zone_quality_score,
            fvg_confluence=fvg_confluence,
            ob_confluence=ob_confluence,
            zone_id=zone.zone_id,
            zone_type="PV" if zone.zone_type == ZoneType.PEAK_VALLEY else "CP",
            symbol=zone.symbol,
            timeframe=zone.timeframe,
        )
