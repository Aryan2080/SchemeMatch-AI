# K-Prototypes Component — Synthetic Implementation and Validation

**Status:** Synthetic implementation validation only. This does not authorize P2-BENCH or P2-PILOT execution.

## Repository audit

The repository was on branch `master` at HEAD `ff3c0fa455ef82cc821d4e6da31024228e65464b` (`ff3c0fa Add bounded P2-BENCH process telemetry`). The initial worktree audit found pre-existing modifications to `src/schememmatch/process_telemetry.py` and `tests/general_clustering/test_p2_bench_process_telemetry.py`, plus numerous pre-existing untracked project files, including the P2-BENCH implementation, worker/runner scripts, configuration, reports, and runner tests. No staged paths were reported. Those unrelated changes were preserved.

The K-Prototypes path was not missing. `src/schememmatch/p2_bench.py::execute_worker()` already loaded validated Discovery inputs, used the frozen sample-position protocol, computed gamma, fitted `kmodes.KPrototypes`, decomposed the objective, interpreted iteration evidence, and wrote model, assignment, prototype, and worker-result artifacts. The worker entry point is `scripts/experiments/general_clustering/stage4b_p2_bench_worker.py`; `scripts/experiments/general_clustering/run_stage4b_p2_bench.py` delegates to the parent CLI in `p2_bench.main()`. The parent creates a staging directory, invokes `invoke_supervised_worker()`, checks process state and validates required artifacts before publication.

The configuration source inspected was `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json`; it defines six unique runs crossing estimator seeds 20261109/20261110 with gamma multipliers 0.5/1.0/2.0. Parameters are `k=4`, Cao initialization, `n_init=1`, `n_jobs=1`, `max_iter=50`. The experiment matrix CSV still labels P2-PILOT `PROPOSED_NOT_APPROVED_FOR_EXECUTION`; no configuration was changed and no operational approval is inferred here.

The six tested immutable run IDs were:

| Estimator seed | Gamma multiplier | Run ID | Synthetic fit |
|---:|---:|---|---|
| 20261109 | 0.5 | `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1` | PASS |
| 20261109 | 1.0 | `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1` | PASS |
| 20261109 | 2.0 | `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1` | PASS |
| 20261110 | 0.5 | `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261110_v1` | PASS |
| 20261110 | 1.0 | `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261110_v1` | PASS |
| 20261110 | 2.0 | `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261110_v1` | PASS |

The P2-REP contract in `src/schememmatch/mixed_representation.py` fixes the eleven-column order, six float64 numeric columns, five nominal string columns, and categorical indices `[6,7,8,9,10]`. `validate_mixed_input()` enforces that contract. Existing model/result schemas are `model.joblib`, `sample_assignments.parquet`, `prototypes.json`, `worker_result.json`, and the parent run manifest. Existing output validation in `validate_worker_artifacts()` is exercised by the runner test suite.

The approved methodology documents Discovery-only gamma `0.5 * mean_j(std_j(Xnum_Discovery))`, population standard deviation (`ddof=0`) for the pilot configuration, and states that raw costs must not be compared as if they were equivalent across gamma or k. For this work, gamma was calculated only from the fabricated numeric fixture using the same formula and explicitly labeled synthetic.

## Implementation

Added `KPrototypesFitOutput` and `fit_kprototypes_component()` in `src/schememmatch/p2_bench.py`. The worker now delegates its fit and product construction to this component; input loading, sample selection, provenance, supervision, and staged artifact writing remain in their existing worker/parent roles.

The component:

- Validates the mixed frame and exact P2-REP category vocabulary before estimator initialization.
- Accepts only the six immutable run definitions in the approved configuration: the two configured seeds, three gamma multipliers, `k=4`, Cao, one initialization, one job, and 50 maximum iterations.
- Rejects invalid gamma references, invalid synthetic identity metadata, duplicate/misaligned row positions, malformed labels, invalid prototype dimensions/types/categories, malformed iteration/cost evidence, and inconsistent objective decomposition.
- Fits exactly once per component call using `kmodes.KPrototypes`; tests inject fake estimators only for controlled exception and empty-cluster cases.
- Returns assignments containing only `sample_row_position` and `cluster_label`; no keys enter the estimator matrix or assignment schema.
- Returns prototypes and metadata with the feature schema, configuration, synthetic dataset identifier, resolved gamma, cluster counts/shares, empty-cluster count, `cost_`, numeric/categorical cost decomposition, `n_iter_`, `epoch_costs_`, and conservative convergence interpretation (`converged: null`).
- Records the gamma formula and population `ddof=0` metadata; the worker continues to source the actual gamma reference from its configured Discovery numerical input. Synthetic tests calculate gamma only from synthetic values.
- Wraps estimator initialization and fit exceptions as `PilotExecutionError`.

Numerical-only and categorical-only inputs are not supported by the approved fixed 11-feature mixed schema; they fail schema validation rather than silently changing the representation.

## Synthetic data and artifacts

`tests/general_clustering/test_kprototypes_synthetic_component.py` constructs 160 fabricated rows in memory. Four synthetic groups have separated six-dimensional numeric profiles and corresponding nominal string levels across all five categorical features. The fixture uses a fixed NumPy seed (`27011`) and contains no project records, identifiers, or copied project category distributions.

Temporary assignment Parquet, metadata JSON, and serialized fitted estimator files are written only under pytest's temporary directory. No P2-PILOT output directory or project artifact was created.

## Verification

Environment: `.venv_kprototypes`; Python 3.11.9. Installed versions inspected without modification:

| Package | Version |
|---|---:|
| kmodes | 0.12.2 |
| numpy | 1.26.4 |
| pandas | 2.2.3 |
| pyarrow | 17.0.0 |
| scipy | 1.15.3 |
| scikit-learn | 1.6.1 |
| joblib | 1.6.0 |

Numerical-library thread pools were constrained to one thread; pytest ran serially.

1. Component suite:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp .tmp\kproto_synthetic_component_basetemp tests/general_clustering/test_kprototypes_synthetic_component.py
```

**10 passed, 0 failed, 0 skipped.** The six configured runs were fitted by the actual installed estimator on synthetic rows; one configuration was fitted again to verify repeatability. The suite also checks invalid input, gamma/config rejection, empty-cluster reporting, structured estimator initialization/fit failures, assignments, prototypes, metadata, and temporary serialization.

2. Existing runner tests plus component suite:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp .tmp\kproto_component_final_regression_basetemp tests/general_clustering/test_p2_bench_runner.py tests/general_clustering/test_kprototypes_synthetic_component.py
```

**77 passed, 0 failed, 0 skipped** (67 runner tests and 10 component tests). Existing parent publication-gate and synthetic worker tests remained green.

3. Existing process and system-memory telemetry suites:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp .tmp\kproto_component_supervision_regression_basetemp tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_system_memory_telemetry.py
```

**88 passed, 0 failed, 0 skipped.**

4. Final serial combined regression across all four relevant files:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp .tmp\kproto_all_relevant_final_basetemp tests/general_clustering/test_p2_bench_runner.py tests/general_clustering/test_kprototypes_synthetic_component.py tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_system_memory_telemetry.py
```

Exit 0 — **165 passed, 0 failed, 0 skipped** (67 runner, 10 synthetic component, 52 process telemetry, 36 system-memory telemetry).

Python compilation passed for the modified module and new test file. `git diff --check` passed; a trailing-whitespace scan of those paths was clean.

## Runner integration and limitations

The new component is called by the existing `execute_worker()` path, which is still launched only by the isolated worker entry point. It does not create a second runner or bypass the parent’s process supervisor, timeout, worker working-set cap, staging, or publication validator. Runner tests exercise the parent with synthetic workers and fake telemetry; no live benchmark worker was launched.

The parent’s current `invoke_supervised_worker()` passes the Windows worker-memory reader to `supervise_process()` but does not pass the standalone system-memory reader. The current `process_run_state()` also evaluates worker exit, worker memory-cap status, and reaping, but not the new system-memory status fields. Therefore, system-wide memory telemetry is not yet enforced through the parent publication gate. That is an outstanding infrastructure blocker and is not addressed by this K-Prototypes component work.

Synthetic repeatability was checked on the installed environment and fixed seeds; it is not a claim of bit-identical results across different operating systems, package builds, or numerical libraries. `kmodes` may report an iteration limit or package stop without exposing a definitive convergence reason; metadata intentionally does not infer convergence. Empty clusters are recorded explicitly and do not get silently relabeled or hidden.

## Files changed or created

- Modified `src/schememmatch/p2_bench.py` — reusable validated fit component; existing `execute_worker()` delegates to it.
- Created `tests/general_clustering/test_kprototypes_synthetic_component.py` — fabricated-data estimator and validation tests.
- Created `reports/general_clustering/stage4b_phase2/p2_bench/kprototypes_synthetic_implementation_v1.md` — this report.

Pre-existing worktree changes and unrelated untracked files were preserved. Nothing was staged or committed. No package was installed, removed, or upgraded.

## Execution boundary

Actual estimator `.fit()` calls in this work used only the fabricated 160-row synthetic frame. No project Discovery, Validation, or Holdout values were read; no real sample-position artifact was read or generated; no project gamma was calculated; no real model was deserialized; no pilot worker, prediction, optimization, or project artifact publication occurred. The frozen six-run configuration and approved sampling settings were not changed. Successful synthetic testing does not establish execution readiness or authorize P2-BENCH/P2-PILOT.
