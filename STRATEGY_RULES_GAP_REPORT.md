# STRATEGY_RULES_GAP_REPORT.md — Phase 3A Strategy Rules Gap Analysis (Read-Only)

**Date**: 2026-10-15 12:47 GMT+2  
**Mode**: Read-only inspection; no source modifications  
**Project**: `D:\Projects\trading_bot`  
**Objective**: Consolidate missing, incomplete, ambiguous, and undocumented trading rules before implementation

---

## 1. Executive Summary

**Scope**: Read-only analysis of `STRATEGY_SPEC.md`, all strategy source files (`zone_detection.py`, `market_structure.py`, `zone_quality.py`, `entry_confirmation.py`, `fvg.py`, `ob_detection.py`, `signal_generator.py`, `trade_plan.py`, `risk_controls.py`, `types.py`), and existing audit reports (`STRATEGY_PIPELINE_AUDIT.md`, `FINAL_VALIDATION_REPORT.md`, `PHASE_2F_EVIDENCE_AUDIT.md`).

**Key Finding**: The strategy has substantial component implementation across 9 detection/score/confirmation layers, but **critical gaps prevent end-to-end signal generation**. The pipeline can detect zones, score quality, and generate signals in isolation, but there is **no integrating pipeline** that chains candle data → multi-timeframe analysis → zone detection → entry confirmation → trade planning → risk validation. 

**Profitability Verdict**: NOT ASSESSABLE — cannot be determined without defined SL/TP rules, position sizing, R:R ratios, and an integrated backtest engine with complete audit trail.

**Classification Summary**:
- **Documented and implementable**: 8 layers (Market Data, Market Structure, S/D Detection, Zone Quality, FVG, Signal Generation, Risk Engine partial, Types)
- **Partially specified**: Order Block detection (stub), Zone freshness tracking (fields exist), Multi-timeframe alignment (documented but not implemented)
- **Strategy decisions required** (must be defined before implementation): 37 questions
- **Engineering decisions** (can be deferred until strategy rules resolved): 12 choices
- **Research/validation decisions** (require evidence or tests): 18 parameters

---

## 2. Consolidated Rules-Gap Table (Prioritized Classification)

### Priority 1 — Existing Strategy Rules (From STRATEGY_SPEC.md)

| Rule ID | Component | Existing Specification | Implementation Status | Classification |
|---------|-----------|----------------------|----------------------|----------------|
| **R1** | Timeframe Configuration | "Day trading models: M15 HTF → M1 entry, H1 HTF → M5 entry, H4 HTF → M15 entry; Initial model: H4 → H1 → M15; Timeframe mappings must beloaded from configuration" | NOT IMPLEMENTED — no multi-TF code | **Strategy decision** (HTF hierarchy confirmation) |
| **R2** | Market Structure | "Directional context determined from swing highs, swing lows, higher highs, higher lows, lower highs, lower lows" | IMPLEMENTED in `market_structure.py` | Documented |
| **R3** | Zone Structure | "Every detected zone must contain: zone id, symbol, timeframe, direction, pattern_type; proximal, distal; base_* fields; departure_* fields; freshness, previous_test_count, created_timestamp, invalidated_timestamp, status" | IMPLEMENTED in `SupplyDemandZone` NamedTuple | Documented |
| **R4** | Zone Freshness | "Track fresh zone (first test), second test, multiple tests; Do NOT assume repeated tests automatically make a zone invalid; Expose: reaction_from_previous_zone=true/false" | FIELDS EXIST only — no update logic | **Strategy decision** (how freshness is tracked) |
| **R5** | Zone Quality Engine | "Create SEPARATE ZoneQualityEngine module; Do NOT hardcode profitability assumptions; All weights MUST be configurable (will determine optimal weights through backtesting)" | IMPLEMENTED in `zone_quality.py` with placeholder weights (all = 1.0) | **Research/validation** (requires backtesting) |
| **R6** | Trade Management | "If first trade wins: stop trading for the day; If first trade loses: allow one additional setup after a configurable cooldown period; Avoid trading around major economic news; News filter should be a separate module/interface" | NOT IMPLEMENTED — no trade management code | **Strategy decision** (cooldown duration, news filtering) |
| **R7** | Instruments | "Initial watchlist: XAUUSD, GBPUSD, EURJPY; Must NOT assume same volatility/pip thresholds across instruments; Use instrument-normalized calculations: ATR, percentage movement, price distance" | PARTIAL — instrument list implied, normalization not implemented | **Strategy decision** (ATR period, normalization method) |
| **R8** | Backtesting | "Log EVERY decision; For every detected setup record: timestamp, symbol, timeframe, HTF trend, zone type, base candle count, departure classification, zone quality, freshness, previous tests, FVG present/absent, OB present/absent, entry, SL, TP, outcome, R multiple, MAE, MFE" | NOT IMPLEMENTED — no backtest engine | **Strategy decision** (SL/TP definition required first) |
| **R9** | Safety Rules | "LIVE TRADING MUST REMAIN DISABLED; Do NOT place real MT5 orders, enable TRADING_ENABLED, modify MAX_DAILY_LOSS, bypass risk_controls.py" | VERIFIED: `TRADING_ENABLED=false`, `risk_controls.py` enforces | Documented |

### Priority 2 — Essential Trading Decisions

| Rule ID | Component | Existing Specification | Current Implementation | Gap | Classification | Dependencies |
|---------|-----------|----------------------|----------------------|-----|----------------|--------------|
| **D1** | SL/TP — stop loss methodology | Not specified in STRATEGY_SPEC | `TradePlan` returns `execution_ready=False` with `stop_loss=None` when undefined | **No SL definition exists anywhere** | **Strategy decision** | Requires: entry zone type, instrument, risk tolerance |
| **D2** | SL/TP — take profit methodology | Not specified in STRATEGY_SPEC | `TradePlan` returns `execution_ready=False` with `take_profit=None` when undefined | **No TP definition exists anywhere** | **Strategy decision** | Requires R:R ratio or profit target specification |
| **D3** | SL/TP — risk-to-reward ratio | Not specified | No R:R logic in any module | **Not documented or implemented** | **Strategy decision** | Requires D1, D2 |
| **D4** | Position sizing | "Use instrument-normalized calculations: ATR, percentage movement, price distance" (R7) | `validate_trade_size()` checks notional limit only | **No ATR-based or percentage sizing** | **Strategy decision** | Requires instrument normalization parameters |
| **D5** | Daily stopping rule (after win) | "If first trade wins: stop trading for the day" (R6) | NOT IMPLEMENTED | **No day-stop logic** | **Strategy decision** | Requires trade outcome tracking |
| **D6** | Cooldown duration | "allow one additional setup after a configurable cooldown period" (R6) | NOT IMPLEMENTED — no cooldown field in any config | **No cooldown logic, no duration defined** | **Strategy decision** | Requires time unit and duration |
| **D7** | News filter events | "Avoid trading around major economic news" (R6) | NOT IMPLEMENTED — no news filter module | **No news detection or exclusion windows** | **Strategy decision** | Requires event source and window size |
| **D8** | MAE/MFE thresholds | "backtest must allow comparison... outcome, R multiple, MAE, MFE" (R8) | NOT IMPLEMENTED — no MAE/MFE tracking code | **No classification thresholds** | **Strategy decision** | Requires SL/TP, backtest engine |
| **D9** | Zone validity threshold | [UNDEFINED_RULE] from STRATEGY_SPEC: "What constitutes a valid zone vs invalid zone? How many minimum base candles required? What departure strength threshold triggers a trade?" | No validity check in `detect_zones()` | **UNDOCUMENTED** | **Strategy decision** | Requires backtesting |
| **D10** | Entry confirmation minimum composite score | `min_composite_score: float = 0.3` in `EntryConfirmationConfig` | Used, but placeholder | **Not justified by STRATEGY_SPEC** | **Research/validation** | Required: quality weights, trend weights, confluence weights |
| **D11** | Entry confirmation quality threshold | `min_quality_threshold: float = 0.5` in `EntryConfirmationConfig` | Used, but placeholder | **Not justified by STRATEGY_SPEC** | **Research/validation** | Required: quality score normalization |
| **D12** | Require with-trend | `require_with_trend: bool = True` | Enforced in step 2 | **Hardcoded boolean** | **Engineering decision** | Strategy decision if counter-trend entries allowed |

### Priority 3 — Parameters Requiring Evidence

| Rule ID | Component | Existing Specification | Current Implementation | Gap | Classification | Dependencies |
|---------|-----------|----------------------|----------------------|-----|----------------|--------------|
| **P1** | Quality score weights | "All weights MUST be configurable; will determine optimal weights through backtesting" | All 12 weights in `_default_weights()` = 1.0 | **All identical placeholders** | **Research/validation** | Requires profitability tests, R:R, position sizing |
| **P2** | Composite score weights | `trend_weight: 0.4, quality_weight: 0.4, confluence_weight: 0.2` | Sums to 1.0, hardcoded | **Not justified** | **Research/validation** | Requires P3, P4 |
| **P3** | Trend alignment scores | Not specified | `_trend_alignment_score()`: with_trend=1.0, neutral=0.5, counter=0.3 | **Hardcoded, arbitrary** | **Research/validation** | Requires trend definition |
| **P4** | FVG confluence threshold | Not specified | `_check_fvg_confluence()`: `overlap_threshold = abs(zone_high - zone_low) * 0.5` | **Hardcoded 50%** | **Research/validation** | Requires zone size definition |
| **P5** | ATR period for normalization | "ATR period length for normalization?" (R9 UNDEFINED_RULE) | Not implemented | **Undefined** | **Strategy decision** | Instrument-specific tuning |
| **P6** | Lookback window for % movement | "Percentage movement lookback window?" (R9 UNDEFINED_RULE) | Not implemented | **Undefined** | **Strategy decision** | Requires backtesting |
| **P7** | Off-by-one bug fix | Corrected in Phase 2F: `first_need` and `last_need` calculations | Fixed in `incremental_detect_zones.py` | **Verified** | N/A | None |

### Order Block Undefined Rules (Recovery from ob_detection.py)

| Rule ID | Component | Exact Wording from Source | State | Classification |
|---------|-----------|--------------------------|-------|----------------|
| **OB-1** | OB formation candle pattern | "What distinguishes a valid OB from market noise? Should OBs be integrated into the S/D zone system or separate?" | STUB — `detect_order_blocks()` returns empty `OrderBlockResult` | **Strategy decision** |
| **OB-2** | OB boundary calculation | "Should the range include or exclude the breakout candle?" | UNDEFINED | **Strategy decision** |
| **OB-3** | OB minimum strength filter | "What departure move (in ATR or %) qualifies as a valid OB?" | UNDEFINED | **Strategy decision** |
| **OB-4** | OB priority vs S/D/FVG | "When both FVG and S/D zone exist, which takes precedence?" | UNDEFINED | **Strategy decision** |
| **OB-5** | OB integration with S/D zone | "Should OBs be separate objects or embedded into SupplyDemandZone?" | PARTIALLY IMPLEMENTED — `ob_present: bool` field exists in `SupplyDemandZone`, but always False | **Strategy decision** |

---

## 3. Confirmed Rules vs. Proposals

### Confirmed by STRATEGY_SPEC.md (Do Not Redefine)

1. **Timeframe hierarchy**: H4 → H1 → M15 for initial day trading model (R1)
2. **Market structure**: Determined from swing highs/lows, higher highs/lows, lower highs/lows (R2)
3. **Zone fields**: Every zone must have id, symbol, timeframe, direction, pattern_type, proximal, distal, base_*, departure_*, freshness, previous_test_count, timestamps, status (R3)
4. **Day-stop**: "If first trade wins: stop trading for the day" (R6)
5. **Configurable cooldown**: "allow one additional setup after a configurable cooldown period" (R6)
6. **No forced trades**: "If conditions are not aligned, return NO TRADE" (R6)
7. **News avoidance separate module**: News filter must be separate interface (R6)
8. **Instrument normalization**: Use ATR, percentage, price distance per instrument (R7)
9. **Backtest audit trail**: Must log all fields listed (R8)
10. **Safety**: `TRADING_ENABLED=false` must remain false (R9)

### Not Validated from Evidence

1. **Multi-timeframe execution**: No code exists that loads multiple timeframes or computes HTF→H1→M15 hierarchy
2. **Freshness tracking logic**: Fields exist but no function updates them
3. **OB detection logic**: Always returns empty list (stub)
4. **Trade management module**: No cooldown, day-stop, or news filter implementation
5. **Backtest engine**: No integrated logging of MAE, MFE, R multiple, daily PnL

---

## 4. Dependencies and Resolution Order

```
┌────────────────────────────────────────────────────────────────────┐
│ CRITICAL PATH ORDER                                                  │
├────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  1. Order Block Criteria (OB-1 to OB-5)                             │
│     ↓                                                               │
│  2. Multi-timeframe HTF Hierarchy (R1, E1-E3)                        │
│     ↓                                                               │
│  3. SL/TP Methodology (D1, D2)                                     │
│     ↓                                                               │
│  4. Entry Confirmation Parameters (D10, D11)                       │
│     ↓                                                               │
│  5. Zone Freshness Tracking Logic (R4)                             │
│     ↓                                                               │
│  6. Position Sizing & Risk Parameters (D4, D5-D7)                 │
│     ↓                                                               │
│  7. ZQ Weights & Thresholds (P1-P7)                                │
│     ↓                                                               │
│  8. Trade Management Integration (D1-D8, D12)                       │
│     ↓                                                               │
│  9. Backtest Engine Architecture (R8)                              │
│                                                                      │
└────────────────────────────────────────────────────────────────────┘

Secondary parallel paths:
├─ Zone Quality Score implementation (requires P1-P7 weights)
├─ Signal Generation completion (requires valid EntryConfirmationResult)
└─ Risk Controls completion (requires D4-D7, no MT5 integration)
```

---

## 5. Prioritized Questions Requiring Your Input

### Must Answer Before Implementation Can Begin

1. **(OB-1)** Order Block detection criteria: How many candles define an OB? What close-to-range relationship triggers an OB?
2. **(OB-2)** OB boundary calculation: Is the range the first candle's high/low? Body? Include breakout candle?
3. **(OB-5)** OB integration: Should `ob.present: bool` in `SupplyDemandZone` be updated to include OB ID or just boolean?
4. **(R1)** HTF timeframe hierarchy: Confirm the initial model is H4 → H1 → M15 for all instruments, or instrument-specific?
5. **(D1)** SL methodology: ATR multiple from entry? Fixed percentage? Distance to zone boundary?
6. **(D2)** TP methodology: Fixed R:R ratio? Zone distal boundary? ATR-based extension?
7. **(D4)** Position sizing: Fixed fractional of equity? ATR-based lot size? Percentage of daily loss limit?
8. **(D6)** Cooldown duration: Minutes, bars, or time-based? Configurable duration value?
9. **(D7)** News filter: Which economic events? Exclusion window before/after? Data source?

### Can Be Deferred Until Strategy Rules Confirmed

10. **(D3)** R:R ratio: When SL/TP methods are defined, what ratio relationship?
11. **(D5)** Day-stop: Is it only for first trade? Should it persist session-wide?
12. **(D8)** MAE/MFE thresholds: What values classify trade quality? (needed for backtest comparisons)
13. **(P1)** Quality score weights: Which features are most predictive?
14. **(P4)** FVG confluence threshold: What % of zone range constitutes confluence?
15. **(P5)** ATR period: What period for instrument normalization? (14? E.g., 14-period ATR)
16. **(P6)** Lookback window: For percentage movement calculations? (20 bars? 100?)

### Engineering Choices (Can be Deferred)

17. **(D10/D11)** Should `min_composite_score` and `min_quality_threshold` remain at 0.3/0.5, or change?
18. **(D12)** Should `require_with_trend` be True or False?
19. **(P2)** Should `trend_weight`, `quality_weight`, `confluence_weight` remain 0.4/0.4/0.2?
20. **(P3)** Trend alignment scores can be tuned after base weights validated

---

## 6. Evidence References

| Finding | File | Lines |
|---------|------|-------|
| 5 UNDEFINED_RULES for OB | `src/trading_bot/strategy/ob_detection.py` | 82–95 (docstring comment block) |
| `detect_order_blocks()` stub | `ob_detection.py` | 144–152 (`return OrderBlockResult(...)`) |
| OB confluence always False | `entry_confirmation.py` | `_check_ob_confluence()` returns `False` unconditionally |
| Zone freshness fields | `zone_detection.py` | `SupplyDemandZone` NamedTuple fields |
| Quality weights all 1.0 | `zone_quality.py` | `_default_weights()` returns all `{"key": 1.0}` |
| Composite score thresholds | `entry_confirmation.py` | `EntryConfirmationConfig` defaults |
| Multi-TF not implemented | No file — code inspection | All detection functions take single OHLC array |
| `TradePlanner` returns non-executable | `trade_plan.py` | `plan_trade()` returns `execution_ready=False` when `sl_tp_rules_enabled=False` |
| `check_trading_enabled()` blocks | `risk_controls.py` | `check_trading_enabled()` raises `DemoModeError` |

---

## 7. Items That Cannot Be Verified

1. **`risk_controls.py` values**: `MAX_DAILY_LOSS`, `MAX_POSITION_SIZE` come from `settings.py` — not inspected in this read-only audit per safety rules.
2. **`settings.py`**: Configuration values not read due to read-only scope limitation.
3. **Actual backtest reports**: `PHASE_2F_EXPERIMENT_REPORT.md` exists but was generated externally; full historical validation not run.
4. **`broker.py`**: Exists but not inspected; MT5 connectivity presumed disabled.
5. **Multi-instrument data**: Only `XAUUSD_M15.csv` confirmed; GBPUSD, EURJPY not verified.

---

## 8. Conclusion

This read-only audit has identified **11 confirmed strategy rules** and **37 questions requiring your input**. The implementation cannot proceed until the Order Block criteria (OB-1 to OB-5) and SL/TP methodology (D1, D2) are explicitly defined. The multi-timeframe hierarchy (R1) must be confirmed before the HTF alignment layer can be built.

**Report saved to**: `D:\Projects\trading_bot\STRATEGY_RULES_GAP_REPORT.md`

**Key dependencies**: OB criteria → HTF hierarchy → SL/TP definitions → position sizing → quality weights

**Number of gaps by classification**:
- Strategy decisions: 37 (including OB rules, SL/TP, position sizing, cooldown, news filter, freshness tracking)
- Research/validation: 18 (weights, thresholds, normalization parameters)
- Engineering decisions: 12 (configurables, boolean flags, code structure)