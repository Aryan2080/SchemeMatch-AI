# P2 System-Memory Supervisor Integration Design v1

**Status:** Proposed design only; no implementation integration in this task.  
**Execution boundary:** No worker was launched and no project data was accessed.

## Current architecture findings

- `src/schememmatch/process_telemetry.py::WindowsSystemMemoryReader.read()` obtains system-wide physical totals, available bytes and physical load from `GlobalMemoryStatusEx`, and system commit pages/limit from PSAPI `GetPerformanceInfo`. It converts commit pages using the API's page size and returns a timestamped system-scoped result. `evaluate_system_memory_reading()` validates UTC timestamp freshness, counter consistency and caller-supplied available-memory and commit thresholds. This reader/evaluator is currently standalone.
- `WindowsProcessMemoryReader.open_pid()` and `WindowsProcessMemorySession.sample()` use `OpenProcess` and `GetProcessMemoryInfo(PROCESS_MEMORY_COUNTERS_EX)` for the worker process's current and peak working set. These values are process-scoped and must not be conflated with system availability or commit.
- `supervise_process()` in `process_telemetry.py` currently samples worker working set initially, periodically, and after exit. A working-set cap breach calls the existing bounded `_terminate_and_reap()` path. Capped telemetry failures also trigger cleanup; unresolved cleanup is represented explicitly. The total timeout starts at supervisor entry and is distinct from memory-limit events.
- `src/schememmatch/p2_bench.py::invoke_supervised_worker()` is the single parent call-through to `supervise_process()`. `process_run_state()` requires successful exit, enforced memory monitoring, and confirmed reaping before worker output can pass to result validation. `execute_selected_run()` records supervision metadata and only publishes validated staging output. The current config carries the 6 GiB worker working-set cap, 1,800-second timeout, 20% available-RAM floor, and serial worker limit; this design does not change them.
- `tests/general_clustering/test_system_memory_telemetry.py` injects mocked Windows API functions and deterministic clocks. `test_p2_bench_process_telemetry.py` uses synthetic child processes and fake process-memory readers. Runner-state tests verify that incomplete telemetry, cap breaches and unresolved cleanup prevent successful publication.

## Proposed integration sequence

1. Add an injectable `system_memory_reader` (or factory) and policy thresholds to `supervise_process()` while preserving its existing worker-memory reader, timeout and cap parameters. Production Windows execution should create `WindowsSystemMemoryReader`; tests should inject a fake reader.
2. Sample system telemetry immediately before process launch, then at the existing supervisor polling cadence (default 0.25 seconds). Do not reuse an earlier reading if the current read or validation fails. Store each result with its UTC observation timestamp, status, measured values, and evaluator decision.
3. Use monotonic time for elapsed freshness within the loop: capture the monotonic instant immediately after each read and reject if age at evaluation exceeds the configured freshness interval. Keep the reader's UTC timestamp for audit records. UTC remains useful for chronology, but wall-clock adjustments must not govern in-process elapsed age.
4. Evaluate physical pressure and commit pressure independently. Physical policy uses `available_physical_bytes / total_physical_bytes`; commit policy uses `system_commit_bytes / system_commit_limit_bytes`. Keep `physical_memory_load_percent` as corroborating telemetry, not as a replacement for available bytes. Do not combine these signals into worker working-set cap semantics.
5. Append every observation (including unavailable/invalid results and reader exceptions) to a `system_memory_samples` collection. Add explicit `system_memory_status`, `system_memory_termination_reason`, and latest error fields to `ProcessTelemetry`; preserve existing `memory_cap_status` for the worker cap to avoid semantic collision. Add compatibility-safe serialized fields rather than repurposing old fields.
6. If a configured system-memory threshold is crossed, record a deterministic reason (`system_available_memory_pressure` or `system_commit_pressure`) and use the same bounded termination/reap helper. If thresholds are simultaneously crossed, record both observations and select a stable primary termination reason (proposed precedence: worker working-set breach, then system commit pressure, then available-memory pressure), without discarding secondary violations.
7. If system telemetry is missing, invalid, stale, or raises, fail closed for a run that requires system monitoring: mark monitoring incomplete, terminate through bounded cleanup, and prohibit successful publication. Do not claim a threshold was respected. An unresolved child remains an unresolved process even if a termination request was submitted.
8. On normal worker exit, retain current final worker-memory sample and handle-close behavior. System telemetry's final sample should be labeled separately and not imply a process-lifetime maximum. A failed final system read makes system monitoring incomplete.
9. Extend `process_run_state()` to require the system-memory status to be complete and within policy before returning `worker_succeeded_fit_result_required`. Keep the full sample history and cleanup details in supervision/run metadata.

## Threshold policy

The following parameters are approved design inputs for the next implementation task. They do not authorize P2-PILOT execution.

| Signal | Approved threshold | Evaluation and action |
|---|---:|---|
| Available physical memory | Minimum 20% of total physical RAM | Preflight must refuse launch below 20%. During execution, a confirmed reading below 20% initiates the worker stop procedure. |
| System commit utilization warning | 85% | Report warning when utilization is at or above 85%. This is independent of available physical memory. |
| System commit utilization hard stop | 90% | At or above 90%, initiate the worker stop procedure. Evaluate independently of physical-memory availability. |
| Worker working set | Existing configured 6 GiB cap | Preserve as a separate worker-process constraint; a breach independently initiates the existing bounded stop procedure. |

The system commit thresholds must not be combined with physical availability into a single score. Invalid, unavailable, incomplete, or stale system telemetry fails closed. A confirmed hard-threshold breach is acted on immediately: it is not averaged away and does not require consecutive breach samples. Warning and recovery notifications may use hysteresis, but hysteresis must never delay safety termination. Physical load percentage may be logged as corroborating evidence; it is not a substitute for the 20% available-memory rule. The existing 1,800-second timeout remains independent.

System-wide available memory and commit capacity describe different constraints. Available physical memory is not worker-specific. Commit usage/limit describes system commit charge and limit; the PSAPI counters are page counts converted to bytes. Worker working set describes resident pages attributed to the worker. None alone predicts whether a workload will finish.

System-wide available memory and commit capacity describe different constraints. Available physical memory is not worker-specific. Commit usage/limit describes system commit charge and limit; the PSAPI counters are page counts converted to bytes. Worker working set describes resident pages attributed to the worker. None alone predicts whether a workload will finish.

## Freshness and cadence

During the live loop, use monotonic read-start/read-completion instants to establish age and sampling latency. UTC is retained for audit chronology and can be validated for sensible timestamps, but it must not be the sole freshness clock. Poll at the existing cadence initially to avoid adding an unreviewed interval; measure API latency in tests. If API latency is material, a dedicated configurable cadence may be proposed, but it must not permit readings to be carried forward after a failed poll.

## Failure and termination semantics

| Condition | Proposed state | Action |
|---|---|---|
| Valid system reading within both thresholds | `within_thresholds` | Continue; retain timestamped record. |
| Available RAM below configured floor | `physical_pressure` | Record breach and invoke bounded cleanup. |
| Commit utilization over approved limit | `commit_pressure` | Record breach and invoke bounded cleanup. |
| Both thresholds breached | `multiple_pressure_conditions` | Record both; bounded cleanup once. |
| API exception, invalid counters, stale timestamp, or absent telemetry | `incomplete` | Do not reuse stale data; bounded cleanup and prohibit publication. |
| Termination/kill cannot confirm exit | pressure/failure reason plus `worker_cleanup_status=running_unresolved` or `state_unknown` | Preserve null/actual exit code accurately; never report reaped or successful publication. |
| Supervisor timeout | existing timeout status and flag | Keep distinct from resource-pressure reasons; retain bounded cleanup semantics. |

System-pressure termination is cooperative only at the supervisor polling boundary. It cannot guarantee an instantaneous response; the process may consume resources between polls, and Windows/API scheduling may delay observation and termination.

## Synthetic test matrix

All tests use injected readers, fake clocks/monotonic counters, and synthetic child processes or mocked Popen objects. They must never invoke the benchmark worker or load project data.

| Scenario | Expected assertion |
|---|---|
| Healthy system memory throughout | Multiple fresh samples recorded; system status within policy; existing worker cap and timeout fields unchanged. |
| Physical-memory threshold boundaries | At 20% is allowed by the stated below-threshold rule; immediately below 20% initiates bounded stop; immediately above 20% continues if other controls pass. |
| Commit warning boundary | Immediately below 85% has no warning; exactly 85% and immediately above produce warning without termination unless hard-stop or another limit is met. |
| Commit hard-stop boundaries | Immediately below 90% does not hard-stop; exactly 90% and immediately above initiate bounded stop, independently of physical availability. |
| Physical-memory pressure | Current reading recorded, physical reason explicit, bounded cleanup attempted, publication state disallowed. |
| Commit-pressure breach | Commit values/utilization recorded and distinct from physical pressure and worker working set. |
| Invalid/unavailable system telemetry | Error and sample status recorded; no last-good substitution; monitoring incomplete and cleanup attempted. |
| Stale system telemetry | Stale sample rejected using monotonic elapsed time; no reuse; cleanup attempted. |
| Reader exception | Exception included as a timestamped failed observation; fail-closed status. |
| Worker working-set cap breach | Existing worker-cap reason and result fields remain unchanged; system status remains separately represented. |
| Simultaneous system and worker pressure | All breaches retained; deterministic primary reason; exactly one cleanup sequence. |
| Termination timeout and cleanup failure | Bounded waits only; unresolved worker state remains explicit; no false success/publication. |
| Synthetic-only boundary | Test doubles assert no project paths read and no real benchmark worker command launched. |

## Risks and remaining limitations

1. **System-wide thresholds may be sensitive to unrelated processes.** Record every system observation so pressure from unrelated processes is distinguishable from a worker-cap breach.
2. **Windows APIs are snapshots, not reservations.** `GlobalMemoryStatusEx` and `GetPerformanceInfo` can change immediately after measurement. Commit page counters can differ from physical availability; neither gives workload-specific headroom.
3. **Polling has a detection gap.** A short-lived pressure spike between polls may not be observed. More frequent polling adds overhead and should be validated with mocked latency plus later operational review.
4. **Bounded termination cannot guarantee process death.** OS failures can leave cleanup unresolved; publication must remain blocked.
5. **No pilot memory profile exists.** Integration improves monitoring, not proof that the six-run pilot will finish within the unchanged 6 GiB cap or 1,800-second timeout.
6. **Schema compatibility:** adding telemetry fields affects `ProcessTelemetry.to_dict()`, supervision JSON and run manifests. Tests should confirm legacy worker-memory fields remain intact and new system fields are additive.

## Recommended implementation order

1. Implement the approved 20% available-physical-memory preflight and in-run stop policy, the 85% commit warning, and the immediate 90% hard stop as independently evaluated controls.
2. Add monotonic freshness plumbing and a typed system-sample record with explicit statuses.
3. Integrate one system sample at each supervision polling point, leaving process cleanup code centralized in `_terminate_and_reap()`.
4. Add failure/pressure reasons and require complete in-policy system monitoring in `process_run_state()` before publication.
5. Run only synthetic telemetry, supervisor, and runner-state tests. Then conduct a fresh code review before any execution authorization.

## Recommendation

**READY for a separate implementation task using the approved design parameters above.** This is design approval only, not authorization to execute P2-PILOT. No worker was launched, no project data or sample artifact was accessed, no gamma was calculated, and no estimator was run.
