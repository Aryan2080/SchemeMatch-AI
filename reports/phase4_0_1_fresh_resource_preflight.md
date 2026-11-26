# SchemeMatch — Phase 4.0.1: Fresh P2-PILOT Resource Preflight

**Preflight Timestamp (UTC)**: `2026-11-25T17:41:43.173Z`  
**Repository**: `D:\Unsupervised`  
**Scope**: Strictly read-only resource and environment preflight. No sample vector was generated, no Discovery rows were loaded, no gamma was computed, and no worker, estimator, or coordinator was launched.

---

## 1. Preflight Recommendation: **GO** (Readiness Evidence Only)

All frozen machine-resource, disk-space, process-isolation, and runtime-environment thresholds pass at this snapshot.

> **Important**: A **GO** result is a readiness measurement only. It is **not** execution authorization (`--execute` remains separately unauthorized).

---

## 2. Fresh Resource Measurements vs. Frozen Thresholds

Measured via `src.schememmatch.process_telemetry.WindowsSystemMemoryReader` (`.venv_kprototypes`) and PowerShell `Get-PSDrive` / `Get-Process`:

| Metric | Previous Audit (`17:22:44Z`) | Fresh Preflight (`17:41:43Z`) | Frozen Threshold | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Total Physical RAM** | `15.65 GiB` (`16,803,053,568` B) | `15.65 GiB` (`16,803,053,568` B) | — | **PASS** |
| **Available Physical RAM** | `2.57 GiB` (`16.42%`) | **`5.06 GiB` (`32.33%`)** | **`>= 20.00%`** (`3.13 GiB`) | **PASS** (`+12.33%` / `+1.93 GiB` headroom) |
| **System Commit Utilization** | `87.12%` (Warning) | **`67.24%`** (`11.97 GB / 17.80 GB`) | Warning `>= 85%`, Hard Stop `>= 90%` | **PASS** (`17.76%` below warning) |
| **D: Free Space** | `11.79 GiB` | **`11.79 GiB`** (`12,664,475,648` B) | **`>= 5.00 GiB`** | **PASS** (`+6.79 GiB` headroom) |
| **Worker Working-Set Cap** | `6.00 GiB` | `6.00 GiB` (`6,442,450,944` B) | `min(6 GiB, 60% RAM)` | **VERIFIED** (ceiling; `0.94 GiB` above current free physical RAM) |
| **Competing Python / Node / Worker Processes** | None detected | **None detected** (`0` active) | `max_concurrent_workers: 1` | **PASS** |

---

## 3. Frozen Environment Verification (`.venv_kprototypes`)

Inspected `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe` metadata (no packages installed or modified):

| Package / Runtime | Frozen Config (`p2_pilot_v1.json`) | Observed | Status |
| :--- | :--- | :--- | :--- |
| Python | `3.11.9` | `3.11.9` | **PASS** |
| `numpy` | `1.26.4` | `1.26.4` | **PASS** |
| `kmodes` | `0.12.2` | `0.12.2` | **PASS** |
| `pandas` | `2.2.3` | `2.2.3` | **PASS** |
| `pyarrow` | `17.0.0` | `17.0.0` | **PASS** |
| `scipy` | `1.15.3` | `1.15.3` | **PASS** |
| `scikit-learn` | `1.6.1` | `1.6.1` | **PASS** |
| `joblib` | `1.6.0` | `1.6.0` | **PASS** |

---

## 4. Existing `P2-PILOT` Staging & Published-Run State

Inspected `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/`:
- **Published Runs**: **`0 / 6`** real runs published.
- **Shared Sample Position Artifact**: `sample_positions_v1_anchor.json` is present (`2026-11-24`); `sample_positions_v1.json` is absent (not yet generated).
- **Existing Staging Directories**: Three untouched staging directories from `2026-11-24` remain preserved in `p2_pilot_v1/runs/`:
  - `.stage4b_p2_pilot_core6_v1.six-run-staging-0gs49c5r`
  - `.stage4b_p2_pilot_core6_v1.six-run-staging-85u2fa52`
  - `.stage4b_p2_pilot_core6_v1.six-run-staging-s72aa30w`
