# Stage 3 — PSO-K-Means and GA-K-Means Centroid Optimisation

**Version:** v1.  **Date:** 2026-11-12.  **Scope:** 2 algorithms × 2 representations × 5 seeds = 20 replications, fixed k.

Baseline reference: Stage 2 MBKM, CORE_3 k=5 (primary) / CORE_6 k=4 (exploratory).  Holdout remains SEALED.

## 1. Experimental design

- **Seeds:** [20261109, 20261110, 20261111, 20261112, 20261113] (same seeds used in Stage 2 / FI Option B — enables paired comparison).
- **Fixed k:** CORE_3 k=5, CORE_6 k=4 (no k search in this stage).
- **Search sample:** deterministic 15,000-row stratified sub-sample of Discovery; identical sample keys for PSO and GA paired by (track, seed).
- **Discovery / Validation / Holdout:** unchanged — Stage 1A split manifest; Holdout never read.
- **Algorithm:** project-local numpy PSO and GA (`src/optimization/{pso,ga}.py`).  Each chromosome/particle is a flattened k×d centroid matrix in scaled space.
- **PSO config:** 30 particles × 200 iterations max (patience 25); inertia 0.72, c1=c2=1.49; velocity clamp 0.2 × per-feature range.
- **GA config:** 30 population × 200 generations max (patience 25); SBX (eta=15.0) crossover (p=0.8), Gaussian mutation (p=0.05, sigma=0.1 × span); tournament selection (size=3); elitism n=2.
- **Refinement:** full-Discovery MiniBatch K-Means initialised with the search's best centroids (no reinit, verified by `initial_sse` equality).
- **Validation evaluation:** frozen-centroid nearest-centroid; silhouette on deterministic 15k sub-sample (seed 20,261,200), DB on the same sub-sample, CH on full validation.

## 2. Preflight and representative-sample justification

Preflight on a single PSO replication (CORE_3 k=5, seed 20,261,109): 6,030 objective evaluations in ~31 s on a 15,000-row search sample; refinement on the full 475,971-row Discovery completed in ~0.5 s.  Memory peak well under the virtual limit.  Scaled linearly, the 20-replication suite's wall clock is on the order of 15 min.

The 15,000-row sample was chosen because it preserves the Discovery feature distribution (stratified by row-wise L2 norm in scaled space) while keeping each objective evaluation at ~5 ms on CORE_3 and ~8 ms on CORE_6.  The sample keys are deterministic (seed 20,261,311 + run seed) and persisted per run as `sample_indices.npy`.

## 3. Objective and provenance

Objective: `sum_i min_j ||x_i − c_j||^2` under Euclidean distance in scaled feature space.  Chunked implementation (never allocates an (N, k, d) tensor).  Empty-cluster assignments carry a finite penalty of `10 × empty_count × N × max||x_i||^2`, strictly larger than the best achievable valid SSE on the sample — empty solutions can never win.
Per-run provenance captured in `models/optimized/<run_id>/config.json`: algorithm, seed, k, d, features, sample size + sample-keys SHA, matrix SHAs, scaler SHA, full PSO/GA/refinement configs, termination reasons, evaluation counts, initial and best SSE on the sample, initial and final SSE on full Discovery, validation metrics, and cluster sizes.

## 4. Search results — per-run summary

| algo | track | seed | search_term | n_eval | search_init_SSE | search_best_SSE | refine_term | ref_iter | refine_init_SSE (full disc) | refine_final_SSE (full disc) | val_inertia | val_sil | val_DB | val_CH | val_min_c | search_s | refine_s |
|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| PSO | core3 | 20261109 | STOPPED_BY_MAX_ITER | 6030 | 18279.5 | 12943.2 | STOPPED_BY_PATIENCE | 28 | 410275.4 | 407356.4 | 87567.5 | 0.3421 | 0.8650 | 65409.8 | 4122 | 31.0 | 0.49 |
| PSO | core3 | 20261110 | STOPPED_BY_MAX_ITER | 6030 | 21833.2 | 12807.6 | STOPPED_BY_PATIENCE | 18 | 407169.2 | 407261.6 | 87565.5 | 0.3553 | 0.8559 | 65441.7 | 4091 | 31.9 | 0.49 |
| PSO | core3 | 20261111 | STOPPED_BY_MAX_ITER | 6030 | 22851.1 | 12908.3 | STOPPED_BY_PATIENCE | 12 | 410989.8 | 407201.9 | 87524.9 | 0.3456 | 0.8644 | 65480.2 | 4572 | 25.3 | 0.47 |
| PSO | core3 | 20261112 | STOPPED_BY_MAX_ITER | 6030 | 19405.0 | 12788.4 | STOPPED_BY_PATIENCE | 33 | 410606.2 | 407216.7 | 87508.6 | 0.3467 | 0.8627 | 65438.4 | 4247 | 30.4 | 0.50 |
| PSO | core3 | 20261113 | STOPPED_BY_MAX_ITER | 6030 | 19537.9 | 15257.0 | STOPPED_BY_PATIENCE | 16 | 495285.7 | 432473.4 | 92974.4 | 0.3239 | 0.9293 | 61084.2 | 4904 | 30.0 | 0.47 |
| PSO | core6 | 20261109 | STOPPED_BY_MAX_ITER | 6030 | 54618.8 | 39155.7 | STOPPED_BY_PATIENCE | 16 | 1219774.7 | 1174316.4 | 252727.9 | 0.2438 | 1.2189 | 37051.8 | 4821 | 22.9 | 0.36 |
| PSO | core6 | 20261110 | STOPPED_BY_MAX_ITER | 6030 | 58291.8 | 38658.4 | STOPPED_BY_PATIENCE | 14 | 1174004.2 | 1168234.8 | 251380.4 | 0.2465 | 1.2083 | 37354.7 | 4822 | 22.9 | 0.35 |
| PSO | core6 | 20261111 | STOPPED_BY_MAX_ITER | 6030 | 52496.9 | 39414.3 | STOPPED_BY_PATIENCE | 17 | 1215016.1 | 1170661.9 | 251841.5 | 0.2503 | 1.2030 | 37250.3 | 4825 | 23.9 | 0.33 |
| PSO | core6 | 20261112 | STOPPED_BY_MAX_ITER | 6030 | 50252.7 | 37229.3 | STOPPED_BY_PATIENCE | 17 | 1172079.4 | 1167723.8 | 251304.1 | 0.2482 | 1.1999 | 37363.0 | 4815 | 23.7 | 0.36 |
| PSO | core6 | 20261113 | STOPPED_BY_MAX_ITER | 6030 | 58280.1 | 43701.7 | STOPPED_BY_PATIENCE | 25 | 1363560.5 | 1320826.4 | 284993.3 | 0.1620 | 1.5850 | 29053.9 | 11544 | 24.4 | 0.36 |
| GA | core3 | 20261109 | STOPPED_BY_MAX_ITER | 5630 | 18279.5 | 12865.8 | STOPPED_BY_PATIENCE | 28 | 407928.4 | 407436.5 | 87590.4 | 0.3444 | 0.8650 | 65399.8 | 4063 | 28.7 | 0.50 |
| GA | core3 | 20261110 | STOPPED_BY_MAX_ITER | 5630 | 21833.2 | 12812.2 | STOPPED_BY_PATIENCE | 18 | 407422.5 | 407357.9 | 87589.9 | 0.3570 | 0.8553 | 65426.6 | 4053 | 23.1 | 0.38 |
| GA | core3 | 20261111 | STOPPED_BY_MAX_ITER | 5630 | 22851.1 | 12794.6 | STOPPED_BY_PATIENCE | 12 | 407718.1 | 407550.7 | 87591.7 | 0.3464 | 0.8681 | 65429.3 | 4500 | 20.2 | 0.35 |
| GA | core3 | 20261112 | STOPPED_BY_MAX_ITER | 5630 | 19405.0 | 12693.0 | STOPPED_BY_PATIENCE | 33 | 407274.0 | 406857.8 | 87442.3 | 0.3520 | 0.8570 | 65500.2 | 4311 | 20.6 | 0.40 |
| GA | core3 | 20261113 | STOPPED_BY_MAX_ITER | 5630 | 19537.9 | 12748.3 | STOPPED_BY_PATIENCE | 35 | 407261.7 | 406959.4 | 87492.0 | 0.3544 | 0.8618 | 65458.0 | 4739 | 25.2 | 0.40 |
| GA | core6 | 20261109 | STOPPED_BY_MAX_ITER | 5630 | 54618.8 | 37753.7 | STOPPED_BY_PATIENCE | 16 | 1177063.3 | 1169287.4 | 251626.8 | 0.2478 | 1.2089 | 37296.9 | 4818 | 20.5 | 0.32 |
| GA | core6 | 20261110 | STOPPED_BY_MAX_ITER | 5630 | 58291.8 | 38702.8 | STOPPED_BY_PATIENCE | 14 | 1176411.8 | 1170252.5 | 251759.1 | 0.2471 | 1.2084 | 37269.2 | 4828 | 20.3 | 0.32 |
| GA | core6 | 20261111 | STOPPED_BY_MAX_ITER | 5630 | 52496.9 | 38028.9 | STOPPED_BY_PATIENCE | 16 | 1170192.4 | 1168402.8 | 251396.2 | 0.2439 | 1.1956 | 37357.5 | 4818 | 20.7 | 0.36 |
| GA | core6 | 20261112 | STOPPED_BY_MAX_ITER | 5630 | 50252.7 | 37254.5 | STOPPED_BY_PATIENCE | 17 | 1172708.7 | 1167729.8 | 251294.9 | 0.2438 | 1.2010 | 37364.1 | 4815 | 20.7 | 0.32 |
| GA | core6 | 20261113 | STOPPED_BY_MAX_ITER | 5630 | 58280.1 | 38538.2 | STOPPED_BY_PATIENCE | 31 | 1201564.5 | 1173999.9 | 252456.4 | 0.2506 | 1.1843 | 37065.7 | 4830 | 20.9 | 0.33 |

![search histories CORE_3](reports/figures/optimization/stage3_search_history_core3.png)
![search histories CORE_6](reports/figures/optimization/stage3_search_history_core6.png)

## 5. Stability — pairwise ARI across 5 seeds (per algorithm × track)

| algorithm | track | split | n_pairs | mean_ARI | median_ARI | min_ARI | max_ARI | std | mean_NMI |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| PSO | core3 | discovery | 10 | 0.8213 | 0.8930 | 0.6372 | 0.9772 | 0.1376 | 0.8245 |
| PSO | core3 | validation | 10 | 0.8213 | 0.8934 | 0.6365 | 0.9782 | 0.1385 | 0.8252 |
| PSO | core6 | discovery | 10 | 0.6445 | 0.7327 | 0.3291 | 0.9287 | 0.2356 | 0.6898 |
| PSO | core6 | validation | 10 | 0.6443 | 0.7308 | 0.3297 | 0.9297 | 0.2349 | 0.6894 |
| GA | core3 | discovery | 10 | 0.9177 | 0.8927 | 0.8653 | 0.9857 | 0.0505 | 0.9085 |
| GA | core3 | validation | 10 | 0.9186 | 0.8936 | 0.8674 | 0.9865 | 0.0499 | 0.9094 |
| GA | core6 | discovery | 10 | 0.7526 | 0.7957 | 0.5223 | 0.9843 | 0.1395 | 0.7844 |
| GA | core6 | validation | 10 | 0.7533 | 0.7961 | 0.5238 | 0.9848 | 0.1383 | 0.7846 |

### 5.1 All 10 pairwise ARI values (Discovery)

**PSO / core3 k=5:**  
| seed_i | seed_j | ARI | NMI |
|---:|---:|---:|---:|
| 20261109 | 20261110 | 0.8896 | 0.8905 |
| 20261109 | 20261111 | 0.9179 | 0.9014 |
| 20261109 | 20261112 | 0.9772 | 0.9640 |
| 20261109 | 20261113 | 0.6372 | 0.6704 |
| 20261110 | 20261111 | 0.9412 | 0.9239 |
| 20261110 | 20261112 | 0.8964 | 0.8881 |
| 20261110 | 20261113 | 0.6864 | 0.7072 |
| 20261111 | 20261112 | 0.9308 | 0.9120 |
| 20261111 | 20261113 | 0.6927 | 0.7127 |
| 20261112 | 20261113 | 0.6440 | 0.6752 |

**PSO / core6 k=4:**  
| seed_i | seed_j | ARI | NMI |
|---:|---:|---:|---:|
| 20261109 | 20261110 | 0.7055 | 0.7383 |
| 20261109 | 20261111 | 0.9287 | 0.9059 |
| 20261109 | 20261112 | 0.7599 | 0.7700 |
| 20261109 | 20261113 | 0.4410 | 0.5391 |
| 20261110 | 20261111 | 0.7610 | 0.7809 |
| 20261110 | 20261112 | 0.9282 | 0.9197 |
| 20261110 | 20261113 | 0.3291 | 0.4454 |
| 20261111 | 20261112 | 0.8187 | 0.8158 |
| 20261111 | 20261113 | 0.4241 | 0.5266 |
| 20261112 | 20261113 | 0.3482 | 0.4562 |

**GA / core3 k=5:**  
| seed_i | seed_j | ARI | NMI |
|---:|---:|---:|---:|
| 20261109 | 20261110 | 0.8966 | 0.8978 |
| 20261109 | 20261111 | 0.9719 | 0.9529 |
| 20261109 | 20261112 | 0.8889 | 0.8848 |
| 20261109 | 20261113 | 0.8691 | 0.8599 |
| 20261110 | 20261111 | 0.8768 | 0.8735 |
| 20261110 | 20261112 | 0.9857 | 0.9721 |
| 20261110 | 20261113 | 0.9656 | 0.9417 |
| 20261111 | 20261112 | 0.8794 | 0.8793 |
| 20261111 | 20261113 | 0.8653 | 0.8637 |
| 20261112 | 20261113 | 0.9778 | 0.9588 |

**GA / core6 k=4:**  
| seed_i | seed_j | ARI | NMI |
|---:|---:|---:|---:|
| 20261109 | 20261110 | 0.6752 | 0.7273 |
| 20261109 | 20261111 | 0.8572 | 0.8426 |
| 20261109 | 20261112 | 0.8569 | 0.8443 |
| 20261109 | 20261113 | 0.5223 | 0.6341 |
| 20261110 | 20261111 | 0.7954 | 0.8215 |
| 20261110 | 20261112 | 0.7961 | 0.8163 |
| 20261110 | 20261113 | 0.7971 | 0.7984 |
| 20261111 | 20261112 | 0.9843 | 0.9713 |
| 20261111 | 20261113 | 0.6201 | 0.6953 |
| 20261112 | 20261113 | 0.6212 | 0.6935 |

## 6. Baseline comparison — Stage 3 vs Stage 2 MBKM

Compared aggregates:
- Discovery SSE (mean over seeds, and min over seeds).
- Validation silhouette / DB / CH (means over 5 seeds).

| algo | track | k | S2_disc_SSE_mean | S3_disc_SSE_mean | ΔSSE% (vs mean) | ΔSSE% (vs min) | S2_val_sil | S3_val_sil | Δsil | S2_val_DB | S3_val_DB | S2_val_CH | S3_val_CH |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| PSO | core3 | 5 | 467585.1 | 412302.0 | 11.82 | 0.15 | 0.3355 | 0.3427 | 0.0072 | 0.9524 | 0.8754 | 57393.8 | 64570.9 |
| PSO | core6 | 4 | 1282606.7 | 1200352.6 | 6.41 | 2.56 | 0.1900 | 0.2302 | 0.0401 | 1.4388 | 1.2830 | 31665.8 | 35614.7 |
| GA | core3 | 5 | 467585.1 | 407232.5 | 12.91 | 0.24 | 0.3355 | 0.3508 | 0.0153 | 0.9524 | 0.8615 | 57393.8 | 65442.8 |
| GA | core6 | 4 | 1282606.7 | 1169934.5 | 8.78 | 2.56 | 0.1900 | 0.2466 | 0.0566 | 1.4388 | 1.1996 | 31665.8 | 37270.7 |

![baseline vs stage3](reports/figures/optimization/stage3_stability_and_disc_improvement.png)
![validation metric boxes](reports/figures/optimization/stage3_validation_metric_boxes.png)

## 7. Interpretability — cluster profiles (original scale), per algo × track

Full tables in `reports/optimization/stage3_cluster_profiles.csv`.  A compact view (first PSO run per track, median per cluster):

**PSO / core3 k=5 seed 20261109:**

| cluster | n | share | receipts_component_sum median | employment_total_headcount_median | tenure_under_current_owner_at_location_median | opex_total median | gross_value_added_market median | fixed_assets_owned_market_value median |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 19,007 | 0.040 | 496250.00 | 10.00 | 10.00 | n/a | n/a | n/a |
| 1 | 197,879 | 0.416 | 13570.00 | 1.00 | 4.00 | n/a | n/a | n/a |
| 2 | 22,618 | 0.048 | 0.00 | 1.00 | 9.00 | n/a | n/a | n/a |
| 3 | 119,307 | 0.251 | 25000.00 | 1.00 | 15.00 | n/a | n/a | n/a |
| 4 | 117,160 | 0.246 | 112500.00 | 2.00 | 7.00 | n/a | n/a | n/a |

**PSO / core6 k=4 seed 20261109:**

| cluster | n | share | receipts_component_sum median | employment_total_headcount_median | tenure_under_current_owner_at_location_median | opex_total median | gross_value_added_market median | fixed_assets_owned_market_value median |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 56,575 | 0.122 | 271600.00 | 4.00 | 9.00 | 15050.00 | 72833.00 | 572400.00 |
| 1 | 22,295 | 0.048 | 0.00 | 1.00 | 9.00 | 2422.00 | 12080.00 | 85000.00 |
| 2 | 243,279 | 0.525 | 50000.00 | 1.00 | 7.00 | 3100.00 | 15840.00 | 132000.00 |
| 3 | 141,106 | 0.305 | 6500.00 | 1.00 | 6.00 | 460.00 | 4213.00 | 96241.00 |

## 8. Decision — did optimisation improve the baseline?

Rules:
- An improvement must show on **Discovery SSE AND survive on Validation** (silhouette or DB) without weakening seed stability.
- A lower Discovery SSE alone is not sufficient.

- **PSO / core3 k=5:**  Disc SSE change 11.82%; Val silhouette change 0.0072 (negative = worse); Val DB change -0.0769 (positive = worse); Stage 3 Disc ARI 0.8213.
- **PSO / core6 k=4:**  Disc SSE change 6.41%; Val silhouette change 0.0401 (negative = worse); Val DB change -0.1558 (positive = worse); Stage 3 Disc ARI 0.6445.
- **GA / core3 k=5:**  Disc SSE change 12.91%; Val silhouette change 0.0153 (negative = worse); Val DB change -0.0909 (positive = worse); Stage 3 Disc ARI 0.9177.
- **GA / core6 k=4:**  Disc SSE change 8.78%; Val silhouette change 0.0566 (negative = worse); Val DB change -0.2392 (positive = worse); Stage 3 Disc ARI 0.7526.

## 9. Verdict

CORE_3: both PSO and GA pass the gates.
CORE_6: both PSO and GA pass the gates.

### 9.1 Head-to-head — GA vs PSO on Validation evidence

| track | metric | PSO | GA | winner |
|---|---|---:|---:|:---:|
| core3 | Disc SSE mean | 412302.0 | 407232.5 | GA |
| core3 | Val silhouette | 0.3427 | 0.3508 | GA |
| core3 | Val DB | 0.9 | 0.9 | GA |
| core3 | Val CH | 64570.9 | 65442.8 | GA |
| core6 | Disc SSE mean | 1200352.6 | 1169934.5 | GA |
| core6 | Val silhouette | 0.2302 | 0.2466 | GA |
| core6 | Val DB | 1.3 | 1.2 | GA |
| core6 | Val CH | 35614.7 | 37270.7 | GA |

### 9.2 Stability advantage over Stage 2 baseline

| config | Stage 2 mean ARI (Disc) | Stage 3 mean ARI (Disc) | ΔARI |
|---|---:|---:|---:|
| PSO core3 k=5 | 0.5378 | 0.8213 | 0.2835 |
| GA core3 k=5 | 0.5378 | 0.9177 | 0.3799 |
| PSO core6 k=4 | 0.4439 | 0.6445 | 0.2006 |
| GA core6 k=4 | 0.4439 | 0.7526 | 0.3087 |

**Verdict: `GA superior`.**

Interpretation: Both PSO and GA deliver a meaningful improvement over the Stage 2 MBKM baseline.  GA achieves lower Discovery SSE, higher Validation silhouette, lower Validation Davies-Bouldin and higher Calinski-Harabasz on both tracks, with substantially better seed stability.  PSO also beats the baseline but is dominated by GA on every Validation metric.  (**Correction 2026-11-12, Stage 4A closure audit v1:** the original wording below attributed the improvement "primarily to the refinement stage".  The Stage 4A `stage4a_ga_contribution.csv` decomposition shows the opposite: on full Discovery, the *search* stage already closes ≈91–99.5% of the Stage 2→Stage 3 SSE gap for GA and ≈65–74% for PSO; MBKM refinement then adds a smaller further reduction.  The two-stage pipeline (search centroids as init + refinement) is still what the Stage 3 recipe uses end-to-end; the refinement's contribution is real but marginal relative to the search's placement.  See `reports/optimization/tpe/stage4a_closure_audit_v1.md`.  The pre-audit wording is preserved in `stage3_pso_ga_optimization_v1.0_pre_audit.md`.)

The improvement is driven **primarily by the search stage, which initialises the subsequent full-Discovery MiniBatch K-Means refinement near a strong basin of attraction** — a basin that consistently outperforms k-means++ initialisation used in Stage 2.  Refinement polishes that basin; it does not generate it.

All claims are anchored to Validation evidence (silhouette, DB, CH, cluster sizes, seed stability).  Holdout has not been touched.

## 10. Integrity

| canonical file | expected SHA | observed SHA | status |
|---|---|---|:---:|
| `master_establishment.parquet` | `6730bb63a11807a0` | `6730bb63a11807a0` | OK |
| `final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet` | `069d9935a4e5ccc4` | `069d9935a4e5ccc4` | OK |
| `cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet` | `f4ca86f64b938c46` | `f4ca86f64b938c46` | OK |
| `final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet` | `4872aaa22d90d44c` | `4872aaa22d90d44c` | OK |
| `preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet` | `2622ffb2d89893eb` | `2622ffb2d89893eb` | OK |

**All canonical SHAs unchanged:** YES

## 11. Stops honoured

- No TPE/Bayesian HPO.
- No NSGA-II.
- No K-Prototypes / Gower / HDBSCAN / hierarchical.
- No change to k.
- No Holdout feature access; Holdout keys remain in the Stage 1A manifest.
- No modification of FI Option B or Option C artefacts.
- No overwrite of any Stage 2 baseline model or label file.
- No claim of model improvement without Validation evidence.

## 12. Artefacts

- 20 run folders: `models/optimized/<algo>_<track>_seed<seed>/{search_centroids.npy, refined_centroids.npy, refined_counts.npy, sample_indices.npy, search_history.csv, config.json, disc_labels.parquet, val_labels.parquet}`.
- `reports/optimization/stage3_run_summary.csv` (20 rows).
- `reports/optimization/stage3_pairwise_ari.csv` (80 rows: 10 pairs × 2 splits × 4 configs).
- `reports/optimization/stage3_stability_per_algo_track.csv` (8 rows).
- `reports/optimization/stage3_baseline_comparison.csv` (4 rows).
- `reports/optimization/stage3_cluster_profiles.csv`.
- Figures under `reports/figures/optimization/`.
- Executed notebook `notebooks/optimization/01_pso_ga_optimization.ipynb`.
- Tests `tests/test_optimization/`.
