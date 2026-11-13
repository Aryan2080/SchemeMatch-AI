# Stage 2.1 — Validation Summary

**Date (local):** 2026-11-09
**Target artefact:** `D:\Unsupervised\data\stage2_1\master_establishment.parquet`
**Stage 2 artefact preserved unchanged:** `D:\Unsupervised\data\processed\master_establishment.parquet`
**Stage 3 evidence preserved unchanged:** `D:\Unsupervised\reports\validation\`

## One-glance verdict

| Category | Count | Verdict |
|---|---:|---|
| Stage 2 contract tests (`test_aggregation_contracts.py`) | 25 | PASS |
| Stage 3 validation tests (`test_validation_contracts.py`, xfails removed) | 14 | PASS |
| Stage 2.1 contract tests (`test_stage2_1_contracts.py`) | 16 | PASS |
| **Total** | **55** | **55 PASS, 0 FAIL, 0 XFAIL** |

Previous Stage 3 XFAILs (`test_val_xfail_01` and `test_val_xfail_02` — the two defect locks) have been removed and replaced with ordinary passing tests in the Stage 2.1 contract file, in line with the authorization's instruction: *"Convert the two Stage 3 XFAIL defect tests into ordinary passing regression tests once the fixes are implemented."* Both corrections now have multiple positive checks against the Stage 2.1 master.

## What the Stage 2.1 contract suite guards

| Test | What it locks |
|---|---|
| `test_s21_01_taxes_on_production_present` | Master has `taxes_on_production_rs` column |
| `test_s21_01_total_output_value_absent` | Master does NOT have `total_output_value_rs` |
| `test_s21_02_fixed_assets_depreciation_removed` | Master does NOT have `fixed_assets_depreciation_rs` |
| `test_s21_02_land_features_present` | 3 new land features exist |
| `test_s21_03_item_1019_equals_sum_1002_to_1012` | Full-raw reconciliation: Vol II `1019 = Σ(1002..1012)` exact match |
| `test_s21_03_item_1001_not_in_1019_components` | Stage 2 wrong set `{1001..1007}` demonstrably disagrees with 1019 |
| `test_s21_04_owned_mv_headline_prefers_1019` | Headline uses `*_from_1019` wherever 1019 is present |
| `test_s21_05_row_count` | 712,651 rows preserved |
| `test_s21_05_no_duplicate_columns` | No duplicate column names |
| `test_s21_05_key_dtypes_and_widths` | Composite keys: string dtype; widths fsu=5, segno=1, sss=2, estno=3 |
| `test_s21_05_master_key_set_equals_l2` | Master key set equals L2 key set (symmetric diff = 0) |
| `test_s21_06_land_features_are_nan_not_zero` | Rule 7: land features preserved as NaN for non-reporters |
| `test_s21_07_l8_rename_preserves_values` | L8 rename is bit-identical on every row (NaN-aware) |
| `test_s21_08_gva_still_exact` | Stage 3 invariant: GVA = 766 − 765 |
| `test_s21_08_nva_still_exact` | Stage 3 invariant: NVA = 774 − 773 |
| `test_s21_08_item_1120_still_excluded_from_outstanding` | Stage 3 invariant preserved: item 1120 (code) excluded from monetary sums |

## Structural integrity (Stage 2.1 master)

| Check | Expected | Observed | Verdict |
|---|---|---|---|
| Row count | 712,651 | 712,651 | PASS |
| Column count | 199 | 199 | PASS |
| Composite-key components | 4 strings | 4 strings | PASS |
| Composite-key widths | fsu=5, segno=1, sss=2, estno=3 | same | PASS |
| Nulls in any key component | 0 | 0 | PASS |
| Duplicate column names | 0 | 0 | PASS |
| Duplicate composite keys | 0 | 0 | PASS |
| Master key set == L2 key set | yes | yes | PASS |

Row groups: 15 (max 50,000 rows each — written via memory-safe streaming).

## Correctness reconciliation (Stage 2.1 vs Vol II + raw)

| Invariant | Verification | Verdict |
|---|---|---|
| Vol II `1019 = Σ(items 1002..1012)` b10c3 | 698,188 / 698,188 (100%) exact — max 0 Rs diff | PASS |
| Stage 2 wrong set `{1001..1007}` disagrees with 1019 | > 100,000 mismatches (test_s21_03) | PASS (sanity check holds) |
| Headline owned MV uses item 1019 when present | 698,188 / 698,188 | PASS |
| GVA (766 − 765) exact | 708,177 / 708,177 | PASS |
| NVA (774 − 773) exact | 4,474 / 4,474 | PASS |
| L8 item-771 values bit-identical pre/post rename | 712,651 / 712,651 (NaN-aware) | PASS |
| L12 item 1120 excluded from monetary sums | preserved | PASS |

## Missingness / Rule 7 preservation

Stage 2.1 preserves Stage 2's zero-fill prohibitions:

| Feature | n present | n null | Rule 7 check |
|---|---:|---:|---|
| `taxes_on_production_rs` | 304,011 | 408,640 | NaN preserved |
| `fixed_assets_owned_market_value_rs` | 699,189 | 13,462 | NaN preserved |
| `fixed_assets_hired_market_value_rs` | varies | large | NaN preserved |
| `fixed_assets_land_owned_market_value_rs` | 547,620 | 165,031 | NaN preserved |
| `outstanding_loan_total_rs` | 74,241 | 638,410 | NaN preserved |

## Stage 2.2 addendum

Stage 2.2 (approved 2026-11-09) added one feature on top of Stage 2.1: `fixed_assets_land_net_additions_rs` (item 1001 b10c5, 6,140 non-null reporters). That rebuild writes to `data/stage2_2/` and does **not** modify this Stage 2.1 master. Stage 2.2 regression suite (14 tests) + all prior suites pass — total 69/69. See `stage2_2_correction_report.md` and `stage2_2_validation_summary.md`.

## Promotion decision (pending user approval)

The Stage 2.1 master is validated and ready for promotion. Per authorization §H:

> *"Do not replace the accepted Stage 2 master with the corrected version automatically. ... Only after my explicit approval can the corrected Stage 2.1 master be promoted as the accepted SchemeMatch integration dataset and Stage 4 begin."*

No promotion action has been taken. The accepted Stage 2 master at `data/processed/master_establishment.parquet` remains unchanged. The Stage 2.1 master lives at `data/stage2_1/master_establishment.parquet` awaiting your explicit promotion approval.

## Stopping point honoured

No feature selection, encoding, scaling, imputation, pruning, or clustering has been performed. Stage 4 has not been started.
