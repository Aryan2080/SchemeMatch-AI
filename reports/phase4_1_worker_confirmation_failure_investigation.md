# Phase 4.1 — Worker Confirmation Failure Investigation (Read-Only)

**Investigation Date**: 2026-11-25  
**Experiment ID**: `stage4b_p2_pilot_core6_v1`  
**Failed Run**: `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1`  
**Experiment Staging**: `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-grj3paq5`  
**Worker Staging**: `.stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1.staging-m8wjfsgs`

---

## Executive Conclusions

1. **Exact Root Cause**: In `src/schememmatch/p2_bench.py` (`request_worker_operator_confirmation`, lines 703–761), the **parent coordinator** prompts interactively for a 256-character per-run confirmation line (`CONFIRM RUN <run_id> <run_digest> <receipt_sha256> <positions_sha256>`) via `sys.__stdin__.readline()`, strips only `\r`/`\n` (not spaces/tabs), and checks strict equality `supplied != phrase`. After the initial experiment-level `APPROVE ...` attestation succeeded at `23:34:46`, the second per-run `CONFIRM RUN ...` input at `23:36:16` did not match byte-for-byte (typically caused by PowerShell line-wrap copy/paste artifacts or trailing whitespace on a 256-character wrapped line).
2. **Did Any Worker or Estimator Start?**: **NO.** The failure occurred at `p2_bench.py` line 2247, **before** writing `worker_operator_confirmation.json` (line 2251) and **before** launching `stage4b_p2_bench_worker.py` (line 2260). Zero worker processes or K-Prototypes fits started.
3. **Artifact & Publication Status**: **`0 / 6` runs published** (`stage4b_p2_pilot_core6_v1_six_run` does not exist). Frozen `p2_pilot_v1.json` and `sample_positions_v1_anchor.json` are unchanged.
4. **Retry Safety Under Governance**: The agent will **not** automatically retry per the no-retry/no-resume policy. From a state and artifact-integrity standpoint, because no worker ran and no outputs were published, a fresh owner-operated foreground invocation is **SAFE TO RETRY** if explicitly initiated by the owner.

---

## 1. Confirmation & Subprocess `stdin`/`stdout`/`stderr` Architecture

- **Parent Coordinator (`src/schememmatch/p2_bench.py`)**:
  - `execute_selected_run` calls **two** foreground interactive prompts in the parent process:
    1. `request_local_operator_approval(...)` (line 2208) — experiment-wide attestation (`APPROVE ...`). **Succeeded at `23:34:46`.**
    2. `request_worker_operator_confirmation(...)` (line 2247) — per-run attestation (`CONFIRM RUN ...`). **Failed at `23:36:16`.**
  - Both prompts read directly from the parent foreground terminal (`sys.stdin` / `sys.__stdin__`).
- **Worker Subprocess (`scripts/experiments/general_clustering/stage4b_p2_bench_worker.py`)**:
  - Launched via `invoke_supervised_worker(..., inherit_stdin=False)` (line 2265), so child `stdin` is disconnected (`DEVNULL`).
  - `stage4b_p2_bench_worker.py` redirects child `stdout` and `stderr` to `worker_stdout.log` and `worker_stderr.log` and validates the pre-written `worker_operator_confirmation.json` file on disk.
  - Thus, the subprocess architecture **can** safely receive owner confirmation in native foreground PowerShell because all interactive input happens in the parent coordinator prior to spawning the child.

---

## 2. Failed Staging Directories & File Inventory

### 2.1 Experiment Staging (`.stage4b_p2_pilot_core6_v1.six-run-staging-grj3paq5`)

| File | Bytes | Last Write Time | SHA-256 |
| :--- | :---: | :--- | :--- |
| `experiment_failure.json` | `996` | `2026-11-25 23:36:16` | `afbe79712cb2bf569b4ae52c32a55af11b9c22ec9b7b06a091185f48f856957a` |
| `experiment_progress.json` | `996` | `2026-11-25 23:36:16` | `afbe79712cb2bf569b4ae52c32a55af11b9c22ec9b7b06a091185f48f856957a` |

- Status recorded: `"status": "failed"`, `"completed_run_ids": []`, `"failed_run_id": "stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1"`, `"run_process_status": "output_failure"`, `"error": "PilotExecutionError: worker confirmation was cancelled or did not match this run"`.

### 2.2 Worker Staging (`.stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1.staging-m8wjfsgs`)

| File | Bytes | Last Write Time | SHA-256 |
| :--- | :---: | :--- | :--- |
| `operator_approval.json` | `3065` | `2026-11-25 23:34:46` | `0af541ca9b375beccecb3cc5e1e682cbb51c78e5b236c2e186ecf05058c703b2` |
| `run_config.json` | `4707` | `2026-11-25 23:34:46` | `cd8d660c6358cdf2f1408d84bad3c206d62c0f3dda432a564d25cc3f7d14faf4` |
| `source_identity.json` | `2476` | `2026-11-25 23:34:46` | `8e02f417bfb3fffd8e40631c8e3e358ec4b5baa192ca5a7260e6b2a7cbe62b18` |

- **Absent**: `worker_operator_confirmation.json`, `supervision.json`, `worker_stdout.log`, `worker_stderr.log`, `worker_result.json`, `model.joblib`, `prototypes.json`, `sample_assignments.parquet`.

---

## 3. Published Runs & Frozen Artifact Verification

- `p2_pilot_v1/runs/` contains only the 5 staging directories (`0gs49c5r`, `85u2fa52`, `s72aa30w`, `jks07xdj`, `grj3paq5`). No `stage4b_p2_pilot_core6_v1_six_run` directory exists (`0 / 6` published).
- `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json` SHA-256: `5054AC26178497121A5AF59ED5B1AC00A1FF04B16AAAE0C9B1FA8770E56AE32B` (**UNCHANGED**).
- `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1_anchor.json` SHA-256: `9F40E4444452A76CA98E30169FB85E17358E289B49B622BEA5CADE92A1220299` (**UNCHANGED**).

---

## 4. Smallest Safe Corrective Action

- **No code change required to retry**: In native foreground PowerShell, widen the terminal window (or maximize PowerShell) before running so the 256-character `CONFIRM RUN ...` line does not wrap across multiple lines when copying, and ensure no trailing space is included when pasting.
- *(Optional future hardening, only if separately authorized)*: Strip leading/trailing spaces/tabs on `supplied` in `request_local_operator_approval` and `request_worker_operator_confirmation` without altering the required phrase or hash checks.
