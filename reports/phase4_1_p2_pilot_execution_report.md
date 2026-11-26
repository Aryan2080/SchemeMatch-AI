# SchemeMatch — Phase 4.1: Authorized Controlled P2-PILOT Execution Report

**Report Timestamp (UTC)**: `2026-11-25T17:48:08Z`  
**Experiment ID**: `stage4b_p2_pilot_core6_v1`  
**Execution Authorization**: Owner-authorized Phase 4.1 (`ARYAN-SCHEMEMATCH-P2PILOT-APPROVAL-20261124-01`)  
**Status**: **AWAITING OWNER INTERACTIVE FOREGROUND ATTESTATION (`0 / 6` RUNS EXECUTED / PUBLISHED)**

---

## 1. Fresh Preflight Measurements (`2026-11-25T17:48:08.301Z`)

| Metric | Measured Value | Threshold | Status |
| :--- | :--- | :--- | :--- |
| **Total Physical RAM** | `16,803,053,568` B (`15.65 GiB`) | — | **PASS** |
| **Available Physical RAM** | `5,183,655,936` B (**`4.83 GiB`** / **`30.85%`**) | `>= 20.00%` | **PASS** (`+10.85%` headroom) |
| **System Commit Utilization** | **`70.34%`** (`12.52 GB / 17.80 GB`) | `< 85%` warn / `< 90%` stop | **PASS** |
| **D: Drive Free Space** | **`11.79 GiB`** | `>= 5.00 GiB` | **PASS** |
| **Competing Python / Node Processes** | `0` active | `max_concurrent_workers: 1` | **PASS** |

---

## 2. Shared Sample Anchor & Receipt Verification

- **Anchor File**: `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1_anchor.json`
- **Approval Reference**: `ARYAN-SCHEMEMATCH-P2PILOT-APPROVAL-20261124-01` (`approval_status: "approved"`)
- **Ordered Positions SHA-256**: `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900`
- **Anchor Receipt File SHA-256**: `9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299`

---

## 3. Why Execution Paused for Owner Foreground Input

In `src/schememmatch/p2_bench.py` (`request_local_operator_approval`, lines 611–620), the coordinator enforces:
- `sys.stdin.isatty() is True` (`"parent experiment approval requires an interactive foreground terminal"`), and
- Interactive `input(prompt)` requiring the owner to type the exact attestation phrase (`APPROVE ...`).

Per Phase 4.1 governance, approval input was **not** simulated or injected.

---

## 4. Six-Run Execution Status (`0 / 6` Published)

| Run # | Run ID | Gamma Multiplier | Estimator Seed | Status |
| :---: | :--- | :---: | :---: | :--- |
| 1 | `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1` | `0.5` | `20261109` | **NOT EXECUTED** (awaiting owner foreground prompt) |
| 2 | `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1` | `1.0` | `20261109` | **NOT EXECUTED** |
| 3 | `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1` | `2.0` | `20261109` | **NOT EXECUTED** |
| 4 | `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261110_v1` | `0.5` | `20261110` | **NOT EXECUTED** |
| 5 | `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261110_v1` | `1.0` | `20261110` | **NOT EXECUTED** |
| 6 | `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261110_v1` | `2.0` | `20261110` | **NOT EXECUTED** |

**Final Published-Run Count**: **`0 / 6`**

---

## 5. Exact Owner Foreground PowerShell Command

To execute the six-run experiment in native foreground PowerShell and enter the interactive attestation phrase directly:

```powershell
Set-Location D:\Unsupervised
& "D:\Unsupervised\.venv_kprototypes\Scripts\python.exe" "scripts\experiments\general_clustering\run_stage4b_p2_bench.py" --execute --sample-source in_memory --sample-anchor-receipt-sha256 "9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299"
```
