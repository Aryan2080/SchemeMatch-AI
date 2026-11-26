# SchemeMatch Phase 4.1 — Cluster Interpretation & Comparative Analysis (`P2-PILOT`, `gamma=0.5x` vs `gamma=1.0x`)

**Status:** Read-only analysis of verified staging artifacts (not promoted/published)  
**Scope:** Comparative analysis of two independently verified K-Prototypes runs from `stage4b_p2_pilot_core6_v1`  
**Important Governance Notice:** All numerical counts, metrics, and category shares in Sections 1–6 are **verified measurements** computed directly from the frozen staging outputs. Section 7 presents **domain interpretations**, and Sections 8–9 present **governance caveats and recommendations**. In SchemeMatch, unsupervised clusters provide **peer-group context only** and **never** establish statutory scheme eligibility.

---

## 1. Executive Summary & Verification Scope

This report evaluates and compares the two completed and independently verified K-Prototypes clustering runs from the SchemeMatch Phase 4.1 `P2-PILOT` staging directory:

| Attribute | Run 1 (`gm0p5`) | Run 2 (`gm1p0`) |
| :--- | :--- | :--- |
| **Run ID** | `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1` | `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1` |
| **Population / Sample** | 463,255 Discovery rows / 20,000 sampled establishments | 463,255 Discovery rows / 20,000 sampled establishments |
| **Features** | 11 total (6 `RobustScaler` numerical + 5 categorical) | 11 total (6 `RobustScaler` numerical + 5 categorical) |
| **Algorithm / Init / Seed** | K-Prototypes (`k=4`, `Cao`, `seed=20261109`) | K-Prototypes (`k=4`, `Cao`, `seed=20261109`) |
| **Gamma Multiplier / Value** | `0.5x` (`gamma = 0.23389453169200727`) | `1.0x` (`gamma = 0.46778906338401455`) |
| **Final Cost (`cost_`)** | `61,144.4773` | `67,459.9864` |
| **Iterations (`n_iter`)** | `29` | `25` |
| **Fit Duration (`fit_seconds`)** | `25.061 s` | `15.328 s` |

### Key Verified Findings

- **High Structural Stability Across Gamma:** Optimal Hungarian alignment maps `{0: 0, 1: 1, 2: 2, 3: 3}` with **ARI = `0.900790`**, **NMI = `0.876681`**, **V-measure = `0.876681`**, and **`19,355 / 20,000` (`96.78%`)** exact establishment-level agreement.
- **Identical Categorical Prototypes:** All 4 aligned clusters share identical modal categories across all 5 categorical features (`[True, True, True, True, True]`).
- **Minimal Numerical Centroid Drift:** Euclidean (L2) centroid shifts between Run 1 and Run 2 are small across all 4 clusters (`C0: 0.0218`, `C1: 0.0194`, `C2: 0.0756`, `C3: 0.0469`).
- **Consistent 4-Tier Enterprise Structure:** Both runs partition the 20,000-establishment sample into:
  1. **Cluster 0 (~4.5%)**: Larger, multi-worker, formalized enterprises with the highest GVA, receipts, opex, and fixed assets.
  2. **Cluster 1 (~48%–50%)**: Median-scale proprietary micro-enterprises sitting near the Discovery population median across financial and employment metrics.
  3. **Cluster 2 (~24%–26%)**: Mid-scale, growth-oriented commercial/trade establishments with above-median receipts, GVA, and positive headcount.
  4. **Cluster 3 (~21%–22%)**: Low-turnover, low-opex micro-units heavily concentrated in manufacturing with minimal formalization/banking indicators.

---

## 2. Verified Artifact & Feature Reference

### Staging Artifact Locations (Read-Only)

- **Staging Root:**  
  `D:\Unsupervised\data\processed\general_clustering\stage4b_phase2\p2_pilot_v1\runs\.stage4b_p2_pilot_core6_v1.six-run-staging-1cm7grtk`
- **Run 1 (`gm0p5`):**  
  `...\stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1\{sample_assignments.parquet, prototypes.json, worker_result.json, run_manifest.json}`
- **Run 2 (`gm1p0`):**  
  `...\stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1\{sample_assignments.parquet, prototypes.json, worker_result.json, run_manifest.json}`
- **Visualizations Directory:**  
  `D:\Unsupervised\reports\figures\phase4_1_cluster_analysis\`

### Feature Set (11 Clustering Inputs)

- **6 Numerical Features (scaled via `RobustScaler` fitted on `463,255` Discovery rows; `0.0` = Discovery median, `1.0` = 1 IQR unit):**
  1. `receipts_component_sum_rs__scaled`
  2. `employment_total_headcount__scaled`
  3. `tenure_under_current_owner_at_location__scaled`
  4. `opex_total_rs__scaled`
  5. `gross_value_added_market_rs__scaled`
  6. `fixed_assets_owned_market_value_rs__scaled`
- **5 Categorical Features:**
  1. `ownership_form` (gender-neutral ownership category)
  2. `nic_section` (NIC industry section)
  3. `b2i227` (`1 — Yes` / `2 — No` / etc.)
  4. `b2i222` (`1 — Yes` / `2 — No` / etc.)
  5. `b2i223` (`1 — Yes` / `2 — No` / etc.)

---

## 3. Cluster Size Distributions & Balance

Both runs produce consistent cluster rank ordering (`C1 > C2 > C3 > C0`) and comparable size balance:

| Cluster | Run 1 (`gm0p5`) Count | Run 1 Share | Run 1 Rank | Run 2 (`gm1p0`) Count | Run 2 Share | Run 2 Rank | Net Shift (`R2 - R1`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **C0** | 903 | 4.51% | 4 | 913 | 4.57% | 4 | +10 (+0.06 pp) |
| **C1** | 10,018 | 50.09% | 1 | 9,585 | 47.92% | 1 | -433 (-2.17 pp) |
| **C2** | 4,887 | 24.43% | 2 | 5,136 | 25.68% | 2 | +249 (+1.25 pp) |
| **C3** | 4,192 | 20.96% | 3 | 4,366 | 21.83% | 3 | +174 (+0.87 pp) |
| **Total** | **20,000** | **100.00%** | — | **20,000** | **100.00%** | — | **0** |

- **Max-to-Min Cluster Ratio:** `11.0941` (Run 1) vs `10.4984` (Run 2).

![Cluster Size Comparison](../../reports/figures/phase4_1_cluster_analysis/01_cluster_size_comparison.png)

---

## 4. Numerical Feature Profiles (`RobustScaler` Units)

### 4.1 Overall Sample Statistics (`n = 20,000`)

| Feature (`__scaled`) | Mean | Median | Std | Min | Q25 | Q75 | Max |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `receipts_component_sum_rs__scaled` | -0.1166 | 0.0000 | 1.1327 | -4.1857 | -0.4888 | 0.4922 | 3.8987 |
| `employment_total_headcount__scaled` | 0.6081 | 0.0000 | 1.0718 | 0.0000 | 0.0000 | 1.0000 | 10.1184 |
| `tenure_under_current_owner_at_location__scaled` | 0.1000 | 0.0000 | 0.7994 | -1.6479 | -0.4022 | 0.5978 | 3.7461 |
| `opex_total_rs__scaled` | -0.0348 | -0.0006 | 0.7902 | -2.6499 | -0.5152 | 0.4695 | 4.8925 |
| `gross_value_added_market_rs__scaled` | -0.0075 | 0.0035 | 0.9140 | -14.4971 | -0.5282 | 0.4660 | 5.9141 |
| `fixed_assets_owned_market_value_rs__scaled` | 0.0002 | -0.0001 | 0.8656 | -5.7248 | -0.4826 | 0.5118 | 3.9237 |

### 4.2 Run 1 (`gm0p5`) Per-Cluster Numerical Profiles

| Cluster | Feature (`__scaled`) | Mean | Median | Std | Min | Q25 | Q75 | Max |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **C0** (`n=903`) | `receipts_component_sum_rs` | 1.2449 | 1.1498 | 0.9389 | -4.1857 | 0.8090 | 1.6879 | 3.8987 |
| **C0** | `employment_total_headcount` | 4.1856 | 3.9694 | 1.3372 | 1.7095 | 3.0897 | 4.9694 | 10.1184 |
| **C0** | `tenure_under_current_owner_at_location` | 0.3682 | 0.3217 | 0.9190 | -1.6479 | -0.2552 | 0.9202 | 3.7461 |
| **C0** | `opex_total_rs` | 1.4862 | 1.3721 | 0.7530 | -0.3724 | 1.0031 | 1.7770 | 4.8925 |
| **C0** | `gross_value_added_market_rs` | 2.0800 | 1.8745 | 0.8294 | 0.3913 | 1.5450 | 2.3433 | 5.9141 |
| **C0** | `fixed_assets_owned_market_value_rs` | 1.3440 | 1.3436 | 0.8230 | -1.3988 | 0.8196 | 1.9499 | 3.9237 |
| **C1** (`n=10,018`) | `receipts_component_sum_rs` | 0.0060 | -0.0504 | 0.3981 | -2.0325 | -0.2814 | 0.2461 | 1.5881 |
| **C1** | `employment_total_headcount` | 0.1427 | 0.0000 | 0.3603 | 0.0000 | 0.0000 | 0.0000 | 2.7095 |
| **C1** | `tenure_under_current_owner_at_location` | 0.0924 | 0.0000 | 0.7688 | -1.6479 | -0.4022 | 0.5097 | 3.4121 |
| **C1** | `opex_total_rs` | -0.1287 | -0.1132 | 0.4834 | -2.4494 | -0.4245 | 0.2160 | 1.3641 |
| **C1** | `gross_value_added_market_rs` | -0.1246 | -0.0965 | 0.4135 | -1.8837 | -0.3980 | 0.1658 | 1.6019 |
| **C1** | `fixed_assets_owned_market_value_rs` | -0.1139 | -0.0783 | 0.7691 | -4.1952 | -0.5366 | 0.3639 | 2.4046 |
| **C2** (`n=4,887`) | `receipts_component_sum_rs` | 0.6529 | 0.5907 | 0.5023 | -4.1857 | 0.2980 | 0.9606 | 3.0156 |
| **C2** | `employment_total_headcount` | 1.3209 | 1.0000 | 0.6477 | 0.0000 | 1.0000 | 1.7095 | 4.2044 |
| **C2** | `tenure_under_current_owner_at_location` | 0.1324 | 0.1138 | 0.8206 | -1.6479 | -0.4022 | 0.5978 | 3.5632 |
| **C2** | `opex_total_rs` | 0.5737 | 0.5735 | 0.4124 | -1.5316 | 0.3039 | 0.8412 | 2.3524 |
| **C2** | `gross_value_added_market_rs` | 0.6801 | 0.6694 | 0.4493 | -2.0801 | 0.3785 | 0.9840 | 2.9715 |
| **C2** | `fixed_assets_owned_market_value_rs` | 0.2591 | 0.2548 | 0.7069 | -2.1480 | -0.2570 | 0.7415 | 3.2098 |
| **C3** (`n=4,192`) | `receipts_component_sum_rs` | -1.6001 | -0.9348 | 1.3902 | -4.1857 | -1.3806 | -0.7274 | 1.2030 |
| **C3** | `employment_total_headcount` | 0.1188 | 0.0000 | 0.4358 | 0.0000 | 0.0000 | 0.0000 | 7.1285 |
| **C3** | `tenure_under_current_owner_at_location` | 0.0227 | -0.1222 | 0.8044 | -1.6479 | -0.5691 | 0.5097 | 3.4882 |
| **C3** | `opex_total_rs` | -0.8474 | -0.8632 | 0.6992 | -2.6499 | -1.2987 | -0.4851 | 2.1522 |
| **C3** | `gross_value_added_market_rs` | -0.9791 | -1.0029 | 0.8525 | -14.4971 | -1.3820 | -0.6242 | 2.0121 |
| **C3** | `fixed_assets_owned_market_value_rs` | -0.3184 | -0.2382 | 0.9127 | -5.7248 | -0.7100 | 0.2352 | 2.3145 |

### 4.3 Run 2 (`gm1p0`) Per-Cluster Numerical Profiles

| Cluster | Feature (`__scaled`) | Mean | Median | Std | Min | Q25 | Q75 | Max |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **C0** (`n=913`) | `receipts_component_sum_rs` | 1.2400 | 1.1489 | 0.9367 | -4.1857 | 0.8012 | 1.6852 | 3.8987 |
| **C0** | `employment_total_headcount` | 4.1684 | 3.9694 | 1.3409 | 1.7095 | 3.0897 | 4.9694 | 10.1184 |
| **C0** | `tenure_under_current_owner_at_location` | 0.3638 | 0.3217 | 0.9193 | -1.6479 | -0.2552 | 0.9202 | 3.7461 |
| **C0** | `opex_total_rs` | 1.4813 | 1.3679 | 0.7517 | -0.3724 | 0.9989 | 1.7645 | 4.8925 |
| **C0** | `gross_value_added_market_rs` | 2.0723 | 1.8604 | 0.8286 | 0.3913 | 1.5382 | 2.3396 | 5.9141 |
| **C0** | `fixed_assets_owned_market_value_rs` | 1.3432 | 1.3461 | 0.8202 | -1.3988 | 0.8211 | 1.9427 | 3.9237 |
| **C1** (`n=9,585`) | `receipts_component_sum_rs` | 0.0042 | -0.0504 | 0.3850 | -2.0325 | -0.2814 | 0.2316 | 1.5881 |
| **C1** | `employment_total_headcount` | 0.1497 | 0.0000 | 0.3701 | 0.0000 | 0.0000 | 0.0000 | 2.7095 |
| **C1** | `tenure_under_current_owner_at_location` | 0.0972 | 0.0000 | 0.7716 | -1.6479 | -0.4022 | 0.5097 | 3.4121 |
| **C1** | `opex_total_rs` | -0.1347 | -0.1164 | 0.4757 | -2.4494 | -0.4245 | 0.2051 | 1.3054 |
| **C1** | `gross_value_added_market_rs` | -0.1257 | -0.0970 | 0.4038 | -2.1152 | -0.3873 | 0.1554 | 1.6019 |
| **C1** | `fixed_assets_owned_market_value_rs` | -0.1302 | -0.0930 | 0.7721 | -4.1952 | -0.5534 | 0.3546 | 2.4046 |
| **C2** (`n=5,136`) | `receipts_component_sum_rs` | 0.6429 | 0.5812 | 0.5042 | -4.1857 | 0.2899 | 0.9513 | 3.0156 |
| **C2** | `employment_total_headcount` | 1.2495 | 1.0000 | 0.6938 | 0.0000 | 1.0000 | 1.7095 | 4.2044 |
| **C2** | `tenure_under_current_owner_at_location` | 0.1244 | 0.0000 | 0.8148 | -1.6479 | -0.4022 | 0.5978 | 3.5632 |
| **C2** | `opex_total_rs` | 0.5642 | 0.5632 | 0.4128 | -1.5316 | 0.2946 | 0.8305 | 2.3524 |
| **C2** | `gross_value_added_market_rs` | 0.6613 | 0.6512 | 0.4502 | -2.0801 | 0.3586 | 0.9608 | 2.9715 |
| **C2** | `fixed_assets_owned_market_value_rs` | 0.2620 | 0.2609 | 0.7051 | -2.1480 | -0.2528 | 0.7439 | 3.2098 |
| **C3** (`n=4,366`) | `receipts_component_sum_rs` | -1.5584 | -0.9189 | 1.3753 | -4.1857 | -1.3066 | -0.7274 | 1.2030 |
| **C3** | `employment_total_headcount` | 0.1155 | 0.0000 | 0.4252 | 0.0000 | 0.0000 | 0.0000 | 7.1285 |
| **C3** | `tenure_under_current_owner_at_location` | 0.0224 | -0.1222 | 0.8011 | -1.6479 | -0.5691 | 0.5097 | 3.4882 |
| **C3** | `opex_total_rs` | -0.8372 | -0.8500 | 0.6902 | -2.6499 | -1.2759 | -0.4704 | 2.1522 |
| **C3** | `gross_value_added_market_rs` | -0.9699 | -0.9806 | 0.8362 | -14.4971 | -1.3597 | -0.6243 | 2.0121 |
| **C3** | `fixed_assets_owned_market_value_rs` | -0.3022 | -0.2284 | 0.9009 | -5.7248 | -0.6946 | 0.2437 | 2.3145 |

![Numerical Profiles Heatmap](../../reports/figures/phase4_1_cluster_analysis/02_numerical_profiles_heatmap.png)

---

## 5. Categorical Feature Profiles (Run 1 & Run 2)

### 5.1 Overall Sample Modal Categories (`n = 20,000`)

- `ownership_form`: `PROPRIETARY` (`97.98%`)
- `nic_section`: `G — Wholesale and retail trade; repair of motor vehicles` (`25.61%`)
- `b2i227`: `2 — No` (`58.76%`)
- `b2i222`: `2 — No` (`92.44%`)
- `b2i223`: `2 — No` (`52.73%`)

### 5.2 Per-Cluster Modal Categories & Concentrations

| Cluster | Feature | Run 1 (`gm0p5`) Mode (Share) | Run 2 (`gm1p0`) Mode (Share) | Mode Match |
| :---: | :--- | :--- | :--- | :---: |
| **C0** | `ownership_form` | `PROPRIETARY` (77.30%) | `PROPRIETARY` (77.44%) | `True` |
| **C0** | `nic_section` | `C — Manufacturing` (33.22%) | `C — Manufacturing` (33.19%) | `True` |
| **C0** | `b2i227` | `1 — Yes` (92.80%) | `1 — Yes` (92.66%) | `True` |
| **C0** | `b2i222` | `1 — Yes` (56.70%) | `1 — Yes` (57.06%) | `True` |
| **C0** | `b2i223` | `1 — Yes` (85.83%) | `1 — Yes` (85.87%) | `True` |
| **C1** | `ownership_form` | `PROPRIETARY` (99.67%) | `PROPRIETARY` (99.67%) | `True` |
| **C1** | `nic_section` | `G — Wholesale and retail trade...` (27.91%) | `G — Wholesale and retail trade...` (28.10%) | `True` |
| **C1** | `b2i227` | `2 — No` (62.53%) | `2 — No` (64.17%) | `True` |
| **C1** | `b2i222` | `2 — No` (96.48%) | `2 — No` (96.73%) | `True` |
| **C1** | `b2i223` | `2 — No` (58.60%) | `2 — No` (60.52%) | `True` |
| **C2** | `ownership_form` | `PROPRIETARY` (97.95%) | `PROPRIETARY` (98.03%) | `True` |
| **C2** | `nic_section` | `G — Wholesale and retail trade...` (41.93%) | `G — Wholesale and retail trade...` (42.00%) | `True` |
| **C2** | `b2i227` | `1 — Yes` (66.01%) | `1 — Yes` (68.65%) | `True` |
| **C2** | `b2i222` | `2 — No` (88.28%) | `2 — No` (88.24%) | `True` |
| **C2** | `b2i223` | `1 — Yes` (72.60%) | `1 — Yes` (75.33%) | `True` |
| **C3** | `ownership_form` | `PROPRIETARY` (98.40%) | `PROPRIETARY` (98.49%) | `True` |
| **C3** | `nic_section` | `C — Manufacturing` (40.89%) | `C — Manufacturing` (42.67%) | `True` |
| **C3** | `b2i227` | `2 — No` (89.72%) | `2 — No` (89.85%) | `True` |
| **C3** | `b2i222` | `2 — No` (98.23%) | `2 — No` (98.31%) | `True` |
| **C3** | `b2i223` | `2 — No` (76.53%) | `2 — No` (76.71%) | `True` |

![Categorical Distributions](../../reports/figures/phase4_1_cluster_analysis/03_categorical_distributions.png)

---

## 6. Cross-Run Comparison & Sensitivity to Gamma (`0.5x` vs `1.0x`)

### 6.1 Agreement & Alignment Metrics

- **Optimal Hungarian Alignment:** `{0: 0, 1: 1, 2: 2, 3: 3}`
- **Adjusted Rand Index (ARI):** `0.900790`
- **Normalized Mutual Information (NMI):** `0.876681`
- **V-Measure:** `0.876681`
- **Aligned Exact Matches:** `19,355 / 20,000` (`96.78%`)
- **Cross-Run Reassignments:** `645 / 20,000` (`3.23%`)

### 6.2 Contingency Matrix (`Run 1` Rows × `Run 2` Columns)

| Run 1 \ Run 2 | **R2 C0** | **R2 C1** | **R2 C2** | **R2 C3** | **R1 Total** |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **R1 C0** | **902** | 0 | 1 | 0 | **903** |
| **R1 C1** | 0 | **9,486** | 345 | 187 | **10,018** |
| **R1 C2** | 11 | 88 | **4,788** | 0 | **4,887** |
| **R1 C3** | 0 | 11 | 2 | **4,179** | **4,192** |
| **R2 Total** | **913** | **9,585** | **5,136** | **4,366** | **20,000** |

**Observed Boundary Dynamics:**
- `C0` (`902/903` retained) and `C3` (`4,179/4,192` retained) are almost invariant to doubling `gamma`.
- Nearly all cross-run movement (`532 / 645` transitions, `82.5%`) consists of establishments moving out of `R1 C1` into `R2 C2` (`345`) and `R2 C3` (`187`). Because `gamma=1.0x` doubles the categorical mismatch penalty, borderline `C1` establishments with `b2i227=1` / `b2i223=1` / trade `G` pull toward `C2`, while borderline `C1` manufacturing (`C`) establishments with `2 — No` flags pull toward `C3`.

### 6.3 Prototype Stability (`prototypes.json`)

- **Categorical Prototype Agreement:** `5 / 5` (`100%`) identical across every aligned cluster (`C0`–`C3`).
- **Numerical Centroid L2 Shifts (`||R2 - R1||_2`):**
  - `C0`: `0.0218`
  - `C1`: `0.0194`
  - `C2`: `0.0756`
  - `C3`: `0.0469`

![Run-to-Run Contingency Heatmap](../../reports/figures/phase4_1_cluster_analysis/04_run_to_run_contingency_heatmap.png)

![Prototype Comparison](../../reports/figures/phase4_1_cluster_analysis/05_prototype_comparison_gm0p5_vs_gm1p0.png)

---

## 7. Cluster Personas & Business Interpretation (Interpretation)

> **Note:** This section synthesizes the verified numerical and categorical signatures above into descriptive enterprise profiles.

1. **Cluster 0 — Larger, Formalized, Multi-Worker Enterprises (~4.5% of sample)**
   - **Profile:** Highest scale across every numerical dimension — employment (`mean ~4.18`, `median 3.97` IQR units above Discovery median), GVA (`mean ~2.08`), opex (`mean ~1.48`), fixed assets (`mean ~1.34`), receipts (`mean ~1.24`), and longest tenure (`mean ~0.36`).
   - **Structure:** Distinctly lower `PROPRIETARY` share (`77.3%`–`77.4%`, meaning ~22.6% are non-proprietary entities such as partnerships/companies), led by `C — Manufacturing` (`33.2%`), and the only cluster where `1 — Yes` is the majority across all three binary operational indicators (`b2i227` at `92.7%`–`92.8%`, `b2i222` at `56.7%`–`57.1%`, `b2i223` at `85.8%`–`85.9%`).
   - **Peer-Group Role:** Represents established, multi-employee formal/semi-formal SMEs with substantial capital and value-added output.

2. **Cluster 1 — Median-Scale Own-Account / Proprietary Micro-Enterprises (~48%–50% of sample)**
   - **Profile:** Anchors the center of the Discovery distribution: receipts (`median -0.05`), employment (`median 0.00`, `Q75 0.00`), opex (`median -0.11` to `-0.12`), GVA (`median -0.10`), and fixed assets (`median -0.08` to `-0.09`).
   - **Structure:** Almost exclusively `PROPRIETARY` (`99.67%`), with `G — Wholesale and retail trade` (`27.9%`–`28.1%`) as the top sector, and majority `2 — No` across `b2i227` (`62.5%`–`64.2%`), `b2i222` (`96.5%`–`96.7%`), and `b2i223` (`58.6%`–`60.5%`).
   - **Peer-Group Role:** Represents the core baseline of single-operator or family-run proprietary micro-businesses operating at typical Discovery scale.

3. **Cluster 2 — Growth-Oriented / Mid-Scale Commercial & Trade Establishments (~24%–26% of sample)**
   - **Profile:** Consistently above-median across receipts (`mean 0.64`–`0.65`), employment (`mean 1.25`–`1.32`, `median 1.00`), opex (`mean 0.56`–`0.57`), GVA (`mean 0.66`–`0.68`), and fixed assets (`mean 0.26`).
   - **Structure:** Heavily concentrated in `G — Wholesale and retail trade` (`41.9%`–`42.0%`), `PROPRIETARY` (`98.0%`), and majority `1 — Yes` on `b2i227` (`66.0%`–`68.7%`) and `b2i223` (`72.6%`–`75.3%`), while remaining mostly `2 — No` on `b2i222` (`88.2%`–`88.3%`).
   - **Peer-Group Role:** Represents expanding micro-to-small commercial establishments (typically with hired/additional workers and higher turnover) that have adopted `b2i227`/`b2i223` practices without full `b2i222` adoption.

4. **Cluster 3 — Low-Turnover / Marginal Micro-Units & Small Manufacturing (~21%–22% of sample)**
   - **Profile:** Lowest financial scale across receipts (`mean -1.56` to `-1.60`, `median -0.92` to `-0.93`), opex (`mean -0.84` to `-0.85`), GVA (`mean -0.97` to `-0.98`), and fixed assets (`mean -0.30` to `-0.32`), with near-zero additional headcount (`median 0.00`, `Q75 0.00`) and shortest average tenure (`mean 0.02`).
   - **Structure:** Strongest concentration in `C — Manufacturing` (`40.9%`–`42.7%`), `PROPRIETARY` (`98.4%`–`98.5%`), and the highest `2 — No` rates across `b2i227` (`89.7%`–`89.9%`), `b2i222` (`98.2%`–`98.3%`), and `b2i223` (`76.5%`–`76.7%`).
   - **Peer-Group Role:** Represents low-revenue, low-capital, largely informal own-account units (heavily in small-scale/home-based manufacturing).

---

## 8. Governance, SchemeMatch Integration & Limitations

- **Unweighted Sample Scope:** All statistics in this report are **unweighted** diagnostics over the `n = 20,000` Discovery sample. Per `AGENTS.md` (Rules 9–11), population-level proportions, means, and totals for ASUSE 2025 require survey-weighted estimators using `mlt` and survey design parameters.
- **Staging-Only Status:** Both runs reside in `.stage4b_p2_pilot_core6_v1.six-run-staging-1cm7grtk` and have **not** been promoted or published as production artifacts.
- **Gamma Selection Trade-off:** `gamma=0.5x` (`0.233895`) and `gamma=1.0x` (`0.467789`) produce `96.78%` identical assignments, confirming that the 4-cluster partition is not an artifact of a single `gamma` choice. However, `gamma=1.0x` sharpens categorical separation in `C2` (`b2i227`/`b2i223` shares rise by ~2.6–2.7 pp) and `C3` (`C — Manufacturing` rises by ~1.8 pp).
- **Eligibility Boundary:** Clusters must **never** be used to gate, approve, or deny statutory government schemes. Scheme eligibility in SchemeMatch remains strictly governed by the deterministic rules engine and verified applicant/verifier evidence.

---

## 9. Recommendations & Next Steps

1. **Complete Remaining Frozen `P2-PILOT` Runs When RAM Allows:** Execute the remaining frozen configurations (notably `gamma=2.0x` and the alternate seeds) serially under the existing preflight resource gates to test whether `gamma=2.0x` over-weights categoricals or preserves the `ARI >= 0.90` stability band.
2. **Conduct Survey-Weighted (`mlt`) Post-Hoc Profiling:** Before any cluster artifact is promoted for Discovery peer-group display, compute survey-weighted population shares and confidence intervals across `C0`–`C3`.
3. **Hold Promotion Until Full 6-Run Verification:** Keep `.stage4b_p2_pilot_core6_v1.six-run-staging-1cm7grtk` unpromoted until all 6 frozen runs complete and pass publication checks.
