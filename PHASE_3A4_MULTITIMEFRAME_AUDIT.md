# PHASE_3A4_MULTITIMEFRAME_AUDIT.md — Multi-Timeframe Strategy Audit (READ-ONLY)

**Date**: 2026-10-20 23:50 GMT+2 (following interrupted turn)
**Mode**: Read-only inspection; no source modifications
**Project**: `D:\Projects\trading_bot`
**Objective**: Audit whether the intended H4 trend → H1 structure/refinement → M15 entry workflow is documented, implemented, tested, and integrated.

---

## 1. Executive Summary

**Scope**: Audit of `STRATEGY_SPEC.md`, strategy source modules, backtest configuration, backtest scripts, and test files for multi-timeframe (H4 → H1 → M15) integration.

**Key Finding**: The multi-timeframe hierarchy is **explicitly documented but NOT implemented**. Timeframes are stored as configuration, but no orchestration layer exists to load, align, or chain candles across H4 → H1 → M15. Each instrument/timeframe combination is processed independently.

**Status**:
- **Documented but not implemented**: 8 rules
- **Partially implemented**: Config defines timeframes, but no workflow executes them
- **Undefined strategy decisions**: 3 (alignment window, HTF constraint logic, conflict resolution)
- **Research questions**: 4 (cross-TF latency, zone linking, quality adjustment, validation method)

---

## 2. Detailed Findings

### 1. Is H4 trend, H1 structure, M15 entry roles explicitly documented?

**Answer**: YES — documented in STRATEGY_SPEC.md

| Rule ID | Documentation | Source | Classification |
|---------|--------------|--------|----------------|
| **MT-1** | H4 as HTF trend/context | "Day trading models: H4 HTF → M15 entry" | Documented |
| **MT-2** | H1 as refinement layer | "H1 HTF → M5 entry" (alternative), "Initial model: Higher HTF H4, refinement H1, entry M15" | Documented |
| **MT-3** | M15 as entry timeframe | "entry M15" in Initial model | Documented |
| **MT-4** | Timeframe mappings must be configurable | "Timeframe mappings must be loaded from configuration, not embedded in detection logic" | Documented |

**Evidence**:
- `STRATEGY_SPEC.md` lines 3-6 (quoted above)

---

### 2. Are candles from all three timeframes loaded and aligned correctly?

**Answer**: NO — candles are loaded per timeframe independently; NO alignment logic exists

| Component | File | Function/Option | Status | Classification |
|-----------|------|-----------------|--------|----------------|
| `HistoricalDataLoader.load_instrument_data()` | `historical_data.py:92` | Loads single timeframe candle arrays | **Implemented** | Technical implementation |
| `load_all_instruments()` | `historical_data.py:221` | Accepts `timeframes: List[str]` parameter | **Implemented** | API surface |
| Timeframe alignment mapping | `historical_data.py` | NO alignment logic | **NOT IMPLEMENTED** | Strategy gap |

**Evidence**:
- `historical_data.py:92-102`: Loads single timeframe with `timeframe: str` parameter
- `historical_data.py:221-237`: `load_all_instruments(symbols, timeframes)` returns independent `InstrumentData` objects per timeframe
- `backtest_config.py:33`: `timeframes: List[str] = ["H4", "H1", "M15"]` - config only, no execution
- `run_full_backtest.py:40-54`: Processes `symbols_timeframes` list - each entry is independent

**Result**: Data CAN be loaded for all 3 timeframes per instrument, but NO function exists to:
1. Extract the M15 candle that synchronizes with the H4/H1 decision context
2. Build a timeline mapping H4 candle i → valid H1 candles → valid M15 candles
3. Ensure the exact same calendar time is used across timeframes

---

### 3. Does H4/H1 information available at each M15 decision time avoid look-ahead bias?

**Answer**: PARTIAL — each-layer functions avoid look-ahead; NO cross-TF coordination to enforce it

| Component | File | Function | Look-ahead Assessment | Classification |
|-----------|------|----------|----------------------|----------------|
| `detect_zones()` | `zone_detection.py:270` | Uses `analysis_end = len(highs) - 1` | **NO look-ahead** | Verified |
| `get_market_structure()` | `market_structure.py` | Uses historical candles only | **NO look-ahead** | Verified |
| HTF trend passing | `entry_confirmation.py:207` | `htf_direction=market_structure.direction` | **Assumes HTF already computed** | Gap |
| Cross-TF timing | N/A | NOT IMPLEMENTED | **Unknown** | Strategy decision |
| HTF trend computation source | N/A | Uses same-TF market structure | **BUG** | Conflict |

**Evidence**:
- `zone_detection.py:270`: `analysis_end = len(highs) - 1` excludes forming candle
- `entry_confirmation.py:207`: `htf_direction: TrendDirection` field - expects pre-computed trend
- `entry_confirmation.py:95`: `if zone.status.name == "INVALIDATED"` - checks status

**Critical Gap**: The `htf_direction` in `EntryConfirmationResult` comes from the **same timeframe's** `market_structure.direction` (zone_detection.py:489, zone_detection.py:595). There is no mechanism to:
- Compute H4 trend for the "current" M15 candle
- Or verify that H1 trend aligns with H4 at the decision timestamp
- Or prevent M15 from seeing future candles of H4/H1

---

### 4. Are zones linked across timeframes or processed independently?

**Answer**: INDEPENDENTLY — zones have `timezone` field but NO linking/cascading logic

**Evidence**:
- `zone_detection.py:223`: `timeframe: str` on `SupplyDemandZone` — zone knows its source TF
- `zone_detection.py:441, 549, 682, 782`: Zone ID includes `timeframe` in string: `f"{symbol}_{timeframe}_supply_{index}_{price}"`
- `fvg.py:86`: `fvg_id` also includes timeframe
- **NO** cross-zone reference: Zone has no `base_zone_id`, `refinement_zone_id`, or `entry_zone_id` fields
- **NO** cascade: Zone detection does NOT check existing higher-TF zones

**Classification**: Documented but not implemented (MT-1 through MT-4 describe hierarchical workflow, but execution is isolated per TF)

---

### 5. Does higher-timeframe direction constrain lower-timeframe signals?

**Answer**: NO — constraint logic does not exist

**Evidence**:
- `entry_confirmation.py:300-330`: Step 5 checks `trend_alignment` but only against **same-TF** market structure
- `entry_confirmation.py:165-195`: FVG confluence check — does NOT check H4/H1 trend
- `signal_generator.py`: No HTF constraint in `GeneratedSignal` model

**Result**: The `htf_direction` field on `SupplyDemandZone` is always set to the zone's own timeframe's trend (zone_detection.py:489, 595). There is no field or logic storing the higher timeframe's trend direction separately.

---

### 6. Do conflicting timeframes produce a documented outcome?

**Answer**: UNDEFINED — no documented resolution for H4 vs H1 vs M15 disagreement

**Evidence**:
- `STRATEGY_SPEC.md`: Lists "H4 trend → H1 refinement → M15 entry" as the model
- **NO** documentation on what happens if:
  - H4 indicates bullish but H1 indicates bearish
  - M15 signal conflicts with H4 trend
  - Overlapping zones from different TFs have opposite directions

**Classification**: Undefined strategy decision

---

### 7. Is the workflow orchestrated end-to-end?

**Answer**: NO — components exist in isolation; NO orchestrator chains them

**Evidence**:
| Script/Tool | Multi-TF Orchestration? | Evidence |
|-------------|--------------------------|----------|
| `run_full_backtest.py` | NO | Lines 62-121: Loads each `symbol_timeframe` pair independently; processes each as separate `InstrumentData` |
| `run_baseline_backtest.py` | NO | Similar: `symbols_timeframes` with `(symbol, tf, filename)` tuples processed independently |
| `backtest_config.py:81` | NO | Just `timeframes=["H4", "H1", "M15"]` as data, not logic |
| `entry_confirmation.py` | NO | Receives single `MarketStructure` param |
| `zone_quality.py` | NO | `ZoneQualityFeatures.htf_trend_alignment` accepts string or enum but does NOT fetch from another TF |
| `comparison_matrix.py:153` | NO | Post-hoc analysis: compares `htf_trend` field against outcome; trend computed per-zone |

**Critical Finding**: No function implements the pattern:
```
For each M15 candle at time T:
    Get H4 trend from candle at time T (or last before T)
    Get H1 structure from candle at time T (or last before T)
    Detect M15 zones using H4/H1 context
    Constrain M15 signals if H4 trend misaligns
```

---

### 8. Which tests verify integration vs component behavior?

**Result**: ZERO integration tests for multi-timeframe workflow

| Test File | Component Tests | Integration Tests | MT-F |
|-----------|-----------------|-------------------|------|
| `tests/test_zone_detection.py` | ✅ Zone creation, proximity, base info, status | ❌ None | ❌ |
| `tests/test_signal_generation.py` | ✅ Signal validity, direction, metadata, SL/TP undefined, safety guards, look-ahead protection | ❌ None | ❌ |
| `tests/test_trade_plan.py` | ✅ Trade plan creation, SL/TP undefined, no execution-ready | ❌ None | ❌ |
| `tests/test_market_structure.py` | ✅ Swing detection, trend determination, consolidation | ❌ None | ❌ |
| `tests/test_order_block.py` | ✅ OB types, stub behavior | ❌ None | ❌ |

**Evidence**:
- `test_signal_generation.py:201-218`: Tests `signal_generator.has_no_mt5_import`, `signal_generator.has_no_position_size`, etc.
- `test_zone_detection.py:245-264`: Tests `detect_zones` signature and result type — NOT multi-TF alignment
- **NO** test file contains "timeframe", "H4", "H1", "M15" in test assertions (except config fixtures)

**Classification**: All tests are component tests; no integration tests exist for cross-timeframe workflow.

---

## 3. Evidence References Table

| Finding | File | Lines | Key Content |
|---------|------|-------|-------------|
| H4→H1→M15 documented | `STRATEGY_SPEC.md:3-6` | "Day trading models: M15 HTF → M1 entry, H1 HTF → M5 entry, H4 HTF → M15 entry" |
| Initial model defined | `STRATEGY_SPEC.md:7` | "Initial model: Higher HTF H4, refinement H1, entry M15" |
| Config timeframes | `backtest_config.py:81` | `timeframes=["H4", "H1", "M15"]` |
| Independent TF processing | `run_full_backtest.py:62-79` | `for symbol, tf in symbols_timeframes:` loop |
| No MT-1 implementation | N/A | No cross-TF correlation function found |
| htf_direction source | `zone_detection.py:489` | `htf_trend=_normalize_trend_direction(market_structure.direction)` |
| Zone structure | `zone_detection.py:221-227` | `SupplyDemandZone` fields |
| Entry confirmation | `entry_confirmation.py:332` | `htf_direction=market_structure.direction` |
| Signal fields | `signal_generator.py:101` | `"htf_direction": entry_conf.htf_direction.name` |
| Trade plan SL/TP | `trade_plan.py:59` | `execution_ready=False` when `sl_tp_rules_enabled=False` |
| Safety verification | `risk_controls.py` | `check_trading_enabled()` blocks |

---

## 4. Prioritized List of Unresolved Decisions

### Documented Rules That Are Not Implemented

| ID | Component | Documented Rule | Missing Implementation | Dependency |
|----|-----------|-----------------|------------------------|------------|
| **MD-1** | HTF hierarchy | H4 → H1 → M15 defines trend → refinement → entry | No code chains these timeframes | MT-1 |
| **MD-2** | Configurable mappings | "Timeframe mappings must be loaded from configuration" | No config loader for mapping rules | MD-1 |
| **MD-3** | HTF constraint | H4 trend should constrain M15 signal | No HTF→LTF constraint logic | MD-1 |
| **MD-4** | Zone linking | Zones should cascade across TFs (implied by "refinement") | No zone ID references across timeframes | MD-3 |

### Strategy Decisions Required

| ID | Question | Classification |
|----|----------|----------------|
| **SD-1** | Alignment window: How many M15 candles map to one H4 candle? | **Strategy decision** |
| **SD-2** | HTF constraint: What happens when H4 trend ≠ M15 zone direction? | **Strategy decision** |
| **SD-3** | Conflict resolution: H4 bullish, H1 bearish, M15 demand — what outcome? | **Strategy decision** |

### Research/Validation Questions

| ID | Question | Classification |
|----|----------|----------------|
| **RQ-1** | Cross-TF latency: Does H4 signal have lag vs H1 signal vs price? | **Research/validation** |
| **RQ-2** | Zone linking: Should M15 zones be nested within H4/H1 zones? | **Research/validation** |
| **RQ-3** | Quality adjustment: Does multi-TF confluence boost zone quality? | **Research/validation** |
| **RQ-4** | Validation method: How to test multi-TF signals without look-ahead? | **Research/validation** |

---

## 5. Critical Integration Gaps Preventing End-to-End Backtesting

```
┌─────────────────────────────────────────────────────────────────────┐
│   Multi-Timeframe Integration Gaps                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  1. NO Cross-Timeframe Data Loader                                 │
│     → Each TF loaded independently; no timeline alignment            │
│                                                                     │
│  2. NO H4 Trend Propagator                                           │
│     → Zones use same-TF market structure, not H4 trend             │
│                                                                     │
│  3. NO Zone Cascade Logic                                          │
│     → H4 zones never influence H1 zones; never influence M15       │
│                                                                     │
│  4. NO Conflict Resolution                                           │
│     → Unspecified behavior when TFs disagree                       │
│                                                                     │
│  5. NO End-to-End Orchestrator                                     │
│     → Components exist but no pipeline chains them across TFs      │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 6. Dependencies for Integration Completion

```
┌────────────────────────────────────────────────────────────────────┐
│ DEPENDENCY ORDER FOR MULTI-TIMEFRAME INTEGRATION                │
├────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  1. Define alignment window (SD-1)                                   │
│     ↓                                                                │
│  2. Implement cross-TF data loader                                   │
│     ↓                                                                │
│  3. H4 trend propaator function                                      │
│     ↓                                                                │
│  4. Zone cascade / linking logic (MD-4)                              │
│     ↓                                                                │
│  5. HTF constraint implementation (MD-3)                             │
│     ↓                                                                │
│  6. Conflict resolution (SD-3)                                     │
│     ↓                                                                │
│  7. End-to-end orchestrator function                                 │
│     ↓                                                                │
│  8. Integration tests verifying multi-TF workflow                  │
│                                                                      │
└────────────────────────────────────────────────────────────────────┘
```

---

## 7. Conclusions

1. **H4 trend → H1 structure → M15 entry workflow is fully documented** in `STRATEGY_SPEC.md` (lines 3-7) but **NOT implemented**.

2. **Each timeframe is processed independently** by current backtest scripts (`run_full_backtest.py`, `run_baseline_backtest.py`). No code loads and synchronizes candles across H4 → H1 → M15 for a single instrument.

3. **Look-ahead bias** cannot be verified across timeframes because no code combines them. The `htf_direction` field on zones is populated from the zone's own timeframe's market structure, not from higher timeframes.

4. **Zones are never linked** across timeframes; each is created and scored in isolation.

5. **HTF constraint function does not exist** — there is no function that retrieves H4 trend for a given M15 candle timestamp or that rejects M15 signals misaligning with H4 direction.

6. **All tests are component tests** — zero tests verify multi-Timeframe integration.

---

## 8. Status Verification

- ✅ All source files inspected in read-only mode
- ✅ No source code modifications made
- ✅ No strategy rules invented or thresholds selected
- ✅ No backtests run, no MT5 connections, no live trading
- ✅ Phase 2G not commenced

---

**Report Location**: `D:\Projects\trading_bot\PHASE_3A4_MULTITIMEFRAME_AUDIT.md`

**Next Action Required**: To proceed with end-to-end backtesting, the multi-timeframe orchestration layer must be implemented. The current implementation lacks any code that:
1. Loads H4, H1, and M15 data for the same instrument simultaneously
2. Aligns candles across timeframes by timestamp
3. Passes H4 trend context to M15 zone detection
4. Rejects M15 signals that conflict with H4 trend

**Report saved at**: `D:\Projects\trading_bot\PHASE_3A4_MULTITIMEFRAME_AUDIT.md`