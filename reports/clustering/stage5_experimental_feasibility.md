# Stage 5A — Experimental Feasibility

**Date (local):** 2026-11-09.
**Scope:** feasibility of three missing-data handling strategies on the Stage 2.2 / Clustering Matrix v1 artefacts. **No clustering executed.**
**Supporting CSV:** `reports/clustering/stage5_feasibility_counts.csv`.

## 1. Base artefacts and their shapes

- Canonical master (unchanged): 712,651 × 200 — SHA `6730bb63...`
- Clustering Matrix v1: 712,651 × 87 (11 continuous RobustScaler-scaled + 76 binary/one-hot)
- Entity Key v1: 712,651 rows, row-aligned to the matrix
- Four specialist matrices at `data/processed/feature_selection/` (HWE comp, detailed ICT, loans, non-market)

## 2. Strategy comparison matrix

| Strategy | Scenario | Feature count | Eligible rows | Excluded | % L2 | Selection bias risk |
|---|---|---:|---:|---:|---:|---|
| **A** | **CORE_6 continuous** (opex, receipts, GVA, employment, fixed_owned, tenure_sqrt) | 6 | **667,520** | 45,131 | **93.67%** | **Low** — excludes only establishments with NaN in any core; those are a small, scattered minority |
| A | CORE_6 + 3 operational (count_other, months, hours) | 9 | 657,975 | 54,676 | 92.33% | Low |
| A | CORE_6 + conditional pair (hired MV + net additions) | 8 | **44,515** | 668,136 | **6.25%** | **High** — selects the hired-asset reporting subpopulation (commercial / larger establishments) |
| A | ALL 11 continuous | 11 | 43,809 | 668,842 | 6.15% | Highest — intersect of all conditional reporters |
| A | CORE_6 + 50 core categoricals (ownership + 9 nominals + NIC section) | 56 | 667,520 | 45,131 | 93.67% | Same as CORE_6 — one-hots do not reduce coverage (NaN → all-zero) |
| **B** | Mixed-data NaN-aware distance (Gower / HDBSCAN custom metric) | 87 | **712,651** | 0 | **100%** | None (no row drop); but raises computational cost (see §4) |
| C | HWE / compensation cohort | CORE_6 + 4 comp cols | 196,650 | 515,901 | 27.59% | Deliberate — targets wage-paying establishments |
| C | Detailed ICT cohort (≥1 of 22 indicators) | CORE_6 + 22 ICT | 321,855 | 390,796 | 45.16% | Deliberate — digitally-engaged subset |
| C | Loans cohort | CORE_6 + 4 loan cols | 74,238 | 638,413 | 10.42% | Deliberate — borrower subset |
| C | Non-market cohort | CORE_6 + 4 NVA cols | 4,474 | 708,177 | 0.63% | Deliberate — non-market subset |

## 3. Interpretation

### 3.1 Why complete-case on CORE_6 is defensible

The 45,131 excluded establishments break down to:

- ~18,415 with no L5 opex record
- ~13,462 with no L11 fixed-assets owned-market-value record
- ~4,474 non-market (GVA NaN)
- ~2,168 with invalid `b2i215` year of initial operation
- Overlap within those sets

These exclusions are **not** a targeted demographic but a long-tail of small/incomplete returns scattered across all establishment types. Selection bias on a 6.3% exclusion is low for first-pass clustering.

### 3.2 Why the conditional pair collapses coverage

`fixed_assets_hired_market_value_rs` and `fixed_assets_net_additions_owned_rs` have 76% and 80% NaN respectively. Their intersection with CORE_6 drops eligibility to 6.2% — a highly biased sample of large asset-holding establishments. **Not recommended as a general-matrix input.** These two are best handled either as (a) a separate specialist cohort or (b) a Strategy-B NaN-tolerant metric.

### 3.3 Specialist cohorts (Strategy C)

Each specialist cohort is a defined sub-population with structurally distinct economics (payroll, digitalization, debt, non-market). They should be clustered **separately** rather than merged into the general matrix. Strategy C delivers four supplementary clustering runs.

## 4. Computational cost analysis

### 4.1 Distance matrix memory (pairwise)

A dense pairwise distance matrix is `n(n-1)/2 × 4 bytes` (float32) or `× 8 bytes` (float64):

| n | float32 size | float64 size |
|---:|---:|---:|
| 712,651 | **1,016 GB** | **2,032 GB** |
| 321,855 | 207 GB | 414 GB |
| 196,650 | 77 GB | 154 GB |
| 74,241 | 11 GB | 22 GB |
| 50,000 | 5 GB | 10 GB |
| 10,000 | 199 MB | 398 MB |
| 4,474 | 40 MB | 80 MB |

**Pairwise distance over the full 712,651 population is infeasible** on this host (~16 GB RAM, ~3 GB free).

### 4.2 Algorithm cost (approximate, n = 712,651)

Not all clustering methods need the full distance matrix:

| Algorithm | Needs full pairwise? | Complexity | Feasible on 712k? |
|---|---|---|---|
| K-Means (sklearn) | No (centroid updates) | O(n · k · d · i) | **Yes** — on a dense matrix with no NaN |
| MiniBatch K-Means | No | O(n · d) per batch | **Yes** — scales well |
| K-Prototypes (categorical+numeric) | No | O(n · k · d · i) | Yes — but per-iteration cost is higher; expect several hours on 712k × 87 |
| HDBSCAN with Euclidean / Ball-tree | Space-partitioned | O(n log n) | Yes — but requires dense numerical input |
| HDBSCAN with Gower / custom metric | Yes-ish (mutual-reach graph) | O(n²) in worst case | **No — not on 712k.** OK on ≤ 50k sample |
| Agglomerative hierarchical | Yes (full linkage matrix) | O(n²) memory + O(n³) time | **No — not on 712k.** Sample ≤ 10k |
| Gower-distance K-Medoids (e.g. kmodes) | Yes | O(n² · d) per iteration | **No on 712k; OK on ~20k sample** |

### 4.3 Where each strategy lands

- **Strategy A → K-Means / MiniBatch K-Means** on the 667,520-row CORE_6 complete-case cohort. Algorithmically light, well-defined distance, no NaN. Seeded with `k-means++` + seed=20261109.
- **Strategy B → MiniBatch K-Means on imputation-free binary-coded mixed features, OR K-Prototypes on full 712,651**. A full-population Gower run is infeasible on this host.
- **Strategy C → MiniBatch K-Means or HDBSCAN per cohort**, each ≤ 321,855 rows.

### 4.4 Sample-based hierarchical baselines

For dendrogram-based structural insight only, agglomerative clustering on **stratified random samples of 10,000-30,000** establishments is feasible. Stratification by `ownership_form` or `nic_section` would preserve rare categories while keeping distance matrices under 1 GB.

## 5. Recommended initial experimental design

Primary (first pass):

1. **A.MiniBatch** — MiniBatch K-Means on CORE_6 continuous (n = 667,520). k ∈ {4, 6, 8, 10, 12}; 10 restarts; seed = 20261109; init = `k-means++`. ~5-10 minutes end-to-end.

2. **A.MiniBatch+** — same cohort but CORE_6 + core categorical one-hots (n = 667,520, d = 56). Evaluate with and without family-normalised weights (Stage 5B).

3. **C.Specialist** — MiniBatch K-Means on each cohort:
   - HWE compensation (n = 196,650) with CORE_6 + 4 comp features
   - ICT (n = 321,855) with CORE_6 + 22 ICT one-hots
   - Loans (n = 74,241) with CORE_6 + 4 loan features
   - Non-market (n = 4,474) with CORE_6 + 4 NVA features

Secondary (richer structural insight on samples):

4. **B.Gower-sample** — Gower-distance HDBSCAN on a 20,000-row stratified sample of the full 87-col matrix. Stratification by `nic_section_letter`. Serves as a sanity check on the 1-hot-dominated distance.

5. **Hierarchical dendrogram** on 10,000-row stratified sample of CORE_6 continuous. Linkage: Ward (Euclidean) and Average (Gower). Provides a reference partition structure.

## 6. Decision criteria to compare runs

Pre-register metrics (compute per run, no chasing):

- Silhouette score on a stratified subsample (sample size ≤ 50,000).
- Davies-Bouldin index.
- Calinski-Harabasz index.
- Per-cluster stability over 10 seeds (Jaccard overlap between pairs of seed runs).
- Weighted cluster-size distribution using `mlt`.
- Interpretability by domain correspondence (median monetary values + modal NIC section per cluster).

## 7. What is deliberately NOT in this feasibility

- No pairwise distance matrix over 712k rows.
- No K-selection via gap statistic over the full population (too costly).
- No clustering algorithm has been executed.
- No cluster labels have been persisted.

## 8. Guardrails

- Clustering Matrix v1 and Enterprise Profiles v1 **unchanged** during feasibility computation.
- Canonical Stage 2.2 master SHA verified unchanged (`6730bb63...`).
- Raw CSVs SHA-verified against baseline.
- All 124 tests still pass.
- Operations stayed on D:.

Stage 5A feasibility recommendation: proceed with **Strategy A — complete-case on CORE_6** as the primary experiment (667,520 rows), augmented by **Strategy C — specialist cohort** runs. Strategy B (full-population Gower) is retained only as a 20k-sample sanity check.
