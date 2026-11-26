# P2 Manifest Audit — Targeted Remediation v1

## Change summary

The audit previously required at least one preflight system-memory sample but accepted a manifest containing no periodic sample. The supervisor records the initial observation with `stage: "preflight"` and subsequent in-run readings with `stage: "periodic"` (`src/schememmatch/process_telemetry.py`, `take_system_sample()` and its preflight/in-loop call sites). The audit now requires both stages.

In `src/schememmatch/p2_manifest_audit.py`, `_validate_process()` continues to validate every sample's stage, UTC timestamp, monotonic freshness, measurement completeness, evaluation completeness, threshold values, and warning consistency. After validating all observations, it now rejects the record unless the collected stage set contains both `preflight` and `periodic`. Repeated preflight samples do not satisfy the periodic requirement. Missing or empty sample lists remain rejected.

No telemetry schema, P2-PILOT configuration, estimator parameter, or manifest writer was changed.

## Synthetic regression coverage

Added/confirmed in `tests/general_clustering/test_p2_six_run_manifest_audit.py`:

| Case | Test | Result |
|---|---|---|
| Valid preflight plus periodic evidence | `test_valid_preflight_and_periodic_memory_evidence_is_accepted` | PASS |
| Preflight only | `test_system_memory_requires_preflight_and_periodic_samples[preflight_only]` | PASS |
| Periodic only | `test_system_memory_requires_preflight_and_periodic_samples[periodic_only]` | PASS |
| Multiple preflight observations, no periodic | `test_system_memory_requires_preflight_and_periodic_samples[multiple_preflight_no_periodic]` | PASS |
| Missing sample list | `test_system_memory_requires_preflight_and_periodic_samples[missing_samples]` | PASS |

Each negative case asserts that `ManifestAuditError` is raised.

## Configuration-binding documentation

Updated `p2_six_run_manifest_consistency_v1.md` to explain that `run_id` deterministically selects one entry in the frozen six-run configuration, while `config_sha256` commits to the complete six-run matrix and shared fixed estimator parameters. This is structural binding between the run ID and the approved matrix; it does not independently prove the parameters actually received by the estimator. The manifest-only utility does not inspect worker-result contents, and an artifact hash does not prove or reveal artifact contents. A future manifest may add a selected-run configuration object and canonical per-run digest to improve independent auditability.

The audit continues to report receipt and source hashes as unauthenticated comparisons. It creates no persistent ledger and does not modify run directories.

## Verification

Focused synthetic manifest audit suite:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=short --basetemp '.tmp\p2_manifest_targeted_tests' tests/general_clustering/test_p2_six_run_manifest_audit.py
```

Result: **34 passed, 0 failed, 0 skipped**.

Existing provenance and parent-runner regressions:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=short --basetemp '.tmp\p2_manifest_existing_regression' tests/general_clustering/test_p2_provenance.py tests/general_clustering/test_p2_bench_runner.py
```

Result: **113 passed, 0 failed, 0 skipped**.

Combined audit and regression retry:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=no --basetemp '.tmp\p2_manifest_combined_retry' tests/general_clustering/test_p2_six_run_manifest_audit.py tests/general_clustering/test_p2_provenance.py tests/general_clustering/test_p2_bench_runner.py
```

Result: **147 passed, 0 failed, 0 skipped**. One preceding combined attempt reported two failures and then raised pytest `MemoryError` while rendering failure details; that attempt produced no usable traceback. It is recorded in the updated consistency report; the focused suites passed independently and the combined retry passed.

Compilation:

```powershell
.\.venv_kprototypes\Scripts\python.exe -m py_compile src/schememmatch/p2_manifest_audit.py tests/general_clustering/test_p2_six_run_manifest_audit.py
```

Result: passed. `git diff --check` passed. Trailing-whitespace scans of the modified utility, tests, and reports were clean.

## Files changed for this remediation

- Updated `src/schememmatch/p2_manifest_audit.py`.
- Updated `tests/general_clustering/test_p2_six_run_manifest_audit.py`.
- Updated `reports/general_clustering/stage4b_phase2/p2_bench/p2_six_run_manifest_consistency_v1.md`.
- Created this remediation report.

All pre-existing worktree changes and unrelated untracked files were preserved. Nothing was staged or committed.

## Safety confirmation

Tests used fabricated manifest dictionaries and temporary synthetic JSON files only. No Discovery, Validation, or Holdout row-level data was accessed. No real sample artifact or receipt was read or generated. No gamma was calculated, no K-Prototypes estimator was instantiated or executed on project data, and no benchmark worker was launched. No run directory or real manifest was modified. P2-PILOT remains unauthorized.
