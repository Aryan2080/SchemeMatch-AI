# K-Prototypes Targeted Remediation v1

## Summary

Implemented the narrowly scoped corrections from `kprototypes_independent_audit_v1.md`. The changes strengthen estimator-result validation, make initialization observability explicit, and extend fabricated-data tests. The approved six-run configuration and sampling policy were not changed. This work does not authorize or execute P2-PILOT.

## Finding-to-fix mapping

| Audit finding | Correction |
|---|---|
| Estimator gamma was not checked against resolved metadata | After fit, the component validates that `estimator.gamma` is a finite numeric scalar and matches `gamma_ref * gamma_multiplier` using `GAMMA_CONSISTENCY_REL_TOL = 1e-12` and `GAMMA_CONSISTENCY_ABS_TOL = 1e-12`. It records `estimator_gamma`; the parent result contract independently checks it against `resolved_gamma`. |
| Final trace cost was checked one-sided or not checked | Both the component and parent require `epoch_costs_[-1]` to be `math.isclose` to `cost_` with the documented cost reconciliation tolerances (`rel_tol=1e-6`, `abs_tol=1e-6`). Values above or below outside tolerance fail closed. |
| Cao configuration did not prove actual initialization | Metadata now separates `configured_init: Cao` from `actual_init_status: not_observable_from_kmodes_public_attributes`, and states the internal fallback limitation. No actual Cao completion claim is made. |
| No real-estimator degenerate-input test | Added a fabricated repeated-row test exercising kmodes 0.12.2's `n_unique <= k` path and confirming the component raises a controlled `PilotExecutionError` instead of producing accepted output. |
| Prototype scalar coercion could hide malformed values | The component validates native numeric centroid scalars before conversion, rejecting booleans, strings and nonnumeric objects. |
| Fitted parameters and exact assignment order were not asserted | Six-run synthetic tests inspect the fitted estimator parameters, gamma and exact ordered row positions. |

## Implementation notes

### Gamma and objective validation

The resolved gamma formula and objective were not changed. The estimator receives the same explicit resolved value as before. The validated fitted `estimator.gamma` is used for numeric/categorical cost decomposition and is included as `estimator_gamma` in the result metadata. Parent publication validation rejects a missing, malformed, nonfinite or inconsistent value.

The final trace equality uses the existing objective reconciliation tolerance. Component tests cover trace values above and below `cost_`, plus values within both sides of the absolute tolerance. Parent tests cover above/below rejection and accepted tolerance-boundary cases.

### kmodes 0.12.2 prototype representation

Inspection and synthetic tests confirmed that the public mixed `cluster_centroids_` property combines numeric and categorical arrays with `numpy.hstack`, which promotes numeric entries to strings. To retain strict raw numeric-scalar checks without rejecting valid package output, the component checks the pinned package's native numeric centroid component (`_enc_cluster_centroids[0]`) before conversion, then verifies that the public mixed numeric values represent the same numbers. Categorical prototypes continue to be checked against the Discovery vocabulary.

This uses a private kmodes attribute and is therefore version-sensitive. The runner already pins kmodes 0.12.2. Any package change requires a separate compatibility review; no dependency or site-packages change was made.

### Initialization observability

The six configurations still request Cao, `n_init=1`, `n_jobs=1`, `k=4`, the existing estimator seeds, and `max_iter=50`. kmodes 0.12.2 may retry initialization and internally fall back to random initialization; the public fitted estimator does not reliably expose whether fallback happened or its attempt count. Metadata records the requested configuration and marks actual initialization status unavailable. No package internals were patched to infer it.

## Synthetic test evidence

All data used by the tests is fabricated in memory. The degenerate-input test invokes the installed K-Prototypes only on repeated fabricated rows; no project input is loaded.

Focused component command:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=short --basetemp '.tmp\kproto_component_diag2' tests/general_clustering/test_kprototypes_synthetic_component.py
```

Result: **21 passed, 0 failed, 0 skipped** (exit code 0).

Final combined command:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=short --basetemp '.tmp\kproto_remediation_final_basetemp2' tests/general_clustering/test_kprototypes_synthetic_component.py tests/general_clustering/test_p2_bench_runner.py tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_system_memory_telemetry.py
```

Result: **181 passed, 0 failed, 0 skipped** (exit code 0).

During implementation, an earlier combined run found five test failures: native centroid output was string-promoted by the package, the runner fake omitted the package's native centroid pair, two synthetic trace fakes did not maintain a coherent objective, and the degenerate fixture calculated zero gamma from constant numerical rows. The implementation and fixtures were corrected without removing or weakening tests; the final combined run passed.

## Files changed

- `src/schememmatch/p2_bench.py`
- `tests/general_clustering/test_kprototypes_synthetic_component.py`
- `tests/general_clustering/test_p2_bench_runner.py`
- `reports/general_clustering/stage4b_phase2/p2_bench/kprototypes_targeted_remediation_v1.md` (created)

No prior audit report, experiment configuration, historical result, telemetry implementation, or sampling configuration was changed by this remediation.

## Remaining limitations

- Actual initialization fallback and package-internal retry count remain unobservable through kmodes 0.12.2's public fitted attributes.
- Native numeric-centroid validation depends on a private kmodes 0.12.2 attribute. The approved pinned environment passed synthetic integration tests, but a future dependency version needs a compatibility audit.
- The `n_unique <= k` case is intentionally rejected by the component after the estimator's special-case behavior; it is not silently represented as the configured four-cluster result.
- Passing synthetic tests is not evidence of project-data performance, pilot readiness, or operational authorization.

## Execution boundary

No Discovery, Validation or Holdout project values were read. The real sample-position artifact was neither read nor generated. No project gamma was calculated. No SchemeMatch project estimator, worker, benchmark, prediction, optimization, or output publication was run. The only estimator fitting in this task was on fabricated synthetic rows in the dedicated tests. No dependency was installed or changed, and no file was staged or committed. The sampling methodology and six approved run configurations remain unchanged.
