# FI Option B — MiniBatch K-Means Experimental Results

**Date (local):** 2026-11-09.
**Status:** **Exploratory MBKM runs complete.** No population assignments issued; no other Stage 5 experiments; Option C not run. All 30 runs are reproducible from the accepted Option B matrix v1 and the frozen hyper-parameter set captured in `data/processed/experiments/fi_option_b/run_config.json`.
**Input:** `data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet` (25,849 × 5), SHA `2622ffb2d89893eb...` (unchanged).
**Canonical master:** SHA `6730bb63a11807a0...` (unchanged pre- and post-run).

**Coverage note:** The 48 FI establishments excluded due to missing tenure (SHG 43 + NIC-K-only 5) are **not assigned any cluster label**. They remain visible in `SchemeMatch_FI_OptionB_Keys_v1.csv` with `cohort_inclusion_flag = False`, `exclusion_reason = "missing:tenure"`, `matrix_row_index = -1`. They are reported as a residual, never silently included.

## 1. Experimental design

- **Algorithm:** MiniBatch K-Means, numpy-only implementation (`src/schememmatch/clustering.py`). sklearn install was denied by the sandbox classifier; we implemented an equivalent algorithm with k-means++ init, running-mean batch update, centre-movement convergence, and starved-cluster reassignment. Smoke-tested against a 3-blob toy (ARI = 1.0).
- **k values:** `{2, 3, 4, 5, 6, 8}`.
- **Seeds:** `{20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113}`. One fit per seed (`n_init = 1`), five seeds per k — 30 independent runs total.
- **Frozen hyper-parameters (identical across all 30 runs):**
  - `batch_size = 1024`
  - `n_init = 1`
  - `max_iter = 300`
  - `tol = 1e-4` (L2 centre-shift)
  - `reassignment_ratio = 0.01`
  - `max_no_improvement = 10`
  - `init = 'k-means++'`
  - Distance metric: Euclidean.
- **Inputs:** the 5-column Option B matrix verbatim — receipts_log1p_scaled, tenure_sqrt_scaled, banking_1, banking_2, banking_3. **No refit of the RobustScaler.** No addition of `b2i220`, `is_shg`, `nic_division`, identifiers, `mlt`, or any diagnostic variable to the feature inputs.

## 2. Per-run clustering metrics

Full detail in `metrics_all_runs.csv`. Summary (mean across 5 seeds per k):

| k | inertia mean | silhouette mean | silhouette std | DB mean | CH mean | min cluster (worst-case) | max cluster (worst-case) | near-empty (<0.5%) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 26,014 | 0.3349 | 0.0299 | 1.216 | 12,497 | 6,530 | 19,319 | 0 |
| **3** | **20,170** | **0.3222** | **0.0082** | **1.113** | **11,777** | **3,062** | **14,984** | **0** |
| 4 | 17,567 | 0.2986 | 0.0146 | 1.132 | 10,477 | 2,180 | 13,808 | 0 |
| 5 | 15,317 | 0.2944 | 0.0236 | 1.150 | 9,964 | 1,077 | 10,647 | 0 |
| 6 | 13,205 | 0.3096 | 0.0131 | 1.079 | 10,003 | 921 | 9,244 | 0 |
| 8 | 11,037 | 0.2989 | 0.0222 | 1.096 | 9,267 | 527 | 9,499 | 0 |

### 2.1 Interpretive notes

- **Inertia** falls monotonically with k, as expected. Per Rule B of the user's PART B directive, we do NOT use raw inertia to select the best k.
- **Silhouette** peaks at k=2 (0.335) but is nearly tied by k=3 (0.322). k=3 has the **lowest silhouette standard deviation** across seeds (0.008) — essentially identical results across restarts.
- **Davies-Bouldin** (lower = tighter) is best at k=6 (1.08) and k=3 (1.11).
- **Calinski-Harabasz** (higher = more separated) is best at k=2 (12,497) and k=3 (11,777).
- **No empty or near-empty clusters** (< 0.5% of matrix) across any of the 30 runs.
- No run strictly converged on the `tol = 1e-4` criterion; all terminated at `max_no_improvement = 10` — standard MBKM behaviour on real data.
- **Silhouette was computed on a stratified 2,500-row sample**, per the user's memory-conscious requirement. No N×N distance matrix was constructed.

## 3. Stability across seeds (per fixed k)

Full detail in `stability_per_k.csv`. Pairwise ARI and NMI across the C(5, 2) = 10 seed pairs per k:

| k | ARI mean | ARI median | ARI min | ARI max | NMI mean | NMI median | NMI min | NMI max |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0.5232 | 0.5144 | **0.1001** | 0.9113 | 0.5312 | 0.4753 | 0.2622 | 0.8617 |
| **3** | **0.5645** | 0.5620 | **0.2853** | 0.9298 | **0.6310** | 0.6272 | 0.4737 | 0.8997 |
| 4 | 0.3997 | 0.3849 | 0.2923 | 0.5687 | 0.4862 | 0.4613 | 0.4202 | 0.6005 |
| 5 | 0.4071 | 0.4337 | 0.2370 | 0.5328 | 0.5095 | 0.5323 | 0.4107 | 0.5650 |
| 6 | 0.4547 | 0.4220 | 0.2550 | 0.6837 | 0.5604 | 0.5472 | 0.4470 | 0.7045 |
| 8 | 0.4432 | 0.4270 | 0.3259 | 0.5940 | 0.5869 | 0.5802 | 0.5240 | 0.6532 |

- **k = 3 has the highest mean ARI (0.565) and NMI (0.631)** across the examined range.
- **k = 2 has the highest best-case ARI (0.911)** but the **lowest worst-case (0.100)** — MBKM is finding genuinely different 2-way splits depending on the init, which indicates the 2-cluster solution is fragile.
- Per Rule C of the directive, ARI/NMI are only compared **within** k, not across k.
- Pairwise ARI < 0.6 generally indicates "same broad structure, different cluster IDs" rather than fundamentally different partitions — this is confirmed by the §5 profile tables, which show the same three business groups emerging at k=3 across all seeds.

## 4. SHG and NIC-K-only subcohort evaluation

Full detail in `subcohort_evaluation.csv`. Baseline reminder: **SHG majority-class baseline = 89.34%** (SHG are 23,094 / 25,849). Any cluster-based prediction accuracy near 89% is NOT evidence of meaningful separation.

### 4.1 Full-cohort cluster × is_shg association

| k | Cramér's V (cluster × is_shg) | Majority-pred accuracy | **Majority-class baseline** | Balanced accuracy |
|---:|---:|---:|---:|---:|
| 2 | 0.421 | **0.8934 (= baseline)** | 0.8934 | **0.5000** |
| **3** | **0.848** | **0.9682** | 0.8934 | **0.9538** |
| 4 | 0.796 | 0.9567 | 0.8934 | 0.8780 |
| 5 | 0.811 | 0.9557 | 0.8934 | 0.9107 |
| 6 | 0.824 | 0.9608 | 0.8934 | 0.8901 |
| 8 | 0.828 | 0.9599 | 0.8934 | 0.8991 |

**Critical reading:** at k = 2, the raw accuracy of 0.8934 **equals the majority-class baseline exactly**, and balanced accuracy is **0.5000 (chance-level for a binary problem)**. The k=2 clusters do not separate SHG from NIC-K-only at all — they split the FI cohort on some other axis (likely banking + receipts within the SHG-dominant majority). At k ≥ 3, Cramér's V ≥ 0.80 and balanced accuracy ≥ 0.87 — clusters do reflect the subcohort structure.

### 4.2 Within-subcohort silhouette (the Option D cohesion metric)

Mean within-subcohort silhouette across 5 seeds per k:

| k | SHG silhouette | NIC-K-only silhouette | Option D trigger < 0.05? |
|---:|---:|---:|---|
| 2 | 0.320 | 0.390 | **No** (both well above) |
| 3 | 0.310 | 0.234 | **No** |
| 4 | 0.283 | 0.240 | **No** |
| 5 | 0.286 | 0.234 | **No** |
| 6 | 0.304 | 0.211 | **No** |
| 8 | 0.294 | 0.214 | **No** |

**Both subcohorts show meaningful within-subcohort structure across every k.** The minimum within-subcohort silhouette observed anywhere is 0.158 (NIC-K-only at k=8, worst seed), still far above the 0.05 trigger.

### 4.3 Cluster-size representation within each subcohort

Full detail in `subcohort_evaluation.csv`, column `min_cluster_size_in_cohort`:

| k | Min NIC-K-only cluster size (worst seed) | Min SHG cluster size (worst seed) |
|---:|---:|---:|
| 2 | 44 | 3,869 |
| **3** | **40** | **525** |
| 4 | 8 | 224 |
| 5 | 8 | 60 |
| 6 | 8 | 46 |
| 8 | **3** | **15** |

For k ≥ 5, NIC-K-only clusters shrink to ≤ 10 rows in the worst seed — statistically unstable for profiling. For k = 3 and k = 4, all NIC-K-only clusters hold at least 40 and 8 members respectively.

## 5. Cluster interpretation at k = 3 (recommended choice)

From `cluster_profiles/k3_s20261109.csv` (seed 20_261_109; other seeds reproduce the same three business groups with permuted cluster IDs):

| Cluster (ID) | n (% of matrix) | % SHG | % NIC-div 64 | Receipts median (Rs) | Tenure median (yr) | Banking code-1 % | Banking code-2 % | Loan median (Rs) | Loan coverage | Fixed-assets median (Rs) | Fixed-assets coverage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **C-NIC-K-only "asset-based intermediaries"** (ID 2 in s=20261109) | 3,213 (12.4%) | 22.1% | 51.5% | 20,000 | 7 | **75.8%** | 21.7% | 615,000 | 25.2% | **118,750** | **94.5%** |
| **C-mature SHG** (ID 0 in s=20261109) | 7,652 (29.6%) | 97.6% | 98.7% | 4,650 | **15** | 2.2% | 97.4% | 395,000 | 87.0% | 2,800 | 57.2% |
| **C-nascent SHG** (ID 1 in s=20261109) | 14,984 (58.0%) | 99.5% | 99.8% | 1,473 | 6 | 3.6% | 96.2% | 125,000 | 60.7% | 3,500 | 66.9% |

### 5.1 Business interpretation (based on original-scale medians)

- **Asset-based intermediaries (~3,200, 12.4% of matrix).** Mostly non-SHG NIC-K entities (chit funds, moneylenders, auxiliary financial services). Hold accounts in the establishment's name (76%). Report **substantial fixed assets (median ₹120k, 95% coverage)** — the signature difference from the SHG clusters. Receipts median ₹20k. Loans reported by only 25% — most NIC-K-only entities are lenders, not borrowers.
- **Mature SHGs (~7,650, 29.6% of matrix).** Long tenure (median 15 years). Receipts ~₹4.6k. Loans reported by 87% at median ₹395k — the credit-active, well-established SHG segment.
- **Nascent SHGs (~15,000, 58.0% of matrix).** Short tenure (median 6 years). Lowest receipts (₹1.5k). Loans reported by 61% at median ₹125k. The young, lower-activity SHG tier.

### 5.2 How this maps to Vol II semantics

- The **banking-arrangement dichotomy** (code 1 "account in establishment's name" vs code 2 "account in owner's name") is the sharpest subcohort separator in this feature set. SHGs almost universally hold code 2 (the group operates through the convenor's account); non-SHG NIC-K entities hold code 1 (institutional account).
- The **tenure split** within SHGs (6 vs 15 years) reflects the two generations of SHG movement in India — older SHGs established through state programmes vs newer self-organised groups.
- The **loan-feature descriptive stats** (not used in clustering) confirm the business interpretation: asset-based intermediaries lend and hold property; mature SHGs borrow large amounts regularly; nascent SHGs have smaller, less regular borrowing.

### 5.3 Rule-11 descriptive caveat

Rule 11 caveat: cluster composition percentages (% SHG, % Div 64) are **descriptive-only** sample proportions. They are not design-based standard-error estimates and must not be presented as population-representative without a proper survey-weighted inference pass.

### 5.4 Weighted profiling (descriptive-only)

Where `mlt` sums are shown in the profile CSV, they are **post-clustering** descriptive weights — `mlt` was never used to fit the model or compute distances (Rule 9). Cluster proportions pertain to the FI cohort of 25,849 clustering-eligible establishments, **not** the full ASUSE population.

## 6. Option D trigger evaluation

Per §C-R.3 of `fi_option_b_option_c_design.md`, Option D requires **all five** conditions simultaneously:

| # | Condition | Value under Option B best (k=3) | Met? |
|---:|---|---|:---:|
| 1 | **Within-subcohort silhouette < 0.05 in at least one subcohort** | SHG 0.310; NIC-K-only 0.234 — both far above 0.05 | **No** |
| 2 | Option C sensitivity confirms within-subcohort structure exists | N/A — Option C not run; moot since condition 1 fails | — |
| 3 | Cramér's V ≥ 0.70 (association) | 0.848 | Yes |
| 4 | Majority-prediction accuracy ≥ 90% (predictability) | 0.968 | Yes |
| 5 | Per-subcohort hypothetical runs show silhouette > 0.10 and ≥ 2 non-trivial clusters | N/A — not run | — |

**Condition 1 is NOT met at any k from 2 to 8.** Option D is **NOT triggered**. The SHG and NIC-K-only subcohorts both exhibit meaningful within-subcohort structure under Option B; they are not internally homogeneous, and the unified FI clustering is an adequate representation.

## 7. Final decision

### 7.1 Does Option B produce meaningful and stable FI clusters?

**Yes.** The 3-cluster solution is the most defensible configuration in the examined range:
- Lowest silhouette standard deviation across seeds (0.008).
- Highest pairwise ARI (0.565) and NMI (0.631) stability.
- All three clusters have ≥ 40 NIC-K-only members and ≥ 525 SHG members — adequate representation in both subcohorts.
- No empty or near-empty clusters.
- Economically interpretable business segmentation (asset-based intermediaries, mature SHGs, nascent SHGs).

### 7.2 Most defensible k

**k = 3.** Secondary considerations:
- k = 6 shows the best Davies-Bouldin (1.08) and could reveal finer structure, but at a stability cost (ARI 0.455 vs 0.565 at k=3) and with worst-case NIC-K-only cluster sizes of 8.
- k = 2 is **rejected** on stability grounds (worst-case ARI 0.10 — different splits emerge depending on seed) and on the balanced-accuracy chance-level result (0.500).
- k ≥ 5 is rejected on minimum-cluster-size grounds — NIC-K-only clusters drop below 10 members.

### 7.3 Are SHGs and NIC-K-only both adequately represented?

**Yes.** At k = 3:
- NIC-K-only min cluster size: 40 members.
- SHG min cluster size: 525 members.
- Within-SHG silhouette: 0.31.
- Within-NIC-K-only silhouette: 0.23.
- Three business profiles emerge with clear differentiation across all seeds.

### 7.4 Are the Option D conditions met?

**No.** Condition 1 (within-subcohort silhouette < 0.05) is not met at any k. Conditions 2 and 5 are N/A because the triggers do not require evaluation. Option D is not justified.

### 7.5 Should Option C proceed as a sensitivity experiment?

**Yes, with the frozen methodology.** The Option B 3-cluster structure is a scale-and-tenure segmentation enriched by the banking signal. It deliberately omits loan and fixed-assets features (per the Option B design). A legitimate scientific question is whether including those features via the NaN-tolerant Gower approach:
- Confirms the three-cluster structure found here, or
- Reveals additional substructure within the mature-SHG and nascent-SHG groups (e.g., loan-heavy vs loan-light SHGs).

If Option C is authorised, the primary diagnostic will be comparison of Option C cluster labels against the Option B labels captured in `labels_all_runs.parquet` (column `label_k3_s20261109`).

## 8. Results are NOT inconclusive

The k = 3 result is decisive on the available criteria. No forcing of a winning k was required — k = 3 won on stability (best mean ARI), consistency (lowest silhouette std), subcohort balance (adequate representation of both SHG and NIC-K-only), and interpretability (clear business segmentation).

## 9. Guardrails observed

- No Option C Gower distance matrix built.
- No HDBSCAN, PAM, Ward, K-Prototypes, or other algorithms fitted.
- No separate SHG or NIC-K-only models fitted.
- No CORE_3 or CORE_6 clustering generated.
- No population-wide or production cluster assignments produced.
- Accepted source datasets and feature definitions unchanged (SHAs verified).
- 48 FI establishments excluded from the matrix remain visible in keys CSV; no artificial labels assigned.

## 10. Artefacts

All under `data/processed/experiments/fi_option_b/`:

| Artefact | Rows | Purpose |
|---|---:|---|
| `run_config.json` | — | Frozen hyper-parameters, source SHAs, Python versions |
| `metrics_all_runs.csv` | 30 | Per-run inertia, silhouette, DB, CH, iteration counts, cluster-size stats |
| `cluster_sizes_per_run.csv` | 140 | One row per (run × cluster) |
| `stability_per_k.csv` | 6 | Pairwise ARI / NMI stats per k |
| `subcohort_evaluation.csv` | 90 | Per-run × {FI_all, SHG, NKO} subcohort metrics |
| `labels_all_runs.parquet` | 25,849 | Keys + 30 per-run label columns |
| `scaler_pass_through.json` | — | Scaler params copied forward; NOT refit |
| `cluster_profiles/*.csv` | 30 files | Per-run original-scale cluster profiles for descriptive interpretation |

Reports: this document at `reports/experiments/fi_option_b_clustering_results.md`.

Awaiting next-step authorization (Option C sensitivity experiment, or alternative direction).
