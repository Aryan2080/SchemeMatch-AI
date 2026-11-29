# P2-PILOT Three-Run Gamma Evaluation Report

*(Read-only investigation of staging directory [six-run-staging-zrza1y7t](file:///E:/SchemeMatch-AI/data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-zrza1y7t). The six-run experiment is **incomplete and NOT published**; run 4 `gm0p5_seed20261110` stopped on `system_available_memory_pressure`, and runs 5–6 did not execute.)*

---

## 1. Artifact Validation Table

All three completed runs (`seed=20261109`) reside under `E:\SchemeMatch-AI\data\processed\general_clustering\stage4b_phase2\p2_pilot_v1\runs\.stage4b_p2_pilot_core6_v1.six-run-staging-zrza1y7t\`:

| Check | `gm0p5_seed20261109_v1` | `gm1p0_seed20261109_v1` | `gm2p0_seed20261109_v1` |
|---|---|---|---|
| **Model artifact (`model.joblib`)** | ✅ Present (`42,912` B), loads `KPrototypes`, `model_sha256` OK | ✅ Present (`42,836` B), loads `KPrototypes`, `model_sha256` OK | ✅ Present (`42,874` B), loads `KPrototypes`, `model_sha256` OK |
| **Assignments (`sample_assignments.parquet`)** | ✅ `(20000, 2)`, matches `model.labels_` | ✅ `(20000, 2)`, matches `model.labels_` | ✅ `(20000, 2)`, matches `model.labels_` |
| **Sample anchor consistency** | ✅ `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900` | ✅ `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900` | ✅ `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900` |
| **Resolved gamma (`gamma_ref = 0.467789...`)** | ✅ `0.23389453169200727` | ✅ `0.46778906338401455` | ✅ `0.9355781267680291` |
| **`run_manifest.json` (12 artifacts)** | ✅ `fit_status=fit_completed`, `0` hash mismatches | ✅ `fit_status=fit_completed`, `0` hash mismatches | ✅ `fit_status=fit_completed`, `0` hash mismatches |
| **`supervision.json`** | ✅ `worker_succeeded_fit_result_required`, `sys_warn=False`, peak WS `455.2 MiB`, job peak `1479.7 MiB` | ✅ `worker_succeeded_fit_result_required`, `sys_warn=False`, peak WS `435.6 MiB`, job peak `1473.7 MiB` | ✅ `worker_succeeded_fit_result_required`, `sys_warn=False`, peak WS `458.2 MiB`, job peak `1471.6 MiB` |
| **Convergence (`worker_result.json`)** | `n_iter_=29`, `package_stopped_before_iteration_limit` (`converged=None`) | `n_iter_=25`, `package_stopped_before_iteration_limit` (`converged=None`) | `n_iter_=27`, `package_stopped_before_iteration_limit` (`converged=None`) |

**Unverified / Missing:** `seed=20261110` runs (`gm0p5` failed; `gm1p0`, `gm2p0` not run); experiment-level six-run publication did not occur ([experiment_failure.json](file:///E:/SchemeMatch-AI/data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-zrza1y7t/experiment_failure.json)).

---

## 2. Three-Gamma Comparison Table (`n = 20,000`, `k = 4`, `seed = 20261109`)

| Metric | `gamma = 0.5×` (`0.2339`) | `gamma = 1.0×` (`0.4678`) | `gamma = 2.0×` (`0.9356`) |
|---|---|---|---|
| **Total `cost_` (not directly comparable across γ)** | `61,144.48` | `67,459.99` | `79,308.08` |
| **Numeric squared-distance cost** | **`54,725.01`** | `55,052.82` (`+0.60%`) | `57,248.08` (`+4.61%`) |
| **Categorical mismatch count (of 100,000 cells)** | `27,446` (`27.45%`) | `26,523` (`26.52%`) | **`23,579`** (`23.58%`) |
| **Iterations / Fit time** | `29` / `60.98 s` | **`25`** / **`12.11 s`** | `27` / `43.70 s` |
| **Cluster counts** | `[903, 10018, 4887, 4192]` | `[913, 9585, 5136, 4366]` | `[7709, 6273, 1208, 4810]` |
| **Cluster shares** | `[4.52%, 50.09%, 24.44%, 20.96%]` | `[4.57%, 47.93%, 25.68%, 21.83%]` | `[38.55%, 31.36%, 6.04%, 24.05%]` |
| **Empty clusters** | `0` | `0` | `0` |
| **Smallest / Largest cluster** | `903` (`4.52%`) / `10,018` (`50.09%`) | `913` (`4.57%`) / `9,585` (`47.93%`) | **`1,208`** (`6.04%`) / **`7,709`** (`38.55%`) |
| **Max/Min size ratio** | `11.09×` | `10.50×` | **`6.38×`** |
| **Numeric Silhouette / CH / DB** | **`0.2045`** / **`6,194.9`** / **`1.4440`** | `0.1932` / `6,118.3` / `1.4687` | `0.1311` / `5,628.1` / `1.7048` |
| **Cat. mode purity (`ownership_form`, `nic_section`, `b2i227`, `b2i222`, `b2i223`)** | `0.980, 0.343, 0.705, 0.930, 0.670` | `0.980, 0.351, 0.722, 0.931, 0.690` | `0.980, 0.370, 0.785, 0.924, 0.763` |

**Pairwise partition agreement:** `gm0p5` vs `gm1p0`: `ARI = 0.9008`, `NMI = 0.8767` (very close); `gm1p0` vs `gm2p0`: `ARI = 0.6508`, `NMI = 0.6803`; `gm0p5` vs `gm2p0`: `ARI = 0.5771`, `NMI = 0.6270`.

### Trade-offs
- **`gm=0.5` → `gm=1.0`:** Reduces categorical mismatches by `923` (`-3.36%`) and slightly improves cluster balance (`10.50×` vs `11.09×`) with negligible numeric degradation (`+0.60%` numeric cost, `0.1932` vs `0.2045` silhouette).
- **`gm=1.0` → `gm=2.0`:** Improves cluster-size balance (`6.38×`) and categorical mismatches (`-2,944`, notably `b2i227` and `b2i223`), **but** causes a sharp drop in numeric cluster separation (`silhouette 0.1932 → 0.1311`, `DB 1.4687 → 1.7048`, `+3.99%` numeric cost).

---

## 3. Recommendation

**Preliminary recommendation: Gamma 1.0 (`resolved_gamma = 0.46778906338401455`)**

- **Evidence:** `gm=1.0` sits at the best mixed-space trade-off (elbow): it retains nearly identical numeric structure to `gm=0.5` (`ARI=0.9008`, `+0.60%` numeric cost) while improving categorical coherence (`-923` mismatches) and avoiding the steep numeric-separation loss seen at `gm=2.0` (`silhouette 0.1311`). It also stopped in the fewest iterations (`25`) and fastest fit time (`12.11 s`).
- **Explicit limitation:** Only **one estimator seed (`20261109`)** completed per gamma. **This comparison is preliminary and does NOT establish seed stability.**

---

## 4. Missing Evidence & Limitations
1. **No multi-seed evidence:** `seed=20261110` did not complete for any gamma.
2. **Sample-only (`n = 20,000` of `463,255`):** Full Discovery and Validation-split generalization have not been evaluated.
3. **Imbalance caveat at `gm=1.0`:** Largest cluster is `47.93%` (`9,585`) and smallest is `4.57%` (`913`) — acceptable for micro-enterprise skew, but needs domain profiling.
4. **Package stop-reason opacity:** `kmodes 0.12.2` does not expose whether `moves == 0` or `ncost >= prior_cost` stopped iteration (`converged=None`).

---

## 5. Readiness for Downstream SchemeMatch Clustering

- **Preliminary profiling / exploratory interpretation:** **Yes (with caveats).** The staged artifacts for `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1` are complete, hash-verified, and match the frozen sample anchor.
- **Final / production downstream integration:** **Not yet.** Before locking `gm=1.0` into production SchemeMatch backend/frontend:
  1. Run a **seed-stability check** (e.g., `seed=20261110` at `gm=1.0`),
  2. Perform **cluster profiling & domain validation** of the 4 clusters (especially the `47.9%` and `4.6%` clusters),
  3. Score **full Discovery (`463,255`)** and **Validation** splits + run the **post-hoc fairness audit** against held-out sensitive attributes.

---

## 6. Key Supporting Paths
- Staging root & failure record: [experiment_failure.json](file:///E:/SchemeMatch-AI/data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-zrza1y7t/experiment_failure.json)
- `gm=0.5` run: [worker_result.json](file:///E:/SchemeMatch-AI/data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-zrza1y7t/stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1/worker_result.json), [run_manifest.json](file:///E:/SchemeMatch-AI/data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-zrza1y7t/stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1/run_manifest.json)
- `gm=1.0` run: [worker_result.json](file:///E:/SchemeMatch-AI/data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-zrza1y7t/stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1/worker_result.json), [run_manifest.json](file:///E:/SchemeMatch-AI/data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-zrza1y7t/stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1/run_manifest.json)
- `gm=2.0` run: [worker_result.json](file:///E:/SchemeMatch-AI/data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-zrza1y7t/stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1/worker_result.json), [run_manifest.json](file:///E:/SchemeMatch-AI/data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-zrza1y7t/stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1/run_manifest.json)