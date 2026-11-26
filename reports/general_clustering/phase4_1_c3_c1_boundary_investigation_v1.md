# SchemeMatch Phase 4.1 — C3–C1 Boundary Investigation (`P2-PILOT`)

**Status:** Strictly read-only forensic boundary investigation of verified staging artifacts (not promoted/published)  
**Scope:** Run 1 (`gamma=0.5x`, `seed=20261109`) and Run 2 (`gamma=1.0x`, `seed=20261109`) on the frozen `n = 20,000` Discovery sample (`463,255` Discovery population; zero Validation/Holdout data used)  
**Evidence Classification Tags:** All conclusions are tagged as **`[VERIFIED]`** (directly observed from hashed staging artifacts and exact deterministic reconstruction), **`[PARTIALLY VERIFIED]`** (observed on the `4,000`-row stratified subsample rather than all `20,000` rows), **`[NOT VERIFIED]`** (cannot be tested without executing new experiments), or **`[INTERPRETATION]`** (analytical/domain synthesis).

---

## 1. Executive Findings

1. **`[VERIFIED]` C3's Negative-Silhouette Overlap Targets C1 Almost Exclusively (`99.7%`):** In the `4,000`-row stratified silhouette evaluation sample (`seed=42`), **`320 / 321` (`99.69%`)** negative-silhouette `C3` establishments in Run 1 (`38.31%` of `C3`) and **`318 / 319` (`99.69%`)** in Run 2 (`36.92%` of `C3`) have **`C1` as their nearest competing cluster** (only `1` establishment points to `C2` and `0` to `C0` in each run).
2. **`[VERIFIED]` Every C3 Establishment Is Closer to the C3 Prototype Than to C1:** Under the K-Prototypes objective, **`0 / 4,192`** (Run 1) and **`0 / 4,366`** (Run 2) `C3` establishments are closer to `C1`'s prototype than to `C3`'s prototype.
3. **`[VERIFIED]` + `[INTERPRETATION]` Root Cause of Negative Pairwise Silhouettes — Zero-Receipts Spike + Upper-Tail Proximity:** `C3` contains a **`~21–22%` zero-receipts spike** (`921 / 4,192 = 21.97%` in Run 1; `919 / 4,366 = 21.05%` in Run 2) at the `log1p + RobustScaler` floor (`-4.1857`). This extreme lower tail inflates `C3`'s within-cluster pairwise distance $a_i$, pushing `C3`'s upper-receipts establishments (negative-silhouette median `₹5,260` R1 / `₹5,500` R2) closer in *average pairwise distance* $b_i$ to the tightly packed `C1` cluster than to `C3` itself.
4. **`[VERIFIED]` C3 vs C1 Separation Is Driven by Scale (Receipts/GVA/Opex) and Sector/Flags (`nic_section`, `b2i227`), Not Headcount or Assets:** Between `C3` and `C1`, `receipts` (`Cohen's d = 1.945` R1 / `1.876` R2; overlap `OVL = 0.101`–`0.103`), `GVA` (`d = 1.477` / `1.468`), and `opex` (`d = 1.293` / `1.273`) differ sharply, alongside `nic_section` (`TVD = 0.579`–`0.589`) and `b2i227` (`TVD = 0.257`–`0.272`). Conversely, `employment`, `tenure`, `fixed_assets`, `ownership_form`, and `b2i222` are nearly identical (`OVL = 0.888`–`0.934`, `TVD <= 0.018`).
5. **`[INTERPRETATION]` SchemeMatch Utility:** `C3` represents a genuine **marginal / ultra-low-turnover micro-enterprise peer group** (`median receipts ~₹3,000–₹3,120`, `median GVA ~₹3,250–₹3,350`), but its `~₹5,000–₹9,000` upper boundary blends continuously into `C1` (`P10 = ₹9,300–₹9,650`), so SchemeMatch must present `C3` purely as descriptive peer-group context and communicate boundary ambiguity.

---

## 2. Source Artifact Verification

- **`[VERIFIED]` Staging Directory:** `D:\Unsupervised\data\processed\general_clustering\stage4b_phase2\p2_pilot_v1\runs\.stage4b_p2_pilot_core6_v1.six-run-staging-1cm7grtk`
- **`[VERIFIED]` SHA-256 Digests:** For both `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1` and `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1`, SHA-256 hashes of `sample_assignments.parquet`, `prototypes.json`, and `worker_result.json` matched `run_manifest.json["artifacts_sha256"]` identically.
- **`[VERIFIED]` Feature & Scaler Alignment:** Joined `20,000` rows by `sample_row_position` to `discovery_mixed_v2.parquet` (`463,255` Discovery rows) and inverse-transformed all 6 numerical features using `CORE_6` parameters from `reports/general_clustering/stage1b_scaler_parameters.csv`.
- **`[PARTIALLY VERIFIED]` Silhouette Subsample:** Because individual silhouette values were not saved in staging, we reconstructed them identically on the **`4,000`-row stratified subsample (`20%` per Run 1 cluster, `seed=42`)** using the mixed K-Prototypes distance $\sqrt{\|x^{\text{num}}_i - x^{\text{num}}_k\|_2^2 + \gamma \, d_H(x^{\text{cat}}_i, x^{\text{cat}}_k)}$.

---

## 3. C3 Silhouette Investigation

| Metric (`n=4,000` Subsample) | Run 1 (`gamma=0.5x`) | Run 2 (`gamma=1.0x`) |
| :--- | :---: | :---: |
| **C3 Subsample Count** | `838` | `864` |
| **Mixed Silhouette Mean / Median** | `0.0520` / `0.0515` | `0.0546` / `0.0530` |
| **Mixed Silhouette Min / Max** | `-0.2043` / `0.2841` | `-0.2127` / `0.2782` |
| **Negative Silhouette Count (%)** | `321` (`38.31%`) | `319` (`36.92%`) |
| **Nearest Competing Cluster (Neg Sil)** | **`C1: 320`**, `C2: 1`, `C0: 0` | **`C1: 318`**, `C2: 1`, `C0: 0` |
| **Nearest Competing Cluster (All C3)** | **`C1: 830`**, `C2: 8`, `C0: 0` | **`C1: 855`**, `C2: 9`, `C0: 0` |

### Positive vs. Negative Silhouette C3 Profiles (`[PARTIALLY VERIFIED]`)

- **Unscaled Receipts (`receipts_component_sum_rs`):** Positive-silhouette `C3` establishments have median **`₹1,600`** (Run 1, `scaled mean = -2.199`) and **`₹1,800`** (Run 2, `scaled mean = -2.127`), whereas negative-silhouette `C3` establishments have median **`₹5,260`** (Run 1, `scaled mean = -0.704`) and **`₹5,500`** (Run 2, `scaled mean = -0.688`).
- **Other Numerical Features:** Negative-silhouette `C3` points also have slightly higher GVA (`₹3,900` vs `₹2,600` R1; `₹4,040` vs `₹2,690` R2) and fixed assets (`₹94,250` vs `₹81,150` R1), while employment (`median 1.0`) and tenure (`6–7 yrs`) barely differ.
- **Categorical Composition:** Negative-silhouette `C3` points are **`100.0%` `PROPRIETARY`**, **`100.0%` `b2i222 = 2 — No`**, and disproportionately concentrated in **`C — Manufacturing` (`48.3%` R1 / `48.9%` R2 vs `32.3%` / `34.5%` in positive `C3`)** and **`L — Real estate activities` (`24.9%` R1 / `24.5%` R2)**. Meanwhile, `S — Other service activities` accounts for `29.4%` (R1) / `27.9%` (R2) of positive-silhouette `C3`.

![C3 Negative Silhouette Nearest Cluster](../../reports/figures/phase4_1_c3_c1_investigation/03_c3_neg_silhouette_nearest_cluster.png)
*Figure 1: Nearest competing cluster for negative-silhouette C3 establishments (`320/321` in Run 1 and `318/319` in Run 2 point to C1).*

![C3 Positive vs Negative Silhouette Profiles](../../reports/figures/phase4_1_c3_c1_investigation/02_c3_pos_vs_neg_silhouette_profiles.png)
*Figure 2: Numerical scaled means (left) and top NIC section shares (right) comparing positive- and negative-silhouette C3 observations (Run 1).*

---

## 4. C3 vs. C1 Full Comparison (`n = 20,000` Sample)

### 4.1 Numerical Comparison (`[VERIFIED]`)

| Feature (`Unit`) | Run | C1 Median (`P10`–`P90`) | C3 Median (`P10`–`P90`) | Cohen's $d$ (Scaled) | Rank-Biserial $r$ | Histogram Overlap |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Receipts** (`INR`) | R1 | `26,500` (`9,300`–`127,983`) | `3,000` (`0`–`6,500`) | **`1.945`** | **`-0.982`** | **`0.101`** |
| **Receipts** (`INR`) | R2 | `26,500` (`9,650`–`122,994`) | `3,120` (`0`–`6,700`) | **`1.876`** | **`-0.983`** | **`0.103`** |
| **GVA** (`INR`) | R1 | `11,155` (`5,161`–`21,221`) | `3,250` (`1,090`–`13,282`) | **`1.477`** | `-0.705` | `0.362` |
| **GVA** (`INR`) | R2 | `11,147` (`5,270`–`20,780`) | `3,350` (`1,110`–`12,940`) | **`1.468`** | `-0.712` | `0.354` |
| **Opex** (`INR`) | R1 | `1,690` (`500`–`5,490`) | `370` (`60`–`2,785`) | **`1.293`** | `-0.626` | `0.450` |
| **Opex** (`INR`) | R2 | `1,679` (`500`–`5,307`) | `380` (`60`–`2,649`) | **`1.273`** | `-0.623` | `0.459` |
| **Fixed Assets** (`INR`) | R1 | `115,275` (`18,865`–`512,360`) | `86,725` (`8,455`–`475,995`) | `0.251` | `-0.124` | `0.888` |
| **Tenure** (`years`) | R1 | `7.0` (`2.0`–`20.0`) | `6.0` (`2.0`–`20.0`) | `0.089` | `-0.062` | `0.930` |
| **Employment** (`persons`) | R1 | `1.0` (`1.0`–`2.0`) | `1.0` (`1.0`–`1.0`) | `0.062` | `-0.047` | `0.932` |

### 4.2 Categorical Comparison (`[VERIFIED]`)

| Categorical Feature | Run 1 TVD | Run 2 TVD | Key Distinguishing Pattern |
| :--- | :---: | :---: | :--- |
| `nic_section` | **`0.579`** | **`0.589`** | `C3` is led by `C — Manufacturing` (`40.9%`/`42.7%`); `C1` by `G — Trade` (`27.9%`/`28.1%`) |
| `b2i227` | **`0.272`** | **`0.257`** | `2 — No` is `89.7%`/`89.9%` in `C3` vs `62.5%`/`64.2%` in `C1` |
| `b2i223` | `0.179` | `0.162` | `2 — No` is `76.5%`/`76.7%` in `C3` vs `58.6%`/`60.5%` in `C1` |
| `b2i222` | `0.018` | `0.016` | Nearly identical (`2 — No` is `98.2%`/`98.3%` in `C3` vs `96.5%`/`96.7%` in `C1`) |
| `ownership_form` | `0.013` | `0.012` | Nearly identical (`PROPRIETARY` is `98.4%`/`98.5%` in `C3` vs `99.7%` in `C1`) |

![C3 vs C1 Numerical Distributions](../../reports/figures/phase4_1_c3_c1_investigation/01_c3_vs_c1_numerical_distributions.png)
*Figure 3: Kernel density distributions of C3 vs C1 across all six scaled numerical features with Cohen's $d$ and histogram overlap coefficients (Run 1).*

![C3 vs C1 Categorical Comparison](../../reports/figures/phase4_1_c3_c1_investigation/04_c3_vs_c1_categorical_comparison.png)
*Figure 4: Total Variation Distance (left) and category proportions (right) comparing C3 and C1 across all five categorical features.*

---

## 5. C3 Internal Heterogeneity (`[VERIFIED]` + `[INTERPRETATION]`)

- **`[VERIFIED]` Zero-Receipts Spike:** `921 / 4,192` (`21.97%`) in Run 1 and `919 / 4,366` (`21.05%`) in Run 2 sit at `< ₹1` (`-4.1857` scaled), creating a sharp bimodal split in `receipts_component_sum_rs__scaled` between the zero-receipts spike and the `₹1,500–₹7,000` main body.
- **`[VERIFIED]` Manufacturing vs. Non-Manufacturing Within C3:** `C — Manufacturing` accounts for `40.89%` (Run 1, `1,714 / 4,192`) and `42.67%` (Run 2, `1,863 / 4,366`), while non-manufacturing sectors make up `59.11%` / `57.33%`. Within Run 1 `C3`, manufacturing units have slightly higher median receipts (`₹3,500` vs `₹2,500`) but **lower** median GVA (`₹2,410.5` vs `₹4,270`) than non-manufacturing units.
- **`[VERIFIED]` Prototype Proximity:** Zero `C3` establishments (`0 / 4,192` R1, `0 / 4,366` R2) are closer to `C1`'s prototype than to `C3`'s prototype.
- **`[INTERPRETATION]` Summary of Structure:** `C3` is **not** a collection of misassigned `C1` points; rather, it is a genuine low-turnover segment whose internal variance is stretched by the `~21–22%` zero-receipts spike, causing its upper tail (`₹5,000–₹7,000`) to look closer to `C1` under average pairwise silhouette distance.

![C3 Internal Heterogeneity](../../reports/figures/phase4_1_c3_c1_investigation/06_c3_internal_heterogeneity.png)
*Figure 5: Bimodal `receipts_component_sum_rs__scaled` distribution showing the ~22% zero-receipts spike (left) and unscaled medians for Manufacturing vs Non-Manufacturing inside C3 (right).*

---

## 6. Gamma Sensitivity (`0.5x` vs `1.0x`) (`[VERIFIED]`)

- **Negative Silhouette Rate:** Increasing `gamma` from `0.5x` to `1.0x` **slightly reduces** `C3`'s negative silhouette rate from `38.31%` (`321 / 838`) to `36.92%` (`319 / 864`), while `99.69%` of negative-silhouette `C3` points still point to `C1`.
- **`187` `C1 -> C3` Movers:** Doubling `gamma` shifts `187` establishments from `C1` to `C3` (and only `11` from `C3` to `C1`). These `187` movers have median unscaled receipts of **`₹7,000`** and strongly match `C3`'s categorical profile: **`79.68%` `C — Manufacturing`**, **`92.51%` `b2i227 = 2 — No`**, and **`80.21%` `b2i223 = 2 — No`**.

![Gamma C3 Boundary Comparison](../../reports/figures/phase4_1_c3_c1_investigation/05_gamma_c3_boundary_comparison.png)
*Figure 6: C3 negative-silhouette share at `gamma=0.5x` vs `gamma=1.0x` (left) and categorical profile of the 187 `C1 -> C3` boundary movers (right).*

---

## 7. SchemeMatch Implications (`[INTERPRETATION]` + Governance)

- **What Makes C3 Distinctive:** `C3` captures ultra-low-turnover, single-operator (`median employment = 1.0`), largely unbanked/unregistered (`~90%` `b2i227 = No`, `~98%` `b2i222 = No`) micro-units (`median receipts ₹3,000–₹3,120`, `median GVA ₹3,250–₹3,350`).
- **Ambiguous Boundary:** Establishments in the `₹5,000–₹9,000` receipts range (especially `C — Manufacturing` with `2 — No` flags) sit in the `C3–C1` transition zone; this overlap is a **moderate analytical limitation** for hard cluster boundaries, not a fatal flaw for peer-group context.
- **Responsible SchemeMatch Display & Mandatory Boundary:** Display `C3` peer medians/IQRs (e.g., peer median receipts and GVA) with an explicit note that `C3` and `C1` share a continuous boundary for single-worker micro-units. **Cluster assignment must remain peer-group context only and must never determine statutory scheme eligibility.**

---

## 8. Possible Future Remedies (Conceptual Evaluation Only — `[NOT VERIFIED]`)

| Option | Conceptual Assessment |
| :--- | :--- |
| **1. Retain `k=4`, `gamma=0.5x`** | Preserves numerical receipts/GVA separation (`OVL=0.101`) with `96.78%` stability; `C3` overlap remains ~38%. |
| **2. Retain `k=4`, `gamma=1.0x`** | Slightly lowers `C3` negative silhouette (`36.9%`) and pulls `187` manufacturing/`2 — No` units into `C3`. |
| **3. Test different `k` (e.g., `k=5` in future experiment)** | Could test whether `C3`'s `~21–22%` zero-receipts spike separates into its own sub-cluster, reducing `C3`'s internal SSE. |
| **4. Reconsider numerical feature set** | Removing `tenure` ($\eta^2 \le 0.0075$) would reduce noise, though `tenure` is not driving the `C3–C1` overlap. |
| **5. Examine feature scaling (`log1p + RobustScaler`)** | `log1p` stretches `0` vs `₹3,000` to `-4.19` vs `-0.93` (`3.26` IQR units apart), directly inflating `C3`'s internal pairwise distance $a_i$ and causing `C3`'s upper tail to register negative pairwise silhouettes against `C1`. |

---

## 9. Final Recommendation

1. **`[VERIFIED]`** `C3` is **not** a spurious artifact: `0` `C3` points are closer to `C1`'s prototype, and `C3` is separated from `C1` by a ~9× median receipts gap (`₹3,000` vs `₹26,500`, `Cohen's d ~ 1.9`) and sharp `nic_section`/`b2i227` differences.
2. **`[INTERPRETATION]`** `C3`'s `37%–38%` negative pairwise silhouette rate is a geometric consequence of `C3`'s `~21–22%` zero-receipts spike under `log1p + RobustScaler` inflating $a_i$, combined with a continuous `₹5,000–₹9,000` boundary with `C1`.
3. **`[NOT VERIFIED]`** Keep the frozen `P2-PILOT` configuration unchanged, complete the remaining four frozen runs (`gamma=2.0x` and `seed=20261110`), and treat `k=5` or scaling sensitivity as separate post-`P2-PILOT` experiments if sharper `C3` cohesion is required.
