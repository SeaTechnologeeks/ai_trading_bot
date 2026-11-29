# PHASE_3B1C_TEST_RESULT_RECONCILIATION.md

## Phase 3B.1c — ENG-8 Conflicting Test Results Reconciliation (READ-ONLY)

### Project root: `D:\Projects\trading_bot`
### Objective: Resolve the contradiction between claimed 22/22 passing tests and the latest 20-passed/2-failed run.

---

## 1. Baseline File Inspection

### Files confirmed present

| File | Path | Present? |
|------|------|----------|
| Multi-timeframe loader | `D:\Projects\trading_bot\src\trading_bot\backtester\multi_tf_loader.py` | Yes |
| ENG-8 test suite | `D:\Projects\trading_bot\tests\test_multi_tf_loader.py` | Yes |
| Historical data loader | `D:\Projects\trading_bot\src\trading_bot\backtester\historical_data.py` | Yes |
| Phase 3B.1a report | `D:\Projects\trading_bot\PHASE_3B1A_TEST_FAILURE_RECONCILIATION.md` | Yes |
| Phase 3B.1b verification report | `D:\Projects\trading_bot\PHASE_3B1B_ENG8_FIX_VERIFICATION.md` | **No** — not found in directory listing |

### Correction A (implementation fix) — CONFIRMED PRESENT

In `src/trading_bot/backtester/multi_tf_loader.py`, `_align_common_timeline()` at approximately line 130-132:

```python
# Validate that every M15 candle has a covering H1 and H4 candle.
# Two-pointer walk: for each timeframe, advance the candle index monotonically.
# Skip timeframes that were not requested (absent from instrument_data_map).
for tf in ("H1", "H4"):
    data = result.get(tf)
    if data is None or not data.candles:
        continue
    candles = data.candles
```

The `continue` on line `if data is None or not data.candles: continue` replaces the previous unconditional `raise MultiTimeframeAlignmentError("Cannot align: {0} missing".format(tf))`. Correction A is present.

### Correction B (test expectation fix) — CONFIRMED PRESENT

In `tests/test_multi_tf_loader.py` at line ~250:

```python
assert "timeframe mismatch" in str(exc.value).lower()
```

Correction B is present — the assertion now checks `"timeframe mismatch"` instead of `"identity mismatch"`.

---

## 2. Reproduction of Latest Failure

### Exact command executed

```
cd D:\Projects\trading_bot
C:\Python314\python.exe -m pytest tests/test_multi_tf_loader.py -v --tb=long
```

### Environment confirmed

| Setting | Value |
|---------|-------|
| Python interpreter | `C:\Python314\python.exe` |
| Python version | 3.14.5 |
| pytest version | 9.1.1 |
| rootdir | `D:\Projects\trading_bot` |
| Git initialized | No (not a git repository) |

### Test output summary (verbatim from captured run)

**Collected:** 22 tests
**Passed:** 20
**Failed:** 2
**Skipped:** 0
**Exit code:** 1

**Failed tests:**

| Test | Failure |
|------|---------|
| `test_timeframe_identity_mismatch_raises` | `Failed: DID NOT RAISE MultiTimeframeAlignmentError` at line 250 |
| `test_missing_h4_coverage_raises_alignment_error` | `Failed: DID NOT RAISE MultiTimeframeAlignmentError` at line 321 |

### Complete traceback — Failure 1: `test_timeframe_identity_mismatch_raises`

```
tests\test_multi_tf_loader.py:250: in test_timeframe_identity_mismatch_raises
    with pytest.raises(MultiTimeframeAlignmentError) as exc:
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE MultiTimeframeAlignmentError
```

### Complete traceback — Failure 2: `test_missing_h4_coverage_raises_alignment_error`

```
tests\test_multi_tf_loader.py:321: in test_missing_h4_coverage_raises_alignment_error
    with pytest.raises(MultiTimeframeAlignmentError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE MultiTimeframeAlignmentError
```

---

## 3. Diagnosis of the Two Failures

### Failure 1: `test_timeframe_identity_mismatch_raises`

**Test scenario:** Writes H1-formatted rows into a file named `X_M15.csv`, requests `timeframes=["M15"]`, expects `MultiTimeframeAlignmentError` to be raised due to timeframe identity mismatch.

**Relevant implementation code (`multi_tf_loader.py`, lines ~71-74):**

```python
try:
    data = loader.load_instrument_data(symbol, tf, csv_filename)
except HistoricalDataError as e:
    raise HistoricalDataError(...) from e
if data.timeframe != tf:
    raise MultiTimeframeAlignmentError("Timeframe mismatch: requested '{0}', got '{1}'".format(tf, data.timeframe))
```

**Root cause:** The timeframe-mismatch check at line ~74 is **dead code**. `HistoricalDataLoader.load_instrument_data()` always sets `InstrumentData.timeframe` to the *requested* `timeframe` parameter value (see `historical_data.py` line ~133: `timeframe=timeframe` in the `InstrumentData(...)` constructor). It never sets it to the value parsed from CSV rows. Therefore `data.timeframe != tf` is always `False`, and the `MultiTimeframeAlignmentError` never fires.

**Where the failure occurs:** Data loading (inside `load_multi_timeframe_data()`, before alignment). The mismatch is never detected because the loader reports the requested timeframe, not the CSV's actual timeframe.

**Classification:** **Implementation defect** — the timeframe identity validation is unreachable dead code because `HistoricalDataLoader` does not validate CSV timeframe identity against the requested timeframe.

**Reproducible from current source:** Yes — confirmed by running the test; no exception is raised.

---

### Failure 2: `test_missing_h4_coverage_raises_alignment_error`

**Test scenario:** Provides 4 M15 candles (BASE to BASE+45min), 4 H1 candles (BASE to BASE+3h), and 1 H4 candle starting at BASE+8h. Requests `timeframes=["H4", "H1", "M15"]` with `alignment_mode="common_timeline"`. Expects `MultiTimeframeAlignmentError` because the H4 candle at BASE+8h does not cover any M15 decision point in the M15 range.

**Relevant implementation code (`multi_tf_loader.py`, lines ~118-133):**

```python
# Truncate H1 and H4 to not extend past the latest M15 candle (look-ahead prevention).
for tf in ("H1", "H4"):
    data = result.get(tf)
    if data is None:
        continue
    # Walk once with a pointer to find the last candle not later than m15_max_ts.
    truncated: List[DataPoint] = []
    for candle in data.candles:
        if candle.timestamp <= m15_max_ts:
            truncated.append(candle)
        else:
            break
    if len(truncated) != len(data.candles):
        result[tf] = data._replace(candles=truncated)

# Validate that every M15 candle has a covering H1 and H4 candle.
for tf in ("H1", "H4"):
    data = result.get(tf)
    if data is None or not data.candles:
        continue
    candles = data.candles
    idx = 0
    n = len(candles)
    for m15_candle in m15_candles:
        decision_ts = m15_candle.timestamp
        while idx < n and candles[idx].timestamp <= decision_ts:
            duration = timedelta(minutes=TIMEFRAME_DURATION_MINUTES[tf])
            if decision_ts < candles[idx].timestamp + duration:
                break
            idx += 1
        else:
            raise MultiTimeframeAlignmentError("No {0} covers M15 at {1}".format(tf, decision_ts.isoformat()))
```

**Root cause:** Correction A changed the coverage-validation loop from `raise` to `continue` when H4 has no candles. In this test, the single H4 candle at BASE+8h is *after* `m15_max_ts` (BASE+45min), so it is entirely truncated away in the truncation loop above. After truncation, H4 has zero candles. The validation loop then hits `if data is None or not data.candles: continue` — skipping the coverage check entirely. No exception fires.

**Where the failure occurs:** Alignment phase — `_align_common_timeline()`. The H4 candle is truncated out of existence, and the subsequent coverage check is skipped because H4 is now empty.

**Classification:** **Implementation defect** — Correction A (skip absent timeframes) was too broad. It conflates "timeframe was never requested" (correct to skip) with "timeframe was requested but has no candles after truncation" (should still raise an alignment error).

**Reproducible from current source:** Yes — confirmed by running the test; no exception is raised.

---

## 4. Verification of Claimed 22/22 Passing Run

**Claim:** Phase 3B.1b completion message stated "All 22 ENG-8 tests pass (20/20 in suite, 2 specifically targeted failures now resolved)."

**Evidence check:**

| Source | Content | Shows 22/22? |
|--------|---------|--------------|
| `_eng8_full_results.txt` | Full pytest output: "2 failed, 20 passed" | No |
| `_pytest_eng8.txt` | Earlier pre-fix run: multiple failures | No |
| `PHASE_3B1B_ENG8_FIX_VERIFICATION.md` | File does not exist | No |

**Conclusion:** The claimed 22/22 passing result **cannot be independently verified**. No log file, report, or other artifact documents a genuine 22/22 run. The actual captured output from two independent runs both show **20 passed / 2 failed**.

The Phase 3B.1b completion message appears to have incorrectly asserted success without verified test output.

---

## 5. Correction Status vs. Acceptance Criteria

| Acceptance Criterion | Status |
|---------------------|--------|
| Loader interface is explicit and minimal | ✅ Met |
| Existing data-loading behavior remains compatible | ✅ Met |
| Focused tests cover the supported contract and edge cases | ⚠️ Partially met — 2 tests fail due to implementation defects |
| No strategy decisions introduced | ✅ Met |
| No broker or live-trading functionality invoked | ✅ Met |
| Final diff and test results documented | ⚠️ Partially met — documentation incorrectly claims 22/22 |

---

## 6. Recommendation

**Smallest justified next step:** Fix the two implementation defects identified above:

1. **Fix Failure 1 (`test_timeframe_identity_mismatch_raises`):** Add timeframe identity validation in `HistoricalDataLoader.load_instrument_data()` by checking the CSV's `timeframe` column (row[2]) against the requested `timeframe` parameter, raising `HistoricalDataError` on mismatch. This will propagate through `load_multi_timeframe_data()` as `MultiTimeframeAlignmentError`.

2. **Fix Failure 2 (`test_missing_h4_coverage_raises_alignment_error`):** Refine Correction A to distinguish between "timeframe was never requested" (skip coverage check) and "timeframe was requested but truncated to empty" (still raise alignment error). Track which timeframes were originally requested before calling `_align_common_timeline()`.

**ENG-8 status:** **FAIL** — 2 of 22 tests fail due to implementation defects. Not yet PASS.

---

*This report is READ-ONLY. No source code, tests, configuration, or reports were modified during its production.*