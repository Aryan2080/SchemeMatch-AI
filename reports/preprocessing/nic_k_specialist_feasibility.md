# NIC-K Specialist Cohort — Feasibility Scoping

**Date (local):** 2026-11-09.
**Status:** Read-only scoping. **No specialist matrix built. No clustering fitted.**
**Supporting CSVs:** `reports/preprocessing/specialist_cohorts/nic_k_feature_coverage.csv`, `nic_k_subsector_counts.csv`.

## 1. Cohort identification

**Rule:** `b2i202a ∈ {64, 65, 66}` → NIC-2008 section K (financial and insurance activities).

| | Value |
|---|---:|
| NIC-K rows (unweighted) | **25,897** |
| NIC-K weighted `sum(mlt)` | 327,377,058 |
| Intersection with SHG | **23,137** (89.3% of NIC-K are SHGs) |
| NIC-K ∖ SHG (non-SHG NIC-K) | **2,760** |

## 2. NIC-K sub-sector composition

The Section-K definition spans three 2-digit divisions in the official NIC-2008 hierarchy:

| NIC-2008 2-digit division | Label | n ASUSE establishments | % of NIC-K |
|---|---|---:|---:|
| **64** | Financial service activities (excl. insurance and pension funding) | **24,204** | **93.46%** |
| 66 | Activities auxiliary to financial service and insurance | 1,693 | 6.54% |
| 65 | Insurance, reinsurance and pension funding | **0** | 0.00% |

**NIC-K in ASUSE 2025 is overwhelmingly Division 64** (financial intermediation — micro-credit, chit funds, moneylenders, SHGs classified under 64309). Division 65 (insurance / pension) is empty. Division 66 (auxiliary services like brokerage) is a 1,693-row tail.

## 3. Feature coverage on the 25,897 NIC-K cohort

Full detail in `nic_k_feature_coverage.csv`. Pattern is nearly identical to the SHG cohort (because 89.3% of NIC-K is SHG):

### 3.1 Strong signals (> 60% non-null)
- `receipts_component_sum_rs` (100%)
- `gross_value_added_market_rs` (near-100%)
- `tenure_under_current_owner_at_location` (≈ 99.8%)
- Loans features (~70% each): outstanding total, interest, source count, collateral-free flag
- All universal L2 flags: b2i211, b2i213, b2i217, b2i218, b2i220, b2i222, b2i223, b2i227

### 3.2 Weak signals
- `employment_total_headcount` (~20%): dominated by the SHG sub-cohort's 15% signal; the non-SHG NIC-K (2,760 rows) may have higher coverage but is small
- `l15_record_present` (~15%): rarely answered
- `b2i208` (0% on SHG subset)

## 4. Sub-sector segmentation decision

**Should Division 64 vs Division 66 be clustered together or separately?**

Arguments for treating them together:
- Both fall under the same NIC-2008 section K.
- The 1,693 Division-66 (auxiliary) rows are too few for a stable standalone clustering.
- Shared feature structure (loans, receipts, no employment) applies to both.

Arguments for treating them separately:
- Division 64 is the operating financial-intermediation business (lending, SHG, chit funds).
- Division 66 is auxiliary services (brokerage, financial advisory) — a different economic concept.

**Recommendation:** treat together as "Financial Intermediation" specialist cohort (25,897 establishments), with a `nic_division_in_cohort` tag (64 or 66) carried alongside for post-clustering stratified reporting. No separate matrix for Division 66.

## 5. Unified "Financial Intermediation" specialist cohort proposal

**Scope:** all 25,897 NIC-K establishments (which contains all 23,137 SHGs plus 2,760 non-SHG NIC-K). This supersedes the earlier proposal of a separate SHG matrix AND a separate NIC-K matrix (see `shg_specialist_feasibility.md` §6 Option B).

### 5.1 Why unification is preferred

- 100% of SHGs are NIC-K; no coverage gain from maintaining two cohorts.
- Avoids double-counting SHGs in population-level reporting.
- Single clustering run; one validation pass; one reporting lane.
- The 2,760 non-SHG NIC-K rows get clustered with the SHG cohort using the same financial-features definition — no loss of representation.
- Post-clustering stratification by `ownership_form` and `nic_division` recovers the SHG-vs-non-SHG distinction when it matters.

### 5.2 Proposed Financial-Intermediation specialist feature set (TO BE APPROVED)

Same 10-column set as the SHG-only proposal in `shg_specialist_feasibility.md` §4, applied to the 25,897 NIC-K cohort:

| Feature | Expected coverage on NIC-K cohort |
|---|---:|
| `receipts_component_sum_rs_log1p` | 100% |
| `tenure_years_sqrt` | ≈ 99.8% |
| `outstanding_loan_total_rs_log1p` | ~70% |
| `outstanding_loan_interest_total_rs_log1p` | ~69% |
| `loans_source_count` | ~70% |
| `loans_collateral_free_or_subsidized_any` | ~70% |
| `b2i211` (banking access) one-hot (3 levels) | 100% |
| `b2i220_is_exporter` (binary) | 100% |
| `opex_total_rs_log1p` | ~81% |
| `fixed_assets_owned_market_value_rs_log1p` | ~63-64% |

Also carry two post-hoc stratification keys (NOT fed to the distance):

- `is_shg` (boolean from ownership_form == 'SHG')
- `nic_division` (64 or 66)

### 5.3 Expected complete-case cohort within NIC-K

Requiring all 10 features non-null ≈ **~18,000-19,000** complete-case rows (bottleneck is the 70% loans features). Remaining ~7,000 can be clustered with a sub-feature set (receipts + tenure + banking + exporter + opex + fixed-assets owned) or treated as `OUT_OF_SPECIALIST_SCOPE`.

## 6. Overlap handling with other cohorts

| Cohort | NIC-K establishments it contains |
|---|---:|
| T1 CORE_3 included | 6,250 of 25,897 (~24% of NIC-K in T1) |
| T1 CORE_3 excluded | 19,647 (SHG and NIC-K excluded is 19,625; NIC-K only excluded is 22) |
| T2 CORE_6 included | 5,637 of 25,897 (~22%) |
| T2 CORE_6 excluded | 20,260 |
| HWE compensation view | subset (NIC-K entities that pay salaries — likely small) |
| Loans view (10.4% of L2) | large overlap (NIC-K are borrowers by nature) |

**Overlap handling rule (from the revised `hybrid_reporting_architecture.md`, 2026-11-09):** an establishment can appear in T1 CORE_3 AND the specialist Financial-Intermediation cohort. T1, T2, and T3 are **independent analytical label layers** and overlap by design. Anti-double-counting in population totals is enforced by a **separate** exclusive population-scope partition (`FINANCIAL_INTERMEDIATION_SPECIALIST` > `NON_MARKET_SPECIALIST` > `GENERAL_CORE3` > `OUT_OF_CLUSTER_SCOPE`), applied once per establishment. A NIC-K establishment that is also CORE_3 eligible carries `population_scope = FINANCIAL_INTERMEDIATION_SPECIALIST` (wins by priority) AND `t1_label = T1_<k>` AND `t3_financial_intermediation_label = FI_<k>` simultaneously; the T-labels are reported within their own eligibility cohorts, never summed into population totals.

## 7. Guardrails

- No matrix built. No model fitted.
- Canonical master unchanged.
- All approved Stage 4 outputs unchanged.
- Awaiting explicit approval before any matrix construction.
