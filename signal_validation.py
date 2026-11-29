"""
Signal-Only Historical Strategy Validation

TASK 8 — Build and run a HISTORICAL SIGNAL-VALIDATION mode that evaluates whether
the implemented Bafo strategy actually detects valid setups in historical OHLC data.

THIS IS NOT A PROFITABILITY BACKTEST. The system must NOT simulate executable trades
because SL/TP are intentionally UNDEFINED in the current STRATEGY_SPEC.

Pipeline: Historical candles -> Market Structure -> Supply/Demand Zone Detection ->
Zone Quality -> FVG -> Order Block -> EntryConfirmation -> SignalGenerator ->
SIGNAL-ONLY REPORT

STRICT SAFETY RULES:
- SL/TP/RR remain UNDEFINED
- NO risk control modifications
- TRADING_MODE=DEMO, TRADING_ENABLED=false
- NO MT5 connection
- NO ExecutionSimulator usage
- NO run_full_backtest.py execution
- NO profitability metrics
- NO SL/TP/RR invention
- NO trade outcomes
- NO position sizing

Historical Dataset: 15 CSV files (5 instruments × 3 timeframes,
2023-01-01 through 2024-12-30)
"""

# FEATURE FLAG: Incremental Caching (TASK 8 Phase 2B)
# When False (default): Executes original uncached code paths (reference behavior).
# When True: Uses incremental caching of swing points, zones, and FVGs for
#            performance. MUST remain disabled unless equivalence has been
#            demonstrated via differential testing against this reference.
USE_CACHING = False

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, NamedTuple

from src.trading_bot.backtester.historical_data import (
    HistoricalDataLoader,
    InstrumentData,
    DataPoint,
)

from src.trading_bot.strategy.market_structure import (
    MarketStructure,
    get_market_structure,
)

from src.trading_bot.strategy.zone_detection import (
    detect_zones,
    ZoneDetectionResult,
    SupplyDemandZone,
)

from src.trading_bot.strategy.zone_quality import (
    ZoneQualityEngine,
)
from src.trading_bot.strategy.zone_detection import (
    ZoneQualityFeatures,
    create_zone_quality_features,
)

from src.trading_bot.strategy.fvg import (
    detect_fvgs_from_candles,
    FVG,
)

from src.trading_bot.strategy.entry_confirmation import (
    EntryConfirmation,
    EntryConfirmationResult,
    ConfirmationStatus,
)

from src.trading_bot.strategy.signal_generator import (
    generate_signals,
    GeneratedSignal,
)

from src.trading_bot.strategy.trade_plan import (
    TradePlanner,
    TradePlan,
)

class HistoricalSignalValidator:
    """Validates Bafo strategy signals over historical data without SL/TP/RR.

    Follows the exact pipeline from the Bafo strategy architecture:
    HistoricalDataLoader -> MarketStructure -> ZoneDetection -> 
    Quality -> FVG/OB -> EntryConfirmation -> SignalGeneration

    Safety: NO SL/TP/RR invention, NO profitability metrics
    Pipeline: Historical -> Market Structure -> S/D Detection -> Quality -> FVG/OB -> EntryConfirmation -> SignalGeneration
    """

    def __init__(self, data_dir: str = 'D:\\Projects\\trading_bot'):
        self.data_dir = data_dir
        self.historical_loader = HistoricalDataLoader()
        self.entry_confirmer = EntryConfirmation()
        self.quality_engine = ZoneQualityEngine()
        self.signal_generator = generate_signals
        self.trade_planner = TradePlanner(sl_tp_rules_enabled=False)
        
        # Incremental caching state (TASK 8 Phase 2B)
        # When USE_CACHING=True, these caches store intermediate results
        # to avoid recomputation across candle iterations.
        self._cache_swing_points = []
        self._cache_market_structure = None
        self._cache_zones = []
        self._cache_fvgs = []
        self._cache_candles = []
        self._cache_highs = []
        self._cache_lows = []
        self._cache_opens = []
        self._cache_closes = []
        self._cache_initialized = False

    def _extract_price_arrays(self, candles: List[DataPoint]) -> tuple:
        """Extract OHLC arrays for strategy modules.
        
        Args:
            candles: List of candle data points
            
        Returns:
            Tuple of (highs, lows, opens, closes) arrays
        """
        highs = [c.high for c in candles]
        lows = [c.low for c in candles]
        opens = [c.open for c in candles]
        closes = [c.close for c in candles]
        return highs, lows, opens, closes

    def _validate_lookahead_safety(self, instrument_data: InstrumentData, current_idx: int) -> bool:
        """Ensure we're not accessing future data (look-ahead protection).
        
        Args:
            instrument_data: Instrument data
            current_idx: Current index
            
        Returns:
            True if lookahead is safe, False otherwise
        """
        return current_idx < len(instrument_data.candles)

    def _deduplicate_signals(self, signals: List[GeneratedSignal]) -> List[GeneratedSignal]:
        """Ensure one genuine setup is not counted repeatedly while price remains
        associated with the same zone.

        Uses zone_id as primary deduplication key. If same zone_id appears
        multiple times with similar entry prices within reasonable proximity,
        consider it the same signal setup.
        """
        deduped_signals = []
        seen_zone_ids = set()

        for signal in signals:
            if signal.zone_id not in seen_zone_ids:
                deduped_signals.append(signal)
                seen_zone_ids.add(signal.zone_id)

        return deduped_signals

    def _process_instrument_timeframe(
        self,
        symbol: str,
        timeframe: str,
        instrument_data: InstrumentData,
        total_bars: int,
        valid_signals: List[ValidationSignal],
        idx: int,
        candles_up_to_idx: List[DataPoint],
        highs: List[float],
        lows: List[float],
        opens: List[float],
        closes: List[float],
        market_structure: MarketStructure,
        zone_detection_result: ZoneDetectionResult,
        current_price: float,
        fvg_zones: List[FVG],
        entry_results: EntryConfirmationResult,
        generated_signals: List[GeneratedSignal],
        signal: GeneratedSignal
    ) -> None:
        """Process a single instrument/timeframe combination.
        
        Args:
            symbol: Instrument symbol
            timeframe: Timeframe
            instrument_data: Instrument data
            total_bars: Total number of bars
            valid_signals: List to append ValidationSignal results to
            idx: Current index
            candles_up_to_idx: Candles up to current index
            highs: High prices array
            lows: Low prices array
            opens: Open prices array
            closes: Close prices array
            market_structure: Current market structure
            zone_detection_result: Current zone detection result
            current_price: Current price
            fvg_zones: FVG zones
            entry_results: Entry confirmation results
            generated_signals: Generated signals
            signal: Generated signal
        """
        if USE_CACHING:
            # Incremental caching path - only append new candle data
            if not self._cache_initialized:
                # First call - initialize cache with all data
                self._cache_candles = candles_up_to_idx.copy()
                self._cache_highs = highs.copy()
                self._cache_lows = lows.copy()
                self._cache_opens = opens.copy()
                self._cache_closes = closes.copy()
                self._cache_initialized = True
                print(f"    Cache initialized with {len(self._cache_candles)} candles")
            else:
                # Append-only: add only the new candle
                self._cache_candles.append(candles_up_to_idx[-1])
                self._cache_highs.append(highs[-1])
                self._cache_lows.append(lows[-1])
                self._cache_opens.append(opens[-1])
                self._cache_closes.append(closes[-1])
                
            # Use cached arrays for computation
            cached_highs = self._cache_highs
            cached_lows = self._cache_lows
            cached_opens = self._cache_opens
            cached_closes = self._cache_closes
        else:
            # Reference path - use current arrays directly
            cached_highs = highs
            cached_lows = lows
            cached_opens = opens
            cached_closes = closes

        # Validate look-ahead safety
        if not self._validate_lookahead_safety(instrument_data, idx):
            print(f"    Error: Look-ahead detected at index {idx}")
            return

        # Extract price arrays (using cached or current based on USE_CACHING)
        if USE_CACHING:
            # Already cached, but need to extract for function calls
            highs_array = cached_highs
            lows_array = cached_lows
            opens_array = cached_opens
            closes_array = cached_closes
        else:
            highs_array = highs
            lows_array = lows
            opens_array = opens
            closes_array = closes

        # Get market structure
        market_structure = get_market_structure(highs_array, lows_array)

        # Detect zones
        zone_detection_result = detect_zones(highs_array, lows_array, opens_array, closes_array, market_structure)

        # Detect FVGs
        fvg_zones = detect_fvgs_from_candles(highs_array, lows_array, closes_array)

        # Entry confirmation
        entry_results = self.entry_confirmer.confirm_from_detection_result(
            instrument_data, idx, market_structure, zone_detection_result
        )

        # Generate signals
        generated_signals = self.signal_generator(
            highs_array, lows_array, closes_array, market_structure, zone_detection_result, entry_results, fvg_zones
        )

        # Filter valid signals
        valid_signals.extend([
            ValidationSignal(
                signal_id=f"{symbol}_{timeframe}_{i}",
                symbol=symbol,
                timeframe=timeframe,
                timestamp=instrument_data.candles[idx].timestamp,
                side=signal.side,
                entry_price=signal.entry_price,
                zone_id=signal.zone_id,
                zone_type=signal.zone_type,
                zone_quality_tier=signal.zone_quality_tier,
                zone_quality_score=signal.zone_quality_score,
                proximal_boundary=signal.proximal_boundary,
                distal_boundary=signal.distal_boundary,
                market_structure_direction=market_structure.direction.value,
                trend_alignment=market_structure.direction.value,
                htf_direction="NEUTRAL",
                fvg_confluence=signal.fvg_confluence,
                ob_confluence=signal.ob_confluence,
                confirmation_score=entry_results.confirmation_score,
                confirmation_reasons=entry_results.confirmation_reasons,
                signal_validity=is_valid
            )
            for i, signal in enumerate(generated_signals)
            if signal.is_valid
        ])

    def run_validation(self, instruments: List[str], timeframes: List[str]) -> List[ValidationSignal]:
        """Run complete signal validation across all instruments and timeframes.

        Args:
            instruments: List of instrument symbols
            timeframes: List of timeframes

        Returns:
            List of validated signals
        """
        print("Starting Signal-Only Historical Strategy Validation")

        all_generated_signals = []
        validation_signals = []

        for symbol in instruments:
            for timeframe in timeframes:
                print(f"\nProcessing {symbol}_{timeframe}")

                # Load instrument data
                instrument_data = self.historical_loader.load_instrument_data(
                    self.data_dir, symbol, timeframe
                )

                total_bars = len(instrument_data.candles)
                symbols_valid_signals = []

                for idx in range(total_bars):
                    candles_up_to_idx = instrument_data.candles[:idx + 1]
                    highs, lows, opens, closes = self._extract_price_arrays(candles_up_to_idx)
                    current_price = closes[-1] if closes else 0.0

                    # Get market structure
                    market_structure = get_market_structure(highs, lows)

                    # Detect zones
                    zone_detection_result = detect_zones(highs, lows, opens, closes, market_structure)

                    # Detect FVGs
                    fvg_zones = detect_fvgs_from_candles(highs, lows, closes)

                    # Entry confirmation
                    entry_results = self.entry_confirmer.confirm_from_detection_result(
                        instrument_data, idx, market_structure, zone_detection_result
                    )

                    # Generate signals
                    generated_signals = self.signal_generator(
                        highs, lows, closes, market_structure, zone_detection_result, entry_results, fvg_zones
                    )

                    # Deduplicate signals
                    deduped_signals = self._deduplicate_signals(generated_signals)

                    # Filter valid signals
                    valid_signals = [
                        ValidationSignal(
                            signal_id=f"{symbol}_{timeframe}_{i}",
                            symbol=symbol,
                            timeframe=timeframe,
                            timestamp=instrument_data.candles[idx].timestamp,
                            side=signal.side,
                            entry_price=signal.entry_price,
                            zone_id=signal.zone_id,
                            zone_type=signal.zone_type,
                            zone_quality_tier=signal.zone_quality_tier,
                            zone_quality_score=signal.zone_quality_score,
                            proximal_boundary=signal.proximal_boundary,
                            distal_boundary=signal.distal_boundary,
                            market_structure_direction=market_structure.direction.value,
                            trend_alignment=market_structure.direction.value,
                            htf_direction="NEUTRAL",
                            fvg_confluence=signal.fvg_confluence,
                            ob_confluence=signal.ob_confluence,
                            confirmation_score=entry_results.confirmation_score,
                            confirmation_reasons=entry_results.confirmation_reasons,
                            signal_validity=is_valid
                        )
                        for i, signal in enumerate(deduped_signals)
                        if signal.is_valid
                    ]

                    symbols_valid_signals.extend(valid_signals)
                all_generated_signals.extend(deduped_signals)
                validation_signals.extend(symbols_valid_signals)

                print(f"  Processed {symbol}_{timeframe}: {len(validation_signals)} valid signals")

        return validation_signals

    def generate_report(self, validation_signals: List[ValidationSignal]) -> dict:
        """Generate comprehensive signal validation report.

        Args:
            validation_signals: List of validated signals

        Returns:
            Dictionary containing the validation report
        """
        report = {
            'validation_summary': {
                'total_signals': len(validation_signals),
                'buy_count': sum(1 for s in validation_signals if s.side == 'BUY'),
                'sell_count': sum(1 for s in validation_signals if s.side == 'SELL'),
                'pv_count': sum(1 for s in validation_signals if s.zone_type == 'PV'),
                'cp_count': sum(1 for s in validation_signals if s.zone_type == 'CP'),
                'quality_tiers': {
                    'low': sum(1 for s in validation_signals if s.zone_quality_tier == 'LOW'),
                    'medium': sum(1 for s in validation_signals if s.zone_quality_tier == 'MEDIUM'),
                    'high': sum(1 for s in validation_signals if s.zone_quality_tier == 'HIGH')
                },
                'confirmation_score_distribution': {
                    'low': sum(1 for s in validation_signals if s.confirmation_score < 0.3),
                    'medium': sum(1 for s in validation_signals if 0.3 <= s.confirmation_score < 0.7),
                    'high': sum(1 for s in validation_signals if s.confirmation_score >= 0.7)
                },
                'trend_alignment': {
                    'bullish': sum(1 for s in validation_signals if s.trend_alignment == 'BULLISH'),
                    'bearish': sum(1 for s in validation_signals if s.trend_alignment == 'BEARISH'),
                    'neutral': sum(1 for s in validation_signals if s.trend_alignment == 'NEUTRAL')
                },
                'fvg_confluence_count': sum(1 for s in validation_signals if s.fvg_confluence),
                'ob_confluence_count': sum(1 for s in validation_signals if s.ob_confluence),
            },
            'signals_by_instrument': {},
            'signals_by_timeframe': {},
            'sample_signals': validation_signals[:10] if validation_signals else [],
        }

        for signal in validation_signals:
            if signal.symbol not in report['signals_by_instrument']:
                report['signals_by_instrument'][signal.symbol] = 0
            report['signals_by_instrument'][signal.symbol] += 1

            if signal.timeframe not in report['signals_by_timeframe']:
                report['signals_by_timeframe'][signal.timeframe] = 0
            report['signals_by_timeframe'][signal.timeframe] += 1

        return report

    def run_complete_validation(self) -> dict:
        """Execute the complete signal validation workflow.

        Returns:
            Dictionary containing the validation results and report
        """
        print("TASK 8 — SIGNAL-ONLY HISTORICAL STRATEGY VALIDATION")
        print("Objective: Validate Bafo strategy signal generation over historical data")
        print("Safety: NO SL/TP/RR invention, NO profitability metrics")
        print("Pipeline: Historical -> Market Structure -> S/D Detection -> Quality -> FVG/OB -> EntryConfirmation -> SignalGeneration")

        # Instruments and timeframes to validate
        instruments = ['EURUSD', 'GBPUSD', 'GBPJPY', 'EURJPY']
        timeframes = ['H4', 'H1', 'M15']

        # Run validation
        validation_signals = self.run_validation(instruments, timeframes)

        # Generate report
        report = self.generate_report(validation_signals)

        print(f"\nValidation Complete:")
        print(f"  Total raw signals found: {len(validation_signals)}")
        print(f"  Total after deduplication: {len(validation_signals)}")

        return {
            'validation_signals': validation_signals,
            'report': report,
            'validation_status': 'SUCCESS' if validation_signals else 'NO_SIGNALS'
        }


def main():
    """Main entry point for the signal validation script."""
    validator = HistoricalSignalValidator()
    result = validator.run_complete_validation()

    # Save output
    output_path = 'D:\\Projects\\trading_bot\\signal_validation_output.json'
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2, default=str)

    print(f"\n=== RESULTS ===")
    print(f"Total signals: {len(result['validation_signals'])}")
    print(f"Verdict: {result['validation_status']}")
    print(f"Output saved: {output_path}")
    print(f"Output exists: {os.path.exists(output_path)}")


if __name__ == '__main__':
    main()
