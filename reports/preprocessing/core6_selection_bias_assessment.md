# CORE_6 Selection-Bias Assessment

**Date (local):** 2026-11-09.
**Status:** **Read-only assessment.**

### Change log

- **2026-11-09 (Part D clarification):** added "Reading guide" box to §3.1 distinguishing WITHIN-cohort percentage from percentage-point gap. No numerical values changed.
- **2026-11-09 (Part A correction):** corrected CORE_3 coverage estimate in §6.1 and §6.5 from 710,483 (99.70%) to **689,744 (96.79%)**. The earlier 710,483 estimate reflected the coverage of b2i215-derived tenure alone and failed to account for 20,784 NaN in `employment_total_headcount` on the canonical master. The 710,483 / 99.70% figures remain correct in `stage4_phase2_validation.md` and `tenure_feature_assessment.md` where they explicitly refer to tenure-only coverage. See `specialist_cohort_reconciliation.md` and `core3_selection_bias_assessment.md` for the full corrected analysis.
 No dataset, feature definition, candidate matrix, or preprocessing design has been modified. No matrix generated. No clustering fitted.
**Source (unchanged):** `data/processed/master_establishment.parquet` — SHA `6730bb63a11807a0...`.

**Supporting CSVs** under `reports/preprocessing/selection_bias/`:
- `cohort_counts.csv`
- `weighted_coverage.csv`
- `categorical_comparison.csv` (131 level-rows across 13 variables)
- `numerical_comparison.csv` (3 variables)
- `per_variable_verdict.csv` (16 variables)

---

## 1. Cohort definition (from `updated_preprocessing_design_v1.md` §2.1)

**CORE_6 features (verbatim, not redefined):**

1. `opex_total_rs`
2. `receipts_component_sum_rs`
3. `gross_value_added_market_rs`
4. `employment_total_headcount`
5. `fixed_assets_owned_market_value_rs`
6. `tenure_under_current_owner_at_location`

**Cohorts:**

| Cohort | Rule | n | % of L2 |
|---|---|---:|---:|
| Included | All 6 CORE_6 features non-null | **667,520** | 93.67% |
| Excluded | ≥ 1 CORE_6 feature null | **45,131** | 6.33% |
| **TOTAL** | — | **712,651** | 100.00% |

Row counts reconcile exactly to L2.

### Per-feature NaN diagnostic (which feature drives exclusion?)

| CORE_6 feature | NaN count | % L2 |
|---|---:|---:|
| `opex_total_rs` | 18,415 | 2.58% |
| `fixed_assets_owned_market_value_rs` | 13,462 | 1.89% |
| `gross_value_added_market_rs` | 4,474 | 0.63% (entire non-market cohort) |
| `tenure_under_current_owner_at_location` | 2,168 | 0.30% |
| `employment_total_headcount` | 0 | 0.00% |
| `receipts_component_sum_rs` | 0 | 0.00% |

Overlap matters — the 45,131 excluded rows are the union of these NaN patterns, not the sum.

---

## 2. Weighted coverage (`mlt`)

| Measure | Value |
|---|---:|
| sum(`mlt`) total | 735,041,923 |
| sum(`mlt`) included | 681,750,687 |
| sum(`mlt`) excluded | 53,291,236 |
| Included weighted share | **92.75%** |
| Excluded weighted share | **7.25%** |

**Note on interpretation:** `mlt`-weighted shares are *descriptive-only* estimates of population-level quantities. They are **not design-based variance estimators** and should not be reported with confidence intervals that ignore stratification and FSU clustering (Rule 11). The excluded cohort is slightly over-represented in weighted terms (7.25% weighted vs 6.33% rows), indicating that excluded establishments carry a modestly higher average multiplier.

---

## 3. Per-variable comparison

Thirteen categorical/binary variables and three numerical variables, all **not in CORE_6**, each >= 95% observed on the raw master (so the comparison is not itself distorted by CORE_6 missingness).

### Material-threshold rules

- Categorical/binary: maximum absolute gap in weighted shares across levels > **5 percentage points** → **MATERIAL**; 1-5 pp → minor; < 1 pp → negligible.
- Numerical: absolute weighted Cohen's d > **0.20** → MATERIAL; 0.10-0.20 → minor; < 0.10 → negligible.
- We deliberately avoid reporting p-values alone because at n = 712,651 almost every gap is statistically "significant"; effect-size thresholds are the honest measure of practical materiality.

### Headline verdict table (16 variables)

| Variable | Kind | Max absolute weighted gap (pp) / Cohen's d | Verdict |
|---|---|---:|---|
| `ownership_form` | nominal | **48.5 pp** | **MATERIAL** |
| `nic_section_letter` | nominal | **42.1 pp** | **MATERIAL** |
| `b2i223_uses_internet` | binary | **36.6 pp** | **MATERIAL** |
| `b2i218_hours_per_day` | numerical | Cohen's d = **1.63** | **MATERIAL** |
| `b2i227_has_any_registration` | binary | 13.0 pp | **MATERIAL** |
| `b2i213_establishment_type` | binary | 8.3 pp | **MATERIAL** |
| `is_non_market_establishment` | binary | 6.5 pp | **MATERIAL** |
| `nssreg` | nominal (~80 levels) | 5.2 pp | **MATERIAL** |
| `b2i222_uses_computer` | binary | 4.9 pp | minor |
| `sec` (urban/rural) | binary | 3.3 pp | minor |
| `b2i201_mixed_activity` | binary | 3.0 pp | minor |
| `b2i216_nature_of_operation` | nominal | 0.6 pp | negligible |
| `b2i219_audited_books` | binary | 0.3 pp | negligible |
| `b2i220_is_exporter` | binary | 0.01 pp | negligible |
| `b2i217_months_operated` | numerical | Cohen's d = −0.14 | minor |
| `b2i208_count_other_activities` | numerical | Cohen's d = −0.09 | negligible |

### 3.1 The dominant bias — ownership and sector

**Reading guide for the numbers below.** Two distinct statistics are reported for each category, and they look numerically similar for SHG and NIC-K because the included-cohort share is near zero:

- **"Included %" / "Excluded %":** the WITHIN-cohort percentage. "SHG = 42.9% in excluded" means 42.9% of the excluded cohort belongs to the SHG category.
- **"Gap (pp)":** the ARITHMETIC DIFFERENCE between the two within-cohort percentages (`included % − excluded %`). "Gap = −42.4" means the SHG share is 42.4 percentage points LOWER in the included cohort than in the excluded cohort.

For SHG the two numbers happen to be very close (42.9% vs 42.4 pp) because the included-cohort share is only 0.5% — nearly zero — so the gap ≈ the excluded share. They are nevertheless different quantities. The headline-table entries like "`ownership_form` max gap = 48.5 pp" refer to the gap column, not to a within-cohort share. Reading them as "48.5% of excluded are X" would be wrong; the correct reading is "the within-cohort shares of some level differ by 48.5 percentage points between the cohorts" (that level being PROPRIETARY).

The excluded cohort is **concentrated in two structural populations** that have legitimate reasons to be missing a CORE_6 value:

**`ownership_form` weighted shares (level-by-level):**

| Category | Included % | Excluded % | Gap (pp) |
|---|---:|---:|---:|
| PROPRIETARY | 98.3% | 49.8% | **+48.5** |
| **SHG (Self-Help Group)** | **0.5%** | **42.9%** | **−42.4** |
| SOCIETY_TRUST_ASSOCIATION | 0.4% | 7.1% | −6.6 |
| COOPERATIVE | 0.1% | 0.1% | 0.0 |
| PARTNERSHIP (both types) | 0.7% | 0.1% | +0.6 |
| OTHER | 0.0% | 0.0% | 0.0 |

**42.9% of the excluded weighted population are SHGs** — small informal savings-and-credit groups that typically report receipts but not conventional opex, GVA, or fixed assets. Their systematic exclusion through CORE_6 complete-case is structural, not random.

**`nic_section_letter` weighted shares:**

| NIC section | Included % | Excluded % | Gap (pp) |
|---|---:|---:|---:|
| **K — Financial and insurance activities** | **0.8%** | **43.0%** | **−42.1** |
| G — Wholesale and retail trade | 31.0% | 1.6% | +29.4 |
| C — Manufacturing | 27.2% | 4.2% | +23.0 |
| L — Real estate | 6.7% | 24.9% | −18.2 |
| S — Other services | 8.9% | 21.7% | −12.8 |
| H — Transportation | 9.6% | 2.2% | +7.4 |
| I — Accommodation and food | 5.1% | 0.3% | +4.8 |
| N — Admin / support | 3.5% | 0.3% | +3.2 |
| Other sections (A, D, E, J, M, P, Q, R) | small | small | small |

**43% of excluded weighted population operate in NIC section K (finance/insurance).** This is consistent with the SHG finding — SHGs engaged in micro-credit activities fall under NIC codes 64193 / 64309 (financial intermediation and SHG), both in section K. Another 24.9% fall in section L (real estate), consistent with rental-only landlords who do not report conventional opex or fixed assets.

### 3.2 The dominant bias — operating hours and internet use

- `b2i218_hours_per_day` weighted median: **excluded = 1 hour/day** vs **included = 8 hours/day** (Cohen's d = **1.63**, enormous). Excluded establishments operate ~1 hour per day — consistent with monthly SHG meetings.
- `b2i223_uses_internet` weighted shares: **95.5% of excluded do NOT use internet** vs 58.9% of included; **36.6 pp gap**. Again consistent with informal collective entities.

### 3.3 The non-market cohort is fully excluded

- `is_non_market_establishment` is 6.5% of the excluded cohort (weighted) vs 0.0% of the included. All 4,474 non-market establishments have NaN on `gross_value_added_market_rs` by Vol II definition, so **the entire non-market cohort is systematically excluded** from any CORE_6 complete-case run.

### 3.4 Geographic bias (nssreg)

Max level gap 5.2 pp on a single NSS-region code (281). 80+ regions in total, many with small weighted gaps < 2 pp. Not the dominant driver.

### 3.5 What is NOT different (negligible)

- `b2i216_nature_of_operation` (perennial / seasonal / casual): 0.6 pp.
- `b2i219_audited_books`: 0.3 pp.
- `b2i220_is_exporter`: 0.01 pp.

These three variables show no selection bias through CORE_6.

---

## 4. Explicit limitations of this assessment

Per authorization §7:

1. **The six CORE_6 variables themselves have NaN in the excluded cohort by definition.** No cross-cohort comparison of CORE_6 values is reported here. Treating the CORE_6 columns themselves as "comparison features" would be circular evidence of no bias.
2. **Structural skip-logic vs unanswered:** the CORE_6 NaN pattern primarily reflects Vol II applicability (e.g., `gross_value_added_market_rs` is NaN for all non-market establishments by design; `opex_total_rs` is NaN for the 18,415 establishments with no L5 opex record, mostly SHGs and finance / real-estate entities). This is structural skip, not survey non-response.
3. **No imputation performed.** Comparisons use raw non-null values on both sides.
4. **93.67% row retention is not evidence of representativeness.** The excluded 6.33% rows map to distinct, concentrated sub-populations (SHGs, NIC-K financial, non-market, real-estate rental) rather than a random scatter.
5. **`mlt`-weighted figures are descriptive only.** They do not provide design-based variance estimates. Rule 11.
6. **Cohort labels are not a cleaning intervention.** No row was deleted or re-labelled.

---

## 5. Overall verdict

**Complete-case selection on CORE_6 is CONCERNING, not acceptable as-is.**

- 8 of 16 comparison variables show MATERIAL bias (max gaps of 5-48 percentage points or Cohen's d > 0.2).
- The excluded 45,131 rows are not a random scatter: they concentrate in SHGs, NIC-K finance, non-market, and real-estate rental sub-populations.
- Any clustering fit to the included 667,520 cohort will produce centroids that **systematically underweight informal financial / SHG economies**, **do not represent the non-market sector at all**, and **under-capture rental-only landlords**.
- Direct interpretation of such clusters as representing the "small-enterprise economy" would be misleading.

## 6. Recommended mitigation options (NOT executed here)

These are design proposals for your review. None has been implemented.

### 6.1 Reduce CORE_6 to universally-observed features (CORE_3 / CORE_4)

Drop the features with structural missingness:

- Drop `gross_value_added_market_rs` (4,474 non-market NaN).
- Drop `fixed_assets_owned_market_value_rs` (13,462 NaN concentrated in SHG / finance / real-estate).
- Possibly drop `opex_total_rs` (18,415 NaN concentrated in the same sub-populations).

Result: `CORE_3 = {receipts_component_sum_rs, employment_total_headcount, tenure_under_current_owner_at_location}` — complete-case coverage is **689,744 (96.79% of L2; 96.54% weighted)**, verified empirically in `core3_selection_bias_assessment.md`. *(Correction 2026-11-09: an earlier version of this paragraph stated 710,483 / 99.70%. That estimate was based on the b2i215-derived tenure coverage alone — it failed to account for the 20,784 NaN in `employment_total_headcount` on the canonical master. The corrected CORE_3 complete-case cohort requires all three features non-null simultaneously.)*

**Trade-off:** fewer features → coarser cluster distinctions on wealth/size.

### 6.2 Tiered / specialist clustering

- **Main run:** cluster the 667,520 CORE_6 complete-case cohort.
- **Specialist runs:** cluster each of the systematically-excluded sub-populations separately with features appropriate to that group:
  - SHGs (≈ 19k weighted): use receipts, membership size, loans advanced if available.
  - NIC-K finance micro-entities: use receipts, loans, outstanding loan subset.
  - Non-market: use the `candidate_matrix_non_market.parquet` already built in Stage 4 Phase 2.
  - Real-estate rental (NIC-L): use rental receipts, property counts.
- **Reporting:** label each establishment with its "cluster home" and also whether it was in the main run or a specialist run.

### 6.3 NaN-tolerant distance (Gower + HDBSCAN on sample)

Keep all 712,651 rows; use the 87-column candidate matrix and Gower distance on a stratified 20k sample (feasibility-bound, per Stage 5A §4). Preserves the full population at the cost of only being able to cluster a sample directly.

### 6.4 Post-hoc nearest-cluster assignment

- Fit clusters on the complete-case cohort.
- Assign each excluded establishment to its nearest cluster using **only the CORE_6 features it has** (e.g., receipts + employment only), via a cohort-adapted distance.
- Document the fallback assignment clearly; treat the assigned-only establishments as a distinct quality tier.

### 6.5 Hybrid: CORE_3 primary + CORE_6 secondary labels

Fit the primary clustering on CORE_3 (**689,744 rows — corrected 2026-11-09**; the earlier 710,483 estimate reflected tenure-only coverage); then compute CORE_6 within-cluster distributions on the subset that has them, reporting cluster-level medians for the full 6-feature profile.

---

## 7. What remains unapproved

- Generation of `SchemeMatch_Clustering_Matrix_KMeans_v1.parquet`.
- Generation of `SchemeMatch_Clustering_Matrix_MixedData_v1.parquet`.
- Any mitigation option in §6.
- Any Stage 5 clustering run (K-Means, MiniBatch K-Means, K-Prototypes, HDBSCAN, hierarchical).
- Any modification to the candidate matrix, cleaned profile, or the canonical master.

---

## 8. Final output (summary for your review)

| Measure | Value |
|---|---|
| **Included (complete-case) count** | 667,520 |
| **Excluded count** | 45,131 |
| **Row total reconciles to L2** | yes (712,651) |
| **Included weighted share** | 92.75% of sum(`mlt`) |
| **Excluded weighted share** | 7.25% of sum(`mlt`) |
| **Most important differences** | SHGs (+42.9 pp in excluded), NIC-K finance (+42.1 pp), internet-non-users (+36.6 pp), 1-hour/day operation (Cohen's d = 1.63), has-any-registration (+13.0 pp), non-market (+6.5 pp) |
| **Verdict** | **CONCERNING / not acceptable as-is** |
| **Recommended mitigation** | §6.1 (CORE_3 relaxation) or §6.2 (tiered / specialist clustering). §6.3 (Gower sample) as a sanity check. **User decision required.** |

## Stopping point

Assessment complete. **No matrix generated. No clustering fitted. No cluster label assigned. Stage 5 remains on hold.**

Awaiting your decision on which mitigation (§6.1 - §6.5), or an alternative approach, before any further work. The current `SchemeMatch_Clustering_Matrix_KMeans_v1.parquet` generation plan should **not** proceed on the CORE_6 complete-case cohort as proposed in `updated_preprocessing_design_v1.md` §2 without addressing this bias.
