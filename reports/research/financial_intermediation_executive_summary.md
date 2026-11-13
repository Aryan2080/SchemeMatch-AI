# Financial Intermediation Establishment Segmentation — Executive Summary

**Date:** 2026-11-10.
**Full chapter:** `reports/research/financial_intermediation_segmentation_methodology_and_results_v1.md`.
**Evidence register:** `reports/research/financial_intermediation_evidence_register.csv` (77 entries).
**Figures:** `reports/research/figures/financial_intermediation/` (10 figures).

---

## Context

The Financial Intermediation (FI) population in ASUSE 2025 is a heterogeneous 25,897-establishment cohort combining 23,137 Self-Help Groups (SHGs) with 2,760 non-SHG NIC-K entities (chit funds, unincorporated moneylenders, auxiliary financial-service operators). Within the dataset, every SHG is also in NIC-K — the two classifications overlap rather than partitioning the FI population.

This study used unsupervised clustering to recover business profiles that respect this heterogeneity, with two complementary approaches.

---

## Primary approach — FI Option B (MiniBatch K-Means)

- **Matrix:** 25,849 complete-case establishments × 5 encoded columns (receipts, tenure, banking one-hot). 48 tenure-missing establishments preserved in metadata with no cluster label.
- **Algorithm:** project-specific numpy MiniBatch K-Means (not a scikit-learn reimplementation — 5 documented differences).
- **Design:** 6 k ∈ {2,3,4,5,6,8} × 5 seeds = 30 runs.

### Result: k = 3 is the leading candidate

Three economically interpretable business profiles:

| Cluster | n | % of matrix | % SHG | Receipts median | Tenure median | Banking | Business profile |
|---|---:|---:|---:|---:|---:|---|---|
| Mature SHG | 7,652 | 29.6% | 97.6% | ₹4,650 | **15 yr** | 97% owner's account | Established credit-cooperative SHGs |
| Nascent SHG | 14,984 | 58.0% | 99.5% | ₹1,473 | 6 yr | 96% owner's account | Younger SHGs with lower credit activity |
| NIC-K-only asset-based | 3,213 | 12.4% | 22.1% | ₹20,000 | 7 yr | **76% institutional account** | Chit funds, moneylenders, auxiliary FI |

**Stability:** moderate — mean pairwise ARI across 5 seeds = 0.5645 at k = 3 (the highest among evaluated k). Within-SHG silhouette 0.31; within-NIC-K-only silhouette 0.23.

### Why k = 3 was selected over k = 2

k = 2 has a marginally higher silhouette (0.335 vs 0.322) but **far worse stability** (worst-case pairwise ARI 0.100 — some seed pairs find materially different 2-cluster splits). k = 3's silhouette is nearly identical with a much smaller seed-to-seed variance (std 0.008 vs 0.030), and it recovers an interpretable three-profile structure that k = 2 cannot.

---

## Complementary approach — FI Option C (Gower + HDBSCAN)

- **Feature set:** 9 active features (10 proposed; `b2i220` excluded after zero-variance audit — 0% exporters in FI).
- **Distance:** Gower with W2 family weighting (total weight 5.7321 = √3 + 1 + 1 + 2); per-pair renormalisation with `|F_ij| ≥ 4` AND weighted-overlap share ≥ 0.50 eligibility policy.
- **Normalisation:** Policy A — standard observed-range for the concentrated `loans_source_count` feature (Policy B `× 0.5` fallback preserved for historical PAM reproducibility).
- **19,418-row distance matrix built** on the 20k sample's connected component; 582 isolated establishments preserved separately with `INSUFFICIENT_FINITE_NEIGHBOURS` status.
- **20k-scale HDBSCAN fit was blocked** by the host's memory budget (peak ~8.4 GB vs 3.2 GB available). Reduced to an authorised 8,000-row stratified sensitivity experiment.

### 8,000-row HDBSCAN result

All 12 preregistered configurations converge to **k = 2 clusters**. The 12 configurations collapse to just 2 distinct partitions (one per `min_samples` value); `min_cluster_size` and `cluster_selection_method` have zero effect.

| Group | n (ms=10) | % SHG | Business profile |
|---|---:|---:|---|
| Cluster 0 "SHG core" | 6,885 | 98.3% | Merges Option B's Mature + Nascent SHGs |
| Cluster 1 "NIC-K-only asset-based" | 975 | 33.4% | Matches Option B's NIC-K-only cluster |
| Noise (-1) | 140 | 19.3% | Density-sparse residual with distinctive high-value profile |

- Cramér's V (noise as own cluster) = 0.742 — strong SHG-cluster association.
- Balanced accuracy (noise excluded): 0.902 (baseline = 0.500).
- Confusion matrix (exclude-noise policy, mcs100_ms10_eom): TP=6,771, FP=114, TN=649, FN=326 on 7,860 evaluated.
- NIC-K-only noise rate (12.9%) is 34× the SHG noise rate (0.38%).

### What HDBSCAN found

HDBSCAN's partition is a **strict coarsening** of Option B's three-cluster structure. The NIC-K-only distinction is robust under both methods; the within-SHG tenure split (Option B's Mature vs Nascent) is NOT recovered by HDBSCAN. The 140 noise observations are density-sparse outliers, **not a third business cluster** — they should be flagged for separate review, not promoted to a segment.

ARI vs Option B k=3 on 7,996 shared rows = 0.240-0.249. Low because of the 2-vs-3 cluster-count mismatch, not because the two methods disagree about the data.

---

## Final recommendation

1. **Option B k = 3 remains the leading FI segmentation.**
2. **Option C HDBSCAN is complementary sensitivity evidence**, not a replacement:
   - It confirms the NIC-K-only distinction is robust to a richer feature representation.
   - It does not reveal within-SHG substructure beyond Option B.
   - Its 140-row "noise with distinctive high-value profile" finding is worth separate study but not a business cluster.
3. **Scheme-matching applications**: cluster membership is descriptive, not statutory. Any downstream scheme eligibility decision must be independently evaluated against scheme-specific rules.

---

## Robust findings across experiments

| Finding | Supporting evidence |
|---|---|
| NIC-K-only establishments form a distinct cluster under BOTH Option B and Option C | Both approaches, SHG as validation variable |
| SHGs split by tenure under Option B (Mature 15 yr vs Nascent 6 yr) | Option B k=3 cluster_profiles |
| NIC-K-only subcohort is more heterogeneous than SHG (12.9% HDBSCAN noise rate vs 0.38%) | hdbscan_8000_subcohort.csv |
| 48 tenure-missing establishments and 582 isolated-vertex establishments are preserved, not labelled | Keys CSV + ledger coverage_status |
| The four conceptual feature families (scale, maturity, structural, credit) contribute meaningfully | W2 weight decomposition + feature contribution audit |

---

## Prerequisites before operational scheme-matching

1. Population-level or stratified-representative sampling frame (the 8k Option C is not population-representative).
2. Design-based variance inference using `mlt` with a complex-survey estimator.
3. Scheme-rule-driven validation against each specific scheme's legal eligibility criteria.
4. Fairness auditing against held-out sensitive attributes (gender, social group, religion).
5. Temporal validation on a future ASUSE instance.

---

## Reproducibility

- Python 3.11.9 in isolated `.venv` on D:.
- All seeds, package versions, SHA-256 fingerprints, and notebook paths in `financial_intermediation_segmentation_methodology_and_results_v1.md` Appendix A.
- 502/502 regression tests pass as of 2026-11-10.
- All five canonical artefact SHAs unchanged throughout the research consolidation.
