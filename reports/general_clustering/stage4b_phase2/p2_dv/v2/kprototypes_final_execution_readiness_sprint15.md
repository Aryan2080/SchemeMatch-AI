# SchemeMatch — Final P2-PILOT Execution Readiness (Sprint 15)

**Decision: NOT_READY**

The owner-operated confirmation path is now guarded against non-interactive parent stdin, and the frozen identities, artifact byte hashes, sample anchor, and package pins passed the permitted checks. Do not launch the experiment yet: fresh system commit utilization was **88.21%**, above the required less-than-85% launch gate. Physical RAM passed its 20% floor, but full-workload memory and disk demand remain unmeasured. The combined synthetic regression suite also did not produce a stable all-green result under the observed host pressure.

No real coordinator, worker, Discovery feature-row load, project gamma calculation, or real-data estimator operation was performed in Sprint 15.

## 1. Scope, authorization, and preservation baseline

This sprint was limited to source and report inspection, synthetic tests, metadata and opaque-file integrity checks, in-memory sample-position regeneration, system telemetry, and an expressly authorized temporary output write probe. The write probe created one uniquely named marker file under the existing runs directory, flushed it, and removed that exact file. Verification found no remaining probe file. No real experiment execution was authorized or invoked.

Initial repository state recorded before edits:

- Branch: master
- HEAD: ff3c0fa455ef82cc821d4e6da31024228e65464b
- Tracked modifications: scripts/execute_aggregations.py, scripts/experiments/general_clustering/build_numerical_matrices.py, src/schememmatch/aggregation.py, src/schememmatch/io_utils.py, src/schememmatch/process_telemetry.py, and tests/general_clustering/test_p2_bench_process_telemetry.py.
- Numerous untracked pre-existing reports, data/configuration artifacts, source and tests were present; they were preserved. The P2-BENCH source and runner/test files were already untracked before Sprint 15.
- No staged diff was present.

Changes made by Sprint 15 are limited to the existing P2-BENCH source and synthetic test file, plus this report. Nothing was staged or committed.

## 2. Historical incident reconciliation

The five requested Sprint 10–14 reports were read and compared with current code and retained staging evidence.

| Incident/evidence | Current finding |
|---|---|
| Sprint 10 staging ...staging-s72aa30w | experiment_failure.json records run 1 as failed. Its stderr shows request_worker_operator_confirmation() raised “cancelled or did not match this run” before execute_worker() proceeds to _load_discovery_inputs(). The report’s extra-7 transcription explanation is consistent with the exact-match protocol. This was not a reason to relax digest matching. |
| Later staging ...staging-0gs49c5r | Progress remains "running" with no completed run. It has a run staging child, parent approval/config/source identity files, and empty worker stdout/stderr. There is no worker confirmation-consumption marker, worker result, or run manifest in the listed run directory. No associated Python process was found. This is stale/incomplete evidence; it does not prove that a fit started or that the coordinator exited cleanly. Preserve it. |
| Newer retained staging ...staging-85u2fa52 | Failure and progress records show EOFError at the parent approval prompt, no completed runs, and no run-specific child staging. It supports “no worker launched” for that attempt. |
| Sprint 13/14 | Synthetic six-run and terminal tests establish that the code path can be exercised with controlled input. They do not establish native-terminal reliability or real-data execution. The owner’s native PowerShell isatty() and TERMINAL-TEST result is treated as owner-reported basic-terminal evidence; it did not exercise the coordinator. |

At Sprint 15 inspection, Get-Process and the targeted Python-process query showed no running python/pythonw process. No unrelated process was terminated. All three retained staging directories remain present.

## 3. Terminal input path and correction

The supported entry point is scripts/experiments/general_clustering/run_stage4b_p2_bench.py; it imports schememmatch.p2_bench.main() and exits with its result (script lines 1–13). main() parses --execute, --config, --sample-anchor-receipt-sha256, and --sample-source in_memory, then invokes the six-run coordinator (src/schememmatch/p2_bench.py:2741–2774). Sprint 15 did not invoke this entry point with --execute.

Before this change, request_local_operator_approval() printed the experiment scope and called input() with an exact APPROVE <experiment_id> <receipt_sha256> <ordered_sample_sha256> phrase, but did not check that stdin was interactive (src/schememmatch/p2_bench.py:583–625). This allowed a non-interactive stream to reach EOF and produced an unhelpful uncaught EOFError at the approval boundary.

Sprint 15 adds a small production guard: when using the real built-in input(), the helper requires sys.stdin.isatty() is True before reading and converts EOF to a fail-closed PilotExecutionError. Exact phrase equality and approval record validation remain unchanged. The injectable input_fn remains available to synthetic tests; it is not supplied by the production coordinator. New regression tests cover non-TTY rejection without reading and EOF rejection (tests/general_clustering/test_p2_bench_runner.py:398–430).

The per-run prompt already checks sys.__stdin__.isatty(), writes the full run identity directly to sys.__stdout__, reads one line, allows only the line ending to be removed, and compares the whole phrase exactly (src/schememmatch/p2_bench.py:703–747). The worker receives stdin=subprocess.DEVNULL when inherit_stdin=False (src/schememmatch/process_telemetry.py:917–918), so the worker cannot ask for or consume owner input itself.

The coordinator writes the local parent approval and run configuration into that run’s staging directory, then asks for a separate run-specific confirmation. Only after the phrase matches does it create the one-time worker_operator_confirmation.json with exclusive creation and start the supervised worker (src/schememmatch/p2_bench.py:2208–2270). The worker independently reloads and validates the frozen config, source identity, receipt, generated sample digest, parent approval and run-bound confirmation; it creates an exclusive consumption marker before _load_discovery_inputs() (src/schememmatch/p2_bench.py:2602–2698). This preserves experiment/run/config/receipt/sample binding and replay rejection.

The two prompts are declarations, not authenticated signatures. No phrase was supplied by Codex in this sprint. The owner must personally type the displayed line at each gate. A stale/incomplete staging directory must never be resumed automatically.

## 4. Frozen configuration and six run identities

The current configuration parsed successfully and retains the exact frozen values: experiment stage4b_p2_pilot_core6_v1; DISCOVERY; population 463,255; sample 20,000; NumPy default_rng/PCG64 without replacement, seed 20261120, returned order preserved; six serial runs; k=4, Cao, n_init=1, n_jobs=1, max_iter=50; seeds 20261109/20261110 and gamma multipliers 0.5/1.0/2.0; categorical positions [6,7,8,9,10]. Each canonical run digest below was recomputed from the parsed PilotRunConfig with the current _canonical_json_bytes(asdict(run)) procedure. No digest was copied from a report.

| Run ID | Seed | Gamma multiplier | Recomputed configuration SHA-256 | Result |
|---|---:|---:|---|---|
| stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1 | 20261109 | 0.5 | 5318592b49faa64998b7440d0f4a390df68181d9b5be632c7ee41eec8ff331c3 | PASS |
| stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1 | 20261109 | 1.0 | dd4ae7870734fcaf0f40932c8593f8ba470a6b6845e8736597eab355899d356c | PASS |
| stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1 | 20261109 | 2.0 | 430c5f09e2c4a5d8ad24f41dc55f9612b6f96bae05dcb631bcdb4947a1fe9929 | PASS |
| stage4b_p2_pilot_kproto_k4_gm0p5_seed20261110_v1 | 20261110 | 0.5 | 17becf701b0c634db040f38699ddae052ff4b18c7e68a60edd24f0e585c237c5 | PASS |
| stage4b_p2_pilot_kproto_k4_gm1p0_seed20261110_v1 | 20261110 | 1.0 | abe5d7aa2cf23ba9b6148f94b634e426a4edaf6ea383731860ecda83fc00a267 | PASS |
| stage4b_p2_pilot_kproto_k4_gm2p0_seed20261110_v1 | 20261110 | 2.0 | 24c588778b966bc18f087be80210923f3e82e751465f52f464db569ee00d22fc | PASS |

The first run digest matches the expected Sprint 11 digest. All six runs bind to the same approved receipt and sample values when the coordinator constructs the exact prompt.

## 5. Artifact, sample, approval and source identity checks

These checks used only manifest/config/mapping/receipt metadata, in-memory sample positions, and bounded or raw-byte hashing. The mixed Parquet artifact was treated as opaque bytes; no Parquet reader was called.

| Item | Current result |
|---|---|
| Mixed Discovery artifact | data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet, 6,191,992 bytes. Current SHA-256 91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03, matches manifest declaration and expected value. |
| Category mapping | reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_category_mapping_v2.json, 1,723 bytes. Current SHA-256 16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668, matches manifest declaration and expected value. The existing provenance helper also parsed and structurally validated the Discovery-frozen mapping JSON. |
| Sample anchor | data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1_anchor.json, 803 bytes. Reopened and validated against raw-byte SHA-256 9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299. |
| Sample positions | Regenerated in memory with the frozen sampler; ordered SHA-256 db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900, matching the receipt and expected digest. The vector was not persisted. |
| Approval record | reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_pilot_sample_anchor_approval_record_20261124.json agrees on experiment ID, receipt digest, ordered-position digest, approval reference, and approved status. It remains a local owner-declaration record, not authenticated approval. |
| Runtime environment | Explicit .venv_kprototypes\Scripts\python.exe: Python 3.11.9; kmodes 0.12.2; NumPy 1.26.4; pandas 2.2.3; PyArrow 17.0.0; SciPy 1.15.3; scikit-learn 1.6.1; joblib 1.6.0. All expected pins match. |
| Current execution source identity | Existing build_execution_source_identity() returned source bundle d12dca8f538bed7879651c42bed7c6d33e21ec8564d44b9bde4e558817e4266e, HEAD ff3c0fa455ef82cc821d4e6da31024228e65464b, and dirty execution worktree state. This is a fingerprint, not an authenticated signature; it reflects the current modified source and configuration bytes. |

## 6. Resource and output readiness

Fresh system telemetry came from WindowsSystemMemoryReader.read() and was evaluated with the existing freshness/policy evaluator. The final reading was collected after synthetic tests at **2026-11-24 12:09:48 UTC**:

| Measurement | Value | Policy interpretation |
|---|---:|---|
| Total physical memory | 16,803,053,568 bytes (15.65 GiB) | Observation |
| Available physical memory | 4,157,534,208 bytes (3.87 GiB), 24.74% | Passes configured 20% floor |
| Physical memory load | 75% | Observation |
| System commit | 16,356,798,464 / 18,543,599,616 bytes = 88.21% | Warning band (85% to below 90%); fails this sprint’s stricter launch requirement of below 85%; below the hard-stop threshold |
| Worker working-set cap / timeout | 6 GiB / 1,800 seconds | Frozen policy; source passes both to supervisor |

An earlier reading at 12:00:09 UTC was also complete: available fraction 31.94%, commit 85.26%. The later observation is the current one for this report. The two readings show that commit pressure was above the execution gate during this review; no causal claim is made about the tests.

The supervisor polls worker working set and system memory, records warnings at the configured commit warning threshold, terminates on the hard-stop/resource conditions, and enforces timeout/termination/reaping handling (src/schememmatch/process_telemetry.py:565–1105). The 6 GiB policy is monitored by the supervisor; it is not proof that the workload fits within 6 GiB.

D: volume at the fresh disk check: total 170,007,719,936 bytes (158.31 GiB), free 12,645,756,928 bytes (11.78 GiB). The configured output root exists; the expected final experiment directory does not exist. The authorized unique temporary write probe succeeded and was removed. This proves a small current write/delete operation only; it does not establish experiment storage sufficiency or durability. Required output size has not been measured or reliably estimated.

No active Python process was found during inspection. There is no programmatic coordinator lock; the safe operating procedure is one owner-operated foreground coordinator at a time. Do not resume any retained staging. The final path collision check passed at inspection, but must be repeated immediately before any future authorized launch.

## 7. Worker data path, memory exposure, and publication safeguards

execute_worker() validates source identity, receipt, sample, owner approval and one-time worker confirmation before calling _load_discovery_inputs() (src/schememmatch/p2_bench.py:2602–2698). _load_discovery_inputs() hashes the mixed file, validates manifest schema/order and row-count metadata, validates the mapping, then calls pd.read_parquet() and validates the full 463,255-row frame (:2558–2600). This production reader was not called in Sprint 15.

After loading, the worker obtains the six numerical columns with to_numpy(copy=False) and computes gamma as 0.5 * mean(std(axis=0, ddof=0)) on the full Discovery numerical matrix (:1091–1100, :2690–2706). It then copies the 20,000-row sample (:2698–2706). The fit component prepares an ordered frame, creates explicit numeric and object categorical copies, builds K-Prototypes with the frozen run arguments, and calls .fit(..., categorical=[6,7,8,9,10]) (:1220–1260). Assignment, model, prototypes and result serialization follow (:2707 onward).

This path can have the full DataFrame, numerical view, sample copy, estimator input copies, estimator internals, assignments, and serialization buffers alive in overlapping intervals. Static inspection cannot quantify their peak working set. The compressed artifact size is not an adequate in-memory or output-size estimate. The synthetic combined-suite PyArrow allocation failure further cautions against declaring current machine capacity sufficient; it is not evidence of a real-data failure.

The six-run coordinator schedules runs serially, records progress/failure, stops after a failed run, requires all six run manifests, invokes audit_six_run_manifests(), writes the experiment manifest, rechecks destination absence, then renames staging to the final destination (src/schememmatch/p2_bench.py:2406–2537). Failure or BaseException is recorded in staging and no successful publication is returned. Staging preservation is deliberate. Because there is no cross-coordinator lock, the owner procedure must ensure only one coordinator is running.

The estimator is the pinned kmodes.KPrototypes; frozen initialization/seed/gamma and output contracts are validated in fit_kprototypes_component() and worker result validation. The implementation reports public convergence evidence cautiously and does not claim that package termination proves useful clustering quality (:1091–1190, :1220–1285). No real fit, gamma, assignments, prototypes, or quality results exist as of this report.

## 8. Synthetic regression verification

All commands used the pinned interpreter and synthetic fixtures/temp directories. No test read Discovery feature rows or launched a real experiment.

1. Focused confirmation command:

   ~~~powershell
   & '.\.venv_kprototypes\Scripts\python.exe' -m pytest -q tests/general_clustering/test_p2_bench_runner.py -k 'parent_local_approval or local_operator_approval or runner_cli_parent_approval or worker_confirmation'
   ~~~

   Result: exit 0; **22 passed, 120 deselected**.

2. Combined synthetic regression command (first post-fixture run):

   ~~~powershell
   & '.\.venv_kprototypes\Scripts\python.exe' -m pytest -q --tb=short tests/general_clustering/test_p2_bench_runner.py tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_system_memory_telemetry.py tests/general_clustering/test_kprototypes_synthetic_component.py tests/general_clustering/test_p2_six_run_manifest_audit.py tests/general_clustering/test_p2_execution_source_identity.py
   ~~~

   Result: 315 passed, 1 failed. The failing existing synthetic coordinator publication case passed when rerun alone (1 passed).

3. The same combined command was rerun. Result: 315 passed, 1 failed. The failing end-to-end synthetic child exited during a tiny synthetic Parquet assignment write with pyarrow.lib.ArrowMemoryError: malloc of size 1024 failed; the supervisor recorded a nonzero exit and reaped it, and the synthetic coordinator did not publish. Rerunning that end-to-end test alone passed (1 passed in 38.80s). This indicates resource sensitivity/flakiness in the aggregate test execution under current host pressure; it does not establish a deterministic source defect, and it prevents claiming a stable all-green combined regression result.

An initial combined run immediately after adding the guard had 53 failures because existing synthetic orchestration fixtures had non-TTY stdin. The fixtures were corrected to represent synthetic interactive terminals; the focused and subsequent combined results above include those updates. This did not alter the production exact-match rule.

The combined tests include confirmation identity mismatch/replay tests, worker pre-load gates and closed stdin, process supervision/timeout tests, memory telemetry tests, manifest auditing, synthetic K-Prototypes component tests, and the six-run synthetic coordinator/worker/publisher flow. Synthetic worker subprocesses ran only against fabricated data and temporary paths. The combined suite is not consistently green in this host environment.

## 9. Remaining blockers and readiness decision

| Blocker | Evidence | Required next action |
|---|---|---|
| System commit above launch gate | Fresh complete telemetry: 88.21%; this controlled attempt requires strictly below 85% before execution review. | Defer. Obtain a fresh reading immediately before future review; do not weaken thresholds. |
| Synthetic aggregate resource instability | Two combined runs each had one synthetic child failure; latest was PyArrow allocation failure; isolated failures passed. | Re-run relevant combined synthetic suite when host commit is below the threshold and inspect any recurrence before seeking execution authorization. |
| Real full-frame memory/runtime | Worker loads all 463,255 rows and computes full-Discovery gamma; no real run has measured peak memory or duration. | Keep the 6 GiB cap and 1,800-second timeout; no real fit until fresh gates and separate owner authorization. |
| Disk demand | 11.78 GiB free and small write probe passed, but output/staging demand is unmeasured. | Disclose uncertainty; preserve headroom and stop on any write failure. |
| Native complete confirmation path | Owner verified basic PowerShell stdin behavior. Sprint 15 added the missing parent TTY guard and synthetic CLI test; native coordinator interaction remains unexecuted. | Use a foreground owner-operated PowerShell session only; owner types every phrase. |
| Concurrent coordinator exclusion | No programmatic lock exists. | Enforce the operational rule: one foreground coordinator; verify no other run immediately before launch. |
| Historical M2-F validation lineage | Unverified and accepted by owner for this experiment; that acceptance is not proof of historical validation. | Disclose; do not rebuild under this authorization. |

The current decision is **NOT_READY**. Frozen identities and artifact integrity passed, but the explicit below-85% commit gate failed and the aggregate synthetic workflow did not produce a stable all-green run. No new experiment authorization should be requested until those two issues are reassessed. A future successful preflight would support owner review only, not by itself authorize execution.

## 10. Exact owner-operated command for a later separately authorized attempt

After a new fresh preflight passes the required resource gate, the final directory remains absent, all identity and artifact checks still pass, and the owner separately authorizes the real attempt, use the documented foreground command:

~~~powershell
Set-Location -LiteralPath 'D:\Unsupervised'
& '.\.venv_kprototypes\Scripts\python.exe' '.\scripts\experiments\general_clustering\run_stage4b_p2_bench.py' --execute --config '.\configs\general_clustering\stage4b_phase2\p2_pilot_v1.json' --sample-anchor-receipt-sha256 '9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299' --sample-source in_memory
~~~

Run only in native foreground PowerShell/Windows Terminal. Keep it open; do not use Start-Process, a background job, input redirection, a pipeline, or an agent-managed PTY. The project owner must personally type the exact displayed parent phrase and each run-specific phrase. If stdin is non-interactive, EOF occurs, identity differs, resource supervision fails, a worker fails, or a collision appears, stop and preserve staging. Do not resume staging or retry a run automatically.

This command is documented, not executed. A separate explicit project-owner authorization is required after the report and a passing fresh gate. No previous approval carries forward.

## 11. Final preservation and unperformed operations

Final verification:

- Branch and HEAD remain master / ff3c0fa455ef82cc821d4e6da31024228e65464b.
- All initial tracked modifications and untracked work remain present; no pre-existing file was removed or overwritten.
- The only Sprint 15 paths changed are src/schememmatch/p2_bench.py, tests/general_clustering/test_p2_bench_runner.py, and this new report. The source and test paths were pre-existing untracked worktree files.
- No staged changes and no commit.
- Sprint 10, 0gs49c5r, and 85u2fa52 staging evidence remains intact; no staging was resumed or cleaned.
- No project feature rows were read. The mixed Parquet was hashed as bytes only; JSON/config metadata was read. The ordered sample was regenerated in memory only.
- No real gamma, K-Prototypes initialization/fit/predict, worker, coordinator, benchmark, or experiment output was produced.
- No package or configuration was changed. The only temporary project-root write was the authorized output probe, which was removed immediately.

**Next action:** wait for system commit to fall below 85%, then repeat fresh read-only resource and identity checks and obtain a stable, all-green combined synthetic suite before requesting a new owner execution authorization.
