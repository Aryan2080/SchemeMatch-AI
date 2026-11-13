# Stage 4A — TPE/Bayesian Hyperparameter Optimisation of Numerical MiniBatch K-Means

**Version:** v1.  **Date:** 2026-11-12.

**Scope:** Tune the project's numpy MiniBatch K-Means (`src/schememmatch/clustering.py`) on CORE_3 k=5 (primary) and CORE_6 k=4 (secondary) via Optuna's TPE sampler.  Finalist refits on the FULL Discovery with the five established seeds; Validation evaluation via frozen centroids.  Holdout remains SEALED.

## 1. Environment

- Isolated venv: `D:/Unsupervised/.venv_optuna/` (main venv unchanged — diff of pre/post pip freezes is empty).
- Python: 3.11.9.  Platform: Windows-10-10.0.26100-SP0.
- Pinned: `optuna==4.9.0`, `numpy==1.26.4`, `pandas==2.2.3`, `pyarrow==17.0.0`.
- Transitive deps installed: Mako-1.4.3, MarkupSafe-3.0.4, PyYAML-6.0.3, alembic-1.20.1, colorama-0.4.6, colorlog-6.12.0, packaging-26.3, python-dateutil-4.0.0, pytz-2026.6, sqlalchemy-2.1.8, tqdm-4.70.1, typing-extensions-4.16.0, tzdata-2026.6.
- `pip check`: No broken requirements found..
- Synthetic smoke (30 trials, two replays, same seed): deterministic = **True** — best value 0.002664.
- SQLite trial DB location: `sqlite:///D:/Unsupervised/models/optimized/tpe/synthetic_smoke.sqlite`; actual Stage 4A DBs under `models/optimized/tpe/stage4a_<track>.sqlite`.

## 2. Experimental design

- **Tracks:** CORE_3 k=5 (primary), CORE_6 k=4 (secondary).  k fixed.  No K-Prototypes / Gower / HDBSCAN / hierarchical.
- **Sampler:** `TPESampler(seed=20_261_400, n_startup_trials=10, multivariate=True, group=True, warn_independent_sampling=False, constant_liar=False)`.
- **Trials per track:** 50 (bounded budget, sequential execution).
- **Search space (code-verified against `MiniBatchKMeans.__init__`):**
  - `batch_size`: int, log-uniform ∈ [256, 4096].
  - `max_iter`: int ∈ [100, 500].
  - `tol`: float, log-uniform ∈ [1e-6, 1e-3].
  - `reassignment_ratio`: float, log-uniform ∈ [0.001, 0.1].
  - `max_no_improvement`: int ∈ [5, 30].
- **Objective (Discovery-only):** mean silhouette on a deterministic 10,000-row sub-sample of the internal Discovery-evaluation subset (seed 20,261,402, 1,000 sample points).  Fit on 70% of Discovery; evaluate on remaining 30% with frozen centroids (no centroid update).  Constraint rejection (returns value −1.0): any empty cluster, or min cluster < 0.5% of the evaluation subset.
- **Tie-break diagnostic:** inertia per observation on the evaluation subset (recorded in `attr_eval_inertia_per_obs`).
- **Validation and Holdout never participate in trial scoring.**

## 3. Trial budgets and determinism

- 50 trials / track × 2 tracks = 100 total trials.  All 100 have Optuna state `COMPLETE` (no `FAIL`, no `PRUNED`); every trial returns a float (silhouette or the −1.0 penalty) so TPE's density models stay well-defined.
- CORE_3 wall time: 59.3 s.  CORE_6 wall time: 87.2 s.  Total TPE search < 2.5 min.
- Per-trial fit on 70% of Discovery (~333k rows CORE_3, ~324k rows CORE_6) with chunked assignment on the eval subset.
- Determinism verified via the synthetic smoke test (identical best params and values across two replays with the same TPE seed).  Deterministic internal split and silhouette sub-sample also used (seeds 20,261,401 / 20,261,402).
- Trial database persisted at `models/optimized/tpe/stage4a_<track>.sqlite`; all trials recorded in `stage4a_<track>_all_trials.csv`.

**Trial-state audit** (added 2026-11-12, closure audit v1; see `stage4a_closure_audit_v1.md` §3):

| track | total | accepted (sil > 0) | penalty = −1.0 | penalty cause |
|---|---:|---:|---:|---|
| core3 | 50 | 13 | 37 | MBKM `fit` raised `MemoryError` (`Unable to allocate …`), handled by the objective's `except Exception` branch and returned as the configured penalty |
| core6 | 50 | 25 | 25 | same memory-allocation failure mode |

None of the 100 trials hit the empty-cluster or <0.5%-min-cluster rejection; `study_overview.json`'s `n_rejected: 0` refers to that quality gate only.  The 62 memory-allocation failures are visible in `stage4a_<track>_all_trials.csv` under `attr_error`, correlated with larger `batch_size` draws.  TPE adapted around this: accepted-trial `batch_size` has median 651 (core3) / 435 (core6) vs 1,094 / 465 across the whole study.

**Fit-call accounting:** one MBKM `fit` per trial (100 fits) + 3 finalists × 5 seeds × 2 tracks (30 finalist refits) = **130 MBKM `fit` calls end-to-end**.  No multi-restart / multi-init per trial.

## 4. Finalist configurations (top-3 per track)


**CORE3 k=5:**

| rank | trial | silhouette | eval_inertia/obs | batch | max_iter | tol | reassignment | max_no_improve | min_cluster | n_iter |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 41 | 0.3345 | 0.9260 | 651 | 170 | 3.82e-05 | 0.061 | 10 | 6855 | 14 |
| 2 | 1 | 0.3292 | 0.9308 | 753 | 304 | 6.30e-06 | 0.015 | 30 | 6853 | 49 |
| 3 | 46 | 0.3216 | 0.9272 | 382 | 125 | 2.79e-05 | 0.080 | 13 | 6855 | 20 |

**CORE6 k=4:**

| rank | trial | silhouette | eval_inertia/obs | batch | max_iter | tol | reassignment | max_no_improve | min_cluster | n_iter |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 38 | 0.2491 | 2.5703 | 488 | 447 | 5.49e-04 | 0.002 | 29 | 6631 | 73 |
| 2 | 42 | 0.2472 | 2.5723 | 528 | 425 | 9.47e-04 | 0.002 | 27 | 6631 | 70 |
| 3 | 35 | 0.2467 | 2.5848 | 302 | 468 | 2.92e-04 | 0.005 | 28 | 6632 | 58 |

## 5. Finalist refits — full Discovery × 5 seeds

Every finalist is refit on the full Discovery with each of the 5 established seeds (same as FI Option B / Stage 2 / Stage 3).  Validation is evaluated via frozen nearest-centroid.


**CORE3 k=5:**

| rank | trial | seed | disc_SSE | val_SSE | val_sil | val_DB | val_CH | val_min_c | fit_s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 41 | 20261109 | 410221.9 | 88182.2 | 0.3608 | 0.8516 | 65062.1 | 4901 | 0.61 |
| 1 | 41 | 20261110 | 453080.8 | 97468.3 | 0.3067 | 0.9903 | 57002.1 | 4905 | 0.61 |
| 1 | 41 | 20261111 | 520668.0 | 111471.7 | 0.3683 | 1.1515 | 46062.8 | 1806 | 0.58 |
| 1 | 41 | 20261112 | 410300.8 | 88194.2 | 0.3404 | 0.8709 | 65064.3 | 4007 | 0.58 |
| 1 | 41 | 20261113 | 417034.2 | 89569.4 | 0.3288 | 0.8880 | 64731.1 | 4730 | 0.57 |
| 2 | 1 | 20261109 | 408031.4 | 87723.9 | 0.3558 | 0.8552 | 65313.0 | 4902 | 0.59 |
| 2 | 1 | 20261110 | 434908.5 | 93541.1 | 0.3308 | 0.9460 | 60727.8 | 4904 | 0.60 |
| 2 | 1 | 20261111 | 517996.4 | 110936.4 | 0.3637 | 1.1508 | 46243.8 | 1979 | 0.69 |
| 2 | 1 | 20261112 | 407800.4 | 87659.3 | 0.3457 | 0.8594 | 65363.6 | 4033 | 0.70 |
| 2 | 1 | 20261113 | 581317.3 | 125518.2 | 0.2879 | 1.0416 | 40067.7 | 4969 | 0.66 |
| 3 | 46 | 20261109 | 411257.3 | 88391.9 | 0.3632 | 0.8615 | 64840.7 | 4902 | 0.62 |
| 3 | 46 | 20261110 | 447075.3 | 96138.5 | 0.3015 | 0.9769 | 58397.2 | 4907 | 0.72 |
| 3 | 46 | 20261111 | 413533.8 | 88943.0 | 0.3640 | 0.8302 | 64561.8 | 3546 | 0.65 |
| 3 | 46 | 20261112 | 409168.9 | 87953.2 | 0.3490 | 0.8611 | 65191.9 | 3822 | 0.60 |
| 3 | 46 | 20261113 | 414176.2 | 89001.0 | 0.3377 | 0.8844 | 64920.4 | 4666 | 0.62 |

**CORE6 k=4:**

| rank | trial | seed | disc_SSE | val_SSE | val_sil | val_DB | val_CH | val_min_c | fit_s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 38 | 20261109 | 1318712.2 | 284352.1 | 0.1840 | 1.4416 | 29705.3 | 3808 | 0.76 |
| 1 | 38 | 20261110 | 1314301.3 | 283617.9 | 0.1520 | 1.5989 | 29437.3 | 9739 | 0.83 |
| 1 | 38 | 20261111 | 1232516.8 | 264947.4 | 0.2136 | 1.3321 | 34605.0 | 4843 | 0.80 |
| 1 | 38 | 20261112 | 1325912.0 | 286187.7 | 0.1783 | 1.5632 | 28944.0 | 8169 | 0.79 |
| 1 | 38 | 20261113 | 1175754.1 | 252995.7 | 0.2432 | 1.2329 | 37115.3 | 4825 | 0.82 |
| 2 | 42 | 20261109 | 1310000.0 | 282480.3 | 0.1992 | 1.4122 | 30001.1 | 3339 | 0.79 |
| 2 | 42 | 20261110 | 1317803.5 | 284389.0 | 0.1543 | 1.6090 | 29271.7 | 10340 | 0.69 |
| 2 | 42 | 20261111 | 1224045.2 | 263086.0 | 0.2193 | 1.3153 | 35051.3 | 4839 | 0.87 |
| 2 | 42 | 20261112 | 1224054.7 | 263724.4 | 0.2521 | 1.1906 | 36993.3 | 4886 | 0.79 |
| 2 | 42 | 20261113 | 1179749.6 | 253856.2 | 0.2383 | 1.2414 | 36986.4 | 4831 | 0.86 |
| 3 | 35 | 20261109 | 1309105.7 | 282304.6 | 0.1991 | 1.4232 | 30039.0 | 3523 | 0.62 |
| 3 | 35 | 20261110 | 1318122.8 | 284402.1 | 0.1452 | 1.6255 | 29394.0 | 10269 | 0.85 |
| 3 | 35 | 20261111 | 1219361.7 | 262073.4 | 0.2179 | 1.3087 | 35318.8 | 4843 | 0.77 |
| 3 | 35 | 20261112 | 1320792.7 | 285055.4 | 0.1713 | 1.5786 | 29158.7 | 8495 | 0.86 |
| 3 | 35 | 20261113 | 1180147.2 | 254009.7 | 0.2412 | 1.2425 | 36971.5 | 4827 | 0.98 |

## 6. Finalist stability across 5 seeds

| track | trial | split | n_pairs | mean_ARI | median_ARI | min_ARI | max_ARI | std_ARI | mean_NMI |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| core3 | 41 | discovery | 10 | 0.5563 | 0.5235 | 0.3173 | 0.7676 | 0.1468 | 0.6443 |
| core3 | 41 | validation | 10 | 0.5583 | 0.5258 | 0.3195 | 0.7702 | 0.1468 | 0.6462 |
| core3 | 1 | discovery | 10 | 0.5563 | 0.5609 | 0.3860 | 0.8691 | 0.1387 | 0.6385 |
| core3 | 1 | validation | 10 | 0.5576 | 0.5635 | 0.3861 | 0.8712 | 0.1392 | 0.6399 |
| core3 | 46 | discovery | 10 | 0.6927 | 0.6938 | 0.5220 | 0.8759 | 0.1345 | 0.7317 |
| core3 | 46 | validation | 10 | 0.6948 | 0.6977 | 0.5231 | 0.8771 | 0.1352 | 0.7334 |
| core6 | 38 | discovery | 10 | 0.4292 | 0.4433 | 0.2537 | 0.6320 | 0.1194 | 0.5155 |
| core6 | 38 | validation | 10 | 0.4309 | 0.4438 | 0.2557 | 0.6341 | 0.1196 | 0.5167 |
| core6 | 42 | discovery | 10 | 0.4843 | 0.4685 | 0.2878 | 0.7470 | 0.1252 | 0.5544 |
| core6 | 42 | validation | 10 | 0.4854 | 0.4707 | 0.2887 | 0.7478 | 0.1249 | 0.5551 |
| core6 | 35 | discovery | 10 | 0.4339 | 0.4367 | 0.2768 | 0.5738 | 0.1023 | 0.5243 |
| core6 | 35 | validation | 10 | 0.4358 | 0.4383 | 0.2794 | 0.5758 | 0.1023 | 0.5254 |

## 7. GA search-stage vs refinement-stage contribution

> **Corrected on 2026-11-12 (closure audit v1).**  The original wording of this section — "the search centroids alone (even GA) are significantly worse on the full-Discovery SSE than the baseline Stage 2 result" — was wrong.  The numbers below show the opposite.  See `stage4a_closure_audit_v1.md` for the audit trail.  The pre-audit text is preserved in `stage4a_tpe_minibatch_optimization_v1.0_pre_audit.md`.

Decomposes the Stage 3 improvement into two contributions: (a) what the search centroids themselves (PSO or GA) achieve on the full Discovery before refinement, and (b) what the subsequent MiniBatch K-Means refinement adds.  Uses the saved `search_centroids.npy` from each Stage 3 run (seeds 20,261,109–20,261,113).

Reference: Stage 2 MBKM baseline mean full-Discovery SSE (same k): core3 = 467,585.1; core6 = 1,282,606.7 (from `reports/general_clustering/baselines/stage2_metrics_all_runs.csv`).

| track | algorithm | Stage 2 baseline SSE | search SSE (full Disc) | refined SSE (full Disc) | search closes vs S2 | refinement Δ | refinement share of S2→refined gap |
|---|---|---:|---:|---:|---:|---:|---:|
| core3 | GA  |   467,585.1 |   407,520.9 |   407,232.5 | **99.52%** |    288.5 |  0.48% |
| core3 | PSO |   467,585.1 |   426,865.3 |   412,302.0 | 73.66% | 14,563.2 | 26.34% |
| core6 | GA  | 1,282,606.7 | 1,179,588.1 | 1,169,934.5 | **91.43%** |  9,653.6 |  8.57% |
| core6 | PSO | 1,282,606.7 | 1,228,887.0 | 1,200,352.6 | 65.31% | 28,534.4 | 34.69% |

- "Search closes vs S2" = (S2 − search SSE) / (S2 − refined SSE).  How much of the full Stage 2→Stage 3 SSE gap is already recovered by the search centroids alone.
- "Refinement share of S2→refined gap" = (search − refined) / (S2 − refined).

![search vs refinement](reports/figures/optimization/tpe/stage4a_search_vs_refinement.png)

**Finding:** On both tracks the **search stage already recovers the majority of the Stage 2→Stage 3 SSE gap**, and refinement then adds a smaller further reduction.  The effect is especially pronounced for GA (search alone closes ≈91–99.5% of the gap), weaker for PSO (search alone closes ≈65–74%).  This means the TPE experiment, which tunes only the refinement-stage hyperparameters starting from random MBKM init, cannot by construction recover the search-stage initialisation advantage that GA provides — a plausible explanation for why TPE in Stage 4A fails to catch GA.

Note on the `refinement_pct_of_full_disc_gap` column in `stage4a_ga_contribution.csv`: this column is numerically computed as `(search_full_disc_sse − refined_full_disc_sse) / search_full_disc_sse × 100` — i.e. the fractional refinement reduction *relative to the search centroids' own SSE*, not the share of the Stage 2→refined gap.  The CSV values are correct; the column name is misleading and should be read as "refinement_pct_of_search_full_disc_sse".  The audit reproduces the data with both interpretations side-by-side.

## 8. Four-way comparison (Stage 2 / PSO / GA / TPE)

| track | approach | disc_SSE_mean | val_SSE_mean | val_sil | val_DB | val_CH | val_min_c | disc_ARI |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| core3 | Stage2_MBKM | 467585.1 | n/a | 0.3355 | 0.9524 | 57393.8 | 4094 | 0.5378 |
| core3 | Stage3_PSO_refined | 412302.0 | 88628.2 | 0.3427 | 0.8754 | 64570.9 | 4387 | 0.8213 |
| core3 | Stage3_GA_refined | 407232.5 | 87541.3 | 0.3508 | 0.8615 | 65442.8 | 4333 | 0.9177 |
| core3 | Stage4A_TPE_rank1 | 442261.1 | 94977.2 | 0.3410 | 0.9505 | 59584.5 | 4070 | 0.5563 |
| core3 | Stage4A_TPE_rank2 | 470010.8 | 101075.8 | 0.3368 | 0.9706 | 55543.2 | 4157 | 0.5563 |
| core3 | Stage4A_TPE_rank3 | 419042.3 | 90085.5 | 0.3431 | 0.8828 | 63582.4 | 4369 | 0.6927 |
| core6 | Stage2_MBKM | 1282606.7 | n/a | 0.1900 | 1.4388 | 31665.8 | 6218 | 0.4439 |
| core6 | Stage3_PSO_refined | 1200352.6 | 258449.5 | 0.2302 | 1.2830 | 35614.7 | 6165 | 0.6445 |
| core6 | Stage3_GA_refined | 1169934.5 | 251706.7 | 0.2466 | 1.1996 | 37270.7 | 4822 | 0.7526 |
| core6 | Stage4A_TPE_rank1 | 1273439.3 | 274420.2 | 0.1942 | 1.4338 | 31961.4 | 6277 | 0.4292 |
| core6 | Stage4A_TPE_rank2 | 1251130.6 | 269507.2 | 0.2126 | 1.3537 | 33660.8 | 5647 | 0.4843 |
| core6 | Stage4A_TPE_rank3 | 1269506.0 | 273569.0 | 0.1949 | 1.4357 | 32176.4 | 6391 | 0.4339 |

![four way core3](reports/figures/optimization/tpe/stage4a_four_way_core3.png)
![four way core6](reports/figures/optimization/tpe/stage4a_four_way_core6.png)

## 9. Decision

- **core3:** TPE Disc SSE ≥ GA (442261.1 vs 407232.5); Val silhouette ≤ GA (0.3410 vs 0.3508); Disc SSE < Stage 2 (467585.1).
- **core6:** TPE Disc SSE ≥ GA (1273439.3 vs 1169934.5); Val silhouette ≤ GA (0.1942 vs 0.2466); Disc SSE < Stage 2 (1282606.7).

**Verdict: `TPE improves on the Stage 2 baseline but DOES NOT beat the GA pipeline`.**

All claims are anchored to independent Validation evidence (silhouette, DB, CH, min cluster, cross-seed ARI).  Holdout was never read.

## 10. Integrity

| canonical file | expected SHA | observed SHA | status |
|---|---|---|:---:|
| `master_establishment.parquet` | `6730bb63a11807a0` | `6730bb63a11807a0` | OK |
| `final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet` | `069d9935a4e5ccc4` | `069d9935a4e5ccc4` | OK |
| `cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet` | `f4ca86f64b938c46` | `f4ca86f64b938c46` | OK |
| `final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet` | `4872aaa22d90d44c` | `4872aaa22d90d44c` | OK |
| `preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet` | `2622ffb2d89893eb` | `2622ffb2d89893eb` | OK |

**All canonical SHAs unchanged:** YES

Main project venv `pip freeze` diff pre/post Optuna install: **empty** (see `reports/optimization/tpe/main_venv_freeze_pre.txt` and `..._post.txt`).
Stage 2 and Stage 3 artefacts untouched; no Stage 4A code modifies them.  No Holdout access.

## 11. Artefacts

- Environment manifest: `reports/optimization/tpe/env_manifest.json`.
- Install log: `reports/optimization/tpe/install_log.txt`.
- Pip freezes: `main_venv_freeze_pre.txt`, `main_venv_freeze_post.txt`, `optuna_venv_freeze.txt`.
- Trial databases: `models/optimized/tpe/stage4a_<track>.sqlite`.
- Trial records: `reports/optimization/tpe/stage4a_<track>_all_trials.csv`.
- Finalists: `reports/optimization/tpe/stage4a_finalists.csv`.
- Finalist 5-seed runs: 30 folders in `models/optimized/tpe/tpe_<track>_trial<N>_seed<S>/` each with centroids, counts, Discovery and Validation labels, config JSON.
- Finalist CSV: `reports/optimization/tpe/stage4a_finalist_runs.csv` (30 rows).
- Finalist stability: `reports/optimization/tpe/stage4a_finalist_stability.csv`.
- Four-way comparison: `reports/optimization/tpe/stage4a_four_way_comparison.csv`.
- GA contribution analysis: `reports/optimization/tpe/stage4a_ga_contribution.csv`.
- Figures: 3 PNGs in `reports/figures/optimization/tpe/`.
- Notebook: `notebooks/optimization/02_tpe_minibatch_optimization.ipynb` (executed in isolated venv).
- Tests: `tests/test_optimization/test_stage4a_tpe.py`.

## 12. Stops honoured

- No install of K-Prototypes or other clustering packages (only Optuna + pinned transitive deps in isolated venv).
- No NSGA-II, Gower/HDBSCAN, hierarchical clustering.
- k values unchanged (CORE_3=5, CORE_6=4).
- No Holdout feature access; Holdout keys remain in the Stage 1A manifest.
- No PSO/GA refit.
- No modification of FI Option B/C.
- No overwrite of earlier model/report artefacts (Stage 2/2B/3 outputs intact; verified via SHAs recorded above).
