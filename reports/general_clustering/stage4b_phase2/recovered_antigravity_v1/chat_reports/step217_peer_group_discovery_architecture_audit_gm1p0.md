# Peer Group Discovery Architecture Audit — Gamma 1.0

*(Read-only architecture and source-code audit. No application code, model artifacts, or frozen experiment inputs were modified.)*

---

## 1. Existing Model Inference Audit

Inspected `model.joblib` (`kmodes==0.12.2`, `KPrototypes.predict`, `kmodes.util.encode_features`):

1. **Unseen-record prediction:** **Supported** via `model.predict(X, categorical=[6, 7, 8, 9, 10])` (deterministic: delegates to `labels_cost(Xnum, Xcat, self._enc_cluster_centroids, self.num_dissim, self.cat_dissim, self.gamma)[0]`).
2. **Input format & feature order:** `(N, 11)` array or `DataFrame` in exact `FEATURE_ORDER` ([mixed_representation.py](file:///E:/SchemeMatch-AI/src/schememmatch/mixed_representation.py#L30-L46)):
   - Indices `0..5` (numeric `float64`, **scaled**): `receipts_component_sum_rs__scaled`, `employment_total_headcount__scaled`, `tenure_under_current_owner_at_location__scaled`, `opex_total_rs__scaled`, `gross_value_added_market_rs__scaled`, `fixed_assets_owned_market_value_rs__scaled`.
   - Indices `6..10` (categorical `str`): `ownership_form`, `nic_section`, `b2i227`, `b2i222`, `b2i223`.
3. **Training-time transforms required at inference:** **Yes.** Raw values must pass through `apply_transform` (`log1p`, `sqrt_nonneg`, `signed_log1p`) and `RobustScalerNumPy` using the frozen `CORE_6` parameters in [stage1b_scaler_parameters.csv](file:///E:/SchemeMatch-AI/reports/general_clustering/stage1b_scaler_parameters.csv).
4. **Category encoding & vocabulary:** `predict()` calls `encode_features(Xcat, enc_map=self._enc_map)`.
   - **Critical format mismatch:** `model._enc_map` expects full labels from [discovery_category_mapping_v2.json](file:///E:/SchemeMatch-AI/reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_category_mapping_v2.json) (e.g. `"C — Manufacturing"`, `"1 — Yes"`, `"2 — No"`), whereas the backend's [member1_adapter.py](file:///E:/SchemeMatch-AI/backend/backend/app/services/member1_adapter.py#L51-L115) normalizes `nic_section` to 1-letter codes (`"C"`) and `b2i227`/`b2i222`/`b2i223` to `"1"`/`"2"`. Passing `"C"` or `"1"` directly to `model.predict()` silently maps them to `-1` (mismatch).
   - **Sample coverage gap in `model._enc_map`:** `OTHER` (`ownership_form`) and `D — Electricity, gas, steam and air conditioning supply` (`nic_section`) were absent from the 20,000-row sample, so `model._enc_map` maps them to `-1` (treated as non-matching against all 4 centroids).
5. **Missing / unknown values:** `KPrototypes.predict` calls `sklearn.utils.check_array`, which **raises `ValueError` on `NaN`/`None`**. Inference must reject or hold incomplete profiles (`INCOMPLETE_PROFILE`) rather than silently imputing (per `AGENTS.md` Rule 6).
6. **Application environment gap:** [backend/backend/requirements.txt](file:///E:/SchemeMatch-AI/backend/backend/requirements.txt) currently lacks `kmodes==0.12.2`, `numpy==1.26.4`, `pandas==2.2.3`, `scipy==1.15.3`, `scikit-learn==1.6.1`, and `joblib==1.6.0`. *(Note: scoring directly from `prototypes.json` using the exact squared-Euclidean + `gamma * mismatch` formula is mathematically identical to `KPrototypes.predict` and avoids `joblib`/`kmodes` unpickling dependencies in FastAPI.)*

---

## 2. Preprocessing & Feature Contract

- **Numerical contract:** Non-null finite inputs; `receipts_component_sum_rs >= 0`, `employment_total_headcount >= 0`, `tenure_under_current_owner_at_location >= 0`, `opex_total_rs >= 0`, `fixed_assets_owned_market_value_rs >= 0`, `gross_value_added_market_rs` signed (`signed_log1p`).
- **Categorical contract:** Translate backend codes (`"C"` → `"C — Manufacturing"`, `"1"` → `"1 — Yes"`, `"2"` → `"2 — No"`, `normalize_ownership_form` → `PROPRIETARY` etc.) to exact `discovery_category_mapping_v2.json` strings before scoring.

---

## 3. Proposed Peer-Group Discovery Architecture

Integrate into the existing FastAPI/SQLAlchemy backend and React/Vite frontend (no second backend):

1. **Applicant Business Profile:** Read active `EnterpriseProfileVersion` ([profile.py](file:///E:/SchemeMatch-AI/backend/backend/app/schemas/profile.py)) via `GET /api/profiles/{id}/active-profile`.
2. **Feature Validation & Preprocessing:** New backend service (e.g., `peer_group_service.py`) validates completeness of the 6 `CORE_6` + 5 categoricals, applies Stage 1B transforms + frozen `RobustScaler` parameters, and maps categoricals to `discovery_category_mapping_v2.json` strings.
3. **K-Prototypes Cluster Assignment:** Assign nearest cluster `k ∈ {0, 1, 2, 3}` using `resolved_gamma = 0.46778906338401455` (via `prototypes.json` or pinned `model.joblib`).
4. **Peer-Group Retrieval:** Query a pre-indexed read-only peer catalog (the 20,000-row sample assignments joined with non-identifying `CORE_6` + categoricals, or an offline SQLite/Parquet index).
5. **Similarity-Based Ranking:** Rank peers within cluster `k` by K-Prototypes mixed distance to the applicant's preprocessed vector.
6. **Attribute-Based Filtering (Faceting):** Apply optional filters (`nic_section`, `b2i227`, operational scale bands).
7. **Presentation:** Display peer-group summary, cluster context, and ranked non-identifying peer examples in React alongside (and visually separated from) statutory eligibility results.

---

## 4. Similarity Ranking Design

- **Recommended method:** Reuse the exact K-Prototypes mixed distance between the applicant's preprocessed vector $(x_{\text{num}}, x_{\text{cat}})$ and each peer record $(p_{\text{num}}, p_{\text{cat}})$ in the assigned cluster:
  $$d(x, p) = \sum_{j=1}^{6} (x_{\text{num}, j} - p_{\text{num}, j})^2 + \gamma \sum_{m=1}^{5} \mathbb{I}(x_{\text{cat}, m} \neq p_{\text{cat}, m}), \quad \gamma = 0.46778906338401455$$
- **Why record-to-record (not prototype) distance for ranking:** Prototype distance measures centrality to the cluster mode/mean, whereas **record-to-record distance** finds peers that match the applicant's specific `nic_section` and scale (critical in broad clusters like Cluster 1).
- **Ties & missing values:** Break exact distance ties deterministically by `(numeric_distance, sample_row_position)`. Refuse/flag ranking when required `CORE_6` fields are missing (no silent zero-imputation).

---

## 5. Cluster-Specific Faceting Design (Especially Cluster 1)

Without refitting `k=4`, add post-assignment faceted filtering within the assigned cluster:
- **`nic_section` (`b2i202a`):** Exact section match or broad sector (`MANUFACTURING`, `TRADING`, `SERVICES` per `normalize_nic_section`). Essential for Cluster 1 (`47.93%` of sample across 13 NIC sections).
- **Registration (`b2i227`):** `1 — Yes` vs `2 — No` (splits Cluster 1's `35.8%` registered vs `64.2%` unregistered peers).
- **Operational scale band:** Headcount (`1`, `2`, `3+` workers) and receipts quantile band (e.g., P25/P50/P75 within cluster).
- **Digital indicators (`b2i222`, `b2i223`) & `ownership_form`:** Optional secondary filters.

---

## 6. Integration Points with Existing Backend / Frontend

- **Backend ([api/integration.py](file:///E:/SchemeMatch-AI/backend/backend/app/api/integration.py), [services/member1_adapter.py](file:///E:/SchemeMatch-AI/backend/backend/app/services/member1_adapter.py)):**
  - Extend `api/integration.py` (or add `api/peer_groups.py` under `api_router`) with e.g. `POST /api/v1/integration/peer-groups/discover` (accepting `establishment_id` or `Member1ASUSECore6Features` + `Member1ASUSECategoricalFeatures`, returning assigned cluster, facet counts, and top-`N` non-identifying peer profiles).
  - Keep [rules/engine.py](file:///E:/SchemeMatch-AI/backend/backend/app/rules/engine.py) and [services/eligibility_service.py](file:///E:/SchemeMatch-AI/backend/backend/app/services/eligibility_service.py) completely untouched and independent.
- **Frontend ([services/api.ts](file:///E:/SchemeMatch-AI/backend/frontend/src/services/api.ts), [pages/Member1IntegrationHub.tsx](file:///E:/SchemeMatch-AI/backend/frontend/src/pages/Member1IntegrationHub.tsx), [pages/SchemeDiscoveryPage.tsx](file:///E:/SchemeMatch-AI/backend/frontend/src/pages/SchemeDiscoveryPage.tsx)):**
  - Replace the static/simulated tabs in `Member1IntegrationHub.tsx` or add a peer-group panel in `SchemeDiscoveryPage.tsx` calling the new `ApiService` method, with explicit non-interference banners.

---

## 7. Governance Boundaries, Risks & Implementation Sequence

- **Hard governance boundaries preserved:** Cluster membership = similarity context only; operational receipts ≠ statutory turnover; market GVA ≠ personal net income; fixed asset market value ≠ eligible plant & machinery investment; `ownership_form` never infers gender/caste; unknown statutory facts remain `NEEDS_VERIFICATION`.
- **Key risks:** (1) `gm=1.0` is single-seed (`20261109`) on `20,000` Discovery rows — not yet seed-stability-verified or Validation-scored; (2) backend `requirements.txt` lacks ML inference packages unless pure-NumPy `prototypes.json` scoring is used; (3) `model._enc_map` lacks `OTHER` and `nic_section = D`.
- **Recommended sequence:** (1) Verify `gm=1.0` seed stability (`20261110`) & full-Discovery/Validation scoring; (2) Implement backend `peer_group_service.py` (using `prototypes.json` + `stage1b_scaler_parameters.csv` + category translation); (3) Expose peer-group endpoint + unit tests; (4) Wire frontend peer-group & faceting UI with governance disclaimers.