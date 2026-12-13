# Program slicing of the rupee impact and severity features

Before slices describe tag v1.0 (commit 6efe244). After slices describe main after PS-21 and PS-22.

## Conventions

- A **backward slice** is the set of lines that can affect the criterion.
- A **forward slice** is the set of lines the criterion can affect.
- Data lines and control lines are included (for example the salary check that raises `ValueError`).
- Comments, docstrings and blank lines are excluded.
- Line numbers are per file.
- Slicing was done by hand and checked with Cursor.

## Mismatches against the current files

Checked against `backend/app/calculator.py`, `backend/app/severity.py`, `backend/app/settings.py` and `backend/app/routes/analysis.py` on this tree.

| Assumption | Live file |
|---|---|
| `settings.py` weights at 10 and 14 | Matches: `FIXED_TRANSPORT_VALUE = 0.30` (10), `FIXED_FOOD_VALUE = 0.20` (14) |
| `settings.py` limits at 24–26 | Matches: `0.02`, `0.05`, `0.10` |
| `SEVERITY_LABEL_*` in `settings.py` | Live lines **29–31** (`"Low"`, `"Medium"`, `"High"`) |
| `routes/analysis.py` line 90 stores the label | **Does not match.** Line 90 is blank. `calculate_rupee_impact(...)` is 91–98. `impact["severity"] = severity_label(...)` is **99–103**. |
| Calculator sum at line 42 | That is v1.0. Live sum is **line 78** (`TOTAL_IMPACT_KEY: transport_impact + food_impact + fuel_impact`) |
| Severity returns at 43, 45, 46 | That is v1.0. Live helper returns at **42** and **43**; the public function returns at **68** |

## BEFORE refactoring (tag v1.0 code)

### Slice 1, `calculator.py`, backward

Criterion: the sum at line 42.

Slice: `{7, 9, 12, 14, 15, 18, 29, 30, 31, 33, 34, 35, 36, 37, 42}` plus `settings.py` 10, 14.

Left out: 38–41, 43.

Meaning: the sum depends on four inputs and two weights read inside the function, so a learned weight cannot be passed in.

### Slice 2, `calculator.py`, forward

Criterion: `change_percent` at line 18.

Slice: `{14, 15, 18, 29, 33–43}`.

Left out: 30, 31.

Meaning: the percent reaches every impact and the sum, not the weights.

### Slice 3, `calculator.py`, forward

Criterion: `transport_weight` at line 30.

Slice: `{14, 15, 30, 33, 34, 35, 38, 39, 42, 43}`.

Left out: 31, 36, 37, 40, 41.

Meaning: changing the transport weight can change only the transport amount and the sum.

### Slice 4, `severity.py`, backward

Criterion: the returned label (lines 43, 45, 46).

Slice: `{16, 18–22, 25, 31, 32, 33, 35, 36, 37, 38, 42, 43, 44, 45, 46}` plus `settings.py` 24–26.

Finding: line 38 (`high_limit`) and its part of line 42 are in the slice but have **no effect** (`0.10 > 0.05`, and both comparisons return High).

### Slice 5, `severity.py`, forward

Criterion: the returned label.

Slice: `{43, 45, 46}` plus `routes/analysis.py` line 90 (line numbers of the v1.0 code).

## AFTER refactoring (PS-21 and PS-22)

These line numbers match the live files.

### Slice 1A, `calculator.py`, backward

Criterion: the sum at line 78.

Slice: `{8, 10, 13, 16, 19, 27, 29, 30, 33, 35, 36, 37, 40–47, 65–73, 78}` plus `settings.py` 10, 14 (30 lines in `calculator.py`).

Left out: 21–24, 74–77, 79.

Meaning: the same four inputs still feed the sum, but the weights now enter at the function signature (lines 45–46), so PS-12 can pass learned values.

### Slice 2A, `calculator.py`, forward

Criterion: `change_percent` at line 44.

Slice: `{27, 29, 30, 33, 35, 37, 44, 65–79}`.

### Slice 3A, `calculator.py`, forward

Criterion: `transport_factor` at line 45.

Slice: `{27, 29, 30, 33, 36, 37, 45, 65, 66, 67, 74, 75, 78, 79}`.

### Slice 4A, `severity.py`, backward

Criterion: the returned label (line 68).

Slice: `{16, 18–25, 28, 35–43, 46, 55, 56, 57, 59, 60, 61, 63, 64, 65, 66, 68}` plus `settings.py` 24-26 (limits) and 29-31 (label constants).

Finding: lines 36 and 37 both map to High, so `high_limit` still has no effect with the default limits.

### Slice 5A, `severity.py`, forward

Criterion: the returned label.

Slice: `{42, 43, 68}` plus `routes/analysis.py` line 99 (assignment `impact["severity"]`, lines 99-103).

## Comparison

| Item | Before | After |
|---|---|---|
| Where calculator weights enter | `calculator.py` 30–31, read inside the body | `calculator.py` 45–46, function arguments |
| Calculator backward slice | 15 lines | 30 lines (small helpers) |
| Where severity limits enter | `severity.py` 36–38, read inside the body | `limits` parameter (line 46), default at line 60 |
| `high_limit` effect | in the slice, no effect | still no effect with the defaults |
| For PS-12 and PS-13 | weights and limits fixed inside functions | PS-12 passes learned factors, PS-13 can try a classifier first and keep the ordered table as the backup rule |

## Drawings

Handwritten scans:

![Calculator before](slicing/handwritten/calc_before.jpg)

![Calculator after](slicing/handwritten/calc_after.jpg)

![Severity before](slicing/handwritten/sev_before.jpg)

![Severity after](slicing/handwritten/sev_after.jpg)

`docs/slicing/diagrams/` exists and has no generated PNGs.
