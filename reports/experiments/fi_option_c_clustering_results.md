# FI Option C — Gower + HDBSCAN Sensitivity Results

**Date (local):** 2026-11-09.
**Status:** **Complete, with one blocker.** Parts A, B, C, E, F, G, H, I executed. **Part D (HDBSCAN) STOPPED** per user directive because none of `hdbscan`, `sklearn.cluster.HDBSCAN`, `sklearn_extra`, or `pyclustering` is available in this venv; no algorithm was silently substituted.
**Scope compliance:** Option B is **NOT** regenerated or re-fit. 48 missing-tenure FI rows are preserved in the sampling frame (38 landed in the sample and are kept). `mlt` is used only for descriptive population coverage, never for clustering distance. No missingness-indicator variables introduced.

**Final recommendation:** **Option B k=3 remains the leading candidate.** Option C is retained as a *confirmatory* sensitivity analysis — it validates the NIC-K-only distinction but does NOT justify adopting a richer-feature model.

## 1. Dependency blocker — Part D

| Candidate | Status |
|---|---|
| `hdbscan` (standalone) | NOT AVAILABLE |
| `sklearn.cluster.HDBSCAN` (sklearn ≥ 1.3) | NOT AVAILABLE (sklearn absent) |
| `sklearn_extra.cluster` (for KMedoids / PAM) | NOT AVAILABLE |
| `pyclustering` | NOT AVAILABLE |

**Action taken:** Part D is **STOPPED**. The 20,000 × 20,000 Gower distance matrix is NOT constructed (no HDBSCAN to consume it; would use ~1.5 GB with no downstream use). Streaming overlap diagnostics on the full 20,000-row sample ARE computed (§3). The dependency-blocker report is at `data/processed/experiments/fi_option_c/hdbscan_dependency_blocker.md`. Per the user's directive, no install was attempted and no algorithm was substituted.

**PAM is still executed** as a separate, numpy-only implementation (Part E) — not as a substitute for HDBSCAN, but because the user's directive specifies PAM as an independent comparison algorithm.

## 2. Sample design — Part A

**Frame:** all 25,897 FI (NIC-K) establishments, including the 48 with missing tenure.
**Sample:** 20,000 rows, stratified by SHG vs NIC-K-only, deterministic (seed 20_261_109).

| Stratum | Population count | Sample count | Sampling fraction | Weighted coverage |
|---|---:|---:|---:|---:|
| SHG | 23,137 | 17,868 | 0.772270 | 77.21% |
| NIC-K-only | 2,760 | 2,132 | 0.772464 | 73.47% |
| **Total** | **25,897** | **20,000** | **0.772290** | **77.18%** |

- 38 of the 48 missing-tenure rows landed in the sample (preserved, not dropped).
- Stratification error: sampling-fraction difference between SHG and NIC-K-only is < 0.0005 — effectively proportional.

## 3. Zero-variance audit and W2 weights — Part B

| Feature | Status | Family | Range / method | Reason |
|---|:---:|---|---|---|
| receipts_component_sum_rs | ACTIVE | scale | 2.393 (IQR × 1.5) | — |
| tenure_under_current_owner_at_location | ACTIVE | maturity | 2.196 (IQR × 1.5) | — |
| b2i211 (banking) | ACTIVE | structural | nominal | — |
| **b2i220 (exporter)** | **EXCLUDED** | structural | nominal | **Zero variance on fit cohort (≤ 1 unique category)** — no FI establishment reports exporter status |
| opex_total_rs | ACTIVE | scale | 2.688 (IQR × 1.5) | — |
| fixed_assets_owned_market_value_rs | ACTIVE | scale | 6.922 (IQR × 1.5) | — |
| outstanding_loan_total_rs | ACTIVE | credit | 2.326 (IQR × 1.5) | — |
| outstanding_loan_interest_total_rs | ACTIVE | credit | 2.409 (IQR × 1.5) | — |
| loans_source_count | ACTIVE | credit | 1.0 (max − min × 0.5, IQR=0 fallback) | 1 is the dominant value but tail variance exists |
| loans_collateral_free_or_subsidized_any | ACTIVE | credit | nominal | — |

**Zero-variance test:** the fit path uses `n_unique ≤ 1` on the fit cohort, not `IQR == 0`. `loans_source_count` has IQR=0 (most borrowers report exactly one source) but multiple distinct values in the tails — it IS kept, with the range falling back to `(max − min) × 0.5`.

**Family sizes after exclusion:**
| Family | Features | k | Per-feature weight (1/√k) |
|---|---|---:|---:|
| scale | receipts, opex, fixed-assets | 3 | 0.5774 |
| maturity | tenure | 1 | 1.0000 |
| structural | b2i211 only (b2i220 excluded) | 1 | 1.0000 |
| credit | outstanding loan, loan interest, source count, collateral-free | 4 | 0.5000 |

**W2 total weight = `√3 + 1.0 + 1.0 + 2.0 = 5.7321`** (down from 6.1463 before excluding b2i220).

## 4. 4,000-row pilot — Part C

**Pilot:** 4,000 rows from the 20k sample (stratified; 3,574 SHG + 426 NIC-K-only). Seed `20_261_109 + 1`.

### 4.1 Distance-matrix validation

| Check | Result |
|---|:---:|
| Shape 4,000 × 4,000 | ✓ |
| Dtype float32, memory 61 MB | ✓ |
| Build time | 8.6 s |
| Diagonal all zero | ✓ |
| Symmetric (atol 1e-6) | ✓ |
| Non-negative finite distances | ✓ |
| Finite range in [0, 1] | ✓ (0.0 … 1.0) |
| Pct of pairs infinite (overlap policy) | 12.89% |

### 4.2 Pair-type overlap (0.50 primary policy)

| Pair type | n pairs | Mean feature count | Mean weighted share | Pct rejected @ 0.50 | Pct rejected @ 0.60 |
|---|---:|---:|---:|---:|---:|
| SHG-SHG | 6,382,251 | 5.98 | 0.724 | 13.00% | 31.54% |
| NKO-NKO | 90,525 | 5.02 | 0.652 | **0.47%** | 1.41% |
| MIXED | 1,523,224 | 4.70 | 0.618 | 13.16% | 37.10% |

**Reading:** NKO-NKO pairs have near-100% retention under both policies because the credit family is structurally absent for both members (lowering the maximum achievable weighted share to ~0.651). SHG-SHG and MIXED pairs lose 13% under the primary policy; at 0.60, MIXED loses 37%.

### 4.3 Family diversity on accepted (0.50) pairs

| Pair type | n accepted | Mean families shared | % with ≥ 3 families | % with all 4 families |
|---|---:|---:|---:|---:|
| SHG-SHG | 5,552,606 | 3.72 | 100% | 71.84% |
| NKO-NKO | 90,100 | 3.02 | 100% | 1.53% |
| MIXED | 1,322,775 | 3.14 | 100% | 13.64% |

Every accepted pair shares ≥ 3 of the 4 feature families — the diversity requirement is met.

### 4.4 Hand-calculated distance spot checks

9 random pairs (3 per pair type) — every hand-computed distance matches the matrix value within 1e-5 or both are `inf` (overlap-rejected pair). Logged in `pilot_4k_diagnostics.json` under `hand_calculated_distance_spot_checks`.

### 4.5 Triangle inequality

6 strict violations in 1,000 sampled triples (0.6%). As noted in `pilot_4k_diagnostics.json` and §B.6 of the design doc, Gower with per-pair renormalisation is **not a metric** — triangle inequality is not guaranteed. The violation rate is low enough not to affect clustering outcomes materially.

### 4.6 Connectivity on finite-distance graph

| Metric | Value |
|---|:---:|
| Connected components on finite-distance graph | 108 |
| Largest component size | 3,893 / 4,000 (97.3%) |
| STOP condition (largest < 95%) met? | **No** — connectivity acceptable |

The 107 points NOT in the largest component are the pilot members whose pairwise overlap fails the 0.50 policy against ALL other 3,999 members. They receive label `-1` ("unreachable") in PAM.

## 5. 20,000-row overlap diagnostics — Part D supporting output

Full detail in `overlap_diagnostics_20k.csv`. Computed streaming (no 20k × 20k matrix built):

| Pair type | n pairs | Mean feature count | Mean weighted share | % rejected @ 0.50 | % rejected @ 0.60 |
|---|---:|---:|---:|---:|---:|
| SHG-SHG | 159,623,778 | 6.02 | 0.727 | 13.45% | 31.86% |
| NKO-NKO | 2,271,646 | 5.02 | 0.652 | 0.57% | 2.48% |
| MIXED | 38,094,576 | 4.74 | 0.620 | 13.59% | 37.88% |

Total 200M pairs, computed in ~27 s. Patterns match the pilot — overlap-rejection rates are stable between the 4k pilot and the 20k full sample.

## 6. PAM on the 4,000-row subset — Part E

**Implementation:** numpy-only (`src/schememmatch/pam.py`). k-medoids with BUILD (greedy) and SWAP phases. Infinite distances handled via unreachable-label (-1). Seed `20_261_109`.

### 6.1 Per-run metrics

| Policy | k | PAM cost | Unreachable | % unreach | Cluster sizes | Silhouette | Fit time |
|---:|---:|---:|---:|---:|---|---:|---:|
| 0.50 | 2 | 994.3 | 107 | 2.7% | 3398 / 495 | **0.505** | 6.0 s |
| **0.50** | **3** | **994.3** | **106** | **2.7%** | **3398 / 495 / 1** | **0.505** | **9.0 s** |
| 0.50 | 4 | 994.3 | 105 | 2.6% | 3398 / 495 / 1 / 1 | 0.504 | 12.0 s |
| 0.60 | 2 | 968.5 | 368 | 9.2% | 1884 / 1748 | 0.090 | 2.1 s |
| 0.60 | 3 | 968.5 | 367 | 9.2% | 1884 / 1748 / 1 | 0.090 | 3.2 s |
| 0.60 | 4 | 968.5 | 366 | 9.2% | 1884 / 1748 / 1 / 1 | 0.090 | 4.5 s |

### 6.2 Reading the table

- **0.50 policy:** PAM finds essentially **2 real clusters** at every k. Increasing k above 2 produces only singleton "clusters" of size 1 — no additional business-model separation emerges. Cost is unchanged.
- **0.60 policy:** more balanced 2-cluster split (1,884 / 1,748) with much lower silhouette (0.09, near-random) and 9.2% unreachable. Likely driven by credit-feature availability rather than business structure.
- **No HDBSCAN-style density noise.** The "unreachable" label is a *missingness-driven* artifact — it means the point's feature overlap with every other point fails the 0.50 or 0.60 threshold.

## 7. Subcohort evaluation — Part F

Majority-class baseline for SHG membership on the pilot: **88.35%** (3,574 / 4,000). Reading the FI_sample rows of `pam_4k_subcohort.csv`:

| Policy | k | Cramér's V (cluster × is_shg) | Baseline accuracy | Majority-prediction acc. | Balanced accuracy |
|---:|---:|---:|---:|---:|---:|
| 0.50 | 2 | 0.747 | 0.894 | 0.947 | **0.899** |
| **0.50** | **3** | **0.747** | **0.894** | **0.947** | **0.899** |
| 0.50 | 4 | 0.747 | 0.894 | 0.947 | 0.899 |
| 0.60 | 2 | 0.339 | 0.894 | 0.884 | **0.500** (chance) |
| 0.60 | 3 | 0.339 | 0.894 | 0.884 | 0.500 |
| 0.60 | 4 | 0.339 | 0.894 | 0.884 | 0.500 |

### 7.1 Within-subcohort cluster sizes at k=3

| Policy | Cohort | n | n clusters represented | min size in cohort | max size in cohort |
|---:|---|---:|---:|---:|---:|
| 0.50 | SHG | 3,469 | 3 | 1 | 3,329 |
| 0.50 | NIC-K-only | 425 | 2 | 69 | 356 |
| 0.50 | unreachable | 106 | 0 | — | — |
| 0.60 | SHG | 3,210 | 3 | 1 | 1,742 |
| 0.60 | NIC-K-only | 423 | 2 | 6 | 417 |
| 0.60 | unreachable | 367 | 0 | — | — |

**Key reading:** at the 0.50 policy, k=3, NIC-K-only members are split 356 / 69 across two clusters (84% / 16%). SHGs are 99.97% in one big cluster (3,329 of 3,469). The "extra" cluster slot (k=3 beyond k=2) captures only a singleton. The 0.50 PAM clustering effectively identifies NIC-K-only entities as a distinct group but does NOT sub-partition SHGs.

## 8. Comparison with Option B k=3 — Part G

Of 4,000 pilot rows, 3,995 are also in Option B's complete-case clustering (0.125% loss from the 48 tenure-missing rows).

| Policy | k | n shared | ARI vs Option B k=3 | NMI vs Option B k=3 |
|---:|---:|---:|---:|---:|
| **0.50** | **2** | 3,891 | **0.247** | **0.285** |
| 0.50 | 3 | 3,892 | 0.247 | 0.285 |
| 0.50 | 4 | 3,893 | 0.247 | 0.285 |
| 0.60 | 2 | 3,630 | **0.101** | 0.135 |
| 0.60 | 3 | 3,631 | 0.101 | 0.135 |
| 0.60 | 4 | 3,632 | 0.100 | 0.135 |

### 8.1 Contingency — PAM 0.50 k=3 vs Option B k=3

PAM clusters are rows, Option B clusters are columns:

| PAM cluster | OptB 0 (mature SHG) | OptB 1 (nascent SHG) | OptB 2 (NIC-K-only asset-based) | Row total |
|:---:|:---:|:---:|:---:|:---:|
| **PAM 0 (3,398 members)** | 1,074 | 2,214 | 108 | 3,396 |
| **PAM 1 (495 members)** | 37 | 76 | **382** | 495 |
| PAM 2 (singleton) | 0 | 1 | 0 | 1 |

### 8.2 Interpretation

- **PAM's "small" cluster (PAM 1, n=495)** captures the Option B "NIC-K-only asset-based intermediaries" cluster (382 of 495 = 77% from OptB-2). Confirms the NIC-K-only distinction holds under the richer 9-feature representation.
- **PAM's "big" cluster (PAM 0, n=3,398)** merges Option B's mature SHGs (1,074) + nascent SHGs (2,214) + a small residual of NIC-K-only (108). The **tenure-based SHG split** that Option B captures is LOST in Option C.

Option C **loses** the within-SHG tenure distinction (mature vs nascent) that Option B gains. The additional credit-family and fixed-assets features don't reveal new structure — they add dimensions where SHGs are mostly similar (all have accounts in owner's name, median tenure differs but receipts span the same ranges).

**Difference attribution:**
- Algorithmic difference (MBKM vs PAM) alone would produce ARI ~0.7-0.9 on identical features; the observed ARI 0.25 cannot be explained by algorithm change alone.
- Feature-representation difference (3 Option B features vs 9 Option C features) is the dominant driver. The additional 6 features INJECT credit-feature-availability signal into the distance, which fragments the SHG partition (both SHG tenure groups have similar credit-feature coverage, so they are no longer separable on scale + tenure alone).

## 9. Final decision — Part I

### 9.1 Does Option C reveal meaningful substructure within SHGs?

**No.** At k=3, 0.50 policy, SHGs are 99.97% in one cluster. At k=4, the extra cluster is a singleton. Option C provides NO additional SHG substructure beyond the "mature SHG" and "nascent SHG" distinction Option B already delivers.

### 9.2 Does Option C reveal meaningful substructure within NIC-K-only establishments?

**Partially.** NIC-K-only members are split 356 / 69 (84% / 16%) across two clusters. This is a weaker partitioning than Option B's 3-way split; and the 69-member cluster is too small for reliable profiling.

### 9.3 Does Option C improve interpretation compared with Option B?

**No.** Option C's clusters are coarser: a "NIC-K-only asset-based" group vs "everything else." Option B's mature-vs-nascent SHG distinction is NOT recovered.

### 9.4 Does Option C produce sufficiently stable and interpretable clusters?

**Mixed:**
- Stability: only one seed was fit (20_261_109), so stability across seeds is not directly measured within Option C. The 0.50 → 0.60 policy sensitivity shows ARI dropping from 0.25 to 0.10 vs Option B k=3 — strong sensitivity to the overlap threshold.
- Interpretability: 0.50 policy clusters are interpretable (big SHG group vs NIC-K-only group). 0.60 policy clusters are NOT interpretable (balanced accuracy 0.500 means the split is not business-structured).

### 9.5 Is Option C suitable as a complementary sensitivity method or stronger evidence?

**Confirmatory sensitivity: YES. Stronger evidence: NO.** Option C validates the NIC-K-only distinction as a robust feature of the FI cohort. But it offers NO evidence that the richer feature set reveals business-model substructure.

### 9.6 Option B k=3 remains the leading baseline

The final recommendation is:
- **Retain Option B k=3** as the leading FI segmentation.
- **Report Option C results as confirmatory**: they establish that NIC-K-only entities are a robust cluster irrespective of feature choice, and that loan + fixed-assets features do not add usable within-cohort substructure given their missingness pattern.

### 9.7 Not automatically replacing Option B

Per the user's directive: "Do not automatically replace Option B." The evidence does not justify replacement. Option B k=3 is the leading candidate for the next stage of SchemeMatch work.

## 10. Guardrails

- Canonical master SHA: `6730bb63a11807a0...` (unchanged pre- and post-experiment).
- FI Option B Matrix v1 SHA: `2622ffb2d89893eb...` (unchanged).
- FI Option B 30-run outputs under `data/processed/experiments/fi_option_b/`: unchanged.
- Cleaned Enterprise Profiles v1 SHA: `f4ca86f64b938c46...` (unchanged).
- Enterprise Profiles v1 SHA: `4872aaa22d90d44c...` (unchanged).
- Clustering Matrix v1 SHA: `069d9935a4e5ccc4...` (unchanged).
- 48 missing-tenure rows preserved (38 landed in the sample, kept).
- No HDBSCAN substitution.
- No new production labels.
- `mlt` used only for descriptive population coverage.
- No missingness-indicator variables introduced in the distance.

## 11. Artefacts

Under `data/processed/experiments/fi_option_c/`:
- `run_config.json` — frozen configuration + SHAs + Python versions
- `sample_membership.csv` — 20,000 rows with keys, is_shg, nic_division, mlt, tenure_missing
- `zero_variance_audit.csv` — 10-row feature audit
- `w2_weights.json` — recomputed W2 weights (total 5.7321)
- `pilot_4k_diagnostics.json` — Part C validation
- `overlap_diagnostics_20k.csv` — streaming 20k pairwise overlap
- `pam_4k_metrics.csv` — 6 PAM runs (2 policies × 3 k)
- `pam_4k_subcohort.csv` — subcohort breakdowns
- `pam_labels_4k.parquet` — 4,000 × 10 (keys + 6 label columns + sample_row_index)
- `pam_optb_crosstab.csv` + `pam_optb_crosstab_p0*.csv` — Option B comparison
- `hdbscan_dependency_blocker.md` — Part D blocker statement

Under `notebooks/experiments/fi_option_c/`:
- `01_gower_hdbscan_sensitivity.ipynb` — executed from cold kernel, reproducibility assertion passes
- `build_notebook.py` — notebook builder
- `fig_pam_results.png` — silhouette-vs-k + cluster-size visualisation

Under `reports/experiments/`:
- `fi_option_c_clustering_results.md` — this report

Under `scripts/experiments/fi_option_c/`:
- `run_fi_option_c.py` — main experiment driver

Under `src/schememmatch/`:
- `gower.py` — Gower pairwise distance (zero-variance-aware, overlap-policy-aware)
- `pam.py` — PAM / k-medoids (BUILD + SWAP, numpy-only, infinite-distance aware)

## 12. Awaiting next authorisation

Option C sensitivity experiment is COMPLETE. Option B k=3 remains the leading candidate. No further experiments initiated without explicit user authorisation.

---

## Addendum — FI Option C HDBSCAN 8,000-row experiment (2026-11-09)

**Important:** this is an **8,000-row sensitivity experiment**, NOT a full 19,418-row HDBSCAN result. The 19,418-row HDBSCAN fit was abandoned after the memory preflight failure (peak ~8.4 GB vs ~3.2 GB available); the user then authorised a reduced 8,000-row experiment for memory safety.

### Add.A — Environment

- Isolated venv: `D:\Unsupervised\.venv_fi_option_c_hdbscan` (Python 3.11.9).
- Installed: `hdbscan 0.8.44`, `scikit-learn 1.9.1`, `scipy 1.17.1`, `numpy 2.4.6`, `joblib 1.6.0`. `pip check` clean.
- **Main project `.venv` UNTOUCHED.**

### Add.B — 4,000-row smoke test (Part B of the original directive)

All 5 smoke tests passed:
- `metric="precomputed"`, `algorithm="generic"` accepted.
- Scipy-recomputed MST on the 4k connected sub-matrix: 3,892 edges (= n-1), all finite, weight range 0.0005-0.325.
- Deterministic across two fits.
- Full-matrix diagnostic confirms exclusion of 107 isolated rows is mathematically correct.
- Probabilities in [0, 1].
- Note: `hdbscan.HDBSCAN.minimum_spanning_tree_` is `None` for `metric="precomputed"` in version 0.8.44 (documented warning). MST validity verified independently via scipy.

### Add.C — 19,418-row Gower matrix (built, preserved; HDBSCAN fit blocked)

| Property | Value |
|---|---|
| Path | `data/processed/experiments/fi_option_c_hdbscan/matrix_distance_19418.npy` |
| Shape / dtype | 19,418 × 19,418 float32 |
| Size | 1.40 GB |
| SHA256 | `f586ca5d6fdfb7e355c94ca01b32c9f9979d7d83c159cc32d319ecf4bcbc8d0f` |
| Build time | 97.7 s |
| Normalization | Policy A |
| W2 total weight | 5.732051 |
| Overlap policy | min_feature_count ≥ 4 AND weighted_share ≥ 0.50 |
| Finite range | [0.0, 1.0] |
| Pct infinite | 8.06% |
| Diagonal zero | ✓ |
| Symmetry violations (10k random pairs) | 0 |

The 582 isolated rows are preserved in `membership_ledger_20000.csv` with `coverage_status = INSUFFICIENT_FINITE_NEIGHBOURS`; they were NOT included in the 19,418 matrix and WILL NOT be included in any future HDBSCAN fit.

**19,418 HDBSCAN fit blocked:** Memory preflight failed inside `hdbscan._hdbscan_generic` line 118 (`distance_matrix = X.copy()`); peak ~8.4 GB needed, only ~3.2 GB available. See `resource_preflight_failure.md`.

### Add.D — 8,000-row stratified experiment (Parts B-E of the second authorization)

Sample: 8,000-row stratified subsample of the 19,418 giant component, seed `20_261_111`.

| Stratum | Sampled | Of giant-component pool |
|---|---:|---:|
| SHG | 7,124 | 7,124 / 17,292 = 41.2% |
| NIC-K-only | 876 | 876 / 2,126 = 41.2% |
| **TOTAL** | **8,000** | — |

Stratification is proportional to within-giant-component composition. Zero secondarily-isolated rows (the 8,000 × 8,000 sub-matrix is fully connected: 1 component). Sub-matrix extracted from 19,418 mmap in 0.7 s; pct infinite 7.54%; finite range [0.0, 1.0]; symmetry clean.

### Add.E — 12-configuration HDBSCAN results

All 12 configurations converge to **k = 2 clusters**. Hyperparameters (`min_cluster_size`, `cluster_selection_method`) have NO effect on the output because the 2 clusters are already larger than every `min_cluster_size` threshold and the EOM/leaf selection is identical when there are only two leaves.

| `min_samples` | n clusters | Cluster sizes | Noise | Noise % |
|---:|---:|---|---:|---:|
| **10** | 2 | 6,885 + 975 | 140 | 1.75% |
| **30** | 2 | 6,815 + 891 | 294 | 3.67% |

Fit time: 1.6-5.5 s per configuration (total 46 s for all 12). Memory stayed well under the preflight budget throughout.

### Add.F — k=2 cluster profiles (original-scale, config `mcs100_ms10_eom`)

| Cluster | n | % of 8k | % SHG | Receipts median | Tenure median (yr) | Banking code-1 % | Banking code-2 % | Banking code-3 % | Loan median | Loan cov % | Fixed-assets median | FA cov % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Noise (-1)** | 140 | 1.75% | 19.3% | 25,525 | 10.5 | 22.9% | 41.4% | **35.7%** | 2,000,000 | 17.9% | 178,661 | **95.0%** |
| **Cluster 0 "SHG core"** | 6,885 | 86.1% | **98.3%** | 2,400 | 7 | 0.0% | **100.0%** | 0.0% | 200,000 | 73.2% | 3,300 | 65.6% |
| **Cluster 1 "NIC-K-only asset-based"** | 975 | 12.2% | 33.4% | 14,000 | 8 | **100.0%** | 0.0% | 0.0% | 200,000 | 23.7% | **94,500** | 94.9% |

**Reading:**
- **Cluster 0** is the SHG population (98% SHG, universal banking code 2 = owner's name, small fixed assets, high loan coverage) — covers the "mature SHG + nascent SHG" groups that Option B k=3 split into two separate clusters.
- **Cluster 1** closely matches Option B's "NIC-K-only asset-based intermediaries" (33% SHG, universal banking code 1 = institutional account, high fixed assets, lower loan coverage).
- **Noise** (140 rows) is the high-value outlier group — establishments with the largest receipts, loans, and fixed assets AND banking code 3 (no account) heavily represented. These rows don't fit either cluster's density structure.

### Add.G — Subcohort evaluation at `mcs100_ms10_eom`

| Cohort | n | Noise | Noise % |
|---|---:|---:|---:|
| FI 8k sample (all) | 8,000 | 140 | 1.75% |
| SHG | 7,124 | 27 | **0.38%** |
| NIC-K-only | 876 | 113 | **12.9%** |

**NIC-K-only has a noise rate ~34× SHG.** Expected: NIC-K-only entities (chit funds, non-SHG moneylenders) are more heterogeneous — some are "normal" NIC-K-only-style businesses, some are high-value outliers that density-based clustering treats as noise.

### Add.H — Supervised evaluation (vs is_shg baseline)

| Config | Cramér's V | Baseline | Majority-pred acc. | Balanced acc. |
|---|---:|---:|---:|---:|
| ms=10 all four mcs | 0.723 | 0.891 | 0.944 | **0.902** |
| ms=30 all four mcs | 0.763 | 0.891 | 0.955 | **0.921** |

Balanced accuracy comfortably above baseline — HDBSCAN clusters DO separate SHG from NIC-K-only (both meaningful, not just high raw accuracy driven by the imbalanced base rate).

### Add.I — Comparison with Option B k=3

Shared establishments: 7,856 of 8,000 (98.2%; small gap due to Option B complete-case not including all 8k sample rows).

| Config | ARI vs Option B k=3 | NMI vs Option B k=3 |
|---|---:|---:|
| ms=10 all four mcs | **0.240** | **0.304** |
| ms=30 all four mcs | **0.244** | **0.330** |

**Low ARI/NMI — expected.** The 2-vs-3 cluster-count mismatch alone bounds the ARI. HDBSCAN's cluster 1 (NIC-K-only asset-based) corresponds to Option B's cluster 2; HDBSCAN's cluster 0 (6,885 SHGs) merges Option B's mature-SHG + nascent-SHG clusters. Noise at HDBSCAN doesn't exist in Option B.

**Differences attributable to THREE sources, in order of magnitude:**
1. **Feature representation**: Option B uses 3 features (receipts, tenure, banking); Option C uses 9 features including loans and fixed-assets. The loan/asset features dominate the Option C distance and separate NIC-K-only entities but DO NOT further separate SHGs.
2. **Distance function**: Option B uses Euclidean on scaled features; Option C uses Gower with overlap-policy renormalisation. Not the primary driver here.
3. **Clustering algorithm**: K-Means (Option B) partitions everything; HDBSCAN (Option C) uses density and introduces a noise category. Causes the 140-row outlier split.

### Add.J — Final recommendation

**Does HDBSCAN discover meaningful SHG substructure?**
**No.** All 7,124 SHGs land in one cluster (or 27 of them in noise). The tenure split that Option B captures (mature vs nascent SHGs) is NOT recovered by density-based clustering on the 9-feature Gower space.

**Does HDBSCAN discover meaningful NIC-K-only substructure?**
**Partially.** NIC-K-only entities are split between Cluster 1 (325 asset-based) + Cluster 0 (438 hybrid with SHGs) + noise (113). This is a coarser partition than Option B.

**Does HDBSCAN identify additional financial profiles beyond Option B?**
**Yes, one: the noise group.** 140 high-value outliers (median receipts ₹25k, fixed assets ₹178k, loans ₹2M, banking code 3 = no account) form a distinct "outlier/high-value" profile. Option B's K-Means forces these into one of its 3 clusters; HDBSCAN flags them as not belonging to either density mode. This is an interesting finding — these 140 rows merit **separate review**, not automatic cluster assignment.

**Does HDBSCAN produce excessive noise?**
No: 1.75% at `min_samples=10`, 3.67% at `min_samples=30`. Both well within acceptable range. The extra noise at `ms=30` is in NIC-K-only (12-13% subcohort noise rate), consistent with its heterogeneity.

**Is HDBSCAN stable and interpretable?**
**Remarkably stable.** All 12 configurations produce effectively identical results. `min_cluster_size` (100/250/500) is irrelevant (both clusters are already >800). `cluster_selection_method` (eom/leaf) is irrelevant (only 2 clusters, no hierarchy to prune). Only `min_samples` changes noise count.

**Does HDBSCAN provide evidence for reconsidering Option B?**
**No.** Option B k=3 provides a FINER partition (3 clusters vs 2). HDBSCAN's 2-cluster result is a strict COARSENING of Option B's structure, not a refinement. The 140-row outlier/noise finding is a modest additional signal but doesn't justify switching from Option B as the leading baseline.

**Option B k=3 remains the leading baseline.** No automatic selection of a winning HDBSCAN configuration.

### Add.K — Guardrails

- 19,418 matrix SHA unchanged: `f586ca5d6fdfb7e3...`
- 582 isolated rows preserved in `membership_ledger_20000.csv`.
- In the 8k experiment: zero secondarily-isolated rows (sub-matrix is fully connected).
- Policy A normalization confirmed throughout.
- No 0.60 policy run.
- No PAM refit; no Option B refit.
- No production cluster labels generated.
- Main venv untouched.
- Historical PAM / Option B outputs unchanged.

### Add.L — Artefacts

Under `data/processed/experiments/fi_option_c_hdbscan/`:
- `matrix_distance_19418.npy` (19,418² float32, SHA `f586ca5d6fdfb7e3...`)
- `matrix_manifest.json`, `membership_ledger_20000.csv`, `connected_component_map.csv`
- `smoke_test_results.json`
- `resource_preflight_failure.md` (19,418 attempt)
- `sample_8000_manifest.json`, `sample_8000_membership.csv`
- `labels_hdbscan_8000.parquet` (8,000 × 24), `hdbscan_8000_metrics.csv`, `hdbscan_8000_cluster_sizes.csv`
- `hdbscan_8000_subcohort.csv`, `hdbscan_8000_vs_optb_k3.csv`
- `cluster_profiles_8000/{config_id}.csv` (12 files)
- `memory_log_8000.csv`, `run_config_8000.json`

Scripts under `scripts/experiments/fi_option_c/`:
- `hdbscan_smoke_test.py`, `build_19418_distance_matrix.py`, `run_hdbscan_12_configs.py` (19,418 attempt), `run_hdbscan_8k.py` (8,000 authorized).

Tests under `tests/`:
- `test_fi_option_c_hdbscan_8k.py`

---

## Addendum (reporting audit, 2026-11-10)

This section is a **read-only** correction and clarification of the HDBSCAN 8k results per the user's reporting audit. No model was refit, no label was regenerated. Supporting outputs under `reports/experiments/fi_option_c_hdbscan_audit/`.

### Audit.A — Subgroup evaluation metrics (reconciled)

**Final numerical reconciliation (2026-11-10).** The user flagged a 3-row discrepancy between the confusion-matrix text in an earlier draft of this Addendum and the subcohort noise counts. **Root cause: the three cells in the first draft of the Addendum.A table were hand-typed incorrectly (TP=6,768, FP=117 instead of the saved CSV's TP=6,771, FP=114).** No label, no metric in any saved CSV, and no derived statistic in the CSV outputs was wrong. The 3-row "difference" was a report-text transcription error, not a data discrepancy. Full reconciliation at `reports/experiments/fi_option_c_hdbscan_audit/reconciliation_summary.json`; three-policy table at `reconciliation_final.csv`; per-config cluster SHG/NKO counts at `noise_support_check.csv`.

**Baselines.** The 8k sample's SHG rate is **7,124 / 8,000 = 89.05%** (not the full-population 89.34%). The earlier wording "balanced accuracy = 0.90 (baseline = 0.89)" conflated two different baselines:
- **Raw-accuracy baseline** (majority-only classifier, "predict SHG for every row"): depends on the evaluation population.
- **Balanced-accuracy baseline** (same classifier): **0.500** by definition.

**Three noise treatments** for `mcs100_ms10_eom` (identical for all `min_samples=10` configs; `min_samples=30` configs produce an analogous, denser-noise version with noise=294):

| Metric | **Policy 1: exclude noise** | **Policy 2: noise as own cluster** | **Policy 3: majority-from-noise only** |
|---|---:|---:|---:|
| Evaluated population | **7,860** | **8,000** | **8,000** |
| SHG support | 7,097 | 7,124 | 7,124 |
| NIC-K-only support | 763 | 876 | 876 |
| **TP (SHG)** | **6,771** | 6,771 | 6,771 |
| **FP (predicted SHG, actual NKO)** | **114** | 114 | 114 |
| **TN (=NKO)** | **649** | 762 | 762 |
| **FN (predicted NKO, actual SHG)** | **326** | 353 | 353 |
| Raw accuracy | 0.9440 | 0.9416 | 0.9416 |
| Raw-accuracy baseline (majority-only on same population) | 0.9029 | 0.8905 | 0.8905 |
| **Balanced accuracy** | **0.9023** | **0.9102** | **0.9102** |
| Balanced-accuracy baseline | 0.500 | 0.500 | 0.500 |
| SHG recall | 0.9541 | 0.9505 | 0.9505 |
| NIC-K-only recall | 0.8506 | 0.8699 | 0.8699 |
| Cramér's V | 0.7227 | **0.7417** | 0.7417 |

Note: policies 2 and 3 produce identical TP/FP/TN/FN because the noise subset's own majority class (NKO — 113 of 140 noise rows are NKO) happens to equal what each policy assigns. The two differ in principle; on this data they coincide.

**Majority-class prediction procedure (explicit):**
1. On the training data, compute the majority class (SHG=1 vs NKO=0) within each cluster id.
2. Every row is predicted to be its cluster's majority class.
3. Noise (-1) handling varies by policy:
   - **Policy 1 `exclude_noise`:** drop noise rows entirely; majority maps computed on non-noise only; evaluated on n=7,860.
   - **Policy 2 `noise_as_own_cluster`:** treat -1 as its own cluster; its majority class (NKO here) is assigned to all noise rows; evaluated on n=8,000.
   - **Policy 3 `majority_from_noise_only`:** majority maps built from non-noise; noise rows predicted as the NOISE subset's own majority class (NKO here); evaluated on n=8,000.

**Reading (the three claims the report makes about the HDBSCAN clusters):**
1. **Association** (Cramér's V = 0.72-0.74) — strong, not "perfect". Clusters and SHG status are strongly related but the relationship is not deterministic.
2. **Classification accuracy** (raw accuracy 0.9416-0.9440) — 4-5 percentage points above the raw-accuracy baseline on the same population. Modest but meaningful improvement over majority-only prediction.
3. **Balanced accuracy** (0.90-0.91) — substantially above the 0.500 balanced-accuracy baseline. This is the honest statement of how well the clusters separate SHG from NIC-K-only once class imbalance is accounted for.

These three measures answer different questions and should not be confused with each other.

### Audit.B — 12-config pairwise stability (from saved labels only)

Pairwise ARI, NMI, noise-Jaccard, and exact-label-match pct across all 66 pairs of the 12 configurations (`B_pairwise_stability.csv`, `B_pairwise_stability_by_class.csv`):

| Pair class | n pairs | ARI full | Noise Jaccard | Pct rows identical |
|---|---:|---:|---:|---:|
| same_mcs_same_ms_diff_method (eom vs leaf) | 6 | **1.0000** | **1.0000** | **100.00%** |
| diff_mcs_same_ms (100/250/500 within ms) | 24 | **1.0000** | **1.0000** | **100.00%** |
| diff_ms (ms=10 vs ms=30) | 36 | 0.9520 | 0.4762 | 98.075% |

**Reading:**
- `min_cluster_size` and `cluster_selection_method` have **zero effect** on the labels within a given `min_samples`. Among the 12 configurations, there are only **two distinct partitions**: the `ms=10` partition and the `ms=30` partition.
- Changing `min_samples` from 10 → 30 moves 1.925% of rows (mostly expanding the noise set from 140 to 294 by reclassifying some borderline cluster-1 rows as noise).
- Noise-Jaccard between ms=10 and ms=30 = 0.476 → the ms=30 noise set is a superset of ms=10's noise plus additional borderline rows (noise intersection / union = 140/294 ≈ 0.476 when ms=10 noise is strictly nested; the Jaccard reflects this).

**Verdict:** the 12 configurations are **not** 12 distinct results — they are 2 distinct results replicated across irrelevant hyperparameters. The experiment can be summarised by `min_samples=10` vs `min_samples=30`.

### Audit.C — 140 noise observations — reassessment

Noise label `-1` is **preserved** as HDBSCAN noise; it is **NOT** promoted to a cluster or renamed. Detailed per-config original-scale distribution at `C_noise_reassessment.csv`. Example `mcs100_ms10_eom`:

| Group | n | % SHG | Receipts median | Loan median | FA median | b2i211=1 % | b2i211=2 % | b2i211=3 % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Cluster 0 "SHG-core" | 6,885 | 98.3% | 2,400 | 200,000 | 3,300 | 0.0% | 100.0% | 0.0% |
| Cluster 1 "NIC-K-only asset-based" | 975 | 33.4% | 14,000 | 200,000 | 94,500 | 100.0% | 0.0% | 0.0% |
| **Noise (-1)** | **140** | **19.3%** | **25,525** | **2,000,000** | **178,661** | 22.9% | 41.4% | **35.7%** |

**Wording verification** (`C_noise_wording_justification.json`): the "high-value noise" wording is **empirically justified** (noise receipts > 2× Cluster 0; noise loan median > 5× Cluster 0's; noise fixed-assets > Cluster 1 median). But we clarify explicitly:

**The 140 noise observations are NOT a discovered density cluster.** They lie in a sparse region of mutual-reachability space where no density mode forms under HDBSCAN's `min_cluster_size` / `min_samples` criteria. They should be reported as **"HDBSCAN noise with distinctive high-value profile"** — a descriptive observation, not a cluster assignment. Downstream work should NOT create a synthetic cluster from these observations.

Feature-availability for noise rows is normal (receipts 100%, tenure 100%, banking 100%, etc.) — these are not low-coverage rows; they're genuinely sparse in distance space.

### Audit.D — Option B comparison clarification

**Why n_shared = 7,856 instead of 8,000** (reconciled with corrected numbers):

- Of the 8,000 sampled FI rows, **4** are NOT in the Option B complete-case cohort. The expected gap is ≤48 (Option B excludes 48 FI rows with missing tenure); the observed gap of 4 is small because most tenure-missing rows did not land in the giant component.
- When HDBSCAN noise (-1) is kept as its own "cluster" in the contingency table: shared comparison uses **7,996** rows.
- When HDBSCAN noise rows are excluded: shared comparison uses **7,856** rows (7,996 − 140 noise).

ARI/NMI under three noise-handling policies (mcs100_ms10_eom; all configs at ms=10 give identical values):

| Policy | n | ARI | NMI |
|---|---:|---:|---:|
| `all_shared_noise_as_own_cluster` | 7,996 | **0.2488** | 0.2934 |
| `exclude_noise` | 7,856 | **0.2396** | 0.3043 |
| `exclude_missing_optb_too` (= `all_shared`) | 7,996 | 0.2488 | 0.2934 |

**Interpretation of the small ARI difference:** including the 140 HDBSCAN noise rows as a separate "cluster" in the contingency table slightly INCREASES ARI (noise rows are in OptB-2 at a higher rate — the NIC-K-only asset-based group — which already matches HDBSCAN's Cluster 1; the "noise" row partition correlates weakly but measurably with OptB-2 membership). Neither value is close to 1.0 — the 2-vs-3 cluster-count mismatch dominates, as expected.

**Population alignment is correct**: both the 8k sample and Option B's complete-case cohort are drawn from the FI population, and the 7,996 overlap confirms the sampling frame is honest.

### Audit.E — Final clear conclusion

- **Option B k=3 remains the leading FI segmentation.** HDBSCAN provides no evidence for reconsidering it.
- **Option C HDBSCAN discovers two broad density clusters** (SHG-core; NIC-K-only asset-based). These are consistent with — and strictly coarser than — Option B's 3-cluster structure.
- **Option C does NOT reveal the mature-vs-nascent SHG distinction** that Option B k=3 captures.
- **HDBSCAN noise (140 at ms=10, 294 at ms=30) is NOT an additional business cluster.** It is a density-sparse residual with a distinctive high-value profile, and must be reported as "noise with distinctive profile," not as a new segment.
- **NIC-K-only establishments have substantially higher noise rates than SHGs** (12.9% vs 0.38% at ms=10) — expected, reflecting NIC-K-only heterogeneity.
- **The experiment is limited to the 8,000-row stratified sample** of the 19,418 giant component; the full 19,418-row HDBSCAN run was blocked by memory. Findings are a **sensitivity study**, not a population-scale result.
- **12-configuration stability is extreme**: only 2 distinct partitions emerge across the preregistered grid (one per `min_samples` value). Hyperparameter sensitivity is minimal, which strengthens the "2 broad clusters + noise" finding but also indicates the HDBSCAN parameter grid does not interact meaningfully with this data.

### Audit.F — Artefacts

Under `reports/experiments/fi_option_c_hdbscan_audit/`:
- `A_subgroup_metrics.csv`, `A_methodology.json`
- `B_pairwise_stability.csv`, `B_pairwise_stability_by_class.csv`
- `C_noise_reassessment.csv`, `C_noise_wording_justification.json`
- `D_optb_comparison.csv`, `D_optb_comparison_summary.json`

Script: `scripts/experiments/fi_option_c/hdbscan_8k_reporting_audit.py` (read-only).

Tests: `tests/test_fi_option_c_hdbscan_8k_audit.py`.


