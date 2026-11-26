# K-Prototypes Data Pipeline Readiness — Sprint 1

## Executive summary

The repository has a coherent source path from Stage 2 aggregation through Stage 1B CORE6 and the P2-DV v2 mixed representation into an existing K-Prototypes component. The two purported M2-F v4 call/signature inconsistencies are not present in the current worktree. I fixed one narrower L6 evidence gap: a filtered reader child can no longer be certified from an arbitrary frame using the generic derived-frame binder; L6 filtering now records and verifies the ordered rows selected from each reader-issued batch.

The source-level K-Prototypes input contract and synthetic fitting path are ready for review. **A real project-data fit is not authorized or performed in this sprint.** The pipeline is not fully ready for a defensible first fit because historical strict numeric-token validation lineage remains unestablished, authoritative Discovery membership evidence remains partial, the Stage 1B builder has a separate full-master-loading discrepancy, and the latest preflight is blocked/stale. These are distinct issues and require scoped follow-up; the M2-F correction does not close them.

No project data, protected split data, production cache, or P2 artifact was opened in this sprint. The row counts and data-quality observations below are cited from existing reports; they were not recomputed here.

## Repository state and scope

- Branch: `master`
- HEAD before and after: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- Pre-existing tracked modifications: `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Pre-existing untracked implementation, tests, reports, configuration, backend files, and outputs were preserved. The target report did not exist before this task.
- This sprint modified only `src/schememmatch/io_utils.py`, `src/schememmatch/aggregation.py`, `tests/test_aggregation_provenance_cache.py`, and this report. The first two source files were already modified before the sprint; their prior changes were preserved.

No dependencies or frozen P2 settings changed. No staging or commit occurred.

## Current data-to-feature architecture

| Stage | Current implementation and evidence | Readiness / limits |
|---|---|---|
| Raw ingestion | `src/schememmatch/io_utils.py`: `read_csv_safe()`, `iter_csv_chunks()`, `default_dtype_map()`; composite keys remain strings. Strict numeric token preservation and validation are used by supervised aggregation paths. | Source implementation and synthetic tests verified. No raw ASUSE files were read in this sprint. Historical production parser/run identity remains unverified. |
| Aggregation | `scripts/execute_aggregations.py`: Phase A L2 base/derived, B L3 base, C L6 orphan preservation, D nine aggregators (L5–L12 and L15), E master joins, F run summary. `src/schememmatch/aggregation.py` contains the table aggregators and L2-derived fields. | Synthetic Phase A–F integration passes. Existing Stage 2 reports record a 712,651-row master and 32,806 L6 orphan rows; those values were not independently recomputed here. Production cache contents were not inspected. |
| Master construction | Phase E performs left joins on the four-part key (`fsu`, `segno`, `sss`, `estno`) and asserts row-count and key uniqueness in its merge path. Stage 2 reports record 712,651 rows and 200 columns for the promoted master. | Code and historical report evidence exist. The exact existing master-to-CORE6 producing execution is not re-attested in this sprint. The Stage 1B builder has a separate split-boundary discrepancy described below. |
| Numerical feature engineering | `scripts/experiments/general_clustering/build_numerical_matrices.py`; CORE6 comprises six features, transforms, then Discovery-fit median/IQR RobustScaler parameters applied to the matrices. | Existing Stage 1B report records 463,255 CORE6 Discovery rows and six numerical features. We inspected source/docs only, not matrices. No scaling or matrix rebuild occurred. |
| Categorical preparation | `scripts/experiments/general_clustering/audit_stage4b_categoricals.py` and `build_stage4b_p2_dv_representations.py`; five selected L2 fields are normalized to nominal strings, and the category vocabulary is Discovery-frozen. | Source contract is explicit. Prior P2-DV audits report the Discovery mixed artifact’s categorical values satisfy its vocabulary contract. Not rechecked against artifact contents here. |
| Final mixed input | `src/schememmatch/mixed_representation.py`; prior M2-C/P2-DV audits report the Discovery v2 representation as 463,255 × 11, six `float64` numeric columns plus five string categorical columns, with no reported numeric missing/non-finite or categorical violations. Keys are a separate sidecar. | This is prior report evidence, not a fresh artifact verification. M2-D did verify exact CORE6-to-P2-DV numeric/key sequence alignment, while M2-E could not establish authoritative Stage 1A Discovery membership. |
| K-Prototypes input | `src/schememmatch/p2_bench.py`: `_load_discovery_inputs()`, `validate_mixed_input()`, `prepare_estimator_input()`, `fit_kprototypes_component()`. | Exact input contract and synthetic estimator tests pass. No Discovery rows were loaded and no project gamma or fit was performed. |

The older `scripts/preprocessing_pipeline.py` / candidate one-hot path exists for other clustering work. It is not the active P2 K-Prototypes path. The active mixed path preserves the five nominal categories as strings; it does not ordinal- or one-hot-encode them for K-Prototypes.

## M2-F v4 source/test consistency and correction

The current worktree did **not** have the previously alleged missing scope arguments or `_stream_filtered()` keyword mismatch. Phase D aggregators already called `strict_numeric_frame_column()` with their stage scope, and `_stream_filtered()` already accepted `validation_scope_id`. The full synthetic integration exercises the actual driver and all nine Phase D aggregators.

The real remaining issue was narrower: `_bind_derived_frame(selection_applied=True)` previously accepted an arbitrary child frame based on a row-count bound alone. That was insufficient to substantiate the stronger “cannot mint filtered evidence from an arbitrary subset” claim.

The correction:

- `io_utils.py` stores a non-value row fingerprint and schema for each reader-issued batch. `_select_reader_key_matches()` only filters the exact registered reader frame using its composite key columns, records each batch once and in source order, and accumulates an ordered child fingerprint.
- `_bind_reader_key_filtered_frame()` requires normal parent reader exhaustion, one selection per parent batch in order, the same schema, row count, and matching ordered child fingerprint before issuing the `filtered_l2_key_match` child evidence.
- `_bind_derived_frame(selection_applied=True)` now fails closed. Its full-reader transformation path remains available and unchanged in meaning.
- `aggregation.py::_stream_filtered()` uses the reader-bound path when a strict validation trace is active and preserves its non-provenance utility path otherwise. `aggregate_l6()` still performs the same L2 composite-key match and validates `b5c2` and `b5c4` on the filtered child.
- Added `test_l6_arbitrary_subset_cannot_be_bound_as_reader_filtered_child`; extended the existing L6 synthetic test to force multiple reader batches.

The mechanism prevents ordinary API misuse, frame substitution, mutation, duplicate batch selection, and incomplete-reader acceptance. It is not cryptographic protection against malicious code inside the same Python process. It does not independently authenticate that an arbitrary `accepted_keys` set came from the L2 artifact; the production driver supplies that set from the staged L2 base. Source/input hashes remain best-effort disk observations, not proof of exact consumed bytes.

## Feature inventory

The active P2 schema is declared in `src/schememmatch/mixed_representation.py`; source mappings are in `build_stage4b_p2_dv_representations.py` (`SOURCE_FIELDS`). The order is six numerical columns followed by five categorical columns; categorical positions are `[6, 7, 8, 9, 10]`.

| Position | Feature | Source / meaning | Transform and scaling |
|---:|---|---|---|
| 1 | `receipts_component_sum_rs__scaled` | L6 receipt component values aggregated by `aggregate_l6()` | `log1p`, then CORE6 Discovery-fit RobustScaler |
| 2 | `employment_total_headcount__scaled` | L9 employment total, preferring the documented total item and falling back to component totals | `log1p`, then CORE6 Discovery-fit RobustScaler |
| 3 | `tenure_under_current_owner_at_location__scaled` | L2 `b2i215`; year under current owner at current location, transformed to survey year minus valid start year | `sqrt_nonneg`, then CORE6 Discovery-fit RobustScaler |
| 4 | `opex_total_rs__scaled` | L5 operating-expense component aggregation | `log1p`, then CORE6 Discovery-fit RobustScaler |
| 5 | `gross_value_added_market_rs__scaled` | L8 market GVA feature | `signed_log1p`, then CORE6 Discovery-fit RobustScaler; negative values are allowed by this transform |
| 6 | `fixed_assets_owned_market_value_rs__scaled` | L11 owned fixed-asset market value, with the source implementation’s preferred total/fallback logic | `log1p`, then CORE6 Discovery-fit RobustScaler |
| 7 | `ownership_form` | L2 `b2i204`, mapped to gender-neutral ownership labels | Nominal string mapping; no numeric scaling |
| 8 | `nic_section` | L2 `b2i202a`, mapped from NIC division to nominal NIC section | Nominal string mapping; Discovery vocabulary frozen |
| 9 | `b2i227` | Registration under an act/authority, Yes/No item | Nominal string code/label; no ordinal encoding |
| 10 | `b2i222` | Computer use during the prior 365 days, Yes/No item | Nominal string code/label; no ordinal encoding |
| 11 | `b2i223` | Internet use during the prior 365 days, Yes/No item | Nominal string code/label; no ordinal encoding |

The source/schema validators require exact order, numeric `float64` and finite values, non-empty categorical strings in the supplied vocabulary, and no extra model columns. They do not impute. The complete-case CORE6 population is narrower than all ASUSE establishments: the GVA feature is market-defined, and missing required numeric features prevent CORE6 inclusion. Cluster interpretation must retain that population limitation.

## K-Prototypes implementation audit

- **Numerical/categorical split:** `fit_kprototypes_component()` builds `xnum` from the six numerical columns and `xcat` as object values from the five categoricals. The estimator receives the validated mixed frame and `categorical=[6, 7, 8, 9, 10]`.
- **Ordering/keys:** `prepare_estimator_input()` requires exactly the eleven `FEATURE_ORDER` columns. Keys remain separate and cannot enter estimator input.
- **Missing values:** `validate_mixed_frame()` rejects non-finite numeric values and missing/blank/unknown categorical values. No estimator-side imputer or category encoder is used.
- **Scaling:** performed upstream in Stage 1B; P2-DV records and validates the numerical schema rather than rescaling. Stage 1B reports say RobustScaler median/IQR was fit on CORE6 Discovery only.
- **Gamma:** `calculate_gamma_reference()` requires a finite `float64` Discovery numeric matrix with six columns and uses `0.5 * mean(std(feature), ddof=0)`. The config multiplies this reference by 0.5, 1.0 or 2.0. This sprint did not calculate project gamma.
- **Reproducibility:** the config fixes the ordered 20,000-row in-memory sample protocol and six seed/multiplier combinations. The component fixes `k=4`, Cao, `n_init=1`, `n_jobs=1`, `max_iter=50`, and per-run `random_state`.
- **Fit/result interface:** `fit_kprototypes_component()` calls `kmodes.KPrototypes.fit()`, validates label alignment, prototypes, costs, gamma and iteration metadata, and returns assignments/prototypes/metadata. Existing synthetic component tests use fabricated inputs and an injected or installed estimator.
- **Persistence/loading:** `execute_worker()` writes `model.joblib`, assignment Parquet, prototypes and worker JSON; the parent hashes/validates artifacts before publication. Static search found `joblib.dump()` but no `joblib.load()` or dedicated inference/prediction loader. Loading and a Member 2 inference handover remain future work; they do not block producing a first fit artifact, but they do block claiming a complete deployment/prediction interface.
- **Actual training:** no project-data fit, project gamma, actual cluster labels, or actual cluster profiles were produced in this sprint.

## Remaining blockers and minimum next actions

1. **Historical strict-validation lineage — open.** M2-F reports do not establish which parser/validator revision generated or revalidated the cached production aggregates. Synthetic tests prove current code behavior only. Do not claim historical production data passed M2-B validation.
2. **Authoritative Discovery membership — partial/not verified.** Prior M2-D/M2-E investigations established CORE6-to-P2-DV alignment but did not compare against an authorized Discovery-only authoritative membership attestation. Do not infer membership from row count or the P2 manifest alone.
3. **Stage 1B full-master-loading discrepancy — separate, unresolved.** Static inspection finds `build_numerical_matrices.py` reads the combined split assignment table and loads `MASTER` feature columns with `pq.read_table(MASTER, columns=NEED)` before restricting to Discovery/Validation keys (`lines 170–197`). This needs a separately approved boundary-safe fix/review before rebuilding matrices. No split or master artifact was opened here.
4. **Fresh preflight — not performed.** The existing preflight report dated 2026-11-22 says `PREFLIGHT BLOCKED`: at that time the execution source allowlist omitted the manifest-audit module and the immediate output parent was absent. Current `SOURCE_IDENTITY_FILES` includes `p2_manifest_audit.py`, but destination availability, current environment, memory/commit telemetry, current artifact hashes, receipt, and current approval were not rechecked. A fresh preflight is explicitly outside this sprint.
5. **Receipt/approval evidence — not verified in this sprint.** The runner verifies the expected receipt digest and local operator confirmation, but SHA-256 does not authenticate who approved the anchor. The local confirmation is explicitly an unauthenticated local attestation. No receipt was read and no trust claim is made here.
6. **Model loading/prediction — not implemented.** Add a validated loader/prediction interface only when needed for Member 2; do not treat serialized output existence as a complete handover.

### Minimal next actions, in order

1. Review this synthetic-only L6 correction and accept it independently.
2. Separately resolve the Stage 1B split-boundary source discrepancy without opening other split records under an unauthorized path.
3. Obtain the scoped evidence/authorization needed to close or explicitly accept the M2-F historical lineage and Discovery membership gaps; do not rebuild outputs automatically.
4. Perform a separately authorized fresh read-only preflight of the exact Discovery input, runtime/resources, output destination, and required receipt/approval evidence.
5. Only after those decisions, issue a separate execution authorization. This sprint did not authorize model fitting.
6. After a successful experiment, add an approved model loading/prediction and cluster profile handover for Member 2.

## Tests and verification

The final command used the existing Python 3.11.9 virtual environment, disabled pytest’s cache provider, and ran synthetic or temporary-fixture suites only:

```powershell
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -rs -p no:cacheprovider tests/test_aggregation_provenance_cache.py tests/test_strict_numeric_tokens.py tests/test_aggregation_provenance_integration.py tests/general_clustering/test_p2_execution_source_identity.py tests/general_clustering/test_stage4b_phase2_representation_contract.py tests/general_clustering/test_stage4b_p2_dv_parser.py tests/general_clustering/test_kprototypes_synthetic_component.py
```

- Exit code: **0**
- Result: **256 passed, 1 skipped**
- Skipped: `test_source_identity_rejects_symlink_when_platform_allows`; the environment cannot create a symlink.
- Warnings: **2 existing pandas `FutureWarning`s** in synthetic L11 aggregation about future `.fillna()` downcasting behavior.
- `py_compile` passed for `io_utils.py`, `aggregation.py`, and the changed provenance-cache test.
- Focused L6 tests passed: **2 passed** (`test_l6_filtered_scope_is_not_attested_as_full_raw_input`, `test_l6_arbitrary_subset_cannot_be_bound_as_reader_filtered_child`).
- `git diff --check` exit code: **0**; only existing LF-to-CRLF advisory messages were emitted. Report whitespace check: **0 trailing-whitespace lines**.

These tests include K-Prototypes fits on fabricated synthetic frames only. They are not project-data validation and are not evidence that a project model has been trained.

## Final boundary and status

The M2-F source/test call mismatch claims were contradicted by the current worktree; the L6 arbitrary-child binding gap was corrected and synthetic-tested. The data-to-feature architecture is mapped at source/report level. The current Discovery artifact was not re-read, and historical lineage/membership gaps remain open.

No Discovery, Validation, or Holdout rows were accessed. No sample-position artifact was read/generated/reused. No production aggregation, preprocessing, gamma calculation, K-Prototypes project fit/prediction, worker, coordinator, benchmark, pilot, or fresh preflight occurred. No dependency or frozen configuration changed. Existing worktree changes were preserved; nothing was staged or committed.
