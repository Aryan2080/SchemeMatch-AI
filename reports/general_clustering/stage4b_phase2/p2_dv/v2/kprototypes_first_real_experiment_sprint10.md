# SchemeMatch — First Real P2-PILOT Experiment (Sprint 10)

## Outcome

**`PARTIAL_FAILURE` — one worker was launched and failed before loading the Discovery feature matrix; the remaining five runs were not launched.** The coordinator retained failure evidence and did not publish the experiment. No K-Prototypes fit, gamma calculation, or feature-row access occurred.

The project owner authorized the frozen six-run experiment and supplied both the parent experiment approval and the exact per-run confirmation. The coordinator accepted the parent approval and staged the experiment. The first worker nevertheless rejected its confirmation input as cancelled or mismatched. No retry was made.

## Authorization and execution identity

- Repository: `D:\Unsupervised`
- Branch: `master`
- HEAD before and after: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- Execution date: 2026-11-24 UTC
- Coordinator entry point: `scripts/experiments/general_clustering/run_stage4b_p2_bench.py`
- Existing coordinator API: `execute_six_run_experiment()`
- Invocation used the frozen config, `--execute`, the approved receipt raw-byte digest, and `--sample-source in_memory`.
- Parent experiment confirmation was supplied explicitly:
  `APPROVE stage4b_p2_pilot_core6_v1 9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299 db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900`
- The first run was `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1`. Its required confirmation, including the run configuration digest `5318592b49faa64998b7440d0f4a390df68181d9b5be632c77ee41eec8ff331c3`, was supplied explicitly by the owner.

## Pre-execution checks

Checks ran with `.venv_kprototypes\Scripts\python.exe`. They completed before the worker launch.

| Check | Result |
|---|---|
| Branch and HEAD | `master`; expected HEAD matched |
| Python and pinned dependencies | Python 3.11.9; kmodes 0.12.2, NumPy 1.26.4, pandas 2.2.3, PyArrow 17.0.0, SciPy 1.15.3, scikit-learn 1.6.1, joblib 1.6.0 all matched |
| Frozen configuration | Passed: six combinations, Discovery-only, population 463,255, sample 20,000, seed 20261120 / PCG64, no replacement, preserve order; k=4, Cao, n_init=1, n_jobs=1, max_iter=50; estimator seeds 20261109/20261110; gamma multipliers 0.5/1.0/2.0 |
| Mixed Discovery artifact | Opaque streaming-byte SHA-256 matched `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03`; 6,191,992 bytes |
| Category mapping | Streaming-byte SHA-256 matched `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668`; 1,723 bytes |
| Anchor receipt | Raw-byte SHA-256 matched `9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299`; receipt loaded and validated |
| Sample anchor | In-memory regeneration matched ordered-position SHA-256 `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900` |
| Approval record | Present and consistent with receipt digest, approval reference, experiment ID, and sample digest |
| Fresh telemetry | At `2026-11-24T05:10:54.093Z`: available physical memory 5,807,124,480 bytes (5.4083 GiB; 34.5599%); system commit 13,417,328,640 / 18,422,386,688 bytes (72.83165%). Telemetry complete and fresh; gates passed |
| Supervision policy | Existing 6 GiB worker working-set cap and 1,800-second timeout retained; physical availability floor 20%, commit warning 85%, hard stop 90% |
| Disk | D: had 12,673,282,048 bytes free (11.8029 GiB). Required output size and writeability were not established; owner had explicitly authorized proceeding with this disclosed uncertainty |
| Destination | Final directory did not exist before launch; no collision found |

The 20,000-row estimator sample is not the worker's full memory footprint. Source inspection showed the worker loads the full 463,255-row Discovery matrix before sample selection and computes gamma from the full Discovery numerical data. Actual full-workload memory and runtime remain unmeasured.

## Execution result

The coordinator created staging and launched only the first worker:

`stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1`

| Run | Seed | Gamma multiplier | Result |
|---|---:|---:|---|
| `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1` | 20261109 | 0.5 | Failed at worker operator-confirmation validation; exit code 1 |
| `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1` | 20261109 | 1.0 | Not launched |
| `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1` | 20261109 | 2.0 | Not launched |
| `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261110_v1` | 20261110 | 0.5 | Not launched |
| `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261110_v1` | 20261110 | 1.0 | Not launched |
| `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261110_v1` | 20261110 | 2.0 | Not launched |

Coordinator result: `experiment_status="failed"`, `published=false`, `completed_run_ids=[]`, failed run ID is the first run above. No final six-run directory or successful experiment manifest was published.

### Failure evidence

The retained worker stderr reports:

```text
PilotExecutionError: worker confirmation was cancelled or did not match this run
```

Traceback location: `src/schemematch/p2_bench.py`, `request_worker_operator_confirmation()` at line 724, called by `execute_worker()` at line 2621. The worker call to `_load_discovery_inputs()` occurs later in `execute_worker()`; the confirmation exception occurred before it. Consequently, the project feature matrix was not loaded and gamma/model setup was not reached. The reason the confirmation did not match is not established by the retained evidence; it is not attributed to a particular terminal or input-handling cause here.

The worker exited nonzero and was reaped. It was not timed out. Parent-observed elapsed duration was 645.032 seconds (05:35:54.753Z–05:46:39.771Z), including the supervised waiting interval. The supervisor recorded 2,568 system-memory samples, no telemetry sampling errors, no memory-cap breach, no system threshold breach, and `system_memory_status="within_thresholds"`. The recorded peak worker working set was 4,423,680 bytes; this reflects the early confirmation failure and says nothing about the memory needed for a model run.

No gamma value, fit status, iteration count, convergence result, inertia/cost, cluster counts, prototype, assignment, or model artifact was produced. These are unavailable because the estimator was never reached.

## Retained staging evidence

Failure staging was preserved at:

`data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-s72aa30w`

It contains `experiment_failure.json`, `experiment_progress.json`, and the first run's staging directory with `operator_approval.json`, `run_config.json`, `source_identity.json`, `supervision.json`, and worker stdout/stderr logs. The worker stdout log is empty. No worker result, run manifest, assignments, or model artifact was present. The final experiment directory remains absent.

The coordinator correctly stopped after the first failed run. No automatic restart or second coordinator invocation was performed. The failure staging evidence was not deleted.

## Interpretation and limitations

- This is a partial execution failure, not a completed experiment and not a model result.
- The confirmation rejection occurred before Discovery feature rows were read; no project gamma, K-Prototypes initialization, fit, or prediction occurred.
- Supervisor telemetry demonstrates that the early-failing process stayed within configured limits; it does not establish that a full-data worker will fit in memory or finish within timeout.
- Disk sufficiency and output writeability remain unverified.
- Historical M2-F strict numeric-validation lineage remains unverified and is an owner-accepted disclosed limitation for this experiment; that acceptance is not proof of historical strict validation.
- The recorded approval reference is a project-owner declaration, not a digital signature or cryptographically authenticated identity.
- A failed experiment has no cluster-quality conclusion. Any later attempt requires separate explicit authorization and a resolution of the worker confirmation interaction. This report does not authorize retry or execution.

## Preservation and boundary verification

After execution, branch and HEAD remained `master` and `ff3c0fa455ef82cc821d4e6da31024228e65464b`. The pre-existing tracked modifications and untracked paths remained present. No source, test, frozen configuration, input artifact, mapping, or anchor receipt was changed by this task. Nothing was staged or committed. The only new report is this file; the coordinator's authorized failed staging evidence is retained at the path above.

No protected data was accessed by the worker: it stopped before matrix loading. No aggregation/preprocessing, gamma calculation, K-Prototypes initialization/fit/predict, second worker, remaining coordinator run, or successful publication occurred. No additional preflight was run after this failed attempt.
