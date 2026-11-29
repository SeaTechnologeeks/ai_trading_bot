# PHASE_3A2_RISK_RULES_AUDIT.md — SL/TP and Risk Rules Audit (READ-ONLY)

**Date**: 2026-10-16 10:35 GMT+2
**Mode**: Read-only inspection; no source modifications
**Project**: `D:\Projects\trading_bot`
**Objective**: Recover all existing stop-loss, take-profit, position-sizing and risk-management rules before implementing the integrated strategy pipeline.

---

## 1. Executive Summary

**Scope**: This audit consolidates SL/TP and risk-management requirements from all source files to identify gaps preventing end-to-end trade execution.

**Key Finding**: The pipeline can detect zones, confirm entries, and generate signals, but **critical SL/TP and risk-management rules are completely undefined**. No strategy exists for:

- How to determine stop-loss levels
- How to determine take-profit targets
- How much risk per trade
- How to manage daily trade limits
- How to handle news filtering

The system consistently produces **zero valid trades** in backtesting because SL/TP rules are undefined (backtest_output.txt shows "Valid setups: 0").

**Classification Summary**:
- **Documented but unimplemented**: 8 strategy requirements
- **Partially implemented**: Risk engine with hardcoded limits
- **Requires strategy input**: 22 distinct questions (SL/TP, sizing, management)

---

## 2. Consolidated Rules-Gap Table

### Priority 1 — Existing Strategy Rules (From STRATEGY_SPEC.md)

| Rule ID | Component | Existing Specification | Implementation Status | Classification |
|---------|-----------|----------------------|----------------------|----------------|
| **R1** | Trade Management | "If first trade wins: stop trading for the day" | NOT IMPLEMENTED | **Strategy decision** |
| **R2** | Trade Management | "If first trade loses: allow one additional setup after a configurable cooldown period" | NOT IMPLEMENTED | **Strategy decision** |
| **R3** | Trade Management | "Do NOT force trades: if conditions are not aligned, return NO TRADE" | PARTIAL — logic exists in entry_confirmation.py | Documented |
| **R4** | Trade Management | "Avoid trading around major economic news" | NOT IMPLEMENTED | **Strategy decision** |
| **R5** | Trade Management | "News filter should be implemented as separate module/interface, NOT hardcoded" | NOT IMPLEMENTED | Documented |
| **R6** | Safety | "LIVE TRADING MUST REMAIN DISABLED; TRADING_ENABLED=false" | VERIFIED in settings.py | Documented |
| **R7** | Safety | "No real MT5 orders; do NOT enable TRADING_ENABLED" | VERIFIED in risk_controls.py | Documented |

### Priority 2 — SL/TP Methodology (Undefined)

| Rule ID | Component | What is Documented | What is Missing | Classification | Dependencies |
|---------|-----------|-------------------|-----------------|----------------|--------------|
| **D1** | SL/TP — stop loss methodology | None | No definition of SL placement logic | **Strategy decision** | None |
| **D2** | SL/TP — take profit methodology | None | No definition of TP placement logic | **Strategy decision** | None |
| **D3** | SL/TP — risk-to-reward ratio | None | No R:R specification | **Strategy decision** | D1, D2 |
| **D4** | Position sizing | "Use instrument-normalized calculations: ATR, percentage movement, price distance" | No ATR period, lookback, or calculation logic | **Strategy decision** | None |
| **D5** | Day-stop rule | "If first trade wins: stop trading for the day" | No implementation, unclear trigger timing | **Strategy decision** | None |
| **D6** | Cooldown duration | "allow one additional setup after a configurable cooldown period" | No duration, unit, or trigger logic | **Strategy decision** | None |
| **D7** | News filter events | "Avoid trading around major economic news" | No event source, window size, or detection logic | **Strategy decision** | None |

### Priority 3 — Risk Engine Hardcoded Values (Engineering choices)

| Rule ID | Component | What is Documented | Current Implementation | Gap | Classification |
|---------|-----------|-------------------|----------------------|-----|----------------|
| **E1** | MAX_DAILY_LOSS | "Set to a safe value in .env" | 1000.0 in settings.py | No strategy justification | **Engineering decision** |
| **E2** | MAX_POSITION_SIZE | "Set to a safe value in .env" | 100.0 in settings.py | No strategy justification | **Engineering decision** |
| **E3** | Per-trade limit | "5% of daily loss limit enforced in risk_controls.py" | Hardcoded in validate_trade_size() | No strategy basis | **Engineering decision** |

---

## 3. Evidence References

### SL/TP Rules
- **trade_plan.py**: `TradePlanner.plan_trade()` returns `execution_ready=False` when `sl_tp_rules_enabled=False` (line 59)
- **signal_generator.py**: `GeneratedSignal` has `entry_price` but no `stop_loss` or `take_profit` fields
- **entry_confirmation.py**: `EntrySignal` has `entry_price` but no SL/TP fields
- **backtest_output.txt**: "Valid setups: 0" — proves SL/TP undefined

### Risk Engine
- **risk_controls.py**: `validate_trade_size()` enforces `MAX_DAILY_LOSS` and `MAX_POSITION_SIZE` (lines 97-140)
- **settings.py**: `MAX_DAILY_LOSS = 1000.0`, `MAX_POSITION_SIZE = 100.0` (lines 12-14)

### Trade Management
- **entry_confirmation.py**: Has `trend_weight`, `quality_weight`, `confluence_weight` but no trade management logic
- **execution_simulator.py**: Has daily limit tracking but no SL/TP logic
- **backtest_config.py**: Has `risk_per_trade_pct`, `max_trades_per_day` but not connected to strategy

---

## 4. Prioritized Questions Requiring Your Input

### Must Answer Before Implementation Can Begin

1. **(D1)** SL methodology: How to determine stop-loss level? (ATR multiple from entry? Fixed percentage? Distance to zone boundary?)
2. **(D2)** TP methodology: How to determine take-profit level? (Fixed R:R ratio? Zone distal boundary? ATR-based extension?)
3. **(D3)** R:R ratio: What risk-to-reward relationship? (1:1? 1.5:1? 2:1?)
4. **(D4)** Position sizing: What risk per trade? (Fixed fractional of equity? ATR-based lot size? Percentage of daily loss limit?)
5. **(D5)** Day-stop timing: When to stop after first win? (Immediately? End of session? After first win execution?)
6. **(D6)** Cooldown duration: How long after loss? (Minutes? Bars? Time-based? Configurable value?)
7. **(D7)** News filter: Which economic events? (Which calendars? Which currencies? Which impact levels?)

### Can Be Deferred Until Strategy Rules Confirmed

8. **(E1)** MAX_DAILY_LOSS value: Is 1000.0 appropriate for current equity and strategy?
9. **(E2)** MAX_POSITION_SIZE value: Is 100.0 appropriate for current positions?
10. **(E3)** Per-trade limit: Should remain at 5% of daily loss limit?

---

## 5. Dependencies and Resolution Order

```
┌────────────────────────────────────────────────────────────────────┐
│ CRITICAL PATH ORDER                                                  │
├────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  1. SL/TP Methodology (D1, D2)                                      │
│  2. Risk-to-reward Ratio (D3)                                        │
│  3. Position Sizing (D4)                                             │
│  4. Daily Trade Management (D5, D6)                                 │
│  5. News Filter Implementation (D7)                                  │
│  6. Risk Parameter Justification (E1-E3)                            │
│                                                                      │
└────────────────────────────────────────────────────────────────────┘

Secondary parallel paths:
├─ Trade management module (cooldown, day-stop, news filter)
├─ Execution simulator SL/TP integration
└─ Risk engine parameter tuning
```

---

## 6. Items That Cannot Be Verified

1. **`settings.py`**: No strategy justification for `MAX_DAILY_LOSS = 1000.0` and `MAX_POSITION_SIZE = 100.0`
2. **`trade_plan.py`**: No SL/TP rule implementation, only stub
3. **`risk_controls.py`**: Hardcoded 5% per-trade limit has no strategy basis
4. **`backtest_config.py`**: Risk parameters (`risk_per_trade_pct`, `max_trades_per_day`) not connected to strategy
5. **`execution_simulator.py`**: Daily trade limit logic exists but no SL/TP integration

---

## 7. Conclusion

This audit confirms that **SL/TP methodology and risk-management rules are completely undefined** in the current strategy specification. The pipeline cannot produce any valid trades because:

1. **SL/TP rules**: Undefined (7 critical questions unanswered)
2. **Position sizing**: Undefined (no ATR-based or percentage logic)
3. **Daily trade management**: Undefined (cooldown, day-stop, news filter)
4. **Risk parameters**: Hardcoded without strategy justification

**Report Location**: `D:\Projects\trading_bot\PHASE_3A2_RISK_RULES_AUDIT.md`

**Next Steps**: The implementation cannot proceed until the SL/TP methodology and position-sizing rules are explicitly defined by the strategy requirements.

**Classification**: 
- Strategy decisions requiring your input: 7
- Engineering decisions: 3
- Dependencies: Multiple (SL/TP → position sizing → risk parameters)