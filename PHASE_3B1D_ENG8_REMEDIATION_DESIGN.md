# PHASE_3B1D_ENG8_REMEDIATION_DESIGN.md

## Phase 3B.1d — ENG-8 Remediation Design (READ-ONLY)

### Project root: `D:\Projects\trading_bot`
### Objective: Design the smallest correct remediation for the two confirmed ENG-8 failures. No code, test, configuration, or existing-report modifications.

---

## 1. Evidence and Exact Code Locations

### Primary evidence sources (verified by direct reading)

| Evidence | File | Location |
|----------|------|----------|
| Two failing tests (20 pass / 2 fail, exit code 1) | Captured test output (`_eng8_full_results.txt`, line ~23-24) | `tests/test_multi_tf_loader.py:250` and `tests/test_multi_tf_loader.py:321` |
| Correction A in effect (`continue` on absent) | `src/trading_bot/backtester/multi_tf_loader.py`, lines 128-133 | In `_align_common_timeline()` |
| Correction B in effect (`"timeframe mismatch"`) | `tests/test_multi_tf_loader.py`, line 250 | In `test_timeframe_identity_mismatch_raises` |
| Loader sets timeframe from parameter, not CSV | `src/trading_bot/backtester/historical_data.py`, line ~133 (post-fix) | `load_instrument_data()` body |
| CSV format: `timestamp,symbol,timeframe,open,high,low,close,volume` | Verified across all 15 files in `src/historical_data/` | Column index 2 = timeframe |
| Phase 3A.7 contract: alignment must raise when any TF missing at decision timestamp | `PHASE_3A7_SAFE_IMPLEMENTATION_PLAN.md`, Acceptance Criteria #2 | "Alignment function raises descriptive error when any TF is missing at decision timestamp" |

### Relevant code excerpts

#### `multi_tf_loader.py` — `_align_common_timeline()` (current, post-Correction A)

```python
# Line ~116-134
    # Truncate H1 and H4 to not extend past the latest M15 candle (look-ahead prevention).
    for tf in ("H1", "H4"):
        data = result.get(tf)
        if data is None:
            continue
        truncated: List[DataPoint] = []
        for candle in data.candles:
            if candle.timestamp <= m15_max_ts:
                truncated.append(candle)
            else:
                break  # candles are sorted; stop at first out-of-range
        if len(truncated) != len(data.candles):
            result[tf] = data._replace(candles=truncated)

    # Validate that every M15 candle has a covering H1 and H4 candle.
    # Two-pointer walk: for each timeframe, advance the candle index monotonically.
    # Skip timeframes that were not requested (absent from instrument_data_map).
    for tf in ("H1", "H4"):
        data = result.get(tf)
        if data is None or not data.candles:          # ← CORRECTION A: was `raise`, now `continue`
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
                raise MultiTimeframeAlignmentError(
                    "No {0} covers M15 at {1}".format(tf, decision_ts.isoformat()))
    return result
```

#### `multi_tf_loader.py` — `load_multi_timeframe_data()` (current)

```python
# Line ~45-79
def load_multi_timeframe_data(symbol, timeframes, csv_files, alignment_mode="common_timeline", data_dir="historical_data"):
    loader = HistoricalDataLoader(data_dir=data_dir)
    ...
    for tf in resolved_timeframes:
        if tf not in csv_files:
            raise MultiTimeframeAlignmentError("No CSV filename for timeframe '{0}'".format(tf))
        csv_filename = csv_files[tf]
        try:
            data = loader.load_instrument_data(symbol, tf, csv_filename)
        except HistoricalDataError as e:
            raise HistoricalDataError("Failed to load {0} {1} from {2}: {3}".format(...)) from e
        if data.timeframe != tf:                    # ← DEAD CODE: HistoricalDataLoader sets data.timeframe = tf always
            raise MultiTimeframeAlignmentError("Timeframe mismatch: requested '{0}', got '{1}'".format(tf, data.timeframe))
        instrument_data_map[tf] = data

    if alignment_mode == "common_timeline":
        instrument_data_map = _align_common_timeline(instrument_data_map)
    return MultiTimeframeInstrumentData(...)
```

#### `historical_data.py` — timeframe validation in `load_instrument_data()` (current, modified by prior attempt)

```python
# Line ~78-89 (the prior attempt to add CSV timeframe validation):
            if not header_skipped:
                if row and row[0].strip().lower() in ("timestamp", "time", "date"):
                    header_skipped = True
                    continue
                # If first row looks like data, try to process it
                header_skipped = True
                # Validate that the CSV timeframe column matches the requested timeframe
                if len(row) >= 3:
                    csv_timeframe = str(row[2]).strip()
                    if csv_timeframe != timeframe:
                        raise HistoricalDataError(
                            "Timeframe mismatch: CSV has timeframe '{0}', requested '{1}'".format(
                                csv_timeframe, timeframe))
```

**Critical observation:** The timeframe validation is placed **inside** the `if not header_skipped:` block — so it only fires when the first row is NOT a header. All test CSVs (written via `_write_csv`) begin with `timestamp,symbol,timeframe,open,high,low,close,volume`, so the header is skipped before the validation ever runs.

#### `historical_data.py` — InstrumentData construction (confirmed dead code)

```python
# Line ~133 (inferred; original code preserved):
    result = InstrumentData(
        symbol=symbol,
        timeframe=timeframe,    # ← SETS from the requested parameter, not from CSV row[2]
        candles=candles,
    )
```

#### Test assertions (current, post-Correction B)

```python
# tests/test_multi_tf_loader.py, lines 246-252
def test_timeframe_identity_mismatch_raises(tmp_path):
    _write_csv(tmp_path / "X_M15.csv", _h1_rows(5), timeframe="H1")
    with pytest.raises(MultiTimeframeAlignmentError) as exc:
        load_multi_timeframe_data(
            symbol="TEST",
            timeframes=["M15"],
            csv_files={"M15": "X_M15.csv"},
            data_dir=str(tmp_path),
        )
    assert "timeframe mismatch" in str(exc.value).lower()
```

```python
# tests/test_multi_tf_loader.py, lines 312-328
def test_missing_h4_coverage_raises_alignment_error(tmp_path):
    """A gap in H4 coverage at an M15 decision point raises an alignment error."""
    _write_csv(tmp_path / "GAP_M15.csv", _m15_rows(4))       # BASE to BASE+45min
    _write_csv(tmp_path / "GAP_H1.csv", _h1_rows(4))         # BASE to BASE+3h
    _write_csv(tmp_path / "GAP_H4.csv", _h4_rows(1, start=BASE + timedelta(hours=8)))  # BASE+8h (outside M15 range)
    with pytest.raises(MultiTimeframeAlignmentError):
        load_multi_timeframe_data(
            symbol="TEST",
            timeframes=["H4", "H1", "M15"],
            csv_files={"H4": "GAP_H4.csv", "H1": "GAP_H1.csv", "M15": "GAP_M15.csv"},
            alignment_mode="common_timeline",
            data_dir=str(tmp_path),
        )
```

---

## 2. Root Cause for Each Failure

### Failure 1: `test_timeframe_identity_mismatch_raises`

| Aspect | Detail |
|--------|--------|
| **Symptom** | `Failed: DID NOT RAISE MultiTimeframeAlignmentError` at line 250 |
| **Test scenario** | Writes H1-formatted rows into `X_M15.csv`; requests `timeframes=["M15"]`; expects rejection |
| **Where failure occurs** | Data loading — `load_multi_timeframe_data()` → `load_instrument_data()` |
| **Actual code path** | 1. CSV has header → `header_skipped=True`, `continue` (past validation block)<br>2. H1 rows parsed successfully as DataPoints (interval check not performed)<br>3. `InstrumentData(timeframe="M15", candles=[H1-spaced DataPoints])` returned<br>4. `data.timeframe == tf` ("M15" == "M15") → condition never triggers<br>5. No exception raised |
| **Root cause** | **Implementation defect (dead code + misplaced validation).** Two independent gaps: (a) The `if data.timeframe != tf` check in `load_multi_timeframe_data` (line ~74) is dead code because `HistoricalDataLoader` always sets `timeframe` to the requested parameter. (b) The timeframe validation added to `HistoricalDataLoader` was placed inside the header-handling branch, only executing when the CSV has NO header row — making it ineffective for all standard CSVs with headers. |
| **Does current source reproduce it?** | ✅ Yes — confirmed by reading code and test output |

### Failure 2: `test_missing_h4_coverage_raises_alignment_error`

| Aspect | Detail |
|--------|--------|
| **Symptom** | `Failed: DID NOT RAISE MultiTimeframeAlignmentError` at line 321 |
| **Test scenario** | H4 has 1 candle at BASE+8h (outside M15 range). Expects alignment error due to coverage gap |
| **Where failure occurs** | Alignment phase — `_align_common_timeline()` |
| **Actual code path** | 1. H4 candle at BASE+8h exceeds `m15_max_ts` (BASE+45min)<br>2. Truncation loop removes it → `result["H4"].candles = []` (empty)<br>3. Coverage loop: `if data is None or not data.candles: continue` → skips empty H4 entirely<br>4. No error raised |
| **Root cause** | **Implementation defect introduced by Correction A.** Correction A conflates two scenarios: (a) timeframe absent from `instrument_data_map` (never requested — correctly skipped), (b) timeframe present in map but emptied by truncation (correctly requested — should raise coverage violation). |
| **Does current source reproduce it?** | ✅ Yes — confirmed by reading code and test output |

---

## 3. Recommended Minimal Design

### Design principle

Fix only the specific defects that prevent the two tests from passing, preserving all existing working paths.

### Proposed change structure (conceptual only — no edits in this phase)

```
load_multi_timeframe_data()
  ├─ Record which timeframes were REQUESTED
  │    ├─ requested_tfs = set(timeframes param)   # e.g. {"H4","H1","M15"}
  │
  ├─ For each requested tf → load via HistoricalDataLoader
  │
  ├─ IF alignment_mode == "common_timeline":
  │    _align_common_timeline(instrument_data_map, requested_tfs)
  │
  └─ Within _align_common_timeline:
        TRUNCATE phase: truncate each present tf to m15_max_ts
        VALIDATE phase:
            for tf in present tfs:
                if empty after truncation AND was requested:  RAISE
                if present with candles AND coverage fails: RAISE
                if absent AND not requested:  skip
```

### Smallest justified implementation

#### Fix 1 (Failure 1): Timeframe identity validation in correct location

**Location:** `HistoricalDataLoader.load_instrument_data()`, inside the `try:` block after header detection.

**Change:** After `header_skipped` is set True (whether header was skipped or first row is data), validate the first data row's `row[2]` (timeframe column) against the requested `timeframe`:

```python
# In the row loop, after header detection block:
try:
    if len(row) < 8:
        errors.append(f"Row {row_num}: insufficient columns")
        continue

    # Validate timeframe identity from CSV column
    if not timeframe_validated:
        csv_tf = str(row[2]).strip()
        if csv_tf != timeframe:
            raise HistoricalDataError(
                "Timeframe mismatch: requested '{0}', got '{1}'".format(timeframe, csv_tf))
        timeframe_validated = True
    ...
```

**Effect:** The check fires after the header is skipped. No changes to existing tests that use matching (filename-consistent) CSVs.

**Scope:** Only affects the `HistoricalDataLoader` method itself — all existing `load_multi_timeframe_data` logic remains unchanged. `HistoricalDataError` propagates up and is caught by `load_multi_timeframe_data`'s existing `except HistoricalDataError as e` handler, then re-raised as `MultiTimeframeAlignmentError` with "Timeframe mismatch" (Correction B satisfied) — OR a new explicit translation step is added.

#### Fix 2 (Failure 2): Distinguish "requested-but-truncated-empty" from "not-present"

**Location:** `multi_tf_loader.py`, `_align_common_timeline()`.

**Change:** Pass the set of requested timeframes to the function; validate against that set instead of checking absence:

```python
def _align_common_timeline(instrument_data_map, requested_timeframes):
    ...
    # After truncation, for each tf that WAS REQUESTED:
    for tf in ("H1", "H4"):
        if tf not in requested_timeframes:
            continue   # Unrequested → skip
        data = result.get(tf)
        if data is None or not data.candles:
            raise MultiTimeframeAlignmentError("Cannot align: {0} missing after load".format(tf))
        # ... coverage validation continues ...
```

**Effect:** Unrequested timeframes are skipped; requested-but-empty raises.

**Scope:** Parameter addition only to internal function.

---

## 4. Contract Ambiguities Requiring a Decision

| # | Ambiguity | Options | Recommendation |
|---|-----------|---------|----------------|
| A1 | Should `HistoricalDataLoader` be modified? | Modify (adds validation where parsing happens) / Keep unchanged (push validation to multi_tf_loader) | **Modify** — this is where CSV content is parsed; validation is the responsibility of the layer that reads the data |
| A2 | When should an empty-but-requested timeframe raise vs. return empty? | Always raise in `common_timeline` mode / Only raise when M15 is present / Let caller decide | **Raise in `common_timeline` mode when M15 is present and a requested TF is absent after truncation** |
| A3 | What exception type for timeframe mismatch? | `HistoricalDataError` from loader / `MultiTimeframeAlignmentError` directly / Both | `HistoricalDataError` in loader → translated to `MultiTimeframeAlignmentError` in `multi_tf_loader` (preserves layering) |
| A4 | Should validation check one row or all rows? | Validate every row (strict) / Validate first data row only | **Validate first data row only** — sufficient for identity; per-row checks conflate with row-skipping (errors.append + continue) |
| A5 | Should `highest_resolution` mode also validate timeframe identity? | Yes (failures are independent of alignment) / No (only alignment mode uses timeline checks) | **Yes for identity** — timeframe mismatch is a content problem, not an alignment-mode problem |

---

## 5. Focused Tests and Regression Plan

### New focused tests (proposed, not implemented in this phase)

| # | Test | Purpose |
|---|------|---------|
| T1 | `test_single_timeframe_m15_unsorted_input` | M15-only load with reversed rows succeeds and returns sorted candles |
| T2 | `test_invalid_timestamps_skip_per_loader_contract` | One bad-timestamp row skipped; valid rows survive (3 of 4) in M15-only load |
| T3 | `test_requested_h4_truncated_to_empty_raises` | H4 provided but truncated away by common-timeline → raises |
| T4 | `test_genuinely_absent_requested_tf_raises` | H4 CSV yields no candles → raises during loading |
| T5 | `test_unrequested_tf_not_causing_error` | Loading H4+H1+M15 with extra "M30" CSV file not in request → no error |
| T6 | `test_csv_timeframe_identity_match_passes` | All CSVs with correct timeframe column → loads without error |
| T7 | `test_csv_timeframe_identity_mismatch_raises` | H1 CSV content requested as M15 → `MultiTimeframeAlignmentError` |
| T8 | `test_csv_timeframe_identity_mismatch_no_header_raises` | Same but CSV without header row → still detects |
| T9 | `test_full_h4_h1_m15_alignment_with_lookahead` | Real EURUSD data: all three TFs present, aligned, no future leakage |

### Minimum regression suite after implementation

1. **Full `tests/test_multi_tf_loader.py`** — all 22 tests must pass
2. **`tests/test_zone_detection.py`** (if it imports `HistoricalDataLoader`) — verify `load_instrument_data` changes don't break existing zone detection data loading
3. **`tests/test_imports.py`** — verify imports remain intact
4. **One-liner smoke**: `load_multi_timeframe_data("EURUSD", ["H4","H1","M15"], {csv map}, data_dir=str(Path("src/historical_data")))` returns valid data with all 3 TFs

### Test ordering suggestion (for diagnosing regressions)

```
C:\Python314\python.exe -m pytest tests/test_multi_tf_loader.py -v --tb=long
```

---

## 6. Explicit Implementation Prerequisites

| Prereq | Detail |
|--------|--------|
| **P1: Confirm `HistoricalDataLoader` modification is permitted** | Current task allows it only if "new evidence proves a separate defect." Failure 1 provides that evidence: the CSV timeframe column is never validated, and the existing check in `load_multi_timeframe_data` is dead code. |
| **P2: Determine exception translation strategy** | `HistoricalDataError` raised in loader must become `MultiTimeframeAlignmentError` in multi_tf_loader for the existing test expectation to pass. Decide implementation: explicit catch in `load_multi_timeframe_data`'s `except` block. |
| **P3: Define `requested_timeframes` contract** | `_align_common_timeline` needs to know which timeframes the caller *requested* (vs. which are *present*), to distinguish absent-requested from not-requested. This set must be passed in. |
| **P4: Validate against real CSVs** | Ensure all 15 files in `src/historical_data/` pass the new timeframe-column check. (Verified: all files have matching timeframe column values.) |
| **P5: Check downstream consumers of `HistoricalDataLoader`** | Ensure no other tests rely on loading mismatched-timeframe CSVs silently. Search for `load_instrument_data` and `load_csv_data` usages across `tests/`. |
| **P6: Preserve `highest_resolution` mode behavior** | The identity fix should apply in all modes; the alignment fix only in `common_timeline`. |

---

## 7. Safety Verification

- ✅ No strategy rules modified
- ✅ No OB, FVG, SL/TP, risk sizing, or trade-management logic touched
- ✅ No full backtests or performance benchmarks
- ✅ No MT5, broker, order, or live-trading activity
- ✅ No trading configuration changes
- ✅ No Phase 2G or ENG-11 work
- ✅ TRADING_ENABLED=false not affected
- ✅ READ-ONLY: no edits applied in this phase

---

## 8. Status Summary

| Phase | Status |
|-------|--------|
| Phase 3B.1b (apply 2 corrections) | ✅ Completed — both corrections applied |
| Phase 3B.1c (reconcile contradiction) | ✅ Completed — 2 failures confirmed, 22/22 claim disproved |
| Phase 3B.1d (remediation design) | ✅ Completed — design for 2 fixes documented, no implementation |

**ENG-8 Remediation Status:** **DESIGN COMPLETE** (awaiting implementation in Phase 3B.1e)

---
*This report is READ-ONLY. No source code, tests, configuration, or reports were modified during its production.*
