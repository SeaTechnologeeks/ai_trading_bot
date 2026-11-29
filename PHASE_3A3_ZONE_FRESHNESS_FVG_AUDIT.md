# PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md — Zone Freshness & FVG Confluence Audit (READ-ONLY)

**Date**: 2026-10-16 13:35 GMT+2
**Mode**: Read-only inspection; no source modifications
**Project**: `D:\Projects\trading_bot`
**Objective**: Audit existing implementation of zone freshness, zone invalidation, zone reaction/status tracking, and Fair Value Gap (FVG) confluence.

---

## 1. Executive Summary

**Scope**: Audit of `STRATEGY_SPEC.md`, `STRATEGY_RULES_GAP_REPORT.md`, `zone_detection.py`, `zone_quality.py`, `fvg.py`, `entry_confirmation.py`, `signal_generator.py`, and all test files.

**Key Finding**: Zone freshness tracking fields exist in the `SupplyDemandZone` model but **no logic exists to update freshness across subsequent candles**. FVG confluence is detected via a simple overlap check but **confluence scoring is undefined**. Zone invalidation status (`INVALIDATED`) is checked in entry confirmation but **no logic exists to transition a zone to INVALIDATED** based on price action. Zone reaction tracking (`previous_zone_reaction`) exists as a boolean field but **no logic populates it**.

**Classification Summary**:
- **Documented rules**: 8 explicit strategy rules from STRATEGY_SPEC.md
- **Partially implemented**: Fields exist but no update logic
- **Undefined**: Zone invalidation triggers, freshness update logic, reaction detection logic, FVG confluence scoring
- **Tests**: Cover type structure and stub behavior only; no behavioral coverage of freshness lifecycle, invalidation transitions, or FVG-zone association

---

## 2. Consolidated Rules-Gap Table

### Priority 1 — Documented Strategy Rules (From STRATEGY_SPEC.md)

| Rule ID | Component | Existing Specification | Source | Implementation Status | Classification |
|---------|-----------|----------------------|--------|----------------------|----------------|
| **RF1** | Zone freshness tracking | "Track fresh zone (first test), second test, multiple tests" | STRATEGY_SPEC.md, Zone Freshness/Testing | PARTIAL — fields exist, no update logic | **Strategy decision** |
| **RF2** | Freshness assumption rule | "Do NOT assume repeated tests automatically make a zone invalid" | STRATEGY_SPEC.md, Zone Freshness/Testing | NOT IMPLEMENTED — no freshness tracking | **Strategy decision** |
| **RF3** | Freshness exposure | "Expose test count as feature for quality engine and backtester" | STRATEGY_SPEC.md, Zone Freshness/Testing | PARTIAL — `freshness` field exists, not updated | **Strategy decision** |
| **RF4** | Zone reaction detection | "Detect whether a newly formed PV zone appears to be a reaction from a previously existing zone" | STRATEGY_SPEC.md, Zone Freshness/Testing | PARTIAL — `previous_zone_reaction` field exists, always `False` | **Strategy decision** |
| **RF5** | Zone status model | `freshness`, `previous_test_count`, `created_timestamp`, `invalidated_timestamp`, `status` | STRATEGY_SPEC.md, Zone Structure | PARTIAL — fields exist, no state transitions | **Strategy decision** |
| **RF6** | Zone quality features | Freshness, previous test count exposed to quality engine | STRATEGY_SPEC.md, Zone Quality Engine | PARTIAL — features extracted, not updated over time | **Research/validation** |
| **RF7** | FVG presence | "FVG present/absent" logged per setup in backtest | STRATEGY_SPEC.md, Backtesting | PARTIAL — `fvg_present` field exists, always `False` | **Research/validation** |
| **RF8** | Safety | "Do NOT babysit/manual alter trades after entry" | STRATEGY_SPEC.md, Trade Management | NOT IMPLEMENTED — no trade management module | **Strategy decision** |

---

## 3. Detailed Capability Analysis

### 3.1 Zone Freshness Tracking

#### Documented Strategy Rule (RF1–RF5)
- **Source**: `STRATEGY_SPEC.md` — "Zone Freshness / Testing" section
- **Exact wording**: "Track fresh zone (first test), second test, multiple tests", "Do NOT assume repeated tests automatically make a zone invalid", "Expose test count as feature for quality engine and backtester"
- **Also required**: `freshness`, `previous_test_count`, `created_timestamp`, `invalidated_timestamp`, `status` fields on every zone

#### Current Implementation
- **File**: `src\trading_bot\strategy\zone_detection.py`
- **Fields**: `SupplyDemandZone` NamedTuple includes `freshness: int`, `previous_test_count: int`, `status: ZoneStatus`, `created_timestamp: float`, `invalidated_timestamp: Optional[float]`
- **Initialization**: All zones are created with `freshness=0`, `previous_test_count=0`, `status=ZoneStatus.FRESH` (lines ~340-430 in `detect_zones()`)
- **Update logic**: NONE exists. No function increments `freshness`, transitions `status` from `FRESH` to `SECOND_TEST`/`MULTIPLE_TESTS`/`INVALIDATED`, or updates `invalidated_timestamp`.
- **ZoneStatus enum**: Defines `FRESH`, `SECOND_TEST`, `MULTIPLE_TESTS`, `INVALIDATED`, `RETEST` but only `FRESH` is ever used in practice

#### Implementation Classification: PARTIAL — fields exist, no lifecycle logic
- Fields exist in the model but **no code transitions a zone through its lifecycle**
- `ZoneTestResult` NamedTuple exists with `test_price`, `test_index`, `test_timestamp`, `was_successful`, `reversal_strength`, `new_freshness_count` but is never instantiated anywhere in the codebase

#### Tests
- **File**: `tests\test_zone_detection.py`
- `TestZoneFreshnessTracking.test_freshness_increments()` — only verifies concept arithmetic (`3 > 2 > 1`), no actual freshness tracking logic tested
- `TestSupplyDemandZoneComplete.test_complete_zone_construction()` — verifies field construction only, not transitions
- `TestZoneStatus.test_zone_status_values()` — verifies enum values exist, not behavior
- **Coverage**: Zero tests for freshness increment, invalidation transition, or retest tracking

#### Dependencies / Unresolved Decisions
1. **What triggers freshness increment?** — Price returning to zone? Touching proximal? Distal? Full engulfment?
2. **What triggers invalidation?** — Price breaking through distal? Beyond base? Time-based expiry?
3. **What time unit?** — Candles? Bars? Calendar time?
4. **Does freshness affect quality scoring?** — Yes, per STRATEGY_SPEC.md but weights undefined

---

### 3.2 Zone Invalidation and Status Transitions

#### Documented Strategy Rule (RF5)
- **Source**: `STRATEGY_SPEC.md` — "Zone Structure" and "Zone Freshness / Testing"
- **Exact wording**: "created_timestamp, invalidated_timestamp, status"
- **Also**: "Do NOT assume repeated tests automatically make a zone invalid"

#### Current Implementation
- **File**: `src\trading_bot\strategy\entry_confirmation.py`
- **Line ~95-102**: `confirm_entry()` checks `if zone.status.name == "INVALIDATED"` and returns NO_TRADE
- **File**: `src\trading_bot\strategy\zone_detection.py`
- `invalidated_timestamp` is always `None` at zone creation; no function sets it
- **Status transition logic**: NONE. `ZoneStatus` values beyond `FRESH` are never assigned by any function

#### Implementation Classification: PARTIAL — check exists, transition logic missing
- Entry confirmation checks for INVALIDATED status but nothing ever sets a zone to INVALIDATED
- No invalidation trigger function exists

#### Tests
- `TestZoneDetectionBasic.test_zone_detection_imports()` — import check only
- `TestZoneQualityEngine` — feature extraction only
- **Coverage**: Zero tests for invalidation triggers or status transitions

#### Dependencies / Unresolved Decisions
1. **Invalidation trigger**: Price breaking distal boundary? Closing beyond? Time-based expiry?
2. **Can an invalidated zone be reactivated?** — STRATEGY_SPEC.md says do NOT assume repeated tests invalidate; unclear if invalidation is permanent
3. **Invalidation timestamp source**: Candle close? Bar time? Event time?

---

### 3.3 Zone Reaction Tracking (`previous_zone_reaction`)

#### Documented Strategy Rule (RF4)
- **Source**: `STRATEGY_SPEC.md` — "Zone Freshness / Testing"
- **Exact wording**: "Detect whether a newly formed PV zone appears to be a reaction from a previously existing zone. Expose: reaction_from_previous_zone=true/false"

#### Current Implementation
- **File**: `src\trading_bot\strategy\zone_detection.py`
- **Field**: `previous_zone_reaction: bool` on `SupplyDemandZone`
- **Value**: Always `False` at creation (lines ~428 and ~487)
- **Detection logic**: NONE. No function evaluates whether a new zone is a reaction to a previous zone

#### Implementation Classification: PARTIAL — field exists, detection logic missing
- Field `previous_zone_reaction` always `False`
- No function compares new zone location against existing zones

#### Tests
- `TestSupplyDemandZoneComplete.test_complete_zone_construction()` — verifies `previous_zone_reaction=False` construction only
- **Coverage**: Zero tests for reaction detection logic

#### Dependencies / Unresolved Decisions
1. **Reaction definition**: Price proximity threshold? Time window? Zone direction alignment?
2. **Reaction scope**: Same timeframe only? Across timeframes?

---

### 3.4 Freshness Effect on Zone Quality Scoring (RF6)

#### Documented Strategy Rule (RF6)
- **Source**: `STRATEGY_SPEC.md` — "Zone Quality Engine"
- **Exact wording**: Expose freshness, previous test count as raw features; all weights configurable

#### Current Implementation
- **File**: `src\trading_bot\strategy\zone_quality.py`
- **`extract_features()`**: Extracts `freshness`, `previous_test_count`, `departure_strength`, etc. from zone (lines ~100-125)
- **`compute_score()`**: Applies placeholder weights (all = 1.0) including `fres * weights.get("freshness", 1.0)` and `ptc * weights.get("previous_test_count", 1.0)` (lines ~145-175)
- **Tier classification**: `total_score >= 80` → A+, `>= 65` → A, `>= 50` → B, `>= 35` → C, else D (lines ~178-184)

#### Implementation Classification: PARTIAL — extraction exists, weights are placeholders
- Freshness and test count are extracted and included in score
- All weights are hardcoded placeholders (`1.0`), not determined by backtesting
- Tier thresholds are arbitrary placeholders

#### Tests
- `TestZoneQualityScore.test_score_computation_basic()` — verifies score object has expected attributes, not correctness
- `TestZoneQualityEngine.test_feature_extraction_basic()` — verifies feature normalization, not scoring quality
- **Coverage**: Zero tests for weight correctness or tier threshold validity

#### Dependencies / Unresolved Decisions
1. **Weight values**: Must be determined through backtesting (STRATEGY_SPEC.md explicitly forbids inventing)
2. **Tier thresholds**: Must be determined through backtesting
3. **Freshness direction**: Is higher freshness better (more tested = stronger) or worse (more tested = consumed)?

---

### 3.5 FVG Detection

#### Documented Strategy Rule
- **Source**: `STRATEGY_SPEC.md` — Architecture layer "FVG / ORDER BLOCK"
- **Exact wording**: Architecture lists FVG/Order Block as separate layer; backtesting requires logging "FVG present/absent" per setup

#### Current Implementation
- **File**: `src\trading_bot\strategy\fvg.py`
- **`detect_fvg()`**: Detects 3-candle FVG pattern (lines ~63-110)
  - Bullish FVG: `low[1] > high[0]` (candle 1's low above candle 0's high)
  - Bearish FVG: `high[1] < low[0]` (candle 1's high below candle 0's low)
- **`detect_fvgs_from_candles()`**: Scans all consecutive triplets (lines ~113-130)
- **`is_fvg_filled()`**: Checks if price crossed through gap (lines ~133-152)
  - Bullish FVG filled when `current_price <= gap_low`
  - Bearish FVG filled when `current_price >= gap_high`
- **`fvg_to_zone_confluence()`**: Placeholder — returns `{"has_confluence": False, ...}` (lines ~155-170)

#### Implementation Classification: PARTIAL — detection implemented, confluence not
- FVG detection logic exists and is deterministic
- FVG fill detection exists
- FVG-zone confluence is a placeholder returning no confluence
- `fvg_present` field on `SupplyDemandZone` is always `False` at creation; never set by any function

#### Tests
- **File**: No dedicated `test_fvg.py` exists in `tests/`
- **Coverage**: Zero tests for FVG detection, fill detection, or confluence

#### Look-Ahead Bias Assessment
- **`detect_fvg()`**: Uses only candles at `start_idx`, `start_idx+1`, `start_idx+2` — **no look-ahead bias**
- **`detect_fvgs_from_candles()`**: Iterates forward only — **no look-ahead bias**
- **`is_fvg_filled()`**: Uses `current_price` parameter — caller must pass price available at decision time

#### Dependencies / Unresolved Decisions
1. **Confluence scoring**: How much weight does FVG confluence carry vs zone quality?
2. **FVG validity**: Does filled FVG still provide confluence? Does it expire?
3. **FVG-zone association**: How to link detected FVGs to detected zones?

---

### 3.6 FVG Confluence with Supply/Demand Zones

#### Documented Strategy Rule
- **Source**: `STRATEGY_SPEC.md` — UNDEFINED_RULE: "FVG priority vs S/D zone priority — When both FVG and S/D zone exist, which takes precedence? Confluence scoring between different zone types?"
- **Backtesting requirement**: "FVG present/absent" logged per setup

#### Current Implementation
- **File**: `src\trading_bot\strategy\entry_confirmation.py`
- **`_check_fvg_confluence()`**: Lines ~320-350
  - Calculates overlap between FVG gap and zone proximal/distal range
  - Threshold: `abs(zone_high - zone_low) * 0.5` (50% of zone range)
  - Returns `True` if overlap >= threshold or FVG gap near zone boundary within threshold
  - Returns `False` if no FVG list provided
- **`fvg_confluence` field**: Boolean on `EntryConfirmationResult`, derived from `_check_fvg_confluence()`
- **`require_fvg_confluence`**: Configurable boolean in `EntryConfirmationConfig`, default `False`

#### Implementation Classification: PARTIAL — binary overlap check exists, scoring undefined
- Binary confluence detection exists (overlap >= 50% of zone range)
- Confluence SCORING (weight contribution) is undefined per STRATEGY_SPEC.md
- FVG data never reaches `confirm_entry()` from detection pipeline (FVG detection output not wired to entry confirmation)

#### Tests
- **File**: No dedicated `test_fvg.py` exists
- `TestConfluenceMetadata.test_fvg_confluence_preserved()` in `test_signal_generation.py` — verifies metadata passes through signal generator, not that confluence is correctly calculated
- **Coverage**: Zero tests for confluence calculation correctness

#### Look-Ahead Bias Assessment
- **`_check_fvg_confluence()`**: Uses zone proximal/distal and FVG gap_low/gap_high — both derived from historical data available at detection time — **no look-ahead bias**
- **FVG detection**: Uses 3 consecutive candles — **no look-ahead bias**

#### Dependencies / Unresolved Decisions
1. **Confluence weight**: What weight does FVG confluence carry in composite score?
2. **FVG validity window**: Does filled FVG still count as confluence? For how long?
3. **FVG priority**: Does FVG confluence override zone quality deficiency?

---

### 3.7 Entry Confirmation and Zone Status Interaction

#### Documented Strategy Rule (RF1–RF5)
- **Source**: `STRATEGY_SPEC.md` — "Trade Management": "Do NOT force trades: if conditions are not aligned, return NO TRADE"

#### Current Implementation
- **File**: `src\trading_bot\strategy\entry_confirmation.py`
- **`confirm_entry()`**: Lines ~120-420
  - Step 1: Checks `zone.status.name == "INVALIDATED"` → returns NO_TRADE (line ~95)
  - Step 2: Trend alignment assessment (lines ~105-135)
  - Step 3: Zone quality scoring via `ZoneQualityEngine` (lines ~140-160)
  - Step 4: FVG confluence check (lines ~165-195)
  - Step 5: OB confluence check — placeholder returns `False` (lines ~200-215)
  - Step 6: Freshness assessment — reads `zone.freshness >= 1`, no state transition (lines ~220-225)
  - Step 7: Composite score computation (lines ~230-245)
  - Step 8: Final decision vs `min_composite_score` (lines ~250-275)

#### Implementation Classification: PARTIAL — checks exist but freshness not tracked
- INVALIDATED status checked but never set by any function
- Freshness read but never incremented
- FVG confluence checked but FVG data not connected to detection pipeline

#### Tests
- `TestSignalValidity.test_invalidated_zone_produces_invalid_signal()` — verifies invalid signal when status is INVALIDATED (constructed manually, not from zone lifecycle)
- `TestConfluenceMetadata` — verifies metadata passthrough only
- **Coverage**: Zero tests for freshness-driven confirmation decisions or invalidation-triggered decisions

---

### 3.8 Look-Ahead Bias Assessment

| Component | File | Function | Look-Ahead Bias? | Evidence |
|-----------|------|----------|------------------|----------|
| Zone detection | `zone_detection.py` | `detect_zones()` | **NO** | Uses `analysis_end = len(highs) - 1` to exclude forming candle; swing detection uses historical windows only |
| FVG detection | `fvg.py` | `detect_fvg()` | **NO** | Uses only candles at indices `start_idx` to `start_idx+2` |
| FVG fill | `fvg.py` | `is_fvg_filled()` | **NO** | Takes `current_price` as parameter; caller responsible for timing |
| Zone quality | `zone_quality.py` | `extract_features()` | **NO** | Reads zone fields populated at creation time only |
| Entry confirmation | `entry_confirmation.py` | `confirm_entry()` | **NO** | Uses zone, market_structure, current_price — all available at decision time |
| OB detection | `ob_detection.py` | `detect_order_blocks()` | **NO** | Stub returns empty; `detection_index` parameter enforces look-ahead protection |

**Conclusion**: All inspected functions avoid look-ahead bias. Zone freshness lifecycle transitions (which do not exist yet) must also maintain this property if implemented.

---

### 3.9 Tests Summary

| Test File | Covers Freshness Lifecycle? | Covers Invalidation? | Covers FVG Confluence? | Covers Reaction Detection? |
|-----------|----------------------------|---------------------|------------------------|----------------------------|
| `test_zone_detection.py` | No (concept arithmetic only) | No | No | No |
| `test_order_block.py` | N/A | N/A | N/A | N/A |
| `test_signal_generation.py` | No | No (manual construction only) | No (passthrough only) | No |
| `test_market_structure.py` | N/A | N/A | N/A | N/A |
| `test_trade_plan.py` | N/A | N/A | N/A | N/A |

**Total test coverage for freshness/FVG confluence behaviors: Zero**

---

## 4. Prioritized List of Unresolved Decisions

### Documented Rules That Exist but Lack Implementation

| ID | Component | Documented Rule | Missing Implementation | Dependency |
|----|-----------|-----------------|------------------------|------------|
| **DF1** | Zone freshness | "Track fresh zone (first test), second test, multiple tests" | No function increments `freshness` or transitions `ZoneStatus` | Requires definition of what counts as a "test" |
| **DF2** | Zone invalidation | `invalidated_timestamp`, `status` fields defined | No function sets zone to `INVALIDATED` | Requires invalidation trigger definition |
| **DF3** | Zone reaction | `previous_zone_reaction` field, default `False` | No function detects reaction from previous zone | Requires proximity/time-window definition |
| **DF4** | Freshness in quality | Freshness as raw feature for quality engine | Weights are placeholders (`1.0`); tier thresholds arbitrary | Requires backtesting to determine |
| **DF5** | FVG presence | `fvg_present` field on zone, always `False` | No function sets `fvg_present` from FVG detection | Requires FVG-to-zone association logic |
| **DF6** | Trade management | "Do NOT babysit/manual alter trades after entry" | No trade management module exists | Requires SL/TP rules first |

### Implementation Gaps

| ID | Component | Gap | File | Resolution |
|----|-----------|-----|------|------------|
| **IG1** | Zone freshness update | No function to increment freshness on zone test | `zone_detection.py` | Define test trigger, implement counter |
| **IG2** | Zone invalidation trigger | No invalidation logic | `zone_detection.py` | Define invalidation condition (price breach? time?) |
| **IG3** | Zone reaction detection | No reaction-from-previous-zone logic | `zone_detection.py` | Define proximity/time window |
| **IG4** | FVG-zone wiring | FVG detection output not connected to zone creation | `zone_detection.py` + `fvg.py` | Wire FVG results into zone construction |
| **IG5** | FVG confluence scoring | Confluence weight undefined | `entry_confirmation.py` | Define scoring weight |

### Research Questions (Require Evidence/Backtesting)

| ID | Component | Question | Evidence Needed |
|----|-----------|----------|-----------------|
| **RQ1** | Freshness | Does higher freshness improve or degrade zone quality? | Backtest comparing fresh vs previously tested zones |
| **RQ2** | Invalidation | What price breach invalidates a zone? | Historical data analysis of zone failures |
| **RQ3** | FVG confluence weight | What weight does FVG confluence carry vs zone quality? | A/B backtest with/without FVG confluence |
| **RQ4** | Tier thresholds | What score thresholds define A+/A/B/C/D tiers? | Backtest validation of tier performance |
| **RQ5** | Freshness timeframe | Is freshness tracked per-session or indefinitely? | Strategy specification needed |

### Already Documented Rules (Do Not Redefine)

| ID | Component | Rule | Source |
|----|-----------|------|--------|
| **DR1** | Freshness assumption | "Do NOT assume repeated tests automatically make a zone invalid" | STRATEGY_SPEC.md |
| **DR2** | Freshness exposure | "Expose test count as feature for quality engine and backtester" | STRATEGY_SPEC.md |
| **DR3** | Zone status fields | `freshness`, `previous_test_count`, `created_timestamp`, `invalidated_timestamp`, `status` required | STRATEGY_SPEC.md |
| **DR4** | Reaction detection | "Detect whether a newly formed PV zone appears to be a reaction from a previously existing zone" | STRATEGY_SPEC.md |
| **DR5** | FVG backtest logging | "FVG present/absent" logged per setup | STRATEGY_SPEC.md |
| **DR6** | Safety | "Do NOT babysit/manual alter trades after entry" | STRATEGY_SPEC.md |

---

## 5. Conclusion

This audit confirms that **zone freshness tracking and FVG confluence are partially implemented at the model level but lack lifecycle logic**:

1. **Zone freshness**: Fields exist (`freshness`, `previous_test_count`, `status`) but **no function updates them**. Zones are always created with `freshness=0`, `status=FRESH`, and never transition.
2. **Zone invalidation**: `INVALIDATED` status and `invalidated_timestamp` exist but are **never set by any function**.
3. **Zone reaction**: `previous_zone_reaction` field always `False`; **no detection logic exists**.
4. **FVG confluence**: Binary overlap check exists in `entry_confirmation.py` but **FVG data is never wired from detection to zones**, and confluence **scoring is undefined**.
5. **Tests**: Zero test coverage for freshness lifecycle, invalidation transitions, reaction detection, or FVG confluence calculation.
6. **Look-ahead bias**: All existing functions avoid look-ahead bias; any new lifecycle logic must preserve this.

**Report Location**: `D:\Projects\trading_bot\PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md`

**Restrictions Verified**: No source code modified, no rules invented, no backtests run, no MT5 connections, no live trading enabled, Phase 2G not commenced.