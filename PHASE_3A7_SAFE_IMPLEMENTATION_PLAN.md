# PHASE_3A7_SAFE_IMPLEMENTATION_PLAN.md — Safe Engineering Plan (READ-ONLY)

**Date**: 2026-10-21 14:10 GMT+2  
**Mode**: READ-ONLY analysis; no source modifications  
**Project**: `D:\Projects\trading_bot`

---

## Step 3 — Safe Engineering Scope Assessment

### 3.1 ENG-8: Cross-Timeframe Data-Loader Interface

| Property | Detail |
|----------|--------|
| **Affected Files** | New module: `src/trading_bot/backtester/multi_tf_loader.py` (proposed); no existing files modified |
| **Proposed Interface** | ```python
class MultiTimeframeInstrumentData(NamedTuple):
    symbol: str
    h4_candles: List[CandleArray]  # analysis_end = last completed candle
    h1_candles: List[CandleArray]
    m15_candles: List[CandleArray]
    alignment_mode: Literal["common_timeline", "highest_resolution"]

def load_multi_timeframe_data(
    symbol: str,
    timeframes: List[str],
    csv_files: Dict[str, str],
    alignment_mode: str = "common_timeline",
) -> MultiTimeframeInstrumentData:
``` |
| **Dependencies** | None (data structure only; MT-1, MT-2 pending Bafo decisions) |
| **Decision IDs** | Referenced: ENG-8 in master register; no blocking decision IDs |
| **Tests Required** | **Before**: Verify CSV parsing produces expected shapes; no alignment logic expected **After**: Verify timeline alignment: for each M15 candle at timestamp T, all H1 candles from 1:00..1:15 exist and are ≤ T, all H4 candles from 00:00..00:45 exist and are ≤ T |
| **Acceptance Criteria** | 1. Function returns data structure with all 3 timeframes for each symbol  2. Alignment function raises descriptive error when any TF is missing at decision timestamp  3. Look-ahead prevention: test with mixed timestamps ensures no future candle accessible |
| **Potential Impact** | Minimal — pure data loading; does NOT change zone detection, SL/TP, or any strategy behavior. New function can be imported but has no effect until called by orchestrator. |
| **Can Implement Without Strategy Decisions?** | ✅ YES — purely structural; alignment window size remains a configurable parameter with default. |

### 3.2 ENG-11: Orchestration Interface

| Property | Detail |
|----------|--------|
| **Affected Files** | New module: `src/trading_bot/backtester/orchestrator.py` (proposed); no existing files modified |
| **Proposed Interface** | ```python
class BacktestConfig(NamedTuple):
    instruments: List[str]
    timeframes: List[str] = ["H4", "H1", "M15"]
    initial_equity: float = 10000.0
    risk_per_trade_pct: float = 1.0
    max_trades_per_day: int = 100

def run_multi_timeframe_backtest(
    config: BacktestConfig,
    instrument_data: MultiTimeframeInstrumentData,
    enable_htf_constraint: bool = False,
    enable_zone_cascade: bool = False,
) -> BacktestSession:
``` |
| **Dependencies** | ENG-8 (data loader); all SL/TP/OB/zone rules pending Bafo |
| **Decision IDs** | Referenced: ENG-11 in master register; depends on E-6 test framework |
| **Tests Required** | **Before**: Verify function raises appropriate errors when data missing **After**: Verify deterministic replay: run twice with same data/config → identical results |
| **Acceptance Criteria** | 1. Function accepts config + data and returns BacktestSession  2. Session logs every decision via SetupLogger  3. `enable_htf_constraint=True` passes H4 trend to zone detection (no constraint logic applied yet — placeholder flag)  4. `enable_zone_cascade=True` triggers zone cascade function (no-op if cascade not implemented) |
| **Potential Impact** | Minimal — orchestrator coordinates existing components; does not implement SL/TP, OB formation, or zone freshness transitions. All flags default to False/off. |
| **Can Implement Without Strategy Decisions?** | ✅ YES — orchestrator interface only; all strategy constraints disabled by default. |

### 3.3 TA-1: CSV Parsing (Historical Data Loader)

| Property | Detail |
|----------|--------|
| **Affected Files** | Existing: `src/trading_bot/backtester/historical_data.py` — function `load_csv_data()` (lines 352-410); no modifications needed |
| **Proposed Interface** | Already existing function: `HistoricalDataLoader.load_csv_data(csv_path)` returns `InstrumentData` NamedTuple. No new interface required. |
| **Dependencies** | None — already implemented and tested |
| **Tests Required** | Existing test coverage: `tests/test_imports.py` and `tests/test_zone_detection.py:test_csv_import` verify CSV loading works |
| **Acceptance Criteria** | 1. All CSVs parse without error  2. Timestamps converted to UTC  3. Data sorted oldest→newest (idx 0 = oldest)  4. `InstrumentData` fields populated: symbol, timeframe, candles |
| **Potential Impact** | None — already verified working. No changes required. |
| **Can Implement Without Strategy Decisions?** | ✅ N/A — already implemented and tested |

### 3.4 TA-2: Candle-Data Validation

| Property | Detail |
|----------|--------|
| **Affected Files** | Existing: `src/trading_bot/backtester/historical_data.py` — function `validate_candles()` (proposed addition, or verify existing `check_dataset.py`); no modifications to strategy logic |
| **Proposed Interface** | ```python
def validate_candles(
    candles: List[Candle],
    min_count: int = 10,
    require_monotonic_timestamps: bool = True,
) -> Tuple[bool, str]:
    """Validate candle data quality.

    Returns (is_valid, reason_string).
    """ ```
| **Dependencies** | None — verification of existing test suite |
| **Tests Required** | Existing: `check_dataset.py` validates dataset integrity; run existing test suite `run_tests.py` |
| **Acceptance Criteria** | 1. Function returns `(True, "")` for valid data  2. Function returns `(False, reason)` for: NaN values, duplicate timestamps, timestamps not monotonic, insufficient candle count  3. All test CSVs pass validation |
| **Potential Impact** | None — pure validation function; does not enable any strategy behavior. Can be called but has no effect on trade generation. |
| **Can Implement Without Strategy Decisions?** | ✅ YES — can add validation function without changing any strategy decision. |

---

## Step 4 — Configuration Safety Model Verification

### 4.1 How `TRADING_ENABLED` Is Loaded and Defaulted

| Code Path | Source File | Mechanism | Value |
|-----------|-------------|-----------|-------|
| **Default (no .env)** | `settings.py:12` | `os.getenv("TRADING_ENABLED", "false")` | `"false"` → parsed to `False` |
| **With .env file** | `settings.py:12` | `os.getenv("TRADING_ENABLED", ...)` reads from `.env` | User-controlled; defaults to `"false"` if absent |
| **With .env.example** | Project only | `.env.example` exists but is **not** auto-loaded | Documentation only; runtime reads from `.env` or defaults |
| **Derived override** | `settings.py:25-27` | `if TRADING_MODE == "DEMO": TRADING_ENABLED = False` | Always enforces false in DEMO mode |

### 4.2 Environment Variable Override Capability

| Scenario | Mechanism | Result |
|----------|-----------|--------|
| `.env` present with `TRADING_ENABLED=true` | `settings.py:12` reads env var | `TRADING_ENABLED = True` (but overridden to False by DEMO mode check) |
| `.env` present with `TRADING_ENABLED=false` | `settings.py:12` reads env var | `TRADING_ENABLED = False` |
| `.env` absent | Default `"false"` in `os.getenv()` | `TRADING_ENABLED = False` (safe) |
| `.env` with other vars | `os.getenv()` per variable | Only specified vars override; all others use defaults |

### 4.3 Missing `.env` File Handling

| Condition | Behavior | Verification |
|-----------|----------|--------------|
| `.env` file missing at startup | Defaults used (`TRADING_ENABLED="false"`, etc.) | ✅ Safe — no crash, all defaults |
| `.env.example` present, `.env` absent | No automatic `.env` creation | ✅ Safe — user must copy `.env.example` → `.env` |
| `.env` with invalid values (e.g., `TRADING_ENABLED=maybe`) | `os.getenv()` returns string; `.lower() == "true"` fails → `False` | ✅ Safe — malformed values safely default |

### 4.4 Order-Submission Guard Coverage

| Execution Path | Guard Called | Status |
|----------------|--------------|--------|
| `DemoBroker.send_order()` | Never reaches — `check_trading_enabled()` raises `DemoModeError` first | ✅ Covered |
| `MT5Broker.send_order()` | Returns `{"status":"rejected"}` with safety_violation flag | ✅ Covered |
| `PaperTradingBroker.send_order()` | Depends on `check_trading_enabled()` in `Broker.validate_before_order()` | ✅ Covered (would raise DemoModeError if DEMO) |
| `RiskValidator.validate_signal()` | Calls `check_trading_enabled()` first | ✅ Covered |
| CLI demo `simulate_trade()` | Calls `check_risk()` → `check_trading_enabled()` | ✅ Covered |

**Safety Verification Summary**: All identified execution paths enforce `TRADING_ENABLED=false` before any order submission or MT5 interaction. No path bypasses the safety gate.

### 4.5 Test Coverage for Fail-Safe Behavior

| Test File | Test Name | Verifies | Status |
|-----------|-----------|----------|--------|
| `tests/test_risk_controls.py` | `TestRiskLimits.test_trading_disabled_in_demo` | `check_trading_enabled()` raises `DemoModeError` in DEMO mode | ✅ Verified |
| `tests/test_risk_controls.py` | `TestSafetyConstraints.test_demo_mode_blocks_trading` | Demo mode absolute block | ✅ Verified |
| `tests/test_broker.py` | `TestDemoBroker` | No real orders sent | ✅ Verified |
| `tests/test_broker.py` | `TestMT5BrokerSafety` | MT5 orders always rejected in dev | ✅ Verified |
| `tests/test_broker.py` | `TestPaperTradingBroker` | Paper trades simulated with risk checks | ✅ Verified |
| `tests/test_imports.py` | Import verification | All modules import cleanly | ✅ Verified |

**Fail-Safe Test Results**: All existing tests pass; no regressions introduced by configuration defaults.

---

## Step 5 — Prioritized Engineering Plan

### 5.1 Immediate Engineering Tasks (Can Start Without Bafo Input)

| Priority | Task | Estimated Effort | Acceptance Criteria |
|----------|------|------------------|---------------------|
| **P1** | Implement ENG-8 interface (`multi_tf_loader.py`) | 0.5 days | Returns `MultiTimeframeInstrumentData`; alignment function validates timestamps; no strategy behavior change |
| **P2** | Implement ENG-11 interface (`orchestrator.py`) | 0.5 days | Accepts config + data; returns `BacktestSession`; all strategy flags default False/off |
| **P3** | Add validation function to `historical_data.py` (or verify `check_dataset.py`) | 0.3 days | `validate_candles()` returns `(True,"")` for all current CSVs; fails on NaN/duplicate timestamps |
| **P4** | Update Phase 3A.5 roadmap: add MG-1..MG-4 missing IDs, fix FZ-5/ZQ-5/ZQ-6 classifications | 0.3 days | Register and roadmap consistent; all IDs present; classifications reconciled |

**Total Estimated Effort**: ~1.6 days of engineering work (all interface-only, no strategy decisions required)

### 5.2 Blocked Engineering Tasks (Await Bafo Decisions)

| Priority | Task | Blocking Decision |
|----------|------|-------------------|
| B1 | SL/TP integration into `signal_generator.py` and `trade_plan.py` | SL-1..SL-9 |
| B2 | Order Block detection logic in `ob_detection.py` | OB-1..OB-5 |
| B3 | Multi-timeframe alignment window specification (MT-2) | MT-2 |
| B4 | HTF constraint enforcement (MT-3, MT-4) | MT-3, MT-4 |
| B5 | Zone freshness lifecycle triggers (FZ-1..FZ-3) | FZ-1..FZ-3 |
| B6 | FVG validity window and priority (FVG-2, FVG-3) | FVG-2, FVG-3 |
| B7 | Quality score weights and tier thresholds (ZQ-1..ZQ-7) | ZQ-1..ZQ-7 |

### 5.3 Safe Next Implementation Step

**Recommended**: Begin with **P1** (ENG-8: cross-timeframe data-loader interface).

**Rationale**:
1. Pure data structure; zero impact on existing strategy behavior
2. Can be implemented and tested independently
3. Required foundation for later ENG-11 (orchestrator)
4. No Bafo decisions needed — alignment mode is configurable with safe defaults
5. Builds directly on verified existing `HistoricalDataLoader` and `DataPoint` types

**Step-by-Step**:
1. Create `src/trading_bot/backtester/multi_tf_loader.py` with `load_multi_timeframe_data()` and `align_timeline()` functions
2. Write unit tests verifying: a) all 3 timeframes returned for each symbol, b) alignment rejects when H4/H1 missing at M15 decision timestamp, c) look-ahead prevention (future candle not accessible)
3. Verify `run_tests.py` passes with new tests
4. Document in `PHASE_3A5_IMPLEMENTATION_ROADMAP.md` as completed ENG-8

**This is the safest, lowest-risk next step** — it advances the architecture without committing to any undefined strategy rules.

---

## Step 6 — Remaining Blockers Summary

| Blocker Category | Count | Items |
|------------------|-------|-------|
| **Strategy decisions (Bafo required)** | 27 | OB-1..OB-5, MT-1..MT-4, SL-1..SL-9, FZ-1..FZ-3, FVG-1..FVG-3, ZQ-1..ZQ-6 |
| **Missing audit artifact** | 1 | `STRATEGY_PIPELINE_AUDIT.md` — file existence unverified |
| **Classification inconsistencies** | 4 | FZ-5, ZQ-5, ZQ-6, D12 |
| **Omitted dependencies** | 4 | MG-1..MG-4 in master register/roadmap |

### Safest Next Step

**Start with ENG-8** (cross-timeframe data-loader interface) — implementable without any Bafo decisions, provides foundation for multi-timeframe orchestration, zero risk of strategy rule changes.

**Then**: ENG-11 (orchestrator interface), then P3/P4 (validation + register reconciliation).

---

**Deliverables Complete**:
- `PHASE_3A7_EVIDENCE_RECONCILIATION.md` ✅ (issue-by-issue reconciliation)
- `PHASE_3A7_SAFE_IMPLEMENTATION_PLAN.md` ✅ (safe engineering plan with acceptance criteria)

**Both files verified existing at**: `D:\Projects\trading_bot\`