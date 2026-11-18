# P2-BENCH Provenance Receipt and Windows Telemetry Remediation v1

## Scope and preservation

This work adds a supplemental integrity receipt for the already completed P2-BENCH experiment and a reusable process-supervision/telemetry utility with synthetic tests. It does not rerun P2-BENCH. No estimator was fitted or predicted, the saved `.joblib` was not deserialized, and no Validation or Holdout information was accessed. The original configuration, result, manifest, benchmark report, model, assignments, prototypes, logs and resource-monitor output were not modified.

## Workstream A — Supplemental provenance receipt

Created `p2_bench_provenance_receipt_v1.json`. It records receipt ID/schema version, experiment ID, the original manifest/report and independent audit report paths, configuration/result references, source revision `74233f9f58980c038db0cad2f002f3f8492329f7`, creation time `2026-11-18T04:21:09Z`, and an explicit statement that it supplements rather than replaces the original manifest and that original artifacts were not modified.

The receipt contains SHA-256 values for the three authorized provenance reports only:

| Receipt input | SHA-256 |
|---|---|
| Original benchmark manifest | `1bf4bea02b91de65626283c6a5cdf20d2f140f73c6f2102e3e6f2eeee03cf339` |
| Original benchmark report | `48fa0d23889ee373f315cb6a7627b411d18fff29026b41080896f4b09397056a` |
| Independent audit report | `f8dc5a6d158362ef78b462ed220eafc920ccf53bf3147b4c66193f6838749a9f` |

The receipt file's SHA-256 at creation was `f9fba4f6086c833f965195125f74407dee3a31c3322936a0811a6bae2d553f8d`. This value is reported for review; the receipt does not self-hash.

## Workstream B — Existing execution architecture and evidence

The repository contains no checked-in P2-BENCH worker script or supervisor. The experiment report directory contains the saved configuration, result, manifest, stdout/stderr logs, and `resource_monitor.json`; repository searches found no P2-BENCH launcher implementation under `scripts/`, `src/`, or `tests/`. The recorded result/resource-monitor note names `Start-Process` and says its `ExitCode` was unavailable (`null`). Because the supervisor source was not saved in the repository or authorized artifact set, the exact process-object handling defect cannot be established without guessing. The observed limitation is therefore recorded as: the prior supervisor did not provide a usable exit status to the result writer.

The prior resource-monitor note says a PowerShell process telemetry value of 4,214,784 bytes was considered implausible and was not reported. The precise cause of that reading is not recoverable from the saved files; no source code for the earlier monitor is available to determine whether the wrong process, counter, or API interpretation caused it. The historical peak remains unavailable and is not backfilled.

## Workstream C — Future Windows telemetry utility

Added `src/schememmatch/process_telemetry.py` with these public interfaces:

- `WindowsProcessMemoryReader.open_pid(pid)` opens the target worker with `OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ)` and returns a session that retains that one process handle for the full run. `session.sample()` reads `GetProcessMemoryInfo(PROCESS_MEMORY_COUNTERS_EX)` repeatedly; a final sample is attempted after process termination and before `session.close()`. The compatibility `read_pid(pid)` performs one sample and closes its handle.
- `supervise_process(command, ...)` launches a non-shell worker using `subprocess.Popen`, records worker and supervisor PIDs and UTC start/end/measurement timestamps, polls/waits for the real return code, and returns explicit telemetry. It owns the Popen object explicitly; no Popen context manager is entered and no context-manager exit is invoked. Its `timeout_seconds` budget starts at supervisor entry, before telemetry-reader initialization and `Popen`; it includes initialization, launch, initial monitoring setup, and worker runtime, and is not reset after the initial sample. If a cap is configured, telemetry API initialization failure returns a controlled `telemetry_failure` before launching the worker. Failure to open/sample the worker while capped initiates bounded termination attempts and records whether exit was confirmed or remains unresolved. A failed poll or unexpected callback exception also triggers bounded cleanup before the supervisor returns. An unavailable or invalid return code remains null and is never changed to zero.
- If `popen_factory()` raises before returning a process object, the result is `launch_failure`: PID and exit code remain null, cleanup is `not_started`, and the original exception is retained in `supervisor_exception`. Once a worker object exists, subsequent supervision or telemetry exceptions are classified as `telemetry_failure` and use the existing bounded cleanup path.
- `classify_worker_exit_code(...)` distinguishes success, nonzero exit, unavailable/invalid status, timeout as set by the supervisor, and recognized external termination statuses (POSIX signal return codes and Windows `STATUS_CONTROL_C_EXIT`).
- `ProcessTelemetry.to_dict()` emits nullable fields including `worker_exit_code`, `peak_working_set_bytes`, `last_observed_peak_working_set_bytes`, `peak_working_set_is_lifetime_complete`, `memory_measurement_status`, `memory_cap_status`, `telemetry_sampling_errors`, `peak_working_set_source`, `peak_working_set_error`, `worker_pid`, and `supervisor_pid`. It also retains compatible aliases `exit_code`, `process_id`, and `peak_process_working_set_bytes` for older monitor consumers.

On Windows the memory source is PSAPI `GetProcessMemoryInfo(PROCESS_MEMORY_COUNTERS_EX)`. `PeakWorkingSetSize` and `WorkingSetSize` are reported in bytes and are named as working-set metrics, not Linux RSS. One opened worker handle is retained through the post-exit final query and closed once afterward. A final successful PSAPI peak counter is treated as a complete lifetime measurement; if final measurement fails, the last observed value remains available but `memory_measurement_status` is `partial`, `peak_working_set_is_lifetime_complete` is false, and the error is recorded. With no successful sample, the measurement is `unavailable` and the value remains null. The approved cap may be supplied unchanged as `memory_cap_bytes`; system-wide available memory is never substituted.

The serialized cap-monitoring status is explicit: `not_configured` when no cap was requested, `enforced` only when monitoring and the final measurement completed without errors or breach, `exceeded` when an observed peak crossed the cap, and `incomplete` whenever cap monitoring could not be established or was interrupted. `memory_cap_exceeded` is null for incomplete monitoring; it is never set to false without a complete, error-free capped measurement. A capped sampling failure initiates bounded termination and cleanup attempts, preserves the exit code if obtainable, and reports `worker_exit_status=telemetry_failure`; the child can remain unresolved if process-control operations fail. Every sampling failure is retained with a stage and timestamp, including errors after earlier successful samples; a retained partial peak and the latest error can coexist. Polling interval limits how quickly an exceedance is acted upon, so brief overshoot is possible.

Unexpected supervisor exceptions are stored separately in `supervisor_exception`; termination, wait, kill, and exit-code recovery problems are listed in `cleanup_errors`. Cleanup first checks whether the worker has exited, requests termination if it is still running, waits for the configured grace period, and then uses kill plus a bounded wait as a fallback. Worker ownership is explicit rather than a `Popen` context manager, so context exit cannot introduce an implicit indefinite wait. If the OS/API prevents cleanup, the supervisor returns a truthful unresolved result; missing exit status remains null.

For a very short-lived worker, `OpenProcess` can lose the race with process exit. With a configured cap, this fails closed: bounded termination/reaping is attempted and the cap status remains incomplete; if termination cannot be confirmed, the worker is reported unresolved. Without a cap, the worker may proceed, while its memory measurement remains unavailable with the API error recorded. Generic Windows `TerminateProcess` calls can choose arbitrary exit codes, so Windows does not generally reveal who initiated termination; only known termination signatures are classified as external. Other nonzero codes remain `nonzero_exit` rather than being guessed as external. The final-after-exit PSAPI behavior is implemented and exercised with mocked API structures; this synthetic suite does not claim an integration test against a real benchmark worker.

The helper is not connected to a checked-in P2-BENCH runner because no such runner exists in the repository. A future explicitly authorized experiment wrapper can call it. No real experiment command was launched in this task.

## Synthetic tests

Added `tests/general_clustering/test_p2_bench_process_telemetry.py`. The tests use tiny Python child commands, synthetic session readers, and mocked Windows API functions/structures only. They cover capped initialization fail-closed behavior, initial and later sample failures, worker termination/reaping and exit-code retention, final measurements and partial peaks, cap breach handling, all serialized cap statuses, unavailable uncapped telemetry, API field extraction, retained/closed handles, separate PIDs, old monitor aliases, timeout, nonzero exit, supervisor polling failure, unexpected callback exceptions, termination failure reporting, and kill fallback. A delayed synthetic launch plus initial monitoring setup verifies timeout accounting begins before both. No test reads project data or imports/calls an estimator.

Command:

```powershell
.\.venv_kprototypes\Scripts\python.exe -m pytest -v --basetemp ".tmp\p2bench_telemetry_basetemp" tests/general_clustering/test_p2_bench_process_telemetry.py
```

Result after the fail-closed and exception-safe cleanup remediations, before final lifecycle hardening: **25 passed, 0 failed, 0 skipped** (exit code 0; Python 3.11.9, Windows). The final hardening run is recorded below.

## Final lifecycle hardening — bounded unresolved cleanup

The final lifecycle correction removes the remaining unbounded-wait path. `supervise_process()` now owns the returned public `subprocess.Popen` object explicitly and never enters or exits its context manager. `_terminate_and_reap()` checks status before termination, requests `terminate()` only when polling confirms the child is running, performs the configured grace wait, then attempts `kill()` and performs a second bounded wait. If that does not confirm exit, it makes a final nonblocking status check. No `wait()` call in this cleanup path is unbounded.

`ProcessTelemetry.worker_reaped` and `worker_cleanup_status` distinguish a confirmed reap (`True` / `reaped`) from a known-running child (`False` / `running_unresolved`) and an indeterminate state (`None` / `state_unknown`). `termination_requested` is true only when `terminate()` or `kill()` returns successfully, indicating that a request was submitted; it is not evidence that termination succeeded. If both calls fail, it remains false. `worker_exit_code` remains null until a valid process return code is observed. Termination, grace-wait, kill, final-wait and status-check failures are retained as separate `cleanup_errors`; the initiating exception remains in `supervisor_exception`.

The retained memory session remains open through the last possible measurement attempt and closes afterward. `final_memory_sample_stage` is `final` only after exit is confirmed and `unresolved_final` otherwise. An unresolved child's sample is not represented as a post-exit lifetime measurement: `peak_working_set_is_lifetime_complete` remains false and cap monitoring remains `incomplete` unless a breach was actually observed. A last successful partial peak can coexist with the latest sampling error. A failed `CloseHandle` remains a sampling/cleanup diagnostic; the session is idempotent and does not retry an ambiguous handle close.

Invalid non-null polling values are recorded as status-check errors and are not treated as either an exit code or proof of a running process. The supervisor uses a public zero-time `wait(timeout=0)` only as a bounded status fallback. The timeout deadline continues to start at supervisor entry and includes reader setup, process launch, initial monitoring setup and worker execution.

Added synthetic coverage for terminate-plus-kill failure returning without blocking, an independent exit racing with failed kill, successful kill followed by bounded wait, prevention of `Popen.__exit__` use, unresolved-worker memory sampling/handle order, and preserved original callback errors. Existing timeout, exception, code-preservation and telemetry cases remain. No test was removed; the prior timeout-null-code assertion was tightened to require explicit unresolved cleanup state.

Final targeted command:

```powershell
.\.venv_kprototypes\Scripts\python.exe -m pytest -v --basetemp ".tmp\p2bench_telemetry_basetemp" tests/general_clustering/test_p2_bench_process_telemetry.py
```

Result after the launch-failure classification correction: **32 passed, 0 failed, 0 skipped** (exit code 0; Python 3.11.9, Windows). The synthetic Popen launch failure preserves `launch_failure`, null PID/exit code, `not_started` cleanup, and the original `OSError`; post-launch supervision errors remain `telemetry_failure`. The terminate-and-kill double-failure test returned within its bounded test guard, preserved a null exit code and the original callback exception, reported `worker_reaped=False`, and kept `termination_requested=False` because neither request succeeded. Tests also verify that successful kill or terminate submission sets the flag. The timeout regression passed. A deterministic case confirms that when initial cleanup status is inconclusive but a post-cleanup check observes the actual exit code, `worker_reaped` becomes true and the status becomes `timeout`, while `worker_timed_out` remains true. Genuine `telemetry_failure` and `memory_cap_exceeded` statuses are not overwritten.

The operating system may refuse both termination and kill, or may prevent status queries. This utility cannot guarantee that every child can be forcibly terminated; it returns promptly with unresolved state and diagnostics rather than claiming cleanup succeeded. In such a case, the child may remain alive after the supervisor returns.

## Remaining limitations

- The original supervisor source is unavailable, so the precise defect behind its null exit status and invalid memory value cannot be diagnosed. The saved note is the limit of available evidence.
- The new utility is a future-use supervisor, not an integration into a pre-existing benchmark runner.
- Windows PSAPI peak working set is a Windows working-set measurement; it is not labeled RSS. Sampling and short-lived-process access limitations are preserved in the returned telemetry.
- Arbitrary external Windows termination cannot always be distinguished from an application-selected nonzero exit code without a stronger platform-specific supervision mechanism.
- The prior benchmark remains unchanged: one 10,000-row Discovery fit, `k=4`, Cao, `n_init=1`, `max_iter=10`, gamma `0.4635532314231486`; the iteration ceiling was reached, while peak process memory and supervisor exit status remain unavailable.

## Final boundary

No benchmark was rerun. No model was fitted, predicted, or deserialized. No Validation or Holdout information was accessed. No package was installed. No files were staged or committed.
