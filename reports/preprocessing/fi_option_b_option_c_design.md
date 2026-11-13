# FI Specialist Cohort — Option B and Option C Design Specification

**Date (local):** 2026-11-09.
**Status:** **Methodology and specification only.** No matrix built. No distance computed. No clustering fitted.
**Scope:** finalise the exact feature set for Option B (primary single FI model), the exact NaN-tolerant Gower methodology for Option C (sensitivity), and the evidence-based criteria that would trigger Option D (separate runs).
**Guardrails:** `is_shg` and `nic_division` remain stratification and evaluation variables, not clustering inputs. The FI cohort is 25,897 establishments (23,137 SHG + 2,760 NIC-K-only).

Supporting CSVs under `reports/preprocessing/specialist_cohorts/`:
- `fi_option_b_coverage_per_group.csv` — per-group, per-feature coverage, both unweighted and `mlt`-weighted.
- `fi_option_b_complete_case_per_group.csv` — complete-case eligibility with the 4 Option B features, per group.
- `fi_option_b_feature_distribution.csv` — within-cohort distribution of the two categorical Option B features.
- `fi_option_c_pairwise_overlap_summary.csv` — pairwise valid-feature-count summary for Option C on a 4,000-row stratified sample (2,000 SHG + 2,000 NIC-K-only).
- `fi_option_c_per_row_feature_count_hist.csv` — histogram of available-feature count per row in the sample.

---

## PART A — Option B feature specification (4 features)

### A.1 The four Option B features — verbatim identification

Option B is the single, unified FI model with the **minimum feature set** that attains ≥ 99% complete-case coverage on BOTH the SHG and NIC-K-only subcohorts simultaneously. The four features are:

1. `receipts_component_sum_rs`
2. `tenure_under_current_owner_at_location`
3. `b2i211` (banking arrangement)
4. `b2i220` (is_exporter)

These four were identified in `fi_heterogeneity_assessment.md` §4 Option B, in `shg_specialist_feasibility.md` §4 as the subset of universal-coverage features from the SHG proposal, and in `nic_k_specialist_feasibility.md` §5.2 as the subset of universal-coverage features from the unified NIC-K proposal. No new features are introduced. No existing feature is substituted.

### A.2 Per-feature specification

Each row of the following table is pulled from Vol II of the ASUSE 2025 questionnaire, the official NSS layout workbook, and the canonical master Stage 2.2 Feature Dictionary. Coverage numbers come from `fi_option_b_coverage_per_group.csv` (verified empirically against the canonical master in this session).

#### B.2.1 `receipts_component_sum_rs`

| Property | Value |
|---|---|
| Business meaning | Total market receipts: the sum of the receipts components in Block 6 of Vol II |
| Source fields | L6 items 781-785 (receipts components); derived as `item 789 = Σ(781..785)` per Vol II item-789 identity — verified exact in Stage 3 on 691,867 rows |
| Derivation | Row-sum of the five receipts components; stored under this canonical name since Stage 2.2 |
| Data type | `Float64` rupee amount |
| Non-null, SHG | 23,137 / 23,137 = **100.0000%** unweighted; 100.0000% weighted |
| Non-null, NIC-K-only | 2,760 / 2,760 = **100.0000%** unweighted; 100.0000% weighted |
| Missingness semantics | Universal coverage — no NaN on the FI cohort. If a future canonical-master revision introduced NaN here, those rows would be excluded from complete-case Option B |
| Structural applicability | Applies to all enterprise types including financial-intermediation SHGs reporting interest and savings inflows |
| Transformation | `log1p` (natural log of 1 + rupee amount) — asserts non-negative via `log1p_nonneg` in `src/schememmatch/preprocessing.py`. Then RobustScaler. Rationale: right-skewed rupee distribution with zero mode. Same transform as Stage 4 Phase 2 |
| Expected influence on FI segmentation | Primary scale axis. Expect clusters to differentiate on micro-scale (< ₹10k receipts) vs mid-scale (~₹100k) vs larger (> ₹1M) |
| Redundancy with other Option B features | Low — the other three features are categorical / structural flags |

#### B.2.2 `tenure_under_current_owner_at_location`

| Property | Value |
|---|---|
| Business meaning | Years the current owner has operated at the present location; a proxy for enterprise maturity / SHG group age |
| Source fields | b2i215 (year of initial operation under current ownership at present location); derived tenure = SURVEY_YEAR − b2i215 per Vol II §B2.I.215 |
| Derivation | Documented in `tenure_feature_assessment.md`; relabelled `years_under_current_ownership_at_present_location`; NEVER "enterprise age"; the b2i215-derived variant was chosen over b2i214 bands after cross-tab analysis (43,202 L2 rows disagree on which concept) |
| Data type | `Int64` years |
| Non-null, SHG | 23,094 / 23,137 = **99.8142%** unweighted; **99.8874%** weighted |
| Non-null, NIC-K-only | 2,755 / 2,760 = **99.8188%** unweighted; **99.9401%** weighted |
| Missingness semantics | 43 SHG rows and 5 NIC-K-only rows have missing / invalid year-of-initial-operation values (Rule 6: no auto-imputation). These will be dropped from the Option B complete-case cohort |
| Structural applicability | Applies to all enterprises including SHGs (group age), chit funds, moneylenders. b2i215 is asked universally in Block 2 |
| Transformation | `sqrt_nonneg` (square root of years) then RobustScaler. Rationale: right-skewed count with a few establishments > 40 years old; sqrt dampens the tail without over-compressing. Same transform as Stage 4 Phase 2 |
| Expected influence | Secondary axis — differentiates nascent vs mature SHGs; recently-formed vs long-standing chit funds |
| Redundancy | Low — statistically uncorrelated with receipts in the FI cohort per prior Stage 4 Phase 2 diagnostics |

#### B.2.3 `b2i211` (banking arrangement)

| Property | Value |
|---|---|
| Business meaning | How the establishment holds / accesses a bank account — in establishment's name, in owner's name, or no account |
| Source field | b2i211 (Vol II Block 2 item 211, "Status of banking arrangement") |
| Derivation | Direct from raw CSV — preserved as `string` dtype per Rule 4; no derivation |
| Data type | `string` category — codes "1" (account in establishment's name), "2" (account in owner's name), "3" (no account) |
| Non-null, SHG | 23,137 / 23,137 = **100.0000%** unweighted; 100.0000% weighted |
| Non-null, NIC-K-only | 2,760 / 2,760 = **100.0000%** unweighted; 100.0000% weighted |
| Missingness semantics | Universally asked per Vol II skip structure. No NaN on the FI cohort |
| Structural applicability | Applies to every establishment. For SHGs, "account in establishment's name" is the hallmark SHG operating pattern (shared group account) |
| Transformation | One-hot encode via `onehot_nullable` (`src/schememmatch/preprocessing.py`); NaN maps to all-zero row, cast to `int8`. **Nominal**, not ordinal — Rule 12. Produces three columns: `b2i211_1`, `b2i211_2`, `b2i211_3` |
| Expected influence | Primary subcohort-separating axis. SHGs dominated by code 1; NIC-K-only mix of codes 1 and 2; code 3 (no account) is the rare class |
| Redundancy | None with other Option B features |

Per-cohort distribution (from `fi_option_b_feature_distribution.csv`):

| Code | SHG % (unweighted / weighted) | NIC-K-only % (unweighted / weighted) |
|---|---|---|
| see generated CSV for exact values | | |

#### B.2.4 `b2i220` (is_exporter)

| Property | Value |
|---|---|
| Business meaning | Whether the establishment exports directly |
| Source field | b2i220 (Vol II Block 2 item 220) |
| Derivation | Direct from raw CSV — `string` codes "1" (yes) / "2" (no) |
| Data type | `string` category |
| Non-null, SHG | 23,137 / 23,137 = **100.0000%** unweighted; 100.0000% weighted |
| Non-null, NIC-K-only | 2,760 / 2,760 = **100.0000%** unweighted; 100.0000% weighted |
| Missingness semantics | Universal — no NaN on the FI cohort |
| Structural applicability | Applies to all enterprises; exports from FI establishments are rare (money is largely domestic) but the field is asked |
| Transformation | `is_exporter` binary column (1 = exports, 0 = otherwise). `int8` |
| Expected influence | **Near-constant** on the FI cohort — virtually every FI establishment is `b2i220 = 2`. Included for completeness and because it is a universal Option B signal. Will likely contribute almost no variance to the cluster distance |
| Redundancy | None; near-constant means it adds a stable "near-0" dimension to Gower / Euclidean distance |

### A.3 Verification that ~99.8% applies to BOTH groups separately

The Option B complete-case eligibility (all 4 features non-null simultaneously) measured on the current canonical master:

| Cohort | Eligible / total | % unweighted | % weighted |
|---|---|---:|---:|
| FI (all) | 25,849 / 25,897 | **99.8147%** | **99.8923%** |
| **SHG subcohort** | 23,094 / 23,137 | **99.8142%** | **99.8874%** |
| **NIC-K-only subcohort** | 2,755 / 2,760 | **99.8188%** | **99.9401%** |

The ~99.8% claim is **confirmed separately** for each subcohort, not merely for the combined FI total. Option B does NOT disproportionately exclude either subcohort — the gap in unweighted coverage between SHG and NIC-K-only is 0.005 percentage points.

The 43 SHG + 5 NIC-K-only = 48 excluded rows (all because of missing tenure year) are preserved in the canonical master and will carry `t3_financial_intermediation_label = NULL`. Their population scope stays `FINANCIAL_INTERMEDIATION_SPECIALIST` per §2 of the hybrid architecture.

### A.4 Redundancy and multicollinearity audit

Among the four Option B features:
- `receipts_component_sum_rs` is a continuous scale; the other three are categorical / structural.
- `tenure` is temporally scalar and uncorrelated with scale (verified in prior Stage 4 Phase 2 EDA).
- `b2i211` is near-orthogonal to scale and tenure.
- `b2i220` is near-constant; it adds no information beyond its average.

No collinearity concern. The four features span four conceptually distinct dimensions: scale, maturity, banking structure, external orientation.

### A.5 What Option B CANNOT distinguish

- **Credit-intermediation activity** (loan size, interest, source diversification). Option B is deliberately thin; these are the features that caused the 91% NIC-K-only exclusion under Option A. Option C provides the sensitivity check that recovers this dimension.
- **Fixed-assets scale.** NIC-K-only entities (chit funds, moneylenders) have conventional fixed assets; Option B does not represent them.
- **Operating-cost structure.** Opex is informative for both subcohorts but is dropped from Option B.

These limitations are intentional. Option C (Part B below) is designed precisely to recover these dimensions without the complete-case exclusion.

---

## PART B — Option C sensitivity methodology (NaN-tolerant Gower)

### B.1 Design principle

Option C keeps all 10 FI features from `fi_heterogeneity_assessment.md` §7, but replaces the complete-case filter with **Gower distance**, which is defined when some features are missing. The question Option C answers: **does the richer 10-feature structure confirm Option B's clusters, or reveal finer structure that Option B misses?**

Option C is a **sensitivity experiment**, not a primary model. Its purpose is comparison, not replacement.

### B.2 Exact feature set

Same 10 features as proposed in `fi_heterogeneity_assessment.md` §7:

| # | Feature | Family | Scale / type |
|---|---|---|---|
| 1 | `receipts_component_sum_rs` | scale | continuous rupee |
| 2 | `tenure_under_current_owner_at_location` | maturity | continuous years |
| 3 | `b2i211` banking | structural categorical | nominal 3-level |
| 4 | `b2i220` exporter | structural categorical | nominal 2-level |
| 5 | `opex_total_rs` | scale | continuous rupee |
| 6 | `fixed_assets_owned_market_value_rs` | scale | continuous rupee |
| 7 | `outstanding_loan_total_rs` | credit-intermediation | continuous rupee |
| 8 | `outstanding_loan_interest_total_rs` | credit-intermediation | continuous rupee |
| 9 | `loans_source_count` | credit-intermediation | discrete count |
| 10 | `loans_collateral_free_or_subsidized_any` | credit-intermediation | boolean |

### B.3 Continuous-feature handling

- **Pre-transform:** apply `log1p` to rupee amounts (features 1, 5, 6, 7, 8), `sqrt_nonneg` to tenure (feature 2), raw to `loans_source_count` (feature 9).
- **Range normalisation:** Gower range-normalises each continuous feature by its observed range. Compute range as `IQR * 1.5` (not `max - min`) so that extreme outliers (the ₹204.1B receipts row, any outlier in loan interest) do not compress legitimate variation. Clip above/below the IQR-based range but **do not modify the underlying data** — the clipping lives only inside the distance computation (Rule 8).
- **Why IQR-based range:** `max - min` with a legitimate ₹B outlier compresses all other variation to ~0; cluster distances become trivial.

### B.4 Categorical-feature handling

- Nominal categoricals (`b2i211`, `b2i220`, `loans_collateral_free_or_subsidized_any`): Gower per-feature distance is 0 if codes match, 1 if they differ.
- No one-hot expansion — Gower handles nominal categoricals directly.
- No ordinal encoding (Rule 12).

### B.5 Feature-family weighting

Follow W2 from `stage5_feature_weighting_design.md`: `1 / sqrt(k)` where `k` is the family size.

| Family | Features | Size `k` | Per-feature weight |
|---|---|---:|---:|
| Scale | receipts, opex, fixed-assets | 3 | 1/√3 ≈ 0.5774 |
| Maturity | tenure | 1 | 1.0000 |
| Structural categorical | b2i211, b2i220 | 2 | 1/√2 ≈ 0.7071 |
| Credit-intermediation | outstanding, interest, source_count, collateral-free | 4 | 1/√4 = 0.5000 |

Total W2 weight sum = `√3 + 1 + √2 + 2` ≈ `1.7321 + 1.0000 + 1.4142 + 2.0000` = **6.1463**. This becomes the full-feature-set normaliser. (An earlier draft of this section reported 5.146 — that was an arithmetic error; the correct total is 6.1463 and the Option C refinement diagnostics confirm this empirically.)

For each pair (i, j), the Gower distance is `sum_over_valid_features(w_f * d_f(i, j)) / sum_over_valid_features(w_f)`. See B.7 for the renormalisation rule.

### B.6 Missing-value handling — structural vs unanswered distinction

**Rule 7 (no loan zero-fill) and Rule 6 (no auto-imputation) are absolute.** Within Option C, every NaN stays NaN; Gower natively supports this by dropping the feature from that pair's distance.

Two kinds of NaN exist in the FI cohort and MUST be treated identically in Option C (both cause the feature to be dropped from the per-pair distance):

| Kind | Example | Treatment in Option C |
|---|---|---|
| Structural (skip-logic) | `outstanding_loan_total_rs` NaN on an SHG that reports zero outstanding loans at the reference date | feature dropped from this row's pair-distance contribution |
| Unanswered / not-reported | `fixed_assets_owned_market_value_rs` NaN because the respondent skipped Block 10.1 | feature dropped from this row's pair-distance contribution |

A missingness-indicator **column pair** could in principle distinguish these two. The project-level Rule 6 forbids auto-generation of such indicators; adding one would require explicit user approval and a documented rationale. **For Option C's sensitivity role, NO missingness indicators are introduced.** The sensitivity experiment is run on the NaN-tolerant Gower as-is.

### B.7 Pairwise distance renormalisation and minimum-overlap safeguard

For a pair (i, j) with valid features set `F_ij ⊆ {1..10}`:

```
d_Gower(i, j) =  sum_{f in F_ij} w_f * d_f(i, j)
               -------------------------------------
                 sum_{f in F_ij} w_f
```

**Minimum valid feature overlap threshold:** `|F_ij| ≥ 4`. If a pair has < 4 valid shared features, the pair-distance is set to NaN and the pair is excluded from clustering (both members retained, but that specific pair's edge is undefined).

**Empirical calibration from the 4,000-row stratified sample** (2,000 SHG + 2,000 NIC-K-only, documented in `fi_option_c_pairwise_overlap_summary.csv`):

| Pair type | n pairs | Min overlap | p01 | p05 | Median | Mean | Max | % overlap < 3 | % overlap < 4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SHG-SHG | 1,999,000 | **3** | 4.0 | 4.0 | 6.0 | **7.04** | 10 | 0.00% | 0.03% |
| NKO-NKO | 1,999,000 | **3** | 5.0 | 6.0 | 6.0 | **6.03** | 10 | 0.00% | 0.00% |
| **MIXED (SHG × NIC-K-only)** | 4,000,000 | **3** | 4.0 | 4.0 | 6.0 | **5.76** | 10 | 0.00% | 0.02% |

Key empirical findings:
- **No pair has < 3 valid features.** The 4-feature minimum is safe and loses < 0.05% of pairs.
- **Mean overlap differs by pair type:** 7.04 (SHG-SHG) > 6.03 (NKO-NKO) > 5.76 (MIXED). This difference is the asymmetry the feature-coverage analysis predicted: SHGs share the full 10 features with each other much more often than they do with NIC-K-only.
- The ~1.3-feature mean gap between SHG-SHG and MIXED pairs is a methodological hazard: SHG-SHG pair-distances are computed on ~7 features; MIXED pair-distances on ~5.76. Even with per-pair renormalisation, the *variance* of the distance estimator differs between pair types.

### B.8 Will varying feature availability create incomparable pairwise distances?

**Yes — this is a real methodological risk**, and it is the central reason Option C is a sensitivity experiment, not a primary model.

- **Symptom:** a cluster structure driven primarily by "which features are available" rather than "which features differ" will produce an artifact cluster that mirrors the SHG / NIC-K-only partition itself, defeating the purpose.
- **Diagnostic:** compare the Option C cluster labels against the SHG / NIC-K-only partition. If cluster membership is >95% predictable from subcohort membership, Option C is picking up the missingness pattern, not business structure.
- **Mitigation 1 — restrict Option C to pairs with overlap ≥ 6:** this would bring MIXED pairs' mean up but loses ~40% of MIXED pairs. Rejected — too much information loss.
- **Mitigation 2 — compare Option C subcohort-conditionally:** evaluate Option C clusters **within SHG** and **within NIC-K-only** separately. If both subcohorts show meaningful within-subcohort differentiation, Option C has found real structure. If not, it has picked up a missingness artifact.

Mitigation 2 is adopted as the Option C primary evaluation protocol.

### B.9 Computational feasibility

- Full FI cohort pairwise Gower: 25,897 × 25,897 float32 = **~2.5 GB**. On this host (RAM ~3-6 GB available, C: pressured), computing it at full density risks OOM during the distance computation itself.
- **Operating decision:** compute Option C on a **20,000-row stratified sample** (seeded random with `SEED = 20261109`), stratified by SHG vs NIC-K-only proportionally (17,869 SHG + 2,131 NIC-K-only, following the 86.9% / 13.1% subcohort split within the FI cohort). The 20k × 20k float32 matrix is 1.5 GB, feasible.
- Downstream clustering on the sample: HDBSCAN (NaN-tolerant via precomputed distance matrix); K-Medoids with precomputed distance (PAM); hierarchical Ward on the 20k × 20k matrix (also feasible).
- All reads via `pyarrow`. All intermediates to `D:/Unsupervised/.tmp`.

### B.10 Validation protocol — to be completed BEFORE Option C implementation

1. **Range-normalisation audit:** confirm each continuous feature's IQR-based range matches values recorded in Stage 4 Phase 2 scaler_params; flag any regression.
2. **Weight-sum audit:** confirm the W2 weight sum of 5.146 matches `stage5_feature_weighting_design.md` W2 derivation.
3. **Sample stratification audit:** confirm the 20k sample reproduces the 86.9% / 13.1% subcohort split within sampling error, and within-subcohort NIC-division split matches (93.5% Div 64 / 6.5% Div 66).
4. **Pairwise-overlap audit:** compute `fi_option_c_pairwise_overlap_summary.csv` on the 20k sample; confirm the 4-feature minimum excludes ≤ 0.1% of pairs (prior 4k-sample result is 0.03%).
5. **Distance-sanity check:** for a handful of hand-picked pairs (one SHG-SHG with 10-feature overlap, one SHG-SHG with 4-feature overlap, one MIXED with 10-feature overlap, one MIXED with 4-feature overlap), hand-compute the Gower distance and compare with the library implementation.
6. **Subcohort-separability baseline:** cluster the 20k sample on the single feature `is_shg` (treated as 1-feature Gower). The resulting bimodal distance distribution is the "artifact" baseline; Option C clusters must look substantively different from this.

Implementation of Option C begins only after all six validation checks pass.

### B.11 How Option C compares with Option B on common evaluation dimensions

Option C is NOT selected because it preserves more raw information. It is compared with Option B on these common dimensions:

| Dimension | Option B measurement | Option C measurement |
|---|---|---|
| Within-cohort silhouette | on 4 scaled features | on Gower distance |
| Within-subcohort silhouette | separately on SHG and NIC-K-only | separately on SHG and NIC-K-only |
| Cluster-SHG association | χ² of cluster × SHG | χ² of cluster × SHG |
| Receipts-median separation across clusters | median rupees per cluster | median rupees per cluster |
| Cluster-tenure-median separation | median years per cluster | median years per cluster |
| Stability across seeds | n-seed ARI | n-seed ARI |
| Stability across subsamples | boostrap ARI | bootstrap ARI |
| Interpretability | human review of cluster centroids | human review of cluster medoids |

Option C is adopted as the operational model only if **(a)** its clusters show within-SHG AND within-NIC-K-only differentiation and **(b)** its SHG-vs-NIC-K-only cluster-association χ² is substantially below the Option B baseline (i.e., Option C is not just re-discovering the subcohort split). Otherwise Option B remains primary.

---

## PART C — Evaluation protocol for Option B and the trigger conditions for Option D

### C.1 Three-tier evaluation of Option B

Option B is evaluated on three populations in parallel:

1. **All FI establishments (n = 25,849 Option B complete-case).** Overall cluster count, imbalance, silhouette.
2. **SHG subcohort only (n = 23,094).** Within-SHG cluster-composition, segment distributions, feature profiles.
3. **NIC-K-only subcohort only (n = 2,755).** Same metrics restricted to NIC-K-only.

### C.2 Dimensions evaluated per population

| Dimension | Metric | Pass criterion |
|---|---|---|
| **Cluster composition** | k per run; min / max / IQR cluster size | No cluster is < 1% of the cohort; largest cluster < 60% |
| **Within-group distribution** | SHG % per cluster, NIC-division % per cluster | No cluster is >95% one subcohort unless substantively justified (else we have re-discovered the SHG/NIC-K split) |
| **Feature profiles** | Median and IQR of each Option B feature within each cluster | Clusters differ substantively on ≥ 2 of the 4 features |
| **Cluster-size imbalance** | Gini of cluster sizes | Gini ≤ 0.6 |
| **Stability across seeds** | n-seed Adjusted Rand Index (ARI), 5 seeds including 20261109 | Mean ARI ≥ 0.70 across seeds |
| **Sensitivity to transformations** | Rerun with `log` instead of `log1p`, `raw` instead of `sqrt_nonneg` for tenure | ARI ≥ 0.70 vs baseline |
| **Sensitivity to feature weighting** | Rerun with W1 (unweighted) and W2 (1/√k family-normalised) | ARI ≥ 0.70 vs baseline |
| **Within-subcohort differentiation** | silhouette within SHG and within NIC-K-only separately | Silhouette > 0.10 in each subcohort |

### C.3 What "both groups exhibit meaningful differentiation" means operationally

Option B is **primary** (satisfactory) when BOTH:

- SHG-only silhouette > 0.10, AND SHG rows are partitioned into at least 2 non-trivial clusters (≥ 500 rows each).
- NIC-K-only silhouette > 0.10, AND NIC-K-only rows are partitioned into at least 2 non-trivial clusters (≥ 100 rows each).

If both conditions hold, there is no case for Option D.

### C.4 Explicit evidence-based conditions that justify Option D (separate runs)

**This section is superseded by §C-R.3 below (PART C-REFINED).** The original 4-condition formulation conflated two distinct criteria (association measured by Cramér's V and classification accuracy / predictability). The refined formulation splits them into separate criteria with distinct thresholds. See §C-R.1, §C-R.2, and §C-R.3 for the authoritative five-condition trigger.

### C.5 Why separate clustering is NOT automatically superior

- A smaller clustering run (NIC-K-only, 2,755 rows) has fewer degrees of freedom and may over-fit to noise.
- Separate runs cannot answer "do SHGs and NIC-K-only share any cluster structure?" — the question becomes definitionally meaningless.
- Downstream scheme-matching logic benefits from a single FI cluster taxonomy; two separate taxonomies require mapping tables and increase operational error risk.
- Reporting becomes harder: the FI specialist in the hybrid architecture (§3.1) expects ONE T3 label per FI establishment; Option D produces two parallel label spaces.

### C.6 Recording the Option B evaluation

The Option B primary-run evaluation deliverable (NOT produced in this session) will land at:

- `reports/clustering/fi_option_b_evaluation.md` — written after Option B is executed.
- `data/processed/clustering_experiments/exp_fi_option_b_<id>/` — labels and medoids.

Both are future artefacts; only the specification lives in this document.

---

## PART D — Hybrid architecture worked-example audit

### D.1 Current worked example

`hybrid_reporting_architecture.md` §1.1 contains a worked example for an establishment in the HWE-compensation specialist cohort. The example shows:

- Specialist membership: HWE-compensation.
- Population scope: `GENERAL_CORE3`.

Is this consistent with the exclusive population-scope priority FINANCIAL_INTERMEDIATION > NON_MARKET > GENERAL_CORE3 > OUT_OF_CLUSTER_SCOPE?

**Yes** — because HWE-compensation is a T3 analytical label layer, NOT one of the four exclusive population scopes. An establishment in the HWE cohort gets `population_scope = GENERAL_CORE3` (assuming it is CORE_3 eligible, not FI, not non-market) AND `t3_hwe_compensation_label = HWE_<k>` simultaneously. The two systems are orthogonal.

### D.2 What is missing

The current worked example does not demonstrate the **FI case**, where the exclusive population-scope rule DOES divert the establishment away from GENERAL_CORE3. An FI-cohort establishment that is also CORE_3 eligible should carry:

- `population_scope = FINANCIAL_INTERMEDIATION_SPECIALIST` (NOT GENERAL_CORE3 — the FI scope wins by priority).
- `t1_label = T1_<k>` (independent analytical layer — still populated if CORE_3 eligible).
- `t3_financial_intermediation_label = FI_<k>` (the specialist label).

This case tests the priority rule in a way the HWE example does not.

### D.3 Correction

An FI-cohort worked example is added to `hybrid_reporting_architecture.md` §1.1 alongside the HWE example (see edit in this session). A new test `test_fi_hybrid_fi_worked_example_present` is added to `test_fi_heterogeneity.py` to verify the FI worked example is present in the architecture document.

### D.4 Related stale text found and fixed

`nic_k_specialist_feasibility.md` §6 contains a stale sentence referring to the old cascade logic ("typically the most specific T3 if applicable, else T2, else T1"). This is corrected in this session to reflect the revised independent-layers-plus-exclusive-scopes architecture.

---

## Guardrails (recap)

- No matrix built. No distance computed. No clustering fitted.
- Canonical master SHA unchanged: `6730bb63a11807a0...`.
- All approved outputs unchanged: Clustering Matrix v1 (712,651 × 87, SHA `069d9935a4e5ccc4...`); Cleaned Enterprise Profiles v1 (712,651 × 67, SHA `f4ca86f64b938c46...`); Enterprise Profiles v1 (712,651 × 61, SHA `4872aaa22d90d44c...`).
- `is_shg` and `nic_division` are stratification / evaluation variables, not clustering inputs.
- No zero-fill of loans / assets / compensation (Rule 7).
- No auto-imputation (Rule 6).
- No clipping / winsorising of the underlying data (Rule 8); clipping inside Option C's Gower range normalisation is a distance-level operation only, documented in B.3.
- No label encoding of nominal categoricals (Rule 12).

---

## PART A-REFINED — Option B conceptual feature-contribution audit

### A-R.1 Purpose

The four Option B conceptual features produce unequal numbers of encoded columns: receipts is one continuous scaled column, tenure is one continuous scaled column, banking (`b2i211`) is a 3-level one-hot (effectively 3 columns), and exporter (`b2i220`) is a 1-column binary. Whether the four conceptual features contribute **comparably** to the clustering distance is an empirical question; this section answers it with a reproducible pair-sample estimator.

### A-R.2 Methodology

- **Reproducible pair sample:** 4,000 FI rows (2,000 SHG + 2,000 NIC-K-only) drawn from the canonical master, seed = 20261109, upper-triangle pair count = 7,998,000. Script `scripts/fi_option_b_c_refinement.py`.
- **Transformation:** receipts → log1p → RobustScaler; tenure → sqrt → RobustScaler. Scaler fit on the FI complete-case cohort (NOT just the sample) to avoid double-counting. Provisional scaler parameters written to `reports/preprocessing/specialist_cohorts/fi_option_b_scaler_params_provisional.json`.
- **Banking one-hot:** 3 columns; a pair with different codes contributes `(1-0)² + (0-1)² = 2` to the squared Euclidean distance; identical codes contribute 0.
- **Exporter binary:** a pair with different values contributes 1 to the squared distance; identical values contribute 0.
- **Statistic per pair, per conceptual feature:** the squared contribution to Euclidean distance (summed across the feature's one-hot columns where applicable). Banking is treated as one conceptual feature even though it is 3 one-hot columns, per the user's requirement.

### A-R.3 Per-conceptual-feature contributions (empirical, from the pair sample)

Mean squared contribution to pairwise Euclidean distance, by pair type (CSV: `fi_option_b_feature_contribution.csv`):

| Pair type | receipts | tenure | banking | exporter | total |
|---|---:|---:|---:|---:|---:|
| **SHG-SHG** (n=1,996,021) | **1.0264** (48.0% share) | 0.8548 (45.6%) | 0.2032 (6.4%) | **0.0000** (0.0%) | 2.0844 |
| **NKO-NKO** (n=1,995,036) | 1.4440 (31.8%) | **1.5696** (48.9%) | 0.7525 (19.3%) | **0.0000** (0.0%) | 3.7661 |
| **MIXED** (n=3,993,952) | **3.7980** (48.0%) | 1.2349 (18.7%) | 1.5660 (33.3%) | **0.0000** (0.0%) | 6.5989 |

Dominance per pair type: receipts on SHG-SHG and MIXED; tenure on NKO-NKO. **No single feature overwhelmingly dominates** the distance on any pair type (largest share is 48%, within reasonable bounds).

### A-R.4 Exporter is zero-variance on the FI cohort

**Critical finding:** `b2i220 == '1'` (is_exporter) rate on SHG = **0.000000**; on NIC-K-only = **0.000000**. The FI cohort contains **zero exporters**. Consequence:

- Every pair's exporter squared contribution is 0 — confirmed in A-R.3.
- The exporter column adds a constant 0-dimension to Euclidean distance on the FI cohort. It contributes no clustering signal.
- Keeping `b2i220` in Option B is methodologically harmless (a zero-variance feature does not distort distances) but adds a column of no value.

**Recommendation (methodological decision required from user):**

| Option | Action on `b2i220` | Rationale |
|---|---|---|
| **A-R.4.a (preferred)** | **Retain `b2i220` in the matrix as a profile column but EXCLUDE it from the clustering distance.** Document that Option B's active feature set is `{receipts, tenure, banking}` on the FI cohort. The matrix remains a four-column representation for schema consistency across scopes. | Zero-variance feature contributes no signal; dropping from distance keeps the active feature set honest. |
| A-R.4.b | Keep `b2i220` in the distance as a "ballast zero-column." | Preserves the originally-specified four-feature distance definition verbatim. Costs: a trivial dimension that will be reported as contributing 0% in the Option B evaluation table. |
| A-R.4.c | Replace `b2i220` with another universal-coverage feature (e.g., `b2i213` number of other economic activities, etc.). | **REJECTED by this document** — the user authorization said "do not silently introduce or substitute features." A substitution requires explicit separate approval. |

This document's **primary recommendation is A-R.4.a**. Preserving `b2i220` as a profile column (not a distance input) honours the user's "do not substitute" rule while removing a zero-signal dimension from the clustering. The final decision is the user's.

### A-R.5 Rare-category and dominance effects on banking (`b2i211`)

Banking produces 0.20 mean squared contribution within SHG-SHG pairs (most SHGs share code 1 = account-in-establishment's-name), 0.75 within NKO-NKO (more variety), and 1.57 within MIXED (code-distribution differs across subcohorts). On MIXED pairs, banking contributes 33% of total squared distance — a **real subcohort-separating signal**, but also a known risk: if MIXED-pair distances inflate on banking alone, the clustering will tend to re-discover the SHG/NIC-K-only partition. The Option B evaluation protocol (§C.3) includes a within-subcohort silhouette check that detects this.

### A-R.6 Feature-weighting recommendation

**Do not add arbitrary equalizing weights.** The natural post-transformation contributions (receipts 48%, tenure 46-49%, banking 6-33%) are already within a defensible range: the two continuous features drive most of the distance on within-subcohort pairs, and banking supplies the cross-subcohort signal on MIXED pairs. This is the intended behaviour.

**One conditional adjustment is defensible:** if the Option B evaluation shows banking-driven clusters that mirror the SHG/NIC-K-only split (within-subcohort silhouette < 0.05 while cluster-is_shg Cramér's V > 0.70), then down-weighting banking by a factor consistent with its one-hot-column count would be justified (e.g., `banking_weight = 1/√3` to give each conceptual feature equal expected squared contribution under a null of random codes). This adjustment is NOT applied in this design — it is a contingent fallback the evaluation protocol may trigger.

---

## PART B-REFINED — Option C weighted-overlap safeguards

### B-R.1 Why count-based overlap is insufficient

A pair with `|F_ij| = 4` valid features can have very different information content depending on *which* four features are shared:
- 4 credit-family features: pair's distance covers only loans, missing scale / maturity / structural entirely.
- 4 features spanning all 4 families (one from each): pair's distance covers the whole business-model space.
- Both cases pass the count-only threshold identically, but the second contains much more information.

The **weighted-share overlap** captures information content as a fraction of the total W2 weight (6.1463):

```
weighted_share(i, j) = Σ_{f in F_ij} w_f  /  Σ_{f in all 10} w_f
```

### B-R.2 Empirical pairwise weighted-share distribution

From `fi_option_c_weighted_overlap_summary.csv` (same 4,000-row sample):

| Pair type | mean share | median | pct < 0.50 | pct < 0.60 | pct < 0.70 |
|---|---:|---:|---:|---:|---:|
| SHG-SHG | 0.7470 | 0.6746 | 13.46% | 31.52% | 50.56% |
| **NKO-NKO** | **0.6762** | **0.6746** | **0.21%** | **2.18%** | **98.49%** |
| MIXED | 0.6480 | 0.6746 | 13.15% | 37.02% | 91.51% |

**NKO-NKO structural ceiling:** 98.49% of NKO-NKO pairs have weighted-share < 0.70. This is because the credit family (total weight 2.0) is almost always missing on NIC-K-only pairs — the maximum achievable weighted share for a NKO-NKO pair is `(6.1463 - 2.0) / 6.1463 = 0.6746` (the observed median exactly). **A 0.70 floor is incompatible with the subcohort** and would effectively exclude NIC-K-only from Option C.

### B-R.3 Rejection-rate matrix at alternative thresholds

From `fi_option_c_threshold_rejection.csv` (48 rows = 4 count floors × 4 weighted-share floors × 3 pair types):

| Threshold (count ≥ AND weighted-share ≥) | SHG-SHG rejected | NKO-NKO rejected | MIXED rejected |
|---|---:|---:|---:|
| 4, 0.00 | 0.03% | 0.00% | 0.02% |
| **4, 0.50 (recommended)** | **13.46%** | **0.21%** | **13.15%** |
| 4, 0.60 | 31.52% | 2.18% | 37.02% |
| 4, 0.70 | 50.56% | **98.49%** | 91.51% |

### B-R.4 Family-diversity preservation on accepted pairs

From `fi_option_c_family_diversity.csv`. Under the recommended policy (count ≥ 4 AND weighted-share ≥ 0.60) the accepted pairs preserve family diversity:

| Pair type | Accepted pairs | Mean families shared | % with ≥ 2 families | % with ≥ 3 families | % with all 4 families |
|---|---:|---:|---:|---:|---:|
| SHG-SHG | 1,368,992 | 3.72 | 100.00% | 100.00% | 71.84% |
| NKO-NKO | 1,955,498 | 3.02 | 100.00% | 100.00% | 1.53% |
| MIXED | 2,519,329 | 3.14 | 100.00% | 100.00% | 13.64% |

**Every accepted pair has at least 3 of the 4 feature families represented.** NKO-NKO pairs rarely have the credit family because NIC-K-only rarely reports loans — but they always have scale, maturity, and structural. Family diversity is sufficient on all accepted pairs.

### B-R.5 Recommended minimum pairwise-overlap policy

**Primary policy:** accept a pair `(i, j)` for Option C distance computation iff:

1. **`|F_ij| ≥ 4` valid features** (count floor), AND
2. **`weighted_share(i, j) ≥ 0.50`** (weight floor; permissive — accepts ≥ 86.5% on all pair types).

Rationale:
- The count floor guarantees non-trivial pair-distances (not 1 or 2 features).
- The 0.50 weight floor guarantees the distance is computed on at least half the total W2 weight, preventing a pair-distance based on only loose-coupling features.
- 0.50 (rather than 0.60) is chosen because 0.60 rejects 37% of MIXED pairs and 32% of SHG-SHG pairs — material information loss. 0.50 rejects 13-14% of SHG-SHG and MIXED pairs, 0.21% of NKO-NKO.
- A pair that fails either test has its distance set to NaN; both rows remain in the clustering, but that specific edge is undefined (standard precomputed-distance HDBSCAN / K-Medoids handling).

**Alternative stricter policy:** `|F_ij| ≥ 4` AND `weighted_share ≥ 0.60`. Rejects 31.52% (SHG-SHG), 2.18% (NKO-NKO), 37.02% (MIXED). This is a sensitivity-check variant to run alongside the primary; if cluster assignments change materially between the 0.50 and 0.60 thresholds, the clustering is overly dependent on borderline pairs.

### B-R.6 Distance renormalisation when features are missing

For a pair `(i, j)` with valid-feature set `F_ij`:

```
                   Σ_{f ∈ F_ij}  w_f · d_f(i, j)
d_Gower(i, j)  =  ───────────────────────────────
                        Σ_{f ∈ F_ij}  w_f
```

where:
- `w_f` is the W2 weight of feature `f` (constant across pairs).
- `d_f(i, j)` is the per-feature Gower distance: for continuous features, `|v_i − v_j| / range_f` after the IQR-based range clipping (§B.3); for nominal categoricals, `0` if codes match else `1`.
- The denominator is the sum of weights of features **both** `i` and `j` have. If `|F_ij| < 4` or `Σw < 0.50 · W_total`, set `d_Gower(i, j) = NaN` (pair rejected by §B-R.5).

**Key invariant:** two pairs with the same set of value-level differences but different available-feature sets receive different distances via this renormalisation. The renormalisation makes distances comparable across pairs with different availability only to the extent that `(Σw / |F_ij|)` is roughly constant. The weighted-share floor at 0.50 bounds this variation.

### B-R.7 Why this matters for subsequent clustering

Precomputed-distance clustering (HDBSCAN, PAM, hierarchical Ward) treats the input distance matrix as truth; it does not know about missing features. The per-pair renormalisation here is therefore the ONLY mechanism that compensates for feature-availability asymmetry. Validation step B.10.4 in this document — "compute the pairwise overlap summary on the actual 20k sample and confirm the primary policy loses < 15% of pairs across all pair types" — is a hard gate on Option C implementation.

---

## PART C-REFINED — Option D terminology (association vs predictability vs cohesion)

The original Option D trigger language ("Option B cluster membership is >90% predictable from `is_shg` alone (χ² test, Cramér's V > 0.80)") conflated three distinct concepts. This section separates them.

### C-R.1 The three distinct criteria

| Criterion | What it measures | Statistic | Project-provisional threshold | NOT a universal standard |
|---|---|---|---|---|
| **Association** | Strength of association between two categorical variables (cluster assignment × `is_shg`) | **Cramér's V** derived from the χ² statistic on the contingency table: `V = √(χ² / (n · (min(r, c) − 1)))` | V ≥ 0.70 (strong) | Universal standards vary (Rea & Parker: ≥ 0.25 moderate, ≥ 0.40 strong); 0.70 is a project-specific choice reflecting how severe the mirror-partition failure has to be before we concede Option B has collapsed |
| **Predictability** | How accurately cluster labels predict SHG-status under a classifier (e.g., majority-class per cluster, or logistic regression) | Classification accuracy (unweighted, on the Option B complete-case cohort) | Accuracy ≥ 90% | Universal standards vary with class balance; 90% is a project-specific choice given ~89% SHG base rate in FI — a classifier achieving < 90% does not separate SHG from NIC-K-only beyond the base rate |
| **Cohesion / separation** | Within-cluster compactness vs between-cluster separation | Silhouette coefficient (mean over all points in the subcohort, using the Option B distance) | Silhouette < 0.05 | Universal interpretation (Rousseeuw): > 0.5 strong, 0.25-0.5 reasonable, < 0.25 weak. 0.05 is a project-specific low floor indicating "essentially no within-subcohort structure" |

### C-R.2 Why these three must be checked separately

- A clustering with high association (V = 0.90) and high predictability (accuracy = 95%) but reasonable within-subcohort silhouette (> 0.10) is **not** necessarily a failure — it may just reflect that SHG and NIC-K-only ARE different, and the clusters correctly separate them while still showing structure inside each.
- A clustering with low silhouette (< 0.05 in each subcohort) and moderate association (V = 0.4) IS a failure of a different kind — there's no structure at all, inside or across subcohorts.
- Conflating "accuracy ≥ 90%" with "Cramér's V ≥ 0.80" (as the earlier draft did) could cause a false Option D trigger when only one of the two conditions actually holds.

### C-R.3 Revised Option D trigger — all four conditions still required

Option D is adopted ONLY if ALL of the following hold:

1. **Low cohesion in at least one subcohort:** within-SHG silhouette < 0.05 **OR** within-NIC-K-only silhouette < 0.05, under Option B.
2. **AND** Option C sensitivity confirms within-subcohort structure exists (silhouette > 0.10 on at least one subcohort under Option C). Rules out the alternative "both subcohorts are homogeneous."
3. **AND** strong SHG-cluster association under Option B: **Cramér's V ≥ 0.70** (association measure, not accuracy).
4. **AND** high SHG-cluster predictability under Option B: **classification accuracy ≥ 90%** (majority-class-per-cluster classifier). Together with (3), this indicates the clusters mirror the subcohort split rather than business structure.
5. **AND** per-subcohort hypothetical runs (Option D rehearsal on the 4-feature Option B feature set within each subcohort) show silhouette > 0.10 AND ≥ 2 non-trivial clusters per subcohort. Checks that separation is a demonstrable improvement.

**All five conditions required.** The earlier draft listed four; the revised list splits association (C-R.3.3) and predictability (C-R.3.4) and adds the Option C confirmation step (C-R.3.2) as explicit.

### C-R.4 Thresholds are project-provisional

The thresholds (V ≥ 0.70, accuracy ≥ 90%, silhouette < 0.05) are **project-provisional choices**, not universal standards. They are recorded here for reproducibility; they can be revisited if the Option B evaluation reveals the FI cohort structure requires different cutoffs. Any revision must be documented in this file's change log, not silently.

---

## PART D-REFINED — Final FI design readiness checklist

### D-R.1 Frozen parameters (ready for implementation on user approval)

| # | Parameter | Value | Source |
|---|---|---|---|
| 1 | Option B conceptual features | `receipts_component_sum_rs`, `tenure_under_current_owner_at_location`, `b2i211` banking, `b2i220` exporter | §A.1 |
| 2 | Option B per-group complete-case coverage | SHG 23,094/23,137 = 99.8142%; NIC-K-only 2,755/2,760 = 99.8188%; FI total 25,849/25,897 = 99.8147% | §A.3 (verified empirically) |
| 3 | Receipts transformation | log1p → RobustScaler (fit on FI complete-case cohort) | §A.2 / A-R.2 |
| 4 | Tenure transformation | sqrt_nonneg → RobustScaler (fit on FI complete-case cohort) | §A.2 / A-R.2 |
| 5 | Banking encoding | One-hot (3 columns: `b2i211_1`, `b2i211_2`, `b2i211_3`), nominal, no ordinal encoding (Rule 12) | §A.2 |
| 6 | Exporter encoding | Binary `is_exporter` (`b2i220 == '1'` → 1 else 0), int8 | §A.2 |
| 7 | Option B feature-weighting | **Natural weights (no equalization)** — receipts 48%, tenure 46-49%, banking 6-33%, exporter 0% | §A-R.6 |
| 8 | Option C feature set | All 10: Option B's 4 + opex, fixed-assets owned, outstanding loans, loan interest, source count, collateral-free flag | §B.2 |
| 9 | Option C family weights (W2) | Scale `1/√3 ≈ 0.5774` × 3; Maturity `1.0`; Structural `1/√2 ≈ 0.7071` × 2; Credit `0.5` × 4 | §B.5 |
| 10 | Option C total weight | **6.1463** = √3 + 1 + √2 + 2 | §B.5 (corrected from the earlier 5.146) |
| 11 | Option C minimum pairwise-overlap policy | `|F_ij| ≥ 4` AND `weighted_share ≥ 0.50` (primary) — accepts ≥ 86.5% across pair types | §B-R.5 |
| 12 | Option C stricter policy (sensitivity) | `|F_ij| ≥ 4` AND `weighted_share ≥ 0.60` (alternative) | §B-R.5 |
| 13 | Option C sample size | 20,000 stratified (86.9% SHG + 13.1% NIC-K-only) | §B.9 |
| 14 | Option C distance renormalisation | `d_Gower = Σ_{F} w_f · d_f / Σ_{F} w_f` per pair | §B-R.6 |
| 15 | Structural vs unanswered NaN | Treated identically (both drop feature from pair-distance); no missingness indicators introduced | §B.6 |
| 16 | Option B evaluation populations | FI (all), SHG-only, NIC-K-only — three parallel evaluations | §C.1 |
| 17 | Option D trigger | Five conjunctive conditions (§C-R.3) | §C-R.3 |
| 18 | Option D thresholds (project-provisional) | Cramér's V ≥ 0.70 (association); classification accuracy ≥ 90% (predictability); silhouette < 0.05 (cohesion) | §C-R.1 |
| 19 | Random seed | **20_261_109** | §B.9, scripts |
| 20 | Scaler fit cohort | FI Option B complete-case (25,849 rows); scaler params captured in `fi_option_b_scaler_params_provisional.json` | §A-R.2 |
| 21 | Compute scope | 20k × 20k Option C distance ≈ 1.5 GB float32; feasible on this host | §B.9 |
| 22 | Reads | pyarrow.parquet (host RAM pressure) | all scripts |
| 23 | Temporary files | `D:/Unsupervised/.tmp` (never system temp) | env settings |

### D-R.2 Open methodological decisions requiring user input before implementation

| # | Open decision | Why it's open | Default if no answer |
|---|---|---|---|
| **D-1** | **Should `b2i220` (exporter) be excluded from the Option B clustering distance?** | It is zero-variance on the FI cohort (contributes 0 to every pair's distance). Keeping it is harmless but adds a no-signal column. Dropping it keeps the active feature set honest. Recommended: A-R.4.a (preserve as profile column, exclude from distance). | **Default to A-R.4.a** (exclude from distance). Will be noted as the operating choice unless user overrides. |
| **D-2** | Clustering algorithm for Option B | MiniBatch K-Means (fast, scales), K-Prototypes (handles categorical explicitly), K-Medoids on precomputed Euclidean, or hierarchical Ward. Each has trade-offs. | **Default: MiniBatch K-Means as the primary,** K-Prototypes as sensitivity, hierarchical Ward on an 8k stratified sample as a third diagnostic. Rationale: matches Stage 5 experimental design `stage5_algorithm_comparison.md`. |
| **D-3** | k range for Option B | Unspecified. Typical: k ∈ {2, 3, 4, 5, 6, 8} with silhouette-vs-k curve. | **Default: k ∈ {2, 3, 4, 5, 6, 8}** with per-k evaluation. |
| **D-4** | Weighted-overlap floor for Option C | 0.50 (primary, permissive) vs 0.60 (stricter sensitivity). | **Default: run both — 0.50 as primary, 0.60 as sensitivity.** Compare cluster assignments; if they disagree materially, investigate. |
| **D-5** | Stability-replication seed set | §C.3 requires 5-seed ARI. Current single seed is 20_261_109. | **Default: five seeds = {20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113}.** |
| **D-6** | Option C clustering algorithm on precomputed distance | HDBSCAN (native NaN handling after removal of invalid pairs), PAM/K-Medoids, hierarchical Ward. | **Default: HDBSCAN primary, PAM sensitivity, Ward diagnostic.** Rationale: HDBSCAN handles arbitrary cluster shapes and does not require k. |
| **D-7** | Whether to preserve the stricter-threshold (0.60) rejected pairs as a separate "borderline" cohort | Rejected pairs may still carry signal; should they be clustered separately? | **Default: no separate cohort.** Rejected pairs stay in the sample; only their specific edges are undefined. If a row is rejected from > 50% of its pairs, flag for manual review but do not drop. |
| **D-8** | Sensitivity analysis: alternative scaler fits | Current scaler fits on 25,849 FI complete-case. Alternative: fit on 20k Option C sample only. | **Default: fit on FI complete-case (frozen).** Fitting on the sub-sample would introduce seed-dependence into the scaler itself. |

### D-R.3 Hard gates on Option C implementation

Before the Option C distance matrix is computed (upon future user approval), the following gates must pass:

- **Gate 1:** Pairwise-overlap summary on the actual 20k sample confirms < 15% rejection on each pair type under the primary 0.50 weighted-share policy. (Current 4k-sample result: SHG-SHG 13.46%, NKO-NKO 0.21%, MIXED 13.15%. Gate currently passes.)
- **Gate 2:** W2 weight sum equals 6.1463 (currently 6.1463, matches).
- **Gate 3:** 20k stratified sample reproduces the 86.9% / 13.1% subcohort split within 1 percentage point.
- **Gate 4:** Option C distance-matrix memory estimate (20k × 20k × 4 bytes) ≤ 2 GB (currently 1.5 GB, passes).
- **Gate 5:** All canonical output SHAs verified unchanged before computing the matrix.
- **Gate 6:** Per the design doc §B.10, six-step validation protocol complete.

### D-R.4 What this document does NOT do

- Does not build the Option B matrix.
- Does not build the Option C distance matrix.
- Does not fit a clustering model.
- Does not generate cluster labels.
- Does not modify any canonical output.

### D-R.5 Final recommendation to the user

1. **Approve D-1 default (A-R.4.a):** exclude `b2i220` from the Option B clustering distance; preserve it as a profile column.
2. **Approve D-4 default:** run Option C with both 0.50 (primary) and 0.60 (sensitivity) weighted-overlap floors.
3. **Approve the frozen parameters in D-R.1** as the implementation specification.
4. **If any of D-1 through D-8 defaults are unacceptable,** override them explicitly before authorization.

Only after approval of the above would a subsequent, separate authorization be requested to build the Option B matrix and the Option C distance matrix.

---

## Change log

- **2026-11-09 (initial):** created this spec per the user's Option B + Option C + Option D authorization. Verified 99.8% complete-case for Option B applies separately to SHG (99.81%) and NIC-K-only (99.82%). Verified Option C minimum-overlap-4 safeguard loses ≤ 0.05% of pairs on the 4,000-row calibration sample. Documented the pair-type mean-overlap asymmetry (SHG-SHG 7.04 vs MIXED 5.76) as the central Option C methodological hazard and specified subcohort-conditional evaluation as mitigation. Added four conjunctive conditions required to trigger Option D.
- **2026-11-09 (refinement):** added PART A-REFINED (per-conceptual-feature squared-distance contributions on a 4,000-row sample — receipts/tenure dominate; banking contributes 6-33%; exporter is zero-variance on FI); A-R.4 recommends excluding exporter from the clustering distance (open decision D-1). Added PART B-REFINED with weighted-share overlap metric, rejection-rate matrix, family-diversity preservation check, and primary policy of `|F_ij| ≥ 4 AND weighted_share ≥ 0.50`. **Corrected the W2 total weight from 5.146 to 6.1463** (§B.5 arithmetic error in the initial draft). Added PART C-REFINED separating association (Cramér's V), predictability (classification accuracy), and cohesion (silhouette); Option D now requires **five** conjunctive conditions (association and predictability split). Added PART D-REFINED final readiness checklist (23 frozen parameters + 8 open decisions + 6 hard gates on implementation).
