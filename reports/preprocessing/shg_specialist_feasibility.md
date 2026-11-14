# SHG Specialist Cohort — Feasibility Scoping

**Date (local):** 2026-11-09.
**Status:** Read-only scoping. **No specialist matrix built. No clustering fitted.**
**Supporting CSV:** `reports/preprocessing/specialist_cohorts/shg_feature_coverage.csv`.

## 1. Cohort identification

**Rule:** `ownership_form == "SHG"` (derived from Vol II item 204 code 6, Rule 13-neutralised).

| | Value |
|---|---:|
| SHG rows (unweighted) | **23,137** |
| SHG weighted `sum(mlt)` | 297,145,996 |
| Intersection with NIC-K | 23,137 (100% of SHGs are NIC-K; see `specialist_cohort_reconciliation.md`) |

## 2. Per-feature coverage on the 23,137 SHG cohort

Full detail in `shg_feature_coverage.csv`. Headlines:

### 2.1 Strong signals (> 60% non-null on SHG) — candidates for SHG matrix

| Feature | Non-null | Non-null % | Notes |
|---|---:|---:|---|
| `receipts_component_sum_rs` | 23,137 | **100.0%** | universal |
| `gross_value_added_market_rs` | 23,136 | **100.0%** | 1 NaN only (surprisingly high given SHG's unusual accounting) |
| `tenure_under_current_owner_at_location` | 23,094 | **99.8%** | 43 invalid-year rows |
| `b2i211` (banking access code) | 23,137 | **100.0%** | SHGs typically have a documented account type |
| `b2i213` (establishment type, HWE vs own-account) | 23,137 | **100.0%** | SHGs classified; but b2i213 = 1 (HWE) should be rare — needs a per-cohort check |
| `b2i217` (months operated) | 23,137 | **100.0%** | universal |
| `b2i218` (hours per day) | 23,137 | **100.0%** | universal |
| `b2i220` (is_exporter) | 23,137 | **100.0%** | universal; SHGs will overwhelmingly be `2 = no` |
| `b2i222` (uses computer) | 23,137 | **100.0%** | — |
| `b2i223` (uses internet) | 23,137 | **100.0%** | — |
| `b2i227` (any registration) | 23,137 | **100.0%** | — |
| `opex_total_rs` | 18,747 | **81.0%** | strong signal with 19% NaN |
| `outstanding_loan_total_rs` | 16,252 | **70.2%** | strong signal for SHG finance |
| `outstanding_loan_interest_total_rs` | 15,947 | **68.9%** | strong signal |
| `loans_source_count` | 16,254 | **70.3%** | strong signal |
| `loans_collateral_free_or_subsidized_any` | 16,232 | **70.2%** | strong signal |
| `fixed_assets_owned_market_value_rs` | 14,734 | **63.7%** | moderate; many SHGs don't have conventional owned fixed assets |

### 2.2 Weak signals (unsuitable for SHG matrix by default)

| Feature | Non-null | Non-null % | Reason |
|---|---:|---:|---|
| `employment_total_headcount` | 3,517 | **15.2%** | SHG members are not "workers" in Vol II Block 8 sense; this is the structural NaN that drives SHG exclusion from CORE_3 |
| `l15_record_present` | 1,965 | **8.5%** | SHGs rarely answer the ICT block (Block 13 is applicability-restricted to b2i222 or b2i223 = 1) |
| `b2i208` (count of other economic activities) | **0** | **0.0%** | Not asked of SHGs per Vol II skip (all NaN) |

## 3. Semantic suitability (conventional enterprise measures vs SHG reality)

### 3.1 Employment
SHG members are shareholders / savers / borrowers, not employees. The 15% of SHGs that have a non-null `employment_total_headcount` likely reflect a small paid staff (e.g., an SHG federation with hired coordinators). The headline-headcount concept does not represent SHG scale. **Use of `employment_total_headcount` as a scale proxy for SHGs is semantically defective.**

### 3.2 Revenue (receipts)
SHGs report their interest receipts, member savings inflows, and intermediated loan receipts under L6. The 100% coverage suggests the variable is universally observable and semantically meaningful as an SHG scale proxy.

### 3.3 Operating expenses
Mostly observed (81%). Captures administrative cost. Different concept than a trading enterprise's opex.

### 3.4 Fixed assets (owned market value)
64% coverage. Interpretation varies: some SHGs own meeting-room furniture or a small office, most hold only financial instruments. **Not a reliable SHG scale proxy.**

### 3.5 GVA (market)
Puzzlingly 100% populated on SHGs. Vol II's item 769 formula `766 − 765` is defined for market establishments. SHGs with b2i209 = 3 (not an NPI) and b2i202b ≠ 70100 would fall in the market calculation. Needs an audit to ensure the computed GVA is economically meaningful (not just an accounting artifact of thin-margin financial intermediation). Item 209 describes NPI status and income source; it is not itself a market/non-market classification.

### 3.6 Loans
Loan features cover ~70% of SHGs. This is the **distinguishing dimension** for SHG analysis: SHGs are essentially credit cooperatives, and their outstanding loan positions + lender diversification + collateral-free share are the signals that most differentiate SHGs from other informal enterprises.

### 3.7 Tenure
99.8% coverage. Semantically applicable — the "years under current ownership / at present location" for an SHG is the group's years of operation.

### 3.8 Structural flags
All universally populated. b2i211 (banking access) is particularly informative for SHGs (most SHGs maintain an account, which the b2i211 code distinguishes).

## 4. Recommended SHG specialist feature set (TO BE APPROVED)

**Proposed SHG matrix (planned, NOT built):**

| Feature | Rationale | Expected coverage on SHG cohort |
|---|---|---:|
| `receipts_component_sum_rs_log1p` | universal SHG scale | 100% |
| `tenure_years_sqrt` | group age / stability | 99.8% |
| `outstanding_loan_total_rs_log1p` | characteristic SHG signal | 70% |
| `outstanding_loan_interest_total_rs_log1p` | debt cost | 69% |
| `loans_source_count` (discrete) | lender diversification | 70% |
| `loans_collateral_free_or_subsidized_any` (binary) | access-to-finance signal | 70% |
| `b2i211` one-hot (banking access, 3 levels) | account structure | 100% |
| `b2i220_is_exporter` (binary) | expected near-constant; include for completeness | 100% |
| `opex_total_rs_log1p` | administrative cost | 81% |
| `fixed_assets_owned_market_value_rs_log1p` | small secondary signal | 64% |

**Explicitly excluded from the SHG matrix:**
- `employment_total_headcount` — structurally inapplicable
- L15 ICT indicators — 8.5% coverage; too sparse
- NIC section one-hot — essentially constant (all K) within SHG cohort; no discriminating power

Expected matrix shape: ~10 columns × 23,137 rows; NaN preserved for the conditional loan / opex / fixed-asset features.

## 5. Complete-case eligibility within the SHG cohort

Using the proposed SHG feature set:

- **All-non-null on the 10 proposed features:** requires receipts + tenure + loans (4) + banking + exporter + opex + fixed-assets owned to all be present. Expected cohort size ≈ min(70%) ≈ **16,200 complete-case SHGs**. The rest would be handled via sub-cohort filtering at clustering time.

## 6. Alternatives if SHG specialist is not built

Option A: **Report SHGs as `OUT_OF_CLUSTER_SCOPE`** — label all 23,137 SHGs as a separate "SHG" cluster-label at profiling time, do not partition them further. Costs: no within-SHG differentiation.

Option B: **Collapse SHG + NIC-K into a single "financial intermediation" specialist cohort.** Given 100% SHG ∈ NIC-K and 89.3% NIC-K ∈ SHG, a single specialist run covering all 25,897 NIC-K establishments achieves nearly the same coverage with one analysis.

**Recommendation:** Option B (unified Financial Intermediation Specialist cohort) is the cleaner reporting approach. See `nic_k_specialist_feasibility.md`.

## 7. Guardrails

- No matrix built. No model fitted.
- Canonical master unchanged.
- All approved Stage 4 outputs unchanged.
- Awaiting explicit approval before any matrix construction.
