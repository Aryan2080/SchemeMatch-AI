# Stage 2.2 — Final L11 Completeness Correction

**Status:** complete; previous datasets (Stage 2, Stage 2.1) preserved unchanged.
**Date (local):** 2026-11-09.
**Scope:** adds one feature — `fixed_assets_land_net_additions_rs` — to close the land-net-additions omission flagged in the Stage 2.1 L11 final reconciliation.

## 1. Preservation

Untouched:
- `data/processed/master_establishment.parquet` (Stage 2 accepted)
- `data/stage2_1/master_establishment.parquet` (Stage 2.1 accepted)
- `data/interim/*.parquet` (all accepted Stage 2 aggregates)
- `data/stage2_1/*.parquet` (all Stage 2.1 aggregates)
- Every Stage 2 / Stage 2.1 / Stage 3 report
- All raw ASUSE CSVs (SHA-256 baseline unchanged — see `reports/validation/raw_csv_sha256_baseline.csv`)

New artefacts under `data/stage2_2/`:
- `l11_agg.parquet` (Stage 2.1 L11 + the new column)
- `master_establishment.parquet` (Stage 2.1 master + the new column)
- `_raw_land_net_additions.parquet` (intermediate, keyed table of the 6,140 raw records)

## 2. Source audit — item 1001 / b10c5

Independent verification performed before building the aggregator (`scripts/validation/stage2_2_source_audit.py`).

| Check | Observed |
|---|---|
| L11 header has `b10c2` and `b10c5` | yes |
| Raw rows at item 1001 (all b10c5 incl. NaN) | 547,620 |
| Raw rows at item 1001 with non-null b10c5 | **6,140** |
| Distinct keys at item 1001 | 547,620 |
| Distinct keys with non-null b10c5 at item 1001 | **6,140** |
| Keys with more than one row at item 1001 | **0** |

Vol II p.35 definition of b10c5 (verbatim): *"net additions to owned assets during last 365 days / last year (Rs.)"*. Vol II lists item 1001 (land) in the Block 10 item schedule; the column-5 header applies to every row, including land. Unit: Rs. (whole number).

Because there is **one row per establishment at item 1001**, the aggregation rule "Σ b10c5 at item 1001" collapses to identity — no summation across rows is needed. The implementation still uses `sum(min_count=1)` semantics (consistent with the other L11 aggregators); the result is numerically the same.

## 3. Aggregation implementation

```python
# For each L2 composite key, the new feature is:
fixed_assets_land_net_additions_rs =
    b10c5                     where b10c2 == 1001 for that key
    NaN                       otherwise
```

Stage 2.1 L11 aggregate is loaded, the new column is projected onto its row order using the 6,140-key map, and the extended aggregate is written to `data/stage2_2/l11_agg.parquet` (699,189 × 17). The Stage 2.2 master is built by streaming the Stage 2.1 master through 15 row groups (50,000 rows each) and appending the L2-ordered new column batch-by-batch, so the full master never sits in memory at once.

**Memory safety:** full rebuild runs in <30 seconds on this host, peak memory well under the system's ~3 GB free window.

## 4. Verification results

| Verification | Expected | Observed | Verdict |
|---|---|---|---|
| New column appears in master schema | yes | yes | PASS |
| Appears exactly once | 1 | 1 | PASS |
| Dtype | float64 / double | double | PASS |
| Non-null count | 6,140 | 6,140 | PASS |
| Null count | 706,511 | 706,511 | PASS |
| Negative values | 0 | 0 | PASS |
| Min / max (Rs.) | 0 / 40,000,000 | 0 / 40,000,000 | PASS |
| Master row count | 712,651 | 712,651 | PASS |
| Master column count | **200** (Stage 2.1's 199 + 1) | 200 | PASS |
| Composite-key set equals L2 | symmetric diff 0 | 0 | PASS |
| Key widths (fsu=5, segno=1, sss=2, estno=3) | match | match | PASS |
| Master-vs-raw value reconciliation on all 6,140 rows | 0 mismatches | 0 | PASS |
| No depreciation-like feature introduced | none | none | PASS |
| No double counting with general net-additions | <5% coincidence on both-present rows | within threshold (test_s22_07) | PASS |

## 5. Feature Dictionary classification (Stage 2.2)

| Property | Value |
|---|---|
| Feature name | `fixed_assets_land_net_additions_rs` |
| Semantic status | **VERIFIED, subject to source verification** (per authorization) |
| Feature eligibility | **LOW_COVERAGE_REVIEW** |
| Initial clustering recommendation | **Not automatically included** — Stage 4 decides |
| Missingness policy | Preserve NaN; never auto-zero-fill (Rule 7) |
| Independent evaluation | Stage 4 to evaluate analytical value |

## 6. Regression test results

```
D:\Unsupervised\.venv\Scripts\python.exe -m pytest tests -v
...
======================= 69 passed in 124.78s (0:02:04) ========================
```

| Suite | Count | Result |
|---|---:|---|
| `tests/test_aggregation_contracts.py` (Stage 2) | 25 | PASS |
| `tests/test_validation_contracts.py` (Stage 3) | 14 | PASS |
| `tests/test_stage2_1_contracts.py` (Stage 2.1) | 16 | PASS |
| `tests/test_stage2_2_contracts.py` (Stage 2.2) | 14 | PASS |
| **Total** | **69** | **69 PASS** |

The Stage 2.2 contract suite locks the specific invariants required by the authorization:
- Correct source item 1001 + b10c5 (reconciled against raw).
- Correct 6,140-record coverage.
- One-row-per-establishment aggregation.
- Exact preservation of reported values.
- NaN preserved for non-reporters.
- No double-counting with other fixed-asset additions.
- Composite-key set equals L2.
- New feature appears exactly once in the schema.
- No depreciation feature introduced.

## 7. Final master dimensions

- `data/stage2_2/master_establishment.parquet`: **712,651 × 200**
- 15 row groups of up to 50,000 rows each
- Composite key: `string` dtype, widths fsu=5 / segno=1 / sss=2 / estno=3

## 8. Remaining limitations

None introduced by Stage 2.2. The Stage 2.1 limitations carry forward unchanged:
- SHA-256 baseline for raw CSVs recorded at Stage 3; historical immutability provable only going forward.
- Rule 14 borderline items (`b2i205` education, `b2i206` training) still awaiting user decision on sensitivity classification.
- L12 Block 11.1 features remain all-NaN because the raw source has zero rows for items 1121/1122/1129 — not a bug, source-data limitation.

## 9. Stopping point honoured

- Stage 2.2 master is **not** promoted. Accepted Stage 2 artefact remains at `data/processed/`.
- No feature selection, cleaning, imputation, encoding, scaling, pruning, or clustering has been performed.
- Stage 4 has not been started.

Awaiting your explicit approval to promote `data/stage2_2/master_establishment.parquet` as the accepted SchemeMatch integration dataset before Stage 4 begins.
