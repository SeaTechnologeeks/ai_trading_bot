# PHASE_3A5_MASTER_DECISION_REGISTER.md — Consolidated Decision Register

**Date**: 2026-10-21 00:50 GMT+2  
**Mode**: READ-ONLY consolidation of Phases 3A.1–3A.4  
**Project**: `D:\Projects\trading_bot`  
**Source Reports**: `STRATEGY_SPEC.md`, `STRATEGY_RULES_GAP_REPORT.md`, `PHASE_3A2_RISK_RULES_AUDIT.md`, `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md`, `PHASE_3A4_MULTITIMEFRAME_AUDIT.md`

---

## 1. Master Decision Register

Every unresolved item from Phases 3A.1–3A.4 assigned a unique ID.

| ID | Description | Category | Priority | Dependencies | Authoritative Evidence | Resolution Owner |
|----|-------------|----------|----------|--------------|------------------------|------------------|
| **OB-1** | Order Block formation candle pattern | Strategy decision | P0 | None | `ob_detection.py:82-95` (UNDEFINED_RULES) | Bafo |
| **OB-2** | OB boundary calculation (include breakout candle?) | Strategy decision | P0 | OB-1 | `ob_detection.py:82-95` | Bafo |
| **OB-3** | OB minimum strength filter (ATR/% departure) | Strategy decision | P1 | OB-1 | `ob_detection.py:82-95` | Bafo |
| **OB-4** | OB priority vs S/D/FVG (precedence rules) | Strategy decision | P1 | OB-1, FVG-1 | `STRATEGY_SPEC.md` UNDEFINED_RULES | Bafo |
| **OB-5** | OB integration: separate objects or embedded in S/D zone? | Strategy decision | P0 | OB-1 | `STRATEGY_RULES_GAP_REPORT.md` OB-5; `zone_detection.py` `ob_present: bool` | Bafo |
| **MT-1** | H4 trend / H1 refinement / M15 entry roles | Strategy decision | P0 | None | `STRATEGY_SPEC.md:3-7`; `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` MT-1..MT-4 | Bafo |
| **MT-2** | Alignment window: how many M15 candles per H4 candle? | Strategy decision | P0 | MT-1 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` SD-1 | Bafo |
| **MT-3** | HTF constraint: behavior when H4 trend ≠ M15 zone direction | Strategy decision | P0 | MT-1 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` SD-2 | Bafo |
| **MT-4** | Conflict resolution: H4≠H1≠M15 disagreement outcome | Strategy decision | P1 | MT-1, MT-3 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` SD-3 | Bafo |
| **MT-5** | Timeframe mappings loaded from configuration (not hardcoded) | Engineering decision | P1 | MT-1 | `STRATEGY_SPEC.md:1-2`; `backtest_config.py:33` | Engineering |
| **SL-1** | Stop-loss methodology (ATR multiple? zone boundary? fixed %) | Strategy decision | P0 | None | `PHASE_3A2_RISK_RULES_AUDIT.md` D1; `trade_plan.py:59` | Bafo |
| **SL-2** | Take-profit methodology (fixed R:R? distal boundary? ATR extension?) | Strategy decision | P0 | SL-1 | `PHASE_3A2_RISK_RULES_AUDIT.md` D2; `trade_plan.py:59` | Bafo |
| **SL-3** | Risk-to-reward ratio (1:1? 1.5:1? 2:1?) | Strategy decision | P0 | SL-1, SL-2 | `PHASE_3A2_RISK_RULES_AUDIT.md` D3 | Bafo |
| **SL-4** | Position sizing (fixed fractional? ATR-based? % daily loss limit?) | Strategy decision | P0 | SL-1, SL-3 | `PHASE_3A2_RISK_RULES_AUDIT.md` D4; `STRATEGY_SPEC.md` R7 | Bafo |
| **SL-5** | Day-stop trigger timing (immediate? end of session? after execution?) | Strategy decision | P1 | SL-4 | `PHASE_3A2_RISK_RULES_AUDIT.md` D5; `STRATEGY_SPEC.md` R6 | Bafo |
| **SL-6** | Cooldown duration (minutes? bars? time-based? configurable value?) | Strategy decision | P1 | SL-5 | `PHASE_3A2_RISK_RULES_AUDIT.md` D6; `STRATEGY_SPEC.md` R6 | Bafo |
| **SL-7** | News filter: which events? exclusion window? data source? | Strategy decision | P1 | None | `PHASE_3A2_RISK_RULES_AUDIT.md` D7; `STRATEGY_SPEC.md` R6 | Bafo |
| **SL-8** | MAE/MFE classification thresholds | Strategy decision | P2 | SL-1, SL-2, SL-3 | `PHASE_3A2_RISK_RULES_AUDIT.md` D8; `STRATEGY_SPEC.md` R8 | Bafo |
| **SL-9** | Zone validity threshold (min base candles, departure strength) | Strategy decision | P1 | None | `STRATEGY_SPEC.md` UNDEFINED_RULES; `STRATEGY_RULES_GAP_REPORT.md` D9 | Bafo |
| **FZ-1** | Freshness increment trigger (price return to proximal? distal? engulfment?) | Strategy decision | P1 | None | `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` DF1; `STRATEGY_SPEC.md` RF1 | Bafo |
| **FZ-2** | Zone invalidation trigger (distal breach? close beyond? time expiry?) | Strategy decision | P1 | FZ-1 | `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` DF2; `STRATEGY_SPEC.md` RF5 | Bafo |
| **FZ-3** | Reaction-from-previous-zone definition (proximity? time window?) | Strategy decision | P1 | None | `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` DF3; `STRATEGY_SPEC.md` RF4 | Bafo |
| **FZ-4** | Freshness effect direction: higher freshness = better or worse? | Research/validation | P2 | FZ-1 | `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` RQ1 | Research |
| **FZ-5** | Freshness timeframe: per-session or indefinite? | Strategy decision | P1 | FZ-1 | `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` RQ5 | Bafo |
| **FVG-1** | FVG-zone confluence scoring weight (vs zone quality) | Research/validation | P1 | FVG-2 | `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` RQ3; `entry_confirmation.py:320-350` | Research |
| **FVG-2** | FVG validity window: does filled FVG still count as confluence? | Strategy decision | P1 | None | `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` IG5 | Bafo |
| **FVG-3** | FVG priority vs S/D zone: override quality deficiency? | Strategy decision | P1 | OB-4 | `STRATEGY_SPEC.md` UNDEFINED_RULES; `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` | Bafo |
| **ZQ-1** | Zone quality weights (12 features — all currently 1.0 placeholder) | Research/validation | P1 | SL-1, SL-2, SL-3, SL-4 | `STRATEGY_RULES_GAP_REPORT.md` P1; `zone_quality.py:_default_weights()` | Research |
| **ZQ-2** | Composite score weights (trend 0.4, quality 0.4, confluence 0.2) | Research/validation | P1 | ZQ-1 | `STRATEGY_RULES_GAP_REPORT.md` P2; `entry_confirmation.py` | Research |
| **ZQ-3** | Trend alignment scores (with-trend=1.0, neutral=0.5, counter=0.3) | Research/validation | P2 | ZQ-2 | `STRATEGY_RULES_GAP_REPORT.md` P3 | Research |
| **ZQ-4** | FVG confluence overlap threshold (currently 50% of zone range) | Research/validation | P2 | FVG-1 | `STRATEGY_RULES_GAP_REPORT.md` P4; `entry_confirmation.py:335` | Research |
| **ZQ-5** | ATR period for normalization (14? instrument-specific?) | Strategy decision | P1 | SL-4 | `STRATEGY_SPEC.md` UNDEFINED_RULES; `STRATEGY_RULES_GAP_REPORT.md` P5 | Bafo |
| **ZQ-6** | Lookback window for % movement (20? 100?) | Strategy decision | P1 | SL-4 | `STRATEGY_SPEC.md` UNDEFINED_RULES; `STRATEGY_RULES_GAP_REPORT.md` P6 | Bafo |
| **ZQ-7** | Tier thresholds (A+≥80, A≥65, B≥50, C≥35, D<35) | Research/validation | P2 | ZQ-1, ZQ-2 | `zone_quality.py:178-184`; `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` RQ4 | Research |
| **ENG-1** | `min_composite_score` default (0.3) — keep or change? | Engineering decision | P2 | ZQ-2 | `entry_confirmation.py` `EntryConfirmationConfig` | Engineering |
| **ENG-2** | `min_quality_threshold` default (0.5) — keep or change? | Engineering decision | P2 | ZQ-1 | `entry_confirmation.py` `EntryConfirmationConfig` | Engineering |
| **ENG-3** | `require_with_trend` boolean (True) — allow counter-trend? | Engineering decision | P1 | MT-3 | `STRATEGY_RULES_GAP_REPORT.md` D12 | Engineering |
| **ENG-4** | MAX_DAILY_LOSS value justification (currently 1000.0) | Engineering decision | P1 | SL-4 | `PHASE_3A2_RISK_RULES_AUDIT.md` E1; `settings.py:12` | Engineering |
| **ENG-5** | MAX_POSITION_SIZE value justification (currently 100.0) | Engineering decision | P1 | SL-4 | `PHASE_3A2_RISK_RULES_AUDIT.md` E2; `settings.py:13` | Engineering |
| **ENG-6** | Per-trade limit: 5% of daily loss (hardcoded) | Engineering decision | P1 | SL-4 | `PHASE_3A2_RISK_RULES_AUDIT.md` E3; `risk_controls.py:97-140` | Engineering |
| **ENG-7** | Multi-TF config loader for timeframe mappings | Engineering decision | P1 | MT-5 | `STRATEGY_SPEC.md:1-2`; `backtest_config.py:33` | Engineering |
| **ENG-8** | Cross-timeframe data loader / timeline alignment | Engineering decision | P0 | MT-1, MT-2 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` MD-2 | Engineering |
| **ENG-9** | H4 trend propagator function | Engineering decision | P0 | ENG-8 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` MD-3 | Engineering |
| **ENG-10** | Zone cascade / linking logic across TFs | Engineering decision | P0 | ENG-8, ENG-9 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` MD-4 | Engineering |
| **ENG-11** | End-to-end orchestrator function | Engineering decision | P0 | ENG-8..ENG-10 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` MD-5 | Engineering |
| **ENG-12** | Integration tests for multi-TF workflow | Engineering decision | P1 | ENG-11 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` §8 | Engineering |
| **RQ-1** | Cross-TF latency: H4 signal lag vs H1 vs price | Research/validation | P2 | MT-1 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` RQ-1 | Research |
| **RQ-2** | Zone linking: should M15 zones nest in H4/H1 zones? | Research/validation | P1 | MT-1, FZ-3 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` RQ-2 | Research |
| **RQ-3** | Multi-TF confluence quality boost | Research/validation | P2 | ZQ-1, FVG-1 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` RQ-3 | Research |
| **RQ-4** | Validation method: test multi-TF signals without look-ahead | Research/validation | P1 | ENG-11 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` RQ-4 | Research |

---

## 2. Confirmed Strategy Rules (Do Not Redefine)

These are explicitly documented in `STRATEGY_SPEC.md` and must not be redefined or changed without explicit approval.

| Rule ID | Rule Description | Source |
|---------|------------------|--------|
| **CR-1** | Timeframe hierarchy: Day trading models — M15 HTF→M1, H1 HTF→M5, H4 HTF→M15; Initial model: H4→H1→M15 | `STRATEGY_SPEC.md:3-6` |
| **CR-2** | Timeframe mappings must be configurable, not hardcoded | `STRATEGY_SPEC.md:1-2` |
| **CR-3** | Market structure from swing highs/lows, higher highs/lows, lower highs/lows | `STRATEGY_SPEC.md:9-10` |
| **CR-4** | Zone required fields: id, symbol, timeframe, direction, pattern_type, proximal, distal, base_*, departure_*, freshness, previous_test_count, created_timestamp, invalidated_timestamp, status | `STRATEGY_SPEC.md:13-21` |
| **CR-5** | Freshness: track fresh (first test), second test, multiple tests; do NOT assume repeated tests auto-invalidate | `STRATEGY_SPEC.md:23-25` |
| **CR-6** | Detect reaction from previous zone; expose `reaction_from_previous_zone=true/false` | `STRATEGY_SPEC.md:26-27` |
| **CR-7** | ZoneQualityEngine separate module; no hardcoded profitability; all weights configurable | `STRATEGY_SPEC.md:29-41` |
| **CR-8** | Trade management: first trade wins → stop for day; first trade loses → one more setup after cooldown; no forced trades; avoid news; news filter separate module; no babysitting after entry | `STRATEGY_SPEC.md:43-51` |
| **CR-9** | Instruments: XAUUSD, GBPUSD, EURJPY initial; no same-volatility assumptions; use ATR/percentage/price-distance normalization per instrument | `STRATEGY_SPEC.md:53-56` |
| **CR-10** | Backtest audit trail: log every decision; record all fields listed (timestamp, symbol, timeframe, HTF trend, zone type, base count, departure, quality, freshness, tests, FVG, OB, entry, SL, TP, outcome, R, MAE, MFE) | `STRATEGY_SPEC.md:58-70` |
| **CR-11** | Architecture separation: distinct layers for Market Data, Market Structure, S/D Detection, Zone Quality, FVG/OB, Entry Confirmation, Risk Engine, Trade Management, Backtesting, Broker Execution | `STRATEGY_SPEC.md:72-83` |
| **CR-12** | Safety: LIVE TRADING DISABLED; no real MT5 orders, no TRADING_ENABLED=true, no bypass risk_controls.py | `STRATEGY_SPEC.md:85-90` |

---

## 3. Contradictions and Duplicates Across Reports

| Topic | Report A | Report B | Conflict/Duplicate | Resolution |
|-------|----------|----------|-------------------|------------|
| **OB-5 / OB integration** | `STRATEGY_RULES_GAP_REPORT.md` OB-5 | `ob_detection.py` UNDEFINED_RULES | Same question, different wording | Single item **OB-5** in master register |
| **SL/TP methodology** | `STRATEGY_RULES_GAP_REPORT.md` D1/D2/D3 | `PHASE_3A2_RISK_RULES_AUDIT.md` D1/D2/D3 | Duplicate across reports | Consolidated to **SL-1, SL-2, SL-3** |
| **Position sizing** | `STRATEGY_RULES_GAP_REPORT.md` D4 | `PHASE_3A2_RISK_RULES_AUDIT.md` D4 | Duplicate | Consolidated to **SL-4** |
| **Cooldown duration** | `STRATEGY_RULES_GAP_REPORT.md` D6 | `PHASE_3A2_RISK_RULES_AUDIT.md` D6 | Duplicate | Consolidated to **SL-6** |
| **News filter** | `STRATEGY_RULES_GAP_REPORT.md` D7 | `PHASE_3A2_RISK_RULES_AUDIT.md` D7 | Duplicate | Consolidated to **SL-7** |
| **Freshness tracking** | `STRATEGY_RULES_GAP_REPORT.md` R4 | `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` RF1..RF5 | Same capability, different granularity | Consolidated to **FZ-1, FZ-2, FZ-3, FZ-4, FZ-5** |
| **Zone invalidation** | `STRATEGY_RULES_GAP_REPORT.md` (implied) | `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` DF2 | Same gap | Consolidated to **FZ-2** |
| **FVG confluence scoring** | `STRATEGY_RULES_GAP_REPORT.md` (implied) | `PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` IG5, RQ3 | Same gap | Consolidated to **FVG-1** |
| **Multi-TF hierarchy** | `STRATEGY_RULES_GAP_REPORT.md` R1 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` MT-1..MT-4 | Same capability | Consolidated to **MT-1, MT-2, MT-3, MT-4** |
| **Timeframe config loading** | `STRATEGY_RULES_GAP_REPORT.md` R1 | `PHASE_3A4_MULTITIMEFRAME_AUDIT.md` MD-2 | Same requirement | Consolidated to **MT-5, ENG-7** |

**No contradictory rules found** — all reports consistently describe the same gaps with different granularity.

---

## 4. Classification Summary

| Classification | Count | Items |
|----------------|-------|-------|
| **Strategy decisions (Bafo)** | 27 | OB-1..OB-5, MT-1..MT-4, SL-1..SL-9, FZ-1..FZ-3, FZ-5, FVG-2, FVG-3, ZQ-5, ZQ-6 |
| **Engineering decisions** | 12 | MT-5, ENG-1..ENG-12 |
| **Research/validation questions** | 10 | FZ-4, FVG-1, ZQ-1..ZQ-4, ZQ-7, RQ-1..RQ-4 |
| **Confirmed rules (do not redefine)** | 12 | CR-1..CR-12 |

**Total unresolved items**: 49 (27 strategy + 12 engineering + 10 research)

---

## 5. Resolution Ownership Summary

| Owner | Count | Items |
|-------|-------|-------|
| **Bafo / Strategy Owner** | 27 | All strategy decisions (OB, MT, SL, FZ, FVG, ZQ-5, ZQ-6) |
| **Engineering** | 12 | All engineering decisions (MT-5, ENG-1..ENG-12) |
| **Research/Validation** | 10 | All research questions (FZ-4, FVG-1, ZQ-1..ZQ-4, ZQ-7, RQ-1..RQ-4) |

---

**Report Location**: `D:\Projects\trading_bot\PHASE_3A5_MASTER_DECISION_REGISTER.md`