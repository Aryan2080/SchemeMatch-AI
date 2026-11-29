> **PUBLICATION-REDACTED COPY** of the step 223 AI-generated chat report. The internal sample row locator in the "Near-tie boundary" bullet is replaced with `[REDACTED]`. All other text is verbatim. The original and both hashes are listed in `PROVENANCE.md` section 9.

# Inference Readiness & Category Coverage Audit — Gamma 1.0

*(Strictly read-only audit against `discovery_mixed_v2.parquet`, [discovery_category_mapping_v2.json](file:///E:/SchemeMatch-AI/reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_category_mapping_v2.json), `model.joblib`, `prototypes.json`, `worker_result.json`, and `backend/backend/app/`.)*

---

## 1. Full Categorical Coverage Matrix

| Feature | Full Discovery (`463,255`) | Mapping v2 | 20k Sample & `model._enc_map` | Absent from Model | Full Discovery Rows Affected | Backend Adapter Format ([member1_adapter.py](file:///E:/SchemeMatch-AI/backend/backend/app/services/member1_adapter.py)) |
|---|---|---|---|---|---|---|
| **`ownership_form`** | `6` | `6` | `5` | `OTHER` | `11` (`0.0024%`) | Matches (`PROPRIETARY`, etc.); adapter also allows `SHG` which is absent from Mapping v2 & Discovery |
| **`nic_section`** | `15` | `15` | `14` | `D — Electricity, gas, steam and air conditioning supply` | `17` (`0.0037%`) | `normalize_nic_section` outputs 1-letter code (`"C"`), **not** `"C — Manufacturing"` |
| **`b2i227`** | `2` | `2` | `2` | None | `0` | `validate_categorical_binary_code` outputs `"1"` / `"2"`, **not** `"1 — Yes"` / `"2 — No"` |
| **`b2i222`** | `2` | `2` | `2` | None | `0` | `validate_categorical_binary_code` outputs `"1"` / `"2"`, **not** `"1 — Yes"` / `"2 — No"` |
| **`b2i223`** | `2` | `2` | `2` | None | `0` | `validate_categorical_binary_code` outputs `"1"` / `"2"`, **not** `"1 — Yes"` / `"2 — No"` |

- **Total Discovery records affected by categories absent from the 20k-trained model:** `28 / 463,255` (**`0.0060%`**).

---

## 2. Preprocessing Contract

- **Numerical features (`float64`, exact order `0..5`):** `receipts_component_sum_rs`, `employment_total_headcount`, `tenure_under_current_owner_at_location`, `opex_total_rs`, `gross_value_added_market_rs`, `fixed_assets_owned_market_value_rs`.
  - **Domain constraints ([numerical_matrix_utils.py](file:///E:/SchemeMatch-AI/src/schememmatch/numerical_matrix_utils.py#L170-L183)):** First 5 features must be finite and `>= 0`; `gross_value_added_market_rs` must be finite (signed allowed). No clipping.
  - **Pipeline ([build_numerical_matrices.py](file:///E:/SchemeMatch-AI/scripts/experiments/general_clustering/build_numerical_matrices.py#L291-L305)):** `apply_transform` (`log1p` for receipts/employment/opex/fixed_assets; `sqrt_nonneg` for tenure; `signed_log1p` for GVA) → `RobustScalerNumPy` using `CORE_6` parameters from [stage1b_scaler_parameters.csv](file:///E:/SchemeMatch-AI/reports/general_clustering/stage1b_scaler_parameters.csv).
  - **Missing/non-finite handling:** `KPrototypes.predict` calls `check_array`, which raises `ValueError` on `NaN`/`None`. Inference must require all 6 numericals + 5 categoricals (no silent imputation per `AGENTS.md` Rule 6).
- **Categorical translation:** Backend canonical codes (`"C"`, `"1"`, `"2"`) must be mapped to exact `discovery_category_mapping_v2.json` strings (`"C — Manufacturing"`, `"1 — Yes"`, `"2 — No"`) before distance computation.
- **Profile availability gap ([profile.py](file:///E:/SchemeMatch-AI/backend/backend/app/schemas/profile.py#L58-L71)):** All 11 `CORE_6` + categorical fields exist on `EnterpriseProfileVersionBase`, but all are `Optional[...] = None`; applicant profiles missing any of the 11 fields cannot be scored without returning an incomplete-profile status.

---

## 3. Prototype Integrity Report — **PASS**

Verified `prototypes.json` against `model.joblib` and `worker_result.json`:
- `feature_order` (`11` features) and `categorical_indices` (`[6, 7, 8, 9, 10]`) match `FEATURE_ORDER` exactly.
- `numeric_centroids` shape `(4, 6)`: **max absolute difference vs `model._enc_cluster_centroids[0]` = `0.0`**.
- `categorical_centroids` shape `(4, 5)`: **exact element-for-element match** vs `model.cluster_centroids_[:, 6:]`.
- `gamma`: `model.gamma == worker_result["resolved_gamma"] == 0.46778906338401455`.
- **Conclusion:** `prototypes.json` (+ `resolved_gamma`) can safely support pure-NumPy inference in the backend **without** `joblib` or installing `kmodes`/`scikit-learn` into [backend/backend/requirements.txt](file:///E:/SchemeMatch-AI/backend/backend/requirements.txt).

---

## 4. Prediction Parity Test Results (Read-Only Execution)

Executed read-only comparison between `model.predict(X, categorical=[6,7,8,9,10])` and pure-NumPy `argmin_k(sum((xnum - cnum[k])^2) + gamma * sum(xcat != ccat[k]))`:
- **20,000-row sample:** `100%` exact match (**`0` mismatches**); also `100%` match to saved `sample_assignments.parquet` labels.
- **Full 463,255-row Discovery dataset (including `OTHER` and `D`):** `100%` exact match (**`0` mismatches**).
- **Near-tie boundary in 20k sample:** Smallest margin between best and second-best cluster cost = `0.00029103` (at `sample_row_position = [REDACTED]`); both implementations agreed.
- **Unknown / absent categories (`UNKNOWN_OWNERSHIP`, `D — Electricity...`, `OTHER`):** `100%` exact match (`[1, 3, 2]`).
- **Missing / non-finite numericals (design requirement):** `model.predict` raises `ValueError`; pure-NumPy scorer must explicitly validate `np.isfinite` and reject `NaN`/`None` before scoring.

---

## 5. Unknown-Category Policy Recommendation

- **Known categories (in `model._enc_map`):** Score normally.
- **Valid ASUSE/Mapping-v2 categories absent from the 20k-trained model (`ownership_form = OTHER`, `nic_section = D — Electricity...`):** Allow scoring (since numeric + remaining 4 categoricals still determine similarity, and `model.predict` treats them as a `+gamma` mismatch across all 4 centroids), **and attach an explicit inference warning** (`ABSENT_FROM_TRAINING_SAMPLE_VOCABULARY`, reducing confidence / flagging for review).
- **Valid backend category not in Mapping v2 (`ownership_form = SHG`):** Return `INSUFFICIENT_MODEL_COVERAGE` (or explicit warning) — do not silently map to `PROPRIETARY`.
- **Invalid category codes (e.g., `"99"`, `"XYZ"`):** **Reject with HTTP 422 / validation error** — never silently map to ordinary categories.
- **Missing categorical values (`None`/`""`):** Refuse cluster assignment with `INCOMPLETE_PROFILE` (or reject at validation) rather than imputing.

---

## 6. Peer Catalog Readiness Assessment

- **Schema & PII safety:** `discovery_mixed_v2.parquet` contains **only** the 11 `CORE_6` + categorical columns — **no** direct establishment keys (`fsu`, `segno`, `sss`, `estno`) and **no** sensitive attributes (gender, social group, religion).
- **Exploratory catalog readiness:** The `20,000`-row sample (`sample_assignments.parquet` joined to `discovery_mixed_v2.parquet` via `sample_row_position`) is **safe and ready** for an internal non-identifying exploratory peer catalog.
- **`sample_row_position` handling:** Keep as an internal opaque catalog key (`peer_ref_id`) for tie-breaking and lookup; do not join to raw ASUSE tables or expose as a statutory identifier.
- **Full-Discovery (`463,255`) catalog:** Requires separate approval and full-Discovery scoring/validation before replacing the 20k exploratory catalog.

---

## 7. Blocking Issues
- **Code/format blockers before implementation:** (1) Categorical translation layer needed between `member1_adapter.py` (`"C"`, `"1"`, `"2"`) and `prototypes.json` (`"C — Manufacturing"`, `"1 — Yes"`, `"2 — No"`); (2) Applicant profile completeness check needed for optional `CORE_6` fields.
- **Scientific/governance blockers before production:** Single-seed (`20261109`) only; `seed=20261110` and Validation-split generalization + fairness audit remain incomplete.

---

## 8. Recommended Implementation Sequence
1. Build pure-NumPy inference & preprocessing module using `prototypes.json` + [stage1b_scaler_parameters.csv](file:///E:/SchemeMatch-AI/reports/general_clustering/stage1b_scaler_parameters.csv) + category translation map.
2. Add unit tests verifying prediction parity (`0` mismatches), unknown/absent category policy, and `NaN`/negative-domain rejection.
3. Build read-only 20k exploratory peer catalog index + faceted retrieval/ranking service.
4. Expose FastAPI endpoint under `api/integration.py` and wire React peer-group UI with mandatory non-interference disclaimers.