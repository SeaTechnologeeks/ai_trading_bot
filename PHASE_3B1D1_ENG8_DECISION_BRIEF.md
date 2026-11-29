# PHASE_3B1D1_ENG8_DECISION_BRIEF.md

## Phase 3B.1d.1 — ENG-8 Decision Brief (READ-ONLY)

### Project root: `D:\Projects\trading_bot`
### Objective: Document the five unresolved decisions from the ENG-8 remediation design for Bafo approval. No code, test, configuration, or existing-report modifications.

---

## Context Summary

Two ENG-8 tests currently fail due to implementation defects:

| Failure | Test | Root Cause |
|---------|------|------------|
| F1 | `test_timeframe_identity_mismatch_raises` | Timeframe identity validation in `HistoricalDataLoader` is misplaced (inside header-detection branch) and never executes for CSVs with headers. Dead code in `load_multi_timeframe_data` (`data.timeframe != tf`) never triggers because loader always sets `timeframe` from the requested parameter. |
| F2 | `test_missing_h4_coverage_raises_alignment_error` | Correction A (`continue` when `data is None or not data.candles`) conflates "timeframe not requested" (correct to skip) with "timeframe requested but truncated to empty" (should raise). |

The remediation design (PHASE_3B1D_ENG8_REMEDIATION_DESIGN.md) identifies five contract ambiguities (A1–A5) that must be resolved before implementation.

---

## Decision A1: Should `HistoricalDataLoader` be modified?

### 1. Exact Question
Should the timeframe identity validation be added to `HistoricalDataLoader.load_instrument_data()` (where CSV parsing happens), or should validation remain only in `load_multi_timeframe_data()` (the caller)?

### 2. Current Implementation & Line References

**Current state — `HistoricalDataLoader.load_instrument_data()` (historical_data.py:78-89):**
```python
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
            raise HistoricalDataError(...)
```
→ Validation is **inside** `if not header_skipped:` branch → only fires when CSV has NO header row.

**Current state — `load_multi_timeframe_data()` (multi_tf_loader.py:71-74):**
```python
data = loader.load_instrument_data(symbol, tf, csv_filename)
...
if data.timeframe != tf:
    raise MultiTimeframeAlignmentError("Timeframe mismatch: requested '{0}', got '{1}'".format(tf, data.timeframe))
```
→ Dead code: `HistoricalDataLoader` **always** sets `InstrumentData.timeframe = timeframe` (the parameter) at line ~133.

### 3. Observable Consequences of Each Option

| Option | Consequences |
|--------|--------------|
| **Modify `HistoricalDataLoader`** (move validation after header detection) | • Validation fires for ALL CSVs (with or without headers)<br>• Single source of truth for CSV content validation<br>• `HistoricalDataError` propagates naturally; caller translates to `MultiTimeframeAlignmentError`<br>• No API change to `HistoricalDataLoader`; existing callers unaffected |
| **Keep `HistoricalDataLoader` unchanged; push validation to caller** | • Validation must inspect CSV directly (duplicate parsing) or trust filename convention<br>• `load_multi_timeframe_data` would need to re-open CSV or add a new loader method<br>• Violates layering: content validation belongs where parsing happens<br>• More fragile; duplicate logic across callers |

### 4. Smallest Safe Recommendation
**Modify `HistoricalDataLoader.load_instrument_data()`** — move the timeframe-column check to execute **after** `header_skipped = True` (whether header was skipped or first row was data). This is exactly where CSV content is already being parsed; validation belongs here.

**Change location:** `historical_data.py`, inside the row loop, after the `header_skipped` block.

### 5. Decision Type
**Engineering contract choice.** This is an implementation-layering decision within the data-loading contract. No strategy or product behavior changes.

---

## Decision A2: When should an empty-but-requested timeframe raise vs. return empty?

### 1. Exact Question
In `common_timeline` alignment mode, if a requested timeframe (H1 or H4) is present in the input but truncation removes all its candles (because they all fall beyond the latest M15 candle), should the function raise an alignment error or return an empty result for that timeframe?

### 2. Current Implementation & Line References

**Current state — `_align_common_timeline()` (multi_tf_loader.py:118-133):**
```python
# Truncation phase
for tf in ("H1", "H4"):
    data = result.get(tf)
    if data is None:
        continue
    truncated = [c for c in data.candles if c.timestamp <= m15_max_ts]
    if len(truncated) != len(data.candles):
        result[tf] = data._replace(candles=truncated)

# Coverage validation phase
for tf in ("H1", "H4"):
    data = result.get(tf)
    if data is None or not data.candles:          # ← Correction A: `continue` here
        continue
    # ... coverage check that raises on gap ...
```
→ After truncation, H4 can become empty. The `continue` skips coverage check entirely.

### 3. Observable Consequences of Each Option

| Option | Consequences |
|--------|--------------|
| **Raise when requested TF is empty after truncation** | • Aligns with Phase 3A.7 contract: "Alignment function raises descriptive error when any TF is missing at decision timestamp"<br>• Test `test_missing_h4_coverage_raises_alignment_error` passes<br>• Fail-fast: caller knows alignment is impossible |
| **Return empty (skip coverage check)** | • Test F2 continues to fail<br>• Silent degradation: higher-TF context vanishes without error<br>• Downstream consumers may assume valid data exists<br>• Violates the explicit acceptance criterion |

### 4. Smallest Safe Recommendation
**Raise `MultiTimeframeAlignmentError` when a requested timeframe has zero candles after truncation.** This requires passing the set of requested timeframes to `_align_common_timeline()` so it can distinguish "never requested" (skip) from "requested but empty" (raise).

### 5. Decision Type
**Engineering contract choice.** The Phase 3A.7 acceptance criterion explicitly requires raising on missing TF at decision timestamp. This is a contract compliance decision, not a product strategy choice.

---

## Decision A3: What exception type for timeframe mismatch?

### 1. Exact Question
When a CSV's timeframe column (row[2]) differs from the requested timeframe, should the loader raise `HistoricalDataError` (its native error), `MultiTimeframeAlignmentError` directly, or both (loader raises `HistoricalDataError`, caller translates)?

### 2. Current Implementation & Line References

**`HistoricalDataLoader` raises:** `HistoricalDataError` (line ~85 in the validation block).

**`load_multi_timeframe_data` catches:** `except HistoricalDataError as e` (line 69) and wraps it:
```python
raise HistoricalDataError("Failed to load {0} {1} from {2}: {3}".format(...)) from e
```

**Test expectation (`test_timeframe_identity_mismatch_raises`, line 250):**
```python
assert "timeframe mismatch" in str(exc.value).lower()
```
→ Expects `MultiTimeframeAlignmentError` with "timeframe mismatch" message.

### 3. Observable Consequences of Each Option

| Option | Consequences |
|--------|--------------|
| **Loader raises `HistoricalDataError`; caller translates to `MultiTimeframeAlignmentError`** | • Preserves layering: loader knows about CSV format; caller knows about multi-TF alignment<br>• Existing `except HistoricalDataError` block can be extended to detect "timeframe mismatch" substring and re-raise as `MultiTimeframeAlignmentError`<br>• Test passes without changing test code<br>• Minimal change |
| **Loader raises `MultiTimeframeAlignmentError` directly** | • Loader must import multi_tf_loader types (circular dependency risk)<br>• Loader gains knowledge of alignment concepts it shouldn't have<br>• Breaks encapsulation |
| **Both raise different types** | • Confusing; callers must catch two exception types for same logical failure |

### 4. Smallest Safe Recommendation
**Loader raises `HistoricalDataError` with "timeframe mismatch" in message → `load_multi_timeframe_data` catches `HistoricalDataError`, detects the substring, re-raises as `MultiTimeframeAlignmentError` preserving the message.** This matches the test expectation exactly and maintains clean layering.

### 5. Decision Type
**Engineering contract choice.** Exception hierarchy and translation is an internal architecture decision.

---

## Decision A4: Should validation check one row or all rows?

### 1. Exact Question
When validating the CSV timeframe column against the requested timeframe, should the loader check only the first data row, or every data row?

### 2. Current Implementation & Line References

**Current (misplaced) validation (historical_data.py:83-89):**
```python
if len(row) >= 3:
    csv_timeframe = str(row[2]).strip()
    if csv_timeframe != timeframe:
        raise HistoricalDataError(...)
```
→ Only executes for the first row (inside `if not header_skipped:`).

**Row processing loop continues with `errors.append(...); continue` for other row-level problems (line ~108):**
```python
except (ValueError, IndexError, TypeError) as e:
    errors.append(f"Row {row_num}: parse error: {e}")
    continue
```
→ Other row problems are collected, not raised immediately.

### 3. Observable Consequences of Each Option

| Option | Consequences |
|--------|--------------|
| **Validate first data row only** | • Sufficient for identity check (all rows in a valid CSV share the same timeframe)<br>• Consistent with existing pattern: parse errors accumulate, structural mismatches fail fast<br>• Fast: O(1) validation |
| **Validate every row** | • Catches malformed CSVs where timeframe column changes mid-file (extremely rare)<br>• Conflates identity validation with row-skipping logic<br>• Slower: O(n) for no practical benefit<br>• If one row mismatches, do we skip it or fail the whole file? Current pattern skips bad rows — but timeframe mismatch is a file-level contract violation, not a row-level parse error |

### 4. Smallest Safe Recommendation
**Validate first data row only.** This is consistent with the loader's existing pattern: structural contract violations (missing file, empty CSV, wrong timeframe column) fail fast; row-level parse errors accumulate and skip.

### 5. Decision Type
**Engineering contract choice.** Validation scope is an implementation detail of the loader contract.

---

## Decision A5: Should `highest_resolution` mode also validate timeframe identity?

### 1. Exact Question
The timeframe identity mismatch is a CSV content problem (file says H1, caller requests M15). Should this validation apply in both `common_timeline` and `highest_resolution` alignment modes, or only in `common_timeline`?

### 2. Current Implementation & Line References

**`load_multi_timeframe_data()` (multi_tf_loader.py:45-79):**
```python
for tf in resolved_timeframes:
    data = loader.load_instrument_data(symbol, tf, csv_filename)
    if data.timeframe != tf:           # dead code
        raise MultiTimeframeAlignmentError(...)
    
if alignment_mode == "common_timeline":
    instrument_data_map = _align_common_timeline(instrument_data_map)
```
→ Timeframe validation (if it worked) happens **before** alignment mode branching. Loader is called regardless of alignment mode.

### 3. Observable Consequences of Each Option

| Option | Consequences |
|--------|--------------|
| **Validate in both modes** | • Timeframe mismatch is a data integrity issue, independent of alignment strategy<br>• A CSV claiming H1 when M15 is requested is wrong for any consumer<br>• Single validation path; no mode-specific logic in loader<br>• Test `test_timeframe_identity_mismatch_raises` uses single-TF load (no alignment) — must pass |
| **Validate only in `common_timeline`** | • Inconsistent: same invalid CSV accepted in one mode, rejected in another<br>• Requires passing `alignment_mode` to loader or validating in caller after load<br>• Adds complexity for no benefit |

### 4. Smallest Safe Recommendation
**Validate in both modes.** The validation happens in `HistoricalDataLoader.load_instrument_data()`, which is called before alignment mode is considered. No mode-specific logic needed; the fix naturally applies everywhere.

### 5. Decision Type
**Engineering contract choice.** Validation scope across alignment modes is an internal consistency decision.

---

## Summary: Five Decisions for Bafo Approval

| # | Decision | Recommendation | Type |
|---|----------|----------------|------|
| **A1** | Should `HistoricalDataLoader` be modified to validate timeframe column? | **Yes** — move validation after header detection in `load_instrument_data()` | Engineering contract |
| **A2** | When should empty-but-requested TF raise? | **Raise in `common_timeline` when M15 present and requested TF has zero candles after truncation** | Engineering contract (Phase 3A.7 compliance) |
| **A3** | What exception type for timeframe mismatch? | **Loader: `HistoricalDataError`; Caller: translate to `MultiTimeframeAlignmentError` preserving message** | Engineering contract |
| **A4** | Validate one row or all rows? | **First data row only** (fail-fast on structural mismatch) | Engineering contract |
| **A5** | Validate in `highest_resolution` mode too? | **Yes** — validation is mode-agnostic data integrity check | Engineering contract |

---

## Notes

- All five decisions are **engineering contract choices**. None require product/strategy-owner approval because they concern internal implementation layering, error propagation, and compliance with the existing Phase 3A.7 acceptance criteria — not trading strategy behavior, risk parameters, or user-facing features.
- The smallest safe implementation for each is documented in PHASE_3B1D_ENG8_REMEDIATION_DESIGN.md, Section 3.
- No new requirements are invented. All recommendations trace directly to the two confirmed failures and the Phase 3A.7 contract.

---

*READ-ONLY: This brief documents decisions only. No source code, tests, configuration, or reports were modified.*