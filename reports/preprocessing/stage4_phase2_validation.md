# Stage 4 Phase 2 — Implementation and Validation Report

**Date (local):** 2026-11-09.
**Authorization basis:** Phase 1 decisions letter (2026-11-09), implementing §§A-I.
**Canonical dataset (unchanged):** `data/processed/master_establishment.parquet` — 712,651 × 200. SHA-256 verified pre/post: `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4`.

## 1. Five candidate feature matrices (new, no mutation of canonical)

All under `data/processed/feature_selection/`.

| # | Matrix | Path | Shape | Purpose |
|---|---|---|---|---|
| 1 | **general-population** | `candidate_matrix_general.parquet` | **712,651 × 111** | Initial clustering candidates (universal / near-universal features) |
| 2 | HWE compensation | `candidate_matrix_hwe_compensation.parquet` | 712,651 × 9 | Compensation-focused view for hired-worker establishments |
| 3 | Detailed ICT | `candidate_matrix_ict_detailed.parquet` | 712,651 × 26 | 22 L15 digitalization indicators preserved as `{True, False, NA}` |
| 4 | Loans | `candidate_matrix_loans.parquet` | 712,651 × 8 | Borrower-subset features |
| 5 | Non-market | `candidate_matrix_non_market.parquet` | 712,651 × 9 | NVA and emoluments for the 4,474 non-market establishments |

Each matrix preserves `KEY = (fsu, segno, sss, estno)` as `string` dtype, with the full L2 key set and NaN semantics preserved.

## 2. Row-by-row register

`reports/feature_selection/feature_register_final.csv` — **143 rows** (every non-key column across all 5 matrices, with origin, transform, and unit). This is the authoritative Phase 2 feature list.

## 3. General-population matrix — exact feature list (111 cols total)

### 3.1 Composite key (4)
- `fsu`, `segno`, `sss`, `estno` (string; lineage, not clustering features)

### 3.2 Numerical core and conditional (12)

| Column | Origin | Transform | Non-null | NaN | Why |
|---|---|---|---:|---:|---|
| `opex_total_rs_log1p` | `opex_total_rs` | log1p | 694,236 | 18,415 | heavy right skew (153.0 raw); log1p standard |
| `receipts_component_sum_rs_log1p` | `receipts_component_sum_rs` | log1p | 712,651 | 0 | universal; skew 838 |
| `gross_value_added_market_rs_signedlog` | `gross_value_added_market_rs` | signed_log1p | 708,177 | 4,474 | 280 legitimate loss observations preserved |
| `employment_total_headcount_log1p` | `employment_total_headcount` | log1p | 712,651 | 0 | universal; skew 143 |
| `fixed_assets_owned_market_value_rs_log1p` | `fixed_assets_owned_market_value_rs` | log1p | 699,189 | 13,462 | near-universal size indicator |
| `tenure_years_raw` | `tenure_under_current_owner_at_location` | identity | 710,483 | 2,168 | raw years for comparison |
| `tenure_years_sqrt` | `tenure_under_current_owner_at_location` | sqrt | 710,483 | 2,168 | mild-skew alternative |
| `fixed_assets_hired_market_value_rs_log1p` | `fixed_assets_hired_market_value_rs` | log1p | 168,959 | 543,692 | conditional; hired-asset subpop |
| `fixed_assets_net_additions_owned_rs_signedlog` | `fixed_assets_net_additions_owned_rs` | signed_log1p | 144,646 | 568,005 | 13 negative values (disposals) preserved |
| `count_other_activities_log1p` | `b2i208` | log1p | 678,244 | 34,407 | count of auxiliary activities |
| `months_operated_raw` | `b2i217` | identity | 712,651 | 0 | months per 365-day period |
| `hours_per_day_raw` | `b2i218` | identity | 712,651 | 0 | hours operated |

### 3.3 Structural derived (8)

| Column | Origin | Transform |
|---|---|---|
| `ownership_PROPRIETARY` … `ownership_OTHER` (7 cols) | `ownership_form` (gender-neutral) | one-hot |
| `is_exporter` | `is_exporter` (nullable boolean) | → Int8 {0,1,NaN} |

Rule 13: raw `b2i204` is **not** in any matrix; `ownership_form` is the clustering-safe derivative.

### 3.4 Core categorical one-hots (19 cols from 9 variables)

| Source | Levels | Cols |
|---|---|---:|
| `b2i201` (mixed activity) | 2 | 2 |
| `b2i209` (non-profit status) | 3 | 3 |
| `b2i211` (banking access) | 3 | 3 |
| `b2i213` (HWE vs own-account) | 2 | 2 |
| `b2i216` (nature of operation) | 3 | 3 |
| `b2i219` (audited books) | 2 | 2 |
| `b2i222` (computer use) | 2 | 2 |
| `b2i223` (internet use) | 2 | 2 |
| `b2i227` (any registration) | 2 | 2 |

### 3.5 Conditional categorical (parent-child skip preserved)

| Source | Levels | Notes |
|---|---|---|
| `b2i210` (NPISH, skip parent `b2i209==1`) | 2 → 2 cols | all-zero one-hot where skipped |
| `b2i212` (location of establishment) | 6 → 6 cols | 1-6, verified in raw |
| `b2i228` … `b2i233` (6 registration types) | 3 each → 18 cols | ~58% NaN per Vol II skip logic |

### 3.6 NIC-2008 section (one-hot A-U, derived from `b2i202a`)

`nic_section_A` … `nic_section_U` plus `nic_section_UNKNOWN` where applicable.

- Mapping uses the **official NIC-2008 2-digit-division → alphabetical-section crosswalk** (see `src/schememmatch/nic_sections.py` for the full table and `NIC_SECTION_LABEL` for section names).
- 72 raw 2-digit codes collapse to the standard 21 sections; `UNKNOWN` appears only for null / out-of-range.
- `b2i202b` (5-digit NIC), `b2i203a` (minor 2-digit), `b2i203b` (minor 5-digit) are **excluded** from the matrix per §F; preserved in the canonical master for lineage.

### 3.7 Activity groups and raw flags (19 cols)

- **5 multi-hot groups** (`activity_group_manufacturing`, `_trade`, `_transport_logistics`, `_accommodation_food`, `_other_services`). An establishment that reports multiple Vol II activities gets 1 in every applicable group.
- **14 raw flags** (`activity_flag_i251` … `activity_flag_i264`) preserved for traceability as per authorization §H.

Crosswalk (documented in `src/schememmatch/activity_groups.py`):

| Group | Contributing Vol II items |
|---|---|
| manufacturing | 251 |
| trade | 252 |
| transport_logistics | 253, 254, 255 |
| accommodation_food | 256 |
| other_services | 257, 258, 259, 260, 261, 262, 263, 264 |

### 3.8 EXCLUDED from the general matrix (held for conditional views or later)

- `b2i204` (gender-embedded raw ownership); `b2i207` (social group) — Rule 14
- `b2i205` (education), `b2i206` (training) — sensitive-borderline; later owner-context view
- `b2i214` (years band) — alternative tenure representation not alongside continuous tenure
- `b2c224` — authorization correction; **not geographic**, is "operational-problem indicator"; needs further skip-logic validation
- `nssreg`, `dist` — geographic profiling, downstream scheme matching (per §G)
- `b2i202b`, `b2i203a`, `b2i203b` — high-cardinality NIC codes excluded per §F
- `fixed_assets_rent_payable_hired_rs` — opex overlap (§A)
- `outstanding_loan_total_rs` — low coverage; conditional loan view
- `compensation_total_rs` — HWE compensation view
- `net_value_added_non_market_rs` — non-market view
- `fixed_assets_land_net_additions_rs` — low coverage (0.86%)
- `taxes_on_production_rs` — still REVIEW
- All audit columns, record-presence booleans, L12 Block 11.1 features

## 4. Conditional views

### 4.1 HWE compensation (712,651 × 9)

- Composite key (4) + `compensation_total_rs_log1p`, `compensation_cash_kind_rs_log1p`, `compensation_social_security_rs_log1p`, `compensation_welfare_rs_log1p`, `is_hired_worker_establishment` (from `b2i213==1`).
- 196,650 non-null on compensation_total_rs (27.6%); the rest NaN, not zero.

### 4.2 Detailed ICT (712,651 × 26)

- Composite key + 22 ICT indicators as **nullable Int8** (`{0, 1, NaN}`) — no "NA → False" coercion.
- 321,855 L15 reporters (45.2%); the rest NaN across all 22 ICT cols.

### 4.3 Loans (712,651 × 8)

- Composite key + log1p of outstanding total / interest / source count + `loans_collateral_free_or_subsidized_any` (Int8).
- 74,241 outstanding-loan reporters (10.4%); rest NaN.

### 4.4 Non-market (712,651 × 9)

- Composite key + `is_non_market` (`b2i209==1 OR b2i202b==70100`) + log1p / signed-log of the 4 non-market items.
- 4,474 non-market reporters (0.6%); rest NaN.

## 5. Preprocessing specifications

### 5.1 Numerical transforms used

| Transform | Where | NaN handling |
|---|---|---|
| `log1p(x)` | non-negative monetary & counts | NaN propagates |
| `sign(x) * log1p(|x|)` (signed_log1p) | GVA, net asset additions (legitimate negatives) | NaN propagates |
| `sqrt(x)` | tenure alternative only | NaN propagates |
| `identity` | months_operated, hours_per_day, tenure_raw | NaN propagates |

`log1p_nonneg` asserts at fit time that **no non-null value is strictly negative**. The caller must select `signed_log1p` when negatives are legitimate.

### 5.2 Categorical encodings used

| Encoding | Where | NaN handling |
|---|---|---|
| **One-hot** (fixed category list) | nominal categoricals (b2i201, 209, 211, 213, 216, 219, 222, 223, 227, 210, 212, 228-233), ownership_form, NIC section | NaN input → all-zero one-hot row (no synthetic `_missing` column) |
| **Multi-hot** | activity groups (5 groups from 14 flags) | NaN only where ALL contributing flags were null |
| **Binary 0/1** (Int8) | is_exporter, ICT flags, activity_flag_*, loans_collateral_free_or_subsidized_any, is_hired_worker_establishment, is_non_market | NaN preserved as pd.NA (stored as Int8) |

Rule 12 (never label-encode nominal): zero `LabelEncoder` / `OrdinalEncoder` calls anywhere in Phase 2. One-hot throughout; the one documented ordinal (tenure band `b2i214`) is not in the general matrix.

### 5.3 Missing-value strategy

Per authorization §I and Rule 7:

- **No auto-imputation** anywhere.
- **No zero-fill** of loans, assets, inventory, or expenditure NaN.
- Parent-child skip logic preserved (verified on b2i210 which inherits skip from b2i209).
- For stock/flow and market/non-market partitions, the missing side stays NaN; the partition is signalled by the existence-of-non-null-values pattern, not by a synthetic flag.

### 5.4 Fitted state and reproducibility

- All transforms are **deterministic and parameterless** at this stage (no fitted scalers, no imputers). Nothing to serialise.
- If Stage 5 later chooses StandardScaler / RobustScaler, it will do so on the subset actually used for clustering and will **persist the fit** for reproducibility.

## 6. Validation results

### 6.1 Structural integrity (every matrix)

| Matrix | Rows | Cols | Key set == L2 | Symmetric diff | Duplicate keys | Key dtype string |
|---|---:|---:|---|---:|---:|---|
| general | 712,651 | 111 | True | 0 | 0 | True |
| hwe_comp | 712,651 | 9 | True | 0 | 0 | True |
| ict_detailed | 712,651 | 26 | True | 0 | 0 | True |
| loans | 712,651 | 8 | True | 0 | 0 | True |
| non_market | 712,651 | 9 | True | 0 | 0 | True |

### 6.2 Canonical master SHA

Pre-Phase-2 SHA: `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4`
Post-Phase-2 SHA: `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4` (unchanged)

### 6.3 Transform correctness (pytest)

- `test_s4p2_04_opex_log1p_matches_master` — log1p recomputed from raw matches matrix exactly (NaN-aware). **PASS**
- `test_s4p2_05_gva_signedlog_preserves_sign` — 280 negative GVA rows preserved with sign. **PASS**
- `test_s4p2_06_tenure_both_variants_present` — raw and sqrt coexist. **PASS**

### 6.4 Rule 7 (no zero-fill)

- `test_s4p2_07` — `fixed_assets_hired_market_value_rs_log1p` null count > 500,000. **PASS**
- `test_s4p2_08` — `compensation_total_rs_log1p` null count > 400,000. **PASS**
- `test_s4p2_09` — `outstanding_loan_total_rs_log1p` null count > 500,000. **PASS**

### 6.5 ICT handling (never NA → False)

- `test_s4p2_11_ict_binary_dtypes_preserve_nan` — all ICT cols are nullable Int8. **PASS**

### 6.6 Preprocessing unit tests

- `test_s4p2_u01_log1p_refuses_negatives` — `log1p_nonneg` raises on negatives. **PASS**
- `test_s4p2_u02_signed_log1p_preserves_sign` — sign preservation. **PASS**
- `test_s4p2_u03_onehot_nan_becomes_all_zero` — NaN input → all-zero one-hot. **PASS**

### 6.7 NIC and activity-group tests

- Spot-check NIC crosswalk: `14 → C`, `47 → G`, `55 → I`, `85 → P`, `99 → U`. **PASS**
- 5 activity groups + 14 raw flags all present. **PASS**

### 6.8 Full-suite status

```
D:\Unsupervised\.venv\Scripts\python.exe -m pytest tests -q
100 passed in 126.74s
```

| Suite | Count | Status |
|---|---:|---|
| Stage 2 contracts | 25 | PASS |
| Stage 3 validation | 14 | PASS |
| Stage 2.1 contracts | 16 | PASS |
| Stage 2.2 contracts | 14 | PASS |
| **Stage 4 Phase 2 contracts** | **31** | **PASS** |
| **Total** | **100** | **PASS** |

## 7. Lineage documentation

Produced by `scripts/build_phase2_validation.py`:

- `reports/feature_selection/feature_register_final.csv` — 143 rows: `(matrix, column, origin, transform, unit)`
- `reports/preprocessing/matrix_schemas.csv` — per (matrix, column): arrow dtype, null count, pct missing, present count

Every derived column has its origin, transform, and unit traceable to Vol II through the Stage 2 / 2.1 / 2.2 feature dictionary chain (`reports/integration/stage2_feature_dictionary.md`, `stage2_1_feature_lineage.md`, `stage2_2_correction_report.md`).

## 8. Guardrails honoured

- Canonical Stage 2.2 master **unchanged** (SHA verified).
- No ASUSE CSVs modified.
- No clustering, dimensionality reduction, or model evaluation.
- No auto-imputation; no zero-fill of missing loans / assets / compensation.
- Rule 14 enforced: `b2i204`, `b2i207`, `b2i205`, `b2i206` excluded from the clustering matrix.
- Rule 12 enforced: no label encoding of nominal codes.
- All outputs on D: drive.

## 9. Stopping point honoured

- Phase 2 deliverables are in place and validated.
- **Stage 5 (clustering experiments) has not started.**
- Awaiting your explicit review of Phase 2 before Stage 5 is authorized.
