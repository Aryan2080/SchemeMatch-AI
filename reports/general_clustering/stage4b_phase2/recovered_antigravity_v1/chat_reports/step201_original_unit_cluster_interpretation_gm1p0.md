# Original-Unit Cluster Interpretation — Gamma 1.0 (`k = 4`, `seed = 20261109`)

**Saved exploratory outputs:** [p2_pilot_v1_original_unit_interpretation_gm1p0](file:///E:/SchemeMatch-AI/reports/general_clustering/stage4b_phase2/p2_pilot_v1_original_unit_interpretation_gm1p0)  
*(Read-only on all original experiment inputs, manifests, and staging artifacts.)*

---

## 1. Scaler & Transformation Pipeline Verification

From [stage1b_scaler_parameters.csv](file:///E:/SchemeMatch-AI/reports/general_clustering/stage1b_scaler_parameters.csv) (`CORE_6` track, `fit_n_discovery = 463,255`), [numerical_matrix_utils.py](file:///E:/SchemeMatch-AI/src/schememmatch/numerical_matrix_utils.py#L170-L213), and [build_numerical_matrices.py](file:///E:/SchemeMatch-AI/scripts/experiments/general_clustering/build_numerical_matrices.py#L291-L305):

- **Scaler type:** `RobustScalerNumPy`: $x_{\text{scaled}} = (z - \text{center\_median}) / \text{scale\_iqr}$, where $z = t(x)$.
- **Clipping:** **None.** No clipping or winsorization was applied.
- **Exact pre-transforms & inverses (all strictly monotonic and valid for inverse transformation):**
  - `log1p` ($z = \ln(1 + x)$, inverse $x = e^z - 1$): `receipts_component_sum_rs`, `employment_total_headcount`, `opex_total_rs`, `fixed_assets_owned_market_value_rs`.
  - `sqrt_nonneg` ($z = \sqrt{x}$, inverse $x = z^2$): `tenure_under_current_owner_at_location`.
  - `signed_log1p` ($z = \text{sign}(x)\ln(1+|x|)$, inverse $x = \text{sign}(z)(e^{|z|}-1)$): `gross_value_added_market_rs` (preserves legitimate negatives).
- **Precision note:** `stage1b_scaler_parameters.csv` rounds `center_median` and `scale_iqr` to 6 decimals, giving ~`1e-4`–`1e-6` rounding error on inverse-transformed integers.

---

## 2. Original-Unit Numerical Cluster Profiles

*Saved in [original_unit_cluster_profiles.csv](file:///E:/SchemeMatch-AI/reports/general_clustering/stage4b_phase2/p2_pilot_v1_original_unit_interpretation_gm1p0/original_unit_cluster_profiles.csv). All features have `0` missing values.*

| Cluster (`n`, `%`) | `receipts_component_sum_rs` (INR) med [P25–P75] (P95) | `employment_total_headcount` (workers) med [P25–P75] (max) | `tenure_under_current_owner` (years) med [P25–P75] | `opex_total_rs` (INR) med [P25–P75] | `gross_value_added_market_rs` (INR) med [P25–P75] | `fixed_assets_owned_market_value_rs` (INR) med [P25–P75] |
|---|---|---|---|---|---|---|
| **0** (`913`, `4.57%`) | `₹4,85,600` [`₹2.19L–₹18.99L`] (`₹2.07Cr`) | `9` [`6–14`] (`120`) | `10` [`5–17`] | `₹33,810` [`₹16.0k–₹75.4k`] | `₹1,59,821` [`₹1.03L–₹3.07L`] | `₹14,53,000` [`₹5.71L–₹42.00L`] |
| **1** (`9,585`, `47.93%`) | `₹26,500` [`₹15.0k–₹53.1k`] (`₹1.82L`) | `1` [`1–1`] (`5`) | `7` [`4–12`] | `₹1,679` [`₹900–₹3,218`] | `₹11,147` [`₹7.5k–₹15.7k`] | `₹1,12,300` [`₹49.5k–₹2.49L`] |
| **2** (`5,136`, `25.68%`) | `₹1,25,531` [`₹61.3k–₹3.12L`] (`₹11.95L`) | `2` [`2–3`] (`10`) | `7` [`4–13`] | `₹6,640` [`₹3.9k–₹11.4k`] | `₹30,850` [`₹20.7k–₹47.0k`] | `₹2,10,750` [`₹84.5k–₹4.98L`] |
| **3** (`4,366`, `21.83%`) | `₹3,120` [`₹1,200–₹5,000`] (`₹8,000`) | `1` [`1–1`] (`35`) | `6` [`3–12`] | `₹380` [`₹160–₹820`] | `₹3,350` [`₹2.0k–₹5.4k`] | `₹88,260` [`₹38.5k–₹2.04L`] |

*(Means & SDs: Cluster 0 receipts mean `₹63.52L` SD `₹3.18Cr`, GVA mean `₹6.73L`, fixed assets mean `₹39.81L`; Cluster 2 receipts mean `₹3.41L`; Cluster 1 receipts mean `₹51,167`; Cluster 3 receipts mean `₹3,518`, GVA min `-₹28,850`.)*

---

## 3. Employment Distribution Analysis

*Saved in [employment_distribution_analysis.csv](file:///E:/SchemeMatch-AI/reports/general_clustering/stage4b_phase2/p2_pilot_v1_original_unit_interpretation_gm1p0/employment_distribution_analysis.csv).*

- **Zero employment = `0.00%` (`0` rows) in all four clusters.** Every observation inverse-transforms to a positive integer headcount (max rounding error `0.000154`).
- **Why scaled space showed `P25 = P50 = P75 = 0.0000` in Clusters 1 & 3:** `RobustScalerNumPy` centers at `center_median = 0.693147 = ln(2) = log1p(1)`, so **`x_scaled = 0.0000` equals `1` worker** (not `0` workers).
- **Exact headcount ties:**
  - **Cluster 0:** `100.00%` have `≥ 3` workers (`min=3`, `P50=9`, `max=120`).
  - **Cluster 1:** `85.55%` (`8,200`) have `1` worker; `13.77%` (`1,320`) have `2` workers; `0.68%` (`65`) have `3–5` workers.
  - **Cluster 2:** `12.05%` (`619`) have `1` worker; `50.33%` (`2,585`) have `2` workers; `37.62%` (`1,932`) have `3–10` workers.
  - **Cluster 3:** `91.27%` (`3,985`) have `1` worker; `6.44%` (`281`) have `2` workers; `2.29%` (`100`) have `3–35` workers.

---

## 4. Categorical Interpretation (with Verified Codebook Meanings)

From [stage4b_categorical_feature_manifest_v1.csv](file:///E:/SchemeMatch-AI/reports/general_clustering/stage4b_phase1/stage4b_categorical_feature_manifest_v1.csv) (ASUSE 2025 Vol. II Schedule ESU):
- **`ownership_form` (`b2i204`, gender-neutral):** `PROPRIETARY` dominates Clusters 1 (`99.67%`), 3 (`98.49%`), and 2 (`98.03%`). Cluster 0 is `77.44%` `PROPRIETARY`, `12.60%` `SOCIETY_TRUST_ASSOCIATION`, `5.81%` `PARTNERSHIP_OTHER_HOUSEHOLDS`.
- **`nic_section` (`b2i202a`):**
  - Cluster 0: `C — Manufacturing` (`33.19%`), `G — Wholesale/retail` (`19.39%`), `P — Education` (`18.84%`).
  - Cluster 1: `G` (`28.10%`), `C` (`19.54%`), `H — Transportation/storage` (`17.44%`).
  - Cluster 2: `G` (`42.00%`), `C` (`19.67%`), `I — Accommodation/food` (`16.65%`).
  - Cluster 3: `C` (`42.67%`), `S — Other service` (`21.14%`), `L — Real estate` (`18.69%`).
- **`b2i227` (registered under any act/authority):** Cluster 0 `92.66%` Yes; Cluster 2 `68.65%` Yes; Cluster 1 `35.83%` Yes; Cluster 3 `10.15%` Yes.
- **`b2i222` (used computer(s) during last 365 days):** Cluster 0 `57.06%` Yes; Cluster 2 `11.76%` Yes; Cluster 1 `3.27%` Yes; Cluster 3 `1.69%` Yes.
- **`b2i223` (used internet during last 365 days):** Cluster 0 `85.87%` Yes; Cluster 2 `75.33%` Yes; Cluster 1 `39.48%` Yes; Cluster 3 `23.29%` Yes.

---

## 5. Four-Cluster Business Peer-Group Interpretation

- **Cluster 0 (`4.57%`) — Larger Multi-Worker Registered Enterprises:** Median `9` workers, median receipts `₹4.86L`, median fixed assets `₹14.53L`, `92.7%` registered, `85.9%` internet use, `57.1%` computer use, and `22.6%` non-proprietary ownership. High financial skew (`SD ₹3.18Cr` receipts).
- **Cluster 2 (`25.68%`) — Small 2–3 Worker Established Proprietary Enterprises:** Median `2` workers, median receipts `₹1.26L`, `98.0%` proprietary, `68.7%` registered, `75.3%` internet use, concentrated in trade (`42.0%`), manufacturing (`19.7%`), and food/accommodation (`16.7%`).
- **Cluster 1 (`47.93%`) — Solo Proprietary Moderate-Receipts Micro-Enterprises:** `85.6%` 1-worker, median receipts `₹26,500`, `99.7%` proprietary, `35.8%` registered, `39.5%` internet use. **Broadness assessment:** Cluster 1 is **broad** (`47.9%` of sample across `13` NIC sections, receipts `₹200`–`₹14.99L`); for practical SchemeMatch peer-group discovery, UI/backend faceting by `nic_section` or `b2i227` within Cluster 1 is advisable without refitting `k=4`.
- **Cluster 3 (`21.83%`) — Solo Proprietary Very-Low-Receipts Unregistered Enterprises:** `91.3%` 1-worker, median receipts `₹3,120`, `89.9%` unregistered (`b2i227 = No`), `98.3%` no computer, concentrated in manufacturing (`42.7%`), other services (`21.1%`), and real estate (`18.7%`).

---

## 6. Governance Boundaries, Limitations & Recommendations

- **Mandatory governance distinctions:**
  - Operational receipts (`receipts_component_sum_rs`) are **not** statutory annual turnover; market GVA (`gross_value_added_market_rs`) is **not** personal net income; fixed asset market value is **not** statutory eligible plant & machinery investment; owner tenure is **not** statutory enterprise age; `ownership_form` does **not** establish gender or caste.
  - **Cluster membership is peer-group context only — never a statutory eligibility decision.** Official scheme rules and independently verified applicant facts remain the sole basis for eligibility; unknown statutory facts must remain `NEEDS_VERIFICATION`.
- **Limitations & next steps:** Preliminary single-seed (`20261109`), 20,000-row Discovery sample only. Next: (1) verify seed stability (`seed=20261110` on `gm=1.0`), (2) evaluate full Discovery & Validation generalization + post-hoc fairness audit, (3) add sector/registration faceting inside Cluster 1 for peer-group display.