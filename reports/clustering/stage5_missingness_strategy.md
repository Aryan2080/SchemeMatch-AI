# Stage 5 — Missingness Strategy

**Date (local):** 2026-11-09.
**Scope:** per-feature-family missingness handling rules for Stage 5 clustering experiments. **No imputation applied.** No code executed against the clustering matrix at this stage.

## 1. Core principle

Rules 6 and 7 of CLAUDE.md are absolute: NaN is never silently imputed; loans / assets / compensation / inventory / expenditure NaN is never zero-filled. This stage inherits those guarantees from the preprocessing pipeline.

The Clustering Matrix v1 therefore **carries NaN on ~10% to ~90% of rows per conditional feature**, depending on the feature family (Table 3.1).

## 2. Five handling choices and when to apply each

Each Stage 5 experiment picks ONE of these — none of them modifies the matrix itself; all are applied at clustering time.

| Choice | Mechanism | Pros | Cons | Appropriate for |
|---|---|---|---|---|
| **M1. Complete-case filter** | Drop rows that have ANY NaN in the selected feature subset | No imputation; exact semantics preserved | Biases population toward the feature-non-null intersection | CORE_6 complete-case (93.7% retained) — well-suited |
| **M2. Specialist cohort filter** | Drop rows outside a declared applicability mask | Each sub-population clustered with its own full-info features | Clusters don't generalise across cohorts | HWE compensation / ICT / loans / non-market |
| **M3. NaN-tolerant distance** | Gower distance — computes feature-type-aware distance that treats NaN as "unknown contribution" rather than zero | Keeps full 712k population; respects Rule 7 | Infeasible for pairwise on 712k (see §4 of feasibility report); only works on ≤20k samples | Sample-based structural sanity checks |
| **M4. NaN-tolerant algorithm** | HDBSCAN with a custom metric that handles NaN; k-NN with partial observations | No row drop; no imputation | Few battle-tested implementations at this scale; result is method-specific | Sensitivity check on 20k-50k samples |
| **M5. Missingness indicator feature** | Add a boolean "is_missing" column per imputed feature and then impute (e.g., median) the raw value | Keeps matrix dense | Rule 6 forbids auto-imputation; even with indicators, the imputed value is a fabrication that distorts distance | **BLOCKED** — not permitted under current rules; mentioned only for completeness |

**Choice M5 is explicitly disallowed** by project rules. Choice M3 is infeasible at full scale. The practical Stage 5 menu is M1 + M2 + (sample-based) M3/M4.

## 3. Per-feature-family handling

### 3.1 Distribution of NaN on the 87-column Clustering Matrix

| Feature family | Cols | NaN pattern | Handling in Stage 5 |
|---|---:|---|---|
| Continuous CORE_6 (opex, receipts, GVA, employment, fixed_owned, tenure_sqrt) | 6 | 0-3% NaN each | **M1 complete-case** is the default |
| Continuous conditional pair (hired MV, net additions) | 2 | 76-80% NaN | **M2 cohort filter** or **M4 sample** — never as part of a general complete-case subset |
| Operational trio (count_other, months, hours) | 3 | 0-5% NaN | Keep with CORE_6; small exclusion |
| Ownership one-hot | 7 | 0% NaN (every row answered) | No missingness; keep in M1 |
| Core categorical one-hots | 21 | 0% NaN on most | No missingness; keep in M1 |
| Conditional categorical one-hots | 26 | 58-99% NaN (parent-child skip) | **Keep as-is** (all-zero one-hot on skipped rows); represents "not applicable" implicitly. See §4 for the b2i227 exception |
| NIC section one-hot | 21 | 0% NaN | No missingness |
| `is_exporter` | 1 | 0% NaN | Keep |

### 3.2 The b2i228-233 ambiguity

See `reports/preprocessing/stage4_conditional_encoding_audit.md`. 3,021 rows (0.42% of L2) have `b2i227 == 1` but NaN on each of b2i228-233. Their one-hot representation (all-zero) is indistinguishable from the 412,748 "parent not applicable" rows that also show all-zero one-hots. Resolution options:

- **Strategy S5C.A (default):** accept the ambiguity. 3,021 rows is small; the distance-metric impact is bounded.
- **Strategy S5C.B (fallback):** Stage 2.3 touch-up rebuild adds `b2i227_applicable` as an Int8 column to the matrix. Only invoked if a Stage 5 sensitivity analysis shows the 3,021 cohort materially affects cluster assignments.

## 4. Applicability masks for the four specialist cohorts

Stage 5 Strategy-C experiments mask each cohort as follows, using row-aligned specialist matrices:

| Cohort | Applicability mask | Eligible rows |
|---|---|---:|
| HWE compensation | `compensation_total_rs.notna()` (NOT `b2i213 == 1`; see Phase 2 closure §4) | 196,650 |
| Detailed ICT | any of the 22 `ict_*` non-null | 321,855 |
| Loans | `outstanding_loan_total_rs_log1p.notna()` | 74,241 |
| Non-market | `is_non_market == 1` | 4,474 |

The specialist matrices preserve the full 712k row set with NaN outside the cohort; Stage 5 applies the mask at clustering time.

## 5. How to report missingness in a Stage 5 experiment

Every Stage 5 experiment must produce a per-cluster manifest that includes:

- n total establishments in cluster
- n establishments that were included in the clustering distance computation
- n establishments assigned via nearest-cluster rule after post-hoc re-inclusion (if applicable)
- Per-feature mean / median on the included subset
- Per-feature NaN count on the included subset (should be 0 under Strategy A)

## 6. What is forbidden under Stage 5 missingness strategy

- Auto-imputation of any kind (mean, median, mode, KNN, IterativeImputer).
- Zero-fill of loans, assets, compensation, or any other financial / asset variable.
- Clipping, winsorizing, or deletion of extreme non-null values as "missingness handling".
- "Flag + impute" patterns in which a `_is_missing` indicator column is added alongside an imputed value — imputation is still forbidden.
- Silent row drop without reporting the excluded count and the per-feature NaN pattern that caused the drop.

## 7. Guardrails

- The Clustering Matrix v1 is **not altered** by any Stage 5 missingness strategy. Masks are applied at clustering time; the on-disk matrix remains the one described in the Phase 2 closure report.
- The canonical Stage 2.2 master is **not read** by Stage 5 (except via the row-aligned derivatives). Its SHA is unchanged.
