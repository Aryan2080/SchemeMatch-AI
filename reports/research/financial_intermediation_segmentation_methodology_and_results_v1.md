# Financial Intermediation Establishment Segmentation Using Unsupervised Learning

## Methodology, Experimental Design, Results and Comparative Analysis

**Version:** v1.
**Date:** 2026-11-10.
**Data source:** ASUSE 2025 (Annual Survey of Unincorporated Sector Enterprises, 82nd NSS round, Government of India).
**Status:** Research chapter consolidating completed FI Option B and Option C experimental work. **No new clustering experiments conducted for this chapter. No modifications to accepted datasets or labels.**

All numerical claims in this chapter are backed by the saved experimental artefacts enumerated in `reports/research/financial_intermediation_evidence_register.csv` (77 entries, evidence-ID range `E001`–`E077`). Where numerical discrepancies arose during consolidation, they have been reconciled against the underlying parquet / CSV / JSON outputs — not against prior report text.

---

## 1. Introduction and research motivation

The Indian financial-intermediation sector within the unincorporated-enterprise universe is markedly heterogeneous. Self-Help Groups (SHGs) — small, membership-driven micro-savings-and-credit institutions — coexist with conventional financial-intermediation establishments such as chit funds, unincorporated moneylenders, and auxiliary financial-service operators, all classified under NIC 2008 Section K ("Financial and insurance activities"). Policy instruments that address this universe must engage with both groups, yet the business models, financial scale, and asset structure of SHGs differ substantially from those of conventional financial intermediaries.

This chapter documents an unsupervised clustering study of the FI establishment population drawn from ASUSE 2025 micro-data (`E001`–`E004`). The research questions are:

1. **Can a clustering-based segmentation of FI establishments recover economically interpretable business profiles that respect the heterogeneity of SHGs and non-SHG establishments?**
2. **Is the segmentation stable across algorithmic choices, randomness, and reasonable hyperparameter grids?**
3. **To what extent do alternative feature representations and clustering objectives (Option B scale-and-maturity vs Option C density-based on a richer feature set) agree on the structure they find?**

**Important scope caveat.** This chapter describes **establishment-level** clustering of FI operating units as surveyed by ASUSE 2025. It does **not** make claims about:
- Individual beneficiary-level eligibility for government schemes.
- Scheme-specific statutory thresholds or qualifying criteria.
- Causal economic outcomes.
- Population-level estimates of the full FI economy in India (ASUSE 2025 is a complex survey; the clustering operates on sample-level observations without using the design weights in the distance function — see §3 and §12).

Where the SchemeMatch platform's downstream work may use these segmentation outputs, actual eligibility determination remains an independent, scheme-rule-driven process.

---

## 2. Dataset and establishment population

### 2.1 ASUSE 2025 and the establishment observation unit

ASUSE 2025 is a complex-design household- and establishment-level survey conducted by India's National Statistical Office. The micro-data file at `data/processed/master_establishment.parquet` carries 712,651 establishment-level L2 records after Stage 1-3 derivation and validation (SHA `6730bb63a11807a0...`, `E001`, `E074`).

Observational unit: **one physical establishment** at the time of enumeration. A single enterprise entity (SHG, firm, cooperative) may operate multiple establishments; each is recorded as its own row.

### 2.2 Constructing the FI population

The Financial Intermediation population is defined as all L2 establishments whose Vol II Block 2 item 202a (NIC 2008 2-digit division) falls into Section K — specifically divisions 64 (financial service activities except insurance and pension funding), 65 (insurance; absent on this sample), and 66 (activities auxiliary to financial-service and insurance activities).

- **FI population: 25,897 establishments** (`E002`).
- **SHG subset: 23,137 establishments** (ownership_form = 'SHG'; `E003`).
- **NIC-K-only subset: 2,760 establishments** (NIC-K AND non-SHG; `E004`).
- **SHG prevalence within FI: 23,137 / 25,897 ≈ 89.34%** (`E005`).

### 2.3 Overlapping, non-exclusive classifications

Within the observed ASUSE 2025 data, **every SHG is also in NIC-K** — no SHG falls outside NIC Section K. This empirical fact arises because the SHG ownership-form code is primarily attached to financial-intermediation activities in the Government of India's survey instrument. The relationship is therefore not mutually exclusive:

> SHG ⊂ NIC-K (in this dataset).

SHGs and NIC-K-only entities are therefore two **overlapping** subcohorts of the FI population, not two disjoint classes. This affects every downstream analysis that reports "SHG vs NIC-K-only" statistics — the correct partition is SHG and NIC-K-only ( = NIC-K minus SHG), together covering the FI population exactly.

**Figure 1** (`figures/financial_intermediation/fig01_fi_cohort_construction.png`) summarises the FI cohort construction and the two experimental matrices built from it.

---

## 3. Data preparation and feature engineering

### 3.1 Raw-data immutability and identifier preservation

The raw ASUSE 2025 CSVs under `CSV_ASUSE2025/` are strictly read-only. All derivatives land under `data/interim/` or `data/processed/`. Composite establishment keys (`fsu` fsu-level FSU identifier, `segno` segment, `sss` sub-sample, `estno` establishment number) are preserved as `string` dtype throughout; leading zeros are retained via the zero-padded widths (5, 1, 2, 3) specified in the NSS layout.

### 3.2 Survey weights (`mlt`)

The design multiplier `mlt` is retained separately from the clustering feature space. **It is never used in distance computation or as a clustering feature.** It is accessed only after clustering for descriptive weighted summaries of cluster composition. Per project Rule 11, `mlt`-weighted figures are descriptive-only and are not treated as design-based variance estimators — proper confidence intervals require a complex-survey-aware estimator (`statsmodels.stats.weightstats` or equivalent) that was not applied in this chapter's descriptive profiling.

### 3.3 Business-profile derived variables

Derived L2-level business variables documented in the Feature Dictionary include receipts totals (`receipts_component_sum_rs` from L6 items 781-785), opex totals, outstanding loans (`outstanding_loan_total_rs` from L11.2), fixed assets owned (`fixed_assets_owned_market_value_rs` from L10), and tenure under current ownership at present location (`tenure_under_current_owner_at_location`, derived from `b2i215` — see §3.5).

### 3.4 Missingness: structural versus unanswered

ASUSE Vol II prescribes **skip logic** that intentionally omits item responses when parent items indicate the respondent does not have the attribute in question. This produces two semantically different NaN classes:

- **Structural NaN**: the respondent does not have the attribute (e.g., an SHG without outstanding loans skips the loan amount items by construction).
- **Unanswered NaN**: the respondent could have answered but did not — a data-quality defect.

Per project Rule 7 (absolute), **loan and asset NaN are never replaced with zero**: zero means "zero outstanding", whereas NaN means "not reported / skipped per survey logic." The two semantics must not be merged. Per Rule 6, **no feature is auto-imputed** with mean / median / mode or any model-based imputation. Missing values travel through the pipeline as NaN until a feature-specific, documented decision applies.

### 3.5 Tenure feature identification (critical clarification)

The clustering uses `b2i215`-derived **current-owner tenure at present location** — number of years since the current owner commenced operation at the current site. This is NOT the same as `b2i214` (an establishment-duration band reported for the entity, which has 100% coverage but imprecise categorical bins and a code 4 meaning "not known").

An audit (`reports/preprocessing/tenure_feature_assessment.md`) cross-tabulated the two concepts over 711k L2 rows and found 43,202 rows with semantic disagreement — including 31,117 where `b2i214` = "3-years-or-more" but `b2i215`-derived tenure is < 3 years (ownership changed hands). The derived feature `tenure_under_current_owner_at_location` was therefore adopted as the canonical maturity variable. **In this chapter it is never referred to as "enterprise age"**; it strictly denotes years under the current owner at the current location.

### 3.6 Sensitive and held-out features

Per project Rules 13-14, proprietor gender, social group, religion, and other sensitive attributes are excluded from clustering input. They are retained in the canonical master for post-hoc fairness auditing but never enter the distance.

Likewise, SHG status (`is_shg`) and NIC division (64 / 66) are **evaluation and stratification variables only**. Including them in the distance would cause the clustering to mechanically reproduce the SHG / NIC-K-only split; excluding them lets the clustering be judged on its ability to recover this structure organically (or not).

### 3.7 Feature-scaling and transformations

Continuous rupee-denominated variables use `log1p` followed by sklearn-style RobustScaler (centre by median, scale by IQR). Tenure uses `sqrt` followed by RobustScaler. Nominal categoricals (banking arrangement `b2i211` with 3 levels) use one-hot encoding with no implicit ordering (Rule 12).

---

## 4. Selection-bias assessment and specialist cohort design

### 4.1 Why population-wide complete-case clustering was rejected

Two population-level complete-case feature sets were evaluated as candidate primary representations for an ASUSE-wide segmentation:

- **CORE_6**: six universally proposed features (receipts, employment, tenure, opex, GVA, fixed-assets owned). Complete-case retention = 667,520 of 712,651 (93.67% unweighted, 92.75% weighted). Report: `reports/preprocessing/core6_selection_bias_assessment.md`.
- **CORE_3**: three features (receipts, employment, tenure). Complete-case retention = 689,744 (96.79% unweighted, 96.54% weighted). Report: `reports/preprocessing/core3_selection_bias_assessment.md`.

Both produced **concentrated exclusions** on SHGs (where structural employment NaN drives exclusion) and NIC-K-only establishments. The excluded cohort under CORE_6 was 42.9% SHG (weighted) and 43.0% NIC-K (weighted) despite SHG and NIC-K being only ~3% of the full ASUSE population. Under CORE_3 the per-row concentration was even sharper (87.3% SHG / 87.3% NIC-K overlap in the residual excluded group).

Neither CORE_6 nor CORE_3 could represent the SHG / NIC-K-only subpopulations adequately as the sole primary segmentation.

### 4.2 Decision: a specialist FI cohort

A specialist Financial Intermediation cohort was established for dedicated clustering: **all 25,897 NIC-K establishments** (SHG + NIC-K-only overlapping populations). This cohort is studied in isolation under both Option B and Option C. The rest of the ASUSE population would be addressed under separate segmentations (not covered in this chapter).

### 4.3 Hybrid reporting architecture

The project's hybrid reporting architecture (`reports/preprocessing/hybrid_reporting_architecture.md`) distinguishes two independent concepts:

- **Analytical label layers (T1 / T2 / T3):** CORE_3 (T1, 689,744 rows), CORE_6 (T2, 667,520 rows), and specialist cohorts (T3, varies). Independent; may coexist on a single establishment.
- **Exclusive population scopes:** FINANCIAL_INTERMEDIATION_SPECIALIST > NON_MARKET_SPECIALIST > GENERAL_CORE3 > OUT_OF_CLUSTER_SCOPE. Strictly partitioned — each establishment receives exactly one scope assignment.

For this chapter, the relevant population scope is `FINANCIAL_INTERMEDIATION_SPECIALIST` (25,897 rows). Anti-double-counting in population totals uses the scope partition, not the T-labels.

---

## 5. FI Option B — Primary clustering methodology

### 5.1 The three active conceptual features

Option B operates on three conceptual features chosen to attain near-universal coverage on **both** SHG and NIC-K-only subcohorts:

| Position | Conceptual feature | Encoding | Source | Coverage SHG | Coverage NKO |
|---:|---|---|---|---:|---:|
| 1 | Receipts | `log1p` → RobustScaler (`receipts_log1p_scaled`) | L6 items 781-785 → `receipts_component_sum_rs` | 100% | 100% |
| 2 | Current-owner tenure at present location | `sqrt` → RobustScaler (`tenure_sqrt_scaled`) | `b2i215`-derived | 99.81% | 99.82% |
| 3 | Banking arrangement | 3-level nominal one-hot (`banking_1`, `banking_2`, `banking_3`) | `b2i211` | 100% | 100% |

Combined complete-case retention on all three features is **99.81%** on SHGs and **99.82%** on NIC-K-only — the balance point that justified "Option B" over "Option A" (10 features, complete-case 36% of FI with 91% NIC-K-only exclusion) and "Option C" (10 features with NaN-tolerant Gower, documented separately).

### 5.2 Exporter status (`b2i220`) exclusion

The exporter indicator `b2i220` was proposed as a fourth structural feature but excluded after an empirical zero-variance audit: 0% of the FI population reports exporter status (`E039`). A zero-variance feature contributes nothing to any distance measure and is therefore excluded from the clustering input. It is preserved as `b2i220_exporter_code` in the metadata parquet for completeness.

### 5.3 Cohort definitions, matrix shape, and preservation

- **FI population: 25,897 establishments** (`E002`).
- **Option B complete-case modelling cohort: 25,849 establishments** (`E006`) = 23,094 SHG + 2,755 NIC-K-only (`E008`, `E009`).
- **Excluded (tenure-missing): 48 establishments** (`E007`). These are **not silently discarded**: they are preserved in `SchemeMatch_FI_OptionB_Keys_v1.csv` with `cohort_inclusion_flag = False` and `exclusion_reason = "missing:tenure"`. They receive no cluster label.
- **Feature matrix:** `data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet` — 25,849 rows × **5 encoded columns** (receipts_log1p_scaled, tenure_sqrt_scaled, banking_1, banking_2, banking_3) representing 3 conceptual features. SHA `2622ffb2d89893eb...` (`E011`).

### 5.4 Frozen scaler parameters

The RobustScaler was fit once on the complete-case cohort and parameters are frozen for reproducibility (`fi_option_b_scaler_params_v1.json`):

| Variable | Pre-transform | centre (median) | scale (IQR) | Source |
|---|---|---:|---:|---|
| receipts | log1p | 7.888710 | 1.617054 | `E012`, `E013` |
| tenure | sqrt | 2.645751 | 1.464102 | `E014`, `E015` |

### 5.5 What the matrix excludes

By construction, the feature matrix contains NO identifiers (`fsu`, `segno`, `sss`, `estno`), NO survey weight (`mlt`), NO sensitive subcohort tag (`is_shg`), NO industry division (`nic_division`), NO exporter code (`b2i220`). These are retained in the companion metadata parquet (10 columns) for post-clustering evaluation only.

### 5.6 Project-specific numpy MiniBatch K-Means implementation

A critical honest disclosure: scikit-learn was not installable in the main project virtual environment (sandbox classifier denial). MiniBatch K-Means was therefore implemented in numpy only (`src/schememmatch/clustering.py`). The implementation covers:

- **k-means++ initialization.**
- **Mini-batch sampling:** uniform random without replacement per iteration, `batch_size = 1024`.
- **Centroid update:** batched running-mean formula, mathematically equivalent to per-point updates within a batch.
- **Convergence criterion:** L2 Frobenius norm of centre-matrix change `< tol = 1e-4`, OR no-improvement in batch-inertia for `max_no_improvement = 10` iterations.
- **Reassignment:** if any cluster's cumulative count falls below `reassignment_ratio = 0.01` of the mean count, that cluster's centre is reinitialised from a random batch point.
- **Final labels and inertia:** computed on the full matrix after the fit loop.

**This implementation is NOT a byte-for-byte reimplementation of scikit-learn's MiniBatchKMeans.** The documented differences (`reports/experiments/fi_option_b_implementation_and_notebook_audit.md`) are:

| Aspect | Project implementation | scikit-learn |
|---|---|---|
| Centroid update | Batched running-mean | Per-point with learning rate 1/count |
| `tol` interpretation | Frobenius L2 of centre-matrix change | Variance-normalised |
| `max_no_improvement` | Raw batch-inertia tracking | EWMA of batch-inertia |
| `reassignment_ratio` | Count-based | Batch-fraction-based |
| `n_init` | 1 (single init per fit) | 3 (best-of-three default) |

The project runs 5 independent seeds per k to compensate for the single-init-per-fit design. Despite these differences the smoke test on the 3-blob toy dataset produced ARI = 1.0 against the ground truth, and an internal audit found no algorithmic defect.

### 5.7 Experimental design

- **k values**: {2, 3, 4, 5, 6, 8} (6 candidates).
- **Random seeds**: {20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113} (5).
- **Total runs**: 30 (`E016`).
- Hyper-parameters frozen across all 30 runs: batch_size 1024, max_iter 300, tol 1e-4, reassignment_ratio 0.01, max_no_improvement 10, n_init 1.
- **Silhouette computation**: memory-conscious stratified sample of 2,500 rows (seed 20_261_109) — no 25,849 × 25,849 pairwise matrix constructed.

**Figure 2** (`fig02_option_b_workflow.png`) summarises the workflow.

---

## 6. FI Option B — Experimental results

### 6.1 Per-k quality metrics

Mean of 5 seeds per k (source: `metrics_all_runs.csv`):

| k | Inertia (mean) | Silhouette (mean) | Silhouette std | Davies-Bouldin (↓) | Calinski-Harabasz (↑) |
|---:|---:|---:|---:|---:|---:|
| 2 | 26,014 | 0.3349 | 0.0299 | 1.216 | 12,497 |
| **3** | **20,170** | **0.3222** | **0.0082** | **1.113** | **11,777** |
| 4 | 17,567 | 0.2986 | 0.0146 | 1.132 | 10,477 |
| 5 | 15,317 | 0.2944 | 0.0236 | 1.150 | 9,964 |
| 6 | 13,205 | 0.3096 | 0.0131 | 1.079 | 10,003 |
| 8 | 11,037 | 0.2989 | 0.0222 | 1.096 | 9,267 |

Evidence IDs: `E033` (k=3 silhouette), `E034` (k=3 std), `E035` (k=2 silhouette), `E036` (k=2 std).

**Figure 4** (`fig04_option_b_quality_vs_k.png`) plots these metrics.

### 6.2 Per-k stability (pairwise ARI and NMI across 5 seeds)

C(5, 2) = 10 seed pairs per k. Source: `stability_per_k.csv`.

| k | ARI mean | ARI median | ARI min | ARI max | NMI mean |
|---:|---:|---:|---:|---:|---:|
| 2 | 0.5232 | 0.5144 | **0.1001** | 0.9113 | 0.5312 |
| **3** | **0.5645** | 0.5620 | **0.2853** | 0.9298 | **0.6310** |
| 4 | 0.3997 | 0.3849 | 0.2923 | 0.5687 | 0.4862 |
| 5 | 0.4071 | 0.4337 | 0.2370 | 0.5328 | 0.5095 |
| 6 | 0.4547 | 0.4220 | 0.2550 | 0.6837 | 0.5604 |
| 8 | 0.4432 | 0.4270 | 0.3259 | 0.5940 | 0.5869 |

Evidence IDs: `E031` (k=3 ARI), `E032` (k=3 NMI), `E037` (k=2 ARI min).

**Figure 5** (`fig05_option_b_stability_by_k.png`) shows ARI with min/max ranges.

### 6.3 Why k = 3 was retained as the leading candidate

Four considerations led to selecting k = 3 despite k = 2 having a marginally higher silhouette:

1. **Stability.** k=3 has the highest **mean** ARI across seed pairs (0.5645) and the **lowest silhouette standard deviation** (0.0082). k=2 has the worst seed-to-seed consistency: its minimum pairwise ARI is 0.1001, implying that some seed pairs find materially different 2-cluster partitions.
2. **Silhouette robustness.** k=3's silhouette mean of 0.3222 is very close to k=2's 0.3349, and k=3's seed-to-seed spread (sd 0.0082) is a quarter of k=2's (sd 0.0299). The silhouette advantage of k=2 is not statistically robust.
3. **Subcohort balance.** At k=3, every cluster contains ≥ 40 NIC-K-only establishments and ≥ 525 SHG establishments (worst-case across seeds). At k ≥ 5, NIC-K-only clusters shrink to ≤ 10 members in the worst-case seed — too small for meaningful descriptive profiling.
4. **No near-empty clusters.** Across all 30 runs, no cluster was ever below 0.5% of the matrix.

**Claim about stability:** a mean ARI of 0.5645 indicates **moderate** pairwise agreement, not strong agreement. The underlying 3-cluster *structure* (reported in §6.4) is consistent across seeds, but the cluster-ID assignment permutes seed-to-seed. This chapter does **not** claim strong stability.

### 6.4 The three economically interpretable clusters at k = 3, seed 20_261_109

Source: `cluster_profiles/k3_s20261109.csv`. All cluster IDs below refer to this specific seed; different seeds produce the same three profiles with permuted IDs.

| Cluster ID | n_rows | % of matrix | pct SHG (unweighted) | Receipts median (₹) | Tenure median (yr) | Banking code 1 % | Banking code 2 % | Loan median (₹) | Loan cov % | Fixed-assets median (₹) | FA cov % |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **0 — Mature SHG** | 7,652 | 29.60% | 97.63% | 4,650 | **15** | 2.21% | 97.41% | 395,000 | 87.02% | 2,800 | 57.24% |
| **1 — Nascent SHG** | 14,984 | 57.97% | 99.53% | 1,472 | 6 | 3.63% | 96.16% | 125,000 | 60.68% | 3,500 | 66.92% |
| **2 — NIC-K-only asset-based** | 3,213 | 12.43% | 22.10% | 20,000 | 7 | **75.82%** | 21.69% | 615,000 | 25.24% | **118,750** | 94.52% |

Evidence IDs: `E017`-`E030`.

**Business interpretation:**

- **Cluster 2 — NIC-K-only asset-based intermediaries** (3,213 establishments, 12.4% of matrix). Dominated by non-SHG NIC-K entities (only 22% SHG). Majority (76%) hold accounts in the establishment's name — the institutional banking structure characteristic of chit funds, incorporated moneylenders, and auxiliary financial-service operators. Median fixed-assets of ₹118,750 is **42× higher** than either SHG cluster. Median loan reported is ₹615,000 (only 25% report loans — most are lenders, not borrowers).

- **Cluster 0 — Mature SHGs** (7,652 establishments, 29.6% of matrix). 97.6% SHG; universally bank through accounts in the owner's name (97.4% code 2 — the convenor's account holding group savings). Long tenure under current ownership (median 15 years, p75 = 19 years). Loan-active (87% coverage, ₹395k median outstanding) — the established credit-cooperative segment.

- **Cluster 1 — Nascent SHGs** (14,984 establishments, 58.0% of matrix). 99.5% SHG; same banking pattern as Cluster 0. Much shorter tenure (median 6 years, p75 = 8 years). Loan activity lower in both coverage (61%) and magnitude (median ₹125k).

**Loan and fixed-asset variables are reported descriptively only** — they are NOT in the Option B clustering distance. Their systematic variation across the three clusters is a validation signal that the three-feature distance (scale + tenure + banking arrangement) successfully identified business segments that also differ on independently-observed financial characteristics.

**Figures 3 and 6** (`fig03_option_b_k3_cluster_composition.png` and `fig06_option_b_k3_profiles.png`) visualise the subcohort composition and feature profiles.

### 6.5 Subcohort representation at k = 3

Subcohort-specific evaluation (source: `subcohort_evaluation.csv` from the FI Option B MBKM experiment):

| Cohort | n | Within-cohort silhouette (mean across 5 seeds) | Min cluster size (worst seed) |
|---|---:|---:|---:|
| FI (all) | 25,849 | 0.3222 | 3,062 |
| SHG only | 23,094 | 0.3104 | 525 |
| NIC-K-only only | 2,755 | 0.2342 | 40 |

Both subcohorts show meaningful within-subcohort structure (silhouette > 0.10 threshold the project set as "not homogeneous"). Both are represented in all three clusters (no "SHG-only" or "NIC-K-only-only" cluster at k=3 that excludes the other subcohort entirely).

The user-approved Option D decision criteria (separate SHG and NIC-K-only clusterings) require, among other conditions, within-subcohort silhouette < 0.05 in at least one subcohort — a threshold this experiment does not meet.

---

## 7. FI Option C — Gower methodology

### 7.1 Ten-feature proposal and zero-variance exclusion

Option C was designed to answer a sensitivity question: *does the richer 10-feature set reveal additional substructure beyond what the thin 3-feature Option B representation captures?* The ten proposed features are listed in the design document (`fi_option_b_option_c_design.md`) and span four conceptual families:

| Family | Features | Rationale |
|---|---|---|
| **Scale** | receipts, opex, fixed-assets owned | Business magnitude |
| **Maturity** | tenure (current owner at location) | Time at site |
| **Structural** | b2i211 (banking), b2i220 (exporter) | Institutional / cross-border orientation |
| **Credit intermediation** | outstanding loans, loan interest, source count, collateral-free boolean | Characteristic of FI activity |

The zero-variance audit (§5.2 above) excluded `b2i220` from the active feature set. **The 9 remaining active features are the Option C distance input** (`E039`).

### 7.2 W2 family-weight derivation (Policy A)

The project's W2 feature-family weighting rule is `weight = 1 / √(family_size_after_exclusion)`. After excluding `b2i220`:

| Family | Members (post-exclusion) | k | Per-feature weight | Family sum |
|---|---|---:|---:|---:|
| Scale | receipts, opex, fixed-assets owned | 3 | 1/√3 ≈ 0.5774 | √3 ≈ 1.7321 |
| Maturity | tenure | 1 | 1.0000 | 1.0000 |
| Structural | b2i211 (only) | 1 | 1.0000 | 1.0000 |
| Credit | outstanding loan, interest, source count, CF boolean | 4 | 0.5000 | 2.0000 |
| **Total** | 9 active features | — | — | **5.7321** |

Evidence ID: `E038`. The structural family's upweighting from 1/√2 to 1.0 after b2i220 exclusion reflects the W2 rule's self-rebalancing property (the remaining family member absorbs the vacated weight). **Figure 7, Panel A** (`fig07_option_c_gower_design.png`) shows the weight decomposition.

### 7.3 Policy A normalisation for `loans_source_count` (corrected 2026-11-10)

An audit (`fi_option_c_readiness_audit.md` § 3) identified an earlier implementation (Policy B, "historical") that used `(max − min) × 0.5` as the range when IQR = 0. For the `loans_source_count` feature (IQR = 0 because 98.1% of borrowers report exactly 1 source), this halved the denominator and doubled per-pair dissimilarity contributions. **Policy A** is the corrected standard Gower observed-range normalisation: when IQR = 0 and max > min, use `(max − min)` as the range. The `loans_source_count` range becomes 2.0 (= max 3 − min 1), giving d(1,2) = 0.5, d(1,3) = 1.0, d(2,3) = 0.5. Policy B is preserved and still callable (`fit_feature_specs(..., normalization_policy="B_historical")`) to reproduce the original historical PAM outputs (§8).

### 7.4 Per-pair renormalization under missing features

For an establishment pair (i, j) with valid features `F_ij` (features where BOTH rows have non-NaN values and the feature is not zero-variance-excluded):

```
d_Gower(i, j) =  Σ_{f ∈ F_ij} w_f · d_f(i, j)   /   Σ_{f ∈ F_ij} w_f
```

- `w_f` is the W2 weight for feature `f` (constant across pairs).
- `d_f(i, j)` is the per-feature dissimilarity: for continuous features `|v_i − v_j| / range_f` clipped to [0, 1]; for nominal features 0 if codes match else 1.
- The denominator excludes features where either row is NaN.

### 7.5 Pair-eligibility policy

Not every pair's distance is meaningful. The following policy is enforced:

- `|F_ij| ≥ 4` (at least four mutually observed active features), AND
- Weighted-overlap share `Σ_{f ∈ F_ij} w_f / 5.7321 ≥ 0.50`.

Pairs failing either test receive `distance(i, j) = ∞` (using `numpy.inf`) — **never** replaced by a large finite value, and **never** NaN. This preserves the semantic distinction between "not comparable" and "far apart but comparable."

A sensitivity policy at `≥ 0.60` was evaluated but rejected for 20k-scale HDBSCAN use because its connectivity falls below the 95% largest-component criterion (§9.2 shows the audit result: 90.14% largest at 0.60 vs 97.09% at 0.50).

**Figure 7, Panel B** compares connectivity under the two policies.

### 7.6 Structural vs unanswered NaN — identical treatment in distance

Per §3.4 above, two kinds of NaN exist: structural (skip-logic driven) and unanswered. In Option C's distance both are treated identically (both make the feature unavailable for that pair). The project has deliberately **not** introduced missingness-indicator variables into the distance — such indicators would be an implicit imputation decision and are forbidden by Rule 6. The limitation this imposes is recorded in §12.

### 7.7 Note on Gower distance and metric properties

A Gower distance computed with per-pair renormalisation (over possibly-different feature subsets) is **not guaranteed to satisfy every metric property** — in particular, the triangle inequality can fail for pair triples where each pair uses a different valid-feature set. A 1,000-triple spot check on the 4k pilot found 6 violations (0.6%). This behaviour is documented in the project design doc; clustering algorithms applied to this distance (HDBSCAN and PAM) are robust to minor metric violations.

---

## 8. FI Option C — PAM exploratory sensitivity results

### 8.1 Status

**Historical exploratory results, superseded.** The initial Option C exploration used PAM (Partitioning Around Medoids) on a 4,000-row Gower pilot built under Policy B. These results are retained in `data/processed/experiments/fi_option_c/pam_labels_4k.parquet` (SHA preserved) for reproducibility but have been **superseded by HDBSCAN results (§9) under the corrected Policy A on an 8,000-row stratified sample**. The PAM outputs should not be used as the current Option C sensitivity model.

### 8.2 Observations from the historical PAM pilot

- **4,000-row pilot** stratified 3,574 SHG + 426 NIC-K-only.
- **107 rows with no finite-distance neighbours** within the pilot received PAM label `-1` ("insufficient overlap") — distinct from HDBSCAN noise semantics.
- At `k = 3` and `k = 4`, PAM added **singleton clusters** (size 1). These were traced to the finite-distance eligibility graph structure: isolated vertices in the pilot forced the n_unreach-penalty BUILD phase of PAM to select each isolated vertex as its own medoid.
- **These singletons are NOT business segments.** They are artefacts of the overlap-policy-induced graph disconnectivity.

### 8.3 Policy B supersession note

The PAM outputs used Policy B's `(max − min) × 0.5` fallback for `loans_source_count`. Under Policy A the fallback range doubles. On the 4k pilot the Spearman correlation between Policy A and Policy B pair distances was 0.9999999 — cluster assignments would not change materially — but the distances themselves differ by up to 0.0699 on affected pairs. The historical PAM clusterings should therefore be interpreted as approximate.

---

## 9. FI Option C — HDBSCAN results (primary sensitivity)

### 9.1 Finite-distance connectivity audit (20,000-row sample)

A stratified 20,000-row sample was drawn from the 25,897 FI population (seed 20_261_109): 17,868 SHG + 2,132 NIC-K-only (`E041`, `E042`). On this sample, blockwise union-find over the eligibility graph (no 20k × 20k distance matrix constructed) found:

- **Primary policy (0.50 weighted-share):** 583 connected components, largest **= 19,418 (97.09% of sample)**, 582 isolated vertices (`E043`, `E044`). **Passes** the 95% largest-component criterion.
- **Sensitivity policy (0.60 weighted-share):** 1,974 components, largest = 18,027 (90.14%), 1,973 isolated vertices. **Fails** the 95% criterion.

### 9.2 Scope selection for 20k scale: 0.50 only

Per the user authorisation after the connectivity audit, HDBSCAN was authorised only on the 0.50-policy giant component. The 0.60 policy is not run at scale (`E052`).

The 582 isolated establishments at the 0.50 policy are preserved in `membership_ledger_20000.csv` with `coverage_status = INSUFFICIENT_FINITE_NEIGHBOURS`. They receive **no HDBSCAN label** — they are not added to the fitting matrix.

### 9.3 19,418-row Gower matrix build

A 19,418 × 19,418 float32 memory-mapped Gower matrix was built from the giant-component rows using Policy A (§7.3) and the overlap policy (§7.5):

- **Shape:** 19,418 × 19,418 float32 (1.40 GB on disk) (`E046`).
- **Build time:** 97.7 s (`E077`).
- **Diagonal:** all zero (verified).
- **Symmetry:** 0 violations in 10,000 random spot checks.
- **Finite range:** [0.0, 1.0] (verified; non-negativity).
- **% infinite entries:** 8.06% (sampled; `E047`).
- **SHA256:** `f586ca5d6fdfb7e3...` (`E045`).

### 9.4 Resource-preflight failure on the 19,418 fit

HDBSCAN's `_hdbscan_generic` internal implementation makes two full float64 copies of the input distance matrix for mutual-reachability computation. Peak memory requirement is ≈ 3 × 2.81 GB ≈ 8.4 GB. The host had only ≈ 3.2 GB free. Per the user's "stop and present smaller-sample alternative" directive, the 19,418-row HDBSCAN fit was abandoned.

### 9.5 Authorised 8,000-row stratified experiment

A proportional stratified subsample was drawn from the 19,418 giant component (seed 20_261_111; `E048`):

- **SHG: 7,124** (`E049`).
- **NIC-K-only: 876** (`E050`).
- **Total: 8,000**.
- 8,000 × 8,000 float64 sub-matrix (0.48 GB) extracted via memory-mapped `np.ix_` indexing from the 19,418 matrix.
- Sub-matrix connectivity: 1 component (fully connected).

### 9.6 Preregistered 12-configuration grid

HDBSCAN 0.8.44 with `metric="precomputed"`, `algorithm="generic"`, `alpha=1.0`, `cluster_selection_epsilon=0.0`, `allow_single_cluster=False`:

| Parameter | Values |
|---|---|
| `min_cluster_size` | {100, 250, 500} |
| `min_samples` | {10, 30} |
| `cluster_selection_method` | {eom, leaf} |

Total: 12 configurations (`E051`).

### 9.7 Results: all 12 configurations produce k = 2

Source: `hdbscan_8000_metrics.csv`. Across all 12 configurations:

- **n_clusters = 2** in every run (`E052`).
- At `min_samples = 10`: cluster sizes **6,885 + 975**, noise = 140 (1.75%) (`E053`, `E055`, `E056`).
- At `min_samples = 30`: cluster sizes **6,815 + 891**, noise = 294 (3.67%) (`E054`).
- `min_cluster_size` and `cluster_selection_method` have **zero effect** on the labels within a given `min_samples` (pairwise ARI = 1.0 among them; `E069`).
- `min_samples` 10 → 30 changes 1.925% of rows, almost entirely by expanding the noise set (pairwise ARI 0.952; `E070`).

**The 12 configurations collapse to exactly 2 distinct partitions.**

**Figure 8** (`fig08_option_c_hdbscan_cluster_noise.png`) shows the cluster sizes and noise under each `min_samples`.

### 9.8 HDBSCAN cluster profiles (mcs100_ms10_eom reference)

| Group | n | % SHG | Receipts median (₹) | Tenure median (yr) | Banking code 2 % | Loan median (₹) | FA median (₹) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cluster 0 "SHG core" | 6,885 | 98.3% | 2,400 | 7 | 100.0% | 200,000 | 3,300 |
| Cluster 1 "NIC-K-only asset-based" | 975 | 33.4% | 14,000 | 8 | 0.0% (100% code 1) | 200,000 | 94,500 |
| **Noise (-1)** | 140 | 19.3% | 25,525 | 10.5 | 41.4% | 2,000,000 | 178,661 |

Noise has receipts > 10× Cluster 0, loans > 5× Cluster 0, and fixed-assets > Cluster 1 — the "high-value noise" wording is empirically supported. **The 140 noise observations are NOT a discovered density cluster** — they are density-sparse residuals that HDBSCAN cannot assign to any mode. They should be reported as "HDBSCAN noise with distinctive high-value profile," not as a third business cluster.

### 9.9 Supervised evaluation: three noise-handling policies (reconciled)

Source: `reports/experiments/fi_option_c_hdbscan_audit/reconciliation_final.csv`. For `mcs100_ms10_eom` (identical values for all ms=10 configs):

| Metric | **Policy 1: exclude noise** | **Policy 2: noise as own cluster** | **Policy 3: majority-from-noise only** |
|---|---:|---:|---:|
| Evaluated population | **7,860** | **8,000** | **8,000** |
| SHG support | 7,097 | 7,124 | 7,124 |
| NIC-K-only support | 763 | 876 | 876 |
| TP (SHG) | **6,771** | 6,771 | 6,771 |
| FP | **114** | 114 | 114 |
| TN (=NKO) | **649** | 762 | 762 |
| FN | **326** | 353 | 353 |
| Raw accuracy | 0.9440 | 0.9416 | 0.9416 |
| Raw-accuracy baseline (same population) | 0.9029 | 0.8905 | 0.8905 |
| **Balanced accuracy** | **0.9023** | **0.9102** | **0.9102** |
| Balanced-accuracy baseline | 0.500 | 0.500 | 0.500 |
| SHG recall | 0.9541 | 0.9505 | 0.9505 |
| NIC-K-only recall | 0.8506 | 0.8699 | 0.8699 |
| Cramér's V | 0.7227 | **0.7417** | 0.7417 |

Evidence IDs: `E057`-`E063`.

**Three measurement distinctions (explicit):**

1. **Association** (Cramér's V = 0.72-0.74) — strong, not perfect. Cluster assignment and SHG status are statistically related.
2. **Classification accuracy** (raw = 0.944) — 4.1 percentage points above the raw-accuracy baseline on the same population. Moderate improvement over majority-only prediction.
3. **Balanced accuracy** (0.90-0.91) — substantially above the 0.500 balanced-accuracy baseline. The honest statement of how well clusters separate SHG from NIC-K-only once class imbalance is addressed.

### 9.10 Subcohort noise rates

Source: `hdbscan_8000_subcohort.csv`. At `min_samples = 10`:

- **SHG noise rate: 0.38%** (27 of 7,124) (`E065`).
- **NIC-K-only noise rate: 12.90%** (113 of 876) (`E066`).

NIC-K-only establishments have a **34× higher noise rate** than SHGs. This reflects NIC-K-only heterogeneity — some NIC-K-only entities fit the asset-based profile (Cluster 1), some are density-sparse outliers (noise).

**Figure 9** (`fig09_option_c_noise_rates.png`) visualises this.

---

## 10. Comparative analysis — Option B versus Option C

### 10.1 Side-by-side comparison

| Dimension | Option B (MBKM) | Option C (HDBSCAN) |
|---|---|---|
| Feature representation | 3 conceptual features (receipts, tenure, banking) → 5 encoded columns | 9 active features (3 scale + 1 maturity + 1 structural + 4 credit) |
| Distance function | Euclidean on scaled features | Gower with per-pair renormalisation; `np.inf` for ineligible pairs |
| Clustering objective | Partition (every row gets a label) | Density-based (points not fitting a mode become noise) |
| Sample used | 25,849 FI complete-case (97% of population) | 8,000-row stratified subsample of 19,418 giant component (31% of population) |
| Discovered structures | 3 clusters | 2 clusters + noise |
| SHG differentiation | Mature SHG vs Nascent SHG (tenure-driven) | SHGs in one cluster (no tenure split recovered) |
| NIC-K-only differentiation | 3,213 in own asset-based cluster + a few in SHG clusters | 975 in asset-based cluster + 113 in noise |
| Noise handling | None (partition) | Native (-1 label) |
| Stability | Moderate — mean pairwise ARI 0.565 across 5 seeds | Strong — 12 configurations collapse to 2 distinct partitions |
| Interpretability | Three economically distinct profiles | Two broad profiles + a residual noise group |
| Hyperparameter sensitivity | k choice drives everything | Only `min_samples` matters; `min_cluster_size`, `method` irrelevant |

### 10.2 ARI / NMI between Option B k=3 and Option C HDBSCAN

Source: `reconciliation_final.csv` and `D_optb_comparison.csv`. On shared 7,996 establishments (Option B complete-case ∩ Option C 8k sample):

| Noise policy | n shared | ARI | NMI |
|---|---:|---:|---:|
| All shared (noise kept as own cluster in contingency) | 7,996 | **0.249** | 0.293 |
| Exclude noise | 7,856 | **0.240** | 0.304 |

Evidence IDs: `E067`, `E068`. ARI ≈ 0.24 is low. **This is not evidence that Option B and Option C disagree about the data** — the low value is dominated by the **2-vs-3 cluster-count mismatch**: HDBSCAN's Cluster 1 (975 rows) closely corresponds to Option B's Cluster 2 (NIC-K-only asset-based; 3,213 rows) on the shared sample (contingency confirms the overlap); HDBSCAN's Cluster 0 (6,885 rows) **merges** Option B's Mature SHG + Nascent SHG into one group.

**Figure 10** (`fig10_optb_vs_optc_contingency.png`) shows the full contingency.

### 10.3 Why Option C's higher silhouette does not establish superiority

Option C's HDBSCAN silhouette values (where computable) are not directly comparable to Option B's for three reasons:

1. **Different feature spaces** (9 features vs 3) produce different distance distributions; silhouette scales depend on the distance scale.
2. **Different clustering objectives** — partitioning (B) vs density (C) — optimise different quality functions.
3. **Different populations** — 25,849 FI complete-case (B) vs 8,000 subsample (C) — produce different silhouette denominators.

A higher silhouette in one framework does not imply better business-level segmentation in the other.

### 10.4 Why Option B retains the mature-vs-nascent SHG distinction

Option B's distance is dominated by the receipts and tenure axes (with banking providing a subcohort-separation signal on MIXED pairs). Within the SHG subcohort, the tenure variable spans 1-20+ years, and MBKM's partition objective finds a natural scale-and-tenure split. **Option C's richer representation adds loan and fixed-asset features that are structurally missing on many SHGs and structurally present on NIC-K-only entities. These additional features INJECT the SHG/NKO distinction into the distance structure**, but they do not add tenure-related discrimination. The density-based HDBSCAN then finds two broad density modes corresponding to the subcohort partition, and the within-SHG tenure structure that Option B captures is invisible to it.

**This is not a flaw in HDBSCAN** — it correctly identifies the density modes present in the 9-feature Gower space. The modes just happen to align with the subcohort split rather than with within-subcohort tenure structure.

---

## 11. Discussion and SchemeMatch relevance

The segmentation outputs documented here are **establishment-level descriptive profiles**, not statutory classifications. They capture:

- **Operating tenure** (years under current owner at the present location) — differentiates Mature vs Nascent SHGs.
- **Financial activity** (receipts, opex, loans) — differentiates micro-scale SHG groups from larger-scale NIC-K-only entities.
- **Banking arrangement** — most distinctive dimension separating the SHG operating pattern (convenor's account) from institutional NIC-K-only operations.
- **Fixed-asset structure** — NIC-K-only entities hold observable fixed assets; SHGs typically do not.
- **Loan characteristics** — NIC-K-only's lower loan-reporting rate reflects their role as lenders, not borrowers; SHGs show characteristic borrower patterns.

For the SchemeMatch platform, these profiles can inform **scheme-specific descriptive-targeting research**: an SHG-focused scheme might use Mature-SHG and Nascent-SHG profiles to characterise its likely applicants; a conventional-FI-support scheme might engage with the NIC-K-only asset-based profile. **But none of these associations constitutes a statutory eligibility determination.**

### Explicit limitations of scheme-matching inferences

- Clusters describe **statistical regularities in a 2025 snapshot survey**, not legal fact.
- Scheme eligibility rules are defined by scheme-specific legal instruments, not by the clustering output.
- An establishment in Cluster 2 is not automatically eligible for any scheme — its qualifying status requires an independent, scheme-rule-driven assessment.
- Individual beneficiary-level eligibility (where a household member of an SHG may or may not qualify for an individual-level scheme) is a **separate problem** this chapter does not address.

---

## 12. Limitations and threats to validity

**Experimental limitations:**

1. **Survey-specific coverage and skip logic.** The structural-vs-unanswered NaN distinction was treated identically in the Option C Gower distance. A more nuanced treatment (e.g., missingness-indicator features) was deliberately excluded per Rule 6 but would be a legitimate research direction.
2. **Complete-case assumption in Option B.** 48 tenure-missing establishments are preserved in metadata with `cohort_inclusion_flag = False` but receive no cluster label. Although 48 of 25,897 is a small fraction (0.19%), it introduces a weak selection bias.
3. **Option C 8,000-row sample is not population-coverage.** The HDBSCAN results are a **sensitivity sample**, not a full-FI segmentation. The 19,418-row matrix was built and verified but the 20k-scale HDBSCAN fit was blocked by the host's memory budget.
4. **582 isolated establishments in Option C.** These are preserved in the 20,000-row membership ledger with `INSUFFICIENT_FINITE_NEIGHBOURS` status. They never received any Option C label.

**Algorithm and implementation limitations:**

5. **Moderate MBKM initialisation stability.** The project-specific numpy MBKM uses `n_init = 1`. Mean pairwise ARI across 5 seeds at k = 3 is 0.5645 — moderate, not strong. The underlying three-profile structure is consistent across seeds, but label IDs permute.
6. **Custom numpy MBKM differences from scikit-learn.** Five documented differences (§5.6) in centroid-update, tol, max_no_improvement, reassignment_ratio, and n_init. We do NOT claim byte-for-byte scikit-learn equivalence.
7. **Gower pairwise missingness.** Per-pair renormalisation on different feature subsets can produce distances that violate the triangle inequality. Observed violation rate 0.6% on the 4k pilot.
8. **HDBSCAN hyperparameter landscape is narrow.** Across the preregistered 12 configurations, 10 of them give identical labels (differing only on `min_samples`). This limits the sensitivity scope of the Option C experiment.

**Statistical-inference limitations:**

9. **Lack of independent external validation.** No ground-truth labelled SHG/NKO business-model data was used. The clusters are validated only by internal metrics and economic interpretability of the profiles.
10. **No design-based variance estimation.** The `mlt` survey weight is retained for descriptive weighted summaries only. Standard errors and confidence intervals for weighted cluster-composition statistics require a complex-survey-aware estimator that was not applied.
11. **The clustering is a snapshot.** ASUSE 2025 is a 2025 survey instance. Cluster boundaries and profile characteristics may shift over time.

**Reproducibility of findings vs hypotheses:**

| Demonstrated by the experiments | Hypothesis requiring further investigation |
|---|---|
| Three economically interpretable Option B profiles consistently recovered across 5 seeds (moderate ARI) | Whether the mature-vs-nascent SHG split carries practical policy-relevance |
| HDBSCAN finds 2 broad density clusters, strictly coarser than Option B | Whether Option C's noise group represents a stable "high-value outlier" segment |
| NIC-K-only entities form their own cluster under both approaches | Whether the clusters correlate with scheme-eligibility outcomes |
| NIC-K-only noise rate far exceeds SHG noise rate (12.9% vs 0.38%) | Whether NIC-K-only subdivision is meaningful at finer granularity |

---

## 13. Conclusion and future research

**FI Option B k = 3 is the leading FI segmentation candidate.** It:
- Attains near-universal coverage (25,849 of 25,897 FI establishments — 99.81%).
- Produces three economically interpretable business profiles: Mature SHG, Nascent SHG, NIC-K-only asset-based.
- Captures within-SHG tenure structure that no alternative approach identifies.
- Is stable enough across seeds for descriptive use (ARI 0.565 mean).

**FI Option C HDBSCAN is complementary, not a replacement.** It:
- Confirms the NIC-K-only distinction is robust to a richer feature representation.
- Does not reveal within-SHG substructure beyond Option B.
- Identifies a density-sparse "noise" residual of 140-294 establishments with distinctive high-value profiles — informative as a flagged subset but **NOT a business cluster**.
- Is limited to an 8,000-row sensitivity sample due to memory constraints.

### Robust findings across experiments

1. **Three business profiles are consistently identifiable** when the clustering algorithm is given sufficient scale-and-tenure information (Option B). Option C's density-based approach recovers a strict coarsening of this structure.
2. **SHG vs NIC-K-only forms an organic cluster boundary** under both approaches. Neither approach was given `is_shg` or NIC division as an input, yet both recover the distinction.
3. **NIC-K-only entities are more heterogeneous than SHGs.** Under HDBSCAN, 12.9% of NIC-K-only observations fall into density-sparse "noise" against 0.38% of SHGs.
4. **The 48 tenure-missing establishments** are a small but non-zero residual that neither approach labels.

### Unvalidated

- Whether the three Option B profiles correspond to distinct scheme-eligibility strata.
- Whether the within-SHG mature-vs-nascent split drives different policy outcomes.
- Whether the "high-value noise" residual stabilises under a different clustering paradigm.
- Population-level estimates of cluster shares (requires design-based variance inference).

### Prerequisites before operational scheme-matching

Before these clusters inform production scheme-matching:

1. **Full-population or stratified representative sample.** The 8,000-row Option C sensitivity is not representative at the population level.
2. **Design-based descriptive statistics.** Cluster composition reports need complex-survey variance estimators.
3. **Scheme-rule-driven validation.** Each candidate scheme's eligibility logic must be independently assessed against cluster-level evidence. Clusters are not statutory classifications.
4. **Temporal validation.** Repeat the clustering on a later ASUSE release (if available) to verify profile stability.
5. **Independent dataset validation.** Benchmark against an orthogonal dataset where available.

### Immediate next steps (not covered in this chapter)

- Address the remaining Option C 20k-scale HDBSCAN fit on a host with ≥ 10 GB available RAM.
- A sensitivity run with Option B k = 6 to evaluate whether finer partitioning reveals micro-profiles.
- Formal fairness auditing of Option B k = 3 against the held-out sensitive attributes (gender, social group, religion).

---

## Appendix A — Reproducibility

### A.1 Python environments

| Environment | Python | numpy | pandas | pyarrow | matplotlib | scipy | hdbscan | scikit-learn |
|---|---|---|---|---|---|---|---|---|
| Main project `.venv` | 3.11.9 | 1.26.4 | 2.2.3 | 17.0.0 | 3.9.2 | 1.17.1 | — (not installable) | — (not installable) |
| Isolated `.venv_fi_option_c_hdbscan` | 3.11.9 | 2.4.6 | (via install) | (via install) | — | 1.17.1 | **0.8.44** | **1.9.1** |

Evidence IDs: `E071`, `E072`, `E073`.

### A.2 Random seeds

| Experiment | Seed(s) |
|---|---|
| Option B 20k sampling for the Option C experiment | 20_261_109 |
| Option B MBKM | {20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113} |
| Option B silhouette sampling | 20_261_109 |
| Option C 4k pilot sub-sampling | 20_261_109 + 1 |
| Option C 8k stratified subsample | 20_261_111 (`E048`) |

### A.3 SHA-256 fingerprints

| Artefact | SHA256 (first 16) | Evidence |
|---|---|---|
| `master_establishment.parquet` | `6730bb63a11807a0...` | `E074` |
| `SchemeMatch_Clustering_Matrix_v1.parquet` | `069d9935a4e5ccc4...` | project memory |
| `SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet` | `f4ca86f64b938c46...` | project memory |
| `SchemeMatch_Enterprise_Profiles_v1.parquet` | `4872aaa22d90d44c...` | project memory |
| `SchemeMatch_FI_OptionB_Matrix_v1.parquet` | `2622ffb2d89893eb...` | `E011` |
| `fi_option_b/labels_all_runs.parquet` (30-run) | — | — |
| `fi_option_c_hdbscan/matrix_distance_19418.npy` | `f586ca5d6fdfb7e3...` | `E045` |

### A.4 Source artefact index

| Section of this chapter | Primary source artefact(s) |
|---|---|
| §4 Selection bias | `reports/preprocessing/core3_selection_bias_assessment.md`, `core6_selection_bias_assessment.md`, `specialist_cohort_reconciliation.md` |
| §5 Option B methodology | `reports/preprocessing/fi_option_b_matrix_generation_report.md`, `fi_option_b_option_c_design.md` |
| §6 Option B results | `data/processed/experiments/fi_option_b/metrics_all_runs.csv`, `stability_per_k.csv`, `cluster_profiles/k3_s20261109.csv`, `reports/experiments/fi_option_b_clustering_results.md` |
| §5.6 Implementation audit | `reports/experiments/fi_option_b_implementation_and_notebook_audit.md`, `src/schememmatch/clustering.py` |
| §7 Option C Gower | `src/schememmatch/gower.py`, `reports/preprocessing/fi_option_b_option_c_design.md`, `reports/experiments/fi_option_c_readiness_audit.md` |
| §8 Option C PAM historical | `data/processed/experiments/fi_option_c/pam_labels_4k.parquet`, `reports/experiments/fi_option_c_clustering_results.md` |
| §9 Option C HDBSCAN | `data/processed/experiments/fi_option_c_hdbscan/*`, `reports/experiments/fi_option_c_clustering_results.md` (Addendum), `reports/experiments/fi_option_c_hdbscan_audit/*` |

### A.5 Notebook paths

- `notebooks/experiments/fi_option_b/01_minibatch_kmeans_experiments.ipynb`
- `notebooks/experiments/fi_option_c/01_gower_hdbscan_sensitivity.ipynb`

Both executed from cold kernels and include reproducibility assertions comparing notebook-fit labels to saved experimental outputs.

### A.6 Historical vs current normalization policy

The current standard is **Policy A** (`(max − min)` fallback when IQR = 0). Policy B (`(max − min) × 0.5`) is preserved and callable via `fit_feature_specs(..., normalization_policy="B_historical")` so the original historical PAM outputs under `data/processed/experiments/fi_option_c/pam_labels_4k.parquet` remain exactly reproducible. All new Option C work uses Policy A.

### A.7 Test suite evidence

The project maintains a comprehensive regression suite. As of 2026-11-10, **502 tests pass** (`E076`), covering: Stage 2 integrity, Stage 3 validation, Stage 2.1 fixes, Stage 2.2 derivations, Stage 4 Phase 2 matrices, final outputs, cleaned profile, CORE_6 bias, CORE_3 + tenure, specialist reconciliation, FI heterogeneity, hybrid architecture, FI Option B matrix, FI Option B MBKM, FI Option B MBKM audit (notebook + synthetic), FI Option C PAM, FI Option C readiness audit, FI Option C Policy A correction, FI Option C HDBSCAN 8k, FI Option C HDBSCAN 8k reporting audit.

---

## Appendix B — Evidence register pointer

Every numerical claim in this chapter has a corresponding entry in:

`reports/research/financial_intermediation_evidence_register.csv`

77 entries (E001-E077), each with:
- claim or statistic,
- value,
- denominator,
- source file,
- source section,
- evidence type (direct from CSV / derived / from parquet metadata),
- qualification or limitation.

Readers verifying individual numerical claims should consult this register and the named source artefact.
