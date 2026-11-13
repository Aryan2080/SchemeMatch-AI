# Hybrid Segmentation Architecture — Feasibility

**Date (local):** 2026-11-09.
**Status:** Design-only. No model fitted. No matrix generated.

## 1. Proposed architecture

Three-tier clustering:

| Tier | Scope | Features | Expected cohort |
|---|---|---|---|
| **T1. Broad primary** | All market + non-market establishments with the minimum feature set | `CORE_3` (receipts, employment, tenure) | 689,744 rows (96.79% of L2); 96.54% of weighted population |
| **T2. Secondary detail** | Establishments with the fuller feature set | `CORE_6` (adds opex, GVA, fixed-assets owned) | 667,520 rows (93.67%); 92.75% of weighted population |
| **T3. Specialist** | Sub-populations with distinct economic structure | Specialist feature families from the Stage 4 Phase 2 matrices | SHGs (~19k weighted), NIC-K finance (~43k weighted), non-market (4,474), HWE compensation (196,650), ICT detailed (321,855), loans (74,241) |

The two tiers use **distinct feature sets** and produce **distinct cluster memberships**. T3 cohorts overlap with T1/T2; the same establishment can have a T1 cluster, a T2 cluster (if in CORE_6), and one or more T3 cluster labels.

## 2. What can be compared between T1 (CORE_3) and T2 (CORE_6)

- **Within the 667,520 T2-eligible cohort**, each establishment gets BOTH a T1 cluster label AND a T2 cluster label. A **cross-tabulation** (T1 cluster × T2 cluster) measures how adding the three CORE_6-only features refines or re-partitions the broad clusters.
- **Containment check:** if T2 clusters are refinements of T1 clusters (each T2 cluster is nested within one T1 cluster), then adding opex/GVA/fixed-assets reveals sub-structure within broad groups. If T2 clusters cut across T1 clusters, then the extra features re-organise the segmentation.
- **Stability:** compare silhouette / Davies-Bouldin between T1 and T2 to decide whether the extra features help or just reshuffle.

### 2.1 Metrics to pre-register

- Adjusted Rand index (ARI) between T1 and T2 cluster labels on the 667,520 common cohort.
- Normalised mutual information (NMI).
- Per-T2-cluster distribution of T1 labels: are T2 clusters pure in T1 identity?

## 3. Preventing misrepresentation of CORE_6 (T2) as population-wide

T2 is fit on 667,520 (93.67%) of L2. Reporting rules:

- **NEVER** describe T2 cluster distributions as applying to "all enterprises" without qualification.
- **ALWAYS** state the T2 cohort size and composition when reporting T2 results.
- The 45,131 establishments outside T2 — predominantly SHGs, NIC-K financial, and non-market entities — must be either (a) explicitly labelled "outside T2 cohort", (b) assigned via T1, or (c) assigned to a specialist T3 cluster.
- **Per-cluster summaries** must report both unweighted count AND weighted population share, with the caveat on design-based variance.

### 3.1 Report template for T2

| T2 cluster | n (T2 cohort) | % of T2 cohort | % of L2 total | mlt-weighted share | Dominant T1 cluster |
|---|---:|---:|---:|---:|---|

This makes it explicit that T2 covers a fraction of the population.

## 4. Segment profiles for establishments LACKING CORE_6 features

For the 45,131 establishments excluded from T2 but potentially included in T1:

- **Option A (preferred):** report T1 cluster membership for all 689,744 T1-eligible rows; report T2 cluster membership only for the 667,520 T2-eligible rows. For the 22,907 excluded-from-both, assign a distinct label `OUT_OF_CLUSTER_SCOPE` and report descriptively.
- **Option B:** assign the 45,131 T2-excluded establishments to a T2 cluster via **nearest-cluster-on-observed-features** — taking only the CORE_6 features they do have (e.g., receipts + employment + tenure) and computing distance to each T2 centroid using those dimensions only.
- **Option C:** restrict T2 reports to the T2 cohort only; present T3 specialist results alongside.

**Recommendation:** Option A for the initial run (cleanest reporting). Option B as a follow-up sensitivity check.

## 5. Specialist T3 cohorts — do they need independent feature definitions?

**Yes.** Each T3 specialist should use features that are meaningful for that sub-population and appropriately observed on its member rows.

### 5.1 Proposed T3 specialist cohorts and their features

| Specialist | Cohort size | Key features (subset) | Rationale |
|---|---:|---|---|
| **SHGs** | ~19,000 weighted + ~2,000 unweighted | `receipts_component_sum_rs` + `loans_source_count` + `loans_collateral_free_or_subsidized_any` + `b2i211 account_type` + member proxies | SHGs lack conventional employment / fixed-asset signal; finance + member-structure features are more informative |
| **NIC-K financial entities** | ~19,000 unweighted | Loans features + `receipts_component_sum_rs` + `b2i211` | Overlaps with SHG; NIC-K microfinance cooperatives appear here |
| **Non-market establishments** | 4,474 | `net_value_added_non_market_rs`, `emoluments_non_market_rs`, `intermediate_consumption_non_market_rs`, `subtotal_non_market_rs`, ownership_form | Already partially-built as `candidate_matrix_non_market.parquet` in Stage 4 Phase 2 |
| **HWE compensation** | 196,650 | compensation components + CORE_3 | Existing `candidate_matrix_hwe_compensation.parquet` |
| **Detailed ICT** | 321,855 | 22 ICT indicators + CORE_3 | Existing `candidate_matrix_ict_detailed.parquet` |
| **Loans / borrowers** | 74,241 | outstanding loan features + CORE_3 | Existing `candidate_matrix_loans.parquet` |

Each T3 run uses a separate preprocessing pipeline with its own scaling (fit per-cohort) and its own validation.

### 5.2 Why independent feature definitions matter

- **SHGs don't have employees in the conventional sense.** Their "employment headcount" NaN is structural, not a data defect. Using CORE_3 (which requires non-null employment) on SHGs would systematically exclude them, which is exactly the bias problem we are trying to avoid.
- **NIC-K financial entities** have monetary flows (receipts, loans) but lack conventional "output" / "fixed assets" interpretations. Their distances should be computed on the financial variables.
- **Non-market** establishments have NVA instead of GVA. Mixing them into a market-GVA clustering would compare apples and oranges.

### 5.3 The 22,907 CORE_3-excluded remainder

~87% SHGs + ~87% NIC-K. **Can be clustered as the SHG / NIC-K T3 specialist cohorts** — this is NOT a failure mode but a legitimate different-population-different-features treatment.

## 6. Role of `mlt`

**Clustering distance:** `mlt` is **never** used as a feature or weight in distance computation (Rule 9). All three tiers use unweighted Euclidean / Gower / Manhattan on the chosen feature set.

**Post-clustering descriptive profiling:** `mlt` is used in cluster-summary tables:
- `mlt`-weighted mean / median / proportion per cluster, labelled **"descriptive estimates"** (not design-based variance).
- `mlt`-weighted cluster-size distribution to estimate population-level cluster shares.
- Design-based variance estimators (via `statsmodels.stats.weightstats` or similar) **required** for any confidence-interval or hypothesis-test claim (Rule 10-11).

### 6.1 Reporting discipline

Every cluster-profile table must:

1. List the cohort (T1, T2, or specific T3) and its row count.
2. Report unweighted counts AND `mlt`-weighted population shares.
3. State explicitly that `mlt`-weighted figures are descriptive-only, not design-based variance estimators.
4. If a design-based estimator is used, cite the specific library function and the stratum / FSU-cluster variables consumed.

## 7. Feasibility summary

| Component | Feasible on this host? | Compute envelope | Dependencies |
|---|---|---|---|
| T1 MiniBatch K-Means on 689,744 × 3 | **Yes** | ~2-5 min, <500 MB | Build T1 matrix |
| T2 MiniBatch K-Means on 667,520 × 6 | **Yes** | ~3-8 min | Build T2 matrix |
| T2 vs T1 cross-tab + ARI/NMI | **Yes** | seconds | Both label files |
| T3 Non-market agglomerative Ward on 4,474 × 9 | **Yes** | ~5 s | Already have the specialist matrix |
| T3 SHG MiniBatch K-Means on ~20k × ~6 | **Yes** | ~1 min | Need to build the SHG-specific matrix (not yet scoped) |
| T3 HWE MiniBatch on 196,650 × 10 | **Yes** | ~1 min | Have `candidate_matrix_hwe_compensation.parquet` |
| T3 ICT HDBSCAN on 321,855 × 26 | **Yes** | ~5-10 min | Have `candidate_matrix_ict_detailed.parquet` |
| T3 Loans MiniBatch on 74,241 × 8 | **Yes** | ~30 s | Have `candidate_matrix_loans.parquet` |
| Full-population Gower (712,651 × 87) pairwise | **No** | ~1 TB | Not feasible on this host |
| Sample Gower + HDBSCAN on 20k × 87 | **Yes** | ~5-15 min | Validation (Stage 5A §4) |

**All proposed tiers are individually feasible.** Total compute budget for the full hybrid study: ~30-60 minutes on this host.

## 8. Approval status

| Component | Status |
|---|---|
| Design architecture (3-tier) | **Documented — awaiting approval** |
| T1 (CORE_3 broad) matrix generation | **Proposed, not generated** |
| T2 (CORE_6 secondary) matrix generation | **Already approved as `SchemeMatch_Clustering_Matrix_v1.parquet` (87-col candidate)** but proposed CORE_6-only variant not generated |
| T3 specialist matrices for HWE/ICT/Loans/Non-market | **Already approved and exist** in `data/processed/feature_selection/` |
| T3 specialist matrix for SHG | Not scoped yet; **requires approval** |
| T3 specialist matrix for NIC-K | Not scoped yet; **requires approval** |
| Any clustering run | **Blocked** |

## 9. Stopping point

Design document only. **No model has been fitted. No cluster labels assigned. No matrix generated. Stage 5 remains on hold.**

Awaiting your decision on:

1. Whether to proceed with the hybrid 3-tier design.
2. If yes, which specialist cohorts (SHG, NIC-K) require new matrices before Stage 5 begins.
3. The tenure feature choice for T1 (recommendation: keep b2i215-derived per `tenure_feature_assessment.md`).
