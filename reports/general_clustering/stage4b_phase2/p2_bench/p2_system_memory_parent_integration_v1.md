# P2 System-Memory Parent Integration v1

## Result

The parent runner now passes the system-memory reader and approved thresholds into the existing process supervisor, and its publication gate requires complete, valid system and worker memory evidence in addition to successful exit, timeout, cleanup, and artifact checks. Synthetic regression suites passed. No benchmark worker was launched; P2-PILOT remains unauthorized.

## Initial repository and worktree audit

- Branch: `master`
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- No staged paths.
- Pre-existing tracked modifications: `src/schememmatch/process_telemetry.py` and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Pre-existing untracked work included the P2-BENCH/P2-PILOT code, configs, reports, tests, P2-DV outputs, and unrelated user files. These were preserved.

The implementation differs from the earlier integration-gap description: the current `process_telemetry.py::supervise_process()` already contains system-memory preflight and periodic sampling, monotonic freshness checks, separate system and worker measurements, and bounded cleanup. The remaining gaps were in the parent call-through and publication gate. No change to the supervisor implementation was necessary.

## Original gaps and changes

### Reader connection

`p2_bench.py::invoke_supervised_worker()` now passes `WindowsSystemMemoryReader` through `system_memory_reader_factory`, along with the configured available-memory floor and the approved commit warning/hard-stop thresholds and maximum age. The factory is injectable through `execute_selected_run()` for synthetic testing. Existing `WindowsProcessMemoryReader` worker-cap sampling remains separate and is still passed through `memory_reader_factory`.

The values passed are:

| Policy | Value |
|---|---:|
| Minimum available physical-memory fraction | 0.20 |
| Commit warning fraction | 0.85 |
| Commit hard-stop fraction | 0.90 |
| System reading maximum age | 5 seconds |
| Worker working-set cap | Existing configured cap (6 GiB in the frozen pilot config) |
| Timeout | Existing configured value (1,800 seconds) |

The configured timeout and cap are not changed. The existing supervisor continues to take preflight and periodic system readings at its current polling cadence and retains UTC and monotonic observation fields.

### Parent run-state gate

`process_run_state()` now fails closed unless all required evidence is present and coherent:

- Worker exit status is successful with exit code 0.
- Worker did not time out and is confirmed reaped with cleanup status `reaped`.
- No termination request or cleanup error remains on a nominal success path.
- Worker memory-cap monitoring is `enforced`, the cap was not exceeded, and lifetime-complete peak working-set measurement is present and within the cap.
- System-memory status is `within_thresholds`; preflight passed; no system error or termination reason exists.
- At least one preflight system sample exists. Every sample has system scope, complete measurement status, a valid UTC audit timestamp, fresh monotonic age within the five-second interval, and complete evaluator values.
- Physical availability is at least 20%; commit utilization is below 90%; any 85%-to-below-90% warning is accurately recorded.

Missing status, missing samples, invalid evaluator records, stale/future monotonic ages, system pressure, failed worker state, timeout, incomplete worker telemetry, and unresolved cleanup cannot reach `worker_succeeded_fit_result_required`. The existing `execute_selected_run()` gate still checks the process state before reading worker results or validating/publishing staged artifacts. Artifacts present in staging do not override failed supervision.

### Pressure precedence and diagnostics

The approved existing precedence is preserved: worker working-set breach first, then system commit pressure, then physical-memory pressure. In `supervise_process()`, the worker-cap breach remains primary when it coincides with a system breach; system status, system termination reason, readings, and warning evidence remain in separate telemetry fields. Existing cleanup is invoked once through `_terminate_and_reap()`.

Added a synthetic supervisor test with simultaneous worker and commit pressure. It verifies `worker_exit_status="memory_cap_exceeded"`, system commit pressure remains visible, the child is reaped, and only one termination request occurs. Parent tests verify that this combined failure blocks publication while retaining both diagnostic states.

## Test scenario matrix

| Scenario | Synthetic test/evidence | Result |
|---|---|---|
| Reader passed through with thresholds | `test_runner_calls_supervisor_and_preserves_worker_exit_and_telemetry_fields` | PASS |
| Successful supervision and cleanup | `test_parent_publishes_only_contract_valid_synthetic_worker_result`; `test_successful_process_does_not_imply_convergence` | PASS |
| Worker-memory hard stop blocks publication | `test_parent_blocks_publication_for_failed_or_incomplete_supervision[worker_memory_hard_stop]` | PASS |
| System commit hard stop blocks publication | `...[system_memory_hard_stop]` | PASS |
| Physical-memory hard stop blocks publication | `...[physical_memory_hard_stop]` | PASS |
| Simultaneous worker/system pressure and precedence | `test_simultaneous_worker_and_system_pressure_preserves_precedence_and_single_cleanup`; parent `...[simultaneous_pressure]` | PASS |
| Stale system observation blocks publication | Parent `...[stale_system_sample]`; process telemetry stale-sample tests | PASS |
| Future system observation blocks publication | Parent `...[future_system_sample]` | PASS |
| Missing observation/status blocks publication | Parent `...[missing_system_sample]`, `...[missing_system_status]` | PASS |
| Invalid system observation blocks publication | Parent `...[invalid_system_sample]`; process telemetry invalid/exception tests | PASS |
| Preflight refusal blocks publication | Parent `...[preflight_refusal]`; existing supervisor preflight refusal tests verify no process creation | PASS |
| Worker nonzero exit blocks publication | Parent `...[worker_nonzero_exit]`; process exit-code tests | PASS |
| Timeout blocks publication | Parent `...[worker_timeout]`; existing timeout/cleanup tests | PASS |
| Termination failure blocks publication | Parent `...[termination_failure]`; bounded cleanup tests | PASS |
| Unresolved cleanup blocks publication | Parent `...[unresolved_cleanup]`; existing unresolved-worker tests | PASS |
| Artifact validation failure blocks publication | Existing `test_parent_rejects_invalid_synthetic_artifacts[...]` and missing-artifact test | PASS |
| Valid artifacts cannot override failed supervision | Parent failure parameterization asserts staged worker result exists and final directory does not | PASS |
| Commit warning alone permits publication | `test_parent_allows_commit_warning_when_other_supervision_evidence_is_valid` | PASS |

System-memory unit tests also retain the existing boundary coverage for 20% availability and 85%/90% commit policy. No tests were removed, skipped, or weakened.

## Verification commands and results

Numerical-library threads were constrained to one. Tests ran serially in `.venv_kprototypes`.

Focused telemetry and parent-runner suites:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=short --basetemp '.tmp\p2_parent_integration_focused_final' tests/general_clustering/test_system_memory_telemetry.py tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_p2_bench_runner.py
```

Result: **176 passed, 0 failed, 0 skipped; exit code 0**.

Complete relevant regression suite:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=short --basetemp '.tmp\p2_parent_integration_final2' tests/general_clustering/test_kprototypes_synthetic_component.py tests/general_clustering/test_p2_bench_runner.py tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_system_memory_telemetry.py
```

Result: **197 passed, 0 failed, 0 skipped; exit code 0**.

Python compilation completed successfully for the changed Python source and test files. `git diff --check` passed. Trailing-whitespace checks on changed/created files were clean.

## Files changed or created by this task

- Modified: `src/schememmatch/p2_bench.py`
- Modified: `tests/general_clustering/test_p2_bench_runner.py`
- Modified: `tests/general_clustering/test_p2_bench_process_telemetry.py`
- Created: `reports/general_clustering/stage4b_phase2/p2_bench/p2_system_memory_parent_integration_v1.md`

No changes were made to the pre-existing `process_telemetry.py` modification, frozen configuration, worker implementation, or other unrelated files. Nothing was staged or committed.

## Remaining limitations

- Windows system-memory APIs are point-in-time system-wide measurements; they do not reserve memory and cannot guarantee workload completion. Sampling remains bounded by the existing polling cadence.
- A forced termination can remain unresolved due to operating-system failure; the parent blocks publication in that state but cannot guarantee the process has stopped.
- The parent validates explicit monotonic freshness evidence and UTC timestamp syntax; it does not treat wall-clock time as the live freshness clock.
- No real workload or project data was used, so this work establishes control-flow behavior only, not pilot runtime/resource suitability.

## Execution boundary

All new tests use fabricated telemetry, temporary directories, mocked supervisor results, synthetic processes, or the separate synthetic K-Prototypes fixture. No Discovery, Validation, or Holdout project values were accessed. The real sample-position artifact was not read or generated. No project gamma or project-data estimator fit/prediction was performed. No benchmark worker was launched, no benchmark result was published, no dependency changed, and no file was staged or committed. P2-PILOT remains unauthorized.
