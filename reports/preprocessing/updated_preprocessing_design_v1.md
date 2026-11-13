# Updated Preprocessing Design v1

**Date (local):** 2026-11-09.
**Status:** **Design document only.** No algorithm-specific matrix has been generated. No clustering has been performed.
**Scope:** define the preprocessing path from the accepted artefacts (canonical master, Enterprise Profiles v1, Cleaned Enterprise Profiles v1, 87-column candidate matrix) to two planned algorithm-specific feature matrices. Includes the targeted registration-response audit and all approval gates.

---

## PART A — Targeted registration-response semantic audit

### A.1 Six-cell cross-tabulation

Computed from the canonical master (`data/processed/master_establishment.parquet`):

| # | State | Count |
|---|---|---:|
| 1 | `b2i227 == 1` AND ≥ 1 child response present | **296,882** |
| 2 | `b2i227 == 1` AND no child response present | **3,021** |
| 3 | `b2i227 == 2` AND no child response present | **412,748** |
| 4 | `b2i227 == 2` AND ≥ 1 child response present | **0** |
| 5 | `b2i227` is missing AND no child response present | **0** |
| 6 | `b2i227` is missing AND ≥ 1 child response present | **0** |
| | **TOTAL** | **712,651** |

Row count reconciles to L2 exactly. No "explicit-No-with-child" anomaly. No "parent-missing-with-child" anomaly.

### A.2 Parent-field state totals (direct from raw `b2i227`)

| State | Count |
|---|---:|
| `b2i227 == 1` | 299,903 |
| `b2i227 == 2` | 412,748 |
| `b2i227 is NA` | **0** |
| Sum | 712,651 |

**Critical finding:** `b2i227` has **zero** missing values in the dataset. Every one of the 712,651 establishments explicitly answered either Yes (1) or No (2) to "any registration".

### A.3 Semantic implication

The PARENT_MISSING vs NOT_APPLICABLE distinction that could in principle arise from the parent-child structure is **moot in this dataset** — there are no missing-parent rows. The 412,748 "not applicable" establishments are **precisely those with explicit `b2i227 == 2`**, not a mixture of explicit-No plus missing.

Therefore the three semantic states observed are:

| State | Rule | Count |
|---|---|---:|
| **NOT_APPLICABLE** (explicit No) | `b2i227 == 2` (equivalently `has_any_registration == False`) | 412,748 |
| **APPLICABLE_UNANSWERED** | `b2i227 == 1` AND all of b2i228..233 null | **3,021** |
| **APPLICABLE_ANSWERED** | `b2i227 == 1` AND any of b2i228..233 non-null | 296,882 |

A PARENT_MISSING state does not occur in the Stage 2.2 master.

### A.4 Correctness of the existing derived fields

| Derived field | Verification |
|---|---|
| `has_any_registration` in Enterprise Profiles v1 | True = 299,903; False = 412,748; NA = 0. **Zero mismatches vs raw `b2i227`.** Correctly preserves explicit-No; and because no parent-NA rows exist, no NA preservation is required. |
| `has_registration_type_response` in Cleaned Enterprise Profiles v1 | True = 296,882; False = 415,769 (= 412,748 + 3,021). **Zero mismatches vs the recomputed any-child indicator.** |

### A.5 Defect / modification decision

- **No defect** in any derived field. Values are provably correct against the raw parent and child columns.
- **No modification** to the cleaned profile is proposed or performed.
- **Clarifying note** (reportorial only, not a value change): in `reports/cleaning/stage_cleaning_execution_report.md` §3, the row "Not applicable: has_any_registration = False AND has_registration_type_response = False → 412,748" is correct in count but imprecise in wording. With this audit's finding, the exact rule is `b2i227 == 2 → NOT_APPLICABLE`. The earlier wording ("parent not applicable") was slightly broader than necessary; it included a null-case that does not occur.
- Because this is a wording nuance on a count that is already correct, and because the authorization directs us to modify the cleaned dataset only if a defect is demonstrated, **no action is taken**. The clarification is documented in this Part A for future reference.

---

## PART B — Updated preprocessing design

### 1. Accepted input artefacts (read-only)

| Artefact | Path | Shape | SHA-256 (first 16) | Role |
|---|---|---|---|---|
| **Canonical Stage 2.2 master** | `data/processed/master_establishment.parquet` | 712,651 × 200 | `6730bb63a11807a0` | Authoritative source |
| **Enterprise Profiles v1** | `data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet` | 712,651 × 61 | `4872aaa22d90d44c` | Approved profile artefact (human-readable) |
| **Cleaned Enterprise Profiles v1** | `data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet` | 712,651 × 67 | `f4ca86f64b938c46` | **Interpretive / business-profile artefact** (61 inherited + 6 derived diagnostic flags) |
| **87-column candidate matrix (Clustering Matrix v1)** | `data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet` | 712,651 × 87 | `069d9935a4e5ccc4` | **Previously approved candidate feature artefact** (encoded + RobustScaler-scaled continuous; 0/1 one-hot + binary for categoricals) |
| Feature manifest | `data/processed/final_outputs/feature_manifest_v1.csv` | 148 rows | — | Per-column lineage |
| Scaler parameters | `data/processed/final_outputs/scaler_params.json` | 11 columns | — | RobustScaler median/IQR per numeric column |
| Entity key | `data/processed/final_outputs/SchemeMatch_Entity_Key_v1.csv` | 712,651 rows | — | row_id ↔ composite key |
| Raw ASUSE CSVs | `CSV_ASUSE2025/*.csv` | 16 files | per `reports/validation/raw_csv_sha256_baseline.csv` | Immutable source |

**None of these are modified by this design document.** The cleaned profile is the business-profile artefact (not a model input); the 87-column candidate matrix remains the previously approved candidate matrix; new algorithm-specific matrices (§7) will be separate files.

### 2. K-Means preprocessing design (CORE_6 complete-case cohort)

The CORE_6 cohort was identified in Stage 5A feasibility as the broadest complete-case subset: ~93.7% of L2. It is the primary candidate for K-Means / MiniBatch K-Means.

#### 2.1 Features (exact column names in the 87-column candidate matrix)

| # | Column (in candidate matrix) | Meaning | Source → derivation | Dtype | NaN in matrix | Why in CORE_6 | Scaling status |
|---|---|---|---|---|---:|---|---|
| 1 | `opex_total_rs_log1p_scaled` | total operating expenses | L5 b4c3 → sum (items ≠ 549) → log1p → RobustScaler (median, IQR fitted on non-null) | double | 18,415 | universal signal; present on 97.4% of L2 | **already scaled** (Phase 2) |
| 2 | `receipts_component_sum_rs_log1p_scaled` | total receipts (Vol II Block 5 components, item % 10 != 9) | L6 b5c4 → sum → log1p → RobustScaler | double | 0 | universal (100% L2) | already scaled |
| 3 | `gross_value_added_market_rs_signedlog_scaled` | Vol II p.33 item 769 (GVA = 766 − 765) | L8 b7pt1b7pt2c3 at item 769 → signed_log1p → RobustScaler | double | 4,474 | 99.4% of L2 (4,474 non-market cohort has NaN here) | already scaled |
| 4 | `employment_total_headcount_log1p_scaled` | total employment (item 789 or Σ 781..785) | L9 b8c9 → log1p → RobustScaler | double | 0 | universal (100% L2) | already scaled |
| 5 | `fixed_assets_owned_market_value_rs_log1p_scaled` | owned market value (prefer item 1019, fallback Σ 1002..1012) | L11 b10c3 → log1p → RobustScaler | double | 13,462 | 98.1% of L2 | already scaled |
| 6 | `tenure_years_sqrt_scaled` | years under current owner (sqrt chosen over raw per §3.A of the authorization) | L2 b2i215 → SURVEY_YEAR − year (D3 handled NaN for invalid years) → sqrt → RobustScaler | double | 2,168 | 99.7% of L2 | already scaled |

#### 2.2 Complete-case inclusion rule

Row is included iff **all 6 columns are non-null**. From the Stage 5A feasibility script: eligible = **667,520 rows (93.67% of L2)**; excluded = **45,131 rows (6.33%)**.

#### 2.3 Selection-bias assessment protocol (REQUIRED before fitting)

Complete-case removal is NOT assumed harmless. The planned bias assessment compares included (n = 667,520) vs excluded (n = 45,131) on the following business-profile fields, using the cleaned Enterprise Profiles v1 as the join source and `survey_weight_mlt` for weighted comparisons:

| Dimension | Included vs excluded | Test |
|---|---|---|
| `ownership_form` (nominal) | marginal distribution | chi-square + percentage-point gap |
| `establishment_type` (b2i213) | hired-worker vs own-account | chi-square |
| `nic_section_letter` | sector shares | chi-square + inspect top-5 sections with largest % gap |
| `nature_of_operation` | perennial vs seasonal vs casual | chi-square |
| `employment_headcount` (raw) | population median (weighted by mlt) | Mann-Whitney U on unweighted sample + weighted quantile comparison |
| `receipts_total_rs` (raw) | population median | same |
| `is_non_market_establishment` | binary | chi-square |
| `is_exporter` | binary | chi-square |
| `has_any_registration` | binary | chi-square |
| geographic distribution (nssreg, dist aggregated to NSS zones) | regional shares | chi-square |

Output: a bias report table (planned at `reports/preprocessing/kmeans_cohort_bias_v1.csv`) with per-dimension (% included, % excluded, gap, test statistic, p-value or weighted equivalent). If any dimension shows a gap > 5 percentage points on the weighted population, the cohort is **flagged for review before clustering**.

This bias assessment runs BEFORE any K-Means fit. The design does **not** treat the complete-case removal as a priori valid.

#### 2.4 What the K-Means matrix will NOT contain

- Categorical, diagnostic, administrative, sensitive, or identifier fields.
- `mlt`.
- Any of the 6 new diagnostic flags.
- `extreme_receipts_review_required` (also excluded).
- NIC section one-hot (21 cols) — not a CORE_6 feature; included only in the Mixed-data matrix.
- Specialist cohort features (HWE compensation, loans, non-market, land net additions, ICT detailed).

### 3. Mixed-data preprocessing design (87-column candidate matrix as input)

Per the previously approved Stage 4 Phase 2 artefact: the 87-column candidate matrix is the **direct input** to Gower-distance / HDBSCAN experiments on a stratified sample. No new mixed-data preprocessing is proposed — the existing matrix is already correctly encoded per Stage 4 Phase 2 (and locked by 31 Stage 4 Phase 2 tests).

#### 3.1 Feature handling (inherited from Stage 4 Phase 2)

| Feature type | Columns | Treatment |
|---|---:|---|
| Continuous (RobustScaler-scaled) | 11 | median = 0, IQR = 1 on non-null subset; NaN preserved |
| Structural binary / `is_exporter` | 1 | 0/1 Int8; NaN preserved |
| Ownership one-hot | 7 | 0/1 Int8; NaN from source → all-zero one-hot (per `onehot_nullable`) |
| Core categorical one-hots | 21 | same |
| Conditional categorical one-hots | 26 | same; parent-child skip preserved as all-zero one-hots |
| NIC section one-hot | 21 | same |

No ordinal-encoded feature is present. The one historically-ordinal candidate (b2i214 years band) was excluded per Stage 4 Phase 1 §E (not alongside continuous tenure).

#### 3.2 Feature-family weighting alternatives (W1 and W2)

Per `reports/clustering/stage5_feature_weighting_design.md`:

- **W1 (default) — unweighted.** Every column has weight 1.0.
- **W2 — family-normalised L2.** Weight each column by `1 / sqrt(k_family)` where `k_family` is the count in its family, so each family contributes ~1 unit of L2 variance:

| Family | k | Per-column weight (W2) |
|---|---:|---:|
| Continuous | 11 | 1/√11 ≈ 0.302 |
| Ownership one-hot | 7 | 1/√7 ≈ 0.378 |
| `is_exporter` | 1 | 1.0 |
| Core categorical | 21 | 1/√21 ≈ 0.218 |
| Conditional categorical | 26 | 1/√26 ≈ 0.196 |
| NIC section | 21 | 1/√21 ≈ 0.218 |

Stage 5 is expected to compare W1 and W2 experimentally; neither is pre-registered as correct. The authorization explicitly instructs not to adopt W2 without evaluation.

#### 3.3 Guarding against one-hot dominance

Three mechanisms described in the design, all applied at distance-computation time (not by rewriting the matrix):

1. **W2 weighting** (above): equalises per-family L2 contribution.
2. **Gower distance** (for mixed-data specifically): handles numeric vs categorical as different types (Manhattan on normalised numeric; Hamming on categorical, averaged separately). Internally balances the two blocks per-feature, so adding more categorical columns does NOT inflate the categorical block's distance contribution linearly.
3. **Within-family column pruning** (for a W1 run): a Stage 5 experiment can measure per-family within-cluster SS and drop a family whose contribution is dominant without interpretive value.

#### 3.4 Gower distance — missing-distance policy

The Gower distance between two establishments on feature `j`:

- **Numeric j:** if both values observed → `|x_i - x_j| / range(x)`; if either missing → **excluded** from this pair's distance (not treated as 0).
- **Categorical j:** if both observed → `1 if mismatch else 0`; if either missing → **excluded**.
- The pair's final Gower distance = mean of defined per-feature distances ÷ count of defined features.

#### 3.5 Minimum valid feature overlap safeguard

Two establishments with very different NaN patterns (e.g., non-market with NaN on GVA, market with NaN on NVA) could in principle have their distance computed over only a small overlap. The design requires a **minimum overlap threshold** per pair:

- Threshold: at least **max(10, 0.2 × d)** features must be non-null on BOTH sides, where `d = 87`. Pairs below the threshold are flagged as "undefined distance" and are excluded from clustering (they become singleton candidates handled post-hoc).

This threshold is documented but not yet executed; Stage 5 will validate per-sample distribution of overlap counts and tune if needed.

#### 3.6 Computational feasibility limits

Per `reports/clustering/stage5_experimental_feasibility.md` §4:

- Full-population pairwise Gower distance is **infeasible** on this host (≈ 1 TB float32).
- Stratified samples up to **n = 20,000** (stratified by `nic_section_letter`) are feasible (≈ 1.6 GB).
- Hierarchical Ward on CORE_6 sample is feasible up to **n = 10,000**.

#### 3.7 Implementation validation requirement

The Gower implementation used (e.g., `gower` Python package or custom NumPy) **must be validated** before any Stage 5 run, with specific tests:

- Unit distance between known-identical pairs = 0.
- Unit distance between two deliberately-different pairs across feature types = 1.
- NaN propagation: pair with one side fully NaN → distance undefined, not 0 or 1.
- Memory footprint of a 20k × 20k distance matrix within host envelope.

If no suitable NaN-aware Gower implementation passes these tests on this host, the mixed-data experiment falls back to **MiniBatch K-Means on the candidate matrix with NaN rows filtered per experiment**, with the filter rule documented alongside the experiment.

### 4. Data and feature exclusions (default exclusion list)

Explicitly excluded from any clustering matrix:

| Category | Columns | Rule |
|---|---|---|
| Composite identifiers | `fsu`, `segno`, `sss`, `estno` | CLAUDE Rule 3-4 |
| Survey weight | `mlt` (and `survey_weight_mlt` in Profiles) | Rule 9 |
| Sensitive / held-out | `b2i204`, `b2i205`, `b2i206`, `b2i207` | Rule 14 |
| Cleaning diagnostic flags (6 added to Cleaned Profiles) | `has_registration_type_response`, `b2i215_year_validity`, `receipts_below_operating_expenses`, `reported_zero_receipts`, `has_negative_market_gva`, `extreme_receipts_review_required` | Interpretive-only per authorization §B |
| Survey-response completeness indicators | All `l<n>_record_present` / `l<n>_record_count` | Audit-only |
| `extreme_receipts_review_required` | — | Already covered above; explicit exclusion |
| Specialist-only feature families | `net_value_added_non_market_rs`, `fixed_assets_land_net_additions_rs`, compensation sub-components, loan interest / source count, Block 11.1 (empty) | Clustered separately in Strategy-C specialist experiments only |
| Redundant activity representations | 14 raw activity flags AND 5 activity groups together with NIC section 21 | Keep NIC section as primary sector representation; omit groups + raw flags from clustering matrices (Stage 4 Phase 2 decision) |

The 6 cleaning diagnostic flags remain available in `SchemeMatch_Cleaned_Enterprise_Profiles_v1.{parquet,csv}` for interpretation, audit, and post-hoc cluster-profile labelling, but they **do not enter** any clustering matrix by default.

### 5. Outlier and unusual-value policy

Preserved verbatim from authorization §C and Rule 8:

| Observation | Status in all proposed matrices |
|---|---|
| ₹204.1 billion receipts (fsu=89577 / segno=9 / sss=08 / estno=001) | **Preserved byte-for-byte**; carries `extreme_receipts_review_required = True`; **not** in the clustering matrix as a feature but **remains as a row** (its CORE_6 numerical values are included in the K-Means matrix if they pass the complete-case filter) |
| 280 negative market GVA observations | **Preserved**; captured by signed_log1p; retained in K-Means cohort |
| 13 negative fixed-asset net additions | **Preserved**; captured by signed_log1p; the column itself is excluded from the CORE_6 K-Means matrix per §2.4 but preserved in the 87-col mixed-data matrix |
| 36,796 reported zero receipts | **Preserved**; `log1p(0) = 0` flows through |

**No clipping, no winsorization, no deletion, no zero-fill, no unapproved imputation.**

### 5.1 Planned sensitivity analysis for the ₹204.1B record (NOT executed)

After the primary K-Means run (planned for Stage 5), a sensitivity run with this single row excluded compares cluster membership stability. Experiment design:

- Primary run: K-Means on 667,520 × 6 CORE_6 cohort (seed = 20261109, k ∈ {4,6,8,10,12}).
- Sensitivity run: K-Means on 667,519 × 6 (same cohort minus the flagged row), same seeds and k sweep.
- Metric: Jaccard overlap of cluster assignments for the 667,519 common rows between primary and sensitivity.
- Decision: if overlap > 0.98 on the chosen k, the primary run is deemed robust to the single extreme observation. Otherwise flag for domain review.

### 6. Survey-weight treatment

| Purpose | Use of `mlt` | Caveat |
|---|---|---|
| Unweighted feature-space clustering | **mlt not used.** Every establishment contributes with weight 1 to the distance computation and the centroid update. | — |
| Weighted segment profiling (POST-clustering) | Within each cluster, compute `mlt`-weighted mean / median / proportion for population-interpretation-friendly profiles. | A simple `mlt` multiplier is NOT a design-based variance estimator. Confidence intervals must use a survey-design-aware method (e.g., `statsmodels.stats.weightstats` / `survey` package) accounting for stratification and FSU clustering. Rule 11. |
| Population totals / proportions outside clustering | `mlt`-weighted estimators with the caveat above. | — |

**`mlt` is NOT in any clustering matrix** (identity-row or distance-column). Rule 9 enforced.

### 7. Planned future artefacts (NOT created by this document)

#### 7.1 `data/processed/preprocessing/SchemeMatch_Clustering_Matrix_KMeans_v1.parquet`

| Property | Value |
|---|---|
| Intended cohort | CORE_6 complete-case; **~667,520 rows** (confirmed by Stage 5A feasibility; final number depends on the complete-case filter at generation time) |
| Features | 6 columns listed in §2.1 |
| Missingness policy | **zero NaN** by construction (complete-case filter); every retained row has all 6 features |
| Dtype | double (float64) for all 6 scaled columns |
| Row alignment | **sequential 0-based `row_id`** aligned to a separate Entity Key file `SchemeMatch_KMeans_Entity_Key_v1.csv` (the matrix itself carries no identifier) |
| Metadata handling | `mlt`, composite key, sensitive fields, diagnostic flags — all excluded |
| Validation requirements | 712,651 → 667,520 row count; 6 columns exact names; no NaN; median ≈ 0 on each column after scaling (already fitted in Phase 2); Entity Key length matches matrix |

#### 7.2 `data/processed/preprocessing/SchemeMatch_Clustering_Matrix_MixedData_v1.parquet`

| Property | Value |
|---|---|
| Intended cohort | Full L2 population: **712,651 rows** |
| Features | 87 columns, equal to the existing candidate matrix |
| Missingness policy | **NaN preserved** per Rule 7 (the matrix itself is a copy / reference of the existing candidate matrix; Gower distance handles NaN per §3.4) |
| Dtype | per Stage 4 Phase 2 (double for 11 continuous; Int8 for 76 binary/one-hot) |
| Row alignment | matches existing Entity Key `SchemeMatch_Entity_Key_v1.csv` |
| Metadata handling | identifiers in a separate entity-key file, `mlt` not included |
| Validation requirements | identical to Stage 4 Phase 2 contract tests; no new generation implies no new tests until actually built |

**Both of these files are described, not created.** The Stage 4 Phase 2 matrices on disk remain the canonical source.

### 8. Experiment readiness and approval gates

| Status | Items |
|---|---|
| **Approved and on disk** | Canonical Stage 2.2 master; Enterprise Profiles v1; Clustering Matrix v1 (87-col); Cleaned Enterprise Profiles v1; Entity Key v1; feature manifest; scaler params; all Stage 2 / 2.1 / 2.2 / 3 / 4 Phase 2 contract tests (147 total) |
| **Proposed but not implemented** | K-Means CORE_6 complete-case matrix (§2); Mixed-data full-cohort matrix handling design (§3); selection-bias assessment protocol (§2.3); Gower-implementation validation (§3.7); sensitivity analysis for the ₹204.1B record (§5.1); Stage 5 clustering experiment plan |
| **Still requires your approval** | Generation of the two planned algorithm-specific matrices; execution of the cohort bias assessment; execution of any Stage 5 experiment (K-Means, MiniBatch K-Means, K-Prototypes, HDBSCAN, hierarchical sample runs) |

Previously proposed Stage 5 experiment design (from `reports/clustering/stage5_experimental_feasibility.md` and `stage5_algorithm_comparison.md`) is incorporated by reference as a future plan. **No Stage 5 run is executed.**

---

## PART C — Validation and integrity

- **Part A 6-cell cross-tab** verified: cells sum to 712,651 exactly. Zero "parent-missing" rows; zero "parent-2-with-child" anomalies. Derived fields are bit-exact against recomputation.
- **Part B document** saved at: `reports/preprocessing/updated_preprocessing_design_v1.md`.
- **No approved artefact modified** by this design document:

  | Artefact | SHA-256 (first 16) | Status |
  |---|---|---|
  | Canonical Stage 2.2 master | `6730bb63a11807a0` | unchanged |
  | Enterprise Profiles v1 | `4872aaa22d90d44c` | unchanged |
  | Clustering Matrix v1 (87-col) | `069d9935a4e5ccc4` | unchanged |
  | Cleaned Enterprise Profiles v1 | `f4ca86f64b938c46` | unchanged |
  | Raw ASUSE CSVs | per baseline | 16/16 SHA-match |

- **Light integrity:** Phase 2 Part A read-only queries against the canonical master and cleaned profile; no writes outside this single markdown file.

## Stopping point

This document is complete. **No matrix generated. No clustering fitted. No cluster label assigned. Stage 5 remains on hold.**

Awaiting your explicit approval before:
1. Generating `SchemeMatch_Clustering_Matrix_KMeans_v1.parquet`.
2. Generating `SchemeMatch_Clustering_Matrix_MixedData_v1.parquet` (or deciding whether to reuse the existing 87-col candidate matrix in its place).
3. Running the selection-bias assessment protocol.
4. Validating any Gower implementation.
5. Executing any Stage 5 clustering experiment.
