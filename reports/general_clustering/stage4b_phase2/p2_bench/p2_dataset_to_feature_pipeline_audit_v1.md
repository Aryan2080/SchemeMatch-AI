# P2 Dataset-to-Feature Pipeline Audit v1

**Scope:** Static implementation and metadata review plus synthetic schema/parser tests. No Discovery, Validation, or Holdout rows were opened. No model was fitted or predicted.

## Executive assessment

The repository has a coherent, fail-closed **P2 mixed-input contract**: six finite `float64` numerical columns followed by five nominal string columns, with the five categorical positions fixed at `[6, 7, 8, 9, 10]`. The P2-DV builder preserves numeric values from the Stage 1B CORE6 matrices, normalizes selected categorical cells only after exact Discovery/Validation key membership, freezes its category vocabulary on Discovery, and checks row/key alignment. `fit_kprototypes_component()` accepts the exact contract and passes the categorical indices to K-Prototypes.

This establishes software-level compatibility, not current real-data readiness. Under the task boundary, I did not read the current Discovery representation or its sample, independently recheck its row values, calculate gamma, or execute an estimator. The existing P2-DV manifest reports a validated representation and records row/schema/value checks, but those are claims in the artifact manifest rather than checks rerun by this audit. A separate risk exists upstream: numeric parsing in aggregation code uses `errors="coerce"`, so invalid tokens can become indistinguishable from missing values and, in component sums, may be omitted while other valid components remain. That behavior should be reviewed before treating source numeric quality as fully proven.

**Readiness classification:**

- **Schema and K-Prototypes interface:** PASS from current source and synthetic tests.
- **Feature lineage and transformation documentation:** PARTIAL PASS; the six numeric and five categorical features have documented sources and transforms, with the table below distinguishing authoritative references from code contracts.
- **Current real Discovery data quality:** NOT VERIFIED by this audit because row access was prohibited.
- **Source-level invalid numeric-token distinction:** BLOCKED / follow-up required due coercive parsing.
- **Execution:** NOT AUTHORIZED. P2-PILOT remains unauthorized.

## Scope and worktree preservation

Initial repository state was branch `master`, HEAD `ff3c0fa455ef82cc821d4e6da31024228e65464b`. Before this task, the worktree already contained tracked edits to `src/schememmatch/process_telemetry.py` and `tests/general_clustering/test_p2_bench_process_telemetry.py`, along with many pre-existing untracked P2 implementation, configuration, report, and workspace paths. Those changes were preserved. This task adds only this report.

Inspected implementation and contract files:

- `scripts/execute_aggregations.py` — raw-table-to-master orchestration entry point.
- `src/schememmatch/io_utils.py` — CSV readers and identifier dtype handling.
- `src/schememmatch/aggregation.py` — L5/L6/L8/L9/L11 aggregation and L2-derived features.
- `scripts/experiments/general_clustering/prepare_split.py` — split population and complete-case eligibility logic.
- `scripts/experiments/general_clustering/build_numerical_matrices.py` — Stage 1B CORE3/CORE6 numeric matrix builder.
- `scripts/experiments/general_clustering/audit_stage4b_categoricals.py` — Phase 1 categorical source mapping and normalization.
- `scripts/experiments/general_clustering/build_stage4b_p2_dv_representations.py` — P2-DV v2 mixed representation construction.
- `src/schememmatch/mixed_representation.py` — P2-REP schema and validators.
- `src/schememmatch/p2_bench.py` — P2 input loading and K-Prototypes component.
- `configs/general_clustering/stage4b_phase2/mixed_schema_v1.json` and `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json` — representation and pilot configuration contracts.
- `reports/general_clustering/stage1a_scope_split_reconciliation_v1.md`, `reports/general_clustering/stage1b_matrix_preparation_v1.md`, `reports/general_clustering/readiness/core6_feature_manifest.csv`, `reports/general_clustering/stage1b_scaler_parameters.csv`, `reports/integration/stage2_feature_dictionary.md`, `reports/integration/stage2_1_feature_lineage.md`, and `reports/general_clustering/stage4b_phase1/stage4b_categorical_feature_manifest_v1.csv` — existing metadata and lineage documentation.
- `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_dv_representation_manifest_v2.json` — manifest metadata only; no Parquet data artifact was opened.
- Synthetic tests: `tests/general_clustering/test_stage4b_phase2_representation_contract.py`, `tests/general_clustering/test_stage4b_p2_dv_parser.py`, and `tests/general_clustering/test_kprototypes_synthetic_component.py` (the last was inspected but not run because it fits K-Prototypes, even though its fixtures are fabricated).
- `tests/test_general_clustering_matrices.py` was inspected for coverage but not run; it reads existing project Parquet matrices and keys.

No raw ASUSE CSV, processed project Parquet row, sample-position artifact, Validation row, or Holdout row was read. Existing source code and metadata were inspected only.

## Current architecture and data flow

The repository does not have one single dataset-to-feature executable. The documented lineage is a sequence:

1. `scripts/execute_aggregations.py` builds the establishment master from L2 and auxiliary table aggregations.
2. `scripts/experiments/general_clustering/prepare_split.py` defines scope and eligibility and writes split metadata.
3. `scripts/experiments/general_clustering/build_numerical_matrices.py` builds Stage 1B CORE6 Discovery and Validation matrices and fits CORE6 robust scaling on Discovery only.
4. `scripts/experiments/general_clustering/audit_stage4b_categoricals.py` documents the Phase 1 selected categorical mappings.
5. `scripts/experiments/general_clustering/build_stage4b_p2_dv_representations.py` combines CORE6 numeric matrices with five selected categorical fields, using exact D/V key allowlists and a Discovery-frozen vocabulary.
6. `src/schememmatch/p2_bench.py::_load_discovery_inputs()` verifies the configured P2-DV manifest/checksums and schema before loading the Discovery mixed frame. `validate_mixed_input()`, `prepare_estimator_input()`, and `fit_kprototypes_component()` enforce the estimator boundary.

There is also an older `scripts/preprocessing_pipeline.py` / candidate-matrix path which generates one-hot/binary columns. That is not the active P2 K-Prototypes representation. The P2 contract correctly keeps its five categoricals as nominal strings. The parallel paths are a documentation/source-of-truth risk: future edits must continue to point P2 to P2-DV v2 and must not substitute the older encoded matrix.

## Verified P2-REP feature contract

The schema in `src/schememmatch/mixed_representation.py` and `configs/general_clustering/stage4b_phase2/mixed_schema_v1.json` defines exactly eleven ordered features: six numerical columns, then five categorical columns. The scaling suffix is part of the approved column name. `mixed_representation.py::validate_mixed_frame()` requires exact order, `float64`, finite numeric values, non-empty strings, and exact category membership; it does not coerce or impute. `validate_key_alignment()` requires unique nonempty string keys, matching row counts, exact key sets, and same order by default. Keys remain separate from the feature frame.

| Position | Feature | Meaning and source | Missing-value policy evidenced in code/docs | Transform and scaling | Categorical normalization | Leakage / bias considerations |
|---:|---|---|---|---|---|---|
| 1 | `receipts_component_sum_rs__scaled` | Total market receipts in Rs.; L6 `b5c4`, sum of component rows where item `b5c2 % 10 != 9` (subtotals excluded). | Source feature is missing when no L6 record; CORE6 complete-case eligibility excludes rows missing any CORE6 numeric feature. No zero imputation is specified. | `log1p`, then CORE6 Discovery-fit RobustScaler using median/IQR; frozen for Validation. | N/A. | Measures business scale/market activity. No target column is documented; size and sector composition can dominate distance and should be considered when interpreting clusters. |
| 2 | `employment_total_headcount__scaled` | Total workers; L9 `b8c9` at subtotal item 789, fallback to sum over worker items 781–785. | Missing when no L9 record / no usable total; CORE6 complete-case eligibility excludes missing numeric values. | `log1p`, then CORE6 Discovery-fit RobustScaler. | N/A. | Scale/labor-intensity signal; no direct target leakage identified. Could correlate with receipts and operating scale. |
| 3 | `tenure_under_current_owner_at_location__scaled` | Years under current owner at present location; derived from L2 `b2i215` as survey year 2025 minus start year for 1900–2025. It is not enterprise age. | Invalid/missing start years yield missing derived tenure; CORE6 eligibility requires complete CORE6 numeric data. | `sqrt_nonneg`, then CORE6 Discovery-fit RobustScaler. | N/A. | Historical duration feature, not a future outcome. Can reflect location/ownership history and should not be described as business age. |
| 4 | `opex_total_rs__scaled` | Total operating expenses in Rs.; L5 `b4c3`, sum over component items excluding subtotal 549. | Missing when no L5 record; complete-case CORE6 eligibility excludes missing numeric values. | `log1p`, then CORE6 Discovery-fit RobustScaler. | N/A. | Another scale/sector signal and conceptually related to receipts/GVA; no target leakage identified. |
| 5 | `gross_value_added_market_rs__scaled` | Market GVA in Rs.; L8 Block 7 item 769 (`b7pt1b7pt2c3`), survey definition output minus intermediate consumption. | Structurally undefined for non-market establishments; missing values make a record CORE6-ineligible. This is a population selection boundary, not an imputation. | `signed_log1p`, then CORE6 Discovery-fit RobustScaler; legitimate negative values are retained. | N/A. | Explicitly market-specific. The CORE6 population excludes records without this and any other required numeric values, so findings do not automatically generalize to non-market establishments. |
| 6 | `fixed_assets_owned_market_value_rs__scaled` | Owned fixed-asset market value in Rs.; L11 `b10c3`, prefer item 1019, fallback to sum of component items 1002–1008, 1011, 1012 (land excluded per the documented 1019 scope). | Missing when neither item 1019 nor qualifying component values exist; CORE6 complete-case eligibility excludes missing numeric values. | `log1p`, then CORE6 Discovery-fit RobustScaler. | N/A. | Capital/size signal, potentially related to receipts and sector. No direct target leakage identified. |
| 7 | `ownership_form` | Gender-neutral ownership form from L2 `b2i204`; codes 1/2/3 collapse to `PROPRIETARY`, with distinct approved labels for remaining forms. | Blank/missing or invalid code is not imputed. P2-DV rejects missing or invalid selected values before producing a mixed row. | No numeric transform or scaler. | Raw code is stripped and mapped to the approved nominal string label; no ordinal coding or pooling by K-Prototypes. | The 1/2/3 collapse is documented to avoid proprietor gender/social-group distinctions. Ownership form can still be related to access or organizational status; it is not a target field. |
| 8 | `nic_section` | NIC-2008 industry section from L2 `b2i202a` division code via `src/schememmatch/nic_sections.py`. | Blank or invalid code is rejected by the P2-DV selected-row mapping; no missing category is fabricated. | No numeric transform or scaler. | Division code maps to a nominal A–U section label. The Discovery-observed category vocabulary is frozen; unseen Validation categories are rejected. | Industry is a meaningful stratifier and can dominate structure; no target leakage identified. It intentionally aggregates NIC divisions to avoid duplicative activity encodings. |
| 9 | `b2i227` | Registration under any act/authority; L2 item `b2i227`, code 1 Yes / 2 No. | Missing/invalid selected code fails closed in P2-DV; no imputation. | No numeric transform or scaler. | Codes are normalized to documented string labels; values remain nominal strings. | May proxy formality, scale, or access to institutions; no direct target leakage identified. |
| 10 | `b2i222` | Computer use during the last 365 days; L2 item `b2i222`, Yes/No code. | Missing/invalid selected code fails closed; no imputation. | No numeric transform or scaler. | Normalized to string labels; no ordinal conversion. | Digital-access proxy; may correlate with internet use and scale. |
| 11 | `b2i223` | Internet use during the last 365 days; L2 item `b2i223`, Yes/No code. | Missing/invalid selected code fails closed; no imputation. | No numeric transform or scaler. | Normalized to string labels; no ordinal conversion. | Digital-access proxy; may correlate with computer use and scale. |

Numeric source descriptions above are supported by the Stage 2 dictionary/lineage and CORE6 feature manifest. Categorical source mappings are supported by the Phase 1 manifest and `audit_stage4b_categoricals.py`. The current row-level distribution, actual missingness, category prevalence, and fairness impacts were not recomputed here.

## Data-quality and boundary audit

| Concern | Code/document evidence | Audit status |
|---|---|---|
| Missing numeric values | `prepare_split.py` derives `core6_eligible` from `.notna().all(axis=1)` over CORE6 numeric features; Stage 1B asserts selected D/V CORE6 values have no NaNs. This is complete-case exclusion, not imputation. | Implemented in documented preparation; current project rows not rechecked. |
| Missing categorical values | P2-DV `_map_selected_cells()` rejects `None`; representation validator requires nonempty strings. | Fail-closed behavior implemented. |
| Invalid numeric values / malformed source tokens | Several aggregators use `pd.to_numeric(..., errors="coerce")`; sum logic uses `sum(min_count=1)` or skips null values. A malformed token can therefore become indistinguishable from a true missing value and may be omitted from a partially valid component sum. Downstream matrix checks require finite values, but cannot detect a bad source component that was silently dropped earlier. | **Gap:** distinguish malformed tokens from declared missing values before summation, or provide audited evidence that raw numeric fields are validated upstream. No source values were inspected. |
| Infinite/non-finite numeric output | Stage 1B final checks assert all scaled matrix values finite; P2-DV `_load_split_matrix()` checks each selected numeric column with `np.isfinite`; P2-REP repeats this at the mixed-frame boundary. | Code coverage present; not independently rerun on real matrices. |
| Negative values | Matrix builder rejects negative inputs for `log1p` and `sqrt_nonneg` features; signed GVA intentionally accepts negatives. | Implemented at Stage 1B builder; current rows not rechecked. |
| Duplicate establishments / keys | Aggregators check output composite-key uniqueness; split prep checks manifest keys; Stage1B validates matrix key uniqueness; P2-DV rejects duplicate matrix keys and verifies order/set alignment. | Composite-key duplication guarded. No separate identity resolution for establishments sharing a real-world owner was found or assessed. |
| Inconsistent categorical labels / unexpected codes | Phase 1 `normalize()` strips raw text, rejects values outside `VALID_RAW`, maps to documented labels. P2-DV rejects invalid values and unseen Validation categories; exact mapping provenance is checked in the worker. | Implemented for selected source fields; not re-executed on data. |
| Empty categories | P2-DV missing selected cells fail; representation validator rejects blank/whitespace values. | Implemented. |
| Constant or near-constant features | The Stage 1B scaler has a zero-IQR fallback to scale 1 and its report says it did not trigger for CORE6 based on the prior build. There is no current P2-REP/K-Prototypes gate for a constant or near-constant individual feature/category. | Partially handled; stale/aggregate report evidence only. No current distribution check performed. |
| Identifier/weight/sensitive leakage | P2 schema excludes composite IDs, admin fields, `mlt`, `b2i209`, `b2i210`, and sensitive/contextual attributes. P2-DV builds an eleven-column feature-only frame and separate key sidecars. | Contract implemented. Keys are used for alignment, not estimator input. |
| Feature redundancy | Explicit NIC division/description/activity duplicates are avoided by using section. However receipts, opex, GVA, employment, and assets encode related scale/economic structure; computer and internet use can be correlated. No current P2 feature redundancy/correlation audit was performed. | Not fully assessed; conceptual redundancy risk remains. |
| Discovery / Validation / Holdout boundary | Stage1B builder selects D/V values and reports Holdout sealed; P2-DV parses categorical cells only after D/V allowlist membership; worker config and `validate_fit_scope()` require Discovery. P2-DV manifest says no Holdout fields parsed. | Code boundary verified statically. No Holdout data was accessed. |
| Output row alignment | P2-DV reorders categorical rows to numerical matrix key order; `validate_key_alignment()` checks unique exact keys, row counts, and order. Worker passes only feature columns to estimator. | Implemented and covered synthetically. |

### Source-level numeric parsing risk

`src/schememmatch/io_utils.py` leaves non-key fields for pandas to infer and preserves empty CSV fields as NA. In `src/schememmatch/aggregation.py`, numeric fields are explicitly converted with `errors="coerce"`. This does not prove malformed values occur, but it means the code path can treat malformed nonempty tokens like missing data. For aggregations over multiple components, a bad component may be omitted while another component contributes to the sum. Recommended minimum action before relying on source numeric integrity: add strict parse diagnostics that separately count/reject nonempty invalid tokens before component aggregation, then rerun the authorized data-quality stage with an appropriate approval. Do not reinterpret such values as zero.

## K-Prototypes input contract and compatibility

- `mixed_representation.py` is the contract source for exact order, dtype, finiteness, nominal category strings, allowed vocabulary, and key separation.
- `p2_bench.py::validate_mixed_input()` compares the input columns and categorical indices against the contract and delegates to `validate_mixed_frame()`.
- `prepare_estimator_input()` selects exactly `FEATURE_ORDER`, preventing keys or extra columns from reaching the estimator.
- `fit_kprototypes_component()` creates numeric/categorical views without recoding the categories and calls the estimator with `categorical=[6, 7, 8, 9, 10]`.
- `execute_worker()` enforces Discovery fit scope, loads only configured Discovery P2-DV v2 input after checksum/schema checks, and uses a separate sample-position vector. These execution functions were inspected, never invoked.
- Numeric transformations/scaling are upstream artifacts: log/sqrt/signed-log then robust median/IQR scaling fit on CORE6 Discovery. P2-DV does not rescale; it checks that numeric values are unchanged from the approved Stage1B columns.
- P2 gamma formula/configuration is present, but this audit did not calculate gamma or verify its numerical value.

The representation and parser test files use fabricated DataFrames/bytes. The K-Prototypes synthetic component test also uses fabricated rows, but it calls a real installed estimator, so it was inspected only and not executed under this task's no-fit instruction.

## Test evidence

Executed one serial, thread-constrained command against only synthetic schema and byte-parser suites:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp ".tmp\m2a_schema_basetemp" tests/general_clustering/test_stage4b_phase2_representation_contract.py tests/general_clustering/test_stage4b_p2_dv_parser.py
```

Result: **120 passed, 0 failed, 0 skipped; exit code 0**.

Not run: `tests/general_clustering/test_kprototypes_synthetic_component.py` because it fits K-Prototypes (despite synthetic inputs); `tests/test_general_clustering_matrices.py` because it opens actual project matrices and keys; no P2 runner or worker tests were run. No retry was needed.

## Component readiness classification

| Component | Classification | Basis / gap |
|---|---|---|
| Raw ingestion and aggregation | Implemented but insufficiently verified for invalid numeric tokens | Existing entry points and aggregators are present; coercive parsing can mask malformed cells. No raw values read. |
| Composite key preservation/uniqueness | Implemented and tested in code paths | String-key handling and duplicate assertions exist through ingestion, Stage1A/1B, P2-DV, and synthetic contract tests. |
| Scope and complete-case eligibility | Implemented; current data not independently verified | Stage1A derives CORE6 complete cases and separates general, specialist, and out-of-scope pools. |
| Six numeric feature construction | Implemented and documented | Aggregators, CORE6 manifest, transform/scaler builder, and finite checks are present. Current matrix rows not inspected. |
| Five categorical mappings | Implemented and tested with synthetic parser/contract evidence | Phase1 mappings, strict normalization, D/V key gating, Discovery vocabulary freeze, missing/unknown rejection. Current category values not re-audited. |
| Mixed representation assembly | Implemented and synthetic-tested | Exact eleven-column schema, numerical equality, sidecar alignment, no extra columns. Existing manifest claims validation; not independently rerun over data. |
| K-Prototypes input validation | Implemented and synthetic-tested | Exact order/dtypes/categories/indices and estimator-only feature frame. Real fit prohibited. |
| Current Discovery data quality | Blocked from independent verification in this task | Requires authorized data-level checks; row-level access was expressly excluded. |
| Redundancy, prevalence, fairness impact | Not implemented as a current P2 input gate / not verified | Requires current aggregate analysis; no new values were computed. |

## Risks and minimum next work

1. **Resolve the numeric parse/coercion gap:** validate every nonempty source numeric token before aggregating and fail or separately report invalid values. Keep true missing values missing. This is the most concrete code-level data-integrity risk found.
2. **Run a separately authorized read-only Discovery quality check** against the published representation: exact feature order/dtypes, finite numeric values, no empty/unknown categories, uniqueness and row/key alignment, constant/near-constant feature diagnostics, and selected-feature redundancy summaries. This audit did not perform it.
3. **Confirm population interpretation:** CORE6 requires market GVA and complete numeric records, so results apply to the specified eligible general CORE6 population, not all ASUSE establishments or all beneficiaries.
4. **Keep the P2 path authoritative:** explicitly distinguish the older one-hot preprocessing matrix from the P2 nominal-string mixed schema in any operational runbook.
5. **Retain independent artifact/provenance checks:** this audit inspected, but did not rehash or reload, the P2-DV artifacts; current execution requires manifest/checksum verification before fit.

## Final conclusion

The code has a well-defined schema boundary that is compatible with mixed-data K-Prototypes fitting, and its schema/parser behavior passed 120 synthetic tests. That does not establish that the current Discovery rows are safe and correct model inputs. Current data-level quality remains NOT VERIFIED here, and the coercive numeric parsing path requires attention before full lineage confidence. The minimum recommended next step is targeted numeric-token validation and a separately authorized, read-only Discovery input audit. This report does not authorize any data access or model execution.

**Boundary confirmation:** No Discovery, Validation, or Holdout row-level values were accessed. The real sample-position artifact was not read or generated. Gamma was not calculated. K-Prototypes was not fitted or predicted. No worker was launched, no pilot output was generated, no dependencies were changed, and no files were staged or committed.
