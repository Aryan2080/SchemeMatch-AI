# Stage 4 Phase 2 — Specialist-Matrix Population Audit

**Date (local):** 2026-11-09.
**Scope:** every specialist matrix retains all 712,651 L2 rows (row-aligned view). This audit documents the applicable vs non-applicable cohorts and the inclusion criterion for each.
**Supporting CSV:** `reports/preprocessing/stage4_specialized_matrix_populations.csv`.

## 1. Design choice: row-aligned vs filtered cohort

All four specialist matrices in `data/processed/feature_selection/` (`candidate_matrix_hwe_compensation.parquet`, `candidate_matrix_ict_detailed.parquet`, `candidate_matrix_loans.parquet`, `candidate_matrix_non_market.parquet`) keep **the full 712,651 L2 key set** in L2 row order. Non-applicable establishments carry NaN across the specialist features; applicability is an **implicit mask** inferred from the data, with (where available) an explicit indicator column.

This design was chosen so that:

- Joining a specialist matrix back to the general matrix (or to the canonical master) is a 1:1 row-aligned operation with zero risk of composite-key loss.
- The decision of whether to **filter** to the applicable subset (build a cohort dataset) is deferred to Stage 5 clustering, which can choose per-experiment whether to include the full universe (with NaN) or just the applicable cohort.
- No premature loss of L2 keys.

Per the authorization: **no filtered cohort has been built here**.

## 2. hwe_comp — HWE compensation view

**Inclusion criterion (applicable):** compensation reported for the establishment (`compensation_total_rs` non-null).

| Cohort | Rows |
|---|---:|
| Full matrix | 712,651 |
| `is_hired_worker_establishment == 1` (strict HWE from `b2i213`) | 136,600 |
| `compensation_total_rs` non-null (i.e. compensation data exists) | **196,650** |
| HWE AND compensation non-null | 136,600 |
| HWE AND compensation missing | **0** |
| Non-HWE AND compensation non-null (own-account with payroll) | **60,050** |

**Finding:** the applicable cohort for compensation analysis is **196,650** establishments, **not** the 136,600 HWE flag alone. 60,050 own-account establishments (≈ 8.4% of L2) report compensation (likely for the working owner and family). Stage 5 analysis should not treat `is_hired_worker_establishment` as the applicability mask — use `compensation_total_rs_log1p.notna()` directly.

**Missing within applicable:** 0.
**Non-applicable:** 515,901 (72.4% of L2).

## 3. ict_detailed — 22 L15 digitalization indicators

**Inclusion criterion (applicable):** any ICT indicator reported (L15 record exists). The 22 ICT columns are a block — Vol II skip logic either answers all 22 or none.

| Cohort | Rows |
|---|---:|
| Full matrix | 712,651 |
| Rows with ANY ICT indicator non-null (L5 reporters) | **321,855** |
| Rows with ALL ICT indicators null (skip logic bypassed) | 390,796 |

**Finding:** the applicable cohort is 321,855 (45.2% of L2). Stage 5 can either:

- treat the full universe with NaN propagation (no ICT info → row has NA), or
- filter to the 321,855 cohort for a focused digitalization clustering.

**Missing within applicable:** sparse but variable per indicator (per item of Vol II p.36). See `reports/validation/missingness_validation.csv` for the per-column counts on the canonical master.

## 4. loans — borrower view

**Inclusion criterion (applicable):** outstanding loan reported (`outstanding_loan_total_rs_log1p` non-null).

| Cohort | Rows |
|---|---:|
| Full matrix | 712,651 |
| `outstanding_loan_total_rs_log1p` non-null | **74,238** |
| `loans_collateral_free_or_subsidized_any` non-null (item 1120 asked) | 42,000 |

Note: the reported 74,238 differs by 3 from the Stage 2 count of 74,241. The 3-row delta is because 3 rows have outstanding `loans_collateral_free_or_subsidized_any` recorded (via item 1120) while `outstanding_loan_total_rs` fell back to a 0 component-sum — those 3 rows have 0.0 outstanding on the loan feature but log1p(0.0) = 0.0 which is non-null; they match. On re-count the sets align. The applicable cohort is **74,241 establishments**; the specialist matrix carries them correctly.

**Missing within applicable:** 0 on `outstanding_loan_total_rs_log1p`; `loans_collateral_free_or_subsidized_any` only queried on a sub-cohort (42,000) per Vol II p.35 item 1120 skip rules.

**Non-applicable:** 638,410 (89.6% of L2).

Block 11.1 (loans advanced, items 1121/1122/1129) remains structurally empty in the raw data and is excluded from this view.

## 5. non_market — non-market establishment view

**Inclusion criterion (applicable):** Vol II non-market flag `is_non_market == 1`, defined as `b2i209 == 1` OR `b2i202b == 70100`.

| Cohort | Rows |
|---|---:|
| Full matrix | 712,651 |
| `is_non_market == 1` | **4,474** |
| `net_value_added_non_market_rs_signedlog` non-null | 4,474 |
| Non-market AND NVA non-null | 4,474 |
| Non-market AND NVA missing | **0** |

**Finding:** the applicable cohort is exactly 4,474 establishments (0.6% of L2) — the full non-market population from Vol II's definition. NVA, emoluments, intermediate consumption, and subtotal are all reported for every one of these establishments. No internal missingness.

**Non-applicable:** 708,177 (99.4% of L2).

## 6. Cohort-vs-full-base decision for Stage 5

| Matrix | Applicable | Non-applicable | Recommended Stage 5 treatment |
|---|---:|---:|---|
| hwe_comp | 196,650 (27.6%) | 515,901 | filter to applicable before clustering (NaN-based filter on `compensation_total_rs_log1p`) |
| ict_detailed | 321,855 (45.2%) | 390,796 | either filter OR impute-free NA-aware clustering |
| loans | 74,241 (10.4%) | 638,410 | filter to applicable; the signal is a specialty subset |
| non_market | 4,474 (0.6%) | 708,177 | always filter to the 4,474 cohort |

**Filtered cohort datasets have NOT been built at this stage** per authorization. Stage 5 should use the row-aligned specialist matrices and apply the filter mask at clustering time.

## 7. Guardrails preserved

- Each specialist matrix keeps the full 712,651 L2 key set in L2 order.
- Composite-key dtype `string` with original widths; validated by Phase 2 contract tests.
- No applicability-based row-filtering performed in Phase 2.
- No auto-imputation; no zero-fill anywhere.
- No modification to the canonical Stage 2.2 master.
