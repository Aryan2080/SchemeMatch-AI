# Stage 2.2 — Validation Summary

**Date (local):** 2026-11-09
**Target artefact:** `D:\Unsupervised\data\stage2_2\master_establishment.parquet`
**Previous artefacts (preserved unchanged):**
- `D:\Unsupervised\data\processed\master_establishment.parquet` (Stage 2)
- `D:\Unsupervised\data\stage2_1\master_establishment.parquet` (Stage 2.1)

## One-glance scoreboard

| Section | Count | PASS | FAIL | XFAIL |
|---|---:|---:|---:|---:|
| Structural integrity | 11 | 11 | 0 | 0 |
| Source correctness (new feature vs raw) | 4 | 4 | 0 | 0 |
| Missingness / Rule 7 | 2 | 2 | 0 | 0 |
| Composite-key integrity | 2 | 2 | 0 | 0 |
| Double-counting & no-depreciation | 2 | 2 | 0 | 0 |
| L11 aggregate alignment | 1 | 1 | 0 | 0 |
| Automated tests (all suites) | 69 | 69 | 0 | 0 |

## New-feature verification

### `fixed_assets_land_net_additions_rs`

| Property | Value |
|---|---|
| Source file | `CSV_ASUSE2025/asuseL11.csv` |
| Source item | **1001** (land) |
| Source value column | **b10c5** (net additions to owned assets during last 365 days) |
| Unit | Rs. (Indian rupees, whole numbers) |
| Aggregation | `Σ b10c5` where `b10c2 == 1001` per composite key (one row per key → identity) |
| Multiplicity | **0 keys** have more than one row at item 1001 (verified on full raw scan) |
| Non-null count | **6,140** (0.86% coverage of L2) |
| Null count | 706,511 (NaN — Rule 7 preserved) |
| Negative values | 0 |
| Min / Median / Max | 0 / 155,000 / 40,000,000 Rs |
| Dtype | double (float64) |
| Appearance in master | exactly once |
| Value reconciliation vs raw | 6,140 / 6,140 exact match (0 mismatches) |

## Master-level structural checks

| Check | Expected | Observed | Verdict |
|---|---|---|---|
| Row count | 712,651 | 712,651 | PASS |
| Column count | 200 (Stage 2.1 + 1) | 200 | PASS |
| Composite-key components | 4 (`fsu`, `segno`, `sss`, `estno`) as `string` | 4 string | PASS |
| Key widths | fsu=5, segno=1, sss=2, estno=3 | match | PASS |
| Nulls in any key component | 0 | 0 | PASS |
| Duplicate column names | 0 | 0 | PASS |
| Duplicate composite keys | 0 | 0 | PASS |
| Master key set == L2 | symmetric diff 0 | 0 | PASS |
| Row groups | 15 | 15 | PASS |
| `fixed_assets_land_net_additions_rs` present | yes | yes | PASS |
| `fixed_assets_depreciation_rs` absent | yes | yes | PASS |
| `taxes_on_production_rs` present (Stage 2.1 rename retained) | yes | yes | PASS |

## Column-type audit (selected)

| Column | arrow dtype |
|---|---|
| fsu, segno, sss, estno | string |
| mlt | int64 |
| ownership_form | string |
| gross_value_added_market_rs | double |
| taxes_on_production_rs | double |
| fixed_assets_owned_market_value_rs | double |
| fixed_assets_land_owned_market_value_rs | double |
| fixed_assets_land_hired_market_value_rs | double |
| fixed_assets_land_rent_payable_rs | double |
| **fixed_assets_land_net_additions_rs** | **double (NEW)** |
| ict_* (22 columns) | bool |

## Missingness profile (new feature)

| State | Rows |
|---|---:|
| Non-null (value reported) | 6,140 (0.86%) |
| Null (no item 1001 in raw, or item 1001 reported with NaN b10c5) | 706,511 (99.14%) |

Value preserved exactly; no auto zero-fill; no imputation.

## Source-to-output reconciliation (full-raw, no sampling)

Every one of the 6,140 non-null master values was independently recomputed from `asuseL11.csv` by filtering to `b10c2 == 1001`, taking `b10c5` on that row, and compared bit-for-bit against the master. **0 mismatches.**

## Regression test summary

```
tests/test_aggregation_contracts.py   (Stage 2)      25 PASS
tests/test_validation_contracts.py    (Stage 3)      14 PASS
tests/test_stage2_1_contracts.py      (Stage 2.1)    16 PASS
tests/test_stage2_2_contracts.py      (Stage 2.2)    14 PASS
                                                     ---
                                        total        69 PASS (in 124.78s)
```

Zero failures, zero xfails.

## Promotion decision (pending user approval)

Per authorization §6:
> *"Do not promote the Stage 2.2 master automatically. Do not modify any previous accepted dataset."*

Stage 2.2 master is validated and ready. The accepted Stage 2 master at `data/processed/master_establishment.parquet` is **unchanged**. The Stage 2.2 master lives at `data/stage2_2/master_establishment.parquet` awaiting your explicit promotion approval.

## Stopping point honoured

- No feature selection.
- No cleaning, imputation, encoding, scaling, pruning.
- No clustering, no model development.
- No modification to any previous accepted dataset.
