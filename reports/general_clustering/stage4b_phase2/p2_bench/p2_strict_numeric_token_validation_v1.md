# P2 Strict Numeric-Token Validation v1

## Summary

The source aggregation path previously used `pd.to_numeric(..., errors="coerce")` before summing component fields. A malformed nonempty value could become `NaN`; pandas group sums and the L11 accumulator then ignored it, producing a plausible but incomplete partial sum. Invalid item-code tokens could also become missing codes and disappear from all item groups.

This remediation adds a reusable strict numeric parser, routes the relevant ingestion fields and all numeric conversions in `src/schememmatch/aggregation.py` through it, and preserves nonempty source tokens until validation. Legitimate nulls and empty cells remain missing. Malformed, whitespace-only, non-finite, and boolean values fail with a field name and counts before an aggregation can consume the data. No project data was accessed to perform this work.

## Initial scope and inspected paths

Inspected:

- `src/schememmatch/io_utils.py`
- `src/schememmatch/aggregation.py`
- `scripts/execute_aggregations.py`
- `tests/test_aggregation_contracts.py` (not run: it reads actual processed project artifacts)
- Existing Stage 2 feature dictionary and lineage references for the relevant source-field meanings and missingness.

The relevant path is `execute_aggregations.phase_a_l2_to_parquet()` for L2 input, followed by L2 derivation and auxiliary aggregators. Aggregators consume source CSV columns with table-specific item codes and numeric values, group them by composite establishment key, and join the results into the master.

## Conversion-path inventory

In the table below, item-code fields are expected numeric item identifiers (integral after conversion). Value fields are survey numeric measurements, monetary amounts, counts, percentages, or indicator codes as described by their table. The parser retains pandas' accepted numeric syntax for valid tokens; no thousands-separator or other nonstandard token syntax was documented in the reviewed code/feature references. Blank CSV fields and existing nulls remain missing. No row values or source files were read.

| Aggregation / derived path | Source fields converted | Downstream effect before remediation | New behavior |
|---|---|---|---|
| `aggregate_l5()` | `b4c2` item code; `b4c3` operating-expense value | Bad item codes could be dropped from item groups; bad `b4c3` components could be omitted from `opex_total_rs` and item-level expense sums. | Both fields are strictly parsed before subtotal/component grouping. |
| `aggregate_l6()` | `b5c2` item code; `b5c4` receipts value | Bad item code rows could be omitted; bad values could be omitted from `receipts_component_sum_rs` or subtotal checks. | Strict validation occurs before component/subtotal separation and sums. |
| `aggregate_l7()` | `b6c2` item code; `b6c3` other-receipts value | Malformed item/value tokens could disappear from component and subtotal aggregates. | Both fields are strictly parsed before the L7 sums. |
| `aggregate_l8()` | `b7pt1b7pt2c2` item code; `b7pt1b7pt2c3` value | Malformed codes or values could be omitted from market GVA/output/consumption and non-market value aggregates. | Strict validation precedes item filtering and sums. |
| `aggregate_l9()` | `b8c2` item code; `b8c3`–`b8c9` employment values | Malformed item codes or worker counts could be omitted from item totals and employment fallback sums. | Every selected count/value column is strictly parsed before subtotal/fallback logic. |
| `aggregate_l10()` | `b9c2` item code; `b8c3` compensation value (the source code documents this column name as the L10 value field) | Malformed codes or values could disappear from compensation sums. | Both fields are strictly parsed before compensation totals. |
| `aggregate_l11()` | `b10c2` item code; `b10c3`–`b10c6` owned/hired values and flows | Malformed components were converted to `NaN`; `_add_dict()` skipped nulls and could accumulate only the remaining components, including for owned fixed assets. | Each chunk is strictly validated before any dictionary accumulation. No partial total can be emitted after a malformed token. |
| `aggregate_l12()` | `b11c2` item code; `b11c3`, `b11c4` values/codes as used by loans logic | Malformed item/value tokens could be ignored in loan balances, interest totals, or the item-1120 indicator. | Strict validation precedes item filtering, sums, and flag construction. |
| `aggregate_l15()` | selected `b13i*` yes/no source indicators | Malformed tokens could be coerced to missing and treated like unknown/unanswered. | Selected indicators are strictly numeric-parsed; documented numeric codes outside `{1,2}` retain their existing downstream missing/unknown behavior. |
| `derive_l2_features()` | `b2i204` ownership code, `b2i220` exporter code, `b2i215` ownership-start year | Malformed nonempty codes/years could become missing ownership/exporter/tenure values. | Strict parsing distinguishes malformed tokens from blank/missing source values before existing semantic mapping and validity checks. |

`execute_aggregations.py` itself had no `pd.to_numeric` calls. Its L2 chunk ingestion preserves raw nonempty tokens in only `b2i204`, `b2i220`, and `b2i215`; `phase_a_l2_to_parquet()` strictly validates and converts those three fields in each chunk before writing the interim parquet. Thus malformed tokens cannot be hidden by CSV NA inference, while validated columns retain numeric dtypes and the prior numeric/missing semantics for valid values. Other L2 columns retain pandas' existing default NA handling. Auxiliary-table readers preserve nonempty tokens only for their selected numeric/item-code columns; composite-key columns retain their existing pandas missing-value handling.

## Implementation details

### Reusable validation

`src/schememmatch/io_utils.py::strict_numeric_series()` now:

- Accepts valid integer/decimal/scientific numeric syntax using `pd.to_numeric` as the parser.
- Preserves actual nulls and exact empty strings as missing.
- Rejects malformed nonempty tokens, including whitespace-only text and nonempty `NaN` spellings.
- Rejects positive/negative infinity and other non-finite numeric results.
- Rejects Boolean scalars as numeric measurements.
- Raises `NumericTokenValidationError`, exposing `field_name`, `invalid_count`, and `non_finite_count`; messages do not echo source token contents.

The helper still uses `errors="coerce"` internally only as a classification step. It checks every coerced-to-null value against the original missing mask and raises for any nonmissing token, so coercion no longer silently erases malformed data.

### Ingestion token preservation

`iter_csv_chunks()` retains its existing default behavior for unrelated callers. Its strict mode can preserve all nonempty tokens for selected aggregation reads, while `preserve_nonempty_token_columns` uses column converters to retain exact raw strings only for designated L2 fields and leaves default NA handling unchanged for other columns.

In aggregation inputs, empty cells continue to be parsed as missing. A malformed token is validated before item filtering or any `sum(min_count=1)` / accumulator operation. Therefore, a bad component aborts the relevant aggregation instead of generating a partial numeric feature.

No alternative source-specific nonblank missing sentinel was documented in the reviewed project code or lineage references. If a later authorized source-format review establishes one, it must be added explicitly for the particular field before parsing; it must not be inferred by converting arbitrary text to missing.

## Compatibility review

- **Output schemas:** no aggregation output column names or joins changed.
- **Composite keys:** key columns remain string-preserved; strict numeric parsing applies only to selected numeric/code fields.
- **Missingness:** blank/null values remain missing; no zero fill or imputation was added.
- **Valid sums:** `pd.to_numeric` remains the valid-token parser, so accepted valid numeric values and group-sum semantics are unchanged. Synthetic tests verify an unchanged valid component sum and an all-missing group remaining missing.
- **CORE6:** numeric feature transforms and complete-case eligibility were not changed. A malformed source token now fails before it could affect a CORE6 feature sum.
- **P2-DV:** mixed schema, feature order, categorical normalization, Discovery vocabulary, sampling configuration, and estimator settings were not changed.

## Synthetic test coverage

Added `tests/test_strict_numeric_tokens.py` with fabricated Series and temporary CSV input only. It covers:

1. Valid integers, decimals, and exponent notation.
2. Blank, null, and NaN values remaining missing.
3. Malformed text and malformed numeric item codes with field/count diagnostics.
4. Whitespace-only tokens rejected.
5. `NaN` text treated as malformed, and infinities rejected as non-finite.
6. Boolean scalars rejected.
7. Mixed valid/malformed components raising before a partial sum can run.
8. Entirely missing groups retaining `NaN` under `sum(min_count=1)`.
9. Valid component sum unchanged.
10. Global strict CSV mode preserving nonempty NA-like text while empty cells remain missing.
11. Column-specific L2 token preservation while unrelated columns keep default NA behavior.

### Test execution

First attempt:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp ".tmp\m2b_numeric_basetemp" tests/test_strict_numeric_tokens.py
```

Result: **16 passed, 1 failed**. The failure was in the fabricated CSV test: a trailing blank line in a one-column CSV is skipped by pandas as an empty record, so the test incorrectly expected a third row. No implementation assertion failed. The fixture was corrected to represent an explicit empty field in a multi-column record; no test was removed or weakened.

Final run after the fixture correction, column-specific L2 token-preservation test, and strict L2 chunk conversion:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp ".tmp\m2b_numeric_basetemp_final" tests/test_strict_numeric_tokens.py
```

Result: **18 passed, 0 failed, 0 skipped; exit code 0**. The final verification rerun after the L2 conversion change also completed with **18 passed, 0 failed, 0 skipped; exit code 0**.

Compilation command:

```powershell
.\.venv_kprototypes\Scripts\python.exe -m py_compile src/schememmatch/io_utils.py src/schememmatch/aggregation.py scripts/execute_aggregations.py tests/test_strict_numeric_tokens.py
```

Result: exit code 0. `git diff --check` also passed. It emitted only existing Windows line-ending conversion warnings for modified files.

The project-data-backed `tests/test_aggregation_contracts.py` was not run because its fixtures open actual processed project Parquet artifacts. No raw dataset or project matrix was read during this task.

## Remaining coercive conversions and risks

- The one remaining `pd.to_numeric(..., errors="coerce")` in the inspected ingestion/aggregation implementation is inside `strict_numeric_series()`. There it is guarded by original-token missingness checks and finite-value checks; it is not a silent conversion path.
- `read_csv_safe()` retains its ordinary pandas NA policy. The reviewed L3 use does not numerically convert those fields in this aggregation path. Other callers outside this targeted path were not changed.
- Valid numeric format assumptions were derived from the existing parser behavior and source-field descriptions, not verified against raw input bytes. A later authorized data-quality review must check real source formatting, malformed-token counts (expected zero for successful aggregation), and all output finite-value invariants.
- This task does not rerun aggregation, rebuild a master, or establish current real-data quality. Any encountered malformed token will now halt the relevant aggregation; diagnosing/correcting source data requires a separately authorized audit.

## Changed files

- `src/schememmatch/io_utils.py`
- `src/schememmatch/aggregation.py`
- `scripts/execute_aggregations.py`
- `tests/test_strict_numeric_tokens.py`
- `reports/general_clustering/stage4b_phase2/p2_bench/p2_strict_numeric_token_validation_v1.md`

No existing unrelated changes were reverted, staged, or committed.

## Execution-boundary confirmation

No Discovery, Validation, Holdout, raw CSV, project matrix, or sample-position artifact was accessed. No gamma was calculated. No K-Prototypes fit or prediction occurred. No benchmark or worker was run, `--execute` was not used, no dependencies were changed, and nothing was staged or committed. **P2-PILOT remains unauthorized.**
