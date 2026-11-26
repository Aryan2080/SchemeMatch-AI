# SchemeMatch Phase 4.1 — Read-Only Staging Forensic Audit

**Audit Date**: 2026-11-26  
**Target Staging Directory**: `D:\Unsupervised\data\processed\general_clustering\stage4b_phase2\p2_pilot_v1\runs\.stage4b_p2_pilot_core6_v1.six-run-staging-1cm7grtk`  
**Scope**: Strictly read-only forensic audit of Configurations 1, 2, and 3. No code, configurations, anchors, or staging directories were modified or executed.

---

## 1. Executive Verdict

- **Fits for Configurations 1 & 2 (`gm0p5`, `gm1p0`)**: **VERIFIED** — Real 20,000-row K-Prototypes fits executed and produced complete, hash-verified `model.joblib`, `prototypes.json`, and `sample_assignments.parquet` artifacts in staging.
- **Publication Status**: **VERIFIED (`0 / 6` Published)** — Neither run was promoted to `stage4b_p2_pilot_core6_v1_six_run` because Configuration 3 (`gm2p0`) failed foreground worker confirmation before launching its worker.
- **Worker Memory Telemetry**: **CONTRADICTED** — The reported peak working sets (`4,341,760` B and `4,374,528` B) measured only the `274,712`-byte Windows `venvlauncher.exe` stub (`D:\Unsupervised\.venv_kprototypes\Scripts\python.exe`), **not** the grandchild `D:\Tools\Python3119\python.exe` process that actually loaded the 463,255-row matrix and ran `KPrototypes.fit()` (during which system commit rose `+1,871.4 MiB` and `+1,457.1 MiB`).

**Explicit Decision**: **NOT SAFE TO RETRY — INVESTIGATION REQUIRED**  
*(Per-worker 6 GiB working-set telemetry is currently blind to the grandchild Python process spawned by Windows `venvlauncher.exe`, and the 256-character confirmation prompt remains vulnerable to console line-wrap mismatch.)*

---

## 2. Staging Inventory

Root: `.stage4b_p2_pilot_core6_v1.six-run-staging-1cm7grtk` (29 files, 3 run subdirectories):

| Relative Path | Bytes | Last Modified | Status |
| :--- | :---: | :--- | :--- |
| `experiment_failure.json` | `1,113` | `2026-11-25 23:59:04` | **VERIFIED** |
| `experiment_progress.json` | `1,113` | `2026-11-25 23:59:04` | **VERIFIED** |
| `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1/` (13 files) | `299,664` total | `2026-11-25 23:49:51` | **VERIFIED** (all expected artifacts present) |
| `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1/` (13 files) | `257,077` total | `2026-11-25 23:56:39` | **VERIFIED** (all expected artifacts present) |
| `.stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1.staging-_r30w_pf/` (3 files) | `10,248` total | `2026-11-25 23:58:11` | **VERIFIED** (failed pre-launch staging) |

Per-run files in Configurations 1 & 2 (`13` files each): `confirm_used.json`, `model.joblib`, `operator_approval.json`, `prototypes.json`, `run_config.json`, `run_manifest.json`, `sample_assignments.parquet`, `source_identity.json`, `supervision.json`, `worker_operator_confirmation.json`, `worker_result.json`, `worker_stderr.log` (`0` B), `worker_stdout.log` (`0` B).

---

## 3. Configuration 1 Evidence (`stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1`)

- **Classification**: **VERIFIED**
- **Parameters**: `n_clusters: 4`, `init: "Cao"`, `n_init: 1`, `max_iter: 50`, `estimator_seed: 20261109`, `gamma_multiplier: 0.5`, `gamma_ref: 0.46778906338401455`, `resolved_gamma: 0.23389453169200727`.
- **Fit Metrics**: `n_observations: 20000`, `n_iter_: 29` (`package_stopped_before_iteration_limit`, `converged: null`), `fit_seconds: 25.061s`, `parent_observed_wall_seconds: 30.641s`.
- **Cost Reconciliation**: `epoch_costs_[0]: 78,262.64` $\rightarrow$ `cost_: 61,144.47733632397` (`numeric: 54,725.0080`, `categorical: 6,419.4693`, `mismatches: 27,446`, `abs_diff: 1.89e-10`).
- **Cluster Counts (`sample_assignments.parquet`, 20,000 rows)**: `{0: 903, 1: 10018, 2: 4887, 3: 4192}` (`4` occupied clusters, `0` empty).

---

## 4. Configuration 2 Evidence (`stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1`)

- **Classification**: **VERIFIED**
- **Parameters**: `n_clusters: 4`, `init: "Cao"`, `n_init: 1`, `max_iter: 50`, `estimator_seed: 20261109`, `gamma_multiplier: 1.0`, `gamma_ref: 0.46778906338401455`, `resolved_gamma: 0.46778906338401455`.
- **Fit Metrics**: `n_observations: 20000`, `n_iter_: 25` (`package_stopped_before_iteration_limit`, `converged: null`), `fit_seconds: 15.328s`, `parent_observed_wall_seconds: 20.84s`.
- **Cost Reconciliation**: `epoch_costs_[0]: 85,028.23` $\rightarrow$ `cost_: 67,459.98644230631` (`numeric: 55,052.8171`, `categorical: 12,407.1693`, `mismatches: 26,523`, `abs_diff: 2.18e-10`).
- **Cluster Counts (`sample_assignments.parquet`, 20,000 rows)**: `{0: 913, 1: 9585, 2: 5136, 3: 4366}` (`4` occupied clusters, `0` empty).

---

## 5. Configuration 3 Failure Evidence (`stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1`)

- **Classification**: **VERIFIED**
- **Failed Staging Directory**: `.stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1.staging-_r30w_pf`
- **Files Present**: Only `operator_approval.json` (`3,065` B), `run_config.json` (`4,707` B), and `source_identity.json` (`2,476` B), all timestamped `23:58:11`.
- **Missing Artifacts**: `worker_operator_confirmation.json`, `confirm_used.json`, `supervision.json`, `worker_stdout.log`, `worker_stderr.log`, `worker_result.json`, `model.joblib`, `prototypes.json`, `sample_assignments.parquet`, `run_manifest.json`.
- **Error Recorded (`experiment_failure.json` at `23:59:04`)**: `"PilotExecutionError: worker confirmation was cancelled or did not match this run"`, `run_process_status: "output_failure"`.

---

## 6. K-Prototypes Fit Verification

| Check | Config 1 (`gm0p5`) | Config 2 (`gm1p0`) | Classification |
| :--- | :---: | :---: | :--- |
| `20,000` sampled rows (`sample_assignments.parquet`) | `20,000` | `20,000` | **VERIFIED** |
| `11` configured features (`prototypes.json`) | `6` num + `5` cat | `6` num + `5` cat | **VERIFIED** |
| `4` occupied clusters | `4 / 4` | `4 / 4` | **VERIFIED** |
| Distinct fitted prototypes & `model.joblib` | Distinct centroids & hashes | Distinct centroids & hashes | **VERIFIED** |
| Cost reconciliation (`abs_diff <= 1e-6`) | `1.89e-10` | `2.18e-10` | **VERIFIED** |
| `Cao` init actually used without `kmodes` fallback | Not observable in `kmodes 0.12.2` | Not observable in `kmodes 0.12.2` | **NOT VERIFIED** |

---

## 7. Memory Telemetry Credibility Assessment

- **Classification**: **CONTRADICTED** (as a measurement of the estimator worker).
- **Evidence**:
  1. `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe` is `274,712` bytes (Windows `venvlauncher.exe` redirect stub), whereas `D:\Tools\Python3119\python.exe` is `103,192` bytes.
  2. On Windows, spawning `.venv_kprototypes\Scripts\python.exe` launches the `venvlauncher.exe` stub as `PID 2252`, which spawns `D:\Tools\Python3119\python.exe` as a **grandchild process** to run `stage4b_p2_bench_worker.py`.
  3. `supervise_process()` in `src/schememmatch/process_telemetry.py` calls `GetProcessMemoryInfo` **only on `PID 2252` (the stub)**, yielding `4,341,760` B (`4.14 MiB`) in Run 1 and `4,374,528` B (`4.17 MiB`) in Run 2.
  4. Meanwhile, `system_memory_samples` in `supervision.json` proves the real grandchild worker consumed substantial memory:
     - **Run 1**: `system_commit_bytes` rose **+1,871.4 MiB** (`12,943.9` $\rightarrow$ `14,815.3` MiB); `available_physical_bytes` fell **-798.5 MiB**.
     - **Run 2**: `system_commit_bytes` rose **+1,457.1 MiB**; `available_physical_bytes` fell **-351.0 MiB**.
- **Consequence**: The 6 GiB per-worker working-set cap (`memory_cap_status: "enforced"`) did **not** actually monitor the Python process executing `KPrototypes.fit()`.

---

## 8. Publication-Gate Failure Analysis

- **Why Runs 1 & 2 Were Staged but Not Published**: `execute_six_run_experiment()` (`p2_bench.py` lines 2456–2530) stages all 6 runs inside `.stage4b_p2_pilot_core6_v1.six-run-staging-*` and promotes to `runs/stage4b_p2_pilot_core6_v1_six_run` **only** after all 6 runs succeed and pass `audit_six_run_manifests()`.
- **Why Run 3 Failed**: `request_worker_operator_confirmation()` raised `PilotExecutionError` at line 2247 **before** writing `worker_operator_confirmation.json` or launching the third worker.
- **Receipt Hash & Experiment Approval**: Experiment-level `operator_approval.json` was valid (`23:34:46`), and the receipt hash (`9f40e444...`) was valid (it passed Run 1, Run 2, and Run 3's pre-confirmation check).
- **Final Publication Directory**: `runs/stage4b_p2_pilot_core6_v1_six_run` does **not** exist (`0 / 6` published) — **VERIFIED**.

---

## 9. Artifact Integrity Results

Independently computed SHA-256 digests for all 12 files listed in `artifacts_sha256` inside `run_manifest.json` for both Run 1 and Run 2:
- **Run 1 (`gm0p5`)**: `12 / 12` files matched (`0` mismatches); `model_sha256` = `f4cd9db96e74aa9c77d9b55825df9e44577bbf834ceb0addbd17d429b49ccfae` (**VERIFIED**).
- **Run 2 (`gm1p0`)**: `12 / 12` files matched (`0` mismatches); `model_sha256` = `14b7958950a637d0f9cfd771be07121cde413c0494cd0aa87bd9dfbfe3aded73` (**VERIFIED**).

---

## 10. Remaining Unknowns

1. Exact peak working set of the grandchild `D:\Tools\Python3119\python.exe` worker processes during Runs 1 and 2 (only system-wide commit/RAM deltas are recorded).
2. Whether `kmodes 0.12.2` internally fell back from `Cao` initialization to random initialization (`actual_init_status: "not_observable_from_kmodes_public_attributes"`).
3. Exact character difference in the owner's Run 3 `CONFIRM RUN ...` input (whether caused by PowerShell line-wrap or trailing whitespace).

---

## 11. Recommended Next Action

**Decision: NOT SAFE TO RETRY — INVESTIGATION REQUIRED**

Before authorizing a retry of `P2-PILOT`:
1. **Fix child-process memory telemetry in `process_telemetry.py`**: Monitor the full process tree / Windows Job Object (`QueryInformationJobObject` / child PIDs) rather than only the `venvlauncher.exe` stub PID, so the 6 GiB working-set cap genuinely supervises `D:\Tools\Python3119\python.exe`.
2. **Harden interactive confirmation copy/paste UX** (if separately authorized): Strip leading/trailing spaces/tabs or avoid wrapping the 256-character `CONFIRM RUN ...` line.
