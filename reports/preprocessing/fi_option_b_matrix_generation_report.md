# FI Option B Matrix v1 — Generation Report

**Date (local):** 2026-11-09.
**Status:** **Matrix generated, no clustering fitted.** Approved per user authorization 2026-11-09 for Option B matrix generation ONLY.
**Script:** `scripts/generate_fi_option_b_matrix.py` (read-only on the canonical master).
**Source:** `data/processed/master_establishment.parquet` SHA `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4` (verified pre- and post-generation; unchanged).

## 1. Generated artefacts

| Artefact | Rows | Columns | SHA-256 (first 16) |
|---|---:|---:|---|
| `data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet` | **25,849** | 5 | `2622ffb2d89893eb` |
| `data/processed/preprocessing/SchemeMatch_FI_OptionB_Keys_v1.csv` | 25,897 | 7 | `b9a1bd3f40c39381` |
| `data/processed/preprocessing/SchemeMatch_FI_OptionB_Metadata_v1.parquet` | 25,897 | 10 | `2bb361f2e4cb04b6` |
| `data/processed/preprocessing/fi_option_b_feature_manifest_v1.csv` | 5 | 6 | `20c9cbdd1fc5c345` |
| `data/processed/preprocessing/fi_option_b_scaler_params_v1.json` | — | — | `e18133e375dd826e` |
| `data/processed/preprocessing/fi_option_b_generation_config_v1.json` | — | — | — (contains hashes of all above) |

**No existing artefact was overwritten.** The script refuses to run if any output path already exists.

## 2. Cohort composition

| Cohort | Rows |
|---|---:|
| FI specialist (NIC section K) total | 25,897 |
| **Option B complete-case** (receipts + tenure + banking all non-null) | **25,849** |
| Excluded (missing tenure only — no other feature NaN on FI) | 48 |
| Of the complete-case: SHG | **23,094** |
| Of the complete-case: NIC-K-only | **2,755** |

All 48 excluded rows are **preserved** in `SchemeMatch_FI_OptionB_Keys_v1.csv` (with `cohort_inclusion_flag = False` and `exclusion_reason = "missing:tenure"`, `matrix_row_index = -1`) and in the metadata parquet. Nothing is silently dropped.

## 3. Active feature set

The matrix contains **five columns** representing **three conceptual features**:

| Position | Column | Source | Family | Transformation | dtype |
|---:|---|---|---|---|---|
| 0 | `receipts_log1p_scaled` | `receipts_component_sum_rs` | scale | `log1p` → RobustScaler (median/IQR) | float64 |
| 1 | `tenure_sqrt_scaled` | `tenure_under_current_owner_at_location` | maturity | `sqrt` → RobustScaler | float64 |
| 2 | `banking_1` | `b2i211 == '1'` | structural | one-hot nominal (account in establishment's name) | int8 |
| 3 | `banking_2` | `b2i211 == '2'` | structural | one-hot nominal (account in owner's name) | int8 |
| 4 | `banking_3` | `b2i211 == '3'` | structural | one-hot nominal (no account) | int8 |

**`b2i220` (exporter) is NOT in the matrix** (D-1 default: zero-variance on the FI cohort; preserved as profile metadata).

## 4. Scaler parameters (final, frozen)

Fit cohort: the 25,849 Option B complete-case rows.

### 4.1 Receipts (`log1p` → RobustScaler)

| Parameter | Value |
|---|---:|
| center (median of log1p(receipts)) | **7.888710** |
| scale (IQR of log1p(receipts)) | **1.617054** |
| q25 | 7.048386 |
| q75 | 8.665441 |
| fit_n | 25,849 |

### 4.2 Tenure (`sqrt` → RobustScaler)

| Parameter | Value |
|---|---:|
| center (median of sqrt(tenure)) | **2.645751** |
| scale (IQR of sqrt(tenure)) | **1.464102** |
| q25 | 2.000000 |
| q75 | 3.464102 |
| fit_n | 25,849 |

Both parameter sets match the provisional scaler values recorded in `reports/preprocessing/specialist_cohorts/fi_option_b_scaler_params_provisional.json` to within 1e-9 — scaler reproducibility confirmed.

## 5. What is EXCLUDED from the feature matrix

| Excluded | Why | Where preserved |
|---|---|---|
| `fsu`, `segno`, `sss`, `estno` | Identifiers never belong in a clustering input (Rule 3) | `SchemeMatch_FI_OptionB_Keys_v1.csv` and `SchemeMatch_FI_OptionB_Metadata_v1.parquet` |
| `mlt` | Survey weight — not a clustering feature (Rule 9) | `SchemeMatch_FI_OptionB_Metadata_v1.parquet` |
| `is_shg` | Sensitive subcohort tag — stratification only (Rule 13) | metadata parquet |
| `nic_division` | Stratification only; 93%/7% imbalance would dominate distance | metadata parquet |
| `b2i220` (exporter) | Zero-variance on FI cohort; D-1 default | metadata parquet as `b2i220_exporter_code` |

## 6. Row-stability and ordering

Matrix row order is **deterministic**: the 25,849 included rows are sorted by composite key `(fsu, segno, sss, estno)` as strings (stable sort). This ordering is reflected in:
- `matrix_row_index` in both keys CSV and metadata parquet (range `[0, 25849)` for included rows; `-1` for excluded).
- Running the script again on the same canonical master will produce an identical matrix SHA.

## 7. Validation (all invariants passed)

| # | Invariant | Outcome |
|---:|---|:---:|
| 1 | SHG complete-case count = 23,094 | ✓ |
| 2 | NIC-K-only complete-case count = 2,755 | ✓ |
| 3 | Combined complete-case count = 25,849 | ✓ |
| 4 | No missing values anywhere in the feature matrix | ✓ |
| 5 | No identifier / `mlt` / `is_shg` / `nic_division` / `b2i220` in feature columns | ✓ |
| 6 | Each row has exactly one banking category active (sum of 3 one-hot cols = 1) | ✓ |
| 7 | Each matrix row maps back to exactly one canonical establishment key via `matrix_row_index` | ✓ |
| 8 | Scaler-parameter reproducibility: first row's scaled receipts recomputes from raw within 1e-9 | ✓ |
| 9 | Scaler params match provisional (A-R.2 of design doc) within 1e-9 | ✓ |
| 10 | Canonical master SHA unchanged post-generation | ✓ |
| 11 | No existing artefact overwritten | ✓ |

## 8. Guardrails

- No distance matrix computed.
- No clustering model fitted.
- No cluster labels generated.
- No other Stage 5 experiment initiated.
- Canonical master `master_establishment.parquet` SHA unchanged (`6730bb63a11807a0...`).
- Approved outputs unchanged: Clustering Matrix v1 (`069d9935a4e5ccc4...`), Cleaned Enterprise Profiles v1 (`f4ca86f64b938c46...`), Enterprise Profiles v1 (`4872aaa22d90d44c...`).
- Rules enforced: 3/4 (string identifiers), 6 (no auto-imputation; 48 excluded rows preserved), 9 (`mlt` separate), 12 (no label-encoding of banking; one-hot used), 13/14 (`is_shg` and `nic_division` are stratification only).

## 9. Next-step approval gate

Awaiting explicit user authorization before:
- Computing the Option C Gower distance matrix.
- Fitting MiniBatch K-Means / K-Prototypes / HDBSCAN / PAM / Ward.
- Generating cluster labels.
- Beginning any other Stage 5 experiment.
