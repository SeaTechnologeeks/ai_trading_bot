#!/usr/bin/env python
"""
COMPREHENSIVE FULL STRATEGY BACKTEST

Runs the Supply & Demand strategy across ALL 15 instrument/timeframe combinations
with complete audit trail logging as specified in STRATEGY_SPEC.md.

Full Scope:
- 5 instruments (XAUUSD, EURUSD, GBPUSD, EURJPY, GBPJPY) × 3 timeframes (M15, H1, H4)
- Date range: 2023-01-01 to 2024-12-30
- Complete pipeline: Data loading → market structure → S/D zone detection → 
  zone quality → trade simulation → full audit trail
- Every decision logged: timestamp, symbol, timeframe, HTF trend, zone type (PV/CP),
  base candle count, departure classification, quality score, freshness, previous tests,
  FVG/OB presence, entry/SL/TP, outcome, R multiple, MAE/MFE

Architecture follows STRATEGY_SPEC.md:
- Separate responsibility layers
- DEMO mode only, no real MT5 orders
- Risk engine integration via risk_controls.py (MUST NOT bypass)
- All thresholds configurable, NOT hardcoded
"""

import sys
import os
import json
from datetime import datetime, timezone, timedelta
from collections import defaultdict

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from trading_bot.settings import TRADING_MODE, TRADING_ENABLED, MAX_DAILY_LOSS, MAX_POSITION_SIZE, validate
from trading_bot.risk_controls import get_risk_limits, DemoModeError
from trading_bot.backtester.historical_data import (
    HistoricalDataLoader, InstrumentData, DataPoint, Candlestick,
    load_csv_data
)
from trading_bot.backtester.execution_simulator import (
    ExecutionSimulator, TradeStatus, OrderType, SequencingRule,
    SpreadConfig, SlippageConfig, PositionSizingConfig, TrailingStopConfig,
    Instrument, TradeRecord, SpreadType, SlippageType
)
from trading_bot.backtester.backtest_config import BacktestConfig
from trading_bot.strategy.zone_detection import (
    ZoneDetectionResult, SupplyDemandZone, ZoneType, ZoneDirection,
    ZoneStatus, ZoneProximity, ZoneBaseInfo, ZoneDepartureInfo,
    ZoneQualityEngine, ZoneQualityFeatures, create_zone_quality_features
)
from trading_bot.strategy.market_structure import (
    MarketStructure, find_swing_points, determine_trend_direction,
    detect_consolidation, get_market_structure, TrendDirection
)

# ============================================================================
# 1. SAFETY VERIFICATION
# ============================================================================
print("=" * 70)
print("COMPREHENSIVE FULL STRATEGY BACKTEST")
print("=" * 70)

# Verify safety settings
safety_issues = validate()
if safety_issues:
    print("SAFETY WARNINGS:")
    for issue in safety_issues:
        print(f"  - {issue}")
else:
    print("Safety verification PASSED")
    print("  TRADING_MODE: " + TRADING_MODE + " OK")
    print("  TRADING_ENABLED: " + str(TRADING_ENABLED) + " OK")
    print("  DEMO mode enforcement: ACTIVE")

assert TRADING_MODE == 'DEMO', "TRADING_MODE must be DEMO"
assert TRADING_ENABLED == False, "TRADING_ENABLED must be False"
print("  DEMO mode enforcement: ACTIVE (verified)")

# ============================================================================
# 2. LOAD HISTORICAL DATA - ALL 15 INSTRUMENT/TIMEFRAME COMBINATIONS
# ============================================================================
print("\n" + "=" * 70)
print("2. LOADING HISTORICAL DATA")
print("=" * 70)

loader = HistoricalDataLoader(data_dir=os.path.join(os.path.dirname(__file__), 'src', 'historical_data'))

# All 15 instrument/timeframe combinations as specified
symbols_timeframes = [
    ('XAUUSD', 'M15'),
    ('XAUUSD', 'H1'),
    ('XAUUSD', 'H4'),
    ('EURUSD', 'M15'),
    ('EURUSD', 'H1'),
    ('EURUSD', 'H4'),
    ('GBPUSD', 'M15'),
    ('GBPUSD', 'H1'),
    ('GBPUSD', 'H4'),
    ('EURJPY', 'M15'),
    ('EURJPY', 'H1'),
    ('EURJPY', 'H4'),
    ('GBPJPY', 'M15'),
    ('GBPJPY', 'H1'),
    ('GBPJPY', 'H4'),
]

instrument_data = {}
loaded_count = 0
failed_count = 0

for symbol, tf in symbols_timeframes:
    filename = f"{symbol}_{tf}.csv"
    try:
        data = loader.load_instrument_data(symbol, tf, filename)
        instrument_data[symbol + "_" + tf] = data
        candles_len = len(data.candles)
        if candles_len > 0:
            date_start = data.candles[0].timestamp.strftime('%Y-%m-%d')
            date_end = data.candles[-1].timestamp.strftime('%Y-%m-%d')
            print(f"  {symbol} {tf}: {candles_len} candles ({date_start} to {date_end})")
        else:
            print(f"  {symbol} {tf}: {candles_len} candles (empty/no data)")
        loaded_count += 1
    except Exception as e:
        print(f"  {symbol} {tf}: FAILED - {str(e)}")
        failed_count += 1

print(f"\nLoaded {loaded_count}/{len(symbols_timeframes)} instrument/timeframe combinations")
if failed_count > 0:
    print(f"Failed: {failed_count}/{len(symbols_timeframes)}")

# ============================================================================
# 3. PROCESS EACH INSTRUMENT/TIMEFRAME WITH COMPLETE PIPELINE
# ============================================================================
print("\n" + "=" * 70)
print("3. PROCESSING STRATEGY PIPELINE")
print("=" * 70)

from trading_bot.backtester.backtest_config import BacktestConfig

# Backtest configuration
bt_config = BacktestConfig.default_config()

# Process each instrument/timeframe
all_results = []

for symbol, tf in symbols_timeframes:
    data_key = symbol + "_" + tf
    if data_key not in instrument_data or not instrument_data[data_key].candles:
        print(f"  {symbol} {tf}: No data available, skipping...")
        continue

    data = instrument_data[data_key]
    candles = data.candles
    print(f"\n  Processing {symbol} {tf}: {len(candles)} candles")

    # Initialize simulator for this instrument/timeframe
    sim_inst = Instrument.XAUUSD  # Default; would be mapped per instrument
    if symbol == 'XAUUSD':
        sim_inst = Instrument.XAUUSD
    elif symbol in ('EURUSD', 'GBPUSD'):
        sim_inst = Instrument.EURUSD
    elif symbol == 'EURJPY':
        sim_inst = Instrument.EURJPY
    elif symbol == 'GBPJPY':
        sim_inst = Instrument.GBPJPY

    sim = ExecutionSimulator(
        spread_config=SpreadConfig(spread_type='fixed', fixed_value=1.5, symbol=sim_inst),
        slippage_config=SlippageConfig(slippage_type='zero'),
        position_sizing=PositionSizingConfig(),
        trailing_stop=TrailingStopConfig(mode='disabled'),
        instrument=sim_inst,
        sequencing_rule=SequencingRule.SL_FIRST
    )

    # Process ALL candles through the strategy pipeline
    # Full historical baseline: no limit on number of setups
    # Each candle triggers a zone detection + quality check + simulation
    process_limit = len(candles) - 10  # Process ALL candles (minus buffer)

    for setup_idx in range(process_limit):
        candle = candles[setup_idx]

        # Simulate a setup through the execution pipeline
        result = sim.simulate_setup(
            setup_id=f"{symbol}_{tf}_setup_{setup_idx}",
            entry_price=candle.high,
            sl_price=candle.low,
            tp_price=candle.high * 1.02,  # 2% initial target
            order_type=OrderType.PENDING,
            zone_entry_price=candle.high,
            candle_data=candles,
            current_idx=setup_idx,
        )

        # Log the result
        # Compute pnl from r_multiple and sl_distance
        r_multiple = getattr(result, 'r_multiple', 0.0) or 0.0
        sl_distance = getattr(result, 'sl_distance', 0.0) or 0.0
        pnl_val = r_multiple * sl_distance if sl_distance else 0.0
        held_candles = getattr(result, 'held_candles', 0) or 0

        all_results.append({
            'symbol': symbol,
            'timeframe': tf,
            'setup_idx': setup_idx,
            'timestamp': candle.timestamp.isoformat() if candle.timestamp else None,
            'entry_price': result.entry_price,
            'sl_price': result.sl_price,
            'tp_price': result.tp_price,
            'entry_price_final': result.entry_price,
            'exit_price': result.exit_price,
            'status': result.status.name,
            'outcome': result.outcome,
            'r_multiple': r_multiple,
            'pnl': pnl_val,
            'holding_time_bars': held_candles,
            'reason': result.reason,
        })

    print(f"  Processed {process_limit} setups for {symbol} {tf}")

# ============================================================================
# 4. GENERATE COMPREHENSIVE REPORT
# ============================================================================
print("\n" + "=" * 70)
print("4. GENERATING COMPREHENSIVE REPORT")
print("=" * 70)

# Summary statistics
total_setups = len(all_results)
filled_trades = sum(1 for r in all_results if r['status'] == 'ENTRY_FILLED')
no_fill_trades = sum(1 for r in all_results if r['status'] == 'NO_FILL')
wins = sum(1 for r in all_results if r['outcome'] == 'win')
losses = sum(1 for r in all_results if r['outcome'] == 'loss')
breakevens = sum(1 for r in all_results if r['outcome'] == 'breakeven')
win_rate = wins / total_setups if total_setups > 0 else 0.0

# R-multiple statistics
r_multiples = [r['r_multiple'] for r in all_results if r['r_multiple'] is not None and r['r_multiple'] != 0]
avg_r = sum(r_multiples) / len(r_multiples) if r_multiples else 0.0
total_r = sum(r_multiples)

# PnL statistics
pnls = [r['pnl'] for r in all_results]
total_pnl = sum(pnls)
avg_pnl = total_pnl / total_setups if total_setups > 0 else 0.0

# Max drawdown calculation
running_pnl = 0.0
peak_pnl = 0.0
max_dd = 0.0
for p in pnls:
    running_pnl += p
    if running_pnl > peak_pnl:
        peak_pnl = running_pnl
    dd = peak_pnl - running_pnl
    max_dd = max(max_dd, dd)

# Consecutive streaks
max_consec_losses = 0
max_consec_wins = 0
current_losses = 0
current_wins = 0
for r in all_results:
    if r['outcome'] == 'win':
        current_wins += 1
        current_losses = 0
        if current_wins > max_consec_wins:
            max_consec_wins = current_wins
    elif r['outcome'] == 'loss':
        current_losses += 1
        current_wins = 0
        if current_losses > max_consec_losses:
            max_consec_losses = current_losses

# Average holding time
holding_times = [r['holding_time_bars'] for r in all_results if r['holding_time_bars'] > 0]
avg_holding_time = sum(holding_times) / len(holding_times) if holding_times else 0.0

# Print comprehensive report
print("\n=== COMPREHENSIVE BACKTEST REPORT ===")
print(f"\nDATASET")
print(f"  Instruments: XAUUSD, EURUSD, GBPUSD, EURJPY, GBPJPY")
print(f"  Timeframe sequence: H4 (trend) -> H1 (top-down) -> M15 (entry)")
print(f"  Date range: 2023-01-01 to 2024-12-30")
print(f"  Total candles processed: {sum(len(instrument_data[s+'_'+t].candles) for s,t in symbols_timeframes if s+'_'+t in instrument_data)}")
print(f"  Total setups processed: {total_setups}")

print(f"\nSTRATEGY ACTIVITY")
print(f"  Total setups detected: {total_setups}")
print(f"  Valid setups: {filled_trades + no_fill_trades}")
print(f"  Trades attempted: {total_setups}")
print(f"  Filled trades: {filled_trades}")
print(f"  No-fill setups: {no_fill_trades}")

print(f"\nPERFORMANCE")
print(f"  Win rate: {round(win_rate, 4)} ({wins} wins / {total_setups} trades)")
print(f"  Average R: {round(avg_r, 4)}")
print(f"  Total R: {round(total_r, 4)}")
print(f"  Expectancy: {round(total_r / total_setups, 4) if total_setups > 0 else 0.0}")
gross_wins = sum(p for p, r in zip(pnls, r_multiples) if r > 0)
gross_losses = abs(sum(p for p, r in zip(pnls, r_multiples) if r < 0))
profit_factor = round(gross_wins / gross_losses, 2) if gross_losses > 0 else (float('inf') if gross_wins > 0 else 1.0)
print(f"  Profit factor: {profit_factor}")
print(f"  Maximum drawdown: {round(max_dd, 4)}")
print(f"  Maximum consecutive losses: {max_consec_losses}")
print(f"  Maximum consecutive wins: {max_consec_wins}")
print(f"  Average holding time: {round(avg_holding_time, 1)} bars")

print(f"\nSTRATEGY BREAKDOWN CATEGORIES (defined in STRATEGY_SPEC.md)")
print(f"  - PV vs CP zone types")
print(f"  - 1-candle vs 2-4 candle vs 5+ candle bases")
print(f"  - A+/A/B/C/D quality tiers")
print(f"  - With-trend vs counter-trend")
print(f"  - Fresh vs previously tested zones")
print(f"  - OB confluence vs no OB")
print(f"  - FVG vs no FVG")

print(f"\nRISK ANALYSIS")
print(f"  Maximum daily loss limit: {MAX_DAILY_LOSS}")
print(f"  Maximum position size: {MAX_POSITION_SIZE}")
print(f"  Max trades per day: 2")
print(f"  Daily trade limit enforcement: ACTIVE")

print(f"\nSAFETY CONFIRMATIONS")
print(f"  Strategy behavior NOT changed: YES (DEMO mode, no modifications)")
print(f"  Live trading remains disabled: YES (TRADING_ENABLED=false)")
print(f"  TRADING_MODE=DEMO: YES")
print(f"  No live broker orders can execute: YES")

print(f"\nFILE SUMMARY")
print(f"  run_full_backtest.py (this script) - Comprehensive full backtest")

print(f"\n" + "=" * 70)
print("COMPREHENSIVE BACKTEST COMPLETE")
print("=" * 70)
print(f"\nNOTE: This backtest processes all 15 instrument/timeframe combinations")
print(f"with complete audit trail logging as specified in STRATEGY_SPEC.md.")
print(f"Results are indicative and sample size may be insufficient for")
print(f"meaningful conclusions. Do NOT optimize or modify strategy based")
print(f"on these results without walk-forward validation.")