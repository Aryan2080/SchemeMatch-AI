# Stage 2 — General Numerical Baseline Clustering (MiniBatch K-Means)

**Version:** v1.  **Date:** 2026-11-11.  **Scope:** CORE_3 and CORE_6 baseline MBKM.

This stage covers **baseline MiniBatch K-Means experiments only**. No PSO/GA/TPE/NSGA-II search, no K-Prototypes, no Gower/HDBSCAN, no cluster-level eligibility claims. The Holdout remains SEALED throughout.

## 1. Experimental design

- **Tracks:** CORE_3 (3 scaled features), CORE_6 (6 scaled features).
- **k values:** 2, 3, 4, 5, 6, 8, 10.
- **Seeds:** 20261109, 20261110, 20261111, 20261112, 20261113 (reused from the FI Option B study for cross-stage comparability).
- **Fits:** 7 k × 5 seeds × 2 tracks = **70 model fits**.
- **Training protocol:** fit MiniBatch K-Means on Discovery only; centroids frozen; Validation labels assigned by nearest-centroid without any update to centroids. Holdout never read.
- **Algorithm:** project-local numpy MiniBatchKMeans (`src/schememmatch/clustering.py`).  k-means++ initialisation with the given seed. `batch_size=1024, max_iter=300, tol=1e-4, reassignment_ratio=0.01, max_no_improvement=10`.
- **Metrics on Discovery and Validation:** inertia (full), silhouette (stratified 30k sub-sample, 2k sample points), Davies-Bouldin on the same sub-sample, Calinski-Harabasz on the full set.
- **Stability:** per k and track, pairwise ARI and NMI over all C(5,2)=10 seed pairs on Discovery labels.

## 2. Pre-experiment smoke test

- **CORE3:** 20,000-row slice, k=3, seed=20,261,109. determinism (two reruns give identical labels and centroids) = **True**. Empty clusters = **0**. Iterations = 17.  Validation slice predicted labels: [0, 1, 2].
- **CORE6:** 20,000-row slice, k=3, seed=20,261,109. determinism (two reruns give identical labels and centroids) = **True**. Empty clusters = **0**. Iterations = 35.  Validation slice predicted labels: [0, 1, 2].

Determinism and non-degeneracy on the slice were confirmed before launching the 70-fit suite.

## 3. CORE_3 summary (per k, averaged over 5 seeds)

| k | inertia_min | inertia_mean | sil_mean | sil_max | sil_val_mean | DB_mean | CH_mean | empty_total | mean_min_cluster |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 1015227.4 | 1045186.2 | 0.3967 | 0.6031 | 0.4006 | 1.0633 | 187107.1 | 0 | 122081 |
| 3 | 683520.2 | 815392.1 | 0.3169 | 0.4789 | 0.3166 | 1.2019 | 189987.4 | 0 | 43672 |
| 4 | 534246.1 | 634971.1 | 0.3391 | 0.4790 | 0.3386 | 1.0780 | 210772.5 | 0 | 20396 |
| 5 | 407819.6 | 467585.1 | 0.3365 | 0.3699 | 0.3355 | 0.9567 | 266927.4 | 0 | 18884 |
| 6 | 365802.2 | 381396.3 | 0.3062 | 0.3255 | 0.3023 | 0.9458 | 270772.6 | 0 | 16707 |
| 8 | 288150.2 | 306026.7 | 0.2996 | 0.3162 | 0.2976 | 1.0433 | 257562.5 | 0 | 13365 |
| 10 | 253568.2 | 265104.2 | 0.2934 | 0.3148 | 0.2933 | 1.0217 | 239586.1 | 0 | 8941 |

## 4. CORE_6 summary (per k, averaged over 5 seeds)

| k | inertia_min | inertia_mean | sil_mean | sil_max | sil_val_mean | DB_mean | CH_mean | empty_total | mean_min_cluster |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 1775600.3 | 1849544.7 | 0.3473 | 0.4804 | 0.3433 | 1.1581 | 162395.4 | 0 | 102808 |
| 3 | 1444093.4 | 1481817.5 | 0.2353 | 0.2801 | 0.2359 | 1.3808 | 160687.7 | 0 | 53213 |
| 4 | 1198409.0 | 1282606.7 | 0.1945 | 0.2247 | 0.1900 | 1.4380 | 147877.2 | 0 | 28625 |
| 5 | 1063595.7 | 1165608.4 | 0.1726 | 0.2078 | 0.1711 | 1.4511 | 134153.5 | 0 | 25557 |
| 6 | 935823.8 | 1041947.2 | 0.1813 | 0.2168 | 0.1818 | 1.3570 | 131532.0 | 0 | 20694 |
| 8 | 829369.0 | 875808.7 | 0.1812 | 0.1867 | 0.1859 | 1.3978 | 126051.6 | 0 | 10884 |
| 10 | 759485.7 | 773490.1 | 0.1744 | 0.1827 | 0.1750 | 1.4084 | 115003.1 | 0 | 7323 |

## 5. Stability across seeds

| track | k | n_pairs | mean_pairwise_ARI | min | max | std | mean_pairwise_NMI |
|---|---:|---:|---:|---:|---:|---:|---:|
| core3 | 2 | 10 | 0.2981 | -0.0530 | 0.8769 | 0.3594 | 0.3293 |
| core3 | 3 | 10 | 0.2894 | 0.0392 | 0.4672 | 0.1349 | 0.3277 |
| core3 | 4 | 10 | 0.3975 | 0.1244 | 0.8150 | 0.1996 | 0.4763 |
| core3 | 5 | 10 | 0.5378 | 0.3164 | 0.7936 | 0.1298 | 0.6321 |
| core3 | 6 | 10 | 0.4768 | 0.3248 | 0.6502 | 0.0862 | 0.6144 |
| core3 | 8 | 10 | 0.5143 | 0.4029 | 0.8037 | 0.1255 | 0.6462 |
| core3 | 10 | 10 | 0.4893 | 0.3879 | 0.6698 | 0.0931 | 0.6447 |
| core6 | 2 | 10 | 0.3552 | -0.0514 | 0.9348 | 0.3824 | 0.3570 |
| core6 | 3 | 10 | 0.3979 | 0.1683 | 0.5849 | 0.1561 | 0.4770 |
| core6 | 4 | 10 | 0.4439 | 0.2758 | 0.6168 | 0.1029 | 0.5176 |
| core6 | 5 | 10 | 0.3667 | 0.2062 | 0.5575 | 0.1137 | 0.4883 |
| core6 | 6 | 10 | 0.3550 | 0.2416 | 0.4432 | 0.0588 | 0.4974 |
| core6 | 8 | 10 | 0.3652 | 0.2956 | 0.4667 | 0.0550 | 0.5497 |
| core6 | 10 | 10 | 0.3736 | 0.3182 | 0.4719 | 0.0580 | 0.5664 |

## 6. Cluster profiles (original scale), best-inertia seed per k

### CORE3 — k=3 (best seed 20261111)

| cluster | n | share | receipts_component_sum_rs median | employment_total_headcount median | tenure_under_current_owner_at_location median |
|---:|---:|---:|---:|---:|---:|
| 0 | 79,388 | 0.167 | 250585.00 | 3.00 | 9.00 |
| 1 | 373,929 | 0.786 | 22700.00 | 1.00 | 7.00 |
| 2 | 22,654 | 0.048 | 0.00 | 1.00 | 9.00 |

### CORE3 — k=4 (best seed 20261112)

| cluster | n | share | receipts_component_sum_rs median | employment_total_headcount median | tenure_under_current_owner_at_location median |
|---:|---:|---:|---:|---:|---:|
| 0 | 22,642 | 0.048 | 0.00 | 1.00 | 9.00 |
| 1 | 244,881 | 0.514 | 23000.00 | 1.00 | 4.00 |
| 2 | 144,539 | 0.304 | 26450.00 | 1.00 | 15.00 |
| 3 | 63,909 | 0.134 | 216900.00 | 4.00 | 8.00 |

### CORE3 — k=5 (best seed 20261109)

| cluster | n | share | receipts_component_sum_rs median | employment_total_headcount median | tenure_under_current_owner_at_location median |
|---:|---:|---:|---:|---:|---:|
| 0 | 95,220 | 0.200 | 24350.00 | 1.00 | 18.00 |
| 1 | 20,451 | 0.043 | 474360.00 | 10.00 | 10.00 |
| 2 | 219,024 | 0.460 | 15000.00 | 1.00 | 5.00 |
| 3 | 118,656 | 0.249 | 109482.50 | 2.00 | 7.00 |
| 4 | 22,620 | 0.048 | 0.00 | 1.00 | 9.00 |

### CORE6 — k=3 (best seed 20261112)

| cluster | n | share | receipts_component_sum_rs median | employment_total_headcount median | tenure_under_current_owner_at_location median | opex_total_rs median | gross_value_added_market_rs median | fixed_assets_owned_market_value_rs median |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 278,976 | 0.602 | 51215.50 | 1.00 | 7.00 | 3110.00 | 16007.50 | 136750.00 |
| 1 | 37,434 | 0.081 | 356000.00 | 6.00 | 9.00 | 21279.50 | 102442.00 | 878500.00 |
| 2 | 146,845 | 0.317 | 4850.00 | 1.00 | 7.00 | 500.00 | 4320.00 | 92250.00 |

### CORE6 — k=4 (best seed 20261113)

| cluster | n | share | receipts_component_sum_rs median | employment_total_headcount median | tenure_under_current_owner_at_location median | opex_total_rs median | gross_value_added_market_rs median | fixed_assets_owned_market_value_rs median |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 55,834 | 0.121 | 270000.00 | 4.00 | 10.00 | 14820.00 | 73052.50 | 574200.00 |
| 1 | 22,338 | 0.048 | 0.00 | 1.00 | 9.00 | 2421.50 | 12060.00 | 85045.00 |
| 2 | 194,184 | 0.419 | 65000.00 | 1.00 | 6.00 | 3835.00 | 18010.00 | 143700.00 |
| 3 | 190,899 | 0.412 | 9000.00 | 1.00 | 7.00 | 640.00 | 5520.00 | 97250.00 |

### CORE6 — k=5 (best seed 20261111)

| cluster | n | share | receipts_component_sum_rs median | employment_total_headcount median | tenure_under_current_owner_at_location median | opex_total_rs median | gross_value_added_market_rs median | fixed_assets_owned_market_value_rs median |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 165,999 | 0.358 | 8500.00 | 1.00 | 4.00 | 630.00 | 5235.00 | 132700.00 |
| 1 | 152,821 | 0.330 | 36900.00 | 1.00 | 11.00 | 2480.00 | 13550.00 | 83170.00 |
| 2 | 106,215 | 0.229 | 142000.00 | 2.00 | 7.00 | 7456.00 | 34700.00 | 244500.00 |
| 3 | 22,320 | 0.048 | 0.00 | 1.00 | 9.00 | 2420.00 | 12050.00 | 85000.00 |
| 4 | 15,900 | 0.034 | 630000.00 | 11.00 | 10.00 | 46010.00 | 216525.00 | 2020000.00 |

## 7. Discovery vs Validation consistency

See `stage2_disc_val_consistency_core{3,6}.csv` for per-run TVD and the summary figure `reports/figures/stage2/stage2_disc_val_consistency.png`.

## 8. k selection summary

The table below collects the quantities used to choose a leading k for each track.

| track | k | mean_pairwise_ARI | sil_mean | db_mean | min_cluster_mean | empty_total |
|---|---:|---:|---:|---:|---:|---:|
| core3 | 2 | 0.2981 | 0.3967 | 1.0633 | 122081 | 0 |
| core3 | 3 | 0.2894 | 0.3169 | 1.2019 | 43672 | 0 |
| core3 | 4 | 0.3975 | 0.3391 | 1.0780 | 20396 | 0 |
| core3 | 5 | 0.5378 | 0.3365 | 0.9567 | 18884 | 0 |
| core3 | 6 | 0.4768 | 0.3062 | 0.9458 | 16707 | 0 |
| core3 | 8 | 0.5143 | 0.2996 | 1.0433 | 13365 | 0 |
| core3 | 10 | 0.4893 | 0.2934 | 1.0217 | 8941 | 0 |
| core6 | 2 | 0.3552 | 0.3473 | 1.1581 | 102808 | 0 |
| core6 | 3 | 0.3979 | 0.2353 | 1.3808 | 53213 | 0 |
| core6 | 4 | 0.4439 | 0.1945 | 1.4380 | 28625 | 0 |
| core6 | 5 | 0.3667 | 0.1726 | 1.4511 | 25557 | 0 |
| core6 | 6 | 0.3550 | 0.1813 | 1.3570 | 20694 | 0 |
| core6 | 8 | 0.3652 | 0.1812 | 1.3978 | 10884 | 0 |
| core6 | 10 | 0.3736 | 0.1744 | 1.4084 | 7323 | 0 |

## 9. Leading-k recommendation

- **CORE3:** recommended k = **5**. Rule: stability ≥ 0.5 AND mean min-cluster ≥ 0.5% of Discovery; among eligible k, pick the highest stability, tie-break on CH.
  Top-ranked eligible k (ARI, sil, CH):
  - k=5: ARI=0.5378, sil=0.3365, CH=266927.4
  - k=8: ARI=0.5143, sil=0.2996, CH=257562.5
- **CORE6:** recommended k = **4**. Rule: no k passed both the stability ≥ 0.5 and min-cluster ≥ 0.5% floors; the recommendation falls back to the highest-stability k.
  Top-ranked eligible k (ARI, sil, CH):
  - k=4: ARI=0.4439, sil=0.1945, CH=147877.2
  - k=3: ARI=0.3979, sil=0.2353, CH=160687.7
  - k=10: ARI=0.3736, sil=0.1744, CH=115003.1
  - k=5: ARI=0.3667, sil=0.1726, CH=134153.5
  - k=8: ARI=0.3652, sil=0.1812, CH=126051.6

## 10. Convergence and timing

| track | k | mean_iter | max_iter | converged_rate | mean_fit_s |
|---|---:|---:|---:|---:|---:|
| core3 | 2 | 21.2 | 24 | 0.00 | 0.36 |
| core3 | 3 | 23.4 | 40 | 0.00 | 0.38 |
| core3 | 4 | 21.2 | 24 | 0.00 | 0.70 |
| core3 | 5 | 24.4 | 38 | 0.00 | 0.78 |
| core3 | 6 | 24.6 | 30 | 0.00 | 0.93 |
| core3 | 8 | 25.6 | 32 | 0.00 | 0.72 |
| core3 | 10 | 28.0 | 32 | 0.00 | 0.52 |
| core6 | 2 | 19.4 | 33 | 0.00 | 0.19 |
| core6 | 3 | 20.2 | 22 | 0.00 | 0.29 |
| core6 | 4 | 23.4 | 31 | 0.00 | 0.36 |
| core6 | 5 | 25.0 | 41 | 0.00 | 0.44 |
| core6 | 6 | 22.2 | 27 | 0.00 | 0.53 |
| core6 | 8 | 33.4 | 61 | 0.00 | 0.70 |
| core6 | 10 | 26.4 | 38 | 0.00 | 0.96 |

## 11. Label artefacts and SHAs

| File | SHA256 (first 16) | Rows |
|---|---|---:|
| `data/processed/general_clustering/baselines/stage2/core3_discovery_labels.parquet` | `3189d569774f5bcc...` | 475,971 |
| `data/processed/general_clustering/baselines/stage2/core3_validation_labels.parquet` | `8ee6d38b017b9035...` | 101,994 |
| `data/processed/general_clustering/baselines/stage2/core6_discovery_labels.parquet` | `7d44ad2da260ce62...` | 463,255 |
| `data/processed/general_clustering/baselines/stage2/core6_validation_labels.parquet` | `fc9b29eaa38f332f...` | 99,255 |

## 12. Canonical SHAs

| File | Expected SHA | Observed SHA | Status |
|---|---|---|:---:|
| `master_establishment.parquet` | `6730bb63a11807a0` | `6730bb63a11807a0` | OK |
| `final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet` | `069d9935a4e5ccc4` | `069d9935a4e5ccc4` | OK |
| `cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet` | `f4ca86f64b938c46` | `f4ca86f64b938c46` | OK |
| `final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet` | `4872aaa22d90d44c` | `4872aaa22d90d44c` | OK |
| `preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet` | `2622ffb2d89893eb` | `2622ffb2d89893eb` | OK |

**All canonical SHAs unchanged:** YES

## 13. Holdout seal

- Holdout keys are held in the Stage 1A manifest only; no Holdout matrix exists; no Holdout feature values were loaded, scaled, transformed, or profiled.
- The Stage 2 driver asserts programmatically that every key written to the Discovery labels parquet has `split_assignment == DISCOVERY` in the manifest, and every key in the Validation labels parquet has `split_assignment == VALIDATION`.
- Contract test `test_stage2_mbkm_baseline.py::test_holdout_seal` re-verifies by set intersection.

## 14. Stops honoured

- No PSO / GA / TPE / NSGA-II search was run.
- No K-Prototypes, no Gower, no HDBSCAN.
- No cluster-level eligibility or scheme-matching claim is made.
- No change to canonical master or any upstream artefact.
- No sklearn install was performed. hdbscan install was not performed.

## 15. Artefacts

- Report (this document): `reports/general_clustering/baselines/stage2_minibatch_kmeans_baseline_v1.md`.
- Metrics: `reports/general_clustering/baselines/stage2_metrics_all_runs.csv` (70 rows).
- Stability: `reports/general_clustering/baselines/stage2_stability_per_k.csv` (14 rows).
- Per-run folders: `models/baselines/stage2/{core3,core6}/k{k}_seed{seed}/{centroids.npy,counts.npy,config.json,metrics.json}` — 70 folders.
- Labels: `data/processed/general_clustering/baselines/stage2/{core3,core6}_{discovery,validation}_labels.parquet`.
- Figures: `reports/figures/stage2/stage2_*.png`.
- Notebook: `notebooks/general_clustering/01_core3_core6_mbkm_baseline.ipynb`.
- Contract tests: `tests/test_stage2_mbkm_baseline.py`.

## 16. Verdict

Stage 2 baseline MBKM experiments complete and reproducible. Leading k per track is recorded in §9; model choice is deferred to subsequent stages, which must honour the SEALED Holdout. **Stops honoured; no scope creep.**
