# PHASE_3A5_IMPLEMENTATION_ROADMAP.md — Phase 3A Implementation Roadmap

**Date**: 2026-10-21 00:55 GMT+2  
**Mode**: READ-ONLY analysis (no implementation)  
**Project**: `D:\Projects\trading_bot`  
**Source**: Consolidated from `PHASE_3A5_MASTER_DECISION_REGISTER.md`, all Phase 3A audit reports

---

## 1. Dependency Graph

The following graph shows what must be decided before implementation can begin:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ PHASE 3A.5 – IMPLEMENTATION DEPENDENCY GRAPH                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   STRATEGY DECISIONS (Bafo input required — BLOCKS implementation)       │
│   ─────────────────────────────────────────────────────────────────────    │
│                                                                             │
│   [OB-1-OB-5]  Order Block criteria (formation pattern, boundary, etc.)    │
│         │                                                                   │
│         └─────┬───────────────────────────────────────┐                     │
│               │                                       │                     │
│               ▼                                       ▼                     │
│   [MT-1..MT-4]  H4→H1→M15 hierarchy                      [SL-1..SL-9] SL/TP │
│         │                                                 rules            │
│         │                                                                   │
│         └────────────┬───────────────────────────────────┘                  │
│                      │                                                     │
│                      ▼                                                     │
│   [ENG-8..ENG-12]  Multi-TF orchestration (data loader, trend propagator, │
│                    zone cascade, orchestrator, tests)                      │
│         │                                                                   │
│         └────────────┬───────────────────────────────────┐                │
│                      │                                       │                │
│                      ▼                                       ▼                │
│   [RQ-1..RQ-4]   Research questions (cross-TF latency,   [SR-1..SR-N]        │
│                    zone linking, quality boost,           Trade Management   │
│                    validation method)                     Module             │
│                                                                             │
│   RESEARCH & VALIDATION (requires historical data, can proceed            │
│   in parallel after strategy decisions)                                    │
│   ───────────────────────────────────────────────────────────────────────  │
│                                                                             │
│   [FZ-4]   Freshness effect direction (evidence needed)                  │
│   [FVG-1]  FVG-zone confluence scoring weight                            │
│   [ZQ-1..ZQ-7] Zone quality weights, tier thresholds, ATR period, etc.   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Implementation Readiness Checklist

### Phase 1 — Strategy Specification (BLOCKED — requires Bafo input)

| # | Task | Status | Acceptance Criteria |
|---|------|--------|---------------------|
| S-1 | Define Order Block formation criteria (candle count, close-to-range relationship, bullish/bearish conditions) | ❌ BLOCKED | Bafo provides explicit definition |
| S-2 | Define OB boundary calculation (include breakout candle?) | ❌ BLOCKED | Bafo provides explicit definition |
| S-3 | Define OB strength filter (ATR/% departure threshold) | ❌ BLOCKED | Bafo provides explicit definition |
| S-4 | Define OB priority vs S/D/FVG (precedence rules) | ❌ BLOCKED | Bafo provides explicit definition |
| S-5 | Define H4 trend propagation behavior (when H4≠M15 direction) | ❌ BLOCKED | Bafo defines constraint behavior |
| S-6 | Define alignment window (M15 candles per H4 candle) | ❌ BLOCKED | Bafo provides window size |
| S-7 | Define SL methodology (ATR multiple? zone boundary? %?) | ❌ BLOCKED | Bafo provides SL definition |
| S-8 | Define TP methodology (fixed R:R? distal? ATR?) | ❌ BLOCKED | Bafo provides TP definition |
| S-9 | Define R:R ratio | ❌ BLOCKED | Bafo provides ratio value |
| S-10 | Define position sizing (fractional? ATR? % daily?) | ❌ BLOCKED | Bafo provides methodology |
| S-11 | Define cooldown duration (minutes? bars? value?) | ❌ BLOCKED | Bafo provides duration |
| S-12 | Define day-stop trigger timing | ❌ BLOCKED | Bafo provides timing logic |
| S-13 | Define news filter (which events, windows, source) | ❌ BLOCKED | Bafo defines news filter spec |
| S-14 | Define zone validity threshold (min base candles, departure strength) | ❌ BLOCKED | Bafo provides threshold |
| S-15 | Define conflict resolution (H4≠H1≠M15 disagreement) | ❌ BLOCKED | Bafo provides resolution logic |

### Phase 2 — Engineering (Can proceed after Phase 1, with configurable defaults)

| # | Task | Status | Acceptance Criteria |
|---|------|--------|---------------------|
| E-1 | Implement multi-TF config loader | ✅ SAFE TO DESIGN | Configurable JSON/env loading; Phase 3A.5 deliverable |
| E-2 | Implement cross-timeframe data loader | ✅ SAFE TO DESIGN | Timeline alignment function with testable interface |
| E-3 | Implement H4 trend propagator | ✅ SAFE TO DESIGN | Function mapping H4 trend to M15 decision context |
| E-4 | Implement zone cascade logic | ✅ SAFE TO DESIGN | Interface linking H4→H1→M15 zones |
| E-5 | Implement end-to-end orchestrator | ✅ SAFE TO DESIGN | Function chaining all layers with audit trail |
| E-6 | Add integration tests for multi-TF | ⏳ AFTER E-5 | Tests covering timeline alignment, look-ahead prevention |
| E-7 | Configure default weights/thresholds | ⏳ REQUIRES RESEARCH | Configurable via .env/JSON; defaults documented |

### Phase 3 — Integration (Requires Phase 1 decisions)

| # | Task | Status | Dependencies |
|---|------|--------|--------------|
| I-1 | Integrate OB detection into zone pipeline | ❌ BLOCKED | S-1..S-4, S-5 |
| I-2 | Integrate FVG confluence scoring | ❌ BLOCKED | FVG-1, ZQ-1 |
| I-3 | Implement zone freshness lifecycle | ⏳ RESEARCH | FZ-1..FZ-3, FZ-5 |
| I-4 | Implement trade management module | ❌ BLOCKED | S-7..S-13 |
| I-5 | Connect SL/TP to execution simulator | ❌ BLOCKED | S-7..S-9 |
| I-6 | Full end-to-end backtest pipeline | ❌ BLOCKED | E-5, I-1..I-5 |

---

## 3. Engineering Tasks Safe to Design Now (Strategy Decisions Pending)

These tasks can be designed and their interfaces defined **immediately** without needing strategy decisions:

### 3.1 Cross-Timeframe Data Loader (ENG-8)

**Interface Specification**:
```python
def load_multi_timeframe_data(
    symbol: str,
    timeframes: List[str],
    csv_files: Dict[str, str],
    alignment_mode: str = "common_timeline"  # "common_timeline" | "highest_resolution"
) -> MultiTimeframeInstrumentData:
    """
    Load candles for multiple timeframes and align them on a common timeline.
    
    Returns data where for each M15 candle at index i:
    - All H1 candles from 1:00 to 1:15 exist in the H1 array
    - All H4 candles from 00:00 to 00:45 exist in the H4 array
    
    Look-ahead prevention: Each M15 candle only sees candles at or before its timestamp.
    """
```

### 3.2 H4 Trend Propagator (ENG-9)

**Interface Specification**:
```python
def get_htf_trend_at_time(
    htf_candles: CandleArray,
    target_timestamp: pd.Timestamp,
    lookback_candles: int = 20,
    consolidation_threshold_pct: float = 0.5
) -> TrendDirection:
    """
    Compute H4 trend direction for the candle containing target_timestamp.
    
    Uses only candles with timestamp <= target_timestamp (no look-ahead).
    """
```

### 3.3 Zone Cascade Interface (ENG-10)

**Interface Specification**:
```python
def cascade_zones_across_timeframes(
    h4_zones: List[SupplyDemandZone],
    h1_zones: List[SupplyDemandZone],
    m15_zones: List[SupplyDemandZone],
    mt_config: MultiTimeframeConfig
) -> CascadedZoneResult:
    """
    Link zones across timeframes for quality scoring and entry filtering.
    
    Rules:
    - M15 zones must be contained within H1 zones (spatial nesting)
    - H1 zones must be contained within H4 zones
    - HTF trend computed from latest H4 zone at decision timestamp
    """
```

### 3.4 End-to-End Orchestrator (ENG-11)

**Interface Specification**:
```python
def run_multi_timeframe_backtest(
    config: BacktestConfig,
    instrument_data: MultiTimeframeInstrumentData
) -> BacktestSession:
    """
    Execute the full H4→H1→M15 strategy pipeline.
    
    For each M15 candle (skipping first N to allow HTF formation):
        1. Get H4 trend at M15 timestamp
        2. Get H1 market structure at M15 timestamp
        3. Detect M15 zones (H4 trend, H1 structure as context)
        4. Cascade zones across TFs
        5. Score zones (freshness, FVG, confluence)
        6. Confirm entries
        7. Generate signals
        8. Execute backtest simulation
        9. Log every decision
    """
```

---

## 4. Safety Controls (Must Be Verified Before Execution Work)

| Control | Verification Method | Required For |
|---------|---------------------|--------------|
| `TRADING_ENABLED=false` | Read `.env` / `settings.py` | ALL work |
| No MT5 order execution | Inspect `broker.py` → `mt5_client.place_order()` | Execution modules |
| Risk controls not bypassed | `risk_controls.py` always called | Risk/validating |
| No look-ahead bias in new code | Timeline alignment uses `<=` comparison | Multi-TF code |
| Reproducible results | Deterministic seed, read-only data | All backtest code |

---

## 5. Key Engineering Decisions Deferred to Phase 2G

| Decision | Current Value | Can Be Implemented As Configurable Placeholder |
|----------|---------------|--------------------------------------------------|
| `min_composite_score` | 0.3 | ✅ Yes — needs validation |
| `min_quality_threshold` | 0.5 | ✅ Yes — needs validation |
| `require_with_trend` | True | ✅ Yes — can remain True until counter-trend allowed |
| `MAX_DAILY_LOSS` | 1000.0 | ⚠️ Needs strategy input (equity-relative) |
| `MAX_POSITION_SIZE` | 100.0 | ⚠️ Needs strategy input (risk %) |
| Per-trade limit | 5% daily loss | ⚠️ Needs position sizing definition |

---

## 6. Research Questions Requiring Historical Data

| ID | Question | Data Required | Can Start Now |
|----|----------|---------------|---------------|
| **RQ-1** | Cross-TF latency | High-resolution multi-TF data | ✅ Yes |
| **FQ-1** | FVGZONE confluence weight | Trade outcomes with/without FVG | ❌ No signal output possible yet |
| **ZQ-1-QZ-7** | Quality weights, tier thresholds, ATR period, lookback | Zone performance by attributes | ❌ No valid signals possible yet |

---

## 7. Status Verification

- ✅ No source code modifications made
- ✅ No strategy rules inventoried or adopted
- ✅ No backtests run
- ✅ No MT5/broker connections
- ✅ `TRADING_ENABLED=false` preserved
- ✅ Phase 2G not commenced

---

**Report Location**: `D:\Projects\trading_bot\PHASE_3A5_IMPLEMENTATION_ROADMAP.md`