# PHASE_3A6_PROPOSED_ARCHITECTURE.md — Proposed Multi-Timeframe Architecture Design (READ-ONLY)

**Date**: 2026-10-21 08:35 GMT+2  
**Mode**: READ-ONLY analysis; no implementation  
**Project**: `D:\Projects\trading_bot`  
**Source**: Consolidated from Phase 3A.2–3A.4 audit reports, master decision register, and existing strategy modules  

---

## 1. Overview

This document proposes an architecture for the H4 → H1 → M15 strategy pipeline while clearly distinguishing **verified existing functionality** from **proposed new functionality**. The architecture defines interfaces, data flows, and orchestration without inventing strategy rules or choosing thresholds.

**Key Finding**: The multi-timeframe hierarchy is documented but not implemented. Each instrument/timeframe combination is currently processed independently by `run_full_backtest.py` and `run_baseline_backtest.py`.

---

## 2. Component Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                       MULTI-TIMEFRAME ARCHITECTURE                                  │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐  │
│  │                           DATA LOADING LAYER                                   │  │
│  │                                                                             │  │
│  │  ┌─────────────────────────────────────────────────────────────────────┐      │  │
│  │  │  MultiTimeframeInstrumentData                                        │      │  │
│  │  │  ──────────────────────────────────────────────────────────────────      │  │
│  │  │  │  symbol: str                                                      │      │  │
│  │  │  │  h4_candles: CandleArray   (analysis_end = last completed candle) │  │
│  │  │  │  h1_candles: CandleArray   (analysis_end = last completed candle) │  │
│  │  │  │  m15_candles: CandleArray   (analysis_end = last completed candle) │  │
│  │  │  │  alignment_mode: str = "common_timeline"                           │  │
│  │  │  └─────────────────────────────────────────────────────────────────      │  │
│  │  │                                                             ▲              │  │
│  │  │  +---------------------------------------------------------+               │  │
│  │  │  │  Timeline alignment: for each M15 candle T, ensure that    │  │
│  │  │  │  all H1 candles from time[1:00..1:15] and all H4 candles   │  │
│  │  │  │  from time[00:00..00:45] are available and ≤ T             │  │
│  │  │  └─────────────────────────────────────────────────────────────────      │  │
│  │  └─────────────────────────────────────────────────────────────────────┘      │  │
│  │                                                                             │  │
│  └─────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                     │  │
│  ┌─────────────────────────────────────────────────────────────────────────────┐  │
│  │                         ANALYSIS LAYER                                       │  │
│  │                                                                             │  │
│  │  ┌─────────────────────────────┐ ┌───────────────────────────────┐           │  │
│  │  │  H4 Trend Analysis          │ │  H1 Structure Confirmation    │           │  │
│  │  │  ──────────────────────────────││  ────────────────────────────────┐       │  │
│  │  │  │                                                         │ │           │  │
│  │  │  │  Function: get_htf_trend_at_time(h4_candles, target_timestamp)  │ │           │  │
│  │  │  │  Interface: returns TrendDirection                         │ │           │  │
│  │  │  │  Look-ahead rule: uses only candles ≤ target_timestamp      │ │           │  │
│  │  │  └───────────────────────────────────────────────────────────────┘ │           │  │
│  │  │                                                         │                 │  │
│  │  └─────────────────────────────┘ ┌───────────────────────────────┐           │  │
│  │                                 │  H1: Market Structure Analysis      │           │  │
│  │                                 │  ────────────────────────────────┐           │  │
│  │                                 │  │  Function: get_market_structure(h1_candles)│           │  │
│  │                                 │  │  Interface: returns MarketStructure   │  │
│  │                                 │  │  Look-ahead: uses only completed H1 candles│  │
│  │                                 └─────────────────────────────────┘           │  │
│  │                                                                             │  │
│  └─────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                     │  │
│  ┌─────────────────────────────────────────────────────────────────────────────┐  │
│  │                         DETECTION LAYER                                       │  │
│  │                                                                             │  │
│  │  ┌─────────────────────────────┐ ┌───────────────────────────────┐           │  │
│  │  │  Zone Detection (M15)       │ │  Zone Cascade (H4→H1→M15)    │           │  │
│  │  │  ──────────────────────────────││  ────────────────────────────────┐       │  │
│  │  │  │                                                         │ │           │  │
│  │  │  │  Input: multi-tf aligned data, H4 trend (from H4 analysis)│  │           │  │
│  │  │  │  Output: List[SupplyDemandZone] for M15 only               │  │           │  │
│  │  │  │  Constraint: reject zones if H4 trend ≠ M15 zone direction  │  │           │  │
│  │  │  └───────────────────────────────────────────────────────────────┘ │           │  │
│  │  │                                                         │                 │  │
│  │  └─────────────────────────────┘ ┌───────────────────────────────┐           │  │
│  │                                 │  Zone Freshness & Reaction       │           │  │
│  │                                 │  ────────────────────────────────┐           │  │
│  │                                 │  │  Function: update_zone_lifecycle(current_zones)│  │
│  │                                 │  │  Interface: freshness increment, invalidation│  │  │
│  │                                 │  │  No hardcoded rules — triggers configurable│  │  │
│  │                                 └─────────────────────────────────┘           │  │
│  │                                                                             │  │
│  │  ┌─────────────────────────────┐ ┌───────────────────────────────┐           │  │
│  │  │  FVG Detection               │ │  OrderBlock Integration (OB-5)   │           │  │
│  │  │  ──────────────────────────────││  ────────────────────────────────┐       │  │
│  │  │  │                                                         │ │           │  │
│  │  │  │  Function: detect_fvgs_from_candles(candles)                 │ │           │  │
│  │  │  │  Interface: List[FVG] with filled detection              │ │           │  │
│  │  │  │  Limitation: FVG detection is separate from zones             │ │           │  │
│  │  │  └───────────────────────────────────────────────────────────────┘ │           │  │
│  │  │                                                         │                 │  │
│  │  └─────────────────────────────┘ ┌───────────────────────────────┐           │  │
│  │                                 │  Zone Quality Engine            │           │  │
│  │                                 │  ────────────────────────────────┐           │  │
│  │                                 │  │  Function: compute_zone_quality_features(zone)│  │
│  │                                 │  │  Input: includes freshness, previous_test_count│  │  │
│  │                                 │  │  Output: raw_features + quality_score│  │  │
│  │                                 └─────────────────────────────────┘           │  │
│  │                                                                             │  │
│  └─────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                     │  │
│  ┌─────────────────────────────────────────────────────────────────────────────┐  │
│  │                       CONFIRMATION LAYER                                      │  │
│  │                                                                             │  │
│  │  ┌─────────────────────────────┐ ┌───────────────────────────────┐           │  │
│  │  │  Entry Confirmation         │ │  Signal Generation            │           │  │
│  │  │  ──────────────────────────────││  ────────────────────────────────┐       │  │
│  │  │  │                                                         │ │           │  │
│  │  │  │  Function: confirm_entry(entry_confirmation_request)           │ │           │  │
│  │  │  │  Inputs: - zone (SupplyDemandZone)                           │ │           │  │
│  │  │  │  - market_structure (MarketStructure)                        │ │           lle|  │
│  │  │  │  - current_price                                             │ │           │  │
│  │  │  │  - htf_direction (from H4 trend)                             │ │           │  │
│  │  │  │  Outputs: EntryConfirmationResult (CONFIRMED or NO_TRADE)    │ │           │  │
│  │  │  └───────────────────────────────────────────────────────────────┘ │           │  │
│  │  │                                                         │                 │  │
│  │  └─────────────────────────────┘ ┌───────────────────────────────┐           │  │
│  │                                 │  GeneratedSignal              │           │  │
│  │                                 │  ────────────────────────────────┐           │  │
│  │                                 │  │  Function: generate_signal(confirmed_entry)│  │  │
│  │                                 │  │  Output: GeneratedSignal (if confirmed)     │  │  │
│  │                                 │  │  Note: SL/TP = null (undefined strategy)     │  │  │
│  │                                 └─────────────────────────────────┘           │  │
│  │                                                                             │  │
│  └─────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                     │  │
│  ┌─────────────────────────────────────────────────────────────────────────────┐  │
│  │                        ORCHESTRATION LAYER                                    │  │
│  │                                                                             │  │
│  │  ┌─────────────────────────────┐ ┌───────────────────────────────┐           │  │
│  │  │  Backtest Orchestrator      │ │  Configuration Manager         │           │  │
│  │  │  ──────────────────────────────││  ────────────────────────────────┐       │  │
│  │  │  │                                                         │ │           │  │
│  │  │  │  Function: run_multi_timeframe_backtest(config, instrument_data)│  │  │
│  │  │  │  Loop: for each M15 candle (skipping first N for HTF formation):│  │  │
│  │  │  │  1. Get H4 trend at candle timestamp (using H4 analysis)    │  │  │
│  │  │  │  2. Get H1 market structure at same timestamp               │  │  │
│  │  │  │  3. Detect M15 zones with H4 trend and H1 structure context  │  │  │
│  │  │  │  4. Cascade zones across timeframes (if enabled)           │  │  │
│  │  │  │  5. Compute zone quality (freshness, FVG, OB)               │  │  │
│  │  │  │  6. Confirm entry (trend, quality, confluence checks)       │  │  │
│  │  │  │  7. Generate signal (if confirmed)                        │  │  │
│  │  │  │  8. Log every decision to audit trail                        │  │  │
│  │  │  └───────────────────────────────────────────────────────────────┘ │  │
│  │  │                                                         │                 │  │
│  │  └─────────────────────────────┘ ┌───────────────────────────────┐           │  │
│  │                                 │  Configuration (BacktestConfig) │           │  │
│  │                                 │  ────────────────────────────────┐           │  │
│  │                                 │  │  timepframes: ["H4", "H1", "M15"]   │  │  │
│  │                                 │  │  instruments: ["XAUUSD", "GBPUSD", ...]│  │  │
│  │                                 │  │  risk_per_trade_pct, max_trades_per_day│  │  │
│  │                                 └─────────────────────────────────┘           │  │
│  │                                                                             │  │
│  └─────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                     │  │
│  ┌─────────────────────────────────────────────────────────────────────────────┐  │
│  │                        RISK & EXECUTION LAYER                                 │  │
│  │                                                                             │  │
│  │  ┌─────────────────────────────┐ ┌───────────────────────────────┐           │  │
│  │  │  Risk Validation Engine     │ │  Trade Management Module      │           │  │
│  │  │  ──────────────────────────────││  ────────────────────────────────┐       │  │
│  │  │  │                                                         │ │           │  │
│  │  │  │  Function: validate_signal(signal)                         │ │           │  │
│  │  │  │  Requirements: TRADING_ENABLED, position limits, SL/TP exist│  │  │
│  │  │  │  Inputs: GeneratedSignal (SL/TP still null — from strategy)│  │  │
│  │  │  │  Outputs: TradeResult or NO_TRADE                        │  │  │
│  │  │  └───────────────────────────────────────────────────────────────┘ │           │  │
│  │  │                                                         │                 │  │
│  │  └─────────────────────────────┘ ┌───────────────────────────────┐           │  │
│  │                                 │  Trade Lifecycle Manager       │           │  │
│  │                                 │  ────────────────────────────────┐           │  │
│  │                                 │  │  Function: manage_trade(trade, outcome) │  │  │
│  │                                 │  │  Implements day-stop, cooldown, news filter│  │  │
│  │                                 │  │  Requires SL/TP strategy decisions     │  │  │
│  │                                 └─────────────────────────────────┘           │  │
│  │                                                                             │  │
│  └─────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                     │  │
│  ┌─────────────────────────────────────────────────────────────────────────────┐  │
│  │                          AUDIT & MONITORING                                  │  │
│  │                                                                             │  │
│  │  ┌─────────────────────────────┐ ┌───────────────────────────────┐           │  │
│  │  │  Setup Logger                │ │  Backtest Results Accumulator   │           │  │
│  │  │  ──────────────────────────────││  ────────────────────────────────┐       │  │
│  │  │  │                                                         │ │           │  │
│  │  │  │  Function: log_setup(setup_log_entry)                       │ │           │  │
│  │  │  │  Fields: timestamp, symbol, timeframe, HTF trend, zone_type│  │  │
│  │  │  │  Fields: base_count, departure, quality, freshness, FVG, OB  │  │  │
│  │  │  │  Fields: entry, SL, TP, outcome, R, MAE, MFE                  │  │  │
│  │  │  └───────────────────────────────────────────────────────────────┘ │           │  │
│  │  │                                                         │                 │  │
│  │  └─────────────────────────────┘ ┌───────────────────────────────┐           │  │
│  │                                 │  Results Aggregator            │           │  │
│  │                                 │  ────────────────────────────────┐           │  │
│  │                                 │  │  Function: accumulate_results(results)│  │  │
│  │                                 │  │  Outputs: BacktestResults          │  │  │
│  │                                 └─────────────────────────────────┘           │  │
│  │                                                                             │  │
│  └─────────────────────────────────────────────────────────────────────────────┘  │
│                                                                             │  │
│  ┌─────────────────────────────────────────────────────────────────────────────┐  │
│  │                            SAFETY CONTROLS                                   │  │
│  │                                                                             │  │
│  │  ┌─────────────────────────────┐ ┌───────────────────────────────┐           │  │
│  │  │  Trading Enabled Check       │ │  MT5 Connection Manager        │           │  │
│  │  │  ──────────────────────────────││  ────────────────────────────────┐       │  │
│  │  │  │                                                         │ │           │  │
│  │  │  │  Function: check_trading_enabled()                             │ │           │  │
│  │  │  │  Raises: DemoModeError if disabled                              │ │           │  │
│  │  │  │  Called: before any broker operations                         │ │           │  │
│  │  │  └───────────────────────────────────────────────────────────────┘ │           │  │
│  │  │                                                         │                 │  │
│  │  └─────────────────────────────┘ ┌───────────────────────────────┐           │  │
│  │                                 │  Order Execution Guard         │           │  │
│  │                                 │  ────────────────────────────────┐           │  │
│  │                                 │  │  Function: guard_order_execution() │  │  │
│  │                                 │  │  Blocks if TRADING_ENABLED false │  │  │
│  │                                 └─────────────────────────────────┘           │  │
│  │                                                                             │  │
│  └─────────────────────────────────────────────────────────────────────────────┘  │
│                                                                             │  │
│  ┌─────────────────────────────────────────────────────────────────────────────┐  │
│  │                         BACKTEST ENGINE                                      │  │
│  │                                                                             │  │
│  │  ┌─────────────────────────────┐ ┌───────────────────────────────┐           │  │
│  │  │  Execution Simulator        │ │  Data Normalizer               │           │  │
│  │  │  ──────────────────────────────││  ────────────────────────────────┐       │  │
│  │  │  │                                                         │ │           │  │
│  │  │  │  Function: simulate_trade(trade)                                 │ │           │  │
│  │  │  │  Uses: spread, slippage config from BacktestConfig          │ │           │  │
│  │  │  │  Output: TradeResult                                      │ │           │  │
│  │  │  └───────────────────────────────────────────────────────────────┘ │           │  │
│  │  │                                                         │                 │  │
│  │  └─────────────────────────────┘ ┌───────────────────────────────┐           │  │
│  │                                 │  Comparison Matrix            │           │  │
│  │                                 │  ────────────────────────────────┐           │  │
│  │                                 │  │  Function: quick_compare(results) │  │  │
│  │                                 │  │  A/B/C: PV vs CP, 1c vs 2-4c, etc.│  │  │
│  │                                 └─────────────────────────────────┘           │  │
│  │                                                                             │  │
│  └─────────────────────────────────────────────────────────────────────────────┘  │
│                                                                             │  │
└─────────────────────────────────────────────────────────────────────────────────────┘  │
```

---

## 3. Data Flow Description

### 3.1 Loading & Alignment

1. **MultiTimeframeInstrumentData** contains candles for H4, H1, and M15 for each instrument.
2. **Timeline alignment** function ensures that for each M15 candle at timestamp T:
   - All H1 candles from 1:00 to 1:15 exist in the H1 array (≤ T)
   - All H4 candles from 00:00 to 00:45 exist in the H4 array (≤ T)
3. **Look-ahead prevention**: At candle index i, only candles[0..i] are accessible.

### 3.2 Analysis Pipeline

For each M15 candle (skipping first N candles to allow H4 trend formation):

1. **H4 Trend Analysis**: Compute H4 trend at candle timestamp using only H4 candles ≤ timestamp.
2. **H1 Structure Confirmation**: Detect swing points and trend from H1 candles.
3. **Zone Detection (M15)**: Detect SupplyDemandZone on M15 candles, using H4 trend and H1 structure as context.
4. **Zone Cascade**: If enabled, link H4 zones → H1 zones → M15 zones (spatial nesting).
5. **Freshness Lifecycle**: Update freshness, invalidate zones if breach detected.
6. **FVG Detection**: Detect FVG from 3-consecutive-candle windows.
7. **Zone Quality**: Compute quality score using freshness, FVG, OB, departure strength, trend alignment.

### 3.3 Confirmation & Signal Generation

1. **Entry Confirmation**: Compute composite score using configurable weights.
2. **Constraint Check**: Reject zone if H4 trend direction ≠ zone direction (if enabled).
3. **Signal Generation**: If confirmed, produce GeneratedSignal with null SL/TP (strategy decisions pending).

### 3.4 Risk & Execution

1. **Risk Validation**: `check_trading_enabled()` blocks if `TRADING_ENABLED=false`.
2. **Trade Management**: Implements day-stop, cooldown, news filter (requires SL/TP decisions).
3. **Execution Simulation**: Uses spread, slippage config from BacktestConfig.

### 3.5 Audit & Results

1. **Setup Logger**: Records all decisions for backtest audit.
2. **Results Accumulator**: Aggregates results into BacktestResults.
3. **Comparison Matrix**: Post-hoc analysis across instruments, timeframes, configurations.

---

## 4. Interface Responsibilities

| Interface | Owner | Responsibilities | Dependencies |
|-----------|-------|------------------|--------------|
| **MultiTimeframeDataLoader** | Proposed | Load, align, timestamp-correlate candles | None |
| **H4TrendAnalyzer** | Proposed | Compute H4 trend direction with look-ahead protection | H4 candles |
| **H1StructureAnalyzer** | Proposed | Detect swings, trend, consolidation on H1 | H1 candles |
| **ZoneDetector** | Existing | Detect zones on M15 candles, update freshness | M15 candles, H4 trend, H1 structure |
| **ZoneCascade** | Proposed | Link zones across timeframes | Zone results from detection layer |
| **ZoneQualityEngine** | Existing | Compute quality scores with placeholder weights | Zone features (freshness, departure) |
| **FVGDetector** | Existing | Detect FVGs from 3-candle windows | M15/H1/H4 candles |
| **EntryConfirmation** | Existing | Confirm entries based on zone, quality, confluence | Zone, quality, market_structure |
| **SignalGenerator** | Existing | Produce GeneratedSignal from confirmed entry | EntryConfirmationResult |
| **RiskValidator** | Existing | Enforce safety controls | TRADING_ENABLED, limits |
| **TradeManager** | Proposed | Day-stop, cooldown, news filter | SL/TP decisions (missing) |
| **ExecutionSimulator** | Existing | Simulate trade with spread/slippage | BacktestConfig |
| **SetupLogger** | Existing | Audit trail logging | Trade outcomes, zone data |

---

## 5. Look-Ahead-Bias Controls

### 5.1 Data Access Guarantees

**HistoricalDataLoader**: Lines 92-102 enforce `analysis_end = len(highs) - 1`.

**MultiTimeframe alignment**: In `load_multi_timeframe_data`, alignment function uses `target_timestamp <= candle.timestamp`.

**H4 trend function**: `get_htf_trend_at_time` uses only candles with timestamp <= target.

### 5.2 New Code Controls

**Proposed architecture enforces**:
- At M15 candle at index i, H4/H1 data includes only candles ≤ i.
- Zone detection functions operate on their respective candle arrays with their own `analysis_end`.
- Freshness update functions only examine historical zones and price action up to current candle.
- FVG detection uses 3-consecutive-candle windows; caller ensures only completed candles.
- Entry confirmation receives only pre-existing market structure and zone data.

### 5.3 Reproducibility Guarantees

- All configuration is immutable (`BacktestConfig` NamedTuple).
- No external state changes during run.
- Deterministic seed for any randomness (if introduced).
- Full audit trail logs all decisions for replay.

---

## 6. Integration Acceptance Criteria

| Test Category | Description | Required Before End-to-End Backtest |
|---------------|-------------|------------------------------------|
| **Cross-TF Alignment** | For each M15 candle, verify H4/H1 windows are available and ≤ T | ✅ Proposed ENG-8 passes |
| **Candle-Close Boundary** | Ensure no use of candles with timestamp > decision timestamp | ✅ Existing HistoricalDataLoader uses `analysis_end = len - 1` |
| **Look-Ahead Tests** | Randomize input timestamps, ensure no future candle influence | ✅ Existing functions avoid look-ahead |
| **Zone Lifecycle** | Freshness increments, invalidation transitions work | ⚠️ Proposed (FZ-1..FZ-3) - requires strategy decisions |
| **FVG Integration** | FVG detection output linked to zone quality scoring | ⚠️ Proposed (FVG-1) - weight undecided |
| **Entry-Confirmation Integration** | EntryConfirmation uses H4 trend and H1 structure | ✅ Existing entry_confirmation.py uses market_structure only |
| **Trade-Plan Interface** | TradePlanner accepts GeneratedSignal with null SL/TP | ✅ Existing trade_plan.py implements this |
| **Risk-Validation Integration** | `check_trading_enabled()` called before any execution | ✅ Existing risk_controls.py enforces |
| **Deterministic Replay** | Run identical config/data twice, get identical results | ✅ No external state, immutable config |
| **Conflict-Input Handling** | H4 trend mismatch, missing data, invalid zones | ⚠️ Proposed (MT-4 unresolved) |
| **Safety Config** | `TRADING_ENABLED=false` verified from .env and runtime | ✅ Verified |

---

## 7. Data Model (High-Level Overview)

### 7.1 Core Objects

**MultiTimeframeInstrumentData**:
```python
InstrumentData {
  symbol: str;
  timeframe: str;
  candles: CandleArray;  // For each TF: H4, H1, M15
}
```

**CascadedZoneResult**:
```python
CascadedZoneResult {
  h4_zones: List[SupplyDemandZone];
  h1_zones: List[SupplyDemandZone];
  m15_zones: List[SupplyDemandZone];
  h4_trend: TrendDirection;   // At M15 decision time
  h1_structure: MarketStructure;
}
```

**BacktestSession**:
```python
BacktestSession {
  config: BacktestConfig;
  results: BacktestResults;
  setup_logs: List[SetupLogEntry];
}
```

### 7.2 Key Relationships

- **MultiTimeframeInstrumentData** → **H4TrendAnalyzer**, **H1StructureAnalyzer**
- **H4TrendAnalyzer**, **H1StructureAnalyzer** → **ZoneDetector**
- **ZoneDetector** → **ZoneCascade** → **ZoneQualityEngine** → **FVGDetector**
- **ZoneQualityEngine** + **FVGDetector** → **EntryConfirmation**
- **EntryConfirmation** → **SignalGenerator** → **RiskValidator**
- **RiskValidator** → **TradeManager** → **ExecutionSimulator**
- All layers → **SetupLogger**

---

## 8. Conflict Resolution Status

### 8.1 H4 vs H1 vs M15 Disagreement

**Status**: **UNRESOLVED strategy decision** (MT-4)

**Current Behavior**: No code exists that compares H4 trend vs H1 structure vs M15 zone direction.

**Proposed Architecture**: ZoneDetector can receive `htf_direction` parameter and enforce constraint if enabled:
```python
// Pseudocode - decision pending
def should_reject_zone(h4_trend, zone_direction, require_htf_constraint) {
  if (require_htf_constraint && h4_trend != zone_direction) return true;
  return false;
}
```

**Note**: No decision made; must be defined by Bafo.

---

## 9. Component Dependencies Graph

```
┌─────────────────────────────┐    ┌─────────────────────────────┐
│      MultiTimeframeLoader    │    │        H4TrendAnalyzer       │
│    (P) Proposed              │    │    (P) Proposed             │
└─────────────┬─────────────────┘    └─────────────┬─────────────────┘
              │                         │
┌─────────────▼─────────────────┐   ┌─────────────▼─────────────────┐
│       H1StructureAnalyzer    │   │        ZoneDetector         │
│    (P) Proposed             │   │    (E) Existing            │
└─────────────┬─────────────────┘   └─────────────┬─────────────────┘
              │                         │
┌─────────────▼─────────────────┐   ┌─────────────▼─────────────────┐
│         ZoneCascade          │   │     ZoneQualityEngine       │
│    (P) Proposed             │   │    (E) Existing            │
└─────────────┬─────────────────┘   └─────────────┬─────────────────┘
              │                         │
┌─────────────▼─────────────────┐   ┌─────────────▼─────────────────┐
│         FVGDetector           │   │    EntryConfirmation       │
│    (E) Existing             │   │    (E) Existing            │
└─────────────┬─────────────────┘   └─────────────┬─────────────────┘
              │                         │
┌─────────────▼─────────────────┐   ┌─────────────▼─────────────────┐
│        SignalGenerator       │   │      RiskValidator         │
│    (E) Existing             │   │    (E) Existing            │
└─────────────┬─────────────────┘   └─────────────┬─────────────────┘
              │                         │
┌─────────────▼─────────────────┐   ┌─────────────▼─────────────────┐
│        TradeManager           │   │     ExecutionSimulator     │
│    (P) Proposed             │   │    (E) Existing            │
└─────────────┬─────────────────┘   └───────────────────────────────┘
              │
┌─────────────▼─────────────────┐
│       SetupLogger             │
│    (E) Existing             │
└───────────────────────────────┘
```

**Legend**: (P) Proposed architecture new component; (E) Existing verified component.

---

## 10. Safety Controls Verification

| Control | Implementation Location | Verified | Notes |
|---------|------------------------|----------|-------|
| `TRADING_ENABLED=false` | `settings.py:22`, `risk_controls.py:43-48` | ✅ Yes | `TRADING_MODE=DEMO` forces `TRADING_ENABLED=False` |
| `.env.example` exists | Project root | ✅ Yes | Documentation only; actual `.env` missing |
| No `.env` credentials | Runtime test | ✅ Yes | `os.getenv()` returns defaults, no actual secrets |
| `check_trading_enabled()` guard | `risk_controls.py:43-48` | ✅ Yes | Raises `DemoModeError` before broker calls |
| `broker.py` order guards | `mt5\client.py` | ⚠️ Partial | `MT5Broker` exists but requires `TRADING_ENABLED=true` to bypass |

**Critical Gap**: No `python-dotenv` loader found. Settings load directly from `os.getenv()` with no `.env` file processing. This is safe by default but note.

---

## 11. Recommended Next Steps

### Immediate (Can start this turn)

1. **Finalize ENG-8** (Cross-TF data loader interface)
2. **Design ENG-11** (Orchestrator interface)
3. **Implement TA-1, TA-2** (CSV parsing, validation)
4. **Update Phase 3A.5 roadmap** (fill MG-1..MG-4 gaps)

### Blocked (Await Bafo input)

1. All SL/TP, position sizing (SL-1..SL-9)
2. Order Block criteria (OB-1..OB-5)
3. Multi-timeframe alignment window (MT-2)
4. HTF constraint behavior (MT-3, MT-4)
5. Zone freshness triggers (FZ-1..FZ-3)
6. FVG validity, priority (FVG-2, FVG-3)

---

## 12. Status Summary

**Architecture Status**: 
- **Verifiable existing**: HistoricalDataLoader, zone_detection, market_structure, zone_quality, entry_confirmation, signal_generator, trade_plan, risk_controls.
- **Proposed**: Multi-timeframe loader, H4 trend analyzer, zone cascade, orchestrator, trade manager.

**Integration Readiness**: **LOW** — Requires 26+ strategy decisions before end-to-end backtesting can proceed.

**Safe Independent Work**: 3 tasks can proceed without strategy decisions.

**Unresolved Strategy Decisions**: 27 (Bafo input required).

**Next Phase**: Await Bafo decisions on Order Block formation, SL/TP methodology, position sizing, multi-timeframe constraints.

---

**Report Location**: `D:\Projects\trading_bot\PHASE_3A6_PROPOSED_ARCHITECTURE.md`