# Phase 4.1 — Failed Attestation Investigation (Read-Only)

**Investigation Date**: 2026-11-25  
**Experiment ID**: `stage4b_p2_pilot_core6_v1`  
**Failed Staging Directory**: `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-jks07xdj`

---

## Conclusion: **SAFE TO RETRY** *(Subject to Explicit Owner Decision & Foreground Attestation)*

No worker process was launched, no K-Prototypes fit started, no artifacts were published, and all frozen configurations and sample anchor files remain intact. From a state, data, and artifact-integrity standpoint, a fresh owner-operated foreground invocation is **SAFE TO RETRY** (per Phase 4.1 rules, the agent will not automatically retry without owner action).

---

## 1. Confirmation-Reading Implementation & Rejection Cause

Inspected `src/schememmatch/p2_bench.py`:
- `_local_approval_phrase` (lines 497–498) constructs the exact expected string:
  ```text
  APPROVE stage4b_p2_pilot_core6_v1 9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299 db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900
  ```
- `request_local_operator_approval` (lines 610–627):
  - Displays `prompt = f"Type exactly to approve this experiment: {expected_phrase}\n> "`
  - Reads `supplied = input(prompt)` **without `.strip()`** (line 619).
  - Performs strict byte-exact equality `if supplied != expected_phrase:` (line 626).
  - On mismatch (including any leading/trailing whitespace, typo, or empty input), raises `PilotExecutionError("explicit local operator confirmation was missing or mismatched")`.

---

## 2. Worker & Estimator Execution Status

- In `execute_selected_run` (`src/schememmatch/p2_bench.py`, lines 2208–2223), `request_local_operator_approval()` is called at **line 2208**, **before** `validate_runtime_environment` (line 2212), `resolve_resource_limits` (line 2216), per-run staging directory creation (line 2220), and worker subprocess launch (`stage4b_p2_bench_worker.py`, line 2223+).
- **Result**: **0 worker processes launched**, **0 K-Prototypes fits started**, and **no `sample_positions_v1.json` generated**.

---

## 3. Failed Staging Directory Inspection

Inspected `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/.stage4b_p2_pilot_core6_v1.six-run-staging-jks07xdj`:

| File | Size (Bytes) | Last Write Time | Contents Summary |
| :--- | :---: | :--- | :--- |
| `experiment_failure.json` | `721` | `2026-11-25 23:21:34` | `status: "failed"`, `completed_run_ids: []`, `failed_run_id: "stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1"`, `error: "PilotExecutionError: explicit local operator confirmation was missing or mismatched"` |
| `experiment_progress.json` | `721` | `2026-11-25 23:21:34` | Identical status/failure JSON (`stage4b_p2_six_run_progress_v1`) |

No per-run subdirectories, `run_config.json`, `supervision.json`, `worker_result.json`, `model.joblib`, `prototypes.json`, or `sample_assignments.parquet` exist.

---

## 4. Published Run Directories & Partial Publication Check

Inspected `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/`:
- Contains only 4 staging directories (`.stage4b_p2_pilot_core6_v1.six-run-staging-{0gs49c5r, 85u2fa52, s72aa30w, jks07xdj}`).
- Target publication directory `stage4b_p2_pilot_core6_v1_six_run` does **not** exist.
- **0 / 6 runs published; zero partial publication.**

---

## 5. Frozen Configuration & Sample Anchor Integrity

| File | Verified SHA-256 | Status |
| :--- | :--- | :--- |
| `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json` | `5054AC26178497121A5AF59ED5B1AC00A1FF04B16AAAE0C9B1FA8770E56AE32B` | **UNCHANGED** |
| `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1_anchor.json` | `9F40E4444452A76CA98E30169FB85E17358E289B49B622BEA5CADE92A1220299` | **UNCHANGED** |

---

## 6. No-Retry Policy & Exact Safe Next Action

- Under Phase 4.1 governance (*"Do not automatically retry or resume"*), the agent will **not** automatically re-invoke the coordinator.
- Because the failure occurred **before** any worker launch or publication (`stage4b_p2_pilot_core6_v1_six_run` is absent), the codebase and artifacts remain clean.
- **Exact Safe Next Action**: If the project owner chooses to proceed, re-run the command in native foreground PowerShell (after confirming fresh RAM $\ge 20\%$ and commit $< 85\%$) and paste the exact `APPROVE ...` phrase with **no leading or trailing spaces**:
  ```text
  APPROVE stage4b_p2_pilot_core6_v1 9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299 db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900
  ```
