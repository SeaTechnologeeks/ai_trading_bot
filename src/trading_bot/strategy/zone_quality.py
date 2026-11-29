"""
Zone Quality Engine Module.

Provides raw feature extraction for zone quality scoring.
All weights MUST be configurable - will determine optimal weights through backtesting.
No hardcoded profitability assumptions.

This module does NOT determine trade size or risk limits - those are enforced
by the existing risk_controls.py module.
"""

from __future__ import annotations

from typing import Any, Dict, List, NamedTuple, Optional, Union

from ..types import TradeSide, TradeSignal
from .market_structure import TrendDirection, MarketStructure
from .zone_detection import (
    ZoneType, ZoneDirection, ZoneStatus, ZoneProximity,
    ZoneBaseInfo, ZoneDepartureInfo, SupplyDemandZone,
    ZoneTestResult, ZoneQualityFeatures as ZF, ZoneDetectionResult
)


class ZoneQualityScore(NamedTuple):
    """Quality score result from ZoneQualityEngine."""
    total_score: float
    component_scores: Dict[str, float]  # named feature -> score
    tier: str  # "A+", "A", "B", "C", "D"
    recommendations: List[str]  # actionable recommendations


class ZoneQualityEngine:
    """Extracts raw features and computes quality scores for S/D zones.
    
    CRITICAL: This engine does NOT assign trade profitability.
    It ONLY exposes raw features that CAN be weighted and tested through backtesting.
    All weights are CONFIGURABLE and will be determined empirically.
    """
    
    def __init__(
        self,
        weights: Optional[Dict[str, float]] = None,
    ) -> None:
        """Initialize quality engine with optional weight configuration.
        
        Args:
            weights: Dict mapping feature names to weights. 
                     If None, defaults will be used (marked as placeholders).
        """
        self.weights = weights or self._default_weights()
    
    def _default_weights(self) -> Dict[str, float]:
        """Default weight placeholders - MUST be determined through backtesting.
        
        These are INITIAL PLACEHOLDERS only. Do NOT use for production 
        without backtesting validation.
        """
        return {
            "base_candle_count": 1.0,      # placeholder
            "single_candle_base": 1.0,     # placeholder
            "doji_base": 1.0,              # placeholder
            "departure_strength": 1.0,     # placeholder
            "freshness": 1.0,              # placeholder - higher is better up to point
            "previous_test_count": 1.0,    # placeholder
            "atr_at_creation": 1.0,        # placeholder
            "htf_trend_alignment": 1.0,    # placeholder - with-trend better
            "distance_to_opposing_zone": 1.0,  # placeholder - closer is typically better
            "fvg_confluence": 1.0,         # placeholder
            "ob_confluence": 1.0,          # placeholder
            "pv_cp_classification": 1.0,   # placeholder - PV vs CP to be tested
        }
    
    def extract_features(
        self,
        zone: SupplyDemandZone,
        market_structure: MarketStructure,
        current_price: float,
        opposing_zones: List[SupplyDemandZone] = None,
    ) -> ZoneQualityFeatures:
        """Extract raw features from a zone for quality scoring.
        
        All returned features are raw data - weights are applied separately.
        
        Args:
            zone: The S/D zone to evaluate
            market_structure: Current market structure context
            current_price: Current market price
            opposing_zones: List of opposing zones for distance calculation
        
        Returns:
            ZoneQualityFeatures with all raw feature values
        """
        # Base candle characteristics
        base_candle_count = zone.base_info.base_candle_count
        is_single_candle_base = zone.base_info.base_candle_count == 1
        
        # Doji detection: if body is small relative to candle range
        is_doji_base = self._is_doji_base(zone.base_info)
        
        # Departure strength
        departure_strength = zone.last_departure.strength if zone.last_departure else "unknown"
        
        # Freshness
        freshness = zone.freshness
        previous_test_count = zone.previous_test_count
        
        # ATR at creation
        atr_at_creation = zone.atr_at_creation if zone.atr_at_creation else 0.0
        
        # HTF trend alignment
        htf_trend = zone.htf_trend
        
        # Distance to opposing zone
        distance_to_opposing = self._calculate_distance_to_opposing_zone(
            zone, opposing_zones or []
        )
        
        # Confluence features
        fvg_confluence = zone.fvg_present
        ob_confluence = zone.ob_present
        
        # PV/CP classification
        pv_cp = "PV" if zone.zone_type == ZoneType.PEAK_VALLEY else "CP"
        
        return ZoneQualityFeatures(
            base_candle_count=base_candle_count,
            is_single_candle_base=is_single_candle_base,
            is_doji_base=is_doji_base,
            departure_strength=departure_strength,
            freshness=freshness,
            previous_test_count=previous_test_count,
            atr_at_creation=atr_at_creation,
            htf_trend_alignment=htf_trend,
            distance_to_opposing_zone=distance_to_opposing,
            fvg_confluence=fvg_confluence,
            ob_confluence=ob_confluence,
            pv_cp_classification=pv_cp,
        )
    
    def _is_doji_base(self, base_info: ZoneBaseInfo) -> bool:
        """Check if base formation was a doji candle.
        
        A doji has approximately equal open and close, 
        meaning small body relative to total candle range.
        """
        # Body size = |open - close|, we don't have open/close in base_info
        # Use a simple heuristic: 1-candle bases with any orientation 
        # can be doji-like, but we need actual candle data
        # For now: mark single-candle bases as potential doji candidates
        return base_info.base_candle_count == 1  # placeholder - needs candle data
    
    def _calculate_distance_to_opposing_zone(
        self,
        zone: SupplyDemandZone,
        opposing_zones: List[SupplyDemandZone],
    ) -> float:
        """Calculate distance from zone to nearest opposing zone.
        
        Returns distance in price units. If no opposing zones,
        returns a large value (no proximity concern).
        """
        if not opposing_zones:
            return 999999.0  # effectively "no opposing zone"
        
        # Simple distance calculation - nearest opposing zone boundary
        min_dist = 999999.0
        for opp_zone in opposing_zones:
            # Determine direction-appropriate distance
            if zone.zone_direction == ZoneDirection.DEMAND:
                # For demand zone, measure distance to nearest supply zone below
                if opp_zone.zone_direction == ZoneDirection.SUPPLY:
                    # Distance from our proximal (below) to their proximal (above)
                    dist = opp_zone.proximal - zone.proximal
                    min_dist = min(min_dist, max(0, dist))
            elif zone.zone_direction == ZoneDirection.SUPPLY:
                # For supply zone, measure distance to nearest demand zone above
                if opp_zone.zone_direction == ZoneDirection.DEMAND:
                    dist = opp_zone.proximal - zone.proximal
                    min_dist = min(min_dist, max(0, dist))
        
        return min_dist if min_dist != 999999.0 else 999999.0
    
    def compute_score(
        self,
        features: ZoneQualityFeatures,
    ) -> ZoneQualityScore:
        """Compute quality score from extracted features.
        
        CRITICAL: This applies PRELIMINARY weights only. All weights MUST 
        be determined through backtesting. Do NOT use scores for trading 
        decisions without backtesting validation.
        
        The score formula is a PRELIMINARY PLACEHOLDER. The actual formula
        and weight values will be determined through backtesting experimentation.
        """
        # PRELIMINARY PLACEHOLDER - DO NOT USE FOR TRADING DECISIONS
        # This formula will be determined through backtesting
        weights = self.weights
        
        # Extract feature values
        fc = float(features.base_candle_count)
        scb = 1.0 if features.is_single_candle_base else 0.0
        db = 1.0 if features.is_doji_base else 0.0
        ds = self._strength_weight(features.departure_strength)
        fres = float(features.freshness)
        ptc = float(features.previous_test_count)
        atr = max(0.01, features.atr_at_creation)  # avoid zero
        if features.htf_trend_alignment == TrendDirection.BULLISH or features.htf_trend_alignment == TrendDirection.BEARISH:
            htf = 1.0
        else:
            htf = 0.5  # simplified
        dist = features.distance_to_opposing_zone
        fvg = 1.0 if features.fvg_confluence else 0.0
        ob = 1.0 if features.ob_confluence else 0.0
        pv_cp = 1.0 if features.pv_cp_classification == "PV" else 0.5  # simplified
        
        # PRELIMINARY weighted sum - weights are placeholders
        # INVALID for production use without backtesting
        raw_score = (
            fc * weights.get("base_candle_count", 1.0) +
            scb * weights.get("single_candle_base", 1.0) +
            db * weights.get("doji_base", 1.0) +
            ds * weights.get("departure_strength", 1.0) +
            fres * weights.get("freshness", 1.0) +
            ptc * weights.get("previous_test_count", 1.0) +
            atr * weights.get("atr_at_creation", 1.0) +
            htf * weights.get("htf_trend_alignment", 1.0) +
            (1.0 / max(1.0, dist) * 10) * weights.get("distance_to_opposing_zone", 1.0) +  # inverse distance
            fvg * weights.get("fvg_confluence", 1.0) +
            ob * weights.get("ob_confluence", 1.0) +
            pv_cp * weights.get("pv_cp_classification", 1.0)
        )
        
        # Normalize to 0-100 range (placeholder normalization)
        total_score = min(100.0, max(0.0, raw_score / 10.0))  # arbitrary division
        
        # Tier classification
        if total_score >= 80:
            tier = "A+"
        elif total_score >= 65:
            tier = "A"
        elif total_score >= 50:
            tier = "B"
        elif total_score >= 35:
            tier = "C"
        else:
            tier = "D"
        
        # Generate recommendations based on features (no profitability claims)
        recommendations = self._generate_recommendations(features)
        
        component_scores = {
            "base_candle_count": fc / 10.0 if fc else 0.0,
            "single_candle_base": scb,
            "doji_base": db,
            "departure_strength": ds,
            "freshness": fres / 10.0 if fres else 0.0,
            "previous_test_count": ptc / 10.0 if ptc else 0.0,
            "atr_at_creation": min(1.0, atr / 0.05) if atr else 0.0,  # arbitrary normalization
            "htf_trend_alignment": htf,
            "distance_to_opposing_zone": min(1.0, 10.0 / max(0.01, dist)) if dist < 999999 else 0.0,
            "fvg_confluence": fvg,
            "ob_confluence": ob,
            "pv_cp_classification": pv_cp,
        }
        
        return ZoneQualityScore(
            total_score=total_score,
            component_scores=component_scores,
            tier=tier,
            recommendations=recommendations,
        )
    
    def _strength_weight(self, strength: str) -> float:
        """Convert departure strength to numeric weight.
        
        PLACEHOLDER mapping - will be empirically determined through backtesting.
        """
        strength_map = {
            "weak": 0.3,
            "normal": 0.6,
            "strong": 0.8,
            "explosive": 1.0,
        }
        return strength_map.get(strength, 0.5)  # default placeholder
    
    def _generate_recommendations(
        self,
        features: ZoneQualityFeatures,
    ) -> List[str]:
        """Generate actionable recommendations from features.
        
        These are FEATURE-BASED suggestions, NOT profitability claims.
        All recommendations must be validated through backtesting.
        """
        recs = []
        
        # Freshness recommendations
        if features.freshness <= 1:
            recs.append("Fresh zone - first test opportunity")
        elif features.freshness >= 3:
            recs.append("Well-tested zone - consider strength of last reversal")
        
        # Base candle recommendations
        if features.is_single_candle_base:
            recs.append("Single candle base - fast formation, high reactivity")
        if features.is_doji_base:
            recs.append("Doji base - indecision, watch for breakout direction")
        
        # Departure strength
        if features.departure_strength == "explosive":
            recs.append("Explosive departure - strong momentum, quality zone")
        elif features.departure_strength == "weak":
            recs.append("Weak departure - may indicate lack of conviction")
        
        # HTF trend
        if features.htf_trend_alignment != TrendDirection.NEUTRAL:
            recs.append(f"HTF trend aligned: {features.htf_trend_alignment.name} - favor trend-direction trades")
        
        # Confluence
        if features.fvg_confluence:
            recs.append("FVG confluence present - adds zone quality")
        if features.ob_confluence:
            recs.append("Order Block confluence present - adds zone quality")
        
        # PV vs CP
        if features.pv_cp_classification == "PV":
            recs.append("PV zone - peak/valley formation, reaction potential")
        else:
            recs.append("CP zone - continuation pattern, trend-following")
        
        return recs
    
    def evaluate_zone(
        self,
        zone: SupplyDemandZone,
        market_structure: MarketStructure,
        current_price: float,
        opposing_zones: List[SupplyDemandZone] = None,
    ) -> Dict[str, Any]:
        """Full zone evaluation - extract features and compute score.
        
        Returns dict with all information for the orchestrator to make decisions.
        Does NOT make actual trade recommendations - that's the orchestrator's role.
        """
        features = self.extract_features(zone, market_structure, current_price, opposing_zones)
        score = self.compute_score(features)
        
        return {
            "zone_id": zone.zone_id,
            "zone_type": zone.zone_type.name,
            "zone_direction": zone.zone_direction.name,
            "quality_score": score.total_score,
            "quality_tier": score.tier,
            "raw_features": {
                "base_candle_count": features.base_candle_count,
                "is_single_candle_base": features.is_single_candle_base,
                "is_doji_base": features.is_doji_base,
                "departure_strength": features.departure_strength,
                "freshness": features.freshness,
                "previous_test_count": features.previous_test_count,
                "atr_at_creation": features.atr_at_creation,
                "htf_trend_alignment": features.htf_trend_alignment.name,
                "distance_to_opposing_zone": features.distance_to_opposing_zone,
                "fvg_confluence": features.fvg_confluence,
                "ob_confluence": features.ob_confluence,
                "pv_cp_classification": features.pv_cp_classification,
            },
            "recommendations": score.recommendations,
            "component_scores": score.component_scores,
        }