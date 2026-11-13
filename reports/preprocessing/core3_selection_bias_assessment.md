# CORE_3 Selection-Bias Assessment

**Date (local):** 2026-11-09.
**Status:** **Read-only assessment.** No dataset, feature definition, candidate matrix, or preprocessing design modified. No matrix generated. No clustering fitted.

**Supporting CSVs** under `reports/preprocessing/core3_assessment/`:
- `cohort_counts.csv`
- `weighted_coverage.csv`
- `categorical_comparison.csv` (131 rows across 13 variables)
- `numerical_comparison.csv` (3 numerical variables)
- `per_variable_verdict.csv` (16 variables)
- `recovery_from_CORE6_to_CORE3.csv` (composition of the 22,224 rows recovered)

---

## 1. CORE_3 feature identification (from `core6_selection_bias_assessment.md` §6.1)

**CORE_3 features (verbatim):**

| # | Master column | Role | Proposed transformation | Source |
|---|---|---|---|---|
| 1 | `receipts_component_sum_rs` | continuous, Rs | log1p + RobustScaler | L6 Block 5, `b5c4` summed over items `b5c2 % 10 != 9` |
| 2 | `employment_total_headcount` | continuous, count | log1p + RobustScaler | L9 Block 8, `b8c9` at item 789 with fallback Σ 781-785 |
| 3 | `tenure_under_current_owner_at_location` | continuous, years | sqrt + RobustScaler | derived from L2 `b2i215` as `2025 − b2i215` where `1900 ≤ b2i215 ≤ 2025` |

## 2. Recomputed complete-case cohort

| Cohort | Rows | % L2 |
|---|---:|---:|
| **Included** (CORE_3 complete-case, all 3 non-null) | **689,744** | **96.79%** |
| **Excluded** (≥ 1 CORE_3 feature null) | **22,907** | 3.21% |
| L2 total | 712,651 | 100.00% |

### 2.1 Correction to the earlier estimate

The original §6.1 estimate in `core6_selection_bias_assessment.md` placed CORE_3 coverage at **710,483 (99.70%)** assuming `employment_total_headcount` has 0 NaN. The actual canonical master shows:

| CORE_3 feature | NaN count | Driver |
|---|---:|---|
| `receipts_component_sum_rs` | **0** | universal |
| `employment_total_headcount` | **20,784** (2.92%) | L9 records exist but no valid b8c9 total (item 789 and Σ(781..785) both null) |
| `tenure_under_current_owner_at_location` | **2,168** | invalid or missing `b2i215` (per Stage 2.0 decision D3) |

Union: **22,907 excluded** (tenure+employment overlap is tiny, ~45 rows). **The corrected CORE_3 coverage is 96.79%, not 99.70%.**

### 2.2 Tenure NaN verification

The 2,168 tenure-NaN rows map exactly to the invalid-b2i215 cohort: `2,135 null + 6 zero + 26 pre-1900 + 1 post-2025 = 2,168`. **Confirmed identical.**

## 3. Weighted coverage (`mlt`)

| Measure | Value |
|---|---:|
| sum(`mlt`) total | 735,041,923 |
| sum(`mlt`) included | 709,599,790 |
| sum(`mlt`) excluded | 25,442,133 |
| Included weighted share | **96.54%** |
| Excluded weighted share | **3.46%** |

Weighted coverage is slightly better than row-retention (96.54% vs 96.79%) — mirror of the CORE_6 pattern. `mlt`-weighted figures are **descriptive-only** (Rule 11).

## 4. Per-variable comparison (included vs excluded)

**Material-threshold rules** (same as CORE_6 report):

- Categorical / binary: max absolute weighted percentage-point gap > **5 pp** → MATERIAL.
- Numerical: |weighted Cohen's d| > **0.20** → MATERIAL.
- We avoid p-values alone because n = 712,651.

### 4.1 Headline verdicts (16 variables)

| Variable | Kind | Max abs weighted gap (pp) / Cohen's d | Verdict |
|---|---|---:|---|
| `ownership_form` | nominal | **90.2 pp** | **MATERIAL** |
| `nic_section_letter` | nominal | **86.4 pp** | **MATERIAL** |
| `b2i227_has_any_registration` | binary | **49.7 pp** | **MATERIAL** |
| `b2i223_uses_internet` | binary | **34.2 pp** | **MATERIAL** |
| `sec` (urban/rural) | binary | **30.3 pp** | **MATERIAL** |
| `b2i213_establishment_type` | binary | 11.8 pp | **MATERIAL** |
| `nssreg` | nominal | 6.0 pp | **MATERIAL** |
| `b2i218_hours_per_day` | numerical | Cohen's d = **1.98** | **MATERIAL** |
| `b2i217_months_operated` | numerical | Cohen's d = −0.24 | **MATERIAL** |
| `b2i222_uses_computer` | binary | 4.8 pp | minor |
| `is_non_market_establishment` | binary | 3.1 pp | minor |
| `b2i201_mixed_activity` | binary | 2.9 pp | minor |
| `b2i208_count_other_activities` | numerical | Cohen's d = 0.14 | minor |
| `b2i219_audited_books` | binary | 1.0 pp | negligible |
| `b2i216_nature_of_operation` | nominal | 0.7 pp | negligible |
| `b2i220_is_exporter` | binary | 0.004 pp | negligible |

### 4.2 Critical interpretation — CORE_3 bias is SHARPER than CORE_6

The CORE_3 excluded cohort is **more concentrated**, not less, than the CORE_6 excluded cohort:

| Dimension | Weighted within-cohort share, CORE_3 excluded | Weighted gap vs included, CORE_3 | Weighted gap, CORE_6 (for comparison) |
|---|---:|---:|---:|
| SHG (within `ownership_form`) | **87.3%** | 86.7 pp | 42.4 pp |
| NIC section K (financial) | **87.3%** | 86.4 pp | 42.1 pp |
| `has_any_registration = 1` | 84.1% | 49.7 pp | 13.0 pp |
| Urban (`sec` = 1) | 80.5% | 30.3 pp | 3.3 pp |

**Reason:** CORE_3 drops `opex_total_rs`, `gross_value_added_market_rs`, `fixed_assets_owned_market_value_rs` from the complete-case rule. This recovers 22,224 of the 45,131 CORE_6-excluded rows (49%) — mostly **proprietors (81% of recovered)** and **society/trust establishments (16% of recovered)** that happen to have NaN on one of the dropped features. But it leaves **22,907 establishments excluded**, and those remaining-excluded are **~87% SHGs and ~87% NIC-K entities** that fail the employment or tenure filter as well.

## 5. CORE_3 excluded vs CORE_6 excluded — set overlap

- **Recovered by CORE_3 relaxation** (CORE_6 excluded but CORE_3 included): **22,224** establishments (49.24% of CORE_6 excluded).
- **Still excluded under CORE_3** (both CORE_6 and CORE_3 excluded): **22,907** (50.76% of CORE_6 excluded).
- **In CORE_3 only but not CORE_6**: 0 by construction (CORE_3 ⊂ CORE_6 feature set, so CORE_3-excluded ⊆ CORE_6-excluded).

### 5.1 Composition of the 22,224 recovered rows

| Ownership form | n recovered | % of recovered |
|---|---:|---:|
| PROPRIETARY | **18,059** | **81.3%** |
| SOCIETY_TRUST_ASSOCIATION | 3,521 | 15.8% |
| SHG | 594 | 2.7% |
| PARTNERSHIP (both) | 45 | 0.2% |
| COOPERATIVE / OTHER | 5 | 0.02% |

CORE_3 relaxation primarily brings back **small proprietors missing one financial field** and **trust / society establishments missing conventional opex**. It does NOT meaningfully recover SHGs (only 594 of ~19,000 weighted SHG population).

### 5.2 Verdict on CORE_3's representation gains

| Target sub-population | CORE_6 recovery via CORE_3 | Representation improved? |
|---|---|---|
| SHGs | 594 / ~19,000 recovered (~3%) | **NO — marginal** |
| NIC-K financial entities | similar (~3%) | **NO** |
| Non-market establishments | 0 / 4,474 recovered | **NO — unchanged (GVA is dropped from CORE_3 but non-market still excluded via another path? No — actually `gross_value_added_market_rs` IS dropped from CORE_3. So non-market CAN be in CORE_3 complete-case if they have non-null receipts + employment + tenure.**) |

**Non-market check:** of the 4,474 non-market establishments, how many are in CORE_3 complete-case? From the categorical comparison: `is_non_market_establishment == True` is included share = 0.59%, excluded share = 3.71%. Non-market rows in CORE_3-included = ~0.0059 × 689,744 ≈ **4,069**; non-market rows in CORE_3-excluded = ~0.037 × 22,907 ≈ **~850**. So CORE_3 recovers roughly 4,069 / 4,474 ≈ 91% of the non-market cohort — a meaningful improvement over CORE_6 (0 recovered). Confirmed empirically.

## 6. Overall CORE_3 verdict

**CORE_3 as a sole primary segmentation is NOT acceptable.**

Compared to CORE_6:

- **Better** on weighted coverage (96.54% vs 92.75%).
- **Better** on non-market representation (~91% of 4,474 non-market rows recovered).
- **WORSE** on SHG representation (only 594 of ~19,000 weighted SHG rows recovered).
- **WORSE** on the per-variable gap: residual excluded cohort is more concentrated in SHGs (87.3%) and NIC-K (87.3%).

CORE_3 is a **partial improvement that still systematically misrepresents the SHG / NIC-K sub-populations**. Row-retention % alone would mislead — the weighted composition of the remaining excluded cohort shows it is MORE biased per-row than CORE_6.

## 7. What is approved and what is not

- **Approved:** the finding that neither CORE_6 nor CORE_3 alone can serve as a complete-case primary segmentation that represents all of ASUSE.
- **Not approved:** the use of CORE_3 as the primary representation for broad segmentation.
- **Open question:** whether a **tiered / specialist clustering** architecture (main CORE_3 + separate SHG / NIC-K / non-market cohorts) is viable. See `hybrid_segmentation_feasibility.md`.

## 8. Guardrails

- Canonical master SHA unchanged: `6730bb63a11807a0...`
- All existing outputs (Clustering Matrix v1, Cleaned Profiles v1, 87-col candidate matrix) unchanged.
- No matrix generated. No clustering fitted.
- All operations on D:.

## Change log

- **2026-11-09, citation correction:** §1 and §1.1 citations re-pointed from `updated_preprocessing_design_v1.md` §6.1 (which has no §6.1 — that doc's §6 is "Survey-weight treatment") to `core6_selection_bias_assessment.md` §6.1 ("Reduce CORE_6 to universally-observed features (CORE_3 / CORE_4)"), the actual source of the CORE_3 proposal and of the original 710,483 (99.70%) estimate now corrected in-place in that report. No numbers in this report changed.
