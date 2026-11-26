# SchemeMatch P2-PILOT End-to-End Recovery — Sprint 13

**Outcome: `BLOCKED` — the owner authorized the attempt, but the live coordinator's parent-approval prompt received EOF before any worker launched.**

## Executive summary

Sprint 13 found a fragile per-worker terminal interaction: the worker process itself attempted to read the operator's terminal while running beneath a coordinator and process supervisor. I changed the interaction so the foreground coordinator obtains the exact run-bound owner phrase before worker launch, writes a one-time local confirmation record, and starts the worker with stdin closed. The worker independently validates and consumes that record before loading Discovery data. It still requires exact identity matches and fails closed.

The worker also previously allowed a non-`in_memory` branch to reach Discovery loading before the per-worker confirmation boundary. That path now fails closed before data loading. Graceful coordinator interruption now records `interrupted` state and failure evidence before propagating the interruption.

The combined synthetic regression suite passed **313 tests**. A separate six-run synthetic end-to-end test exercised the actual coordinator, worker CLI, supervised subprocess lifecycle, K-Prototypes fitting on a fabricated mixed dataset, artifacts, manifest audit, and publication. The project owner then authorized a new real attempt and fresh checks passed. The coordinator was invoked, but its parent approval prompt received EOF before approval; it recorded failure staging and launched no worker. No real Discovery rows were read. The run remains blocked on a usable direct owner-terminal interaction. Full-workload memory and output-space sufficiency remain unmeasured.

## Execution pipeline and current evidence

| Stage | Source path | Validation/failure behavior | Real-data execution evidence |
|---|---|---|---|
| Frozen config and run selection | `src/schememmatch/p2_bench.py:195`, `:2391` | Parses and validates the frozen six-run seed/gamma product and estimator settings; fails before staging if altered | Parsed for preflight; no run executed |
| Parent approval and staging | `:2137`, `:2391` | Validates local approval, anchor and sample identity; creates a unique staging directory and progress record | Earlier attempts reached staging; latest is incomplete |
| Per-run owner confirmation | `:626-744`, `:2137-2250` | Coordinator foreground TTY receives exact phrase; exact equality; mismatch, EOF, cancellation, or missing TTY rejects | Real attempts did not pass this gate |
| Worker launch/supervision | `:1516`, `:2137-2328`; `src/schememmatch/process_telemetry.py:565` | Serial supervised process, closed worker stdin, timeout/working-set/system memory monitoring, termination/reaping | Exercised against toy synthetic workers only in Sprint 13 |
| Worker identity gate and Discovery load | `:2543`, `:2587-2668` | Validates source identity, receipt, sample digest, parent approval, confirmation and one-time consumption before `_load_discovery_inputs()` | Not executed against project rows in Sprint 13 |
| Sample, gamma and fit | `:425`, `:1076`, `:1165`, `:2668-2678` | Anchored positions; gamma uses full Discovery numeric matrix, population std `ddof=0`; K-Prototypes receives categorical positions `[6,7,8,9,10]` | Full flow exercised only with a small synthetic dataset |
| Worker outputs and manifest | `:1270-1375`, `:2053-2110` and worker continuation | Validates result, model, assignments, prototypes, counts, source/sample/config identity and hashes; errors preserve staging | Synthetic end-to-end only |
| Six-run audit and publication | `:2391-2539`, `src/schememmatch/p2_manifest_audit.py` | Runs serially; stops on first failed run; audits six manifests; requires absent final destination before rename; failed staging is retained | Synthetic publication passed; no real publication |

The worker loads the complete 463,255-row, 11-feature Discovery mixed frame before selecting the 20,000 positions. It computes gamma from the full Discovery numerical matrix. The sample size therefore does not represent total worker memory demand.

## Latest execution recovery

The latest staging directory is:

`data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-0gs49c5r`

Its `experiment_progress.json` remains `running`, with no completed runs and no failed run recorded. The first run subdirectory contains `operator_approval.json`, `run_config.json`, `source_identity.json`, and empty worker stdout/stderr logs. It has no `worker_operator_confirmation.json`, `confirm_used.json`, `supervision.json`, `worker_result.json`, run manifest, model, or assignments. The parent staging has no experiment failure or final manifest. The final destination is absent. The Sprint 10 staging at `...six-run-staging-s72aa30w` remains present.

After the new owner authorization, fresh checks were performed and the existing coordinator was invoked with the frozen config, expected receipt digest, and `in_memory` sample source. The coordinator printed the full frozen scope and exact parent phrase, then received no owner input. It recorded `EOFError`, `status: failed`, and zero completed runs in `...six-run-staging-85u2fa52`. That staging contains only `experiment_progress.json` and `experiment_failure.json`; it has no run subdirectory, worker artifacts, or confirmation record. The final experiment destination is absent. No owner phrase was submitted by the agent. The prior two staging directories remain present.

At final inspection after the new attempt, no `python` or `pythonw` process was present. The earlier Sprint 12 status `-1` remains unexplained: it is not an independently verified Windows exit code, and its retained artifacts do not identify the termination cause. The Sprint 13 attempt ended differently and is evidenced as parent-prompt EOF. No accepted confirmation can be established in either staging; workers load data only after the relevant confirmation records validate, and no worker was launched in the Sprint 13 attempt.

## Blocker register

| ID | Component | Actual problem | Evidence | Severity | Correction / validation |
|---|---|---|---|---|---|
| S13-01 | Operator confirmation transport | Nested worker-terminal input was fragile under the coordinator/supervisor subprocess chain. The latest incident's exact termination cause is unverified. | Prior flow requested input inside `execute_worker`; latest staging has no confirmation or supervision result. | High operational blocker | Coordinator now collects exact phrase in foreground; worker stdin is `DEVNULL`; synthetic child-process path and binding tests pass. |
| S13-02 | Pre-load boundary | A worker's artifact sample branch could reach data loading without the intended in-memory confirmation flow. | `execute_worker` now rejects non-`in_memory` before loading; test asserts no loader call. | High | Fail-closed mode check plus worker-side independent identity validation and one-time consumption; regression passes. |
| S13-03 | Graceful interruption evidence | A `KeyboardInterrupt`/`SystemExit` could leave coordinator progress as `running`. | Coordinator now catches `BaseException`, records `interrupted` plus failure evidence, then re-raises non-`Exception` interruption. | Medium | Regression test verifies state. Hard process kill still cannot write evidence and may leave stale `running`. |
| S13-04 | Full-data memory / disk | Real peak memory, runtime and output space are unknown; compressed Parquet size and 6 GiB cap do not predict them. | No real fit has occurred; latest disk observation is 11.785 GiB free. | High residual execution risk | Do not change cap; collect fresh telemetry immediately before a separately authorized launch; stop on supervisor/disk failure. |
| S13-05 | Concurrent coordinators | No repository-level exclusive coordinator lock was established by this audit. Destination no-replace prevents overwrite/publication collision, but concurrent work could waste resources and leave failed staging. | Source audit of `execute_six_run_experiment` and final absent-destination check. | Medium residual risk | Ensure only one authorized coordinator is started operationally; avoid broad locking redesign in this sprint. |

## Confirmation protocol changes

`request_worker_operator_confirmation()` now runs in the coordinator process, requires an interactive terminal, prints the complete experiment/run/config/receipt/sample identity and one exact copyable line, and accepts only that exact line (with one terminal line ending removed). It distinguishes empty input, EOF, cancellation, non-interactive input, and mismatch as failures. It does not accept prefixes, extra whitespace, multiple lines, or partial digests.

The coordinator exclusively creates the staged v2 confirmation record and starts the worker with stdin closed. The record stores the hash of the exact phrase, not the phrase itself, and binds experiment ID, run ID, frozen config digest, selected-run digest, receipt digest and ordered sample digest. Before data loading, the worker independently recomputes these identities, rejects a pre-existing consumption record, and exclusively writes a consumption marker. The coordinator requires matching consumption evidence as part of successful worker artifacts. A confirmation for one run cannot validate another run.

This is still an unauthenticated local operator attestation, not a signature or cryptographic identity proof. A local actor able to alter staged files or code can forge local evidence; the change preserves the owner interaction boundary and prevents ordinary transport errors/replay rather than establishing a hostile same-machine trust boundary. Parent experiment approval remains a separate gate.

### Hypothesis outcomes

| Hypothesis | Finding |
|---|---|
| Child was reading an unsuitable inherited terminal | Confirmed as an architectural fragility in the previous call path; the exact latest byte stream is unavailable and was not reproduced as the historical cause. |
| Prompt output redirection hid the prompt | Worker CLI redirects Python stdout/stderr to logs while the old prompt used `sys.__stdout__`; this explains why prompt text need not appear in worker logs, but not the `-1` status. |
| Wrong run/config/receipt/sample digest | Sprint 10 had a separately documented config-digest typo. Latest retained staging has no accepted confirmation record, so a latest-incident identity mismatch is not established. |
| CRLF/LF or fragmented writes | Exact line-ending behavior is tested; historical input bytes are unavailable. A terminal display wrap does not establish split input writes. |
| EOF/cancel/timeout/process termination | Helpers fail closed for EOF/cancel; supervisor handles bounded worker timeout/termination. Latest incident's specific termination mechanism is unverified. |
| Stale run metadata | Worker recomputes and matches each identity before input loading; mismatch tests pass. Latest records are insufficient to attribute a stale-metadata failure. |

The synthetic process-boundary tests exercise complete lines, the exact phrase, long hashes, line endings, cancellation/EOF, a child with stdin closed, and successful coordinator-to-worker handoff. They do not emulate the Codex terminal transport itself or prove the historical `-1` cause.

## Worker, coordinator, and publication lifecycle

The coordinator iterates the frozen six runs serially. A run that does not produce validated staged output marks the experiment failed and returns without launching later runs. Worker success alone is insufficient: required files are checked, run result and manifest identities are validated, then all six manifests are audited before the final directory rename. The final path is checked absent before publication; failures retain staging. A concurrent coordinator is not explicitly excluded by a lock, so only one authorized coordinator should be run at a time.

The Sprint 13 change records graceful Python-level interruption as `interrupted`. An OS kill, power loss, or external process termination can prevent Python from updating progress; in that case a stale `running` marker remains possible. Never resume or overwrite such staging automatically.

## Discovery, sample, gamma, and K-Prototypes audit

- The source validates the P2-DV manifest and declared mixed input hash, loads only the mixed representation, validates its 463,255-row count and 11-feature schema, and keeps identity keys outside the estimator matrix.
- Six numerical features are passed as numeric values and five categorical columns are checked against the Discovery vocabulary. Categorical indices are fixed at `[6,7,8,9,10]`.
- The worker regenerates and verifies the anchored 20,000 ordered positions before loading the matrix. All six selected runs use the same receipt-bound positions. The ordered digest remains `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900`.
- `calculate_gamma_reference()` checks finite numeric values and uses population standard deviation (`ddof=0`) across full Discovery columns, then applies the configured multipliers. Gamma uses the first six numerical columns; no identity key is included.
- `fit_kprototypes_component()` constructs the intended mixed input, invokes the installed `kmodes.KPrototypes` implementation with categorical positions, and records labels, prototypes, cost decomposition, fit status and iteration metadata. Synthetic test coverage exercises the pinned estimator. No project gamma or model was calculated in Sprint 13.
- The full matrix, numeric view, sampled frame and estimator conversion buffers may overlap in memory. Only toy synthetic peak memory was observed; it is not a valid estimate for 463,255 rows. The existing 6 GiB worker cap and 1,800-second timeout were not changed.

## Run identities recomputed from the frozen configuration

Each digest below was recomputed from the actual parsed selected-run configuration using the existing canonical JSON serialization and SHA-256. All runs also bind to the published receipt digest `9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299` and sample digest above.

| Run ID | Seed | Gamma multiplier | Recomputed configuration digest | Result |
|---|---:|---:|---|---|
| `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1` | 20261109 | 0.5 | `5318592b49faa64998b7440d0f4a390df68181d9b5be632c7ee41eec8ff331c3` | PASS |
| `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1` | 20261109 | 1.0 | `dd4ae7870734fcaf0f40932c8593f8ba470a6b6845e8736597eab355899d356c` | PASS |
| `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1` | 20261109 | 2.0 | `430c5f09e2c4a5d8ad24f41dc55f9612b6f96bae05dcb631bcdb4947a1fe9929` | PASS |
| `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261110_v1` | 20261110 | 0.5 | `17becf701b0c634db040f38699ddae052ff4b18c7e68a60edd24f0e585c237c5` | PASS |
| `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261110_v1` | 20261110 | 1.0 | `abe5d7aa2cf23ba9b6148f94b634e426a4edaf6ea383731860ecda83fc00a267` | PASS |
| `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261110_v1` | 20261110 | 2.0 | `24c588778b966bc18f087be80210923f3e82e751465f52f464db569ee00d22fc` | PASS |

## Changes and verification

Sprint 13 changed only:

- `src/schememmatch/p2_bench.py` — coordinator-mediated confirmation handoff, worker-side identity/one-time consumption before data loading, fail-closed worker mode, and graceful interruption evidence.
- `tests/general_clustering/test_p2_bench_runner.py` — isolated confirmation protocol, identity-mismatch/replay/pre-load, interruption, and real-code-path synthetic six-run regression coverage.
- This Sprint 13 report.

Exact combined regression command:

```powershell
& .\.venv_kprototypes\Scripts\python.exe -m pytest -q tests/general_clustering/test_p2_bench_runner.py tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_system_memory_telemetry.py tests/general_clustering/test_kprototypes_synthetic_component.py tests/general_clustering/test_p2_six_run_manifest_audit.py tests/general_clustering/test_p2_execution_source_identity.py
```

Result: **313 passed**, exit code 0. This includes `test_synthetic_six_run_end_to_end_uses_coordinator_worker_cli_supervisor_and_publisher`, which completed six serial synthetic runs and publication through the production lifecycle. The tests used fabricated rows and temporary paths; no project feature rows were accessed and the test run created no real experiment output. After the tests and new owner authorization, one real coordinator was invoked only as far as its parent prompt; it failed on EOF and launched no worker. In-memory compilation passed for the changed module, worker CLI, runner CLI and test file. `git diff --check` passed; it emitted only existing LF-to-CRLF working-copy warnings for pre-existing tracked modifications.

## Fresh read-only preflight observations

Collected at `2026-11-24T08:21:43.176Z` using `.venv_kprototypes\Scripts\python.exe` before coordinator invocation:

- Python 3.11.9 and all expected pinned packages matched: kmodes 0.12.2, NumPy 1.26.4, pandas 2.2.3, PyArrow 17.0.0, SciPy 1.15.3, scikit-learn 1.6.1, joblib 1.6.0.
- Physical RAM: 16,803,053,568 bytes total; 5,838,426,112 bytes available (34.7462%); physical load 65%.
- System commit: 14,977,970,176 / 18,422,386,688 bytes (81.3031%), below the 85% launch threshold at observation time.
- D: had 12,652,589,056 bytes free (about 11.784 GiB). Required output size is not established; no writeability probe was performed.
- Worker policy remained 6 GiB, timeout 1,800 seconds, physical available floor 20%, commit warning 85%, hard stop 90%.
- Mixed artifact and mapping opaque-byte hashes matched their recorded SHA-256. The receipt raw-byte digest and regenerated sample-position digest matched the approved values; approval record fields agreed.
- Output root existed and the final experiment destination was absent. No writeability probe was performed. Coordinator invocation created only staging directory `.stage4b_p2_pilot_core6_v1.six-run-staging-85u2fa52` and its two progress/failure JSON files; no final destination or worker outputs were created.

These are timestamped observations. They were collected immediately before coordinator invocation, but the coordinator did not pass the parent gate, so worker-side source identity creation and worker supervision preflight were not reached. The sample-size configuration is not a memory estimate; the worker loads full Discovery and computes full-scope gamma. Disk sufficiency and writeability remain unverified. A fresh complete gate is required for any later attempt.

## Remaining risks and next action

The synthetic six-run result proves the orchestration path works on a small fabricated dataset, not that the real 463,255-row fit fits within 6 GiB or completes within 1,800 seconds. Disk demand is unknown. External termination can still leave stale `running` progress, and no inter-coordinator lock was added. The local confirmation is not authenticated approval. Historical M2-F strict-validation lineage remains unverified and is accepted as a disclosed project-owner limitation for this experiment.

**Next action:** resolve how the project owner can enter the live coordinator's `input()` prompt directly in this execution environment. Do not substitute chat-transmitted phrases or auto-approval. Once a direct interactive owner path is available, repeat fresh checks and start one coordinator; the owner must enter the parent phrase and each exact per-run phrase. Stop on EOF or any failed gate. The owner authorized this attempt, but it did not pass parent approval and launched no worker.

## Repository preservation and access boundary

- Branch/HEAD remain `master` / `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- Pre-existing tracked modifications and untracked paths remain present; no staging, commit, reset, clean, stash, or branch switch occurred.
- Sprint 10 and latest Sprint 12 staging directories remain present and were not deleted or overwritten. No Python process remained at final process inspection.
- No raw ASUSE rows, MASTER feature values, Discovery feature rows, Validation/Holdout data, or sample-position files were accessed in Sprint 13. Preflight used opaque-byte checksums and in-memory sample positions only.
- No real gamma calculation, K-Prototypes initialization/fit/predict, worker, or experiment publication occurred. One real coordinator process was invoked, stopped at the parent approval gate on EOF, and retained failure staging. The only estimator activity was on the synthetic 32-row mixed fixture in temporary test storage.
- No frozen configuration, dataset, artifact, mapping, receipt, approval record, or existing report was modified.
