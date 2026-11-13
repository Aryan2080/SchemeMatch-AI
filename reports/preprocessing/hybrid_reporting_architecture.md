# Hybrid Reporting Architecture — T1 / T2 / T3 and Population Scopes

**Date (local):** 2026-11-09 (revised).
**Status:** Design-only. **No model fitted. No cluster labels.** Defines the final-report rules for a future Stage 5 run; nothing is executed here.

## 0. What changed in this revision (2026-11-09)

The earlier version collapsed two concepts into a single "primary-assignment" cascade:

1. **Which analytical label layer applies** (CORE_3 / CORE_6 / specialist).
2. **Which exclusive population scope an establishment lives in** (for anti-double-counting).

Per the latest user authorization, these are **separated**:

- **T1 / T2 / T3 are independent analytical label layers.** A single establishment can receive T1, T2, and T3 labels concurrently, each answering a different analytical question. They are NOT a cascade.
- **Exclusive population scopes** (FINANCIAL_INTERMEDIATION_SPECIALIST > NON_MARKET_SPECIALIST (if not FI) > GENERAL_CORE3 > OUT_OF_CLUSTER_SCOPE) are a separate, strictly-partitioned classification used for population totals and anti-double-counting. CORE_6 eligibility is a boolean subset indicator **within** GENERAL_CORE3; it is not its own scope and never diverts an establishment out of GENERAL_CORE3.

The two systems coexist. Both are reported.

## 1. T1 / T2 / T3 — three independent analytical label layers

A **label layer** answers one analytical question. An establishment that is eligible for a layer carries that label; an establishment that is not eligible carries `NULL` for that layer. Layers are independent: being labelled in one does not preclude being labelled in another.

| Layer | Analytical question | Eligibility | Cohort size | Weighted share of L2 |
|---|---|---|---:|---:|
| **T1 Broad** | Where does this establishment sit on the three universally-observable dimensions? | CORE_3 complete-case (receipts, employment, tenure all non-null) | 689,744 | 96.54% |
| **T2 Secondary (higher detail)** | Where does this establishment sit on the fuller 6-feature picture? | CORE_6 complete-case (CORE_3 + opex + GVA + fixed-assets owned) | 667,520 | 92.75% |
| **T3 Specialist** | Where does this establishment sit **within its specialist cohort's own feature space**? | Membership in a specialist cohort (per §3) | varies | varies |

### 1.1 Nesting within the T1/T2 layers

**CORE_6 ⊂ CORE_3 by construction** (CORE_6 features are a superset of CORE_3 features; a row passes CORE_6 only if it also passes CORE_3). Therefore T2 ⊂ T1 at the eligibility level. A CORE_6-eligible establishment carries **both** T1 and T2 labels concurrently — T2 is not a diversion out of T1.

**Worked example 1 — a CORE_6-eligible HWE establishment (GENERAL_CORE3 scope):**

| Field | Value |
|---|---|
| Establishment key | `fsu=12345, segno=1, sss=03, estno=004` |
| NIC section | G (wholesale and retail trade) — NOT NIC-K |
| `is_non_market` | 0 |
| CORE_3 eligible? | yes (all three features non-null) |
| CORE_6 eligible? | yes (all six features non-null) |
| In specialist cohort(s)? | HWE-compensation (hired at least one worker with observed compensation) |
| **Population scope** | **`GENERAL_CORE3`** (not FI — not NIC-K; not non-market — `is_non_market == 0`; CORE_3 eligible → wins the residual scope) |
| T1 label | `T1_4` (its T1 cluster assignment in the future Stage 5 run) |
| T2 label | `T2_2` (its T2 cluster assignment) |
| T3 label(s) | `t3_hwe_compensation_label = HWE_COMPENSATION_1`; every other T3 column `NULL` |
| `is_core6_eligible` indicator | `True` |

**Anti-double-counting enforcement for this establishment:** it counts once in the population total via its population scope `GENERAL_CORE3`. Its T1, T2, and T3 labels are three independent views of the same row; they do not create three rows.

**Worked example 2 — a CORE_3-eligible NIC-K SHG (FINANCIAL_INTERMEDIATION_SPECIALIST scope):**

This example demonstrates the priority rule: an establishment that is both CORE_3 eligible AND in the FI cohort gets the FI scope (which wins by priority), NOT `GENERAL_CORE3`.

| Field | Value |
|---|---|
| Establishment key | `fsu=67890, segno=2, sss=11, estno=002` |
| NIC section | K (financial intermediation) — in the FI cohort |
| `ownership_form` | SHG |
| `is_non_market` | 0 |
| CORE_3 eligible? | yes (receipts, employment, tenure all non-null — SHGs are usually CORE_3 excluded because of employment NaN, but this particular SHG has a small paid staff and reports a headcount) |
| CORE_6 eligible? | no (missing `fixed_assets_owned_market_value_rs` — typical SHG pattern) |
| In specialist cohort(s)? | FI (every NIC-K establishment is in the FI cohort) |
| **Population scope** | **`FINANCIAL_INTERMEDIATION_SPECIALIST`** (wins by priority: FI > NON_MARKET > GENERAL_CORE3 > OUT_OF_CLUSTER_SCOPE). The establishment is **NOT** reported in `GENERAL_CORE3`, even though it is CORE_3 eligible |
| T1 label | `T1_7` (CORE_3 eligible, so T1 label populated — the T-layer is INDEPENDENT of the scope) |
| T2 label | `NULL` (not CORE_6 eligible — T2 defined only on CORE_6) |
| T3 label(s) | `t3_financial_intermediation_label = FI_3` (the T3 label corresponding to the primary FI cohort clustering); every other T3 column `NULL` |
| `is_core6_eligible` indicator | `False` |

**Priority-rule check:** this establishment is CORE_3 eligible, which would qualify it for GENERAL_CORE3 — but FI wins by priority. Its population-total row is counted exactly once, in the FI bucket. Simultaneously it carries a T1 label (not nullified by scope assignment) because the T-layers are independent. The T2 label is NULL only because the establishment fails CORE_6 eligibility on the fixed-assets feature; this is a layer-eligibility condition, not a scope condition.

**The critical rule:** `population_scope == FINANCIAL_INTERMEDIATION_SPECIALIST` and `t1_label IS NOT NULL` can coexist on the same row. The scope is the anti-double-counting partition; the T-labels are the analytical views.

### 1.2 Why layers are independent and not a cascade

Running T1/T2/T3 as a cascade (as the earlier version of this document did) loses information:

- A cascade with "T3 wins" discards the T1 and T2 labels for an establishment in a specialist cohort. The question "how does this specialist establishment compare on CORE_3?" becomes unanswerable.
- A cascade with "T2 wins" discards the T1 label for all 667,520 CORE_6-eligible rows. The CORE_3 segmentation becomes unusable for comparison.
- Independent layers keep every analytical view available. Anti-double-counting is enforced by the separate population-scope partition (§2), not by the labels themselves.

## 2. Exclusive population scopes — strictly partitioned

Anti-double-counting lives in a separate, strictly-partitioned classification: the **population scope**. Each of the 712,651 establishments gets **exactly one** scope value. Scopes are mutually exclusive; they do sum to the full population.

### 2.1 The four scopes and their assignment rule

Apply the first matching rule (first match wins):

1. **`FINANCIAL_INTERMEDIATION_SPECIALIST`** — any establishment in the FI cohort (NIC-K, 25,897 rows), whether or not it is also CORE_3 / CORE_6 eligible.
2. **`NON_MARKET_SPECIALIST`** — any establishment with `is_non_market == 1` (4,474 rows) that is NOT already in scope 1. In practice the FI/non-market overlap is <50 rows; those stay in FI.
3. **`GENERAL_CORE3`** — any establishment NOT in scope 1 or 2 that IS CORE_3 eligible (all of receipts, employment, tenure non-null). This is the broad general-economy scope. **CORE_6 eligibility is an indicator variable within this scope, not its own scope.**
4. **`OUT_OF_CLUSTER_SCOPE`** — the residual: not FI, not non-market, not CORE_3 eligible. Expected ~3,282 rows (the 22,907 CORE_3 excluded minus the 19,625 recovered by the FI specialist cohort, minus a small number of non-market CORE_3-ineligible rows).

### 2.2 Why CORE_6 eligibility is NOT a scope

Treating CORE_6 as a separate scope would partition GENERAL_CORE3 into "has CORE_6" vs "CORE_3 only." Two downsides:

- Anti-double-counting does not require CORE_6 to be exclusive — every CORE_6 row is already CORE_3 eligible, so it fits naturally inside GENERAL_CORE3.
- Users want to compare CORE_3 clusters that contain the same establishments regardless of CORE_6 eligibility. Splitting the scope breaks that comparison.

Instead, `is_core6_eligible: bool` is an **indicator column** on the establishment-level reporting table. The T2 label is `NULL` for establishments where `is_core6_eligible == False`, and populated otherwise. The T1 label is populated for everyone in GENERAL_CORE3.

### 2.3 Population-scope partition — numbers (expected)

| Scope | Rule | Expected rows |
|---|---|---:|
| FINANCIAL_INTERMEDIATION_SPECIALIST | NIC-K section | 25,897 |
| NON_MARKET_SPECIALIST | non-market AND not FI | ~4,450 |
| GENERAL_CORE3 | CORE_3 eligible AND not FI AND not non-market | **~679,022** |
| OUT_OF_CLUSTER_SCOPE | residual | ~3,282 |
| **TOTAL** | partition, no overlap | **712,651** |

GENERAL_CORE3 is approximate because the exact FI/non-market/CORE_3 overlap counts depend on the canonical master; a validation script will compute the exact partition when the final-report machinery is built.

### 2.4 Why FI > NON_MARKET > GENERAL_CORE3 and not another ordering

- FI first because it is the most structurally-distinct cohort (SHGs have no conventional employees; NIC-K-only have distinct financial-service features). Running FI through GENERAL_CORE3 clustering would misrepresent them even more than CORE_6 misrepresents them (see `core6_selection_bias_assessment.md`).
- Non-market second because its economic logic (production for own use / public good) is incompatible with revenue-based clustering.
- GENERAL_CORE3 catches the broad universe.
- OUT_OF_CLUSTER_SCOPE is an honest label for the residual that no clustering can reliably assign.

Reordering any of these would re-introduce the double-counting problems §2.1 solves.

## 3. T3 specialist cohorts — approved vs proposed

Specialist cohorts define T3 **label layers**. Multiple T3 labels can coexist on one establishment (an HWE-compensation establishment that also has loans carries both `HWE_COMPENSATION_<k>` and `LOANS_<k>` T3 labels). Only the population-scope rule (§2) prevents double-counting in population totals.

### 3.1 Approved and already built (Stage 4 Phase 2 matrices)

| T3 cohort | Rows | Matrix (data/processed/feature_selection/) |
|---|---:|---|
| Non-Market | 4,474 | `candidate_matrix_non_market.parquet` |
| HWE compensation | 196,650 | `candidate_matrix_hwe_compensation.parquet` |
| Detailed ICT | 321,855 | `candidate_matrix_ict_detailed.parquet` |
| Loans / borrowers | 74,241 | `candidate_matrix_loans.parquet` |

### 3.2 Proposed, not yet built

| T3 cohort | Rows | Status |
|---|---:|---|
| **Financial Intermediation (FI)** (NIC-K) | 25,897 | Heterogeneity assessed in `fi_heterogeneity_assessment.md`; **feature-set still awaiting approval** (Option B/C/D). Matrix NOT yet built. |

### 3.3 Why T3 cohorts are views, not partitions

Specialist cohorts overlap heavily:
- A CORE_3 establishment can be in HWE AND ICT AND Loans simultaneously.
- A NIC-K establishment can be a borrower (Loans T3) at the same time as being FI (its primary scope).
- An establishment can carry T1 + T2 + three T3 labels.

T3 is a **set of overlapping views**, each answering its own analytical question on its own feature space. The exclusive population-scope partition (§2) is what makes totals add up.

## 4. Reporting discipline

### 4.1 Establishment-level reporting row (one row per establishment)

Every establishment carries this set of fields in the final report table:

| Column | Example | Notes |
|---|---|---|
| Composite key | `fsu=12345, segno=1, sss=03, estno=004` | Rule 3 identifiers |
| `population_scope` | one of {FI, NON_MARKET, GENERAL_CORE3, OUT_OF_SCOPE} | from §2 |
| `t1_label` | `T1_4` or `NULL` | populated for all CORE_3 eligible rows (regardless of scope) |
| `t2_label` | `T2_2` or `NULL` | populated for all CORE_6 eligible rows (regardless of scope) |
| `is_core6_eligible` | `True` / `False` | boolean indicator, not a scope |
| `t3_financial_intermediation_label` | `FI_3` or `NULL` | populated for FI cohort only |
| `t3_non_market_label` | `NON_MARKET_1` or `NULL` | populated for non-market cohort only |
| `t3_hwe_compensation_label` | `HWE_2` or `NULL` | populated for HWE cohort |
| `t3_ict_detailed_label` | `ICT_5` or `NULL` | populated for ICT cohort |
| `t3_loans_label` | `LOANS_1` or `NULL` | populated for Loans cohort |
| `mlt` | 101.3 | Rule 9 (separate from clustering features) |

Each column answers a different question. An establishment can be non-NULL on five of the T-columns simultaneously.

### 4.2 Population-coverage anti-double-counting table

Produced at the end of every Stage 5 run. Use **ONLY** the `population_scope` column for totalling.

| population_scope | Rows | sum(`mlt`) | % of L2 (weighted) |
|---|---:|---:|---:|
| FINANCIAL_INTERMEDIATION_SPECIALIST | 25,897 | ~299.7M | ~3.5% |
| NON_MARKET_SPECIALIST | ~4,450 | … | ~0.6% |
| GENERAL_CORE3 | ~679,022 | … | ~95.3% |
| OUT_OF_CLUSTER_SCOPE | ~3,282 | … | ~0.6% |
| **TOTAL** | **712,651** | **full L2 weight** | **100.00%** |

**The total MUST be 712,651 rows and full `mlt` weight.** If not, the population-scope rule (§2) has a bug; fix before publishing.

T1/T2/T3 labels are **never** aggregated into population totals on their own. They are summarised within their own eligibility cohorts (§4.3, §4.4).

### 4.3 How to describe a T1 result

**Correct:** "Among the 689,744 CORE_3-eligible establishments (96.54% of L2 weighted), T1 cluster T1_3 contains 42,181 establishments. Of these, 38,100 are in `population_scope = GENERAL_CORE3`, 3,900 are in FINANCIAL_INTERMEDIATION_SPECIALIST, and 181 are in NON_MARKET_SPECIALIST."

**Incorrect:** "T1 cluster T1_3 represents 42,181 establishments, which is 6% of unincorporated enterprises." — Omits that T1 is only defined on CORE_3-eligible rows; the 6% share should be of the 689,744 CORE_3 eligible rows, not 712,651.

### 4.4 How to describe a T2 result

**Correct:** "Within the 667,520 CORE_6-eligible establishments (93.67% of L2 unweighted, 92.75% weighted), T2 cluster T2_3 contains 42,181 establishments. Note that T2 is defined on a strict subset of T1's eligibility cohort."

**Incorrect:** "T2 cluster T2_3 represents 6% of the small-enterprise economy" — this extends the T2 share to the full population without accounting for the 45,131 establishments outside CORE_6.

### 4.5 How to describe a T3 result

**Correct:** "Within the 25,897 FI cohort, cluster FI_2 contains 7,042 establishments operating primarily as chit funds. FI_2 members also carry T1 and T2 labels for comparison with the broad segmentation; see cross-tab."

**Incorrect:** "Cluster FI_2 represents 1% of unincorporated enterprises." — Omits the cohort qualifier; FI is only ~3.5% of the full population to begin with.

### 4.6 Cross-layer cross-tabulations

Because the T-layers are independent, their most useful outputs are **cross-tabulations**:

- T1 × T2 (shows whether finer-detail T2 clusters respect the broader T1 structure).
- T1 × T3<cohort> (shows whether a specialist cluster forms a distinctive region of the broad segmentation, or disperses across T1 clusters).
- T3<cohort_a> × T3<cohort_b> (for overlapping cohorts — e.g., HWE × Loans reveals whether borrowing patterns correlate with hiring patterns).

These cross-tabs are the primary scientific output of the hybrid architecture. Collapsing to a single primary cluster (as the earlier version did) would preclude every one of them.

## 5. Where OUT_OF_CLUSTER_SCOPE lands

After the population-scope rule runs, a residual of establishments:

- Is not FI (not NIC-K section).
- Is not non-market.
- Is not CORE_3 eligible.

Composition of the residual (approximate):
- 22,907 CORE_3 excluded total
- Minus ~19,625 that would fall into FINANCIAL_INTERMEDIATION_SPECIALIST (overlap SHG+NIC-K)
- Minus a few non-market rows that are also CORE_3 ineligible
- = **~3,282 OUT_OF_CLUSTER_SCOPE** establishments

They have missing employment AND/OR tenure AND no FI/non-market membership. They are reported explicitly and never silently dropped.

## 6. Rule 11 caveat

Weighted figures throughout (all `mlt`-summed shares) are **descriptive-only**, not design-based variance estimators. Design-based confidence intervals require `statsmodels.stats.weightstats` or an equivalent that consumes the stratum / FSU / sub-stratum variables.

## 7. Stage 5 experiment artefact structure (planned)

Future Stage 5 outputs would land under `data/processed/clustering_experiments/exp_<id>/`:

- `t1_labels.parquet` — (row_id, t1_cluster) for 689,744 CORE_3 eligible rows
- `t2_labels.parquet` — (row_id, t2_cluster) for 667,520 CORE_6 eligible rows
- `t3_financial_intermediation_labels.parquet` — (row_id, fi_cluster) for 25,897 FI rows (if the FI matrix is approved)
- `t3_non_market_labels.parquet` — (row_id, nm_cluster) for 4,474 rows
- `t3_hwe_labels.parquet`, `t3_ict_labels.parquet`, `t3_loans_labels.parquet` — per existing Stage 4 Phase 2 matrices
- `population_scope.parquet` — (row_id, population_scope) for ALL 712,651 rows — the anti-double-counting partition
- `establishment_report_row.parquet` — one row per establishment, all T-labels + population_scope + `mlt` + composite key (the §4.1 table)
- `coverage_table.csv` — the §4.2 population-coverage table

The Entity Key file (`SchemeMatch_Entity_Key_v1.csv`) is used to join these back to the original composite keys.

## 8. Guardrails

- No matrix built. No clustering run. No labels generated.
- `is_shg` and `nic_division` remain stratification / evaluation variables, not T-layer clustering inputs.
- Approved Clustering Matrix v1 (87 cols), Cleaned Enterprise Profiles v1 (67 cols), Enterprise Profiles v1 (61 cols), and the four Stage 4 Phase 2 matrices remain unchanged.
- Canonical Stage 2.2 master unchanged (SHA `6730bb63a11807a0...`).
- All operations on D:.

## 9. Change log

- **2026-11-09, revision:** separated **analytical label layers** (T1/T2/T3, independent) from **exclusive population scopes** (FI > NON_MARKET > GENERAL_CORE3 > OUT_OF_CLUSTER_SCOPE, strictly partitioned). The previous "primary-assignment cascade" that collapsed both concepts into one decision is replaced: an establishment now carries concurrent T-labels and a single population_scope. Anti-double-counting lives in the population_scope partition; the T-layers are free to overlap. Worked example added (§1.1). CORE_6 eligibility is clarified as an indicator variable within GENERAL_CORE3, not its own scope.
