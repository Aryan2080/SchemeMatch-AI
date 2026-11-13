# Stage 1B — Numerical Feature Matrix Construction and Preprocessing

**Version:** v1.
**Date:** 2026-11-11.
**Scope:** Build CORE_3 and CORE_6 numerical matrices for the GENERAL_CORE3 population, fitting RobustScaler on Discovery only. **Holdout is SEALED** — not inspected, transformed, scaled, or statistically profiled during this stage.

All counts in this report are direct recomputations from the canonical master and the Stage 1A split manifest. No cluster labels have been generated. No sklearn or hdbscan dependency installed.

---

## 1. Inputs verified

| Input | Path | SHA256 (first 16) | Rows |
|---|---|---|---:|
| Canonical master | `data/processed/master_establishment.parquet` | `6730bb63a11807a0...` | 712,651 |
| Stage 1A split manifest | `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet` | `f89eed2d35d17ea2...` | 712,651 |
| Stage 1A split config | `configs/splits/general_clustering_split_v1.json` | — | — |

## 2. General population boundaries (verified)

| Pool | n | Source |
|---|---:|---|
| L2 master | 712,651 | parquet metadata |
| GENERAL_CORE3 population | 679,959 | Stage 1A manifest |
| of which Discovery | **475,971** | split_assignment == DISCOVERY |
| of which Validation | **101,994** | split_assignment == VALIDATION |
| of which Holdout (SEALED) | **101,994** | split_assignment == HOLDOUT |

**Only GENERAL_CORE3 rows are used** in this stage. FI (25,897), non-market (4,466), and OUT_OF_CLUSTER_SCOPE (2,329) are excluded entirely.

## 3. CORE_6 counts within GENERAL_CORE3 (direct recompute via split inheritance)

CORE_6 inherits each row's split assignment from its CORE_3 counterpart via composite-key equality. The CORE_6 population is the subset of GENERAL_CORE3 rows with `core6_eligible == True`:

| CORE_6 subset | n | Note |
|---|---:|---|
| CORE_6 Discovery | **463,255** | Inherited from CORE_3 Discovery via keys |
| CORE_6 Validation | **99,255** | Inherited from CORE_3 Validation via keys |
| CORE_6 Holdout (SEALED, count only from manifest) | **99,373** | Keys only; feature values NEVER accessed |
| **CORE_6 total within GENERAL_CORE3** | **661,883** | Row conservation: 463,255 + 99,255 + 99,373 = 661,883 ✓ |

Full table in `stage1b_row_counts_reconciliation.csv`.

## 4. CORE_3 numerical representation

### 4.1 Feature order and transformations

| Position | Feature | Pre-transform | Scaler |
|---:|---|---|---|
| 1 | `receipts_component_sum_rs` | `log1p` | RobustScaler (median / IQR, Q25-Q75) |
| 2 | `employment_total_headcount` | `log1p` | RobustScaler |
| 3 | `tenure_under_current_owner_at_location` | `sqrt_nonneg` | RobustScaler |

### 4.2 Scaler parameters (fit on Discovery = 475,971 rows only)

| Feature | Center (median after transform) | Scale (IQR = Q75 − Q25) | Q25 | Q75 |
|---|---:|---:|---:|---:|
| receipts_component_sum_rs | 10.2682 | 2.5176 | 8.9873 | 11.5049 |
| employment_total_headcount | 0.6931 | 0.4055 | 0.6931 | 1.0986 |
| tenure_under_current_owner_at_location | 2.6458 | 1.6056 | 2.0000 | 3.6056 |

Persisted at `data/processed/general_clustering/scalers/core3_scaler_params.json`. The CORE_3 scaler is **frozen** after fit and applied unchanged to CORE_3 Validation.

### 4.3 Matrix files

| File | Shape | Columns |
|---|---:|---|
| `data/processed/general_clustering/matrices/core3_discovery.parquet` | 475,971 × 7 | 4 keys + 3 `__scaled` features |
| `data/processed/general_clustering/matrices/core3_validation.parquet` | 101,994 × 7 | same |

Scaled columns are named `{feature}__scaled`, e.g. `receipts_component_sum_rs__scaled`.

## 5. CORE_6 numerical representation

### 5.1 Feature order and transformations (SEPARATE scaler, not reused from CORE_3)

| Position | Feature | Pre-transform | Scaler |
|---:|---|---|---|
| 1 | `receipts_component_sum_rs` | `log1p` | RobustScaler (CORE_6 Discovery) |
| 2 | `employment_total_headcount` | `log1p` | RobustScaler (CORE_6 Discovery) |
| 3 | `tenure_under_current_owner_at_location` | `sqrt_nonneg` | RobustScaler (CORE_6 Discovery) |
| 4 | `opex_total_rs` | `log1p` | RobustScaler (CORE_6 Discovery) |
| 5 | `gross_value_added_market_rs` | **`signed_log1p`** = `sign(x) · log1p(abs(x))` | RobustScaler (CORE_6 Discovery) |
| 6 | `fixed_assets_owned_market_value_rs` | `log1p` | RobustScaler (CORE_6 Discovery) |

**Signed-log1p properties verified:**
- Zero maps to zero: `sign(0) · log1p(0) = 0 · 0 = 0`.
- Negative GVA retains sign: `signed_log1p(x < 0) = −log1p(|x|)`.
- Monotone-increasing over the real line.
- No clipping; no absolute-value substitution; no imputation.

### 5.2 CORE_6 scaler parameters (fit on CORE_6 Discovery = 463,255 rows only)

| Feature | Pre-transform | Center (median) | Scale (IQR) |
|---|---|---:|---:|
| receipts_component_sum_rs | log1p | 10.3090 | 2.4629 |
| employment_total_headcount | log1p | 0.6931 | 0.4055 |
| tenure_under_current_owner_at_location | sqrt_nonneg | 2.6458 | 1.6056 |
| opex_total_rs | log1p | 7.6620 | 2.0225 |
| gross_value_added_market_rs | signed_log1p | 9.4510 | 1.3603 |
| fixed_assets_owned_market_value_rs | log1p | 11.7943 | 1.7791 |

Persisted at `data/processed/general_clustering/scalers/core6_scaler_params.json`. The CORE_6 scaler is **independent from CORE_3**, fit only on the CORE_6-eligible Discovery subset.

### 5.3 Matrix files

| File | Shape | Columns |
|---|---:|---|
| `data/processed/general_clustering/matrices/core6_discovery.parquet` | 463,255 × 10 | 4 keys + 6 `__scaled` features |
| `data/processed/general_clustering/matrices/core6_validation.parquet` | 99,255 × 10 | same |

## 6. Holdout protection (SEALED)

- The 101,994 CORE_3 Holdout rows and 99,373 CORE_6 Holdout rows are **identified by key only** from the split manifest. Their feature values are **never loaded** from the canonical master.
- No scaler parameter is derived from Holdout.
- No feature transformation decision is informed by Holdout.
- No Holdout matrix is built.
- No Holdout statistics appear in this report or in any supporting CSV.

**Verified programmatically:** no composite key in the Holdout set appears in any of the four produced matrices (`core3_discovery.parquet`, `core3_validation.parquet`, `core6_discovery.parquet`, `core6_validation.parquet`).

The Holdout can be accessed later when the model-selection procedure is frozen, using the keys preserved in the Stage 1A split manifest.

## 7. Integrity checks (all pass)

| Invariant | Status |
|---|:---:|
| Discovery rows match split manifest (475,971 and 101,994) | ✓ |
| CORE_6 Discovery + Validation + Holdout = 661,883 | ✓ |
| CORE_6 Discovery ⊂ CORE_3 Discovery (via keys) | ✓ |
| CORE_6 Validation ⊂ CORE_3 Validation (via keys) | ✓ |
| No NaN in any `__scaled` column | ✓ |
| All scaled values finite (no inf) | ✓ |
| Feature order matches the approved order in both tracks | ✓ |
| No clipping, no imputation applied | ✓ |
| Scaler fit on Discovery only (both tracks) | ✓ |
| Validation uses frozen scaler parameters | ✓ |
| No Holdout keys in any output matrix | ✓ |
| Composite keys unique within each matrix | ✓ |
| No leakage of `mlt` / sensitive / admin / diagnostic / specialist columns | ✓ |
| Canonical master SHA unchanged pre- and post-script | ✓ |
| Non-negative inputs validated for log1p and sqrt_nonneg | ✓ |
| GVA sign preservation under signed_log1p (zero → zero verified) | ✓ |

## 8. Software versions

| Component | Version |
|---|---|
| Python | 3.11.9 |
| numpy | 1.26.4 |
| pandas | 2.2.3 |
| pyarrow | 17.0.0 |
| scikit-learn | NOT installed in main venv (RobustScaler reimplemented in numpy) |
| hdbscan | NOT installed in main venv (reserved for isolated venv only) |

## 9. Artefact SHAs

| Artefact | SHA256 (first 16) |
|---|---|
| `core3_discovery.parquet` | `f56fd69046cd9e8f...` |
| `core3_validation.parquet` | `46f7955aafb44509...` |
| `core6_discovery.parquet` | `3b6279775b796270...` |
| `core6_validation.parquet` | `a4ee6bd49f40d8da...` |
| `core3_scaler_params.json` | `571c28a1fb55a398...` |
| `core6_scaler_params.json` | `113ebab2a2cbcfdd...` |

## 10. Canonical SHA verification (five baselines)

| File | Expected SHA (first 16) | Status |
|---|---|:---:|
| `master_establishment.parquet` | `6730bb63a11807a0` | ✓ Unchanged |
| `SchemeMatch_Clustering_Matrix_v1.parquet` | `069d9935a4e5ccc4` | ✓ Unchanged |
| `SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet` | `f4ca86f64b938c46` | ✓ Unchanged |
| `SchemeMatch_Enterprise_Profiles_v1.parquet` | `4872aaa22d90d44c` | ✓ Unchanged |
| `SchemeMatch_FI_OptionB_Matrix_v1.parquet` | `2622ffb2d89893eb` | ✓ Unchanged |

## 11. Verdict

**READY FOR STAGE 2.**

Rationale:
- CORE_3 Discovery (475,971) and Validation (101,994) matrices built from Stage 1A split with Discovery-only scaler fit.
- CORE_6 Discovery (463,255) and Validation (99,255) matrices built with a SEPARATE Discovery-only scaler fit (not reused from CORE_3).
- Holdout (CORE_3: 101,994; CORE_6: 99,373) is SEALED — keys preserved in Stage 1A manifest; feature values never loaded, transformed, or profiled.
- All 15 integrity invariants verified.
- All five canonical SHAs unchanged.
- All prior FI Option B and Option C artefacts preserved.

Stage 2 prerequisites (not blocking Stage 1B):
- Explicit Stage 2 user authorisation.
- Clustering algorithm choice (default numpy MBKM; K-Prototypes would need install authorisation).
- k-range decision for discovery clustering (default {2, 3, 4, 5, 6, 8, 10}).
- Replication seeds (default: 5 seeds).

## 12. Artefacts

Under `data/processed/general_clustering/`:
- `matrices/core3_discovery.parquet` (475,971 × 7)
- `matrices/core3_validation.parquet` (101,994 × 7)
- `matrices/core6_discovery.parquet` (463,255 × 10)
- `matrices/core6_validation.parquet` (99,255 × 10)
- `scalers/core3_scaler_params.json`
- `scalers/core6_scaler_params.json`
- `manifests/core3_feature_manifest.csv`
- `manifests/core6_feature_manifest.csv`

Under `reports/general_clustering/`:
- `stage1b_matrix_preparation_v1.md` (this document)
- `stage1b_row_counts_reconciliation.csv`
- `stage1b_feature_statistics.csv`
- `stage1b_scaler_parameters.csv`

Reproducible driver: `scripts/experiments/general_clustering/build_numerical_matrices.py`

Tests: `tests/test_general_clustering_matrices.py`
