# Stage 4D — Preprocessing Design (Phase 1 proposal)

**Date (local):** 2026-11-09.
**Status:** proposal for user approval. **No transformation, encoding, scaling, or imputation has been executed.**
**Design input:** `reports/feature_selection/feature_selection_report.md` + supporting CSVs.

This document defines, per feature family, the preprocessing steps that will run **only after Phase 1 is approved**. Every step cites the CLAUDE.md rule it respects.

## Design principles

1. **Preserve distinct NaN semantics.** Each of {reported-zero, reported-value, not-applicable, not-recorded, structurally-missing} remains distinguishable (Rule 6-7).
2. **Preserve outliers at Phase 1.** No clipping or winsorizing (Rule 8). If an outlier-robust scaler is later needed, pick one that doesn't delete data.
3. **Never label-encode nominal.** One-hot for nominal; documented ordinal encoding only where Vol II defines an order (Rule 12).
4. **Never scale before groups are understood.** Scaling parameters are fit on the train subset of each feature, and are recorded for reproducibility (Rule 17).
5. **Never silently zero-fill loans, assets, or expenditure NaN** (Rule 7). Only an explicit, documented missingness strategy per family is allowed.
6. **mlt stays out of the clustering distance** (Rule 9).

## 1. Numerical transformations

### 1.1 Monetary rupee variables (non-negative)

**Transformation:** `log1p(x) = ln(1 + x)`.

Columns and rationale (quantiles in `reports/feature_selection/numerical_quality.csv`):

| Column | Skew (raw) | Zeros | Transform | Notes |
|---|---:|---:|---|---|
| `opex_total_rs` | 153.0 | 0 | log1p | universal reporters; 0 zero values observed |
| `receipts_component_sum_rs` | 837.9 | 36,796 | log1p | 36k legitimate zeros are preserved (ln(1)=0) |
| `compensation_total_rs` | 252.0 | 0 | log1p | 72.4% NaN preserved on the 515,901 non-payroll rows |
| `fixed_assets_owned_market_value_rs` | 578.9 | 0 | log1p | universal signal |
| `fixed_assets_hired_market_value_rs` | 62.2 | 23 | log1p | 23 legitimate zeros |
| `fixed_assets_rent_payable_hired_rs` | 61.2 | 2,157 | log1p | flow value |
| `outstanding_loan_total_rs` | 157.9 | 2 | log1p | borrower subset signal |

Verification after transform: skew should fall into roughly [−1, +2] for each family member. Any residual skew > 2 flagged for review (no further transforms without approval).

### 1.2 Monetary rupee variables with legitimate negatives

**Transformation:** signed log: `sgn(x) · ln(1 + |x|)`.

| Column | Negatives | Example use | Transform |
|---|---:|---|---|
| `gross_value_added_market_rs` | 280 (losses on 708,177 reporters) | preserve direction of loss | signed_log |
| `fixed_assets_net_additions_owned_rs` | 13 (disposals) | preserve direction of net outflow | signed_log |

### 1.3 Counts (right-skewed, non-negative integer)

**Transformation:** `log1p` (same as monetary).

| Column | Skew | Transform |
|---|---:|---|
| `employment_total_headcount` | 142.7 | log1p |
| `loans_source_count` (if INCLUDED post-§5.4 review) | small | log1p (or leave as-is) |

### 1.4 Bounded, mildly-skewed

| Column | Skew | Transform | Rationale |
|---|---:|---|---|
| `tenure_under_current_owner_at_location` | 1.89 | **sqrt** | Bounded [0, 125]; log1p overly compresses older establishments; sqrt gives a gentler shape |

### 1.5 Percentage / ratio features (if INCLUDED post-review)

`pct_block7_761..764`, `pct_receipts_761..764`: already bounded 0-100. Use **no transform**; keep as-is (identity). These are not rupees and must not be log-transformed.

### 1.6 Scaler selection — after transforms

Candidates to evaluate on the transformed values (decision in Phase 2):

- **StandardScaler** — zero-mean, unit-variance. Appropriate if post-transform distributions are approximately Gaussian.
- **RobustScaler** — subtract median, divide by IQR. Preferred when residual skew remains (likely for the heavier-tailed monetary features even after log).
- **MinMaxScaler** — not recommended because extreme single outliers compress the bulk into a tiny range.

**Rule 8:** scaling never removes outliers. Scaling parameters are fit ONLY on non-null values; NaN propagates (not imputed).

## 2. Categorical encoding

### 2.1 Binary / boolean (keep as-is)

22 ICT features + `is_exporter` + `b2i201` / `b2i210` / `b2i219` / `b2i222` / `b2i223` / `b2i228` / `b2i230` / `b2i219` (if included).

Representation in candidate matrix: numeric `{0.0, 1.0}` with NaN for null. **No imputation.**

### 2.2 Ordinal with documented order

| Column | Documented order (Vol II) | Encoding |
|---|---|---|
| `ownership_form` | PROPRIETARY < PARTNERSHIP_SAME_HOUSEHOLD < PARTNERSHIP_OTHER_HOUSEHOLDS < SHG < COOPERATIVE < SOCIETY_TRUST_ASSOCIATION < OTHER | **NOT ordinal** — these are nominal types. Use **one-hot** (7 columns). |
| `b2i214` | years of operation bands 1 (<1y) < 2 (1-3y) < 3 (>3y) < 4 (unknown) | ordinal encode 1-4 (document that "unknown" is last) |

(`ownership_form` is nominal despite being a derived category — ordering by "legal formality" is editorial, not mandated.)

### 2.3 Nominal, low-moderate cardinality

**Encoding:** one-hot.

Columns (subject to §5.5 selection decisions):
`b2i201`, `b2i209`, `b2i210`, `b2i211`, `b2i212`, `b2i213`, `b2i216`, `b2i219`, `b2i222`, `b2i223`, `b2i228`, `b2i229`, `b2i230`, `b2i227`.

Expected column expansion: 2-6 new boolean columns per source column (≈30-40 one-hot columns total).

### 2.4 Nominal, high cardinality — propose domain grouping

| Column | Raw cardinality | Proposal |
|---|---:|---|
| `b2i202a` (NIC 2-digit major activity) | ~50 | Group to **NIC 1-digit sections** (18 sections per NIC-2008). Expands to ~18 one-hot columns. |
| `b2i202b` (NIC 5-digit) | hundreds | **EXCLUDE** entirely |
| `b2i203a`, `b2i203b` (minor activity) | similar | **EXCLUDE** entirely |
| `b2c224` (state/UT code) | 36 | Group to **NSS 6 zones** (North / Central / East / Northeast / West / South) via a static Vol II / NSS lookup. Expands to 6 one-hot columns. |
| `b2pt1i251..b2pt1i264` (14 activity flags) | binary each | Group into **5 economic sectors** (Manufacturing & non-captive power / Trade / Transport & logistics / Services / Other) via Vol II p.20 mapping. Expands to 5 boolean indicators + we preserve the raw 14 separately for audit. |

The grouping lookup tables will live in `src/schememmatch/encoding_lookups.py` so they are source-controlled and reproducible.

### 2.5 Rare-category handling

Threshold: category frequency < 0.5% of present observations for the feature. Default: keep rare categories (not collapsed) at Phase 2. If a specific categorical shows pathological rare-category dominance (e.g. 80% in one bucket, 19% in "Other"), we flag for an explicit user decision; we do not collapse silently.

## 3. Missingness strategy

### 3.1 Family-specific policy (NO auto-imputation)

| Family | Policy |
|---|---|
| L5 opex | NaN = establishment did not report this expense line. No imputation. Record the presence in a **missingness-indicator boolean** only if a Phase 2 analysis shows that's materially predictive (user decision required). |
| L6 receipts | ~100% coverage; NaN is rare and represents true absence. No imputation. |
| L7 other receipts | 84.4% NaN is structural (no rental/grant/interest income). No imputation. |
| L8 GVA/NVA | Market vs non-market sub-populations are inherently NaN on the other side. Handle via **sub-population masks**, not imputation. |
| L9 employment | ~100% coverage. NaN rare; no imputation. |
| L10 compensation | 72.4% NaN = no paid-worker payroll (own-account enterprises, etc.). Rule 7 absolute: **NaN, never zero**. |
| L11 fixed assets | Rule 7 absolute: **NaN, never zero**. Headline uses `prefer 1019 / fallback components` already (Stage 2.1). |
| L12 loans | Rule 7 absolute: **NaN, never zero**. 89.6% NaN = no reported outstanding loan. Keep NaN. |
| L15 ICT | 54.8% of rows have NaN on all ICT features = no ICT questionnaire answered (likely skip-logic). NaN preserved. |

### 3.2 Representation in the candidate matrix

- Numerical columns: NaN stays as NaN (IEEE-754 `nan`). Any sklearn step that cannot tolerate NaN must be either (a) replaced with one that can, or (b) applied only to non-null subsets with explicit documentation.
- Categorical one-hot: a NaN source produces all-zero one-hot (no "indicator for missing" unless a feature-family rule above explicitly adds one).

### 3.3 Missingness-indicator features (reserved for later, not Phase 1)

For families where NaN carries semantic weight (loans, fixed assets, compensation), the **presence booleans** (`l<n>_record_present`) already encode "establishment reported this block". These are **EXCLUDE** from the clustering matrix by default (they would be collinear with the "all-NaN block" pattern), but Phase 2 may propose a single derived boolean `has_outstanding_loan` / `has_hired_assets` etc. for the subset under study. User decision.

## 4. Financial-variables specific rules

### 4.1 No duplication of totals and components

The clustering matrix uses **headline totals only**:

- `gross_value_added_market_rs` instead of `output_market_rs` + `intermediate_consumption_market_rs`.
- `compensation_total_rs` instead of `_cash_kind_rs` + `_social_security_rs` + `_welfare_rs`.
- `employment_total_headcount` instead of per-class worker counts.
- `fixed_assets_owned_market_value_rs` instead of per-category items (but hired MV, net additions, rent payable are kept as **different concepts**, not duplicates).

### 4.2 Preserve economically meaningful negatives

GVA losses and net-asset-disposal flows are kept with their sign via signed log. No absolute-value or clipping.

### 4.3 Extreme-value handling

- At Phase 1: no clipping, no deletion; extreme values flagged in `numerical_quality.csv` (`n_outliers_hi` column).
- At Phase 2: scaler choice (RobustScaler preferred when extreme tails persist) absorbs outliers without removing them.
- At Phase 3+ (clustering): algorithm choice (K-prototypes, HDBSCAN density-based) will determine robustness; outliers become their own cluster or noise, not deletion.

## 5. Reproducibility

- All transformations are **implemented as a single sklearn-compatible Pipeline** in `src/schememmatch/preprocessing.py` (Phase 2).
- Pipeline fit happens on the Stage 2.2 canonical master; fitted parameters serialised to `data/processed/preprocessing/pipeline.joblib`.
- Random seed documented; no transformation uses randomness except any shuffled sub-sampling (which will be seeded).
- The Phase 2 output file: `data/processed/preprocessing/feature_matrix.parquet` — a NEW file, never overwriting the canonical master.

## 6. What Phase 2 will do (after your approval)

1. Apply the transformations and encodings from §§1-4 to produce the candidate feature matrix.
2. Save matrix + schema + fitted preprocessor state.
3. Validate: dtype map, row count = 712,651, column names, per-column non-null count, NaN preservation, no new auto-filled zeros.
4. Produce `reports/preprocessing/stage4_phase2_validation.md`.
5. New regression tests in `tests/test_stage4_preprocessing.py`.
6. Does **NOT** run clustering, feature-importance scoring, or model evaluation.

## 7. Stopping point honoured

- No transformation, encoding, scaling, imputation, or matrix construction executed in Phase 1.
- No modification to the canonical Stage 2.2 master.
- Stage 4 Phase 2 blocked pending your explicit approval of Phase 1 decisions.
