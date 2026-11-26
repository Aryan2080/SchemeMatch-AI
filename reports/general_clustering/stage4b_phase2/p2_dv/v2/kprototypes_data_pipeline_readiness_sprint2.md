# K-Prototypes Data Pipeline Readiness — Sprint 2

## A. Executive summary

Sprint 2 reviewed and narrowed the Stage 1B full-master-loading problem. The prior builder converted all master keys and six CORE6 feature columns into one pandas frame, then selected Discovery/Validation keys. It now selects ordered split keys first and streams the projected master columns in bounded Parquet batches, retaining requested Discovery and Validation records in separate frames. Duplicate requested/source matches and missing keys fail closed. Synthetic fixtures use conspicuous non-target sentinels and verify split selection, ordering, missing/duplicate handling, schema, and Discovery-only scaler fitting.

This is a material reduction in full-table feature materialization, not proof of physical row-level isolation: the single master Parquet is not split-partitioned, and a bounded Arrow batch can transiently contain feature cells for unrequested rows. The combined Stage 1A split manifest is also still the builder's membership source. Neither the manifest nor master was opened in this sprint. The builder must not be run under this task's authorization.

The six numerical and five nominal categorical feature contracts agree with the current P2-DV/K-Prototypes schema. No category remapping or feature-definition change was needed. The source/test mismatch claimed for M2-F v4 was not found in the current tree; the previous Sprint 1 L6 evidence correction remains covered by synthetic tests.

**Readiness conclusion:** the pipeline is closer to a safe real-fit path, but a defensible project-data fit remains blocked by authoritative Discovery membership evidence, unproven historical strict numeric-validation lineage, the remaining Stage 1B data-access boundary, and a fresh separately authorized preflight. No real-data preprocessing, gamma calculation, or model fit occurred.

## Repository state and scope

- Initial branch: `master`
- Initial HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b` (the expected Sprint 1 HEAD)
- Initial tracked modifications: `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Initial untracked work included `.agents/`, `backend/`, frozen P2 configuration, existing P2-BENCH/P2-DV reports and artifacts, experiment scripts, provenance/P2 source modules, and synthetic tests. These were preserved.
- Sprint 2 changed `scripts/experiments/general_clustering/build_numerical_matrices.py` and added `src/schememmatch/numerical_matrix_utils.py`, `tests/test_numerical_matrix_discovery_boundary.py`, and this report. Existing changes in other files were preserved.
- No dependency, frozen configuration, or experiment setting was changed. Nothing was staged or committed.

## B. Stage 1B split-boundary correction

### Original behavior and current correction

The old path read `pq.read_table(MASTER, columns=NEED).to_pandas()` at `build_numerical_matrices.py` (formerly line 197), creating a full 712,651-row feature frame before selecting keys. Discovery and Validation `.loc` selection happened later.

The current path:

1. Reads/normalizes the split-key metadata and constructs Discovery and Validation keys in their source order (`build_numerical_matrices.py:116-157`).
2. Calls `read_partitioned_keyed_parquet()` once for only the four key columns and six CORE6 source features, with a 65,536-row batch bound (`build_numerical_matrices.py:160-177`).
3. Keeps the returned Discovery and Validation frames separate; CORE3 and CORE6 slices are selected from the matching frame (`build_numerical_matrices.py:183-189, 277-283`).
4. Refuses duplicate requested keys, duplicate matching master keys, missing requested keys, null key parts, and invalid column contracts (`numerical_matrix_utils.py:17-55, 58-146`).
5. Preserves each split's manifest key order when constructing the separate frames. It uses the existing four key components and padding widths.

The previous whole-master feature DataFrame is gone. Only the approved key and CORE6 columns are projected, and only requested split rows are retained in each output frame. However, `ParquetFile.iter_batches()` reads bounded row batches before key filtering; feature values for non-requested rows in that batch may be transiently resident. The Parquet file is not known to be partitioned by split, and this audit did not inspect its row-group layout. Therefore this correction does **not** prove that no Validation/Holdout feature bytes are touched by the underlying Parquet reader. The code comments now state that limitation and no longer claim that Holdout feature values were never loaded.

The builder still reads the combined Stage 1A split manifest and counts/tests Holdout assignment keys. It also continues to generate its established separate Discovery and Validation matrices. The combined assignment artifact was not opened or executed here. Under the current boundary, no production run of this builder is permitted. A Discovery-only authoritative key receipt/source and a separately approved method for reading only Discovery feature rows are still needed to eliminate this boundary limitation fully.

### Synthetic evidence

`tests/test_numerical_matrix_discovery_boundary.py` uses temporary Parquet and in-memory assignment fixtures only. It checks Discovery and Validation key selection in deterministic input order, confirms non-target sentinel feature values do not appear in the Discovery frame, rejects duplicate assignment/source keys, rejects a missing requested key, checks the exact projected key/feature column order, and checks that the production scaler class is fitted only on the synthetic Discovery vector. No real split or master file is referenced.

## C. Numerical feature verification

`build_numerical_matrices.py:54-64` defines the CORE3 and added CORE6 order. `mixed_representation.py:30-56` defines the corresponding six final scaled names and transforms. The implementation and existing Stage 1B report agree:

| Final feature, in order | Source and aggregation dependency | Pre-transform | Missing/negative handling and scaling |
|---|---|---|---|
| `receipts_component_sum_rs__scaled` | L6 `b5c4` component receipts, excluding subtotal item codes; `aggregate_l6()` (`aggregation.py:241-275`) | `log1p` | No imputation; CORE6 eligibility and matrix checks require present values. Non-negative input required. RobustScaler median/IQR fit on CORE6 Discovery. |
| `employment_total_headcount__scaled` | L9 total prefers item 789 `b8c9`, falling back to component items 781–785 (`aggregation.py:460-500`) | `log1p` | No imputation; non-negative input required; same Discovery-only scaler policy. |
| `tenure_under_current_owner_at_location__scaled` | L2 `b2i215`, via `derive_l2_features()` (`aggregation.py:952-986`); valid start year must be 1900–2025, tenure is `2025 - year` | `sqrt_nonneg` | Missing/invalid years remain missing and are flagged; no imputation. Non-negative input required; Discovery-only scaler. |
| `opex_total_rs__scaled` | L5 `b4c3` component expenses, excluding subtotal item 549 (`aggregation.py:181-211`) | `log1p` | No imputation; non-negative input required; Discovery-only scaler. |
| `gross_value_added_market_rs__scaled` | L8 market GVA item 769 (`aggregation.py:362-380`) | `signed_log1p = sign(x) * log1p(abs(x))` | Negative GVA is intentionally retained. No imputation; Discovery-only scaler. |
| `fixed_assets_owned_market_value_rs__scaled` | L11 owned market value, preferring item 1019 and falling back to component sum (`aggregation.py:640-751`) | `log1p` | Missing values are not replaced with zero; a missing preferred total can use the documented component fallback, and absent totals remain missing. Non-negative input required; Discovery-only scaler. |

The Stage 1B builder checks complete-case values before scaling and checks all persisted scaled matrices for finite values (`build_numerical_matrices.py:185-195, 277-280, 444-450`). It fits CORE3 and CORE6 scalers separately, each on its Discovery cohort (`:203-209, :284-295`), and applies those parameters to Validation. The CORE6 order and `__scaled` naming are preserved. The scaler and transform implementations were moved unchanged in formula to the code-only utility module; the scaler now also rejects empty or non-finite fit vectors explicitly (`numerical_matrix_utils.py:169-210`).

Existing Stage 1B documentation declares 463,255 CORE6 Discovery rows and 99,255 Validation rows, with 99,373 CORE6 Holdout keys counted only. These are existing report claims, not counts recomputed in Sprint 2. The current builder contains older full-split row-count assertions; this source was inspected but never run.

## D. Categorical feature verification

The active P2-DV source map and output order are explicit at `build_stage4b_p2_dv_representations.py:113-121`; `mixed_representation.py:38-48` requires the five categories after the six numerics at indices `[6, 7, 8, 9, 10]`.

| Feature | Source | Existing normalization/meaning |
|---|---|---|
| `ownership_form` | L2 `b2i204` | Codes 1/2/3 collapse to gender-neutral `PROPRIETARY`; 4–9 map to the existing partnership, SHG, society/trust/association, cooperative, and other labels (`audit_stage4b_categoricals.py:38-53`). |
| `nic_section` | L2 `b2i202a` | NIC-2008 division is mapped to nominal A–U section using the project's division-to-section crosswalk (`:55-60, 237-249`). |
| `b2i227` | L2 `b2i227` | Registration yes/no labels, codes 1/2. |
| `b2i222` | L2 `b2i222` | Computer use in prior 365 days, yes/no codes 1/2. |
| `b2i223` | L2 `b2i223` | Internet use in prior 365 days, yes/no codes 1/2. |

`build_stage4b_p2_dv_representations.py:_map_selected_cells()` uses the Phase 1 normalizer; missing and invalid selected values are rejected (`:552-566`). It derives the frozen vocabulary from approved levels actually observed in Discovery, then rejects Validation labels not in that vocabulary (`:825-843`). No silent pooling, ordinal encoding, or one-hot encoding occurs in the active P2-DV path. `validate_mixed_frame()` requires exact feature order, six finite float64 numerical columns, and categorical values that are strings in object/string dtype, non-empty, and members of the supplied vocabulary (`mixed_representation.py:219-263`).

No mapping inconsistency was found by source inspection. The older categorical audit also examines `b2i209`, but the active P2-DV schema intentionally excludes it and uses only the five listed fields. Categorical distribution audit output was not regenerated or reread from row data in this sprint.

## E. Discovery membership evidence

The authoritative source is documented as the combined Stage 1A assignment artifact `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet`. It contains all split assignments, including Validation and Holdout. It was **not opened** under this task's boundary.

Existing M2-D evidence independently compared the published CORE6 Discovery key sequence with the P2-DV v2 Discovery key sidecar and reported exact order/set equality and exact numerical-value alignment. M2-E found no safely inspectable Discovery-only authoritative membership attestation and could not connect that sequence directly to the Stage 1A assignments. Those reports establish CORE6-to-P2-DV alignment, not authoritative Stage1A membership.

Thus:

- **Verified by prior authorized audit:** the P2-DV Discovery key sidecar matches the CORE6 Discovery matrix key sequence; numerical values/order match.
- **Declared/documented:** CORE6 Discovery inherits Stage 1A Discovery membership by composite-key equality.
- **Not independently established:** exact key identity/order against the authoritative per-row Stage 1A assignment.

Minimum next action: provide an existing authenticated Discovery-only membership receipt that binds ordered keys/count/schema to the Stage 1A split run and CORE6 eligibility selection, or separately authorize a narrowly controlled process to produce/verify such a Discovery-only receipt without exposing Validation/Holdout rows or assignments. No such receipt was created in this sprint, and row counts were not treated as proof.

## F. Historical M2-F strict-validation lineage

Current worktree source includes `strict_numeric_series()` and the aggregation paths call strict frame validation when rebuilding applicable outputs. The current synthetic suites cover strict token behavior and synthetic Phase A–F provenance orchestration. This establishes current source and synthetic behavior only.

Existing M2-F v2/v4 reports state that the historical Stage 2 artifacts have no run-bound parser identity, strict-validation attestation, or cache-validation record that proves the production aggregates were generated/revalidated using M2-B. Existing run reports record later in-place L8/master patching without complete validation provenance. Current source or successful synthetic tests cannot establish the historical parser version, exact execution, or exact artifact chain. Production Parquet and raw source files were not read.

**Historical M2-F lineage remains NOT VERIFIED / OPEN.** No retroactive attestation, revalidation, or rebuild was performed.

## G. K-Prototypes readiness review

- `mixed_representation.py` and `p2_bench.py` share the same 11-column order: six numeric then five nominal categorical; indices are `[6, 7, 8, 9, 10]` (`mixed_representation.py:30-48`).
- Input validation rejects wrong order, non-float64/non-finite numerics, and empty/non-string/unmapped categories. Keys remain separate from estimator features (`mixed_representation.py:219-263`, `p2_bench.py:408-420`).
- Gamma reference expects the full Discovery six-column finite float64 numerical matrix and computes `0.5 * mean(std(column, ddof=0))` (`p2_bench.py:1058-1069`). No project gamma was calculated.
- `fit_kprototypes_component()` enforces the frozen six-run parameter matrix, uses random state from each approved estimator seed, passes the categorical indices, and accepts an already prepared frame (`p2_bench.py:1147-1225`). Existing synthetic component tests fit only fabricated data.
- The frozen config remains 463,255 Discovery population; 20,000 without replacement; `numpy_default_rng_choice_without_replacement_v1`; seed 20261120; PCG64; preserve NumPy order; k=4 Cao; n_init=1; n_jobs=1; max_iter=50; seeds 20261109/20261110 crossed with gamma multipliers 0.5/1/2. It was read-only inspected, not changed.
- Source inspection found `joblib.dump()` for model persistence but no `joblib.load()` or dedicated inference loader. A model-loading handoff is later work; it does not prevent a first authorized fit, but it prevents claiming a complete inference interface.

No project rows were loaded; no project gamma or K-Prototypes fit/prediction occurred.

## H. Remaining blockers

| Priority | Blocker | Why it matters / minimum action |
|---|---|---|
| Critical for a defensible first real fit | Authoritative Discovery membership is partial | Obtain or separately authorize a Discovery-only membership receipt that can be compared to the CORE6/P2-DV ordered keys. Do not infer it from 463,255 rows. |
| Critical for a defensible first real fit | Stage 1B has a residual access limitation | The entire split manifest remains the source; projected Parquet batches may transiently contain feature cells for rows outside the requested partitions. Before rebuilding, supply a safe Discovery-only key source and approved read path or authorize a narrowly scoped design change using verified file layout. Current source does avoid a full-master feature DataFrame and separates cohorts. |
| Critical for a defensible first real fit | Historical strict-token lineage is unverified | Existing production aggregates cannot be said to have passed M2-B validation. A separately authorized revalidation/rebuild decision or acceptable evidence is required. |
| Critical for a defensible first real fit | No fresh input/resource/output/receipt preflight this sprint | The prior preflight is stale and reported blocked. A fresh read-only preflight must verify current artifacts, runtime/resources, destination, and receipt/approval gates before any separately authorized execution. |
| Critical for actual fitting, separate from pipeline closure | No current execution was authorized here | Sprint 2 explicitly prohibits project gamma, model fit, workers, and preflight. Any fit must be a separate task after the blockers and gates are reviewed. |
| Required for later validation/generalization | Validation-set generalization review | Needs a separately scoped authorization; no Validation data was accessed here. |
| Optional handover hardening | Model loader/prediction API | Add only when Member 2 needs deployment/inference; no loader was found in source. |

M2-E membership, M2-F historical validation lineage, Stage 1B feature access, and any fresh P2-BENCH execution preflight are separate blockers. None is closed by these synthetic tests.

## I. Tests and verification

### Stage 1B and model-contract synthetic suite

Exact command:

```powershell
& '.venv_kprototypes/Scripts/python.exe' -B -m py_compile src/schememmatch/numerical_matrix_utils.py scripts/experiments/general_clustering/build_numerical_matrices.py tests/test_numerical_matrix_discovery_boundary.py
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'
& '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -rs -p no:cacheprovider tests/test_numerical_matrix_discovery_boundary.py tests/general_clustering/test_stage4b_phase2_representation_contract.py tests/general_clustering/test_stage4b_p2_dv_parser.py tests/general_clustering/test_kprototypes_synthetic_component.py tests/test_strict_numeric_tokens.py
```

Exit code **0**; **166 passed**; no skips. Compilation passed. This suite includes real K-Prototypes fits on synthetic in-memory fixtures only.

### M2-F regression/integration suite

Exact command:

```powershell
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'
& '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -rs -p no:cacheprovider tests/test_aggregation_provenance_cache.py tests/test_aggregation_provenance_integration.py tests/test_strict_numeric_tokens.py
```

Exit code **0**; **95 passed, 1 skipped**, with **2 pandas FutureWarnings** in the synthetic L11/Phase A–F integration path at `aggregation.py:751`. The skipped symlink test reports that symlink creation is unavailable in this environment. Test fixtures are temporary synthetic CSV/Parquet data; no production cache or dataset was referenced.

The two suites overlap in strict numeric-token tests; counts are reported separately and are not added. An initial run of the first suite had three assertion/fixture issues in the newly added tests; those were corrected, and the final run above passed. The Stage 1B script itself and project-data-backed matrix tests were not executed.

Final `git diff --check` and report trailing-whitespace checks are recorded after report creation. No production data, split manifest, MASTER, CORE6/P2-DV contents, Validation/Holdout data, sample positions, gamma, project estimator, benchmark, pilot, or fresh preflight was accessed or run.

## J. Smallest next action sequence

1. Review the Stage 1B correction and its bounded-batch limitation. Decide whether a Discovery-only membership input is required before further builder work.
2. Obtain a safe, authoritative Discovery-only membership receipt or authorize its generation/verification within a defined boundary.
3. Separately decide how to close M2-F historical strict-validation uncertainty; do not retroactively attest or automatically rebuild.
4. If a real matrix rebuild is required, separately authorize the exact Discovery-only data access and a file-layout-aware read method; do not run the current builder under this Sprint 2 authorization.
5. Conduct a fresh read-only preflight under separate scope. Only then consider a separate real-fit authorization.

Sprint 2 did not train a model and does not authorize any later operation.
