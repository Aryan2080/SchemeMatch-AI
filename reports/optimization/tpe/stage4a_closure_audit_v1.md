# Stage 4A — Closure Correction and Provenance Audit (v1)

Date: 2026-11-12.  Scope: read-only audit of the completed Stage 4A TPE experiments and their reporting.  No model was refit; no experiment, baseline, PSO/GA output or Holdout artefact was touched; no package install or environment change.

## 0. What this audit does

Six things, all requested by the user on 2026-11-12:

1. Verifies the reported SSE values in the GA search-vs-refinement decomposition are computed on a like-for-like basis, and corrects the (incorrect) interpretation attached to them in both the Stage 4A and Stage 3 reports.
2. Reconciles the fit-count accounting (100 Optuna trials vs the "1,000 MBKM fits" claim previously made in chat).
3. Verifies TPE objective integrity: deterministic internal split, no Validation/Holdout participation, sample-key hashes, trial-state tallies, stopping behaviour, seed controls, and finalist trial correspondence.
4. Verifies fairness of the Stage 2 / Stage 3 / Stage 4A Validation-metric comparison.
5. Preserves the pre-audit versions of both affected reports.
6. Re-verifies canonical and upstream artefact SHAs and re-runs the regression after the documentation changes.

## 1. GA search-stage vs refinement-stage — corrected interpretation

### 1.1 Facts (reproduced from `reports/optimization/tpe/stage4a_ga_contribution.csv`)

Full-Discovery SSE, mean over 5 seeds (20,261,109–20,261,113):

| track | algorithm | Stage 2 baseline SSE | search SSE | refined SSE |
|---|---|---:|---:|---:|
| core3 | GA  |   467,585.1 |   407,520.9 |   407,232.5 |
| core3 | PSO |   467,585.1 |   426,865.3 |   412,302.0 |
| core6 | GA  | 1,282,606.7 | 1,179,588.1 | 1,169,934.5 |
| core6 | PSO | 1,282,606.7 | 1,228,887.0 | 1,200,352.6 |

Stage 2 baseline values are the `inertia_discovery` mean over 5 seeds at the leading k, read from `reports/general_clustering/baselines/stage2_metrics_all_runs.csv` (track=`core3`, k=5) and (track=`core6`, k=4).  Search and refined values are from `stage4a_ga_contribution.csv`, generated in `build_stage4a_comparison.py` by:

- loading the Stage 1B Discovery matrix for the track (SHA `f56fd69046cd9e8f` for core3, `3b6279775b796270` for core6),
- selecting the same `__scaled` feature columns in the same order as the matrix persists,
- applying `compute_sse(X_disc, centroids)` from `src/optimization/objective.py` to `search_centroids.npy` and reading `refine_final_sse_full_disc` from the Stage 3 run's `config.json` for the refined value.

Common denominators verified:
- Same full-Discovery observations (same `core{3,6}_discovery.parquet`, same row count).
- Same feature representation and order (Stage 1B scaler frozen; one scaler per track; hash recorded in `stage4a_upstream_hashes_v1.json`).
- Same SSE definition (`compute_sse` = sum of squared distances from each point to its nearest centroid among the k fitted centroids).

### 1.2 Previous (incorrect) narrative

The v1.0 Stage 4A report §7 said, in part: *"The refinement stage is responsible for the overwhelming majority of the full-Discovery SSE drop in Stage 3.  The search centroids alone (even GA) are significantly worse on the full-Discovery SSE than the baseline Stage 2 result; refinement then closes most of the gap."*

The v1.0 Stage 3 report (around line 208 of `reports/optimization/stage3_pso_ga_optimization_v1.md`) said: *"The improvement is driven primarily by the full-Discovery MiniBatch K-Means **refinement** stage initialised from search centroids."*

Both statements contradict the numbers above: 407,520.9 is lower than 467,585.1, not higher.

### 1.3 Corrected interpretation

Share of the Stage 2→Stage 3-refined SSE gap already recovered by the search centroids alone (before refinement):

| track | algo | S2 − search | S2 − refined | **search's share of gap** | refinement adds |
|---|---|---:|---:|---:|---:|
| core3 | GA  |  60,064.2 |   60,352.6 | **99.52%** |  0.48% |
| core3 | PSO |  40,719.8 |   55,283.1 | 73.66% | 26.34% |
| core6 | GA  | 103,018.6 |  112,672.2 | **91.43%** |  8.57% |
| core6 | PSO |  53,719.7 |   82,254.1 | 65.31% | 34.69% |

**Correct reading:** for GA the search stage is already doing nearly all the work; refinement is a small polish.  For PSO the search centroids are coarser and refinement contributes more.  The Stage 3 recipe remains "search → refinement" end-to-end, but attributing the win to refinement alone is wrong.

### 1.4 Implication for Stage 4A

TPE in Stage 4A tunes only MBKM-refinement hyperparameters (`batch_size`, `max_iter`, `tol`, `reassignment_ratio`, `max_no_improvement`) starting from random MBKM initialisation.  It cannot by construction recover the search-stage basin that GA provides.  The corrected GA-contribution decomposition explains *why* TPE lands between Stage 2 and Stage 3-GA on both tracks: the gap it cannot close is exactly the gap owned by the search stage, which TPE never ran.

### 1.5 CSV column-name clarification

The column `refinement_pct_of_full_disc_gap` in `stage4a_ga_contribution.csv` is numerically `(search_full_disc_sse − refined_full_disc_sse) / search_full_disc_sse × 100`.  That is the refinement improvement *as a fraction of the search centroids' own full-Discovery SSE*, **not** the refinement share of the Stage 2→refined gap.  The numbers in the CSV are correct; the column name is misleading.  This audit's §1.3 reports the gap-share interpretation.  The column is not renamed to preserve the frozen CSV; readers should treat the column as `refinement_pct_of_search_full_disc_sse`.

### 1.6 Corrections applied

- `reports/optimization/tpe/stage4a_tpe_minibatch_optimization_v1.md` §7 — rewritten with the corrected table, both interpretations, and a pointer to this audit.
- `reports/optimization/stage3_pso_ga_optimization_v1.md` — the "driven primarily by the refinement stage" sentence is annotated with an inline correction pointing to this audit.
- Pre-audit text preserved verbatim at `reports/optimization/tpe/stage4a_tpe_minibatch_optimization_v1.0_pre_audit.md` and `reports/optimization/stage3_pso_ga_optimization_v1.0_pre_audit.md`.
- No `stage4a_ga_contribution.csv` row, no Stage 3 artefact and no model were modified.

## 2. Fit-count accounting — reconciled

A chat message during Stage 4A closure claimed "1,000 MBKM fits".  That was wrong.

What was actually run:

| stage | fits per unit | units | total MBKM `fit` calls |
|---|---:|---|---:|
| TPE search | 1 fit per trial | 50 trials × 2 tracks | **100** |
| Finalist refit | 1 fit per (finalist × seed) | 3 finalists × 5 seeds × 2 tracks | **30** |
| | | **grand total** | **130** |

The 100 trial fits are each a single MBKM fit on the 70%-of-Discovery fitting subset; the 30%-of-Discovery evaluation subset is scored by frozen nearest-centroid assignment, not re-fit.  The 30 finalist refits are single MBKM fits on the full Discovery.  No multi-start, no cross-validation fold loop, and the stability analysis uses the C(5,2)=10 pairwise label comparisons between the 5 already-saved finalist runs per finalist — it does not spawn additional fits.

The 100-trial figure is verifiable directly from the SQLite study databases: each has `SELECT COUNT(*) FROM trials` = 50.  The 30-refit figure is verifiable from `ls models/optimized/tpe/tpe_*_trial*_seed*` (30 folders, each with a `centroids.npy`).

## 3. TPE objective integrity

### 3.1 Deterministic internal split

Implemented in `_internal_split(n, seed, fit_frac)` at `scripts/experiments/optimization/tpe/run_stage4a_tpe_study.py:88`:

```python
rng = np.random.default_rng(seed)        # seed = CFG["internal_split"]["sample_seed"] = 20_261_401
perm = rng.permutation(n)
cut = int(round(0.70 * n))
return np.sort(perm[:cut]), np.sort(perm[cut:])
```

Called once per track in `run_study_for_track`; the resulting `fit_idx` and `eval_idx` are captured in the closure of `_objective_factory` and reused across all 50 trials in that track.  No trial mutates them.

Composite-key SHA-256-16 of the index-ordered keys (fsu, segno, sss, estno) at those positions:

| track | n_disc | fit_n | eval_n | fit_keys_sha16 | eval_keys_sha16 |
|---|---:|---:|---:|---|---|
| core3 | 475,971 | 333,180 | 142,791 | `d54e1fc96bca762d` | `acda4b6eadc8daa3` |
| core6 | 463,255 | 324,278 | 138,977 | `a10beb1448e39e99` | `daa7f2a87077d47d` |

Internal evaluation silhouette sub-sample (same `sub` indices for every trial, computed once per track from seed 20,261,402):

| track | sub10k_keys_sha16 |
|---|---|
| core3 | `bbb4f2d1a064eb00` |
| core6 | `e6e0937fb7d5193c` |

### 3.2 No Validation / no Holdout participation in the TPE objective

The objective function body (`_objective_factory` → `objective`) reads only `X_fit`, `X_eval`, and the sub-sample `X_eval_sub`, all three derived from `core{3,6}_discovery.parquet`.  It never opens `core{3,6}_validation.parquet` and never opens the Holdout key manifest.  Validation and Holdout metrics appear only in the **finalist refit** (`run_stage4a_finalist_refit.py`), which runs *after* the study has completed and centroids are frozen, and never in the loop that TPE's sampler sees.

Verified by `grep -n "validation\|holdout" scripts/experiments/optimization/tpe/run_stage4a_tpe_study.py`: no match.

### 3.3 Trial state tallies

From `stage4a_<track>_all_trials.csv`:

| track | total | Optuna `COMPLETE` | Optuna `FAIL` | Optuna `PRUNED` | value=−1.0 (penalty) | accepted (value>0) |
|---|---:|---:|---:|---:|---:|---:|
| core3 | 50 | 50 | 0 | 0 | 37 | 13 |
| core6 | 50 | 50 | 0 | 0 | 25 | 25 |

All 100 trials completed from Optuna's perspective because the objective always returns a finite float (either the silhouette or the penalty value).  The 37+25 = 62 penalty trials were caused by a `MemoryError` inside MBKM `fit` for larger `batch_size` draws — `attr_error` in the CSV contains strings of the form `"Unable to allocate 38.1 MiB for an array with shape (333180, 5, 3) …"`.  `study_overview.json`'s `n_rejected: 0` field reports only the empty-cluster / <0.5%-min-cluster rejection count, which is correctly zero (no trial that produced a valid silhouette failed the cluster-size gate); the memory-failure count is not folded into that field.

### 3.4 Stopping behaviour and the role of `tol`

Among accepted trials (value > 0):

| track | n | n_iter range | `n_iter ≥ max_iter` | converged by `tol` | stopped by `max_no_improvement` (patience) |
|---|---:|---|---:|---:|---:|
| core3 | 13 | 10 – 49 | 0 | 0 | 13 |
| core6 | 25 | 11 – 73 | 0 | 0 | 25 |

Zero accepted trials crossed the `max_iter` budget, and zero signalled convergence via `tol`.  Every accepted trial stopped because the no-improvement counter reached `max_no_improvement` — the same pattern recorded for Stage 2 ("all 70 runs stopped by patience").  **`tol` did not materially affect stopping outcomes**; the patience knob dominated the budget, so the TPE study's choice of `tol` is a nuisance parameter for the objective.  This is not a flaw — `tol` is still part of the search space because MBKM honours it — but the sensitivity is ≈ 0 in this region.

### 3.5 Seed controls

- TPE sampler seed: `20,261,400` (fixed; same for both tracks; stored in `env_manifest.json` and in each trial database).
- Internal split sample seed: `20,261,401`.
- Internal silhouette seed: `20,261,402`.
- MBKM fit seed for every trial: `20,261,109` (fixed by `CFG["tracks"][track]["fit_seed"]`; the same seed is used inside every one of the 50 trials of a track).
- Finalist refit seeds: `20,261,109, 20,261,110, 20,261,111, 20,261,112, 20,261,113`.
- Validation silhouette sub-sample seed: `20,261,200`; the per-finalist silhouette sample seed inside that subsample is `20,261,200 + finalist_seed` (Stage 3 and Stage 4A use the identical `cfg["silhouette_seed"] + seed` formula; see §4).

All six seeds are declared in `configs/optimization/tpe/stage4a_tpe_config_v1.json` and read by the code at the exact paths named above.  The study databases record them in the per-trial `system_attrs` and in `env_manifest.json`.

### 3.6 Finalist trial correspondence

`stage4a_finalists.csv` records `trial_number` for each of the 3 finalists per track.  Independent re-selection from the `all_trials.csv` by sorting accepted trials on `(value desc, attr_eval_inertia_per_obs asc)` and taking the top 3 reproduces exactly:

| track | finalists.csv | reselected from all_trials.csv |
|---|---|---|
| core3 | [41, 1, 46] | [41, 1, 46] |
| core6 | [38, 42, 35] | [38, 42, 35] |

All 30 expected finalist directories exist under `models/optimized/tpe/tpe_<track>_trial<N>_seed<S>/`, each with `centroids.npy`, `counts.npy`, `disc_labels.parquet`, `val_labels.parquet`, `config.json`.  The `config.json` of each directory records the finalist's trial number, seed, tuned parameters, fit statistics, and both input matrix SHAs (Discovery and Validation).

## 4. Comparison fairness — Stage 2 / Stage 3 / Stage 4A

### 4.1 Input matrices

All three stages read the same files:

- `data/processed/general_clustering/matrices/core3_validation.parquet` (SHA-256-16 = `46f7955aafb44509`)
- `data/processed/general_clustering/matrices/core6_validation.parquet` (SHA-256-16 = `a4ee6bd49f40d8da`)

with the same key columns and the same `__scaled` feature columns in the same order.  The input set of rows and features is identical.

### 4.2 Silhouette, Davies-Bouldin, Calinski-Harabasz — methodology comparison

| metric | Stage 2 (`run_stage2_mbkm_baseline.py`) | Stage 3 (`run_stage3_optimization.py`) | Stage 4A (`run_stage4a_finalist_refit.py`) |
|---|---|---|---|
| Validation 15k sub-sample | `_stratified_subsample(X, labels, 15000, seed+3)` — size proportional to cluster, per-run varying keys | `rng = np.random.default_rng(20261200); sub = rng.choice(n, 15000, replace=False)` — uniform, fixed keys | **identical to Stage 3** — same seed 20,261,200, same `rng.choice` formula |
| Silhouette sample size | 1,500 | 1,500 | 1,500 |
| Silhouette seed | `seed + 4` | `cfg["silhouette_seed"] + seed = 20261200 + run_seed` | **identical to Stage 3** |
| `davies_bouldin_index` input | 15k stratified sub | 15k uniform fixed sub | 15k uniform fixed sub (same keys as Stage 3) |
| `calinski_harabasz_index` input | full Validation | full Validation | full Validation |

- Silhouette, DB and CH use the same project-local implementations (`src/schememmatch/clustering.py`) across all three stages.
- Stage 3 and Stage 4A use **identical Validation 15k sub-sample keys**; cross-stage comparison between Stage 3 and Stage 4A silhouette/DB is strictly like-for-like.
- Stage 2's silhouette/DB use a **stratified** 15k sub (different keys from Stage 3/4A) and a per-run varying seed.  Over 15k points the sub is a large fraction of the ~100k Validation; empirically the silhouette/DB numbers agree closely with the uniform-sub approach, and CH is identical by construction (full Validation).  The comparison is close to like-for-like but not perfectly so for silhouette/DB on the Stage 2 row.
- Validation sub-sample key hashes (uniform, seed 20,261,200): core3 = `6b7e38af8be12d48`; core6 = `ee4ded22abb15945`.

### 4.3 Verdict

Stage 2 vs Stage 3/4A silhouette and DB comparisons are **close but not perfectly like-for-like** (different sub-sample keys).  Stage 3 vs Stage 4A comparisons are **perfectly like-for-like** across silhouette, DB and CH (identical sub-sample keys for all three).  Headline Stage 4A conclusion — "Stage 3 GA still leads" — rests on the Stage 3 ↔ Stage 4A comparison, which is the fair one; it is unaffected.

## 5. Canonical and upstream artefact hashes

Re-verified today, unchanged vs install-time manifest (`env_manifest.json`) and vs the persisted hash audit (`reports/optimization/tpe/stage4a_upstream_hashes_v1.json`):

**Canonical:**
- `data/processed/master_establishment.parquet` → `6730bb63a11807a0`
- `data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet` → `069d9935a4e5ccc4`
- `data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet` → `f4ca86f64b938c46`
- `data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet` → `4872aaa22d90d44c`
- `data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet` → `2622ffb2d89893eb`

**Upstream (Stage 1A / 1B / 2 / 3):** per `stage4a_upstream_hashes_v1.json`, 0 missing.  Stage 1B Discovery matrix SHAs (core3 = `f56fd69046cd9e8f`, core6 = `3b6279775b796270`) match the per-study SHAs recorded inside `stage4a_study_overview.json`, confirming the study ran against the canonical frozen inputs.

## 6. Changes applied and preserved

- `reports/optimization/tpe/stage4a_tpe_minibatch_optimization_v1.md` — §3 (trial-state audit + fit accounting) and §7 (GA search-vs-refinement) rewritten.
- `reports/optimization/stage3_pso_ga_optimization_v1.md` — line-208 interpretation annotated with an inline correction.
- `reports/optimization/tpe/stage4a_tpe_minibatch_optimization_v1.0_pre_audit.md` — pre-audit Stage 4A report, preserved verbatim.
- `reports/optimization/stage3_pso_ga_optimization_v1.0_pre_audit.md` — pre-audit Stage 3 report, preserved verbatim.
- `reports/optimization/tpe/stage4a_closure_audit_v1.md` — this document.

No experiment artefact, model folder, SQLite database, CSV of trial/finalist/comparison numbers, or figure was modified by this audit.

## 7. Stops honoured

- Zero TPE studies re-run; zero baseline/PSO/GA fits re-run; zero Holdout access; zero package installs; zero changes to `.venv` or `.venv_optuna`; zero Stage 4B work.
- Closure audit is read-only and documentation-only.
