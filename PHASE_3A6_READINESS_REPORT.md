# PHASE_3A6_READINESS_REPORT.md — Implementation Readiness & Architecture Design (READ-ONLY)

**Date**: 2026-10-21 08:30 GMT+2  
**Mode**: READ-ONLY analysis; no source modifications  
**Project**: `D:\Projects\trading_bot`

---

## Step 1 — File Verification Inventory

| File | Path | Exists | Size (bytes) | Last Modified (GMT+2) | Status |
|------|------|--------|--------------|------------------------|--------|
| **PHASE_3A5_MASTER_DECISION_REGISTER.md** | `D:\Projects\trading_bot\PHASE_3A5_MASTER_DECISION_REGISTER.md` | ✅ Yes | 14,340 | 2026-10-21 00:44:20 | Verified |
| **PHASE_3A5_IMPLEMENTATION_ROADMAP.md** | `D:\Projects\trading_bot\PHASE_3A5_IMPLEMENTATION_ROADMAP.md` | ✅ Yes | 12,721 | 2026-10-21 00:48:50 | Verified |
| **PHASE_3A2_RISK_RULES_AUDIT.md** | `D:\Projects\trading_bot\PHASE_3A2_RISK_RULES_AUDIT.md` | ✅ Yes | 9,585 | 2026-10-16 10:36:27 | Verified |
| **PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md** | `D:\Projects\trading_bot\PHASE_3A3_ZONE_FRESHNESS_FVG_AUDIT.md` | ✅ Yes | 23,374 | 2026-10-16 13:32:33 | Verified |
| **PHASE_3A4_MULTITIMEFRAME_AUDIT.md** | `D:\Projects\trading_bot\PHASE_3A4_MULTITIMEFRAME_AUDIT.md` | ✅ Yes | 18,328 | 2026-10-21 00:00:22 | Verified |
| **STRATEGY_SPEC.md** | `D:\Projects\trading_bot\STRATEGY_SPEC.md` | ✅ Yes | 9,366 | 2026-08-31 19:03:21 | Verified |
| **STRATEGY_RULES_GAP_REPORT.md** | `D:\Projects\trading_bot\STRATEGY_RULES_GAP_REPORT.md` | ✅ Yes | 19,706 | 2026-10-15 16:56:50 | Verified |
| **STRATEGY_PIPELINE_AUDIT.md** | `D:\Projects\trading_bot\STRATEGY_PIPELINE_AUDIT.md` | ❌ **MISSING** | — | — | Report not found |

**⚠️ STRATEGY_PIPELINE_AUDIT.md is explicitly MISSING** despite being cited in multiple Phase 3A.2 references and the user's Phase 3A.4 inspection list. No evidence of its existence in the project directory.

---

## Step 2 — Cross-Check Reconciliation Findings

### 2.1 Missing Decision IDs in Master Register

| ID | Description | Source Report | Issue |
|----|-------------|---------------|-------|
| **MG-1** | Multi-timeframe config loader | 3A.5 Roadmap E-1 | **Missing ID** — `MT-5` in register; roadmap says "Multi-TF config loader" but ID overlaps MT-1..MT-4 semantics |
| **MG-2** | Zone freshness lifecycle (increment, invalidation, reaction) | 3A.3 RF1-RF5 | **Omitted** — Register has FZ-1..FZ-5 but excludes implementation gaps IG1-IG5 |
| **MG-3** | FVG-zone wiring | 3A.3 IG4 | **Omitted** — No ENG or RQ ID for linking FVG detection output to zone creation |
| **MG-4** | HTF trend alignment computation | STRATEGY_SPEC.md UNDEFINED_RULES | **Unmapped** — "What HTF constitutes the trend (D1? W1?)" not represented |

### 2.2 Inconsistent Classifications

| ID | 3A.3 Classification | Register Classification | Conflict |
|----|---------------------|-------------------------|----------|
| **FZ-5** | Research/validation question (RQ5) | Strategy decision (P1) | **Inconsistent** — 3A.3 lists as RQ5 research; register classifies as strategy decision |
| **ZQ-5** | Research/validation question | Strategy decision | **Inconsistent** — ATR period for normalization |
| **ZQ-6** | Research/validation question | Strategy decision | **Inconsistent** — Lookback window for % movement |
| **D12** (strategy_rules_gap_report) | Research/validation | Register ENG-3: Engineering decision | **Inconsistent** — `require_with_trend` boolean |

### 2.3 Contradictory Findings

| Conflict ID | Finding A | Finding B | Source |
|-------------|-----------|-----------|--------|
| **CF-1** | All reports consistently describe same gaps | **Contradiction** | Register §3 claims "No contradictory rules found" | **CF-1 is itself false** — classifications differ across reports for FZ-5, ZQ-5, ZQ-6 |
| **CF-2** | STRATEGY_PIPELINE_AUDIT.md referenced but missing | File missing | 3A.2 cites STRATEGY_PIPELINE_AUDIT.md extensively | **Verification failure** — file does not exist |

### 2.4 Omitted Dependencies in Roadmap

| Roadmap Item | Missing Dependencies |
|--------------|---------------------|
| E-2 (Cross-TF data loader) | Does not list MT-1, MT-2 (alignment window) as dependencies |
| E-3 (H4 trend propagator) | Does not list MT-1 as dependency |
| Roadmaps RQ list omits RQ-2, RQ-3, RQ-4 | These are present in register but not in Phase 3A.5 roadmap |
| Phase 3 "Trade Management Module (SR-1..SR-N)" | **ID prefix doesn't exist** — no SR IDs in master register |

### 2.5 Documented vs Verified Implementation Discrepancies

| Component | Documented In STRATEGY_SPEC.md | Verified Implementation | Status |
|-------------|-------------------------------|------------------------|--------|
| Multi-TF hierarchy execution | H4→H1→M15 workflow | Each TF processed independently | **Not implemented** (3A.4 MT-1..MT-4) |
| Zone cascade across TFs | Implied by "refinement" | Zones never linked across TFs | **Not implemented** (3A.4 MD-4) |
| HTF constraint logic | Required | HTF direction uses same-TF trend | **BUG** (3A.4 MT-3) |
| SL/TP methodology | Required for backtest | `TradePlan` returns `execution_ready=False`, no SL/TP values | **Undefined** (3A.2 D1/D2) |
| Zone freshness lifecycle | Track freshness, status transitions | Fields exist, no update logic | **Partially implemented** (3A.3 RF1-RF5) |

---

## Step 3 — Implementation Readiness Classification

### 3.1 Safe to Design Now (No Strategy Rules Required)

These can have architectural interfaces defined immediately.

| ID | Task | Category | Dependencies | Rationale | Acceptance Criteria |
|----|------|----------|--------------|-----------|---------------------|
| **ENG-7** | Multi-TF config loader design | **Safe to design** | None | Pure data structure for loading timeframe mappings; no business logic | Interface accepts JSON/env; returns immutable config; includes alignment mode |
| **ENG-8** | Cross-timeframe data loader interface | **Safe to design** | MT-1, MT-2 (pending decisions) | Can define interface using alignment window as parameterizable constant | Interface: `load_multi_timeframe(symbol, timeframes, alignment_mode) → aligned data` |
| **ENG-9** | H4 trend propagator interface | **Safe to design** | MT-1 | Interface can accept "trend determination mode" as configurable strategy decision | Interface signature includes `trend_mode` enum; no default logic |
| **ENG-10** | Zone cascade/linking interface | **Safe to design** | ENG-8, ENG-9 | Can define data flow without resolution criteria | Interface: `cascade_zones(h4_zones, h1_zones, m15_zones) → linked result` |
| **ENG-11** | End-to-end orchestrator interface | **Safe to design** | All ENG-X (MT side effects deferred) | Can design function signature with configurable step booleans | Orchestrator accepts `enable_htf_constraint`, `enable_zone_cascade` flags |
| **E-6** | Integration test framework | **Safe to design** | ENG-11 | Test structure independent of strategy values | Test contract: test input data → expected multi-TF output |

### 3.2 Potentially Safe to Implement (Isolated, Testable)

These can be implemented with explicit scope and regression tests.

| ID | Task | Category | Dependencies | Rationale | Acceptance Criteria |
|----|------|----------|--------------|-----------|---------------------|
| **TA-1** | Historical CSV parsing, UTC conversion | **Isolated** | None | Self-contained data loading | All CSV files parse; timestamps UTC; sorted oldest→newest |
| **TA-2** | Candle array validation (NaN, duplicates) | **Isolated** | None | Data integrity check | Rejects malformed rows; warns on duplicates |
| **TA-3** | Timeline alignment algorithm | **Partially isolated** | MT-2 (alignment window) | Can implement with configurable window | For each M15 candle at T, H4 has candle at ≤T, H1 at ≤T |
| **TA-4** | Candle completeness boundary check | **Partially isolated** | None | Algorithmic check | Function returns True if all TFs have candle at timestamp |

### 3.3 Blocked by Strategy Decisions

These require Bafo's explicit input.

| ID | Task | Blocking Decision |
|----|------|-------------------|
| **SL-1..SL-9** | SL/TP methodology, R:R, position sizing, daily stop, cooldown, news filter, MAE/MFE, validity threshold | Bafo must define exact formulas |
| **OB-1..OB-5** | Order Block formation, boundary, strength filter, priority, integration | Bafo must define candle pattern |
| **MT-2** | Alignment window (how many M15 candles per H4?) | Bafo must specify window size |
| **MT-3** | HTF constraint (what if H4≠M15 direction?) | Bafo must define rejection behavior |
| **MT-4** | Conflict resolution (H4≠H1≠M15 behavior) | Bafo must define priority |
| **FZ-1, FZ-2, FZ-3, FZ-5** | Freshness increment, invalidation trigger, reaction detection | Bafo must define what constitutes a "test" |
| **FVG-2, FVG-3** | FVG validity window, priority override | Bafo must define FVG lifecycle |
| **ZQ-5, ZQ-6** | ATR period, lookback window | Bafo must define normalization parameters |

### 3.4 Requires Research or Validation

| ID | Task | Required Evidence |
|----|------|-------------------|
| **ZQ-1** | Quality score weights | Backtest output with/without FVG, freshness effects |
| **ZQ-2, ZQ-3** | Composite score, trend alignment weights | Statistical analysis of feature importance |
| **ZQ-4, ZQ-7** | FVG overlap threshold, tier thresholds | Backtest validation across bins |
| **RQ-1** | Cross-TF latency analysis | High-resolution chart review |
| **RQ-2** | Zone nesting behavior | Historical pattern analysis |
| **RQ-3** | Multi-TF confluence boost | Experimental backtest with/without confluence |
| **RQ-4** | Look-ahead bias validation | Deterministic replay test |

---

## Step 4 — Safety Boundary Verification

| Control | Evidence Location | Status | Notes |
|---------|-------------------|--------|-------|
| `TRADING_ENABLED=false` | `settings.py:22`, `risk_controls.py:43-48` | ✅ Verified | `TRADING_MODE=DEMO` forces `TRADING_ENABLED=False`; `check_trading_enabled()` raises `DemoModeError` |
| `.env` file exists | Project root | ✅ Verified | Only `.env.example` exists; no `.env` with credentials |
| MT5 order paths blocked | `broker.py:124-140` (MT5Broker), `broker.py:171+` (PaperTradingBroker) | ✅ Verified | `check_trading_enabled()` called before any order; `MT5Broker` requires `TRADING_ENABLED` to bypass |
| Risk engine enforced | `risk_controls.py:43-140` | ✅ Verified | `validate_signal()` calls `check_trading_enabled()`, `validate_trade_size()` |
| No hard-coded positions | `backtest_config.py` | ✅ Verified | Position sizing uses config, not hardcoded |
| No SL/TP values in signal | `signal_generator.py:39-52` `GeneratedSignal` | ✅ Verified | No `stop_loss` or `take_profit` fields |

**Critical Safety Finding**: `settings.py` loads via `os.getenv()` only; no `python-dotenv` call found. The `.env` file is never loaded, so `TRADING_ENABLED` defaults to `"false"` which is parsed to `False`. This is safe by design but worth noting for clarity.

---

## Step 5 — Recommended Next Phase Actions

### Immediate (Can start without Bafo input)

1. Finalize PHASE_3A6_IMPLEMENTATION_ROADMAP.md with complete ID mappings (fix MG-1..MG-4 omissions)
2. Design cross-timeframe data loader interface (ENG-8)
3. Design orchestrator interface (ENG-11)
4. Implement candle data validation tests (TA-1, TA-2)

### Blocked (Require Bafo decisions)

1. All SL/TP and position sizing (SL-1..SL-9)
2. Order Block criteria (OB-1..OB-5)
3. Multi-timeframe alignment window (MT-2)
4. HTF constraint behavior (MT-3, MT-4)
5. Zone freshness lifecycle triggers (FZ-1, FZ-2, FZ-3)

### Resolution Path

```
Bafo Input Required → Multi-TF Implementation → Research Validation → Backtest Engine → Phase 2G
```

---

## Step 6 — Open Questions

1. **STRATEGY_PIPELINE_AUDIT.md missing**: Was this file deleted, renamed, or never created? Recommend asking Bafo.
2. **ID consistency**: Phase 3A.3 uses RF, DF, RQ, IG prefixes; Phase 3A.2 uses D, E prefixes; Phase 3A.4 uses MT, MD, SD, RQ prefixes. Recommend unified ID scheme for Phase 3A.5+.
3. **Freshness semantics**: Is higher freshness "more tested = stronger" or "more tested = consumed"? Conflict between CR-5 ("do NOT assume repeated tests invalidate") and typical interpretation.

---

**Status**: ✅ Phase 3A.6 readied report complete.  
**Next Deliverable**: `PHASE_3A6_PROPOSED_ARCHITECTURE.md`