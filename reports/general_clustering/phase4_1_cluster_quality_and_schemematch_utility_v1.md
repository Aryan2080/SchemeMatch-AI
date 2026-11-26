# SchemeMatch Phase 4.1 — Cluster Quality & SchemeMatch Utility Assessment (`P2-PILOT`, `gamma=0.5x` vs `gamma=1.0x`)

**Status:** Read-only quality and utility assessment of verified staging artifacts (not promoted/published)  
**Scope:** Independent evaluation of Run 1 (`gamma=0.5x`, `seed=20261109`) and Run 2 (`gamma=1.0x`, `seed=20261109`) on the frozen `n = 20,000` Discovery sample (`463,255` Discovery population; zero Validation/Holdout data used)  
**Governance Tagging:** Every metric in Sections 1–6 and 7.1 is a **verified measurement** from the hashed staging artifacts and `stage1b_scaler_parameters.csv`. Domain interpretations are explicitly labeled **Interpretation**, and forward-looking guidance is labeled **Recommendation**.

---

## 1. Executive Summary

High cross-run stability (`ARI = 0.900790`, `NMI = 0.876681`, `96.78%` aligned agreement) does **not** automatically imply crisp geometric cluster separation. Our independent quality audit of the two verified `P2-PILOT` K-Prototypes runs establishes four central conclusions:

1. **Mathematical Clustering Quality (Modest Separation, Clear Boundary Overlap in C3):** Overall mixed-type K-Prototypes silhouette is modest (`0.1899` at `gamma=0.5x`; `0.1716` at `gamma=1.0x` on a `4,000`-row stratified subsample). Cluster 1 (`C1`) and Cluster 2 (`C2`) are relatively cohesive (`0.4%` and `6.6%–10.9%` negative silhouettes), whereas **Cluster 3 (`C3`) exhibits substantial boundary overlap (`38.3%` R1 / `36.9%` R2 negative silhouettes; mean silhouette `0.052–0.055`)** and **Cluster 0 (`C0`)** has wide internal dispersion (`23.6%–25.4%` negative silhouettes) because it captures the upper enterprise scale tail.
2. **Feature Discrimination (Strong Multi-Feature Signal, One Non-Discriminating Feature):** Five of six numerical features strongly separate the clusters — led by `employment_total_headcount` ($\eta^2 = 0.749$ R1 / $0.730$ R2), `gross_value_added_market_rs` ($\eta^2 = 0.619$ / $0.624$), `receipts_component_sum_rs` ($\eta^2 = 0.543$ / $0.540$; Kruskal-Wallis $\epsilon^2 = 0.685$ / $0.698$), and `opex_total_rs` ($\eta^2 = 0.541$ / $0.548$). By contrast, **`tenure_under_current_owner_at_location` has negligible discriminatory power ($\eta^2 \le 0.0075$, $\epsilon^2 \le 0.0067$)**. All five categorical features show statistically significant association ($p < 10^{-300}$), led by `b2i227` ($V = 0.444$–$0.472$), `b2i222` ($V = 0.429$–$0.436$), `b2i223` ($V = 0.380$–$0.413$), and `nic_section` ($V = 0.363$–$0.367$).
3. **Business Interpretability & SchemeMatch Utility (High Descriptive Value, Strict Non-Eligibility Boundary):** When inverse-transformed to original ASUSE units, the four clusters form a coherent, economically meaningful four-tier segmentation (Larger Multi-Worker Enterprises `C0`, Median Proprietary Micro-Units `C1`, Mid-Scale Commercial/Trade `C2`, and Marginal Low-Turnover Micro-Units `C3`). They are well-suited for **descriptive peer-group benchmarking** in SchemeMatch, provided strict guardrails prevent conflating cluster membership or survey proxies with statutory eligibility.
4. **Gamma Sensitivity & Remaining Uncertainty:** Doubling `gamma` from `0.5x` (`0.233895`) to `1.0x` (`0.467789`) increases categorical cost share from `10.50%` to `18.39%` and shifts `645` (`3.23%`) boundary establishments (mostly `C1 -> C2` and `C1 -> C3`), without altering any cluster's modal prototype or business persona. Final model selection remains blocked until the remaining four frozen `P2-PILOT` runs (`gamma=2.0x` and `seed=20261110` variants) execute.

---

## 2. Methodology & Artifact Verification

### 2.1 Verified Artifact Identities

All artifacts were read from the staging directory:
`D:\Unsupervised\data\processed\general_clustering\stage4b_phase2\p2_pilot_v1\runs\.stage4b_p2_pilot_core6_v1.six-run-staging-1cm7grtk\`

- **SHA-256 Verification:** Before computing any metric, SHA-256 digests of `sample_assignments.parquet`, `prototypes.json`, and `worker_result.json` for both `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1` and `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1` were verified to match `run_manifest.json["artifacts_sha256"]` identically.
- **Sample Join:** `sample_assignments.parquet` (`20,000` rows, identical `sample_row_position` order across both runs) was joined by `sample_row_position` to `discovery_mixed_v2.parquet` (`463,255` Discovery rows). No Validation or Holdout data was accessed.
- **Exact Unscaled Reconstruction:** Using `CORE_6` parameters in `reports/general_clustering/stage1b_scaler_parameters.csv` (`pre_transform`, `center_median`, `scale_iqr` fitted on `n = 463,255`), scaled numerical values were inverse-transformed to original ASUSE units (`expm1` for `log1p`, `square` for `sqrt_nonneg`, `sign(z)*expm1(|z|)` for `signed_log1p`).

### 2.2 Distance & Metric Definitions

- **Exact K-Prototypes Objective Reconstruction:** Using `prototypes.json` (`numeric_centroids`, `categorical_centroids`) and `resolved_gamma` ($\gamma$), pointwise dissimilarity $D(x_i, p_c) = \sum_{j=1}^6 (x_{ij} - \mu_{cj})^2 + \gamma \sum_{j=7}^{11} \mathbb{I}(x_{ij} \neq m_{cj})$ was computed for all `20,000` points. Reconstructed total costs matched `worker_result.json["cost_"]` to floating-point precision (`61,144.4773`, diff `1.96e-10` for Run 1; `67,459.9864`, diff `2.04e-10` for Run 2).
- **Mixed-Type Silhouette (Subsampled):** Ordinary Euclidean silhouette on raw mixed features is invalid. We instead computed silhouette on a **stratified deterministic subsample (`n = 4,000`, `20%` per Run 1 cluster, `seed = 42`)** — avoiding a `20,000 × 20,000` (~3.2 GB) pairwise matrix — using:
  1. **Mixed K-Prototypes Dissimilarity:** $d_{\text{mixed}}(x_i, x_k) = \sqrt{\sum_{j=1}^6 (x_{ij} - x_{kj})^2 + \gamma \sum_{j=7}^{11} \mathbb{I}(x_{ij} \neq x_{kj})}$.
  2. **Numerical-Only Euclidean Distance:** Computed on the 6 scaled numerical features for comparison, alongside full-sample (`n=20,000`) numerical-space Calinski-Harabasz and Davies-Bouldin indices.
- **Effect Sizes:** Parametric $\eta^2$ (scaled space) and rank-based Kruskal-Wallis $\epsilon^2 = (H - k + 1)/(n - k)$ (invariant to monotonic `RobustScaler` transforms, hence skew-robust) for numerical features; $\chi^2$ and Cramér's $V$ for categorical features.

---

## 3. Run-Wise Quality Assessment (Cohesion & Separation)

### 3.1 Objective Decomposition & Validity Indices

| Metric | Run 1 (`gamma=0.5x`, `0.233895`) | Run 2 (`gamma=1.0x`, `0.467789`) |
| :--- | :---: | :---: |
| **Total Reconstructed Cost** | `61,144.48` | `67,459.99` |
| **Numerical SSE Component** | `54,725.01` (`89.50%`) | `55,052.82` (`81.61%`) |
| **Categorical Mismatch Component** | `6,419.47` (`10.50%`) | `12,407.17` (`18.39%`) |
| **Mixed Silhouette (`n=4,000` sqrt K-Proto)** | `0.1899` | `0.1716` |
| **Numerical Euclidean Silhouette (`n=4,000`)** | `0.2042` | `0.1939` |
| **Calinski-Harabasz (Numerical, `n=20,000`)** | `6,194.86` | `6,118.29` |
| **Davies-Bouldin (Numerical, `n=20,000`)** | `1.4440` | `1.4687` |

> *Note:* Raw final costs (`61,144.48` vs `67,459.99`) are **not** directly comparable across different $\gamma$ values because $\gamma$ directly scales the categorical penalty term.

### 3.2 Per-Cluster Cohesion, Cost & Overlap (`n = 4,000` Subsample Silhouette)

| Cluster | Run 1 Mean Num SSE | Run 1 Mean Cat Mismatches | Run 1 Mixed Sil (Neg %) | Run 2 Mean Num SSE | Run 2 Mean Cat Mismatches | Run 2 Mixed Sil (Neg %) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **C0** | `5.440` | `1.542` | `0.1927` (`25.4%`) | `5.468` | `1.538` | `0.1951` (`23.6%`) |
| **C1** | `1.875` | `1.548` | `0.2452` (`0.4%`) | `1.866` | `1.508` | `0.2233` (`0.5%`) |
| **C2** | `2.216` | `1.332` | `0.1939` (`6.6%`) | `2.269` | `1.277` | `0.1686` (`10.9%`) |
| **C3** | `4.817` | `0.962` | `0.0520` (`38.3%`) | `4.700` | `0.940` | `0.0546` (`36.9%`) |

### 3.3 Between-Cluster Prototype Separation

| Cluster Pair | Run 1 Num L2 | Run 1 Cat Hamming | Run 1 Top Num Driver (% Sq Diff) | Run 2 Num L2 | Run 2 Cat Hamming | Run 2 Top Num Driver (% Sq Diff) |
| :--- | :---: | :---: | :--- | :---: | :---: | :--- |
| **C0 – C1** | `5.249` | `4 / 5` | `employment` (`59.3%`) | `5.230` | `4 / 5` | `employment` (`59.0%`) |
| **C0 – C2** | `3.547` | `2 / 5` | `employment` (`65.2%`) | `3.596` | `2 / 5` | `employment` (`65.9%`) |
| **C0 – C3** | `6.505` | `3 / 5` | `employment` (`39.1%`) | `6.457` | `3 / 5` | `employment` (`39.4%`) |
| **C1 – C2** | `1.757` | `2 / 5` | `employment` (`44.9%`) | `1.697` | `2 / 5` | `employment` (`42.0%`) |
| **C1 – C3** | `1.968` | `1 / 5` | `receipts` (`66.6%`) | `1.919` | `1 / 5` | `receipts` (`66.3%`) |
| **C2 – C3** | `3.412` | `3 / 5` | `receipts` (`43.6%`) | `3.329` | `3 / 5` | `receipts` (`43.7%`) |

**Cohesion & Separation Verdict:** `C0` is well separated from `C1` and `C3` (`L2 > 5.2`, `3–4` categorical mode differences). Conversely, `C1–C3` is the closest pair (`L2 = 1.97` R1 / `1.92` R2, only `1` categorical mode difference: `nic_section`), explaining why `36.9%–38.3%` of `C3` establishments have negative mixed silhouettes and overlap with `C1`.

![Mixed-Type Cluster Separation](../../reports/figures/phase4_1_cluster_quality/06_mixed_type_cluster_separation.png)
*Figure 1: Per-cluster mixed K-Prototypes silhouette (left) and boundary overlap rate measured as negative silhouette percentage (right) on the stratified `n = 4,000` subsample.*

---

## 4. Numerical Feature Discrimination (Scaled & Unscaled)

Because ASUSE economic variables are heavily right-skewed (e.g., `C0` receipts mean `₹64.16L` vs median `₹5.09L`), medians and IQRs are the primary measures of central tendency and spread.

### 4.1 Effect Sizes Across the 4 Clusters

| Numerical Feature | Run 1 $\eta^2$ | Run 1 KW $\epsilon^2$ | Run 2 $\eta^2$ | Run 2 KW $\epsilon^2$ | Discrimination Tier |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `employment_total_headcount` | `0.7493` | `0.6629` | `0.7295` | `0.6192` | **Very High** (#1 parametric) |
| `gross_value_added_market_rs` | `0.6190` | `0.6137` | `0.6240` | `0.6270` | **Very High** |
| `receipts_component_sum_rs` | `0.5434` | `0.6846` | `0.5397` | `0.6984` | **Very High** (#1 rank-based) |
| `opex_total_rs` | `0.5410` | `0.5299` | `0.5484` | `0.5426` | **High** |
| `fixed_assets_owned_market_value_rs` | `0.1678` | `0.1308` | `0.1709` | `0.1350` | **Moderate** |
| `tenure_under_current_owner_at_location` | `0.0075` | `0.0067` | `0.0073` | `0.0066` | **Negligible** |

### 4.2 Unscaled Economic Profiles (Exact Inverse-Transformed Values)

| Feature (Unit) | Run | C0 Median (IQR) | C1 Median (IQR) | C2 Median (IQR) | C3 Median (IQR) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Receipts** (`INR`) | R1 (`0.5x`) | `509,340` (`1,696,786`) | `26,500` (`39,995`) | `128,520` (`257,127`) | `3,000` (`4,000`) |
| **Receipts** (`INR`) | R2 (`1.0x`) | `485,600` (`1,679,862`) | `26,500` (`38,069`) | `125,531` (`251,135`) | `3,120` (`3,800`) |
| **Employment** (`persons`) | R1 (`0.5x`) | `9.0` (`8.0`) | `1.0` (`0.0`) | `2.0` (`1.0`) | `1.0` (`0.0`) |
| **Employment** (`persons`) | R2 (`1.0x`) | `9.0` (`8.0`) | `1.0` (`0.0`) | `2.0` (`1.0`) | `1.0` (`0.0`) |
| **GVA** (`INR`) | R1 (`0.5x`) | `162,901` (`204,196`) | `11,155` (`8,537`) | `31,620` (`27,223`) | `3,250` (`3,501`) |
| **GVA** (`INR`) | R2 (`1.0x`) | `159,821` (`203,592`) | `11,147` (`8,204`) | `30,850` (`26,288`) | `3,350` (`3,440`) |
| **Opex** (`INR`) | R1 (`0.5x`) | `34,100` (`61,183`) | `1,690` (`2,390`) | `6,780` (`7,723`) | `370` (`643`) |
| **Opex** (`INR`) | R2 (`1.0x`) | `33,810` (`59,387`) | `1,679` (`2,318`) | `6,640` (`7,546`) | `380` (`660`) |
| **Fixed Assets** (`INR`) | R1 (`0.5x`) | `1,446,500` (`3,684,500`) | `115,275` (`202,150`) | `208,500` (`411,694`) | `86,725` (`163,885`) |
| **Fixed Assets** (`INR`) | R2 (`1.0x`) | `1,453,000` (`3,629,100`) | `112,300` (`199,500`) | `210,750` (`413,200`) | `88,260` (`165,895`) |
| **Tenure** (`years`) | R1 (`0.5x`) | `10.0` (`12.0`) | `7.0` (`8.0`) | `8.0` (`9.0`) | `6.0` (`9.0`) |
| **Tenure** (`years`) | R2 (`1.0x`) | `10.0` (`12.0`) | `7.0` (`8.0`) | `7.0` (`9.0`) | `6.0` (`9.0`) |

**Substantial vs Numerical:** The differences in receipts (~170× median ratio between `C0` and `C3`), GVA (~50×), opex (~90×), and employment (`9.0` vs `2.0` vs `1.0` persons) are **economically substantial**, not mere numerical artifacts. Only `tenure` lacks meaningful cluster separation.

![Numerical Distribution Comparisons](../../reports/figures/phase4_1_cluster_quality/02_numerical_distribution_comparisons.png)
*Figure 2: Cluster-wise distributions of the 6 `RobustScaler`-transformed numerical features across Run 1 and Run 2 (outliers hidden for readability).*

![Numerical Cluster-Profile Heatmap](../../reports/figures/phase4_1_cluster_quality/03_numerical_cluster_profile_heatmap.png)
*Figure 3: Heatmap of cluster-wise scaled medians (`0.0` = Discovery population median) for Run 1 (`gamma=0.5x`) and Run 2 (`gamma=1.0x`).*

---

## 5. Categorical Feature Discrimination

| Feature | Run 1 Cramér's V ($\chi^2$, dof) | Run 2 Cramér's V ($\chi^2$, dof) | C0 Mode (Share R1/R2) | C1 Mode (Share R1/R2) | C2 Mode (Share R1/R2) | C3 Mode (Share R1/R2) |
| :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| `b2i227` | `0.4441` (`3944.8`, `3`) | `0.4715` (`4446.5`, `3`) | `1 — Yes` (`92.8%`/`92.7%`) | `2 — No` (`62.5%`/`64.2%`) | `1 — Yes` (`66.0%`/`68.7%`) | `2 — No` (`89.7%`/`89.9%`) |
| `b2i222` | `0.4287` (`3676.4`, `3`) | `0.4358` (`3799.2`, `3`) | `1 — Yes` (`56.7%`/`57.1%`) | `2 — No` (`96.5%`/`96.7%`) | `2 — No` (`88.3%`/`88.2%`) | `2 — No` (`98.2%`/`98.3%`) |
| `b2i223` | `0.3800` (`2887.7`, `3`) | `0.4128` (`3408.7`, `3`) | `1 — Yes` (`85.8%`/`85.9%`) | `2 — No` (`58.6%`/`60.5%`) | `1 — Yes` (`72.6%`/`75.3%`) | `2 — No` (`76.5%`/`76.7%`) |
| `nic_section` | `0.3631` (`7909.3`, `39`) | `0.3665` (`8060.6`, `39`) | `C — Mfg` (`33.2%`/`33.2%`) | `G — Trade` (`27.9%`/`28.1%`) | `G — Trade` (`41.9%`/`42.0%`) | `C — Mfg` (`40.9%`/`42.7%`) |
| `ownership_form` | `0.1951` (`2283.3`, `12`) | `0.1938` (`2253.3`, `12`) | `PROPRIETARY` (`77.3%`/`77.4%`) | `PROPRIETARY` (`99.7%`/`99.7%`) | `PROPRIETARY` (`98.0%`/`98.0%`) | `PROPRIETARY` (`98.4%`/`98.5%`) |

**Key Distributional Nuance:** Identical modal prototypes do **not** imply identical distributions:
- `ownership_form` has mode `PROPRIETARY` in all 4 clusters, yet normalized entropy is `0.479` in `C0` (`~22.6%` non-proprietary entities) vs `0.016–0.077` in `C1–C3` (`98.0%–99.7%` proprietary).
- `b2i222` separates `C0` (`56.7%–57.1%` `1 — Yes`) from `C1–C3` (`88.2%–98.3%` `2 — No`), whereas `b2i227` and `b2i223` distinguish `C0` + `C2` (majority `1 — Yes`) from `C1` + `C3` (majority `2 — No`).

![Categorical Distribution Charts](../../reports/figures/phase4_1_cluster_quality/04_categorical_distribution_charts.png)
*Figure 4: Key category proportions across clusters for all five categorical features (Run 1 vs Run 2).*

![Feature Discrimination Effect Sizes](../../reports/figures/phase4_1_cluster_quality/05_feature_discrimination_effect_sizes.png)
*Figure 5: Numerical effect sizes ($\eta^2$ and Kruskal-Wallis $\epsilon^2$, left) and categorical Cramér's $V$ (right) across Run 1 and Run 2.*

---

## 6. Cluster Imbalance & Structural Quality

| Cluster | Run 1 Count (%) | Run 2 Count (%) | Structural Assessment |
| :--- | :---: | :---: | :--- |
| **C0** | `903` (`4.51%`) | `913` (`4.57%`) | **Substantial minority tier** (`>900` establishments; captures multi-worker upper tail) |
| **C1** | `10,018` (`50.09%`) | `9,585` (`47.92%`) | **Large majority baseline** (reflects heavy concentration of own-account proprietary units in ASUSE) |
| **C2** | `4,887` (`24.43%`) | `5,136` (`25.68%`) | **Substantial mid-scale tier** (~1/4 of sample) |
| **C3** | `4,192` (`20.96%`) | `4,366` (`21.83%`) | **Substantial low-turnover tier** (~1/5 of sample) |

- **Largest-to-Smallest Ratio:** `11.09` (Run 1) and `10.50` (Run 2); normalized cluster-size entropy is `0.8353` (R1) and `0.8474` (R2).
- **Interpretation:** Unequal cluster sizes here are **not a defect**; they reflect the true right-skewed firm-size distribution of the Indian unincorporated enterprise sector (dominated by single-worker proprietary units, with a ~4.5% multi-worker upper tier). `C0` (`>900` establishments) is large enough for stable summary statistics.

![Cluster Size Distribution](../../reports/figures/phase4_1_cluster_quality/01_cluster_size_distribution.png)
*Figure 6: Establishment counts and shares across the 4 clusters in Run 1 (`gamma=0.5x`) and Run 2 (`gamma=1.0x`).*

---

## 7. Gamma Comparison (`0.5x` vs `1.0x`)

- **Shared Structural Backbone:** Across both $\gamma$ settings, the same 5 numerical features (`employment`, `GVA`, `receipts`, `opex`, `fixed_assets`) and same 4 categorical features (`b2i227`, `b2i222`, `b2i223`, `nic_section`) drive cluster differentiation, and `96.78%` (`19,355 / 20,000`) of establishments stay in the exact same cluster.
- **Where Profiles Shift (`645` moved establishments, `3.23%`):**
  - `C1 -> C2`: `345` establishments (`53.5%` of all moves)
  - `C1 -> C3`: `187` establishments (`29.0%` of all moves)
  - `C2 -> C1`: `88`, `C3 -> C1`: `11`, `C2 -> C0`: `11`, `C3 -> C2`: `2`, `C0 -> C2`: `1`
- **Materiality:** Doubling $\gamma$ raises categorical Cramér's $V$ slightly (`b2i227`: `0.444 -> 0.472`; `b2i223`: `0.380 -> 0.413`) and sharpens `C2` (`1 — Yes` shares rise by `+2.6` to `+2.7 pp`) and `C3` (`C — Manufacturing` rises by `+1.8 pp`), while numerical medians and business personas remain virtually unchanged.

![Gamma Comparison and Stability](../../reports/figures/phase4_1_cluster_quality/07_gamma_comparison_and_stability.png)
*Figure 7: Objective composition shift from `10.5%` to `18.4%` categorical cost share (left) and establishment reassignment flows among the `645` boundary-shifted units (right).*

---

## 8. SchemeMatch Business Utility & Mandatory Governance

### 8.1 Responsible Peer-Group Context (Interpretation)

The four clusters effectively segment establishments along **operational scale**, **employment headcount**, **sector concentration (`C — Manufacturing` vs `G — Wholesale and retail trade`)**, **ownership structure (`PROPRIETARY` vs non-proprietary in `C0`)**, and **operational indicator patterns (`b2i227`/`b2i222`/`b2i223`)**. In SchemeMatch, a cluster label can responsibly power **descriptive peer-group context** such as:
- *"Your enterprise profile aligns with Peer Group C2 (mid-scale commercial/trade establishments; peer median 2 workers, median operational receipts ~₹1.26L–₹1.29L in the Discovery sample)."*

### 8.2 Potentially Misleading Interpretations & Mandatory Governance

To prevent misuse in SchemeMatch:
- **Cluster assignment is contextual peer-group information only.**
- **It must never determine statutory scheme eligibility** or serve as proof of eligibility.
- **Operational receipts** (`receipts_component_sum_rs`) are **not** legal annual turnover under GST/MSME statutes.
- **GVA** (`gross_value_added_market_rs`) is **not** personal net income.
- **Fixed asset market value** (`fixed_assets_owned_market_value_rs`) is **not** eligible plant and machinery investment under MSMED Act definitions.
- **Survey ownership categories** (`ownership_form`) do **not** establish gender, caste, or other statutory identity.
- **Unverified information must remain unverified**; statutory eligibility must continue to rely exclusively on the deterministic rules engine and verified KYC/evidence fields.

---

## 9. Limitations

1. **Unweighted Sample Diagnostics:** All metrics reflect the unweighted `n = 20,000` Discovery sample (`PCG64`, `seed=20261120`), not survey-weighted (`mlt`) national population estimates.
2. **Subsampled Silhouette:** Mixed-type silhouette was computed on a `4,000`-row stratified subsample (`20%`) to stay within safe memory limits.
3. **Boundary Overlap in `C3`:** `36.9%–38.3%` of `C3` points sit closer to a neighboring cluster (`C1`) than to `C3` in mixed distance, so borderline `C1/C3` peer-group assignments should not be over-interpreted.
4. **Incomplete 6-Run Grid:** Only `2 / 6` frozen `P2-PILOT` configurations have executed (`gm0p5` and `gm1p0` at `seed=20261109`).

---

## 10. Final Recommendation

- **Mathematical Clustering Quality:** **Modest but structurally coherent** (`mixed silhouette 0.17–0.19`), strong on `C1`/`C2` and upper-tail `C0`, weaker at the `C1–C3` boundary.
- **Cluster Interpretability:** **High** — unscaled medians, IQRs, and categorical shares map cleanly to four distinct real-world enterprise tiers.
- **SchemeMatch Peer-Group Utility:** **Suitable for descriptive peer-group benchmarking only**, strictly decoupled from statutory eligibility rules.
- **Gamma Sensitivity:** **Low-to-moderate** (`96.78%` agreement between `0.5x` and `1.0x`; neither is declared a winner based on raw cost).
- **Remaining Experimental Uncertainty (Next Steps):** Before selecting or promoting a final model, execute the remaining four frozen `P2-PILOT` runs (`gamma=2.0x` at `seed=20261109`, plus `0.5x`, `1.0x`, `2.0x` at `seed=20261110`) to establish:
  1. **Seed stability** (`seed=20261109` vs `seed=20261110` at each $\gamma$),
  2. Whether **`gamma=2.0x`** over-weights categoricals or improves `C1–C3` separation, and
  3. **Survey-weighted (`mlt`) post-hoc profiles** prior to any 6-run publication approval.
