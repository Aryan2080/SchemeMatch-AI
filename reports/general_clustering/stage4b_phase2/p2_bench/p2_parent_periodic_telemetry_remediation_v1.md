# P2 Parent Periodic Telemetry Remediation v1

## Outcome

**F-01 is resolved in the parent run-state gate.** `process_run_state()` now requires at least one accepted `preflight` observation and at least one accepted `periodic` observation before assigning `worker_succeeded_fit_result_required`. Missing required stage evidence produces `system_memory_monitoring_incomplete` and a specific `system_memory_evidence_error`. The six-run manifest auditor’s stage requirement remains unchanged.

This was code and synthetic-test remediation only. P2-PILOT remains unauthorized.

## Original behavior

Before this change, `process_run_state()` tracked only `preflight_seen`. It validated the supplied samples but did not require a `periodic` stage. The six-run auditor’s `_validate_process()` already required both stages. Therefore, a fast successful worker could pass the parent publication gate with preflight-only telemetry and produce a manifest rejected by the later audit. The parent test helper also described only a preflight sample as healthy evidence.

## Implementation changes

In `src/schemematch/p2_bench.py`, `process_run_state()` now tracks both `preflight_seen` and `periodic_seen`. Stage recognition occurs while retaining all existing per-observation checks: system scope, complete measurement and evaluation, UTC timestamp, fresh nonnegative monotonic age within the configured maximum, valid available-memory and commit values, threshold compliance, and consistency between observations and the summary warning flag.

The final system evidence condition requires both stage flags. The returned telemetry gains `system_memory_evidence_error` only when a required stage is absent. It identifies the missing preflight or periodic observation. Existing worker pressure, exit status, cap, timeout, cleanup and error precedence is unchanged. `_validate_process()` was not modified or weakened.

In `tests/general_clustering/test_p2_bench_runner.py`, the healthy synthetic telemetry fixture now includes one preflight and one periodic sample. Added publication-path cases simulate a successful fast worker with: preflight only; multiple preflight samples and no periodic sample; and periodic only. Each asserts publication is false, the final run directory is absent, staging remains available, and the missing-stage diagnostic is reported. Added negative publication cases cover a missing periodic sample and invalid, stale, or incomplete periodic observations.

All fixtures use fabricated telemetry and temporary output paths with a fake supervisor/worker orchestration. No benchmark runner or worker command was invoked.

## Parent and manifest contract alignment

The parent now enforces the same minimum stage set as `src/schememmatch/p2_manifest_audit.py::_validate_process()`: at least one preflight and one periodic observation. Multiple preflight readings cannot substitute for periodic monitoring. Every observation must still satisfy the existing validity and policy checks. This prevents the parent from marking preflight-only evidence publishable and aligns the publication gate with the later six-run structural audit.

## Test results

Thread pools were constrained to one thread; bytecode and pytest cache were disabled; each test process used a new workspace-external temporary directory.

PowerShell environment prefix for each focused and combined invocation:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:NUMEXPR_NUM_THREADS='1'
```

### Focused suites

1. `.\.venv_kprototypes\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP\p2_f01_retry_test_p2_bench_runner_20261122" tests/general_clustering/test_p2_bench_runner.py` — **97 passed, 0 failed, 0 skipped**, exit 0.
2. `.\.venv_kprototypes\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP\p2_f01_retry_test_p2_bench_process_telemetry_20261122" tests/general_clustering/test_p2_bench_process_telemetry.py` — **53 passed, 0 failed, 0 skipped**, exit 0.
3. `.\.venv_kprototypes\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP\p2_f01_retry_test_system_memory_telemetry_20261122" tests/general_clustering/test_system_memory_telemetry.py` — **36 passed, 0 failed, 0 skipped**, exit 0.
4. `.\.venv_kprototypes\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP\p2_f01_retry_test_p2_six_run_manifest_audit_20261122" tests/general_clustering/test_p2_six_run_manifest_audit.py` — **34 passed, 0 failed, 0 skipped**, exit 0.

### Combined regression

Command ran the four focused suites above plus `test_p2_provenance.py` and `test_kprototypes_synthetic_component.py` in one pytest process:

`.\.venv_kprototypes\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP\p2_f01_combined_20261122" tests/general_clustering/test_p2_bench_runner.py tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_system_memory_telemetry.py tests/general_clustering/test_p2_six_run_manifest_audit.py tests/general_clustering/test_p2_provenance.py tests/general_clustering/test_kprototypes_synthetic_component.py`

Result: **264 passed, 0 failed, 0 skipped**, exit 0.

### Initial failure and retry disclosure

The first focused runner invocation had **96 passed and 1 failed**. The periodic-only parameter correctly returned the missing-preflight diagnostic, but the new test asserted that it should say periodic was missing. The assertion was corrected to expect the first missing stage. The focused suites and combined suite were then rerun; all results above are from those completed reruns. No failures were suppressed, and no tests were removed, skipped, or weakened.

## Checks and files

- `git diff --check`: passed (Git emitted existing line-ending and global-ignore access warnings only).
- Trailing-whitespace scans of the two implementation/test files: clean.
- Files changed by this task: `src/schememmatch/p2_bench.py`, `tests/general_clustering/test_p2_bench_runner.py`.
- Report created: `reports/general_clustering/stage4b_phase2/p2_bench/p2_parent_periodic_telemetry_remediation_v1.md`.
- The P2 source/config/test files are pre-existing untracked worktree files. Existing unrelated tracked modifications and untracked paths were preserved. Nothing was staged or committed.

## Safety and authorization

No Discovery, Validation, or Holdout rows were accessed. The real sample vector and receipt were not read or generated. No project gamma was calculated. No K-Prototypes fit, real benchmark worker, pilot execution, or result publication occurred. Sampling and estimator configurations were unchanged. P2-PILOT remains unauthorized and requires separate explicit approval.
