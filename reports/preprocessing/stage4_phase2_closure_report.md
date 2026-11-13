# Stage 4 Phase 2 — Closure Report

**Date (local):** 2026-11-09.
**Scope:** complete the four targeted closure checks before Stage 5 authorization.
**Status:** **READY FOR STAGE 5 AUTHORIZATION** with two acknowledged limitations (one documented clarification, one minor conditional-encoding ambiguity on 3,021 rows).

---

## 1. Matrix schema reconciliation (Check 1)

**Expected shape:** 712,651 × 111 — **confirmed by direct `pq.read_schema`**.

### Exact per-bucket column counts (sum = 111)

| Bucket | Count | Notes |
|---|---:|---|
| Composite key / metadata | 4 | fsu, segno, sss, estno (lineage only) |
| Numerical (transformed or raw) | 12 | §1.2 table below |
| Structural derived | 8 | 7 one-hot `ownership_*` + `is_exporter` |
| Core categorical (one-hot) | **21** | 9 Vol II nominals × their declared code sets |
| Conditional categorical (one-hot, skip logic preserved) | 26 | b2i210 (2) + b2i212 (6) + b2i228-233 (6×3=18) |
| NIC-2008 section (one-hot A-U) | **21** | all 21 letters emitted; `UNKNOWN` dropped since 0 support |
| Activity groups (multi-hot) | 5 | 14-to-5 crosswalk |
| Activity flags (raw) | 14 | all 14 Vol II flags preserved for traceability |
| **TOTAL** | **111** | sum verified by direct pyarrow schema read |

### Corrections to my earlier approximation

- **Earlier under-count: core categorical (said 19, actual 21).** Nine Vol II nominals contribute: `b2i201` (2) + `b2i209` (3) + `b2i211` (3) + `b2i213` (2) + `b2i216` (3) + `b2i219` (2) + `b2i222` (2) + `b2i223` (2) + `b2i227` (2) = **21**.
- **Earlier under-count: NIC section (said ~17, actual 21).** All 21 NIC-2008 section letters A-U are emitted as one-hot columns (with zero support in sparse sectors like O, T, U). `UNKNOWN` was dropped because the crosswalk produced zero unknowns.
- **Net:** 19 + 17 = 36 earlier vs 21 + 21 = 42 now. The 6-column reconciliation closes the "~105 vs 111" gap entirely.

### §1.2 Numerical columns (12)

`opex_total_rs_log1p`, `receipts_component_sum_rs_log1p`, `gross_value_added_market_rs_signedlog`, `employment_total_headcount_log1p`, `fixed_assets_owned_market_value_rs_log1p`, `tenure_years_raw`, `tenure_years_sqrt`, `fixed_assets_hired_market_value_rs_log1p`, `fixed_assets_net_additions_owned_rs_signedlog`, `count_other_activities_log1p`, `months_operated_raw`, `hours_per_day_raw`.

### Register ↔ schema reconciliation

- `feature_register_final.csv` has 143 rows total (across all 5 matrices); 107 are tagged `matrix=general` (= 111 columns − 4 composite keys that are not in the register).
- **Zero duplicate column names.**
- **Zero columns in the matrix missing from the register.**
- **Zero columns in the register missing from the matrix.**
- Every column has source, transform, and unit attributable (via `feature_register_final.csv` and the Stage 2.x feature-dictionary chain).
- Composite keys are present as lineage columns, **not** counted as model-feature subset.

**Verdict:** Reconciliation complete; 111 confirmed as the correct count. The earlier "~105" was a descriptive under-count on my part, not a schema defect.

---

## 2. Conditional-encoding audit (Check 2)

Full detail: `reports/preprocessing/stage4_conditional_encoding_audit.md` and `.csv`.

| Parent → Child | Applicable | Applicable & present | Applicable & missing | Not-applicable & NaN | Anomaly |
|---|---:|---:|---:|---:|---:|
| `b2i209==1` → `b2i210` | 4,458 | 4,458 | **0** | 708,193 | 0 |
| `b2i227==1` → `b2i228-233` | 299,903 | 296,882 | **3,021** | 412,748 | 0 |

### Three-state distinguishability of the one-hot

Current `onehot_nullable` produces an all-zero one-hot row on NaN input (no `_missing` category). This maps:

- **Not applicable → all-zero.** OK.
- **Applicable but unanswered → all-zero.** Ambiguous with "not applicable".
- **Applicable, observed value c → one column = 1.** OK.

### Verdict per relationship

- **b2i210|b2i209: CLEAN.** Zero applicable-but-unanswered rows. All-zero one-hot unambiguously means "not applicable". No action needed.
- **b2i228-233|b2i227: FLAGGED LIMITATION.** 3,021 rows (0.42% of L2 / 1.01% of applicable) are applicable-but-unanswered and are indistinguishable from the 412,748 "not applicable" rows in the one-hot representation.

### Recommended (not implemented)

Add Int8 parent-applicability indicators (`b2i227_applicable`, `b2i209_applicable`) in a **Stage 2.3 touch-up rebuild only if Stage 5 clustering shows sensitivity to this 3,021-row cohort.** No zero-fill of source data. Not rebuilt here per §6 ("Do not rebuild or overwrite the five candidate matrices unless an actual defect is proven").

---

## 3. Feature redundancy and population-view clarification (Check 3)

### Tenure — raw AND sqrt

Both `tenure_years_raw` and `tenure_years_sqrt` are present by explicit authorization (§A: "compare raw versus square-root transformation").

- **These two columns are alternative representations of the same source variable `tenure_under_current_owner_at_location`.**
- **They should NOT both be used in the same clustering input without explicit justification.** Doing so would double-weight the tenure dimension.
- Stage 5 should pick one (raw or sqrt) per experiment, and document the choice. The other remains available for comparison / sensitivity analysis.

### Economic activity — 5 groups AND 14 raw flags

Both representations are in the general matrix per authorization §H:

- 5 multi-hot activity groups (`activity_group_manufacturing`, `_trade`, `_transport_logistics`, `_accommodation_food`, `_other_services`).
- 14 raw Vol II activity flags (`activity_flag_i251`..`i264`).

- **These are overlapping representations of the same underlying Block 2.1 activity set.** Every multi-hot group is the logical OR of a subset of raw flags.
- **Using both simultaneously risks giving the activity dimension disproportionate weight** — each establishment's activity info would contribute to up to 19 columns at clustering time.
- **Also check:** NIC section one-hot (21 columns, from `b2i202a`) covers *overlapping* economic-sector signal with activity groups. Using NIC section + activity groups + raw flags triples the sector dimension weight.

**Recommended Stage 5 usage** (not enforced here):

- For a general clustering: use **NIC section** (21 cols) + 5 activity groups as the sector representation. Omit the 14 raw flags from the active feature set but keep them in the matrix for traceability / post-hoc inspection.
- For a focused activity-structure analysis: use the 14 raw flags; omit the 5 groups and keep NIC section as background.
- Never use all three simultaneously without a documented justification.

**Guardrail:** both representations remain in the parquet for traceability. The matrix is a *candidate* set; the clustering experiment selects which columns to feed into the distance metric.

---

## 4. Specialist-matrix population audit (Check 4)

Full detail: `reports/preprocessing/stage4_specialized_matrix_population_audit.md` and `.csv`.

| Matrix | Full rows | Applicable | Non-applicable | Missing within applicable | Inclusion criterion |
|---|---:|---:|---:|---:|---|
| hwe_comp | 712,651 | **196,650** (any `compensation_total_rs` present) | 515,901 | 0 | compensation reported (NOT strict `b2i213==1`; includes 60,050 own-account establishments with payroll) |
| ict_detailed | 712,651 | **321,855** (any ICT indicator non-null) | 390,796 | sparse per indicator | L15 record exists |
| loans | 712,651 | **74,241** (outstanding loan present) | 638,410 | 0 on `outstanding_loan_total_rs_log1p`; `loans_cf_or_subsidized_any` queried only on 42,000 (b11c3 item 1120 sub-cohort) | outstanding loan reported |
| non_market | 712,651 | **4,474** (`is_non_market == 1`) | 708,177 | 0 | Vol II non-market flag: `b2i209==1 OR b2i202b==70100` |

**Design:** every specialist matrix is a **row-aligned view** of L2 (not a pre-filtered cohort). Stage 5 applies the applicability mask per experiment:

- `hwe_comp`: `compensation_total_rs_log1p.notna()` (not `b2i213==1`)
- `ict_detailed`: any of the 22 `ict_*` non-null
- `loans`: `outstanding_loan_total_rs_log1p.notna()`
- `non_market`: `is_non_market == 1`

**Important finding reported:** the applicability for compensation is **NOT** `b2i213==1` strict HWE. 60,050 own-account establishments (≈ 8.4% of L2) report compensation (likely working-owner compensation per Vol II p.34 item 901). Stage 5 should mask on `compensation_total_rs_log1p.notna()`, not `is_hired_worker_establishment`.

**No filtered cohort datasets are built** per authorization. Stage 5 decides per-experiment.

---

## 5. Final regression check (Check 5)

```
D:\Unsupervised\.venv\Scripts\python.exe -m pytest tests -q
100 passed in 131.83s
```

### Suite breakdown

| Suite | Count | Status |
|---|---:|---|
| Stage 2 contracts | 25 | PASS |
| Stage 3 validation | 14 | PASS |
| Stage 2.1 contracts | 16 | PASS |
| Stage 2.2 contracts | 14 | PASS |
| Stage 4 Phase 2 contracts | 31 | PASS |
| **Total** | **100** | **100 PASS, 0 FAIL, 0 XFAIL** |

### Canonical Stage 2.2 master integrity

- **SHA-256:** `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4` — matches the promoted hash from `data/archive/stage2_2_promotion_hashes.json`.
- **File untouched** throughout Phase 2 and the closure audit.

### Raw ASUSE CSVs

- All 16 raw CSVs' SHA-256 values match the Stage 3 baseline in `reports/validation/raw_csv_sha256_baseline.csv`.
- **No raw file modified.**

---

## 6. Redundancy decisions summary

| Redundancy | Decision | Rationale |
|---|---|---|
| tenure_years_raw vs tenure_years_sqrt | Alternative representations; Stage 5 selects one per experiment | Explicit authorization §A |
| 5 multi-hot activity groups vs 14 raw flags | Both retained; Stage 5 chooses one view per experiment | Explicit authorization §H |
| NIC section (21) vs activity groups (5) vs raw flags (14) | Overlapping sector signal; recommend NIC+groups for general, raw flags for focused | Documented tri-way overlap |
| Compensation applicability = `b2i213==1`? | No — correct mask is `compensation_total_rs_log1p.notna()` | 60,050 own-account establishments also report compensation |
| Audit columns, record-presence booleans, L12 Block 11.1 | EXCLUDED | Stage 2 inventory decision |

---

## 7. Remaining limitations

1. **Conditional one-hot ambiguity on b2i228-233.** 3,021 rows (0.42% of L2) are indistinguishable between "parent not applicable" and "applicable but unanswered" in the current one-hot representation. Flagged; no rebuild performed; Stage 2.3 touch-up recommended if Stage 5 clustering is sensitive to this cohort.
2. **Compensation applicability nuance.** 60,050 own-account establishments report compensation despite `b2i213 != 1`. Stage 5 must mask on `compensation_total_rs_log1p.notna()`, not the HWE flag.
3. **Sector signal multi-representation.** Activity groups + raw flags + NIC section together triple-count the sector dimension if all are used simultaneously. Stage 5 must select one primary sector representation.
4. **Stage 2 limitations carry forward unchanged:**
   - SHA baseline for raw CSVs recorded at Stage 3; historical immutability provable only going forward.
   - Rule 14 borderline items (`b2i205` education, `b2i206` training) excluded from clustering; reserved for later analysis.
   - L12 Block 11.1 features remain all-NaN in source (not a bug).

---

## 8. Readiness recommendation for Stage 5

**READY FOR STAGE 5 AUTHORIZATION** subject to:

- Stage 5 explicitly selects **one** tenure representation per experiment.
- Stage 5 selects **one** sector representation per experiment (or documents justification for using multiple together).
- Stage 5 masks specialist matrices with the applicability indicator documented in §4 of this report, not with naïve non-null-across-all-columns heuristics.
- If Stage 5 clustering shows sensitivity to the 3,021-row conditional-encoding ambiguity, request a Stage 2.3 touch-up to add parent-applicability indicators.

The five candidate feature matrices are value-correct, lineage-documented, and value-preserving relative to the canonical Stage 2.2 master.

---

## 9. Guardrails honoured

- **Canonical Stage 2.2 master unchanged** (SHA verified).
- **No raw ASUSE CSV modified** (16/16 baselines match).
- **No clustering, dimensionality reduction, or model evaluation performed.**
- **No rebuild of the five candidate matrices** (per §6 of the authorization).
- No auto-imputation or zero-fill anywhere.
- 100/100 regression tests pass.
- All outputs on D:.

Awaiting your explicit authorization to begin Stage 5.
