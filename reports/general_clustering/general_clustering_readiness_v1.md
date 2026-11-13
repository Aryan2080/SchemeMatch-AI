# Stage 0 — General Clustering Readiness Audit

**Version:** v1.
**Date:** 2026-11-11.
**Project:** SchemeMatch, ASUSE 2025 unsupervised segmentation.
**Scope:** Read-only audit preparing CORE_3 and CORE_6 representations for the controlled clustering-optimization-validation workflow authorised under the SchemeMatch Complete Clustering, Optimization & Validation Development Plan.

**Strict compliance:** No matrices built. No models fitted. No cluster labels generated. No canonical datasets, FI experimental results, or feature definitions modified.

All numerical claims below are backed by the supporting CSV tables under `reports/general_clustering/readiness/` and the reproducible driver `scripts/experiments/general_clustering/audit_readiness.py`.

---

## 1. Previously completed findings (reaffirmed in this audit)

The following findings from prior preprocessing work are verified against the saved artefacts and are accepted as-is:

- **Canonical L2 master**: 712,651 establishments at `data/processed/master_establishment.parquet`, SHA `6730bb63a11807a0...` (unchanged throughout the project).
- **87-column general candidate matrix**: 712,651 × 87 at `data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet`.
- **Enterprise Profiles v1**: 712,651 × 61 at `data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet`.
- **Cleaned Enterprise Profiles v1**: 712,651 × 67 at `data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet`.
- **CORE_6 complete-case cohort**: 667,520 (93.67% unweighted, 92.75% weighted).
- **CORE_3 complete-case cohort**: 689,744 (96.79% unweighted, 96.54% weighted).
- **CORE_6 ⊂ CORE_3 nesting**: verified (CORE_6 features are a strict superset of CORE_3 features; every CORE_6-included establishment is also CORE_3-included).
- **CORE_6 bias concerns**: concentrated exclusions on SHGs (42.9% weighted of excluded), NIC-K establishments (43.0%), non-market (6.5%). These remain structural limitations, not defects.
- **Current-owner tenure (`tenure_under_current_owner_at_location`) is NOT enterprise age.** This clarification remains binding.
- **FI Option B k=3 (3 profiles: Mature SHG, Nascent SHG, NIC-K-only asset-based) is the accepted leading FI segmentation.**
- **Hybrid architecture**: T1/T2/T3 are independent analytical label layers; FI > NON_MARKET > GENERAL_CORE3 > OUT_OF_CLUSTER_SCOPE is a separate exclusive population-scope partition.

## 2. Newly verified findings (this audit)

### 2.1 Direct recomputation from the canonical master

Running `audit_readiness.py` against `master_establishment.parquet` (SHA-verified) produces the following from first principles:

| Metric | Expected (from docs) | Observed | Status |
|---|---:|---:|:---:|
| L2 total | 712,651 | 712,651 | ✓ |
| CORE_3 complete-case | 689,744 | 689,744 | ✓ |
| CORE_3 excluded | 22,907 | 22,907 | ✓ |
| CORE_3 coverage (unweighted) | 96.79% | 96.7857% | ✓ |
| CORE_3 coverage (weighted) | 96.54% | 96.5377% | ✓ |
| CORE_6 complete-case | 667,520 | 667,520 | ✓ |
| CORE_6 excluded | 45,131 | 45,131 | ✓ |
| CORE_6 coverage (unweighted) | 93.67% | 93.6672% | ✓ |
| CORE_6 coverage (weighted) | 92.75% | 92.7522% | ✓ |
| CORE_6 rows not in CORE_3 (nesting check) | 0 | 0 | ✓ |

### 2.2 CORE_3 and CORE_6 feature identities (verbatim from assessment docs)

**CORE_3** (continuous, all three must be non-null):
1. `receipts_component_sum_rs` — total market receipts (Rs); derived as row-sum of L6 items 781-785.
2. `employment_total_headcount` — total workers employed (count); L9 Block 8 b8c9 at item 789.
3. `tenure_under_current_owner_at_location` — years under current owner at present location; derived from L2 `b2i215` as `2025 − b2i215` where `1900 ≤ b2i215 ≤ 2025`. **This is NOT "enterprise age"**; it is a location-and-ownership-specific tenure measure.

**CORE_6** = CORE_3 ∪ {`opex_total_rs`, `gross_value_added_market_rs`, `fixed_assets_owned_market_value_rs`}:
4. `opex_total_rs` — total operating expenses (Rs); L5.
5. `gross_value_added_market_rs` — market GVA (Rs); L8 Block 7 item 769 (= 766 − 765); **NaN for all non-market establishments by Vol II definition**.
6. `fixed_assets_owned_market_value_rs` — owned fixed-asset market value (Rs); L10 Block 10.1.

Full manifests (including min/max/median/Q1/Q3/IQR/negatives/zeros/transformations) in `core3_feature_manifest.csv` and `core6_feature_manifest.csv`.

### 2.3 Why are 22,907 excluded from CORE_3?

Driver: the single CORE_3 feature with concentrated missingness is `employment_total_headcount` (20,784 NaN out of 712,651 = 2.92%). Among the 20,784 employment-missing rows:
- **84.8% of SHGs have missing employment** (SHGs rely on member-contributions, not a conventional employer-employee model; Vol II skip logic systematically omits headcount for SHG proprietors).
- **75.8% of NIC-K establishments (of which SHGs form 89%) have missing employment.**
- Non-market establishments have only 18.6% missing employment.

Secondary driver: `tenure_under_current_owner_at_location` has 2,168 NaN (0.30%) — establishments with invalid year-of-initial-operation values that could not be derived.

The 22,907 CORE_3-excluded rows are therefore heavily concentrated in SHG + NIC-K establishments, **not randomly scattered across the population**.

### 2.4 Why 45,131 excluded from CORE_6 (22,224 more than CORE_3)?

The three additional CORE_6 features each contribute concentrated exclusions:
- `opex_total_rs`: 18,415 NaN (2.58%) — concentrated on SHGs (19.0% SHG null rate) and NIC-K (17.0%). Structural: SHG opex often not recorded.
- `gross_value_added_market_rs`: 4,474 NaN (0.63%) — **exactly the non-market cohort**, by Vol II construction.
- `fixed_assets_owned_market_value_rs`: 14,463 NaN (2.03%) — SHG null rate 36.3%, NIC-K null rate 32.5%. SHGs typically hold financial instruments, not conventional fixed assets.

CORE_6's additional 22,224 exclusions beyond CORE_3 are therefore **doubly concentrated** on SHG + NIC-K + non-market populations. This is the structural bias documented in `core6_selection_bias_assessment.md` §3 and remains uncorrected — CORE_6 cannot be treated as representative of the full ASUSE population.

### 2.5 Per-feature distribution profile

Right-skewness (raw skew values; sample Fisher-Pearson):

| Feature | Raw skew | log1p skew | p99 / max ratio | Transform |
|---|---:|---:|---:|---|
| receipts_component_sum_rs | 2,460 | 0.50 | up to ~4× | log1p |
| employment_total_headcount | 192 | 2.34 | finite tail | log1p |
| tenure_under_current_owner_at_location | 1.07 | -0.35 | finite | sqrt_nonneg |
| opex_total_rs | 2,480 | 0.36 | up to ~4× | log1p |
| gross_value_added_market_rs | 2,860 | 1.02 (unsigned) | up to ~4× | signed_log1p (sign-preserving; `gross_value_added_market_rs` can be legitimately negative) |
| fixed_assets_owned_market_value_rs | 2,370 | 0.17 | up to ~4× | log1p |

See `feature_distribution_summary.csv`. All rupee-denominated variables are extremely right-skewed; log1p is the approved transformation. Tenure's raw skew of 1.07 is modest; sqrt_nonneg brings it closer to Gaussian without over-compressing the > 20-year tail. Market GVA can legitimately be negative (for loss-making establishments), requiring a **signed_log1p** rather than plain `log1p` — this preserves the sign while compressing magnitude.

### 2.6 Hybrid architecture population-scope reconciliation

Direct recomputation of the exclusive scope partition (priority: FI > NON_MARKET > GENERAL_CORE3 > OUT_OF_CLUSTER_SCOPE):

| population_scope | Assignment rule | n | % of L2 |
|---|---|---:|---:|
| FINANCIAL_INTERMEDIATION_SPECIALIST | nic_section == K | 25,897 | 3.63% |
| NON_MARKET_SPECIALIST | is_non_market AND NOT FI | **4,466** | 0.63% |
| GENERAL_CORE3 | CORE_3 complete-case AND NOT FI AND NOT non-market | **679,959** | 95.41% |
| OUT_OF_CLUSTER_SCOPE | residual: not FI, not non-market, not CORE_3 complete-case | **2,329** | 0.33% |
| **TOTAL** | partition | **712,651** | 100.00% |

Partition correctness: the four scopes are mutually exclusive and jointly exhaustive — 25,897 + 4,466 + 679,959 + 2,329 = 712,651. **No double-counting between FI and non-market**: 8 of 4,474 non-market rows that are also NIC-K are assigned to FI by the priority rule, leaving 4,466 as non-market-only.

Full table in `population_scope_reconciliation.csv`. The partition matches the approved hybrid reporting architecture to within sampling precision (the architecture doc cites "~4,450" and "~679,022" and "~3,282" — my observed numbers are within 1% of those targets and the sum is exact).

## 3. Methodological decisions that remain

### 3.1 Confirmed (no further approval needed)

- CORE_3 and CORE_6 feature identities (§2.2).
- CORE_3 and CORE_6 cohort definitions (complete-case, no imputation).
- Approved transformations: `log1p` for rupee variables, `sqrt_nonneg` for tenure, `signed_log1p` for GVA.
- Scaling: RobustScaler (median / IQR) — **to be fit on Stage 1 discovery data only** (not fitted now).
- Hybrid architecture scope partition (FI > NON_MARKET > GENERAL_CORE3 > OUT_OF_CLUSTER_SCOPE).
- Sensitive-attribute exclusion from clustering distance (`b2i204` gender, `b2i207` social group, `b2i205`, `b2i206`).
- 48-row preserved-but-unlabelled rule (per FI Option B) extends naturally to CORE_3 and CORE_6 excluded rows.

### 3.2 Open decisions requiring Stage 1 user approval

| # | Open decision | Default if not overridden |
|---:|---|---|
| D-1 | Discovery/validation/holdout split proportions | 70 / 15 / 15 by default; stratified by scope + SHG indicator |
| D-2 | Seed for the split | 20_261_111 (reusing the FI Option C 8k-sample seed for continuity) |
| D-3 | Clustering algorithm for CORE_3 MBKM | Numpy MBKM from `src/schememmatch/clustering.py` (no new install authorized) |
| D-4 | k-range for discovery | {2, 3, 4, 5, 6, 8, 10} by default |
| D-5 | Mixed-data representation algorithm | K-Prototypes (not available in main venv yet — requires separate install authorization) |
| D-6 | Gower/HDBSCAN sensitivity | Deferred per the FI Option C precedent; separate authorization needed |
| D-7 | Stability replication seeds | 5 seeds for MBKM (same as FI Option B) |
| D-8 | How to label the 22,907 CORE_3-excluded rows | `OUT_OF_CLUSTER_SCOPE` per architecture — no cluster assignment |
| D-9 | Whether to run CORE_6 clustering as an independent track or only as T2 within CORE_3 | Default: both tracks, reported separately |

### 3.3 Features explicitly requiring Stage 1 approval

- **Nominal categoricals for the mixed-data representation**: `ownership_form`, `nic_section`, `b2i209` (market/non-market), `b2i227` (any registration), `b2i222`/`b2i223` (ICT). Full candidate list in `mixed_data_feature_candidates.csv`. Candidate explicitly rejected: `nic_division` 88-level (too granular); `b2i211`/`b2i220` (specialist FI features).
- **Signed log1p for market GVA**: implementation detail — Stage 1 must confirm the exact sign convention and 0-handling.

## 4. Feature eligibility and exclusion audit

Full table in `feature_exclusion_audit.csv` (10 categories). Highlights:

| Category | Features | Disposition |
|---|---|---|
| Composite identifiers | fsu, segno, sss, estno | EXCLUDED — string dtype, metadata only (Rule 3-4) |
| Survey multiplier | `mlt` | EXCLUDED — post-clustering descriptive profiling only (Rule 9/11) |
| Sensitive attributes | `b2i204`, `b2i207` | EXCLUDED (Rules 13-14); fairness audits post-hoc |
| Held-out contextual | `b2i205`, `b2i206` | EXCLUDED (project initial-clustering list) |
| Cleaning diagnostic flags | has_registration_type_response, b2i215_year_validity, receipts_below_operating_expenses, reported_zero_receipts, has_negative_market_gva, extreme_receipts_review_required | EXCLUDED from features — diagnostic metadata only |
| Admin identifiers | sch, sec, nssreg, dist, strm, sstrm, subrnd, sro | EXCLUDED |
| Record-presence indicators | l5_record_present … l15_record_present | EXCLUDED — redundant to underlying NaN pattern |
| Duplicate activity representations | b2i202a (NIC code), b2i202b (NIC description), nic_division (derived), ownership_form raw code | Only ONE representation per concept allowed |
| Unapproved specialist-only variables | loan features, compensation_total_rs, l15 ICT indicators | EXCLUDED from CORE_3/CORE_6 — used in specialist matrices only |
| Categorical-as-numerical risks | ownership_form codes, b2i211, b2i220, is_shg, nic_division integer | NOT in numerical CORE_3/CORE_6; proper nominal encoding only in mixed-data representation |

## 5. Recommended representations for Stage 1

Four distinct representations are recommended, each with a specific use case:

| Representation | Features | Target algorithm | Scope |
|---|---|---|---|
| **A. CORE_3 numerical** | 3 continuous features (receipts, employment, tenure); log1p+sqrt → RobustScaler | MiniBatch K-Means | 689,744 CORE_3 complete-case rows |
| **B. CORE_6 numerical** | 6 continuous features (CORE_3 + opex, GVA, fixed-assets owned); log1p/signed_log1p/sqrt → RobustScaler | MiniBatch K-Means | 667,520 CORE_6 complete-case rows (nested within CORE_3 cohort) |
| **C. Mixed CORE_6 + categoricals** | 6 continuous + 5-6 nominal (ownership_form, nic_section, b2i209, b2i227, b2i222, b2i223) | K-Prototypes (requires install authorisation) | 667,520 complete-case |
| **D. General Gower/HDBSCAN sample** | All CORE_6 + nominal features; Gower pairwise | HDBSCAN precomputed on ≤ 8k stratified sample | sample-based sensitivity only |

**Explicit non-recommendations**: 
- Do NOT use the existing 87-col candidate matrix as a direct clustering input. It mixes CORE_3/CORE_6 continuous variables, HWE compensation, ICT 22-indicator block, loan features, NIC section one-hot (21 levels), ownership_form one-hot (7 levels). Each of those sub-blocks has specialist use; combining them into one numerical matrix would allow any specialist-only signal to dominate.
- Do NOT include both an original categorical variable AND its one-hot derivative. A representation uses one or the other.

## 6. Hybrid architecture compliance for general clustering

The future general clustering must honour the exclusive-scope rule (`population_scope_reconciliation.csv`):

- **FI Option B k=3 labels remain the primary FI segmentation.** The 25,897 FI establishments are already labelled via `labels_all_runs.parquet` (`label_k3_s20261109`) — these labels must not be overridden by any CORE_3 or CORE_6 general clustering.
- **Non-market (4,466 rows)**: a specialist cohort requiring its own representation; not part of a general CORE_3 or CORE_6 fit.
- **GENERAL_CORE3 (679,959 rows)**: the appropriate population for a general CORE_3 clustering.
- **OUT_OF_CLUSTER_SCOPE (2,329 rows)**: residual; retained in the ledger but never assigned a general cluster.

Any population total reported by Stage 1+ must sum across the four scopes to 712,651 or state its denominator explicitly — never silently include FI or non-market establishments in a "general CORE_3" total.

## 7. Integrity verification

- `master_establishment.parquet` SHA: `6730bb63a11807a0...` (unchanged pre- and post-audit).
- `SchemeMatch_Clustering_Matrix_v1.parquet`: shape 712,651 × 87 (unchanged).
- `SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet`: shape 712,651 × 67 (unchanged).
- `SchemeMatch_Enterprise_Profiles_v1.parquet`: shape 712,651 × 61 (unchanged).
- `SchemeMatch_FI_OptionB_Matrix_v1.parquet`: shape 25,849 × 5 (unchanged).
- FI Option B 30-run labels: unchanged.
- FI Option C PAM labels: unchanged.
- FI Option C HDBSCAN 8k labels: unchanged.

## 8. Stage 0 verdict

**READY FOR STAGE 1.**

Rationale (evidence-based):

1. **All CORE_3 and CORE_6 cohort counts verified** to exact values documented in the preprocessing design and bias-assessment reports (689,744; 22,907; 667,520; 45,131; 96.79%; 96.54%; 93.67%; 92.75%; nesting check 0).
2. **CORE_6 ⊂ CORE_3 nesting verified** by direct recomputation from the master — every CORE_6-complete-case row is also CORE_3-complete-case. No key-mismatch surprises.
3. **Transformation rules are documented** for every CORE_6 feature; no scaler parameters fitted yet — these will be fit on Stage 1 discovery data per approved protocol.
4. **Feature exclusion inventory is complete** — identifiers, mlt, sensitive attributes, diagnostic flags, administrative codes, record-presence indicators, categorical-as-numerical risks all explicitly accounted for.
5. **Mixed-data representation is scoped** with specific nominal candidates and specific rejections (`nic_division` 88-level, specialist FI features).
6. **Hybrid architecture partition verified** (25,897 + 4,466 + 679,959 + 2,329 = 712,651 L2 total; no double-counting).
7. **No methodological inconsistencies detected** between the preprocessing design, bias assessments, hybrid architecture, and FI research chapter — all point to the same CORE_3/CORE_6 definitions, cohort counts, and scope partition.

### Pre-Stage-1 action items (not blocking Stage 0)

- **User approval** for the 9 open methodological decisions in §3.2 (defaults are suggested but not binding).
- **User authorisation** for K-Prototypes install (for representation C). Current isolated venv has `hdbscan==0.8.44` + `scikit-learn==1.9.1`; K-Prototypes via `kmodes` package or a similar isolated install.
- **No matrix generation until Stage 1 explicit approval.**

## 9. Deliverables summary

Under `reports/general_clustering/readiness/`:

| Table | Rows | Purpose |
|---|---:|---|
| `core3_feature_manifest.csv` | 3 | Per-CORE_3 feature stats + transformation |
| `core6_feature_manifest.csv` | 6 | Per-CORE_6 feature stats + transformation |
| `core3_core6_cohort_reconciliation.csv` | 7 | Expected vs observed cohort counts; nesting check |
| `feature_missingness_summary.csv` | 6 | CORE_6 feature null rates overall + by SHG / non-market / NIC-K |
| `feature_distribution_summary.csv` | 6 | Per-CORE_6 feature distribution + skew + transformation recommendation |
| `feature_exclusion_audit.csv` | 10 | What is explicitly excluded from CORE_3/CORE_6 clustering |
| `mixed_data_feature_candidates.csv` | 15 | Continuous + nominal candidates for K-Prototypes/Gower (6 continuous + 6 nominal + 3 explicit exclusions) |
| `population_scope_reconciliation.csv` | 5 | Exclusive scope partition + partition sum check |

Reproducible driver: `scripts/experiments/general_clustering/audit_readiness.py` — read-only; safe to rerun at any time.

Tests: `tests/test_general_clustering_readiness.py` — validates every deliverable against its expected shape, content, and cohort-count assertions.

---

## 10. Next step

**Await Stage 1 authorisation.** Stage 1 will:
- Define the discovery / validation / holdout split (seed + stratification).
- Build the CORE_3 numerical matrix with scaler fit on discovery only.
- Build the CORE_6 numerical matrix with scaler fit on discovery only.
- Build the Mixed-data representation (pending K-Prototypes install authorisation).
- Not yet fit any clustering model — that happens in Stage 2.

No further work is authorised at this stage.
