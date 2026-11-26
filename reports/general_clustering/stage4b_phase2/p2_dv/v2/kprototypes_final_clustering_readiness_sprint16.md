# SchemeMatch — Final Clustering Readiness (Sprint 16)

**Decision: `BLOCKED`**

The fresh system telemetry fails the required physical-memory gate: only 15.405% of physical RAM was available, below the 20% minimum. Commit utilization was 84.413%, below the strict 85% launch threshold, but that does not override the physical-memory failure. The combined synthetic regression suite also remains unresolved: the most recent recorded combined runs had one PyArrow allocation failure each. Sprint 16 did not rerun those tests because doing so under the current memory pressure would be unsafe and would not establish stability.

No real coordinator, worker, Discovery feature-row load, gamma calculation, estimator initialization, K-Prototypes fit, or publication was performed. No source/test/configuration changes were made. This report is the sole Sprint 16 addition.

## 1. Repository preservation

Initial and final observed repository identity:

- Branch: `master`
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- Staged changes: none
- Existing tracked modifications: `scripts/execute_aggregations.py`, `scripts/experiments/general_clustering/build_numerical_matrices.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Existing untracked files/directories were preserved. They include the existing P2-DV v2 reports and artifacts, P2-BENCH source/tests, configuration and prior reports. No pre-existing path was removed or overwritten.

The configured runs directory contained and continues to contain these staging directories:

- `.stage4b_p2_pilot_core6_v1.six-run-staging-0gs49c5r`
- `.stage4b_p2_pilot_core6_v1.six-run-staging-85u2fa52`
- `.stage4b_p2_pilot_core6_v1.six-run-staging-s72aa30w`

The final experiment destination was absent at inspection. No active Python/Pythonw process was found by the read-only process inspection. No staging directory was opened for modification, resumed, or removed. Git emitted a permission warning for the user-level global ignore file; repository status was still collected.

## 2. Fresh Windows resource diagnostics

Observation time: **2026-11-24 12:24:11.037 UTC**. Telemetry was read with the intended project interpreter and existing `WindowsSystemMemoryReader`/policy evaluator. The reading was complete and fresh at collection.

| Metric | Observation | Policy result |
|---|---:|---|
| Total physical RAM | 16,803,053,568 bytes (15.65 GiB) | Informational |
| Available physical RAM | 2,588,545,024 bytes (2.41 GiB) | **Fail: 15.405%, below 20%** |
| Physical memory load | 84% | Consistent with low available RAM |
| System commit used | 15,653,220,352 bytes | Informational |
| System commit limit | 18,543,599,616 bytes | Informational |
| Commit utilization | 84.413% | Below 85% launch threshold; close to warning boundary |
| D: total capacity | 170,007,719,936 bytes (158.3 GiB) | Informational |
| D: available | 12,636,274,688 bytes (11.77 GiB) | Sufficiency unverified |
| Worker working-set cap | 6 GiB | Existing policy, unchanged |
| Worker timeout | 1,800 seconds | Existing policy, unchanged |

The last Sprint 15 report recorded 24.74% available physical RAM and 88.21% commit utilization. Those are historical observations; the current reading supersedes them for this assessment. Current commit is below the strict launch threshold, but current available RAM is below its independent floor.

### Process pressure observations

Read-only `Get-Process` output showed substantial working sets among several interactive applications: Memory Compression about 1,219 MiB; Chrome about 495 MiB; Claude about 389 MiB; ChatGPT about 370 MiB; Code processes about 358, 321, and 224 MiB; Explorer about 336 MiB; MsMpEng about 338 MiB; Codex about 265 MiB; and OmenCommandCenterBackground about 212 MiB. These observations identify possible places for the owner to review, but do not establish causation or imply that any process should be terminated. A targeted CIM process query did not provide process-level private/commit attribution, so the cause of system commit usage is not established.

**Owner action required:** save work, close applications and browser tabs that are not needed (for example, redundant browser, chat, or IDE sessions), or restart Windows. Do not terminate unknown processes. After that action, request a fresh telemetry collection. No memory was freed by this sprint.

## 3. Combined synthetic test failure investigation

### Recorded failure evidence

Sprint 15 recorded two combined-suite executions with **315 passed, 1 failed**. The failure was a synthetic end-to-end child process raising `pyarrow.lib.ArrowMemoryError: malloc of size 1024 failed` while writing the tiny synthetic assignment Parquet file. The failing test passed when run independently. The exact combined command was:

```powershell
& '.\.venv_kprototypes\Scripts\python.exe' -m pytest -q --tb=short `
  tests/general_clustering/test_p2_bench_runner.py `
  tests/general_clustering/test_p2_bench_process_telemetry.py `
  tests/general_clustering/test_system_memory_telemetry.py `
  tests/general_clustering/test_kprototypes_synthetic_component.py `
  tests/general_clustering/test_p2_six_run_manifest_audit.py `
  tests/general_clustering/test_p2_execution_source_identity.py
```

The isolated end-to-end test passed; its exact count is not asserted here because the Sprint 15 report's combined result is the relevant stability evidence. Sprint 16 did **not** execute the focused or combined test commands. Current RAM is below policy, and repeating memory-allocating subprocess tests now could add pressure. There is no new pass claim for the current worktree.

### Root-cause status

**Confirmed:** PyArrow could not allocate a 1,024-byte buffer in a synthetic child during the combined run; the same end-to-end test passed in isolation. The host now has only 2.41 GiB / 15.405% available physical RAM, which independently fails the experiment gate.

**Not established:** Whether host pressure caused that specific earlier allocation failure. Sprint 15 did not capture a contemporaneous resource sample at the exact allocation failure. The failure is consistent with resource pressure but correlation is not proof.

**Source/test review:** the relevant test command is sequential (no parallel-xdist option); the E2E path uses temporary synthetic inputs/outputs and the existing supervisor waits for and reaps child processes. No demonstrated leaked worker or deterministic test-state defect was established from the source review. The end-to-end synthetic child uses PyArrow to write assignment output, so its 1 KiB allocation is a real operation rather than a mocked write. Telemetry records system samples periodically during supervision (`src/schememmatch/process_telemetry.py`, `supervise_process`, default process polling interval 0.25 seconds); recorded sample-array size depends on elapsed worker time. These observations do not prove that no resource retention exists.

No test-harness or production change is justified on this evidence. The instability must be retested after the owner reduces resource pressure: run the failing E2E test, relevant subprocess/telemetry tests, then the exact combined suite twice in separate invocations. Record contemporaneous system telemetry if the failure recurs. Do not weaken assertions or replace the Parquet write to make the suite green.

## 4. Workload memory analysis

This is a static allocation estimate, not a measured peak. No Discovery rows were read.

Known dimensions from the frozen contract are 463,255 rows, 6 numerical float64 features, 5 nominal categorical features, and a 20,000-row estimator sample. The worker first loads and validates the full mixed frame, calculates gamma over the full Discovery numerical matrix, then extracts the sample.

| Allocation | Approximate lower bound / estimate | Evidence and caveat |
|---|---:|---|
| Full numeric backing (`463,255 × 6 × 8`) | 22,236,240 bytes (21.2 MiB) | Arithmetic lower bound for float64 values only |
| Five categorical object-pointer slots (`463,255 × 5 × 8`) | 18,530,200 bytes (17.7 MiB) | Pointer slots only; excludes Python string objects and allocator overhead |
| Numeric plus categorical pointer slots | 40,766,440 bytes (38.9 MiB) | Not a DataFrame or process-footprint estimate |
| 20,000-row numeric sample backing | 960,000 bytes (0.92 MiB) | Six float64 columns |
| 20,000-row categorical pointer slots | 800,000 bytes (0.76 MiB) | Excludes category strings and copies |
| Assignment IDs, two int64 values per sampled row | 320,000 bytes/run (0.305 MiB) | Uncompressed lower bound; six runs total 1.92 MB before file overhead |

`calculate_gamma_reference` in `src/schememmatch/p2_bench.py` uses the full numerical matrix and population standard deviation (`ddof=0`). A standard deviation calculation may allocate one or more numeric-sized temporary buffers; roughly another 21.2 MiB is a scale estimate, not a guaranteed upper bound. `fit_kprototypes_component` makes numeric and categorical estimator inputs, and the kmodes implementation can allocate encoded categories, distance/work arrays, labels, and centroid state. Actual pandas/Arrow conversion copies, Python categorical strings, K-Prototypes internal peak, serialization buffers, and simultaneous live objects are not bounded by these arithmetic lower bounds.

The 6 GiB worker cap is not evidence that the workload will fit. The actual full-frame process peak, runtime, and concurrent system-memory headroom remain unmeasured. No real fit was run to measure them.

## 5. Disk and output sizing

Current D: available space is 11.77 GiB. The configured output root is present and the expected final experiment directory is absent. Sprint 15 had a temporary write probe that succeeded, but this sprint performed no write probe and did not establish current writeability. The mixed input's compressed file size is not a defensible estimate of output demand.

Source inspection of the worker/coordinator output path shows per-run result material is retained under the experiment staging tree: model artifact, sampled assignments, prototypes, result JSON, run configuration/source identity/approval evidence, supervision evidence and run manifest. Six serial run directories are accumulated, then the experiment manifest is audited and the staging directory is promoted by a no-replace same-volume rename if all runs pass. Publication does not intentionally copy all run artifacts into a second tree; staging and final names refer to the same published tree after rename. Temporary serialization buffers and telemetry JSON add demand. `supervision.json` can be large because it retains periodic system samples; its size depends on elapsed duration and polling.

The assignment lower bound is small, but model serialization and supervision logs have no demonstrated representative size for a completed real run. Existing failure staging is not a completed-run sizing sample. Therefore **disk sufficiency remains unverified**; preserve a practical free-space margin and do not delete staging to manufacture space.

## 6. Frozen experiment integrity

Read-only standard-library parsing and opaque-byte hashing confirmed the current frozen metadata and file identities. No Parquet reader was used.

| Identity | Current observation | Result |
|---|---|---|
| Experiment | `stage4b_p2_pilot_core6_v1` | Match |
| Fit scope / population | DISCOVERY / 463,255 | Match |
| Sample size / method | 20,000 / `numpy_default_rng_choice_without_replacement_v1` | Match |
| Seed / bit generator / order | 20261120 / PCG64 / preserve order | Match |
| Ordered sample-position digest | `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900` | Receipt metadata matches; positions were not regenerated in Sprint 16 due to low-memory stop |
| Receipt raw-byte SHA-256 | `9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299` | Match to approved record |
| Approval reference | `ARYAN-SCHEMEMATCH-P2PILOT-APPROVAL-20261124-01` | Approval record and receipt agree |
| Mixed artifact SHA-256 | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | Match; opaque file-byte hash only |
| Category mapping SHA-256 | `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668` | Match; file-byte hash only |
| Estimator settings | k=4, Cao, n_init=1, n_jobs=1, max_iter=50 | Match |
| Gamma definition / categorical positions | Full Discovery numeric std (`ddof=0`), multipliers 0.5/1.0/2.0; `[6,7,8,9,10]` | Match |

Six canonical run digests were recomputed from the current parsed configuration, applying the same normalization used by `load_pilot_config` (gamma multiplier normalized to float before canonical dataclass serialization):

| Run ID | Seed | Gamma multiplier | Recomputed config SHA-256 |
|---|---:|---:|---|
| `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1` | 20261109 | 0.5 | `5318592b49faa64998b7440d0f4a390df68181d9b5be632c7ee41eec8ff331c3` |
| `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1` | 20261109 | 1.0 | `dd4ae7870734fcaf0f40932c8593f8ba470a6b6845e8736597eab355899d356c` |
| `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1` | 20261109 | 2.0 | `430c5f09e2c4a5d8ad24f41dc55f9612b6f96bae05dcb631bcdb4947a1fe9929` |
| `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261110_v1` | 20261110 | 0.5 | `17becf701b0c634db040f38699ddae052ff4b18c7e68a60edd24f0e585c237c5` |
| `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261110_v1` | 20261110 | 1.0 | `abe5d7aa2cf23ba9b6148f94b634e426a4edaf6ea383731860ecda83fc00a267` |
| `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261110_v1` | 20261110 | 2.0 | `24c588778b966bc18f087be80210923f3e82e751465f52f464db569ee00d22fc` |

These checks establish current metadata/file-byte agreement, not authenticated provenance, historical M2-F strict-validation lineage, or feature-value correctness.

## 7. Execution lifecycle and safeguards

Source review of `src/schemematch/p2_bench.py` and `src/schememmatch/process_telemetry.py` found the following implemented controls:

- Parent approval is read in the coordinator foreground, requires TTY input, checks the exact experiment/receipt/sample identity phrase, and fails closed on EOF or mismatch. The owner has separately verified basic native PowerShell TTY input; this sprint did not test a full coordinator session.
- Each run has a run-specific confirmation phrase bound to run ID, run-config digest, receipt raw-byte digest, and sample-position digest. The coordinator displays the worker-derived phrase; worker stdin is closed. Worker-side identity checks and one-time confirmation validation occur before `_load_discovery_inputs`.
- `execute_six_run_experiment` schedules runs serially, preserves staging on failure, prevents later runs after a failed run, audits all six run manifests, and uses no-replace final publication. Existing final-destination collision checks remain in place.
- `supervise_process` samples worker working set and system telemetry, enforces the configured 6 GiB cap, 1,800-second timeout, 20% available-RAM floor and commit warning/hard-stop thresholds, then terminates and reaps a worker on enforced failure. System-memory samples are checked before launch and periodically during execution (default polling is 0.25 seconds); commit at or above 85% marks warning and at or above 90% is a hard stop.
- There is no programmatic cross-coordinator lock. The safe operation remains one owner-operated foreground coordinator at a time; check for an existing coordinator immediately before a future separately authorized launch.
- Failed staging is not resumed automatically and must remain preserved. Hard process termination can prevent application-level failure records from being written; supervisor/reaping evidence is the fallback.

The first real worker has not passed the pre-load gate in prior incidents, and the current source checks do not prove that a real fit or publication will succeed.

## 8. Final blockers

| Blocker | Evidence | Required resolution |
|---|---|---|
| Physical-memory gate | 15.405% available, below 20% | Owner reduces memory pressure or restarts Windows; then collect fresh complete telemetry |
| Combined regression stability | Prior combined run 315 passed / 1 PyArrow allocation failure; no Sprint 16 rerun | After memory recovery, run focused failing test and exact combined suite twice; retain failures and contemporaneous telemetry |
| Real workload peak/runtime | Only static lower bounds; full Discovery frame and library internals dominate unknowns | Remains an explicit operational risk; do not infer fit from sample size or cap |
| Output demand | 11.77 GiB free; no defensible completed-run artifact size | Record limitation and retain disk margin; no staging cleanup |
| Current sample reproduction | Frozen digest and approval metadata agree, but positions were not regenerated this sprint due to low RAM | Regenerate in memory in a later authorized preflight after resource gate passes |
| Fresh writeability | Not tested in Sprint 16 | If a future preflight authorizes a harmless probe, perform it without colliding with experiment outputs |

Historical M2-F validation lineage remains an accepted, disclosed limitation for this experiment; it is not reclassified as verified.

## 9. Owner-operated command for a future authorized attempt

This command is documented only; it was **not run**. Before execution, collect a fresh passing preflight, rerun the identity checks including in-memory sample regeneration, confirm no coordinator is active and no final destination collision exists, and obtain separate owner authorization. The owner must personally enter the parent phrase and every worker phrase in the foreground terminal.

```powershell
Set-Location -LiteralPath 'D:\Unsupervised'
& '.\.venv_kprototypes\Scripts\python.exe' `
  '.\scripts\experiments\general_clustering\run_stage4b_p2_bench.py' `
  --execute `
  --config '.\configs\general_clustering\stage4b_phase2\p2_pilot_v1.json' `
  --sample-anchor-receipt-sha256 '9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299' `
  --sample-source in_memory
```

Use native foreground PowerShell/Windows Terminal only. Do not use background jobs, input redirection, pipelines, or an agent-managed PTY. Stop on EOF, mismatch, telemetry failure, resource threshold, timeout, or any artifact identity failure.

## 10. Work performed and final disposition

- Source/test changes: none.
- Tests run in Sprint 16: none; deferred because available physical RAM was below the project's minimum. Prior Sprint 15 counts and failure are reported above, not represented as a current pass.
- Project data: no feature rows read or decoded; mixed Parquet was hashed as opaque bytes only.
- Execution: no coordinator, worker, estimator, gamma computation, preflight execution path, or real experiment was run.
- Artifacts: no frozen input, report, receipt, configuration, or staging directory was modified.
- Git: no staging or commit occurred; HEAD and branch were unchanged.

**Final decision remains `BLOCKED`.** After the owner reduces unnecessary memory pressure or restarts Windows, the next step is a fresh resource observation. Continue only if available RAM is at least 20%, commit is strictly below 85%, and telemetry is complete. Then repeat the synthetic regression suite twice and perform a fresh separately authorized execution preflight. This report does not authorize real-data execution.
