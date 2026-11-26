# SchemeMatch — Phase 4.0: Real-Data Clustering Readiness & Pipeline Audit

**Audit Date**: 2026-11-25  
**Scope**: Read-only inspection, resource-readiness measurement, and planning for the frozen `P2-PILOT` experiment. No real-data clustering was executed, and no frozen configurations, sample anchors, models, or backend eligibility files were modified.

---

## 1. Current Repository State

- **Git Branch**: `master` — **VERIFIED**
- **HEAD Commit**: `ff3c0fa455ef82cc821d4e6da31024228e65464b` — **VERIFIED**
- **Tracked Modifications (6 files)**: `scripts/execute_aggregations.py`, `scripts/experiments/general_clustering/build_numerical_matrices.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, `tests/general_clustering/test_p2_bench_process_telemetry.py` — **VERIFIED**
- **Untracked Directories/Files**: Includes `backend/`, `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json`, `scripts/ingest_ml_clusters_to_backend.py`, `src/schememmatch/p2_bench.py`, `src/schememmatch/p2_manifest_audit.py`, `scripts/experiments/general_clustering/run_stage4b_p2_bench.py`, `scripts/experiments/general_clustering/stage4b_p2_bench_worker.py`, and audit reports under `reports/`. All preserved untouched — **VERIFIED**.

---

## 2. Existing Pipeline Components & Status

| Component | Location | Status | Notes |
| :--- | :--- | :--- | :--- |
| **ASUSE Raw Data** | `CSV_ASUSE2025/CSV_ASUSE2025/asuseL2.csv` | **PRESENT BUT NOT VERIFIED** | Read-only raw input; not re-scanned during this audit. |
| **Stage 1B Numerical Matrices** | `data/processed/general_clustering/matrices/core6_discovery.parquet` | **PRESENT BUT NOT VERIFIED** | Referenced in P2-DV v2 manifest (`463,255` Discovery rows). |
| **P2-DV v2 Mixed Feature Matrix** | `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet` | **VERIFIED** | Present (`6,191,992` bytes, `2026-11-18`). |
| **P2-DV v2 Manifest & Mapping** | `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_dv_representation_manifest_v2.json`, `discovery_category_mapping_v2.json` | **VERIFIED** | Manifest `stage4b_p2_dv_representation_v2` (`status: "validated"`, `463,255` Discovery rows, `99,255` Validation rows). |
| **K-Prototypes Runner & Worker** | `scripts/experiments/general_clustering/run_stage4b_p2_bench.py`, `stage4b_p2_bench_worker.py`, `src/schememmatch/p2_bench.py` | **VERIFIED** | Parent/worker architecture with fail-closed validation and staging/rename publication. |
| **Resource Telemetry & Supervision** | `src/schememmatch/process_telemetry.py` | **VERIFIED** | Windows `GlobalMemoryStatusEx` + PSAPI working-set supervision. |
| **Manifest & Source Identity Audit** | `src/schememmatch/p2_manifest_audit.py` | **VERIFIED** | Validates six-run consistency and source file digests. |
| **Frozen Runtime Environment** | `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe` | **VERIFIED** | Python `3.11.9`, `kmodes==0.12.2`, `numpy==1.26.4`, `pandas==2.2.3`, `pyarrow==17.0.0`, `scipy==1.15.3`, `scikit-learn==1.6.1`, `joblib==1.6.0`. |
| **Shared Sample Anchor** | `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1_anchor.json` | **PRESENT BUT NOT VERIFIED** | Present on disk; `sample_positions_v1.json` not yet generated (**NOT EXECUTED**). |
| **P2-PILOT Published Runs** | `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/` | **NOT EXECUTED** | Contains only 3 prior `.stage4b_p2_pilot_core6_v1.six-run-staging-*` staging folders; 0 published run directories. |

---

## 3. Frozen `P2-PILOT` Configuration Verification

Inspected `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json` (**VERIFIED**):
- **Experiment ID**: `stage4b_p2_pilot_core6_v1` (Scope: `DISCOVERY`)
- **Discovery Population Size**: `463,255` rows (per `sampling_policy.decision_note` & P2-DV v2 manifest)
- **Sample Size**: `20,000` rows
- **Sampling Policy (`FROZEN`)**: `numpy_default_rng_choice_without_replacement_v1`, seed `20261120`, bit generator `PCG64`, `replace: false`, `preserve_order: true`
- **Feature Matrix Dimensions & Order**: 11 columns (`6` scaled CORE6 numeric float64 + `5` nominal categorical strings at indices `[6, 7, 8, 9, 10]`):
  - Numeric: `receipts_component_sum_rs__scaled`, `employment_total_headcount__scaled`, `tenure_under_current_owner_at_location__scaled`, `opex_total_rs__scaled`, `gross_value_added_market_rs__scaled`, `fixed_assets_owned_market_value_rs__scaled`
  - Categorical: `ownership_form`, `nic_section`, `b2i227`, `b2i222`, `b2i223`
- **Gamma Formula (Frozen)**: `0.5 * mean_j(std_j(Xnum_Discovery))` with `std_ddof: 0` on full Discovery scaled numerical features (no real P2-PILOT gamma derived yet — **NOT EXECUTED**)
- **Cluster & Estimator Parameters**: `n_clusters: 4`, `init: "Cao"`, `n_init: 1`, `n_jobs: 1`, `max_iter: 50`
- **Six-Run Execution Plan** (`serial_one_run_per_invocation`, `max_concurrent_workers: 1`, `timeout_seconds: 1800`):
  1. `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1` (seed `20261109`, multiplier `0.5`)
  2. `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1` (seed `20261109`, multiplier `1.0`)
  3. `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1` (seed `20261109`, multiplier `2.0`)
  4. `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261110_v1` (seed `20261110`, multiplier `0.5`)
  5. `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261110_v1` (seed `20261110`, multiplier `1.0`)
  6. `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261110_v1` (seed `20261110`, multiplier `2.0`)

---

## 4. Fresh Resource-Readiness Measurements

Measured at `2026-11-25T17:22:44Z` using `WindowsSystemMemoryReader` (`.venv_kprototypes`) and PowerShell `Get-PSDrive` / `Get-Process`:

| Resource Metric | Measured Value | Frozen Threshold | Status |
| :--- | :--- | :--- | :--- |
| **Total Physical RAM** | `16,803,053,568` bytes (`15.65 GiB`) | — | **VERIFIED** |
| **Available Physical RAM** | `2,759,892,992` bytes (`2.57 GiB`, **`16.42%`**) | **$\ge 20\%$** (`3.13 GiB`) | **BLOCKED** (shortfall `0.56 GiB` / `3.58%`) |
| **System Commit Utilization** | `87.12%` (`16.33 GB / 18.74 GB` limit) | Warning `85%`, Hard Stop `90%` | **BLOCKED / WARNING** (`> 85%` warning) |
| **Worker Working-Set Cap** | `6,442,450,944` bytes (`6.00 GiB`) | `min(6 GiB, 60% RAM)` | **VERIFIED** (cap is `2.33x` current free RAM) |
| **D: Free Disk Space** | `12,662,849,536` bytes (`11.79 GiB`) | **$\ge 5.00 GiB$** | **VERIFIED** |
| **Competing Python/Node Processes** | None detected at snapshot | — | **VERIFIED** |
| **Experiment Timeout** | `1,800` seconds | `1,800` seconds | **VERIFIED** |

**Critical Memory Note**: The worker loads the full **463,255-row** Discovery matrix before selecting the 20,000-row sample and computes `gamma_ref` on the full numerical Discovery matrix. At `16.42%` available RAM and `87.12%` commit utilization, the machine fails the pre-run `20%` available RAM gate.

---

## 5. `P2-BENCH` vs. `P2-PILOT` Distinction

Recorded metrics in `reports/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_result.json` (**VERIFIED**):
- **Sample Size**: `10,000` (vs. `20,000` in P2-PILOT)
- **Gamma**: `0.4635532314231486`
- **Max Iterations**: `10` (`iteration_limit_reached: true`; convergence not achieved)
- **Objective Cost**: `42,065.11` $\rightarrow$ `33,544.89`
- **Cluster Sizes**: `571`, `4,424`, `2,948`, `2,057` (`occupied_clusters: 4`)
- **Timing**: Fit wall time `11.517s`; parent wall time `24.220s`
- **Peak RSS & Exit Code**: `null` / unavailable

`P2-BENCH` was a 10,000-row feasibility benchmark and does **not** demonstrate that `P2-PILOT` is complete or that the 20,000-row `max_iter=50` workload will fit in currently available physical RAM.

---

## 6. Execution & Publication Safety Assessment

- **Sample Anchor & Vector Isolation**: First authorized worker generates `sample_positions_v1.json` atomically; subsequent runs validate its SHA-256 and exact order — **VERIFIED**.
- **Run-Level Staging & Publication Gating**: Each run executes in an isolated `.staging-*` directory; publication to the final run directory occurs only after telemetry passes, exit code is `0`, cost decomposition reconciles within `1e-6`, and `prototypes.json` / `sample_assignments.parquet` / `model.joblib` hashes match — **VERIFIED**.
- **Failed-Run Preservation**: Failed/incomplete runs remain in staging and never publish to final run directories — **VERIFIED**.
- **Unambiguous Six-Run Distinction**: Each run uses a unique immutable `run_id` encoding `(gamma_multiplier, estimator_seed)` — **VERIFIED**.

---

## 7. Missing ML Deliverables (Planning)

1. **P2-PILOT Execution (`NOT EXECUTED`)**: Serial execution of the 6 frozen `(gamma_multiplier, estimator_seed)` runs once RAM/commit readiness is restored and explicit execution authorization is granted.
2. **Cluster Evaluation (`NOT IMPLEMENTED`)**: Post-hoc evaluation script/notebook comparing all 6 runs on cluster sizes/imbalance, numerical & categorical distributions, objective/convergence traces, gamma sensitivity (`0.5x` vs `1.0x` vs `2.0x`), initialization seed sensitivity (`20261109` vs `20261110`), and reproducibility.
3. **Cluster Intelligence (`NOT IMPLEMENTED`)**: Generation of human-readable cluster profiles, dominant categorical modes, CORE6 numerical summaries, representative beneficiary archetypes, and explicit non-eligibility disclaimers.

---

## 8. Real ML-to-Backend Integration Plan

- Existing ingestion script `scripts/ingest_ml_clusters_to_backend.py` and `Member1IntegrationAdapter` (`backend/backend/app/services/member1_adapter.py`) already implement Integration Contract v2.0.0 (**VERIFIED**).
- Once a winning P2-PILOT run is selected and evaluated:
  1. Join `sample_assignments.parquet` (row positions + cluster labels) with Discovery establishment keys (`discovery_keys_v2.parquet`) and ASUSE features into a Contract v2.0.0 batch CSV + real `model_version` metadata JSON.
  2. Run `scripts/ingest_ml_clusters_to_backend.py` against `backend/backend/schemematch.db` (non-destructively creating/updating `EnterpriseProfileVersion` cluster metadata while preserving statutory KYC fields and keeping cluster labels strictly isolated from statutory eligibility).

---

## 9. Exact Blockers

1. **Memory Preflight Blocker (`BLOCKED`)**: Available physical RAM is **`16.42%`** (`2.57 GiB`), below the mandatory **`20%`** (`3.13 GiB`) pre-run floor, and system commit utilization is **`87.12%`** (above the `85%` warning threshold).
2. **Execution Authorization Gate (`BLOCKED`)**: P2-PILOT execution requires separate explicit user authorization (`--execute`).
3. **Post-Fit Evaluation & Intelligence Tooling (`NOT IMPLEMENTED`)**: Six-run comparison and cluster intelligence reporting scripts are not yet implemented.

---

## 10. Recommended Next Action

1. **Free system RAM** (close memory-heavy background applications/tabs so available physical RAM is safely $> 25\%$ and system commit is $< 80\%$).
2. **Re-run read-only resource preflight** via `WindowsSystemMemoryReader` to confirm a clean **GO** snapshot before requesting separate execution authorization for **Phase 4.1 (Controlled Serial P2-PILOT Execution)**.
