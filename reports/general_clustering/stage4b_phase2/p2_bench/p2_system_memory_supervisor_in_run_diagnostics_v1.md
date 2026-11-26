# P2 System-Memory In-Run Diagnostics v1

## Scope and preservation

This diagnostic retained the existing edits in `src/schememmatch/process_telemetry.py` and `tests/general_clustering/test_p2_bench_process_telemetry.py`. No reset, revert, staging, or commit was performed. Existing unrelated untracked files remain untouched.

## Initial state inspected

- Git showed the two expected modified files and the pre-existing untracked workspace items; no staged files were present.
- The partial preflight path was present in `supervise_process()`, including reader injection, threshold checks, sample records and prelaunch refusal.
- `WindowsSystemMemoryReader` and `evaluate_system_memory_reading()` remained standalone Windows API collection and validation functions.
- `_terminate_and_reap()` remained the only bounded process cleanup path.
- `ProcessTelemetry` had additive system fields and `to_dict()` serialized them through `asdict()`.
- In-run sampling had been added after the polling sleep, but its placement had displaced the worker working-set sample body from `take_sample()`.
- The approved design provides 20% physical availability, 85% commit warning, 90% commit stop, and retains the separate worker cap and timeout.

## Failure diagnosis and corrections

The earlier test output was not saved as a complete individual-result artifact, so exact attribution of each of the reported 14 failures to a named test cannot be reconstructed from that summary alone. Reviewing the code and rerunning serially established the following shared defects and current state:

| Finding | Affected behavior/tests | Cause | Correction/status |
|---|---|---|---|
| Worker-memory sample body was nested below the new system sampler rather than inside `take_sample()` | Existing tests for successful memory sampling, initial/subsequent sampling failure, final measurement, worker cap, cap serialization, exception cleanup, unresolved cleanup and timeout monitoring | Indentation/control-flow defect made `take_sample()` return false whenever a process memory session was present; the intended PSAPI sampling body was unreachable in normal operation. | Moved the original worker sample try/except back into `take_sample()`. Existing process suite passes in the final serial run. |
| Preflight passed the `utc_now` callable instead of its result to `utc_datetime()` | New preflight boundary and healthy launch tests | `AttributeError` on `.endswith` was caught as a reader/preflight exception and returned `preflight_system_memory_telemetry_unavailable`; no worker was launched. | Changed call to `utc_datetime(utc_now())`. Verified by the subsequent full focused run. |
| Preflight warning was assigned only on the allowed-success branch | Commit 90% and above boundary assertions | Hard-stop refusal returned before setting the independent warning indicator, despite a valid commit reading above 85%. | Warning is now recorded immediately after a valid reading; hard-stop still refuses launch. Verified by final focused run. |
| Timestamp freshness was wall-clock-only in the evaluator, while the integration added monotonic read duration | In-run freshness behavior | Code review found live duration measured around each call but no cross-poll reuse; the evaluator's timestamp is validated against its own parsed UTC timestamp in the in-run path, with monotonic duration as the live age check. | Current implementation rejects a slow read exceeding max age and checks UTC syntax. Full injected wall-clock adjustment test remains absent; see limitations. |

### `Thread failed to start` diagnosis

The prior invocation failed before pytest produced a collection or execution report, so it was an environment/process startup failure, not a test assertion failure. This session did not find evidence of pytest-xdist or parallel test configuration in the invoked command. No benchmark process was started. Numerical-library thread pools were constrained to one thread for the successful retry. No repeated retry was needed after that run.

## Final focused verification

Command (single pytest process; no parallel workers):

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp .tmp\p2_system_diag_basetemp tests/general_clustering/test_p2_bench_process_telemetry.py
```

Result: **49 passed, 0 failed, 0 skipped** (exit code 0).

`git diff --check` passed. Git emitted only the expected line-ending conversion warning for modified Python files.

## Remaining limitations

- The earlier 49-test process-supervision result did not include the standalone system-memory telemetry regression suite; the verification addendum below records that suite and the combined rerun.
- Runner/publication state integration was outside the earlier diagnostic scope and remains outstanding.
- System monitoring is active only when the system reader or factory is passed; production runner wiring remains a separate integration concern.
- This does not establish pilot workload memory feasibility.

No worker was launched, no Discovery/Validation/Holdout data or sample-position artifact was accessed, no gamma was calculated, and no estimator was fitted or predicted. Dependencies were unchanged. Nothing was staged or committed. P2-PILOT remains unauthorized.
- System-memory status is recorded by the supervisor, but runner/publication state integration was explicitly outside this diagnostic task and remains outstanding.
- `system_memory_reader_factory` construction exceptions are recorded and fail closed at preflight. System monitoring is active only when the system reader or factory is passed; the production runner wiring remains a separate integration concern.
- This does not establish pilot workload memory feasibility, nor does it complete Task 1D acceptance.

No worker was launched, no Discovery/Validation/Holdout data or sample-position artifact was accessed, no gamma was calculated, and no estimator was fitted or predicted. Dependencies were unchanged. Nothing was staged or committed. P2-PILOT remains unauthorized.

## Verification addendum — Task 1D-A-VERIFY

### Corrections rechecked

The three prior corrections remain present: worker working-set sampling is inside `take_sample()`; preflight parses the timestamp value, not the `utc_now` callable; and commit-warning state is recorded before commit hard-stop evaluation.

This verification found and corrected a freshness defect: the integrated evaluator compared the reading's UTC timestamp with that same timestamp, while its monotonic check measured only read-call duration. That could accept a reading whose observation was already stale before the call. `WindowsSystemMemoryReader.read()` now emits `observed_monotonic` paired with its audit UTC timestamp. Preflight and periodic supervision require a finite non-Boolean monotonic observation and compute age as `completed_monotonic - observed_monotonic`; negative age and age above the configured maximum fail closed. UTC remains syntax-validated and recorded, but wall-clock adjustments do not determine live age. Synthetic readers must follow this additive field contract.

The added tests cover stale monotonic observations and a large UTC wall-clock adjustment while the monotonic observation remains fresh. Boundary fixtures using a fixed monotonic clock now supply matching synthetic observation instants.

### Exact verification commands and results

All test invocations were serial, used `.venv_kprototypes`, and constrained numerical-library thread pools to one thread.

1. System-memory telemetry suite:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp .tmp\p2_system_memory_verify_basetemp tests/general_clustering/test_system_memory_telemetry.py
```

Exit 0 — **36 passed, 0 failed, 0 skipped**.

2. Process-supervision suite after corrections:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp .tmp\p2_system_memory_process_basetemp tests/general_clustering/test_p2_bench_process_telemetry.py
```

Exit 0 — **52 passed, 0 failed, 0 skipped**.

3. Combined relevant regression suites:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --basetemp .tmp\p2_system_memory_final_basetemp tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_system_memory_telemetry.py
```

Exit 0 — **88 passed, 0 failed, 0 skipped**.

### In-run acceptance coverage checklist

| Scenario | Test evidence | Result |
|---|---|---|
| Healthy repeated system samples | `test_system_preflight_and_repeated_healthy_samples_allow_mocked_worker` | Covered; asserts preflight and periodic samples and successful exit |
| Physical-memory pressure below 20% | `test_in_run_physical_pressure_uses_single_bounded_cleanup` | Covered; asserts pressure reason, reaping and one terminate request |
| Commit warning exactly at 85% | `test_system_preflight_commit_boundaries[85-True-True]`; `test_in_run_commit_warning_continues_and_is_recorded` | Covered |
| Commit warning below 90% | `test_system_preflight_commit_boundaries[89-True-True]` | Covered |
| Commit hard stop at 90% | `test_system_preflight_commit_boundaries[90-True-False]`; `test_in_run_commit_hard_stop_terminates` | Covered |
| Invalid telemetry | `test_in_run_invalid_or_exceptional_reading_fails_closed_without_reuse` parameterized with a mapping missing required fields | Covered |
| Unavailable telemetry | `test_preflight_invalid_unavailable_and_exception_never_launch` parameterized with `None`; in-run missing fields above | Preflight covered; explicit in-run `measurement_status=failed` case absent |
| Stale telemetry | `test_in_run_stale_monotonic_observation_fails_closed_without_reusing_preflight` | Covered; asserts stale status and cleanup |
| Stale preflight telemetry | `test_preflight_stale_monotonic_observation_never_launches` | Covered; asserts no process creation and deterministic stale reason |
| Reader exception | `test_in_run_invalid_or_exceptional_reading_fails_closed_without_reuse` parameterized with `RuntimeError` | Covered; asserts fail-closed cleanup |
| No previous-reading reuse after failed polling | `test_in_run_invalid_or_exceptional_reading_fails_closed_without_reuse` | Covered; asserts second read, two recorded observations and termination |
| Simultaneous worker and system pressure | No test jointly breaches both constraints | **Missing** |
| Cleanup invoked once | `test_in_run_physical_pressure_uses_single_bounded_cleanup` | Covered for system pressure alone; simultaneous-precedence path untested |
| Monotonic freshness | `test_in_run_stale_monotonic_observation_fails_closed_without_reusing_preflight` | Covered for stale monotonic observation |
| UTC wall-clock adjustment independence | `test_utc_wall_clock_adjustment_does_not_override_fresh_monotonic_observation` | Covered; synthetic UTC clock moved far backward while monotonic observation remained fresh |
| Existing worker working-set cap | `test_measured_memory_cap_breach_triggers_worker_termination` | Covered independently; not combined with system pressure |
| Existing timeout | `test_worker_timeout_is_distinct_from_normal_exit`; `test_timeout_includes_launch_and_initial_monitoring_setup` | Covered |
| Successful termination and reaping | `test_in_run_physical_pressure_uses_single_bounded_cleanup`; `test_in_run_commit_hard_stop_terminates` | Covered for system-triggered cleanup |
| Unresolved termination and cleanup failure | `test_terminate_and_kill_double_failure_returns_unresolved_without_blocking`; `test_unresolved_worker_keeps_partial_memory_and_closes_after_final_sample` | Covered for generic cleanup; not specifically asserted with a system-memory trigger |

### Remaining coverage and status

The supervisor integration still lacks a simultaneous worker/system-pressure test (including primary-reason precedence and single cleanup), and lacks an explicit in-run failed-status reading case separate from malformed fields and thrown exceptions. Cleanup-unresolved tests exercise the shared cleanup helper but do not trigger it from a system-memory policy breach. These are real coverage gaps; they are not counted as passing scenarios.

The earlier report of 14 failures remains impossible to map individually because its test output was not retained. The defects established from source and corrected in this work are the worker-sample control-flow displacement, preflight callable misuse, preflight warning assignment order, and freshness validation based on read duration rather than observation age. No additional failure remains in the currently executed suites.

The combined run did not include runner/publication tests; those are outside this supervisor-only verification. The test evidence does not establish that runner publication gates consume these system-memory fields.

`git diff --check` and Python compilation passed after these changes. The only code paths touched by this verification are `src/schememmatch/process_telemetry.py`, `tests/general_clustering/test_p2_bench_process_telemetry.py`, and `tests/general_clustering/test_system_memory_telemetry.py`, in addition to this report. No benchmark worker, project data, sample-position artifact, gamma calculation or estimator was used. No dependency, staging or commit changes were made. Task 1D-A remains **incomplete** because simultaneous-pressure and system-triggered unresolved-cleanup scenarios are not covered, and runner/publication enforcement is outside this task.
