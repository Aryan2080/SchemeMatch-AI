# Stage 5B — Feature-Family Weighting Design

**Date (local):** 2026-11-09.
**Scope:** compare unweighted, family-normalised, and mixed-data distance approaches for Stage 5 clustering experiments. **No weighting executed; design only.**

## 1. The problem

The Clustering Matrix v1 has 87 columns partitioned into highly uneven feature families:

| Family | n_cols | Column type | Rough L2 contribution to Euclidean distance (unweighted) |
|---|---:|---|---|
| Continuous (RobustScaler-scaled, median ≈ 0, IQR ≈ 1) | 11 | numeric | each column ~O(1) variance; family total ~11 |
| Structural ownership one-hot | 7 | binary 0/1 | each column mean < 1; family total ~2-3 |
| `is_exporter` | 1 | binary 0/1 | tiny (197 True, so variance ≈ 0.0003) |
| Core categorical one-hots | 21 | binary 0/1 | family total ~5-10 (depending on base rates) |
| Conditional categorical one-hots | 26 | binary 0/1 (sparse) | family total ~1-5 (very sparse, mostly 0) |
| NIC section one-hot | 21 | binary 0/1 | family total ~2-4 (most establishments activate 1 of 21) |

Under Euclidean distance between two establishments, the continuous family dominates by ~2-3x over the entire one-hot block combined, because RobustScaler-scaled features have unit IQR while a one-hot column has variance ≈ p(1-p) with p often < 0.2 (so variance < 0.16).

**However**, when two establishments differ on a different NIC section, that single bit flip contributes exactly `2` to squared Euclidean distance (one is `1` in section A, the other is `1` in section G). With 21 NIC columns, two establishments in different sections contribute `2 · (1² + 1²) = 4` to squared distance — not negligible against the continuous block.

The net effect depends on the actual data distribution, which we have not measured yet (that would require pairwise computation). **The authorization explicitly asks us NOT to adopt `1/sqrt(k)` family weighting without evaluating its consequences.**

## 2. Three weighting proposals to evaluate

### W1. Unweighted (baseline)

- Every column has weight 1.0.
- Continuous features contribute their RobustScaler-scaled variance; one-hots contribute their base-rate variance.
- **Advantages:** no-choice baseline; interpretable; no fitting.
- **Disadvantages:** may under- or over-weight sector depending on data.

### W2. Family-normalised L2 contribution

Weight each column by `1 / sqrt(k_family)` where `k_family` is the number of columns in the family. Then each family contributes ~1 unit of L2 variance.

| Family | k | per-column weight | family L2 total post-weighting |
|---|---:|---:|---:|
| Continuous | 11 | 1 / √11 ≈ 0.302 | 1.0 |
| Ownership | 7 | 1 / √7 ≈ 0.378 | 1.0 |
| is_exporter | 1 | 1.0 | 1.0 |
| Core categorical | 21 | 1 / √21 ≈ 0.218 | 1.0 |
| Conditional categorical | 26 | 1 / √26 ≈ 0.196 | 1.0 |
| NIC section | 21 | 1 / √21 ≈ 0.218 | 1.0 |

- **Advantages:** equal variance budget per family; stops the categorical block from accidentally dominating purely by column count.
- **Disadvantages:** one-hot variance is ALREADY base-rate-dependent (p(1-p) ≤ 0.25); dividing by √k penalises the categorical block TWICE (once by base-rate sparsity, once by family count). Could leave the continuous family over-weighted if raw continuous variances are > 1.

### W3. Gower distance (mixed-data metric)

- Numerical features: normalise to [0, 1] range then compute Manhattan distance.
- Categorical features: 0 if match, 1 if mismatch, averaged over all categoricals.
- Grand distance = weighted mean of numerical + categorical contributions.

Gower handles the type mixture natively and does NOT need the engineered weighting. But its pairwise distance is O(n² · d) — infeasible on 712k. Usable only on samples ≤ 20k (see `stage5_experimental_feasibility.md` §4).

## 3. Evaluation protocol for Stage 5

Pre-registered comparison: run each weighting on the **same** CORE_6 + core categorical complete-case cohort (n = 667,520, d = 62) with MiniBatch K-Means, k = 6, seed = 20261109. Compute:

| Metric | Why |
|---|---|
| Silhouette (sample 20k) | Cluster-separation quality |
| Within-cluster sum-of-squares per family | Which family a cluster is really being separated on |
| Modal NIC section per cluster | Interpretability: does sector dominate? |
| Monetary IQR range per cluster | Interpretability: is size a cluster driver? |
| Jaccard overlap between pair of runs with different seeds | Stability |

Compare W1 vs W2 on the same partition; choose the weighting that produces clusters that are **both** stable across seeds AND domain-interpretable.

## 4. Proposed default and fallback

- **Default for the first-pass clustering:** W1 unweighted. The matrix columns are already carefully constructed (scaled continuous; sparse one-hots). Let the data show whether any family dominates before applying a global correction.
- **Fallback #1:** if W1 clusters are driven almost entirely by sector (modal NIC section captures > 80% of cluster variance), re-run with W2.
- **Fallback #2:** if W2 clusters are driven almost entirely by size (monetary IQR captures > 80% of cluster variance), re-run with a column-level RMSE normalisation that equalises per-column standard deviations across all 87 columns, then down-weight categoricals by their base-rate factor.
- **Sanity check at 20k sample:** Gower + HDBSCAN. Cluster structure should be qualitatively similar to the W1 Euclidean K-Means partition on CORE_6 + core categoricals.

## 5. What is NOT in this document

- No weight has been fitted.
- No distance metric has been computed.
- No K-Means or HDBSCAN run has been launched.
- No cluster labels exist.

## 6. Guardrails

- Weighting is applied **in distance computation at clustering time**, not by rewriting matrix column values on disk.
- Experiments must persist their fitted parameters (seed, k, weights, scaler params) for reproducibility.
- Rule 11 (don't assume `mlt` scaling is survey-design-correct) is honoured: `mlt` is NOT an input weight to clustering distance.

Awaiting authorization to execute Stage 5 clustering before any of these weighting protocols runs.
