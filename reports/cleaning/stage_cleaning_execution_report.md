# Stage — Formal Data Cleaning — Phase 2 Execution Report

**Date (local):** 2026-11-09.
**Status:** Phase 2 execution **complete**. Cleaned Enterprise Profiles v1 produced. No clustering experiments initiated.
**Canonical source (unchanged):** `data/processed/master_establishment.parquet` — SHA `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4`.

## 1. New artefact

| File | Path | Rows × Cols | Format |
|---|---|---|---|
| Cleaned Enterprise Profiles v1 | `data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet` | **712,651 × 67** | parquet (zstd) |
| Cleaned Enterprise Profiles v1 | `data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.csv` | 712,651 × 67 | CSV |

## 2. Reconciliation of the 8 named all-NaN drop candidates

Full detail in `reports/cleaning/dropped_columns_register.csv`.

| Authorization name | In canonical master? | In Profiles v1? | In cleaned profile? | Net action |
|---|---|---|---|---|
| `loans_advanced_total_rs` | yes | **no** | no | already excluded by v1 inheritance |
| `loans_advanced_from_1129_rs` | **no** (spelling — actual: `loans_advanced_from_1129`) | no | no | name discrepancy noted; actual column also absent from v1 |
| `loans_advanced_from_1129` | yes | **no** | no | already excluded by v1 inheritance |
| `loans_advanced_from_components_rs` | **no** (spelling — actual: `loans_advanced_from_components`) | no | no | name discrepancy noted; actual column also absent from v1 |
| `loans_advanced_from_components` | yes | **no** | no | already excluded by v1 inheritance |
| `loans_advanced_interest_total_rs` | yes | **no** | no | already excluded by v1 inheritance |
| `pct_receipts_761` | yes | **no** | no | already excluded by v1 inheritance |
| `pct_receipts_762` | yes | **no** | no | already excluded by v1 inheritance |
| `pct_receipts_763` | yes | **no** | no | already excluded by v1 inheritance |
| `pct_receipts_764` | yes | **no** | no | already excluded by v1 inheritance |

**Reconciliation of the "8 vs 3" count discrepancy noted in the authorization:**

The Phase 1 `stage_cleaning_decisions.csv` had 3 *register rows*, each listing multiple column names:
- Row 1: 1 column (`loans_advanced_total_rs`)
- Row 2: 3 columns (`loans_advanced_from_1129`, `loans_advanced_from_components`, `loans_advanced_interest_total_rs`)
- Row 3: 4 columns (`pct_receipts_761` … `_764`)

Total: **8 columns across 3 register rows.** The authorization's "8 fields" and the register's "3 rows" refer to the same 8 columns.

**Net effect:** no columns were dropped by this Phase 2 run — the 8 all-NaN columns were never in Enterprise Profiles v1 in the first place (they were excluded during v1 generation on 2026-11-09). The cleaned profile v1 inherits this exclusion. No raw / master column was deleted.

## 3. Derived diagnostic features — exact semantics and counts

Full detail in `reports/cleaning/derived_flags_validation.csv`.

| Feature | Definition | True | False | NA |
|---|---|---:|---:|---:|
| `has_registration_type_response` | True iff any of b2i228…b2i233 is non-null | **296,882** | 415,769 | 0 |
| `b2i215_year_validity` | 3-state: VALID / MISSING / INVALID | **VALID = 710,483; INVALID = 33; MISSING = 2,135** |
| `receipts_below_operating_expenses` | nullable boolean: True iff both observed AND `receipts < opex`; False iff both observed AND `receipts ≥ opex`; NA otherwise | **37,538** | 656,698 | **18,415** |
| `reported_zero_receipts` | nullable boolean: True iff `receipts == 0`; False iff `receipts != 0`; NA iff NaN | **36,796** | 675,855 | 0 |
| `has_negative_market_gva` | nullable boolean: True iff `gross_value_added_market_rs < 0`; False iff ≥ 0; NA iff NaN | **280** | 707,897 | **4,474** |
| `extreme_receipts_review_required` | surgical audit flag: True iff fsu=`89577`, segno=`9`, sss=`08`, estno=`001`; False otherwise | **1** | 712,650 | 0 |

### Three-state verification for b2i227→b2i228-233

Using `has_any_registration` (already in v1 and representing `b2i227`) as the parent indicator:

| State | Rule | Count |
|---|---|---:|
| Not applicable | `has_any_registration = False` AND `has_registration_type_response = False` | **412,748** |
| Applicable but unanswered | `has_any_registration = True` AND `has_registration_type_response = False` | **3,021** |
| Applicable and answered | `has_any_registration = True` AND `has_registration_type_response = True` | **296,882** |
| NA on parent | `has_any_registration = NA` | 0 |

**All three states are distinguishable** using `has_any_registration` combined with `has_registration_type_response`. No duplicate `b2i227_applicable` was added per authorization §B.

### Three-state verification for year validity

| State | Rule | Count |
|---|---|---:|
| Valid year | 1900 ≤ b2i215 ≤ 2025 | 710,483 |
| Missing | b2i215 is NaN | 2,135 |
| Invalid | b2i215 is 0, pre-1900 (26 rows), or post-2025 (1 row at 2026) | 33 |

The raw `year_of_initial_operation_current_owner` column is preserved unchanged in the cleaned profile.

## 4. Outlier preservation and the ₹204.1B record

Full domain-review record: `reports/cleaning/extreme_receipts_domain_review.md`.

- **Verified:** aggregation math is bit-exact — component sum = 204,129,213,417 Rs (from item 571) + 10,060,009 (582) + 8,851,263 (581) + 1,208,746 (583) + 0 (563) = 204,149,333,435 Rs.
- **Flagged:** `extreme_receipts_review_required = True` on this one row.
- **Not modified.** Value preserved exactly in every output.
- The 280 negative GVA observations and 13 negative net-additions are preserved unchanged.
- The 36,796 zero-receipts observations are preserved unchanged.

## 5. Other guarantees held

| Guarantee | Verification |
|---|---|
| Composite identifiers preserved as string with leading zeros | fsu(5), segno(1), sss(2), estno(3) — unchanged from v1 |
| No automatic zero-filling | all NaN counts preserved; new flags are nullable boolean |
| No generic imputation | 0 columns imputed |
| No arbitrary clipping | all outliers preserved (verified against Phase 1 census) |
| No deletion of valid establishments | 712,651 rows preserved |
| Legitimate negative financial values retained | 280 negative GVAs + 13 negative net-additions preserved |
| Structural and skip-logic distinctions retained | 3,021 b2i227 applicable-but-unanswered + 4,458 b2i209→b2i210 applicable rows + 197 exporter→method rows all preserved as-is |
| Sensitive attributes not in cleaned profile | `b2i204`, `b2i205`, `b2i206`, `b2i207` — none in Profiles v1 or cleaned v1 |
| `mlt` preserved separately | kept as `survey_weight_mlt` column in cleaned profile |

## 6. Full schema of the cleaned profile

Full per-column dtype + null counts in `reports/cleaning/cleaned_profile_schema.csv`.

- 61 columns inherited from Enterprise Profiles v1 (bit-for-bit identical values — only 6 new columns added).
- 6 new derived diagnostic columns (above).
- Total: **67 columns × 712,651 rows**.

## 7. Guardrails verified

- **Canonical Stage 2.2 master SHA unchanged:** `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4`.
- **Enterprise Profiles v1 unchanged** on disk.
- **Raw ASUSE CSVs:** 16/16 baseline SHA match (verified in the Phase 1 closure audit; the Phase 2 script reads them only through `pyarrow.parquet` and `pandas.read_csv`, neither of which writes).
- **87-column candidate matrix at `data/processed/feature_selection/candidate_matrix_general.parquet`:** unchanged.
- **No clustering algorithm has been executed.**

## 8. Next step (blocked on your approval)

The updated preprocessing design document will consume the cleaned Enterprise Profiles v1 (67 cols) rather than v1 (61 cols). It will:

1. Preserve the current 87-column Clustering Matrix v1 as-is.
2. Propose an algorithm-specific KMeans matrix (dense, NaN-free, CORE_6 complete-case cohort ≈ 667,520 rows).
3. Propose an algorithm-specific mixed-data matrix (712,651 rows, NaN preserved, intended for Gower / HDBSCAN sample-based runs).

Both proposed matrices will be SEPARATE files under `data/processed/preprocessing/` — not replacing any existing output.

**Phase 2 stops here** pending your review. Stage 5 clustering experiments remain on hold.
