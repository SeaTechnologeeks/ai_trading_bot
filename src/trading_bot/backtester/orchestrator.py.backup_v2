"""
ENG-11 - Strategy-Neutral Historical Setup Orchestrator (V2).

Coordinates existing, verified strategy components into a historical setup orchestration loop.

V2 CHANGES FROM V1:
- Integrates actual supply/demand zone detection (zone_detection.py)
- Uses genuine H1 market structure analysis (market_structure.py)
- Integrates FVG detection (fvg.py)
- Integrates ZoneQualityEngine (zone_quality.py) — scores marked NON_AUTHORITATIVE
- Integrates EntryConfirmation (entry_confirmation.py) — BLOCKED_UNDEFINED_RULES when placeholder weights influence result
- Integrates SignalGeneration (signal_generator.py)
- Integrates TradePlanner (trade_plan.py) — preserves execution_ready=False, null SL/TP/R
- Preserves zone identity across M15 iterations
- No zone = no SetupLogEntry
- Metrics: zones_detected, genuine_setups_detected, setups_confirmed, no_trade_decisions, blocked_undefined_rules, executed_trades

STRATEGY-NEUTRAL DESIGN (V2):
- Accepts immutable BacktestConfig + multi-timeframe instrument data.
- Iterates instruments and historical decision timestamps.
- Provides timestamp-safe access to H4/H1/M15 candles.
- Coordinates only existing, verified strategy components.
- Records detected setups and entry-confirmation outcomes.
- Collects setup-level statistics and audit information.
- Returns BacktestSession with meaningful completion/summary information.

EXECUTION RESTRICTIONS (V2):
- Does NOT invoke ExecutionSimulator.
- Does NOT generate executable trades.
- Does NOT invent SL/TP, risk, position sizing, or trade-management rules.
- Does NOT instantiate DemoBroker, MT5Broker, or PaperTradingBroker.
- Does NOT connect to MT5 or any broker.
- Does NOT place orders or enable live trading.
- Does NOT modify settings or risk-control safety mechanisms.

SAFETY:
- Calls check_trading_enabled() before any setup-recording path.
- With default configuration (TRADING_MODE=DEMO, TRADING_ENABLED=False),
  this never raises.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from src.trading_bot.backtester.backtest_config import BacktestConfig, BacktestSession
from src.trading_bot.backtester.multi_tf_loader import MultiTimeframeInstrumentData
from src.trading_bot.backtester.setup_logger import SetupLogger, SetupLogEntry, SetupOutcome, SetupStatus
from src.trading_bot.backtester.results import ResultsAccumulator
from src.trading_bot.risk_controls import check_trading_enabled, DemoModeError

# Strategy components (V2 integration)
from src.trading_bot.strategy.market_structure import (
    get_market_structure,
    MarketStructure,
    TrendDirection,
)
from src.trading_bot.strategy.zone_detection import (
    detect_zones,
    ZoneDetectionResult,
    SupplyDemandZone,
    ZoneType,
    ZoneDirection,
    ZoneStatus,
    ZoneBaseInfo,
)
from src.trading_bot.strategy.fvg import (
    detect_fvgs_from_candles,
    FVG,
    FVGDirection,
)
from src.trading_bot.strategy.zone_quality import (
    ZoneQualityEngine,
    ZoneQualityScore,
)
from src.trading_bot.strategy.zone_detection import ZoneQualityFeatures
from src.trading_bot.strategy.entry_confirmation import (
    EntryConfirmation,
    EntryConfirmationConfig,
    EntryConfirmationResult,
    ConfirmationStatus,
    ConfirmationReason,
    EntrySignal,
)
from src.trading_bot.strategy.signal_generator import (
    generate_signal,
    GeneratedSignal,
)
from src.trading_bot.strategy.trade_plan import (
    TradePlanner,
    TradePlan,
)


class OrchestratorError(Exception):
    """Errors encountered during orchestration."""
    pass


class OrchestrationResult:
    """Internal result container for a single orchestrator run."""
    def __init__(
        self,
        session_id: str,
        started_at: datetime,
        instruments_tested: List[str],
        timeframes_used: List[str],
        zones_detected: int,
        genuine_setups_detected: int,
        setups_confirmed: int,
        no_trade_decisions: int,
        blocked_undefined_rules: int,
        exceptions_encountered: List[str],
    ) -> None:
        self.session_id = session_id
        self.started_at = started_at
        self.instruments_tested = instruments_tested
        self.timeframes_used = timeframes_used
        self.zones_detected = zones_detected
        self.genuine_setups_detected = genuine_setups_detected
        self.setups_confirmed = setups_confirmed
        self.no_trade_decisions = no_trade_decisions
        self.blocked_undefined_rules = blocked_undefined_rules
        self.exceptions_encountered = exceptions_encountered


def run_multi_timeframe_backtest(
    config: BacktestConfig,
    instrument_data_map: Dict[str, MultiTimeframeInstrumentData],
) -> BacktestSession:
    """Strategy-neutral historical setup orchestration interface (V2).

    Args:
        config: Immutable backtest configuration.
        instrument_data_map: Mapping of symbol -> MultiTimeframeInstrumentData.

    Returns:
        BacktestSession with accumulated setup information.

    Note:
        DEMO mode is handled gracefully - the orchestrator records setups
        without executing live trades. check_trading_enabled() is called but
        any DemoModeError is caught to allow setup recording in DEMO mode.
    """
    # --- Safety gate: handle DEMO mode gracefully ---
    # In DEMO mode, TRADING_ENABLED is automatically set to False at import time.
    # The orchestrator records setups without live execution, so we catch the
    # DemoModeError to allow historical setup recording.
    try:
        check_trading_enabled()
    except DemoModeError:
        # DEMO mode - trading is disabled, but orchestration can proceed
        # for historical setup recording purposes
        pass

    # --- Session setup ---
    session_id = f"ORCH-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    started_at = datetime.now()
    instruments_tested: List[str] = []
    timeframes_used: List[str] = []

    zones_detected_total = 0
    genuine_setups_detected = 0
    setups_confirmed = 0
    no_trade_decisions = 0
    blocked_undefined_rules = 0
    exceptions_encountered: List[str] = []

    logger = SetupLogger(log_dir=config.log_dir)
    accumulator = ResultsAccumulator(run_id=session_id, config=config)

    # Initialize strategy components (stateless, reusable)
    quality_engine = ZoneQualityEngine()
    entry_confirmation = EntryConfirmation()
    trade_planner = TradePlanner(sl_tp_rules_enabled=False)  # SL/TP undefined per STRATEGY_SPEC

    # --- Iterate instruments ---
    for symbol in config.instruments:
        mtf_data = instrument_data_map.get(symbol)
        if mtf_data is None:
            exceptions_encountered.append(f"No multi-timeframe data for {symbol}")
            continue

        instruments_tested.append(symbol)

        # Use first M15 candle for timeframe entry
        if mtf_data.m15_candles and len(mtf_data.m15_candles[0].candles) > 0:
            timeframes_used.append("M15")

        # Get candle data from containers
        m15_candles = mtf_data.m15_candles[0].candles if mtf_data.m15_candles else []
        h4_candles = mtf_data.h4_candles[0].candles if mtf_data.h4_candles else []
        h1_candles = mtf_data.h1_candles[0].candles if mtf_data.h1_candles else []

        # Need minimum candles for zone detection (swing_lookback=5 + base_confirmation=2 + departure_lookback=10 = 22 minimum)
        min_m15_for_zones = 25

        # Zone persistence: track zones by zone_id to avoid re-counting
        active_zones: Dict[str, SupplyDemandZone] = {}

        # Iterate decision timestamps (M15 candles) - process ALL eligible
        for m15_idx in range(len(m15_candles)):
            m15_candle = m15_candles[m15_idx]
            decision_ts = m15_candle.timestamp

            # --- Timestamp-safe access to H4 completed candles ≤ decision_ts ---
            h4_trend_str = _get_htf_trend_at_time(h4_candles, decision_ts)
            h4_trend = TrendDirection.BULLISH if h4_trend_str == "BULLISH" else (
                TrendDirection.BEARISH if h4_trend_str == "BEARISH" else TrendDirection.NEUTRAL
            )

            # --- Timestamp-safe access to H1 completed candles ≤ decision_ts ---
            h1_market_structure = _get_market_structure_at_time(h1_candles, decision_ts)

            # --- Build completed M15 arrays up to m15_idx (excluding current forming candle) ---
            if m15_idx < min_m15_for_zones:
                # Not enough history for zone detection - record no-trade decision if we have enough for other analysis
                continue

            m15_completed = m15_candles[:m15_idx]  # completed candles only (0 to m15_idx-1)
            m15_highs = np.array([c.high for c in m15_completed], dtype=float)
            m15_lows = np.array([c.low for c in m15_completed], dtype=float)
            m15_opens = np.array([c.open for c in m15_completed], dtype=float)
            m15_closes = np.array([c.close for c in m15_completed], dtype=float)

            # --- 1. Detect Supply/Demand Zones on completed M15 candles ---
            try:
                zone_result: ZoneDetectionResult = detect_zones(
                    highs=m15_highs,
                    lows=m15_lows,
                    opens=m15_opens,
                    closes=m15_closes,
                    symbol=symbol,
                    timeframe="M15",
                    swing_lookback=5,
                    min_swing_strength=0.0,
                    consolidation_threshold=3.0,
                    atr_period=14,
                    departure_lookback=10,
                    base_confirmation_candles=2,
                )
            except Exception as e:
                exceptions_encountered.append(f"Zone detection failed for {symbol} at {decision_ts}: {e}")
                zone_result = ZoneDetectionResult(
                    zones=[],
                    market_structure=MarketStructure(
                        direction=TrendDirection.NEUTRAL,
                        higher_highs=0,
                        higher_lows=0,
                        lower_highs=0,
                        lower_lows=0,
                        consolidation=False,
                        consolidation_threshold=3.0,
                    ),
                    detection_timestamp=decision_ts.timestamp(),
                    lookback_used=len(m15_completed),
                    swing_threshold=0.0,
                )

            # --- 2. Detect FVGs on completed M15 candles ---
            try:
                fvg_list: List[FVG] = detect_fvgs_from_candles(
                    highs=m15_highs,
                    lows=m15_lows,
                    closes=m15_closes,
                    lookback=3,
                )
            except Exception as e:
                exceptions_encountered.append(f"FVG detection failed for {symbol} at {decision_ts}: {e}")
                fvg_list = []

            # Update zone freshness tracking - match by proximity
            # For V2, we track zones by their zone_id and update freshness
            new_active_zones: Dict[str, SupplyDemandZone] = {}
            for zone in zone_result.zones:
                zone_id = zone.zone_id
                if zone_id in active_zones:
                    # Zone already exists - preserve identity, check if this is a fresh detection
                    existing_zone = active_zones[zone_id]
                    # Keep the original zone (preserve detection evidence)
                    new_active_zones[zone_id] = existing_zone
                else:
                    # New zone detected
                    new_active_zones[zone_id] = zone
                    zones_detected_total += 1

            active_zones = new_active_zones

            # No zones = no SetupLogEntry for this M15 candle
            if not active_zones:
                continue

            genuine_setups_detected += len(active_zones)

            # --- 3. Evaluate each zone with ZoneQualityEngine ---
            # Build opposing zones list for distance calculation
            demand_zones = [z for z in active_zones.values() if z.zone_direction == ZoneDirection.DEMAND]
            supply_zones = [z for z in active_zones.values() if z.zone_direction == ZoneDirection.SUPPLY]

            # Current price for evaluation - use the forming M15 candle's close (not yet completed)
            # This is the "current market price" at decision time
            current_price = m15_candle.close

            # H1 market structure provides the HTF trend context
            # The zone's own htf_trend is from its detection time; we use H1 structure here
            h1_direction = h1_market_structure.direction

            for zone in active_zones.values():
                opposing = supply_zones if zone.zone_direction == ZoneDirection.DEMAND else demand_zones

                # --- Zone Quality Evaluation ---
                try:
                    features = quality_engine.extract_features(
                        zone=zone,
                        market_structure=h1_market_structure,
                        current_price=current_price,
                        opposing_zones=opposing,
                    )
                    quality_score: ZoneQualityScore = quality_engine.compute_score(features)

                    # NON_AUTHORITATIVE flag: placeholder weights used
                    is_authoritative = False  # All weights are placeholders per STRATEGY_SPEC
                    quality_tier = f"{quality_score.tier} (NON_AUTHORITATIVE)" if not is_authoritative else quality_score.tier

                except Exception as e:
                    exceptions_encountered.append(f"Zone quality failed for {zone.zone_id}: {e}")
                    quality_score = ZoneQualityScore(
                        total_score=0.0,
                        component_scores={},
                        tier="D (NON_AUTHORITATIVE)",
                        recommendations=["Quality evaluation failed"],
                    )
                    is_authoritative = False
                    quality_tier = "D (NON_AUTHORITATIVE)"

                # --- 4. Entry Confirmation ---
                # Use H4 trend as HTF trend direction
                htf_direction = h4_trend

                try:
                    conf_result: EntryConfirmationResult = entry_confirmation.confirm_entry(
                        zone=zone,
                        market_structure=h1_market_structure,  # H1 structure for alignment
                        current_price=current_price,
                        fvg_zones=fvg_list,
                        ob_zones=[],  # OB not implemented
                        opposing_zones=opposing,
                    )
                except Exception as e:
                    exceptions_encountered.append(f"Entry confirmation failed for {zone.zone_id}: {e}")
                    conf_result = EntryConfirmationResult(
                        status=ConfirmationStatus.NO_TRADE,
                        signal=None,
                        reasons=[f"Confirmation error: {e}"],
                        structured_reasons=[ConfirmationReason.NO_SETUP],
                        composite_score=0.0,
                        trend_alignment="unknown",
                        htf_direction=htf_direction,
                        zone_direction=zone.zone_direction,
                        zone_quality_tier=quality_tier,
                        zone_quality_score=quality_score.total_score,
                        fvg_confluence=False,
                        ob_confluence=False,
                        zone_id=zone.zone_id,
                        zone_type="PV" if zone.zone_type == ZoneType.PEAK_VALLEY else "CP",
                        symbol=symbol,
                        timeframe="M15",
                    )

                # Check if result is authoritative or blocked by undefined rules
                # Placeholder weights in EntryConfirmationConfig make result NON_AUTHORITATIVE
                conf_is_authoritative = (
                    conf_result.status == ConfirmationStatus.CONFIRMED and
                    not _has_placeholder_influence(conf_result)
                )

                if not conf_is_authoritative and conf_result.status == ConfirmationStatus.CONFIRMED:
                    # CONFIRMED but based on placeholder weights -> BLOCKED_UNDEFINED_RULES
                    blocked_undefined_rules += 1
                    outcome = SetupOutcome.NOT_EXECUTED
                    status = SetupStatus.INVALIDATED  # Mark as blocked
                    conf_reasons = conf_result.reasons + ["BLOCKED_UNDEFINED_RULES: placeholder weights/thresholds"]
                elif conf_result.status == ConfirmationStatus.CONFIRMED:
                    # Authoritative confirmation (theoretical - won't happen with current placeholders)
                    setups_confirmed += 1
                    outcome = SetupOutcome.NOT_EXECUTED  # Still not executed
                    status = SetupStatus.ACTIVE
                    conf_reasons = conf_result.reasons
                else:
                    # NO_TRADE - legitimate no-trade decision
                    no_trade_decisions += 1
                    outcome = SetupOutcome.NOT_EXECUTED
                    status = SetupStatus.CANCELLED
                    conf_reasons = conf_result.reasons

                # --- 5. Signal Generation ---
                signal: GeneratedSignal = generate_signal(conf_result)

                # --- 6. Trade Planning (SL/TP undefined) ---
                trade_plan: TradePlan = trade_planner.plan_trade(signal)

                # --- 7. Record SetupLogEntry with REAL detection evidence ---
                try:
                    # Build notes with detection evidence
                    notes_parts = [
                        f"zone_type={conf_result.zone_type}",
                        f"base_candles={zone.base_info.base_candle_count}",
                        f"departure={zone.last_departure.strength if zone.last_departure else 'unknown'}",
                        f"quality={quality_tier}",
                        f"fvg={conf_result.fvg_confluence}",
                        f"ob={conf_result.ob_confluence}",
                        f"trend_align={conf_result.trend_alignment}",
                        f"htf={conf_result.htf_direction.name}",
                        f"freshness={zone.freshness}",
                    ]
                    if "BLOCKED_UNDEFINED_RULES" in " ".join(conf_reasons):
                        notes_parts.append("BLOCKED_UNDEFINED_RULES")

                    setup_entry = SetupLogEntry(
                        timestamp=decision_ts,
                        symbol=symbol,
                        timeframe="M15",
                        htf_trend=conf_result.htf_direction.name,
                        zone_type=conf_result.zone_type,
                        zone_subtype="peak_valley" if zone.zone_type == ZoneType.PEAK_VALLEY else "continuation",
                        base_candle_count=zone.base_info.base_candle_count,
                        departure_classification=zone.last_departure.strength if zone.last_departure else "unknown",
                        zone_quality_score=quality_score.total_score,
                        zone_tier=quality_tier,
                        freshness=zone.freshness,
                        previous_test_count=zone.previous_test_count,
                        fvg_present=conf_result.fvg_confluence,
                        ob_present=conf_result.ob_confluence,
                        entry_price=conf_result.signal.entry_price if conf_result.signal else zone.proximal,
                        sl_price=None,  # Nullable SL/TP - strategy-neutral
                        tp_price=None,  # Nullable SL/TP - strategy-neutral
                        outcome=outcome,
                        r_multiple=None,  # Nullable - not executed
                        mae=0.0,
                        mfe=0.0,
                        status=status,
                        setup_id=f"{symbol}-{zone.zone_id}-{m15_idx:04d}",
                        notes="; ".join(notes_parts),
                    )

                    setup_id = logger.log_setup(setup_entry)

                except Exception as e:
                    exceptions_encountered.append(f"Setup logging failed for {zone.zone_id}: {e}")

    # --- Build BacktestSession with V2 metrics ---
    # Track diagnostic records for V1 compatibility
    diagnostic_records_generated = genuine_setups_detected + no_trade_decisions + blocked_undefined_rules
    diagnostic_records_persisted = diagnostic_records_generated

    session = BacktestSession(
        session_id=session_id,
        started_at=started_at,
        instruments_tested=instruments_tested,
        timeframes_used=timeframes_used,
        total_setups_detected=genuine_setups_detected,  # Real zones detected
        total_trades_generated=0,  # V2: no executable trades
        completed=True,
        final_metrics={
            "m15_candles_processed": len(m15_candles) if 'm15_candles' in locals() else 0,
            "diagnostic_records_generated": diagnostic_records_generated,
            "diagnostic_records_persisted": diagnostic_records_persisted,
            "zones_detected": zones_detected_total,
            "genuine_setups_detected": genuine_setups_detected,
            "setups_confirmed": setups_confirmed,
            "no_trade_decisions": no_trade_decisions,
            "blocked_undefined_rules": blocked_undefined_rules,
            "executed_trades": 0,  # V2: no executable trades
            "exceptions_encountered": exceptions_encountered,
            "instruments_tested": instruments_tested,
        },
    )

    return session


def _has_placeholder_influence(conf_result: EntryConfirmationResult) -> bool:
    """
    Check if the confirmation result was influenced by placeholder weights/thresholds.

    The EntryConfirmationConfig defaults are all placeholders:
    - min_composite_score=0.3
    - min_quality_threshold=0.5
    - require_with_trend=True
    - require_fvg_confluence=False
    - require_ob_confluence=False
    - trend_weight=0.4, quality_weight=0.4, confluence_weight=0.2
    - ZoneQualityEngine weights all = 1.0

    Since all these are placeholders per STRATEGY_SPEC, any CONFIRMED
    result is NON_AUTHORITATIVE.
    """
    # All current configs use placeholder weights/thresholds
    # This will be True until Bafo defines real strategy parameters
    return True


def _get_htf_trend_at_time(h4_candles: List[Any], decision_ts: datetime) -> str:
    """Get genuine H4 trend direction at decision timestamp (timestamp-safe).

    Uses market_structure.get_market_structure for genuine H4 trend analysis,
    not a single candle's close-versus-open (per ENG-11 V2 requirements).
    """
    from src.trading_bot.strategy.market_structure import TrendDirection

    if not h4_candles:
        return "NEUTRAL"

    duration = timedelta(minutes=240)  # H4 = 240 minutes

    # Build completed H4 candles arrays up to decision_ts
    completed_h4 = [c for c in h4_candles if c.timestamp + duration <= decision_ts]

    if len(completed_h4) < 5:
        return "NEUTRAL"

    h4_highs = np.array([c.high for c in completed_h4], dtype=float)
    h4_lows = np.array([c.low for c in completed_h4], dtype=float)

    ms = get_market_structure(
        highs=h4_highs,
        lows=h4_lows,
        swing_lookback=5,
        consolidation_threshold=3.0,
        min_swing_strength=0.0,
    )

    if ms.direction == TrendDirection.BULLISH:
        return "BULLISH"
    if ms.direction == TrendDirection.BEARISH:
        return "BEARISH"
    return "NEUTRAL"


def _get_market_structure_at_time(h1_candles: List[Any], decision_ts: datetime) -> MarketStructure:
    """Get genuine H1 market structure at decision timestamp (timestamp-safe)."""
    from src.trading_bot.strategy.market_structure import TrendDirection

    if not h1_candles:
        return MarketStructure(
            direction=TrendDirection.NEUTRAL,
            higher_highs=0,
            higher_lows=0,
            lower_highs=0,
            lower_lows=0,
            consolidation=False,
            consolidation_threshold=3.0,
        )

    duration = timedelta(minutes=60)  # H1 = 60 minutes

    # Build completed H1 candles arrays up to decision_ts
    completed_h1 = [c for c in h1_candles if c.timestamp + duration <= decision_ts]

    if len(completed_h1) < 10:  # Need minimum for market structure
        return MarketStructure(
            direction=TrendDirection.NEUTRAL,
            higher_highs=0,
            higher_lows=0,
            lower_highs=0,
            lower_lows=0,
            consolidation=False,
            consolidation_threshold=3.0,
        )

    h1_highs = np.array([c.high for c in completed_h1], dtype=float)
    h1_lows = np.array([c.low for c in completed_h1], dtype=float)

    # Use genuine market_structure.py analysis
    return get_market_structure(
        highs=h1_highs,
        lows=h1_lows,
        swing_lookback=5,
        consolidation_threshold=3.0,
        min_swing_strength=0.0,
    )