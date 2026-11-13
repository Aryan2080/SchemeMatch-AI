# Stage 5 — Algorithm Comparison

**Date (local):** 2026-11-09.
**Scope:** candidate clustering algorithms, their fit with the SchemeMatch data, and computational practicality on 712,651 establishments. **No algorithm has been executed.**

## 1. Candidate algorithms

| # | Algorithm | Distance | Needs dense NaN-free input? | Pre-set k? | Scales to 712k? |
|---|---|---|---|---|---|
| 1 | K-Means (sklearn) | Euclidean | Yes | Yes | **Yes** on CORE_6 complete-case (n=667k, d=6-12) |
| 2 | MiniBatch K-Means | Euclidean | Yes | Yes | **Yes** on any cohort size |
| 3 | K-Prototypes (kmodes package) | Mixed (Euclidean + Hamming) | Yes | Yes | **Maybe** — ~minutes-to-hours on 712k × 87 |
| 4 | Agglomerative (sklearn Ward / Average) | Euclidean / Gower | Yes | No (dendrogram) | **No** on 712k; **Yes** on ≤ 10k stratified sample |
| 5 | HDBSCAN (Euclidean, Ball-tree) | Euclidean | Yes | No (density-based) | **Yes** on 712k with reduced dimensionality |
| 6 | HDBSCAN (Gower metric) | Gower (NaN-aware) | No (NaN tolerated) | No | **No** on 712k; **Yes** on ≤ 20k sample |
| 7 | Gaussian Mixture Model | Mahalanobis | Yes | Yes | **Yes** on CORE_6 complete-case; slow on d=87 |
| 8 | BIRCH | Euclidean | Yes | Optional | **Yes** (designed for large n) |
| 9 | DBSCAN | Euclidean | Yes | No (needs eps) | **Maybe** — eps selection is fragile on d=87 |

### Notes

- **sklearn KMeans / MiniBatchKMeans / GaussianMixture / BIRCH** do NOT accept NaN. Any Stage 5 run using these must either filter rows (M1 / M2 from `stage5_missingness_strategy.md`) or be given a dense cohort.
- **kmodes.K-Prototypes** is Python-only, not NumPy-optimised. Expect ~1-3 hours on 712k × 87. Feasible but slow.
- **HDBSCAN** (`hdbscan` package) with Ball-tree can handle 712k in Euclidean; Gower is a Python-level callable so is quadratic.
- **Gower + hierarchical** is the richest structural view but needs a ≤10k sample (strictly hierarchical) or ≤20k (density-based).

## 2. How each algorithm pairs with a strategy from Stage 5A

| Strategy | Primary algorithm | Secondary | Cohort size |
|---|---|---|---|
| A — complete-case CORE_6 | MiniBatch K-Means | GMM, BIRCH | 667,520 |
| A — complete-case CORE_6 + core categoricals | MiniBatch K-Means (with W1 or W2 weighting) | K-Prototypes | 667,520 |
| B — mixed-data NaN-aware | HDBSCAN with Gower (on 20k sample) | — | 20,000 |
| C — HWE compensation | MiniBatch K-Means | GMM | 196,650 |
| C — ICT detailed | MiniBatch K-Means | HDBSCAN | 321,855 |
| C — Loans | MiniBatch K-Means | HDBSCAN | 74,241 |
| C — Non-market | Agglomerative Ward | MiniBatch K-Means | 4,474 |

## 3. K selection

- **MiniBatch K-Means:** sweep k ∈ {4, 6, 8, 10, 12} with 10 random seeds each. Use elbow + silhouette on 20k sample to choose.
- **GMM:** BIC curve over k.
- **HDBSCAN:** no pre-set k. Report the dendrogram-derived cluster count.
- **Agglomerative (sample-only):** full dendrogram; cut at a height that produces a stable partition (~5-10 clusters).

## 4. Feasibility quick-reference

| Candidate experiment | Rows | Dim | Memory est | Wall-clock est (this host) |
|---|---:|---:|---|---|
| A.CORE_6 MiniBatch K-Means k=8, 10 seeds | 667,520 | 6 | ~40 MB | ~1-3 min |
| A.CORE_6+cat MiniBatch K-Means k=8, 10 seeds | 667,520 | 62 | ~400 MB | ~3-8 min |
| C.HWE MiniBatch K-Means k=6 | 196,650 | 10 | ~15 MB | ~30 s |
| C.ICT MiniBatch K-Means k=6 | 321,855 | 28 | ~75 MB | ~1 min |
| C.Loans MiniBatch K-Means k=6 | 74,241 | 10 | ~5 MB | ~15 s |
| C.NonMarket Agglomerative Ward k=4-6 | 4,474 | 9 | ~20 MB | ~5 s |
| B.Gower-sample HDBSCAN | 20,000 | 87 | ~3.2 GB | ~5-15 min (pairwise) |
| Sample hierarchical Ward | 10,000 | 6 | ~800 MB | ~2-5 min |
| K-Prototypes on 712k × 87 | 712,651 | 87 | ~700 MB | ~1-3 hours |

All within the host envelope except the 1-3 hour K-Prototypes run, which can be background-queued.

## 5. Reproducibility requirements for each Stage 5 run

Every experiment must persist:

- `seed` (fixed; propose 20261109)
- `k` or density parameters
- Weights (if any) per column or per family
- Fitted centroid / medoid / model parameters
- Partition assignments: `(entity_key.row_id, cluster_id)` — joined via Entity Key file
- Silhouette / DBI / CH scores
- Runtime log

Store under `data/processed/clustering_experiments/exp_<id>/` — a new directory per experiment. **The Clustering Matrix v1 is never modified.**

## 6. What is NOT in this document

- No algorithm has been fitted.
- No distance has been computed.
- No sample has been drawn.
- No partition exists.

## 7. Recommendation

Begin Stage 5 with:

1. **A.MiniBatch — CORE_6**, k ∈ {4, 6, 8, 10, 12}, 10 seeds each. 50 runs total; ≤ 30 minutes end-to-end.
2. **A.MiniBatch+ — CORE_6 + core categoricals**, same k sweep, with W1 (unweighted) and W2 (family-normalised) variants. 100 runs total; ≤ 2 hours.
3. **C.Specialist** — one MiniBatch K-Means run per cohort at the best k from the primary run.
4. **B.Gower-sample** — one HDBSCAN run on a 20k stratified sample.
5. **Hierarchical sample** — one Ward dendrogram on a 10k stratified sample of CORE_6.

Total compute for the full pre-registered study: approximately 4 hours on this host. All within the preserved-canonical, rule-compliant regime.
