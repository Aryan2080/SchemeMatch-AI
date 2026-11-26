# SchemeMatch Phase 4.2 — Windows Process-Tree Memory Supervision Correction

**Date:** 2026-11-26  
**Environment:** Windows (`win32`), Python `3.11.9` (`D:\Unsupervised\.venv_kprototypes\Scripts\python.exe` -> `D:\Tools\Python3119\python.exe`), `pytest 8.3.3`  
**Status:** Supervision defect corrected and verified on Windows with synthetic subprocesses and full P2 regression suite (`245 passed in 35.83s`). **No K-Prototypes or P2-PILOT run was executed.**

---

## 1. Original Defect & Forensic Evidence

- **`[VERIFIED ON WINDOWS]`** The configured worker executable `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe` is a Windows virtual-environment launcher that spawns the actual Python interpreter (`D:\Tools\Python3119\python.exe`) as a child process.
- **`[VERIFIED ON WINDOWS]`** Prior to this correction, `supervise_process` in `src/schememmatch/process_telemetry.py` opened only `worker.pid` (the launcher PID) via `WindowsProcessMemoryReader.open_pid(worker_pid)` and polled `GetProcessMemoryInfo` on that single handle. Consequently, the prior Phase 4.1 staging runs reported ~4.34 MB peak working set for the launcher while the child estimator's real memory consumption went unmeasured.

---

## 2. Root Cause

1. **Single-PID Polling:** `supervise_process` did not create a Windows Job Object or enumerate descendant PIDs.
2. **Launcher-Only Termination:** `_terminate_and_reap` called `worker.terminate()` / `worker.kill()` on the launcher `Popen` handle only, without atomic process-tree termination.

---

## 3. Selected Supervision Architecture (`[IMPLEMENTED]` & `[VERIFIED ON WINDOWS]`)

We implemented a **Windows Job Object + Retained PSAPI Process-Tree Session** (`WindowsJobObject` + `WindowsProcessTreeSession`) in `src/schememmatch/process_telemetry.py`:

- **Pre-Launch Job Creation:** Before launching `subprocess.Popen`, `supervise_process` creates an unnamed Windows Job Object via `CreateJobObjectW(None, None)` when running natively on Windows (`platform == "win32"`, `popen_factory is subprocess.Popen`, and `WindowsProcessMemoryReader._is_native_windows_api is True`).
- **Atomic Kernel Containment & Startup-Race Mitigation:** Immediately after `Popen` returns, `worker._handle` is assigned to the Job Object via `AssignProcessToJobObject`, followed immediately by `assign_existing_descendants(worker_pid)` via `CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS)` to capture any child spawned in the microseconds between `CreateProcess` and `AssignProcessToJobObject`. All subsequent children/grandchildren inherit Job Object membership atomically at `CreateProcess` time.
- **Defense-in-Depth Memory Enforcement:**
  - **Kernel Backstop (`JOB_OBJECT_LIMIT_JOB_MEMORY`):** Set to `memory_cap_bytes + max(64 MiB, 10% of memory_cap_bytes)` alongside `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. Using `JOB_OBJECT_LIMIT_JOB_MEMORY` (rather than `JOB_OBJECT_LIMIT_PROCESS_MEMORY`) caps aggregate commit across the entire process tree, while the headroom ensures the supervisor's working-set poller catches `peak_working_set_bytes > memory_cap_bytes` cleanly and executes the documented `memory_cap_exceeded` stop procedure rather than an abrupt `MemoryError` inside Python.
  - **Process-Tree Working-Set Polling:** On `initial`, `periodic`, and `final` samples, `WindowsProcessTreeSession.sample()` queries `JobObjectBasicProcessIdList`, retains one `WindowsProcessMemorySession` handle per observed PID (so exited children retain their cumulative `PeakWorkingSetSize`), queries `QueryFullProcessImageNameW` for executable paths, queries `JobObjectExtendedLimitInformation` (`PeakJobMemoryUsed`) and `JobObjectBasicAccountingInformation` (`TotalProcesses`, `ActiveProcesses`), and sums per-process peaks (`peak_working_set_bytes`) and live working sets (`current_working_set_bytes`).

---

## 4. Windows API Implementation Details (`[IMPLEMENTED]`)

- **Job Object APIs (`kernel32.dll`):** `CreateJobObjectW`, `SetInformationJobObject` (`JobObjectExtendedLimitInformation = 9`), `QueryInformationJobObject` (`JobObjectBasicAccountingInformation = 1`, `JobObjectBasicProcessIdList = 3`, `JobObjectExtendedLimitInformation = 9`), `AssignProcessToJobObject`, `TerminateJobObject`, `CloseHandle`.
- **Process Enumeration & Paths:** `CreateToolhelp32Snapshot`, `Process32FirstW`, `Process32NextW`, `QueryFullProcessImageNameW`.
- **64-bit Struct Alignment Verified:** `JOBOBJECT_EXTENDED_LIMIT_INFORMATION` (`144` bytes) and `JOBOBJECT_BASIC_ACCOUNTING_INFORMATION` (`48` bytes).

---

## 5. Memory Enforcement Behavior (`[TESTED]` & `[VERIFIED ON WINDOWS]`)

- When `peak_working_set_bytes > memory_cap_bytes`, `supervise_process` sets `cap_breached = True`, `termination_reason = "memory_cap_exceeded"`, calls `job_obj.terminate(1)` (`TerminateJobObject`) to terminate the **entire process tree** atomically, reaps the launcher via `_terminate_and_reap`, verifies `job_active_processes == 0`, takes a `final` sample before closing handles, and records `memory_cap_status = "exceeded"`, `memory_cap_exceeded = True`, and `worker_exit_status = "memory_cap_exceeded"`.
- **Fail-Closed Missing Telemetry:** If `CreateJobObjectW`, `SetInformationJobObject`, `AssignProcessToJobObject`, or any live PID's `open_pid()`/`sample()` fails, `supervise_process` fails closed (`memory_cap_status = "incomplete"`, `worker_exit_status = "telemetry_failure"`), blocking publication.

---

## 6. Process-Tree Telemetry Design (`[IMPLEMENTED]`)

`ProcessTelemetry` preserves all historical fields and adds:
- `actual_worker_pid` (`int | None`) & `descendant_pids` (`list[int] | None`)
- `process_executable_paths` (`dict[str, str] | None`)
- `observed_process_peaks_bytes` (`dict[str, int] | None`)
- `job_object_enforced` (`bool`)
- `job_peak_memory_bytes` (`int | None`) — kernel `PeakJobMemoryUsed`
- `job_total_processes` & `job_active_processes` (`int | None`)
- `process_tree_telemetry_complete` (`bool | None`)
- `unobserved_short_lived_process_count` (`int | None`) — explicit count of transient helpers (e.g. `joblib`/OS probes) that exited between poll ticks, never silently zeroed
- `termination_reason` (`str | None`) & `last_tree_sample_utc` (`str | None`)

---

## 7. Tests Executed and Results (`[TESTED]` & `[VERIFIED ON WINDOWS]`)

All 9 tests in [test_p2_process_tree_supervision.py](file:///D:/Unsupervised/tests/general_clustering/test_p2_process_tree_supervision.py) passed (`9 passed in 3.43s`) using `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe`:
1. `test_01_launcher_starts_actual_python_child_and_both_observed` — PASSED (verified launcher PID != child PID, both executable paths recorded).
2. `test_02_and_03_child_allocates_memory_while_launcher_stays_small` — PASSED (launcher `< 15 MiB`, child `>= 40 MiB`, `peak_working_set_bytes >= 40 MiB`).
3. `test_04_aggregate_memory_includes_grandchild_descendant` — PASSED (parent + grandchild aggregate `>= 50 MiB`).
4. `test_05_delayed_child_created_after_startup_is_monitored` — PASSED (child spawned 0.25s post-launch automatically inherited and measured `>= 25 MiB`).
5. `test_06_memory_threshold_breach_triggers_stop_procedure` — PASSED (25 MiB cap breached by 55 MiB child -> `memory_cap_exceeded`, `termination_requested=True`, `worker_reaped=True`).
6. `test_07_worker_exit_codes_detected_correctly` — PASSED (`0` -> `success`, `7` -> `nonzero_exit`).
7. `test_08_child_and_descendant_termination_and_cleanup_verified` — PASSED (timeout triggered `TerminateJobObject`, `job_active_processes == 0`, grandchild PID confirmed dead via `GetExitCodeProcess`).
8. `test_09_missing_telemetry_blocks_successful_supervision` — PASSED (failing reader -> `memory_cap_status == "incomplete"`, `worker_exit_status == "telemetry_failure"`).
9. `test_10_process_creation_and_windows_api_failures_handled_safely` — PASSED (missing executable -> `launch_failure`; failing Job Object creation -> `telemetry_failure`, `worker_pid is None`).

---

## 8. Regression Results (`[TESTED]` & `[VERIFIED ON WINDOWS]`)

Ran the full P2 regression + supervision suite after the final edit:
```text
D:\Unsupervised\.venv_kprototypes\Scripts\python.exe -m pytest tests\general_clustering\test_p2_bench_process_telemetry.py tests\general_clustering\test_p2_bench_runner.py tests\general_clustering\test_p2_six_run_manifest_audit.py tests\general_clustering\test_p2_process_tree_supervision.py -q
-> 245 passed in 35.83s
```
This includes `test_synthetic_six_run_end_to_end_uses_coordinator_worker_cli_supervisor_and_publisher`, which executed the full coordinator + worker CLI + Windows Job Object supervisor + manifest auditor end-to-end on synthetic rows (`published=True`).

---

## 9. Known Limitations

- **`[VERIFIED ON WINDOWS]` Transient `<250ms` Helper Processes:** During `stage4b_p2_bench_worker.py` startup, library/OS probing can spawn a short-lived helper that exits between `0.25s` poll ticks (`job_total_processes > len(sessions)`). While its PSAPI working set cannot be sampled after exit, it remains kernel-constrained by `JOB_OBJECT_LIMIT_JOB_MEMORY`, its commit is included in `job_peak_memory_bytes`, and `unobserved_short_lived_process_count` is explicitly recorded.
- **`[NOT VERIFIED]` Real-Data 6 GiB P2-PILOT Run:** Per task restrictions, no real-data K-Prototypes fit was executed.

---

## 10. Independent Readiness Decision

**`GO FOR FRESH PREFLIGHT`**

The Windows Job Object + PSAPI process-tree supervision implementation is complete, tested deterministically on Windows (`9/9` new process-tree tests + `245/245` full P2 regression tests passing), and verified against the exact `.venv_kprototypes` launcher-to-interpreter hierarchy. Owner authorization and a fresh resource preflight are still required before executing any P2-PILOT run.
