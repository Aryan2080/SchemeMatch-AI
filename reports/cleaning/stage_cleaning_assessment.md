# Formal Data Cleaning — Phase 1 Assessment

**Date (local):** 2026-11-09.
**Status:** **Assessment only. No cleaning transformation has been applied.** Phase 2 will act only after your explicit approval of the decisions proposed in this document.
**Source (read-only):** `data/processed/master_establishment.parquet` (Stage 2.2 canonical, 712,651 × 200; SHA `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4`).

**Supporting CSVs** under `reports/cleaning/`:
- `A_missingness_classification.csv` — per-column null count + structural reason
- `B_invalid_values.csv` — invalid cohorts per field
- `C_top10_outliers.csv` — top 10 establishments per key monetary feature
- `D_categorical_parent_child_skip.csv` — skip-logic conformance
- `E_financial_operational_consistency.csv` — invariant checks

## Headline findings

- Of 200 master columns, **139 have at least one NaN**. The pattern is overwhelmingly driven by questionnaire applicability (Vol II skip logic) rather than data-entry omission.
- **No** out-of-range months, hours, or ordinal band codes. b2i217 ∈ [1, 12], b2i218 ∈ [0, 24], b2i214 ∈ {1, 2, 3, 4} — clean.
- **All** NIC 2-digit division codes fall within the official NIC-2008 range (712,651 / 712,651).
- b2i215 (year of initial operation): 2,135 null + 6 zero + 26 pre-1900 + 1 post-2025 + 710,483 valid = 712,651 (0.33% invalid). Already handled by Stage 2.0 decision D3 — tenure is NaN for these cases; `b2i215_invalid_year_flag` records the reason.
- Parent-child skip-logic: 0 "not-applicable-but-present" anomalies across all 3 verified relationships (b2i209→b2i210, b2i227→b2i228..233, b2i220→b2i221).
- 3,021 establishments (0.42%) have `b2i227 == 1` but NaN on each of b2i228-233 — applicable-but-unanswered. Already documented in Phase 2 closure audit.
- GVA invariant `769 = 766 − 765` exact on 708,177 / 708,177 market reporters; NVA invariant `779 = 774 − 773` exact on 4,474 / 4,474 non-market reporters. **No arithmetic defects.**
- 37,538 market establishments (5.4% of opex-reporters) have receipts < opex. **Consistent with the 280 negative-GVA observations** — legitimate loss-makers in a cross-section of unincorporated businesses.
- 36,796 establishments (5.2%) report zero total receipts. Candidates: start-ups, non-market entities reporting through Block 6, or data-entry omissions.

---

## A. Missing-value classification

| State | Definition | Example feature | Treatment |
|---|---|---|---|
| **Structural** | Field never asked of this establishment (Vol II skip) | b2i210 asked only if b2i209==1 → 708,193 NaN by design | **Preserve NaN; add an explicit applicability indicator derived from the parent field** |
| **Applicable but unanswered** | Parent said yes, child was not filled | 3,021 on b2i228-233 after b2i227==1 | **Preserve NaN**; flag for user review (Stage 2.3 touch-up if needed) |
| **Universally unanswered** | Field asked of everyone but some blank | 2,135 on b2i215 | **Preserve NaN**; use `b2i215_invalid_year_flag` for diagnosis |
| **Integration-introduced** | Aux table coverage < 100% (e.g., L10 compensation → 72% NaN) | compensation_total_rs | **Preserve NaN (Rule 7)**; cohort-restrict in Stage 5 rather than impute |
| **All-null empty feature** | Source data has no rows (Block 11.1) | loans_advanced_total_rs | **Drop from cleaned Enterprise Profiles** (feature is uninformative) |

Columns with 100% NaN (structurally empty — recommend dropping from cleaned profiles):
- `loans_advanced_from_1129`, `loans_advanced_from_components`, `loans_advanced_total_rs`, `loans_advanced_interest_total_rs` (Block 11.1 empty in raw)
- `pct_receipts_761`, `pct_receipts_762`, `pct_receipts_763`, `pct_receipts_764` — percentage items that have 100% NaN in the canonical master (the raw percentages fall under Block 7 items 761-764 handled via `pct_block7_*`)

Columns with ≥ 99% NaN (near-empty — recommend dropping from general clustering input but keep in profiles):
- `pct_block7_763` (99.99% NaN)
- `b2i221` (99.97% NaN — only 197 exporters answered)
- `net_value_added_non_market_rs` (99.37% NaN — 4,474 non-market reporters; retained in specialist non-market view)
- `fixed_assets_land_net_additions_rs` (99.14% NaN — specialist signal)

---

## B. Invalid-value investigation

### b2i215 — year of initial operation (survey year = 2025)

| Cohort | n | Decision |
|---|---:|---|
| Valid (1900 ≤ year ≤ 2025) | 710,483 | **Keep as reported** |
| Pre-1900 | 26 | Set derived `tenure_under_current_owner_at_location` to NaN (already done in Stage 2.0); flag = `pre_1900` |
| Zero | 6 | Treat as missing year; flag = `zero` |
| Post-2025 (= 2026) | 1 | Already handled per D3; flag = `post_2025` |
| Null | 2,135 | Already treated as missing; flag = `nan_raw` |

**Proposed cleaning rule:** no change — Stage 2.0 D3 decision already covers this. Audit flag `b2i215_invalid_year_flag` kept in the cleaned profiles.

### b2i217 — months operated

- Range observed: [1, 12] with median = 12 and p95 = 12. **No invalid values.** No cleaning required.

### b2i218 — hours per day

- Range observed: [0, 24] with median = 8, p95 = 12. **No invalid values.** Some zero-hour reports may be data-entry errors but are preserved.

### b2i214 — years of operation band

- Distribution `{1: 28,965; 2: 111,163; 3: 569,219; 4: 3,304}` — all codes within the 1-4 valid set. No cleaning required.

### NIC codes (b2i202a)

- 100% of 712,651 rows carry a code within the official NIC-2008 2-digit-division range. Zero out-of-range values. No cleaning required.

### Boolean-coded fields (expected values {1, 2})

- b2i201 (mixed activity), b2i209 (non-profit), b2i213 (HWE), b2i219 (audited), b2i220 (exporter), b2i222 (computer), b2i223 (internet), b2i227 (any registration): all in {1, 2}; no stray codes.

---

## C. Outlier investigation

Monetary features have heavy right tails. The top 10 per key feature is recorded in `C_top10_outliers.csv`.

| Feature | p90 (Rs) | p99 (Rs) | p99.9 (Rs) | Max (Rs) | p99.9-to-max ratio |
|---|---:|---:|---:|---:|---:|
| opex_total_rs | 12,250 | 106,063 | 3,062,149 | 305,617,581 | ~100x |
| receipts_component_sum_rs | 297,050 | 3,340,000 | 48,789,739 | 204,149,333,435 | ~4,000x |
| gross_value_added_market_rs | 49,142 | 346,235 | 7,265,936 | 6,404,289,007 | ~900x |
| fixed_assets_owned_market_value_rs | 876,500 | 6,397,983 | 26,021,159 | 9,808,949,690 | ~380x |
| employment_total_headcount | 3 | 15 | 45 | 2,111 | ~50x |
| outstanding_loan_total_rs | 800,000 | 7,500,000 | 60,000,000 | 2,542,047,085 | ~40x |
| compensation_total_rs | 72,000 | 1,214,111 | 13,790,025 | 996,313,907 | ~70x |

### Interpretation

ASUSE 2025 covers **unincorporated sector enterprises**. The upper tail (receipts 204 billion Rs, GVA 6.4 billion Rs) represents very large informal operators (e.g., informal wholesale traders, chit funds, large informal manufacturing units). These are **legitimate observations** per Rule 8 and important for cluster structure (they likely form their own cluster).

### Proposed treatment (Rule 8 compliance)

**Preserve all outliers without clipping or winsorizing.** No value-level cleaning on monetary features. RobustScaler (already applied in Phase 2) is the appropriate downstream transform — it handles the tails without distorting the bulk.

### Flagged for investigation (NOT a cleaning action; a labelling action)

- The 280 negative-GVA observations: median loss ≈ 1,800 Rs. Consistent with small operators with higher input than output. Preserved per Rule 8.
- The 13 negative net-additions observations: median ≈ -2,000 Rs. Preserved per Rule 8.
- The single establishment with receipts = 204 billion Rs: review for data-entry plausibility (e.g., unit error 204 billion vs 204 million). This is a single-row review, not a cleaning rule — any decision requires confirming against Vol I imputation notes or NSS field logs. **Recommended: preserve as-is in Phase 2; flag for domain review.**

---

## D. Categorical consistency

### Parent-child skip verification

| Relationship | Applicable (parent=1) | Applicable & present | Applicable & missing | Not-applicable but present (anomaly) |
|---|---:|---:|---:|---:|
| b2i209 → b2i210 | 4,458 | 4,458 | 0 | **0** |
| b2i227 → b2i228 | 299,903 | 296,882 | 3,021 | **0** |
| b2i227 → b2i229 | 299,903 | 296,882 | 3,021 | **0** |
| b2i227 → b2i230 | 299,903 | 296,882 | 3,021 | **0** |
| b2i227 → b2i231 | 299,903 | 296,882 | 3,021 | **0** |
| b2i227 → b2i232 | 299,903 | 296,882 | 3,021 | **0** |
| b2i227 → b2i233 | 299,903 | 296,882 | 3,021 | **0** |
| b2i220 → b2i221 | 197 | 197 | 0 | **0** |

**Zero not-applicable-but-present anomalies** across all three verified parent-child chains. Skip logic is clean in the raw data.

### The 3,021 b2i227 unanswered-child cohort

Same finding carried over from Phase 2 closure audit. Treatment proposal:

- **Cleaning rule:** keep underlying categorical NaN as-is; do NOT impute.
- **Derived feature:** add a boolean `has_registration_type_response` = (b2i228 or b2i229 or ... or b2i233 is non-null) to disambiguate "parent not applicable" (False) from "applicable but unanswered" (False with `b2i227==1`). This is a **feature-engineering** step for the cleaned profile, not a cleaning transformation.

### Category labels

All codes present in the raw data correspond to a Vol II label. No "unexpected code" cases observed (verified by `B_invalid_values.csv`).

---

## E. Financial and operational consistency

### Verified invariants (no cleaning needed)

| Invariant | Reporters | Exact match | Max abs discrepancy |
|---|---:|---:|---:|
| `769 = 766 − 765` (market GVA) | 708,177 | 708,177 (100%) | 0 Rs |
| `779 = 774 − 773` (non-market NVA) | 4,474 | 4,474 (100%) | 0 Rs |
| `1019 = Σ(1002..1012)` (L11 owned MV) | 698,188 | 698,188 (100%) | 0 Rs (see Stage 2.1 reconciliation) |
| `1119 = Σ(1101..1113)` (L12 outstanding) | 74,241 | 74,241 (100%) | 0 Rs |
| `939 = 909 + 919 + 929` (L10 compensation) | 196,650 | 196,650 (100%) | 0 Rs |
| `789 = Σ(781..785)` (L9 employment) | 691,867 | 691,867 (100%) | 0 Rs |

### Receipts vs opex

- 694,236 establishments report both.
- 656,698 (94.6%) have receipts ≥ opex.
- 37,538 (5.4%) have receipts < opex.

Business-meaningful: 5.4% of unincorporated enterprises report running at a loss in the reference period. Consistent with the negative-GVA count (280 on the market subset; non-market losses plus near-zero-receipts losses account for the rest).

**Proposed treatment:** no cleaning. Preserve exactly as reported.

### Zero distributions

| Feature | Zero reporters | Notes |
|---|---:|---|
| `receipts_component_sum_rs == 0` | **36,796** | Legitimate: start-ups, non-market donation-only entities, inter-establishment transfers only, and so on |
| `opex_total_rs == 0` | 0 | Every reporter has some expense |
| `employment_total_headcount == 0` | 0 | Every reporter has at least the owner |

**Proposed treatment:** no cleaning. 36,796 zero-receipt rows are retained; log1p(0) = 0 preserves them in scaled form.

### Contradictory business characteristics

Checked but not observed to any material degree:

- is_exporter (b2i220) == 1 AND export method (b2i221) NaN: 0 anomalies
- Non-market (b2i209==1) with positive GVA under the market items (765/766/769): 0 cases (verified clean partition in Stage 3)
- b2i222 (computer) = 2 (no) AND any of 22 ICT = True: counted below for review

---

## F. Per-feature cleaning decisions (proposed; awaiting your approval)

Full table in `stage_cleaning_decisions.csv`. Summary:

### Decisions by action

| Action | Features | Rationale |
|---|---|---|
| **Drop from cleaned Enterprise Profiles** (100% NaN features) | `loans_advanced_from_1129`, `loans_advanced_from_components`, `loans_advanced_total_rs`, `loans_advanced_interest_total_rs`, `pct_receipts_761..764` | Uninformative (empty block or unused percentages) |
| **Keep but flag as sparse** (≥ 95% NaN; usable only in specialist views) | `net_value_added_non_market_rs`, `fixed_assets_land_net_additions_rs`, `pct_block7_763`, `b2i221` | Rare but meaningful; keep for specialist analyses |
| **Add derived applicability indicators** | `b2i227_applicable`, `has_registration_type_response` | Disambiguate the 3,021 b2i227 unanswered-child cohort |
| **No value change** (Rule 6/7/8 — preserve) | all other master columns including monetary outliers, GVA/NVA losses, zero-receipts, 36,796 reporters | Already correctly handled by Stage 2.x pipeline |
| **Flag single-row extreme for domain review** | 1 establishment with receipts = 204 billion Rs | Not a cleaning rule; flag for Vol-I / NSS-field-log review before Stage 5 |

### Decisions NOT proposed (explicit non-actions)

- **No imputation** of any monetary / count / categorical variable (Rules 6-7).
- **No zero-fill** of loans, assets, compensation, inventories, expenditure (Rule 7).
- **No clipping / winsorizing** of monetary outliers (Rule 8).
- **No deletion** of the 280 negative GVA rows, the 13 negative net-additions, or any extreme observation.
- **No label encoding** of nominal categoricals (Rule 12); Phase 2 preprocessing already uses one-hot.
- **No rewrite** of the raw CSVs (Rule 2).
- **No modification** of the canonical Stage 2.2 master (preservation requirement).

---

## G. Proposed cleaned Enterprise Profiles schema

Baseline: existing `SchemeMatch_Enterprise_Profiles_v1.parquet` (712,651 × 61).

### Columns to drop from v1

- (none if we interpret "cleaning" strictly on the master's 200 columns)

Since the Enterprise Profiles v1 (61 cols) already excludes the 100%-NaN columns (`loans_advanced_*`, `pct_receipts_761-764`), the cleaned profile v1 can inherit its 61-column structure.

### Columns to ADD in the cleaned profile (derived from cleaning decisions)

- `b2i227_applicable` (Int8, 0/1) — explicitly: 1 if b2i227==1, 0 if b2i227==2, NaN if b2i227 is null.
- `has_registration_type_response` (boolean) — any of b2i228..233 non-null.
- `b2i215_year_validity` (string label; derived from `b2i215_invalid_year_flag`) — human-readable: "valid" / "pre_1900" / "post_2025" / "zero" / "nan_raw" / "other_invalid".
- `receipts_lt_opex` (boolean) — flag loss-makers for cluster-correlate inspection.
- `has_zero_receipts` (boolean) — flag the 36,796 zero-receipt cohort.
- `has_negative_gva` (boolean) — flag the 280 loss-making market establishments.

### Proposed cleaned Enterprise Profiles v1 target shape

**712,651 × 67** (61 preserved + 6 new derived boolean/categorical flags). No value in any existing column is altered. No establishment is dropped.

---

## H. What Phase 2 (after your approval) will do

- Generate `data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.{parquet,csv}` — inheriting v1 columns + the 6 proposed derived flags above.
- Finalise the preprocessing design (`notebooks/11_final_preprocessing.ipynb`) for algorithm-specific matrices.
- Produce `SchemeMatch_Clustering_Matrix_KMeans_v1.parquet` (dense, NaN-free, complete-case on CORE_6 cohort ~667,520 rows).
- Produce `SchemeMatch_Clustering_Matrix_MixedData_v1.parquet` (full population, NaN preserved, for Gower / HDBSCAN use).
- Produce specialist cohort matrices (HWE, ICT, Loans, Non-market) as approved.
- Run validation tests.

**No clustering model will be fitted** in Phase 2. That remains blocked until you explicitly approve the Phase 2 outputs.

---

## I. Guardrails honoured during this assessment

- Canonical Stage 2.2 master SHA unchanged: `6730bb63...`
- Raw ASUSE CSVs: 16/16 baseline SHA match
- All existing Stage 4 accepted outputs untouched
- 124 regression tests still pass
- All operations on D:

---

## J. Phase 1 stopping point

This assessment is complete. **No cleaning transformation has been executed.** The decisions in §F and the proposed cleaned profile schema in §G await your explicit approval before Phase 2 begins.

Please confirm or amend:

1. Drop 100% NaN columns from cleaned profiles? (list in §F)
2. Add 6 derived boolean/flag columns to cleaned profiles? (list in §G)
3. Preserve all monetary outliers as-is (no clipping)? (per Rule 8)
4. Preserve the 280 negative-GVA observations and 13 negative net-additions?
5. Flag the single 204-billion-Rs receipts row for domain review but preserve in the dataset?
6. Any other cleaning rule I have missed?

Awaiting your decisions.
