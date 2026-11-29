# Phase 3B.4.1 — ENG-11 Semantic Integrity Audit

## Project root: `D:\Projects\trading_bot`

### Objective
READ-ONLY audit of the ENG-11 strategy-neutral historical setup orchestrator (V1) to verify semantic correctness of setup records, outcome classifications, metrics terminology, timestamp boundaries, and processing scope.

---

## Executive Summary

**VERDICT: FAIL** — The ENG-11 V1 orchestrator has fundamental semantic integrity issues that misrepresent generated records as genuine trading setups. While the implementation passes all 17 ENG-11 tests and 50 total regression tests, the test assertions themselves encode incorrect semantics.

### Critical Findings

1. **Every M15 candle generates a SetupLogEntry** — no actual zone detection or entry confirmation occurs
2. **17 of 24 SetupLogEntry fields are hardcoded placeholders** — not derived from strategy logic
3. **SetupOutcome.LOSS assigned to unexecuted setups** — semantically invalid; LOSS requires trade execution
4. **final_metrics terminology conflates generated records with detected setups** — `setups_detected` = M15 candles processed
5. **H4/H1 candle access includes incomplete (forming) candles** — `candle.close` accessed before candle completion
6. **M15 processing limited to 3 candles** — hardcoded demo limit prevents full historical analysis

---

## A. SetupLogEntry Field Classification

**Source**: `src/trading_bot/backtester/orchestrator.py` lines 109-142

| # | Field | Value in Orchestrator | Classification | Evidence |
|---|-------|----------------------|----------------|----------|
| 1 | `timestamp` | `decision_ts` (M15 candle timestamp) | **Observed from historical data** | `m15_candle.timestamp` |
| 2 | `symbol` | `symbol` (from config.instruments) | **Observed from historical data** | Loop variable |
| 3 | `timeframe` | `"M15"` (hardcoded string) | **Hardcoded placeholder** | Not derived from data structure |
| 4 | `htf_trend` | `_get_htf_trend_at_time(h4_candles, decision_ts)` | **Derived from actual strategy logic** | Uses H4 candle OHLC at decision_ts |
| 5 | `zone_type` | `"PV"` | **Hardcoded placeholder** | Line 115: `"PV"` |
| 6 | `zone_subtype` | `"test_peak_valley"` | **Hardcoded placeholder** | Line 116: `"test_peak_valley"` |
| 7 | `base_candle_count` | `2` | **Hardcoded placeholder** | Line 117: `2` |
| 8 | `departure_classification` | `"normal"` | **Hardcoded placeholder** | Line 118: `"normal"` |
| 9 | `zone_quality_score` | `50.0` | **Hardcoded placeholder** | Line 119: `50.0` |
| 10 | `zone_tier` | `"B"` | **Hardcoded placeholder** | Line 120: `"B"` |
| 11 | `freshness` | `1` | **Hardcoded placeholder** | Line 121: `1` |
| 12 | `previous_test_count` | `0` | **Hardcoded placeholder** | Line 122: `0` |
| 13 | `fvg_present` | `False` | **Hardcoded placeholder** | Line 123: `False` |
| 14 | `ob_present` | `False` | **Hardcoded placeholder** | Line 124: `False` |
| 15 | `entry_price` | `m15_candle.close` | **Observed from historical data** | M15 candle close price |
| 16 | `sl_price` | `None` | **Not evaluated** (by design) | Strategy-neutral V1 scope |
| 17 | `tp_price` | `None` | **Not evaluated** (by design) | Strategy-neutral V1 scope |
| 18 | `outcome` | `SetupOutcome.LOSS` | **Hardcoded placeholder** | Line 127: `SetupOutcome.LOSS` |
| 19 | `r_multiple` | `None` | **Not evaluated** | No trade execution |
| 20 | `mae` | `0.0` | **Hardcoded placeholder** | Line 129: `0.0` |
| 21 | `mfe` | `0.0` | **Hardcoded placeholder** | Line 130: `0.0` |
| 22 | `status` | `SetupStatus.ACTIVE` | **Hardcoded placeholder** | Line 131: `SetupStatus.ACTIVE` |
| 23 | `setup_id` | `f"{symbol}-SETUP-{m15_idx:04d}"` | **Generated identifier** | Line 132 |
| 24 | `notes` | `"strategy-neutral demo, sl/tp unresolved"` | **Hardcoded placeholder** | Line 133 |

**Summary**: 7 fields observed from data, 1 derived from strategy logic, 17 hardcoded placeholders, 3 not evaluated.

---

## B. SetupOutcome.LOSS Semantic Issue

### Code Evidence

**orchestrator.py line 127**:
```python
outcome=SetupOutcome.LOSS,
```

**setup_logger.py SetupOutcome enum**:
```python
class SetupOutcome(Enum):
    WIN = "win"
    LOSS = "loss"
    BREAKEVEN = "breakeven"
    PARTIAL = "partial"
```

### Analysis

An unexecuted setup **cannot legitimately be classified as LOSS** because:

1. **LOSS definition**: A trade was entered and exited at a price worse than entry (or SL hit)
2. **No trade execution**: `total_trades_generated=0` always in V1
3. **No SL/TP prices**: Both are `None` by design
4. **No exit event**: No mechanism to determine exit price
5. **No P&L calculation**: Impossible without entry and exit

### Semantic Violation

| Requirement | Status |
|-------------|--------|
| Trade entered | ❌ Never |
| SL/TP defined | ❌ None |
| Exit event occurred | ❌ Never |
| P&L calculated | ❌ Impossible |

### Required Correction

Add `SetupOutcome.NOT_EXECUTED` (or `UNRESOLVED`) enum value and use it for V1 unexecuted setups:

```python
class SetupOutcome(Enum):
    WIN = "win"
    LOSS = "loss"
    BREAKEVEN = "breakeven"
    PARTIAL = "partial"
    NOT_EXECUTED = "not_executed"  # NEW: for V1 strategy-neutral
```

### Affected Tests (Currently Passing With Wrong Semantics)

| Test | Current Assertion | Required Fix |
|------|-------------------|--------------|
| `test_setup_log_entry_has_nullable_sl_tp` | `outcome=SetupOutcome.LOSS` | Expect `NOT_EXECUTED` |
| `test_null_sl_tp_recorded_safely` | `outcome=SetupOutcome.LOSS` | Expect `NOT_EXECUTED` |

---

## C. BacktestSession.final_metrics Terminology

### Current Metrics (orchestrator.py:148-156)

```python
final_metrics={
    "setups_detected": len(setups_detected),
    "setups_recorded": len(setups_detected),
    "setups_confirmed": 0,
    "setups_no_trade": len(setups_detected),
    "exceptions_encountered": exceptions_encountered,
    "instruments_tested": instruments_tested,
},
```

### Terminology Problems

| Current Key | Reality | Semantic Issue | Recommended Key |
|-------------|---------|----------------|-----------------|
| `setups_detected` | M15 candles processed (1:1) | "Detected" implies zone/entry detection logic ran | `m15_candles_processed` or `setup_records_generated` |
| `setups_recorded` | Same as detected (always equal) | Redundant; implies persistence ≠ detection | `setup_records_persisted` |
| `setups_confirmed` | Always 0 in V1 | Correct for V1; keep for future | `setups_entry_confirmed` |
| `setups_no_trade` | Equals `setups_detected` (all are no-trade) | Redundant with `setups_detected` | Remove or `setups_not_executed` |
| `total_trades_generated` | Always 0 | **Correct** for V1 | Keep |

### Evidence of Conflation

**test_setup_detected_and_recorded_with_nullable_sl_tp** (line 168-170):
```python
assert session.final_metrics["setups_recorded"] == session.final_metrics["setups_detected"]
```
This assertion **passes because both equal the number of M15 candles processed (3)**, not because genuine setups were detected and recorded.

---

## D. H4/H1 Candle Access — Completed-Candle Boundary

### Current Implementation (orchestrator.py:159-171)

```python
def _get_htf_trend_at_time(h4_candles: List[Any], decision_ts: datetime) -> str:
    if not h4_candles:
        return "NEUTRAL"

    duration = timedelta(minutes=TIMEFRAME_DURATION_MINUTES.get("H4", 240))

    for candle in h4_candles:
        if candle.timestamp <= decision_ts < candle.timestamp + duration:
            return "BULLISH" if candle.close > candle.open else "BEARISH"

    return "NEUTRAL"
```

### Boundary Analysis

**Condition**: `candle.timestamp <= decision_ts < candle.timestamp + duration`

| Candle State | Timestamp Range | Included? | Problem |
|--------------|-----------------|-----------|---------|
| Completed | `candle.timestamp + duration <= decision_ts` | ✅ | Correct |
| **Currently forming** | `candle.timestamp <= decision_ts < candle.timestamp + duration` | ✅ **YES** | **close is not final** |
| Future | `decision_ts < candle.timestamp` | ❌ | Correctly excluded |

### Example

- H4 candle at 00:00-04:00 (duration = 240 min)
- M15 decision_ts = 02:00
- Condition: `00:00 <= 02:00 < 04:00` → **TRUE**
- Returns `candle.close > candle.open` using **incomplete candle's current close**

### Correct Boundary

Only **completed** candles should be used:
```python
if candle.timestamp + duration <= decision_ts:
    # Candle is complete; use final OHLC
    return "BULLISH" if candle.close > candle.open else "BEARISH"
```

If no completed candle exists at decision_ts, return `"NEUTRAL"` or the most recent completed candle.

### Affected Tests (Pass But Don't Verify Boundary)

| Test | Verifies | Missing |
|------|----------|---------|
| `test_timestamp_safe_htf_access` | No crash, session completes | No check for incomplete candle usage |
| `test_timestamp_alignment_no_lookahead` | Real data processes | No verification of completed-candle boundary |

---

## E. M15 Processing Limit

### Current Code (orchestrator.py:86)

```python
for m15_idx in range(min(3, len(m15_candles))):  # Process first 3 for demo
```

### Analysis

- **Comment says**: "Process first 3 for demo"
- **Actual effect**: Maximum 3 M15 candles per instrument, regardless of data availability
- **100 M15 candles provided** → only 3 processed
- **Prevents full historical analysis** by design

### Impact on Tests

| Test | M15 Candles Provided | Actually Processed | Result |
|------|---------------------|-------------------|--------|
| `test_setup_detected_and_recorded_with_nullable_sl_tp` | 100 | 3 | Passes (3 setups) |
| `test_timestamp_safe_htf_access` | 200 | 3 | Passes (3 setups) |
| `test_deterministic_runs` | 100 | 3 | Passes (deterministic 3) |

### Required Correction

Remove demo limit for production:
```python
for m15_idx in range(len(m15_candles)):
    # Process all available M15 candles
```

---

## F. Minimum Source Changes and Regression Tests Required

### Required Source Changes

| # | File | Location | Change |
|---|------|----------|--------|
| 1 | `setup_logger.py` | `SetupOutcome` enum | Add `NOT_EXECUTED = "not_executed"` |
| 2 | `orchestrator.py` | Line 127 | Change `SetupOutcome.LOSS` → `SetupOutcome.NOT_EXECUTED` |
| 3 | `orchestrator.py` | Lines 148-156 | Rename `final_metrics` keys per Section C |
| 4 | `orchestrator.py` | Line 86 | Remove `min(3, ...)` → `len(m15_candles)` |
| 5 | `orchestrator.py` | Lines 164-166 | Change H4/H1 condition to `candle.timestamp + duration <= decision_ts` |
| 6 | `orchestrator.py` | Lines 115-124 | Remove hardcoded zone fields; integrate `ZoneDetector.detect_zones()` |

### Required Regression Tests

| # | Test Name | Purpose |
|---|-----------|---------|
| 1 | `test_setup_outcome_not_executed` | Verify unexecuted setups get `NOT_EXECUTED` outcome |
| 2 | `test_final_metrics_terminology` | Verify `m15_candles_processed`, `setup_records_persisted`, `setups_entry_confirmed`, `setups_not_executed` |
| 3 | `test_completed_candle_boundary` | Verify H4/H1 trend uses only completed candles (no incomplete candle close) |
| 4 | `test_full_m15_processing` | Verify all M15 candles processed (count = len(m15_candles)) |
| 5 | `test_zone_detection_integration` | Verify real ZoneDetector called, zone fields populated from detection |

### Implementation Dependencies

| Change | Depends On |
|--------|------------|
| Zone field integration | `src/trading_bot/strategy/zone_detection.py` ZoneDetector class |
| Entry confirmation | `src/trading_bot/strategy/entry_confirmation.py` |
| Signal generation | `src/trading_bot/strategy/signal_generator.py` |
| Completed candle boundary | ENG-8 alignment contract (already validated) |

---

## Affected Tests — Current State

| Test | Passes? | Reason | Required Fix |
|------|---------|--------|--------------|
| `test_setup_log_entry_has_nullable_sl_tp` | ✅ | Asserts `outcome=LOSS` | Change to `NOT_EXECUTED` |
| `test_null_sl_tp_recorded_safely` | ✅ | Asserts `outcome=LOSS` | Change to `NOT_EXECUTED` |
| `test_setup_detected_and_recorded_with_nullable_sl_tp` | ✅ | Asserts `setups_recorded == setups_detected` | Update metric key assertions |
| `test_deterministic_runs` | ✅ | 3 candles processed | Update to full dataset count |
| `test_timestamp_safe_htf_access` | ✅ | No crash | Add completed-candle assertion |
| `test_timestamp_alignment_no_lookahead` | ✅ | Real data completes | Add completed-candle assertion |

---

## Final Verdict

**FAIL** — Semantic integrity not achieved. The ENG-11 V1 orchestrator generates records that **misrepresent** their nature:

- ❌ Setup records ≠ genuine trading setups (1:1 with M15 candles, no detection logic)
- ❌ SetupOutcome.LOSS ≠ actual loss (no trade, no SL/TP, no exit)
- ❌ `setups_detected` ≠ detected setups (M15 candles processed)
- ❌ H4/H1 trend uses incomplete candle OHLC (look-ahead risk)
- ❌ Hardcoded demo limit (3 candles) prevents full historical analysis

### Path to PASS

1. Add `SetupOutcome.NOT_EXECUTED` enum
2. Fix H4/H1 completed-candle boundary
3. Remove demo limit; process all M15 candles
4. Rename `final_metrics` keys to accurate terminology
5. Integrate real zone detection (or document as V1 placeholder with correct terminology)
6. Update affected tests to assert correct semantics

### Preserved Unresolved Decisions

Per constraints, all strategy decisions remain in `STRATEGY_SPEC.md`:
- Zone detection rules
- SL/TP rule definitions
- Entry confirmation criteria
- FVG/OB confluence logic
- Risk/position sizing

---

*READ-ONLY audit. No source files modified. All Phase 3B.3.1 fixes preserved.*