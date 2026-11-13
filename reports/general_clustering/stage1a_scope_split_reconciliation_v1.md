# Stage 1A — Scope-Aware Split Preparation and Reconciliation

**Version:** v1.
**Date:** 2026-11-11.
**Scope:** Produce a deterministic 70/15/15 split for the general-clustering-eligible population with explicit scope + eligibility fields. **No matrix built. No scaler fitted. No model fitted.**

All counts below are recomputed directly from the canonical master (`data/processed/master_establishment.parquet`, SHA `6730bb63a11807a0...`). Supporting CSVs under `reports/general_clustering/`; manifest parquet under `data/processed/general_clustering/`; configuration JSON under `configs/splits/`.

---

## 1. Authoritative configuration adopted

| Parameter | Value |
|---|---|
| Split proportions | **70% Discovery / 15% Validation / 15% Holdout** |
| Split seed | **`20_261_111`** |
| Stratification | `population_scope × is_shg` (within general-clustering-eligible pool) |
| Join key | Composite `(fsu, segno, sss, estno)` as zero-padded strings (widths 5, 1, 2, 3) |
| CORE_6 inheritance | By composite-key equality from CORE_3 split assignment |
| Numerical MBKM implementation | `src/schememmatch/clustering.py` (numpy; no new install) |
| k-range (future baseline) | `{2, 3, 4, 5, 6, 8, 10}` |
| Stability replication seeds (future) | 5 explicitly recorded |
| CORE_3 vs CORE_6 | Separate analytical tracks |
| K-Prototypes install | **NOT authorised** at this stage |
| Gower/HDBSCAN work | **NOT authorised** at this stage |

## 2. Resolution of the population-scope ambiguity

The Stage 0 report cited two different cohort quantities that caused the user's reconciliation request:

- **CORE_3 complete-case total: 689,744** — the number of L2 rows with all three CORE_3 features non-null.
- **GENERAL_CORE3 population scope: 679,959** — the subset of CORE_3 complete-case rows that are also NOT FI and NOT non-market.

### 2.1 Why they differ

The difference 689,744 − 679,959 = **9,785 CORE_3 complete-case rows that are also specialist (FI or non-market)**. Direct recomputation shows:

- FI specialists with CORE_3 complete-case: **6,250** (24.1% of 25,897 FI).
- Non-market specialists with CORE_3 complete-case: **3,535** (79.2% of 4,466 non-market).
- Total specialist ∩ CORE_3 complete-case: 6,250 + 3,535 = **9,785** ✓

These 9,785 establishments are **CORE_3-eligible but belong to specialist scopes**. They are NOT part of the general clustering model's population per the hybrid scope-priority rule, and they are explicitly held out of the discovery/validation/holdout split.

### 2.2 The critical correction

Per the user directive, **CORE_3-incomplete rows must preserve their actual population_scope** — they must NOT automatically receive `OUT_OF_CLUSTER_SCOPE`. Only the residual (not FI, not non-market, not CORE_3-complete) gets that label.

Verified by direct computation (`stage1a_eligibility_reconciliation.csv`):

| population_scope | n_rows | n CORE_3-incomplete | Preserved status |
|---|---:|---:|---|
| FINANCIAL_INTERMEDIATION_SPECIALIST | 25,897 | **19,647** | All retained as FI scope |
| NON_MARKET_SPECIALIST | 4,466 | **931** | All retained as NON_MARKET scope |
| GENERAL_CORE3 | 679,959 | 0 (by construction) | All eligible for general clustering |
| OUT_OF_CLUSTER_SCOPE | **2,329** | 2,329 (residual only) | True residual |
| **TOTAL** | **712,651** | **22,907** | ✓ |

**Only 2,329 of the 22,907 CORE_3-incomplete rows receive `OUT_OF_CLUSTER_SCOPE`.** The other 20,578 CORE_3-incomplete rows retain their specialist scopes (FI or non-market).

### 2.3 Separate fields in the manifest

The Stage 1A manifest maintains these as **independent columns** (never conflated):

| Field | Type | Values |
|---|---|---|
| `population_scope` | string | FI / NON_MARKET / GENERAL_CORE3 / OUT_OF_CLUSTER_SCOPE |
| `is_shg` | bool | True / False |
| `is_fi` | bool | True / False |
| `is_non_market` | bool | True / False (Vol II proxy: `gross_value_added_market_rs.isna()`) |
| `core3_eligible` | bool | True / False |
| `core6_eligible` | bool | True / False |
| `general_clustering_eligible` | bool | `population_scope == GENERAL_CORE3 AND core3_eligible` |
| `cluster_assignment_status` | string | FI_SPECIALIST / NON_MARKET_SPECIALIST / GENERAL_CLUSTERING_ELIGIBLE / OUT_OF_CLUSTER_SCOPE |
| `split_assignment` | string | DISCOVERY / VALIDATION / HOLDOUT / N/A_SPECIALIST_FI / N/A_SPECIALIST_NON_MARKET / N/A_OUT_OF_CLUSTER_SCOPE |

## 3. Scope × eligibility reconciliation (direct recompute)

Full detail in `stage1a_scope_counts.csv` and `stage1a_eligibility_reconciliation.csv`.

### 3.1 CORE_3 complete-case count by population_scope

| population_scope | n total | n CORE_3-eligible | % of scope |
|---|---:|---:|---:|
| FINANCIAL_INTERMEDIATION_SPECIALIST | 25,897 | **6,250** | 24.1% |
| NON_MARKET_SPECIALIST | 4,466 | **3,535** | 79.2% |
| GENERAL_CORE3 | 679,959 | **679,959** | 100.0% (by construction) |
| OUT_OF_CLUSTER_SCOPE | 2,329 | **0** | 0% (by construction) |
| **TOTAL** | **712,651** | **689,744** | 96.79% |

### 3.2 CORE_6 complete-case count by population_scope

| population_scope | n total | n CORE_6-eligible | % of scope |
|---|---:|---:|---:|
| FINANCIAL_INTERMEDIATION_SPECIALIST | 25,897 | **5,637** | 21.8% |
| NON_MARKET_SPECIALIST | 4,466 | **0** | 0% (GVA NaN by Vol II) |
| GENERAL_CORE3 | 679,959 | **661,883** | 97.3% |
| OUT_OF_CLUSTER_SCOPE | 2,329 | **0** | 0% |
| **TOTAL** | **712,651** | **667,520** | 93.67% |

### 3.3 Exact CORE_6-complete intersection with GENERAL_CORE3

**661,883 establishments** are both CORE_6-complete AND in GENERAL_CORE3 scope. This is the pool eligible for a CORE_6 numerical clustering (future Stage 1B/2 track).

### 3.4 CORE_3 and CORE_6 counts by SHG/non-SHG

Direct recomputation shows SHG and NIC-K-only classifications collapse in the general population:

- **All 23,137 SHGs are in FI scope** (because all SHGs are NIC-K).
- **Zero SHGs are in GENERAL_CORE3 scope.**
- Therefore the stratification `population_scope × is_shg` has only ONE non-empty stratum in the general-clustering-eligible pool: `GENERAL_CORE3 × is_shg=False` (679,959 rows).

The stratification variable is retained in the manifest (for traceability) even though it degenerates to a single stratum in this specific split pool.

### 3.5 Specialist establishments that are CORE_3-incomplete

- **FI specialists CORE_3-incomplete: 19,647** (75.9% of FI; mostly SHGs with missing employment headcount).
- **Non-market specialists CORE_3-incomplete: 931** (20.8% of non-market; tenure or employment missing).
- These remain in their original scope and are NOT reassigned to OUT_OF_CLUSTER_SCOPE.

### 3.6 Specialist establishments that are CORE_6-incomplete

- **FI specialists CORE_6-incomplete: 20,260** (78.2% of FI).
- **Non-market specialists CORE_6-incomplete: 4,466** (100% — GVA NaN by Vol II definition).

## 4. CORE_6 ⊂ CORE_3 nesting (correction)

**Correction of Stage 0 report:** the direction statement on line 206 of `general_clustering_readiness_v1.md` previously read `CORE_3 ⊂ CORE_6` — this was reversed. The correct statement, verified by direct computation, is:

> **CORE_6 ⊂ CORE_3** — every CORE_6 complete-case row is also a CORE_3 complete-case row. The CORE_6 feature set is a strict superset of CORE_3 features, so the CORE_6-complete cohort is a strict subset of the CORE_3-complete cohort.

Verified count: rows in CORE_6 that are NOT in CORE_3 = **0** (zero violations). Fixed in the Stage 0 report.

## 5. Signed GVA transformation convention (documented for Stage 1B)

Market GVA can be legitimately negative (for loss-making establishments). The approved transformation for `gross_value_added_market_rs` is:

> **`signed_log1p(x) = sign(x) * log1p(abs(x))`**

Properties:
- `sign(0) = 0 → signed_log1p(0) = 0 * log1p(0) = 0` (zero maps to zero).
- `signed_log1p(x > 0) = +log1p(x)` (positive values compressed, sign preserved).
- `signed_log1p(x < 0) = -log1p(|x|)` (negative values compressed, sign preserved).
- Monotone-increasing over the real line.
- Range is unbounded on both sides.

This will be the exact Stage 1B transformation implementation for market GVA. All other continuous CORE_6 features use the plain `log1p` or `sqrt_nonneg` forms per the Stage 0 feature manifest.

## 6. Deterministic 70/15/15 split

### 6.1 Algorithm (verbatim as implemented)

1. Compute `population_scope`, `is_shg`, `is_fi`, `is_non_market`, `core3_eligible`, `core6_eligible`, `general_clustering_eligible` fields on the full L2 (712,651 rows).
2. Sort rows deterministically by composite key `(fsu, segno, sss, estno)` as zero-padded strings (widths 5, 1, 2, 3).
3. Assign `split_assignment`:
   - Specialists and OUT_OF_SCOPE rows get `N/A_SPECIALIST_FI` / `N/A_SPECIALIST_NON_MARKET` / `N/A_OUT_OF_CLUSTER_SCOPE` immediately.
   - For each stratum within the general-clustering-eligible pool:
     - `sub_seed = SPLIT_SEED + int(sha256(stratum_label)[:8], 16) % 10_000`
     - Permute the stratum's row indices with `np.random.default_rng(sub_seed).permutation(n)`.
     - First 70% → Discovery; next 15% → Validation; last 15% → Holdout (exact: `n_holdout = n - n_disc - n_val`).

### 6.2 Split counts (observed)

| Stratum | Sub-seed | n | Discovery | Validation | Holdout |
|---|---:|---:|---:|---:|---:|
| `GENERAL_CORE3__is_shg=False` | 20,261,111 + sha256-derived offset | 679,959 | **475,971** | **101,994** | **101,994** |
| **TOTAL ELIGIBLE** | — | 679,959 | 475,971 (70.000%) | 101,994 (15.000%) | 101,994 (15.000%) |

Specialist and out-of-scope rows (not in any split):

| N/A category | n |
|---|---:|
| N/A_SPECIALIST_FI | 25,897 |
| N/A_SPECIALIST_NON_MARKET | 4,466 |
| N/A_OUT_OF_CLUSTER_SCOPE | 2,329 |
| **Sum non-eligible** | **32,692** |

Row conservation: 679,959 + 32,692 = 712,651 L2 total ✓.

### 6.3 Reproducibility

The split is **fully deterministic** given:
- The canonical master SHA (`6730bb63a11807a0...`).
- The split seed (`20_261_111`).
- The deterministic sort key (zero-padded composite).
- The per-stratum sub-seed formula (`SPLIT_SEED + sha256-derived offset`).

Rerunning `prepare_split.py` from a clean environment with the same master produces identical row-level assignments. Content fingerprint of the manifest columns: `cbbe10722e2922cb...`.

## 7. Manifest schema

File: `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet`

| Column | dtype | Purpose |
|---|---|---|
| `fsu`, `segno`, `sss`, `estno` | string (zero-padded) | Composite identifier |
| `population_scope` | string (4-level enum) | FI / NON_MARKET / GENERAL_CORE3 / OUT_OF_CLUSTER_SCOPE |
| `is_shg`, `is_fi`, `is_non_market` | bool | Scope indicators (independent of each other; `is_shg ⊂ is_fi` in this dataset) |
| `core3_eligible`, `core6_eligible` | bool | Complete-case eligibility |
| `general_clustering_eligible` | bool | `scope == GENERAL_CORE3 AND core3_eligible` |
| `cluster_assignment_status` | string | FI_SPECIALIST / NON_MARKET_SPECIALIST / GENERAL_CLUSTERING_ELIGIBLE / OUT_OF_CLUSTER_SCOPE |
| `split_assignment` | string | DISCOVERY / VALIDATION / HOLDOUT / N/A_SPECIALIST_FI / N/A_SPECIALIST_NON_MARKET / N/A_OUT_OF_CLUSTER_SCOPE |
| `mlt` | Float64 | Survey weight (metadata only — never used in clustering distance or scaler fit) |

Rows: 712,651 (all L2). Cols: 14. SHA of manifest parquet is in `configs/splits/general_clustering_split_v1.json`.

## 8. Guardrails verified

| Invariant | Status |
|---|:---:|
| Composite keys unique (no duplicates in 712,651 rows) | ✓ |
| CORE_6 ⊂ CORE_3 (zero rows in CORE_6 but not CORE_3) | ✓ |
| Split DISCOVERY ∩ VALIDATION = ∅ | ✓ |
| Split DISCOVERY ∩ HOLDOUT = ∅ | ✓ |
| Split VALIDATION ∩ HOLDOUT = ∅ | ✓ |
| DISCOVERY ∪ VALIDATION ∪ HOLDOUT = general_clustering_eligible pool | ✓ |
| No specialist row in DISCOVERY / VALIDATION / HOLDOUT | ✓ |
| No CORE_3-incomplete row in DISCOVERY / VALIDATION / HOLDOUT | ✓ |
| 712,651 row-conservation across all split categories | ✓ |
| Canonical master SHA unchanged pre- and post-script | ✓ |
| All 5 canonical artefact shapes unchanged | ✓ |
| No matrix built; no scaler fitted; no model fitted | ✓ |

## 9. Previously completed findings re-referenced

- Stage 0 readiness verdict (READY FOR STAGE 1) remains valid.
- FI Option B k=3 recommendation preserved — those labels (`labels_all_runs.parquet`, SHA `895bf79a89f08788...`) are untouched.
- FI Option C Gower matrix + PAM 4k + HDBSCAN 8k artefacts untouched.

## 10. Methodological items remaining for Stage 1B

The following decisions were adopted per user directive and now require **Stage 1B** to implement them:

- **Scaler fitting on Discovery only.** No scaler parameters have been computed in Stage 1A; Stage 1B must fit RobustScaler for each CORE_3 and CORE_6 continuous feature on the 475,971-row Discovery set, then apply those fixed parameters unchanged to Validation (101,994) and Holdout (101,994) sets.
- **CORE_3 matrix construction**: 679,959 × 3 columns (receipts_log1p, employment_log1p, tenure_sqrt), each scaled.
- **CORE_6 matrix construction**: 661,883 × 6 columns (CORE_3 + opex_log1p, gva_signed_log1p, fixed_assets_log1p), each scaled.
- **Split-aware persistence**: three parquet files per track (discovery / validation / holdout), with join keys preserved.

**No matrix built yet.** Stage 1B is a separate authorisation.

## 11. Verdict

**READY FOR STAGE 1B.**

Rationale:
- All cohort counts verified against the canonical master to exact values.
- CORE_6 ⊂ CORE_3 nesting confirmed by direct recomputation; Stage 0 report corrected.
- Scope × eligibility partition verified with zero ambiguity: every L2 row is assigned to exactly one of {FI_SPECIALIST, NON_MARKET_SPECIALIST, GENERAL_CLUSTERING_ELIGIBLE, OUT_OF_CLUSTER_SCOPE}.
- Split is deterministic, reproducible from source SHA + seed; proportions exact.
- 20,578 specialist CORE_3-incomplete rows preserve their original scope (not reassigned to OUT_OF_SCOPE).
- 32,692 non-eligible rows are explicitly excluded from Discovery / Validation / Holdout.
- `signed_log1p = sign(x) * log1p(abs(x))` is the frozen GVA transformation convention (Stage 1B implementation reference).
- All canonical SHAs unchanged.

### Stage 1B prerequisites (not blocking Stage 1A)

- Explicit Stage 1B user authorisation.
- Scaler-fit protocol: Discovery only; frozen parameters saved with SHA; applied unchanged to Validation and Holdout.
- Per-feature dtype + NaN handling: all CORE_3/CORE_6 continuous features arrive without NaN on the eligible pools (by construction of `general_clustering_eligible` / `core6_eligible`).

## 12. Artefacts

| File | Location | Role |
|---|---|---|
| Split manifest | `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet` | Per-row assignment for all 712,651 L2 rows |
| Config | `configs/splits/general_clustering_split_v1.json` | Seed, proportions, algorithm, source + output SHAs, Python versions |
| Scope counts | `reports/general_clustering/stage1a_scope_counts.csv` | Per-scope count + eligibility breakdown |
| Split counts | `reports/general_clustering/stage1a_split_counts.csv` | Per-stratum split allocation |
| Eligibility reconciliation | `reports/general_clustering/stage1a_eligibility_reconciliation.csv` | All intersections of scope × SHG × CORE_3 × CORE_6 |
| This report | `reports/general_clustering/stage1a_scope_split_reconciliation_v1.md` | Narrative summary |
| Script | `scripts/experiments/general_clustering/prepare_split.py` | Reproducible driver |
| Tests | `tests/test_general_clustering_split.py` | Validation of manifest + reconciliation |

Awaiting Stage 1B authorisation.
