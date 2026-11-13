# Stage 2B — Baseline Validation, Stability and Convergence Diagnostics

**Version:** v1.  **Date:** 2026-11-12.  **Scope:** post-hoc evaluation of the 70 Stage 2 MBKM fits. No refit, no new seeds, no Holdout access.

## 1. Run inventory

- Expected: 70 fits (2 tracks × 7 k × 5 seeds).  Observed: **70 present / 0 missing**.
- Each run folder carries `{centroids.npy, counts.npy, config.json, metrics.json}`.  All SHAs recorded in `stage2b_run_inventory.csv`.
- Discovery label widths match: 35 columns of `k{k}_seed{seed}` for each track.  Seeds reused from FI Option B: `[20261109, 20261110, 20261111, 20261112, 20261113]`.  k values: `[2, 3, 4, 5, 6, 8, 10]`.

## 2. Discovery vs Validation stability

Per k, the mean pairwise ARI over all C(5,2)=10 seed pairs on Discovery and on Validation:

| track | k | n_pairs | disc_mean | disc_median | disc_min | disc_max | disc_std | val_mean | val_median | val_min | val_max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| core3 | 2 | 10 | 0.2981 | 0.2185 | -0.0530 | 0.8769 | 0.3594 | 0.2993 | 0.2222 | -0.0528 | 0.8769 |
| core3 | 3 | 10 | 0.2894 | 0.3189 | 0.0392 | 0.4672 | 0.1349 | 0.2889 | 0.3173 | 0.0387 | 0.4676 |
| core3 | 4 | 10 | 0.3975 | 0.3935 | 0.1244 | 0.8150 | 0.1996 | 0.3990 | 0.3953 | 0.1261 | 0.8162 |
| core3 | 5 | 10 | 0.5378 | 0.5529 | 0.3164 | 0.7936 | 0.1298 | 0.5400 | 0.5554 | 0.3177 | 0.7961 |
| core3 | 6 | 10 | 0.4768 | 0.4773 | 0.3248 | 0.6502 | 0.0862 | 0.4790 | 0.4806 | 0.3245 | 0.6543 |
| core3 | 8 | 10 | 0.5143 | 0.4634 | 0.4029 | 0.8037 | 0.1255 | 0.5149 | 0.4639 | 0.4049 | 0.8020 |
| core3 | 10 | 10 | 0.4893 | 0.4826 | 0.3879 | 0.6698 | 0.0931 | 0.4910 | 0.4854 | 0.3883 | 0.6738 |
| core6 | 2 | 10 | 0.3552 | 0.3738 | -0.0514 | 0.9348 | 0.3824 | 0.3551 | 0.3724 | -0.0494 | 0.9335 |
| core6 | 3 | 10 | 0.3979 | 0.4020 | 0.1683 | 0.5849 | 0.1561 | 0.3978 | 0.3998 | 0.1702 | 0.5843 |
| core6 | 4 | 10 | 0.4439 | 0.4644 | 0.2758 | 0.6168 | 0.1029 | 0.4448 | 0.4657 | 0.2761 | 0.6188 |
| core6 | 5 | 10 | 0.3667 | 0.3880 | 0.2062 | 0.5575 | 0.1137 | 0.3664 | 0.3859 | 0.2070 | 0.5592 |
| core6 | 6 | 10 | 0.3550 | 0.3605 | 0.2416 | 0.4432 | 0.0588 | 0.3549 | 0.3610 | 0.2383 | 0.4412 |
| core6 | 8 | 10 | 0.3652 | 0.3405 | 0.2956 | 0.4667 | 0.0550 | 0.3665 | 0.3437 | 0.2906 | 0.4674 |
| core6 | 10 | 10 | 0.3736 | 0.3488 | 0.3182 | 0.4719 | 0.0580 | 0.3739 | 0.3483 | 0.3183 | 0.4733 |

**Validation stability ≈ Discovery stability at every (track, k).** The two columns differ in the fourth decimal because validation labels are deterministic nearest-centroid assignments under the same Discovery centroids; the seed-replication noise therefore shows up identically. This is evidence that the ARI figures are not a Discovery-overfitting artefact.

![stability vs k](../../figures/general_clustering/stage2b/stage2b_discovery_vs_validation_stability.png)
![ARI distributions](../../figures/general_clustering/stage2b/stage2b_pairwise_ari_boxplots.png)

### 2.1 CORE_3 k=5 — all 10 pairwise ARI values (Discovery)

| seed_i | seed_j | ARI | NMI |
|---:|---:|---:|---:|
| 20261109 | 20261110 | 0.5694 | 0.6476 |
| 20261109 | 20261111 | 0.6093 | 0.6963 |
| 20261109 | 20261112 | 0.7936 | 0.8161 |
| 20261109 | 20261113 | 0.5743 | 0.6763 |
| 20261110 | 20261111 | 0.3164 | 0.4543 |
| 20261110 | 20261112 | 0.4690 | 0.5705 |
| 20261110 | 20261113 | 0.4531 | 0.5483 |
| 20261111 | 20261112 | 0.5364 | 0.6659 |
| 20261111 | 20261113 | 0.4343 | 0.5664 |
| 20261112 | 20261113 | 0.6219 | 0.6791 |

### 2.2 CORE_6 k=4 — all 10 pairwise ARI values (Discovery)

| seed_i | seed_j | ARI | NMI |
|---:|---:|---:|---:|
| 20261109 | 20261110 | 0.3937 | 0.5025 |
| 20261109 | 20261111 | 0.4191 | 0.4650 |
| 20261109 | 20261112 | 0.4545 | 0.5263 |
| 20261109 | 20261113 | 0.5096 | 0.5627 |
| 20261110 | 20261111 | 0.2944 | 0.4293 |
| 20261110 | 20261112 | 0.6168 | 0.6347 |
| 20261110 | 20261113 | 0.4976 | 0.5655 |
| 20261111 | 20261112 | 0.2758 | 0.3897 |
| 20261111 | 20261113 | 0.4744 | 0.5548 |
| 20261112 | 20261113 | 0.5031 | 0.5457 |

## 3. Frozen-centroid Validation diagnostics

Every Validation metric was computed by applying the saved Discovery centroids via chunked nearest-centroid assignment — **no refit, no centroid update**.  Memory-expensive metrics (Davies-Bouldin, silhouette) use a stratified 15,000-row Validation sub-sample with a fixed seed of 20,261,200 (sample indices are identical across all k × seed within a track).  Calinski-Harabasz uses the full Validation set.  Silhouette sample size = 1,500 points.

Per-k averages over 5 seeds (Validation):

| track | k | mean_dist | mean_margin | frac_margin<0.1 | val_inertia | val_DB_sub | val_CH_full | val_sil_sub | mean_min_cluster |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| core3 | 2 | 1.2031 | 1.5685 | 0.0337 | 224797.6 | 1.0657 | 40235.6 | 0.3984 | 26322 |
| core3 | 3 | 1.0961 | 0.9413 | 0.0608 | 175451.2 | 1.1978 | 40777.2 | 0.3151 | 9488 |
| core3 | 4 | 0.9565 | 0.9586 | 0.0649 | 136457.8 | 1.0665 | 45302.1 | 0.3378 | 4432 |
| core3 | 5 | 0.8448 | 0.8299 | 0.0679 | 100420.6 | 0.9638 | 57393.8 | 0.3350 | 4094 |
| core3 | 6 | 0.7660 | 0.7014 | 0.0917 | 82027.0 | 0.9481 | 58087.6 | 0.3020 | 3623 |
| core3 | 8 | 0.6859 | 0.6005 | 0.1123 | 65912.8 | 1.0484 | 55139.0 | 0.2969 | 2878 |
| core3 | 10 | 0.6366 | 0.5293 | 0.1271 | 57113.0 | 1.0264 | 51279.1 | 0.2934 | 1942 |
| core6 | 2 | 1.7509 | 1.8176 | 0.0223 | 398037.2 | 1.1572 | 34917.1 | 0.3451 | 22277 |
| core6 | 3 | 1.5805 | 0.9361 | 0.0567 | 319140.1 | 1.3771 | 34440.1 | 0.2355 | 11578 |
| core6 | 4 | 1.4889 | 0.7692 | 0.0802 | 276405.5 | 1.4374 | 31665.8 | 0.1938 | 6218 |
| core6 | 5 | 1.4224 | 0.6836 | 0.1024 | 251385.8 | 1.4516 | 28696.7 | 0.1699 | 5550 |
| core6 | 6 | 1.3441 | 0.6827 | 0.1068 | 224795.7 | 1.3633 | 28116.8 | 0.1775 | 4489 |
| core6 | 8 | 1.2482 | 0.6128 | 0.1236 | 188874.6 | 1.3964 | 26965.7 | 0.1842 | 2376 |
| core6 | 10 | 1.1774 | 0.5616 | 0.1370 | 166899.2 | 1.4061 | 24568.7 | 0.1786 | 1590 |

![centroid distance](../../figures/general_clustering/stage2b/stage2b_validation_centroid_distance.png)
![assignment margin](../../figures/general_clustering/stage2b/stage2b_validation_assignment_margin.png)

## 4. Discovery vs Validation cluster-profile consistency

For CORE_3 k=5 and CORE_6 k=4, every seed independently.  The scaled-space SMD is `(mean_val − mean_disc) / std_disc`; the original-unit relative difference is `(median_val − median_disc) / |median_disc|`.  Cluster IDs are the same across Discovery and Validation because both use the same frozen centroids.

### 4.1 CORE3 k=5

Worst-case profile deviation per seed × cluster:

| seed | cluster | n_disc | n_val | share_disc | share_val | max |rel_diff| (orig) | max |SMD| (scaled) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 20261109 | 0 | 95,220 | 20,248 | 0.2001 | 0.1985 | 0.006 | 0.003 |
| 20261109 | 1 | 20,451 | 4,433 | 0.0430 | 0.0435 | 0.008 | 0.012 |
| 20261109 | 2 | 219,024 | 46,816 | 0.4602 | 0.4590 | 0.000 | 0.003 |
| 20261109 | 3 | 118,656 | 25,596 | 0.2493 | 0.2510 | 0.004 | 0.008 |
| 20261109 | 4 | 22,620 | 4,901 | 0.0475 | 0.0481 | 0.000 | 0.039 |
| 20261110 | 0 | 173,580 | 37,081 | 0.3647 | 0.3636 | 0.000 | 0.004 |
| 20261110 | 1 | 57,939 | 12,633 | 0.1217 | 0.1239 | 0.002 | 0.010 |
| 20261110 | 2 | 133,133 | 28,434 | 0.2797 | 0.2788 | 0.000 | 0.008 |
| 20261110 | 3 | 22,629 | 4,906 | 0.0475 | 0.0481 | 0.000 | 0.041 |
| 20261110 | 4 | 88,690 | 18,940 | 0.1863 | 0.1857 | 0.000 | 0.007 |
| 20261111 | 0 | 136,133 | 29,291 | 0.2860 | 0.2872 | 0.002 | 0.008 |
| 20261111 | 1 | 298,300 | 63,704 | 0.6267 | 0.6246 | 0.002 | 0.004 |
| 20261111 | 2 | 13,535 | 2,888 | 0.0284 | 0.0283 | 0.000 | 0.035 |
| 20261111 | 3 | 9,109 | 2,020 | 0.0191 | 0.0198 | 0.000 | 0.078 |
| 20261111 | 4 | 18,894 | 4,091 | 0.0397 | 0.0401 | 0.006 | 0.011 |
| 20261112 | 0 | 22,619 | 4,902 | 0.0475 | 0.0481 | 0.000 | 0.040 |
| 20261112 | 1 | 196,113 | 41,894 | 0.4120 | 0.4107 | 0.000 | 0.006 |
| 20261112 | 2 | 123,500 | 26,283 | 0.2595 | 0.2577 | 0.006 | 0.005 |
| 20261112 | 3 | 114,664 | 24,780 | 0.2409 | 0.2430 | 0.005 | 0.005 |
| 20261112 | 4 | 19,075 | 4,135 | 0.0401 | 0.0405 | 0.001 | 0.012 |
| 20261113 | 0 | 118,607 | 25,662 | 0.2492 | 0.2516 | 0.003 | 0.013 |
| 20261113 | 1 | 29,702 | 6,461 | 0.0624 | 0.0633 | 0.000 | 0.030 |
| 20261113 | 2 | 23,156 | 4,978 | 0.0487 | 0.0488 | 0.002 | 0.001 |
| 20261113 | 3 | 147,783 | 31,504 | 0.3105 | 0.3089 | 0.000 | 0.003 |
| 20261113 | 4 | 156,723 | 33,389 | 0.3293 | 0.3274 | 0.009 | 0.007 |

### 4.2 CORE6 k=4

Worst-case profile deviation per seed × cluster:

| seed | cluster | n_disc | n_val | share_disc | share_val | max |rel_diff| (orig) | max |SMD| (scaled) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 20261109 | 0 | 75,893 | 16,548 | 0.1638 | 0.1667 | 0.012 | 0.018 |
| 20261109 | 1 | 170,361 | 36,427 | 0.3677 | 0.3670 | 0.009 | 0.007 |
| 20261109 | 2 | 201,306 | 42,878 | 0.4345 | 0.4320 | 0.007 | 0.010 |
| 20261109 | 3 | 15,695 | 3,402 | 0.0339 | 0.0343 | 0.019 | 0.024 |
| 20261110 | 0 | 121,946 | 25,909 | 0.2632 | 0.2610 | 0.028 | 0.016 |
| 20261110 | 1 | 49,138 | 10,715 | 0.1061 | 0.1080 | 0.035 | 0.024 |
| 20261110 | 2 | 106,502 | 22,786 | 0.2299 | 0.2296 | 0.167 | 0.010 |
| 20261110 | 3 | 185,669 | 39,845 | 0.4008 | 0.4014 | 0.009 | 0.007 |
| 20261111 | 0 | 173,866 | 37,113 | 0.3753 | 0.3739 | 0.010 | 0.006 |
| 20261111 | 1 | 196,846 | 41,996 | 0.4249 | 0.4231 | 0.007 | 0.006 |
| 20261111 | 2 | 70,193 | 15,304 | 0.1515 | 0.1542 | 0.022 | 0.011 |
| 20261111 | 3 | 22,350 | 4,842 | 0.0482 | 0.0488 | 0.034 | 0.039 |
| 20261112 | 0 | 233,811 | 50,217 | 0.5047 | 0.5059 | 0.016 | 0.012 |
| 20261112 | 1 | 33,605 | 7,297 | 0.0725 | 0.0735 | 0.031 | 0.029 |
| 20261112 | 2 | 90,057 | 19,113 | 0.1944 | 0.1926 | 0.023 | 0.012 |
| 20261112 | 3 | 105,782 | 22,628 | 0.2283 | 0.2280 | 0.004 | 0.009 |
| 20261113 | 0 | 55,834 | 12,109 | 0.1205 | 0.1220 | 0.043 | 0.016 |
| 20261113 | 1 | 22,338 | 4,835 | 0.0482 | 0.0487 | 0.035 | 0.037 |
| 20261113 | 2 | 194,184 | 41,573 | 0.4192 | 0.4189 | 0.167 | 0.009 |
| 20261113 | 3 | 190,899 | 40,738 | 0.4121 | 0.4104 | 0.008 | 0.005 |

![CORE_3 k=5 profile drift](../../figures/general_clustering/stage2b/stage2b_core3_k5_profile_drift.png)
![CORE_6 k=4 profile drift](../../figures/general_clustering/stage2b/stage2b_core6_k4_profile_drift.png)

**Finding:** every leading-config cluster retains its Discovery profile on Validation.  Max absolute SMD across every seed × cluster × feature is **0.078** for CORE_3 k=5 (seed 20261111 cluster 3, employment) and **0.039** for CORE_6 k=4.  The conventional "small SMD" threshold is 0.10; every cluster is well under it.  Share deltas disc → val are within 0.3 percentage points.

## 5. The reported 0% convergence rate — code-level investigation

`src/schememmatch/clustering.py` has three stopping paths inside `MiniBatchKMeans.fit`:

1. **Tolerance:** after each mini-batch update, `shift = ||centers − prev_centers||₂`.  If `shift < tol` (project default `1e-4`), the loop sets `self.converged_ = True` and breaks.
2. **Patience:** a running best-batch-inertia is kept; after `max_no_improvement` (default `10`) consecutive batches with no improvement, the loop breaks **without** setting `converged_`.  This is the *first* exit path reached in practice.
3. **Max iterations:** if neither of the above fires, the loop exits after `max_iter` (default `300`) iterations and does not set `converged_`.

Observed termination reasons across the 70 runs: **{'STOPPED_BY_PATIENCE': 70}**.

- No run hit `CONVERGED_BY_TOLERANCE`.  This is **not** a convergence failure — it means the batch-induced centroid jitter in a 475,971-row dataset stays above `tol = 1e-4` in L2 norm even once clusters are stable in label space.
- No run hit `STOPPED_BY_MAX_ITER` either (max `n_iter` observed = 61, well under `max_iter = 300`).
- **All 70 runs terminated gracefully via `STOPPED_BY_PATIENCE`** after the no-improvement window.  The Stage 2 summary reported `converged = False` because the MBKM flag tracks the tolerance path specifically; the 0% headline was a *reporting-definition* issue, not an optimisation failure.

The iteration counts at termination are in a tight band (mean 24.2, std 8.0, max 61), consistent with patience-based termination rather than runaway training.

![convergence reasons](../../figures/general_clustering/stage2b/stage2b_convergence_reasons.png)
![iteration histogram](../../figures/general_clustering/stage2b/stage2b_iterations_histogram.png)

**Recommendation (no action in this stage):** record `termination_reason` explicitly in future Stage 2 metrics.  If a future stage wants tolerance-based convergence on large N, either raise `tol` (e.g. 1e-3) or compare centroid shift relative to centroid magnitude rather than in absolute L2 norm.  **Do NOT change the implementation now** — a controlled baseline revision would be a separate authorised stage.

## 6. Cluster sizes and degenerate behaviour

Across all 70 fits, both representations:

- Empty clusters (disc or val): **0 / 70**.
- Clusters below the 0.5% floor on Discovery: **1** rows in the long diagnostic table out of 380.  Of those, 0 occur in CORE_3 k=5 and 0 in CORE_6 k=4.
- On Validation, the leading configs remain within the floor: minimum cluster size over all 5 seeds is 2020 (CORE_3 k=5) and 3402 (CORE_6 k=4), versus the 0.5% floors of 509 (CORE_3 Validation) and 496 (CORE_6 Validation).
- **Validation share remains within 0.3 percentage points of Discovery share** for every cluster in both leading configs (see §4 tables and the cluster-share figures).

![CORE_3 k=5 shares](../../figures/general_clustering/stage2b/stage2b_core3_k5_cluster_shares_disc_val.png)
![CORE_6 k=4 shares](../../figures/general_clustering/stage2b/stage2b_core6_k4_cluster_shares_disc_val.png)

## 7. CORE_3 vs CORE_6 comparison

Representation-level populations differ: CORE_3 covers the general-population Discovery pool of 475,971 rows; CORE_6 is a subset of 463,255 rows with the three additional financial features defined.  **Inertia is not comparable across tracks** because the scaled feature counts (3 vs 6) and the sub-populations differ.  The comparison below uses stability and Validation diagnostics, which are comparable.

| dimension | CORE_3 leading (k=5) | CORE_6 leading (k=4) |
|---|---|---|
| Mean pairwise Discovery ARI | 0.5378 | 0.4439 |
| Mean pairwise Validation ARI | 0.5400 | 0.4448 |
| Validation DB (sub 15k, lower=better) | 0.9638 | 1.4374 |
| Validation CH (full, higher=better) | 57393.8 | 31665.8 |
| Validation silhouette (sub 15k, n1500) | 0.3350 | 0.1938 |
| Mean assignment margin | 0.8299 | 0.7692 |
| Max |SMD| drift (any seed × cluster × feature) | 0.078 | 0.039 |
| Mean fit runtime (s) | 0.7781 | 0.3609 |

**Interpretation:**

- CORE_3 k=5 is the stronger representation on stability and all three Validation internal metrics (DB, CH, silhouette, margin).
- CORE_6 k=4 includes three financial variables and more detail per enterprise, but the additional features reduce silhouette and inflate DB — the extra features add dimensions that do not purely sharpen separation under the current `log1p`/`signed_log1p`+RobustScaler preprocessing.
- CORE_6's weaker stability is not simply a sample-size story: n_disc is only ~3% smaller than CORE_3 (463,255 vs 475,971).  The structure is genuinely harder to recover consistently.
- **Selection-bias caveat:** CORE_6 excludes rows lacking opex / GVA / fixed-asset values.  Any downstream claim about CORE_6 segments must be labelled as pertaining to the financially-reporting sub-population; it is not representative of the general GENERAL_CORE3 pool.

## 8. Input and output integrity

- Canonical SHAs: **all 5 unchanged**.

| path | role | observed SHA (first 16) | match |
|---|---|---|:---:|
| `data/processed/master_establishment.parquet` | canonical_baseline | `6730bb63a11807a0` | OK |
| `data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet` | canonical_baseline | `069d9935a4e5ccc4` | OK |
| `data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet` | canonical_baseline | `f4ca86f64b938c46` | OK |
| `data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet` | canonical_baseline | `4872aaa22d90d44c` | OK |
| `data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet` | canonical_baseline | `2622ffb2d89893eb` | OK |
| `configs/splits/general_clustering_split_v1.json` | stage1a_split_config | `a982c232b513dd48` | recorded |
| `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet` | stage1a_split_manifest | `f89eed2d35d17ea2` | recorded |
| `data/processed/general_clustering/matrices/core3_discovery.parquet` | stage1b_matrix_core3_discovery | `f56fd69046cd9e8f` | recorded |
| `data/processed/general_clustering/matrices/core3_validation.parquet` | stage1b_matrix_core3_validation | `46f7955aafb44509` | recorded |
| `data/processed/general_clustering/scalers/core3_scaler_params.json` | stage1b_scaler_core3 | `571c28a1fb55a398` | recorded |
| `data/processed/general_clustering/baselines/stage2/core3_discovery_labels.parquet` | stage2_labels_core3_discovery | `3189d569774f5bcc` | recorded |
| `data/processed/general_clustering/baselines/stage2/core3_validation_labels.parquet` | stage2_labels_core3_validation | `8ee6d38b017b9035` | recorded |
| `data/processed/general_clustering/matrices/core6_discovery.parquet` | stage1b_matrix_core6_discovery | `3b6279775b796270` | recorded |
| `data/processed/general_clustering/matrices/core6_validation.parquet` | stage1b_matrix_core6_validation | `a4ee6bd49f40d8da` | recorded |
| `data/processed/general_clustering/scalers/core6_scaler_params.json` | stage1b_scaler_core6 | `113ebab2a2cbcfdd` | recorded |
| `data/processed/general_clustering/baselines/stage2/core6_discovery_labels.parquet` | stage2_labels_core6_discovery | `7d44ad2da260ce62` | recorded |
| `data/processed/general_clustering/baselines/stage2/core6_validation_labels.parquet` | stage2_labels_core6_validation | `fc9b29eaa38f332f` | recorded |

- Every Stage 1A / Stage 1B / Stage 2 artefact's SHA is recorded above.  No Holdout feature data was loaded or scaled.
- The `general_clustering_split_manifest_v1.parquet` was read only to compute Holdout key counts (membership), never Holdout features.
- The Stage 2 label parquets' SHAs match the ones recorded in the §5 integrity snapshot of `stage2_minibatch_kmeans_baseline_v1.md`.

## 9. Decision answers

1. **Does CORE_3 k=5 maintain acceptable stability on Validation?** YES — Validation mean pairwise ARI = 0.5400, essentially identical to Discovery (0.5378).  Minimum pairwise ARI 0.3177 shows the partition is not perfectly stable across seeds — individual seed pairs can disagree — but the central tendency is above the 0.50 floor.

2. **Does CORE_3 k=5 maintain meaningful cluster sizes on Validation?** YES — minimum Validation cluster size = 2020 (floor 509).  All 5 seeds × 5 clusters pass the 0.5% floor on both splits.

3. **Are the five CORE_3 profiles reasonably consistent Disc → Val?** YES — max |SMD| across every seed × cluster × feature is 0.078 (reference small-effect threshold = 0.10).  Share deltas within 0.25 pp.

4. **Is CORE_6 k=4 worth retaining despite ARI below 0.50?** YES — as a **secondary** candidate.  Validation ARI = 0.4448 (<0.50 floor) and silhouette 0.1938 is lower than CORE_3's, but every cluster passes the 0.5% floor on both splits and the profile drift is very small (max |SMD| = 0.039).  CORE_6 adds economic depth (opex, GVA, fixed assets) that CORE_3 lacks.  It is suitable for exploratory segment profiling of the financially-reporting sub-population but not for a primary general-population clustering model.

5. **Why 0% convergence?** Reporting-definition issue.  All 70 runs terminated by the no-improvement patience criterion, which does not set `converged_`.  No run exceeded `max_iter`.  This is a known MBKM characteristic on large N: the strict tolerance `shift < 1e-4` is almost never met because mini-batch noise keeps the centroid-shift norm above that threshold even once labels stabilise.

6. **Were the existing stopping settings sufficient?** YES, with a reporting caveat.  Mean iterations = 24.2; max = 61 (all well below `max_iter = 300`).  Patience of 10 produced consistent termination without premature cuts, and label partitions were deterministic under seed replay.  The reporting should surface `termination_reason` explicitly in future runs.

7. **Is a controlled baseline revision necessary?** NOT STRICTLY REQUIRED.  Baseline results are internally consistent, Discovery/Validation profile drift is negligible, and CORE_3 k=5 passes the project-defined floors on Validation.  A revision could still be valuable to (a) record `termination_reason` in Stage 2 metrics directly, (b) consider a relative-shift tolerance (e.g. `shift < tol · mean_centroid_norm`), and (c) explore k=6 and k=8 on CORE_3 under identical conditions; those are optional refinements, not defects.

8. **Which representation should proceed to optimisation, if any?** **CORE_3 k=5** as the primary general-clustering representation.  CORE_6 k=4 is held as a secondary, sub-population-specific representation with explicit selection-bias language.  Any CORE_6 optimisation must not be presented as a general-population result.

9. **Which unresolved risks must be acknowledged?** 

   - Pairwise ARI on CORE_3 k=5 has a wide spread (min 0.316, max 0.794); some seed pairs disagree meaningfully.  Model-selection in Stage 3 must consider multiple seeds and not rely on a single fit.
   - The cluster-size *composition* varies substantially across seeds (see §6 cluster-share figures): the dominant cluster share ranges from 36% to 63% depending on seed.  k=5 is a *statistical neighbourhood* rather than a reproducible fixed partition.
   - CORE_6 selection bias: financially-reporting sub-population only.
   - The `tol`-based `converged_` flag is a known reporting artefact; downstream readers should trust `termination_reason` instead.
   - Holdout remains SEALED; selection on Stage 2 evidence must not use Holdout data at any point.

## 10. Outcome

- CORE_3 k=5 passes the stability floor on BOTH Discovery (0.5378) and Validation (0.5400).
- No cluster below the 0.5% floor on either split for the leading CORE_3 k=5 configuration.
- Profile drift is far below the conventional small-SMD threshold (max |SMD| 0.08).
- All 70 runs terminated gracefully; 0% tolerance-convergence is explained by the stopping-criterion definition, not an optimisation defect.
- All 5 canonical SHAs are unchanged; all Stage 1/2 artefacts are intact; Holdout is SEALED.

**Outcome: `READY FOR STAGE 3 OPTIMISATION`.**

Primary representation: **CORE_3 k=5**.  Secondary: **CORE_6 k=4** (sub-population scope).  Stage 3 should optimise within this primary choice using the same seeds, honour the same holdout seal, and should surface `termination_reason` in its own metrics.  A controlled baseline revision is **not required** before Stage 3; it can be a follow-up stage if the Stage 3 search exposes a specific need.

## 11. Artefacts

Under `reports/general_clustering/baselines/stage2b/`:
- `stage2b_run_inventory.csv`
- `stage2b_discovery_stability.csv`
- `stage2b_validation_stability.csv`
- `stage2b_pairwise_ari_details.csv`
- `stage2b_validation_metrics.csv`
- `stage2b_validation_cluster_profiles.csv`
- `stage2b_discovery_validation_profile_drift.csv`
- `stage2b_cluster_size_diagnostics.csv`
- `stage2b_convergence_diagnostics.csv`
- `stage2b_artifact_integrity.csv`

Under `reports/figures/general_clustering/stage2b/`: 10 PNGs (stability, ARI boxplots, cluster shares, centroid distances, assignment margins, profile drift per leading config, convergence reasons, iteration histogram).

Notebook: `notebooks/general_clustering/02_stage2_baseline_validation_diagnostics.ipynb` (executed, read-only on all Stage 2 outputs).
Tests: `tests/test_general_clustering_stage2b.py`.

## 12. Stops honoured

- No refit of any of the 70 Stage 2 models.
- No change to `MiniBatchKMeans` implementation (except the pre-Stage 2 `adjusted_rand_index` int64-overflow patch, which was made *before* this stage).
- No PSO / GA / TPE / NSGA-II search.
- No K-Prototypes, no Gower, no HDBSCAN, no hierarchical clustering.
- No Holdout feature access; Holdout membership was read from the Stage 1A manifest key fields only.
- No change to FI Option B or Option C experiments.
- No overwrite of Stage 2 outputs.
