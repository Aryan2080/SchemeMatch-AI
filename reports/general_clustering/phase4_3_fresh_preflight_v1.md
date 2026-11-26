# SchemeMatch Phase 4.3 — Fresh P2-PILOT Readiness Preflight

**Status:** Strictly read-only preflight inspection (no K-Prototypes, coordinator, or worker executed)  
**Final Readiness Decision:** **`GO FOR OWNER REVIEW`** *(permits owner review only; does not authorize execution)*

---

## 1. Timestamp and Environment

- **Preflight Timestamp (UTC):** `2026-11-25T19:19:34.094Z` (Local IST: `2026-11-26T00:49:34+05:30`)
- **Platform:** Windows (`win32`)
- **Repository Root:** `D:\Unsupervised`
- **Configuration Path:** `D:\Unsupervised\configs\general_clustering\stage4b_phase2\p2_pilot_v1.json`

---

## 2. Resource Measurements (Frozen Thresholds)

Measured via `WindowsSystemMemoryReader().read()`, `evaluate_system_memory_reading(...)`, and `shutil.disk_usage('D:\\')`:

| Resource Metric | Measured Value | Frozen Threshold | Status |
| :--- | :--- | :--- | :---: |
| **Total Physical RAM** | `16,803,053,568` B (`15.65 GiB`) | — | Observed |
| **Available Physical RAM** | `5,841,362,944` B (`5.44 GiB` / **`34.76%`**) | Minimum `20.00%` | **PASS** |
| **System Commit Limit** | `17,804,386,304` B (`16.58 GiB`) | — | Observed |
| **System Commit Usage** | `12,522,643,456` B (`11.66 GiB` / **`70.33%`**) | Warning `85%` / Hard Stop `90%` | **PASS** |
| **D: Drive Free Space** | **`11.79 GiB`** (`158.33 GiB` total) | Minimum `5.00 GiB` | **PASS** |
| **Worker Memory Limit** | `6.00 GiB` (`6,442,450,944` B) | Configured in `p2_pilot_v1.json` | **PASS** |

---

## 3. Competing-Process Assessment

Top memory-consuming processes at preflight (`Get-Process`, sorted by `WorkingSet64`):
- `Memory Compression` (`569.3 MB`), `Antigravity` (`389.5 MB`, `230.3 MB`, `131.2 MB`), `language_server` (`355.3 MB`), `MsMpEng` (`341.7 MB`), `explorer` (`332.0 MB`), `ChatGPT` (`315.8 MB`, `186.9 MB`, `130.7 MB`), `chrome` (`266.9 MB`, `166.6 MB`).
- **Assessment:** **Zero** competing Python, coordinator, or worker processes are active. System headroom (`34.76%` available RAM, `70.33%` commit) is healthy for serial one-run-at-a-time execution.

---

## 4. Environment Verification

Verified inside `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe` (`base_prefix`: `D:\Tools\Python3119`):
- **Python:** `3.11.9` (matches `p2_pilot_v1.json` `3.11.9`)
- **Packages:** `kmodes==0.12.2`, `numpy==1.26.4`, `pandas==2.2.3`, `pyarrow==17.0.0`, `scipy==1.15.3`, `scikit-learn==1.6.1`, `joblib==1.6.0` — **100% match** to `p2_pilot_v1.json`.

---

## 5. Process-Supervision Assessment

Inspected `src/schememmatch/process_telemetry.py` and `reports/general_clustering/phase4_2_process_tree_supervision_correction_v1.md`:

- **Explicit Measurement Distinctions (Not Equivalent):**
  1. **Per-process working set:** `PROCESS_MEMORY_COUNTERS_EX.WorkingSetSize` and `PeakWorkingSetSize` per PID (`observed_process_peaks_bytes`).
  2. **Aggregate current process-tree working set:** `current_working_set_bytes` = sum of `WorkingSetSize` across all live PIDs in `JobObjectBasicProcessIdList`.
  3. **Sum of individual lifetime peak working sets:** `peak_working_set_bytes` = `sum(self.process_peaks.values())` across all retained PIDs in the Job Object (conservative upper bound if peaks are non-simultaneous; captures sub-tick spikes).
  4. **Job Object peak memory usage:** `job_peak_memory_bytes` = `JOBOBJECT_EXTENDED_LIMIT_INFORMATION.PeakJobMemoryUsed` (kernel-tracked aggregate commit charge peak across the entire job).
  5. **Job Object hard memory limit:** `JobMemoryLimit` = `memory_cap_bytes + max(64 MiB, 10% of memory_cap_bytes)` = `6.60 GiB` kernel commit backstop with `JOB_OBJECT_LIMIT_JOB_MEMORY | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`.
- **Enforcement Semantics:** The `6 GiB` (`6,442,450,944` B) threshold is enforced as a **process-tree working-set limit** by the supervisor poller (triggering `TerminateJobObject` + `memory_cap_exceeded` stop procedure), backed by the **`6.60 GiB` Job Object commit limit** in the Windows kernel.
- **Remaining Limitation:** Transient `<250ms` helper processes (e.g., `joblib`/OS probes) that start and exit between poll ticks cannot have PSAPI handles opened after exit; they remain kernel-constrained by `JobMemoryLimit`, are included in `job_peak_memory_bytes`, and are explicitly counted in `unobserved_short_lived_process_count`.

---

## 6. Frozen Experiment Integrity

Verified against `p2_pilot_v1.json` and `sample_positions_v1_anchor.json` (zero modifications):
- **Experiment ID:** `stage4b_p2_pilot_core6_v1` (`DISCOVERY`, `463,255` rows, `sample_size = 20,000`, `numpy_default_rng_choice_without_replacement_v1`, `seed = 20261120`, `PCG64`, `replace = false`, `preserve_order = true`).
- **Estimator Grid:** `k = 4`, `Cao`, `n_init = 1`, `max_iter = 50`, seeds `[20261109, 20261110]`, gamma multipliers `[0.5, 1.0, 2.0]`.
- **SHA-256 Identities:**
  - `p2_pilot_v1.json`: `5054ac26178497121a5af59ed5b1ac00a1ff04b16aaae0c9b1fa8770e56ae32b`
  - `discovery_mixed_v2.parquet`: `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03`
  - `discovery_category_mapping_v2.json`: `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668`
  - `sample_positions_v1_anchor.json` (`ordered_positions_sha256`): `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900`

---

## 7. Existing Run & Staging Status

- **Publication Root (`D:\Unsupervised\data\processed\general_clustering\stage4b_phase2\p2_pilot_v1\runs\`):** **0 published runs** (`published: false`).
- **Staging Directories:** 8 historical `.six-run-staging-*` directories exist (`0gs49c5r`, `1cm7grtk`, `4o11h1ts`, `85u2fa52`, `grj3paq5`, `jks07xdj`, `s72aa30w`, `zykzdfzl`), preserved untouched.
- **Run Status in `.stage4b_p2_pilot_core6_v1.six-run-staging-1cm7grtk`:**
  1. `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261109_v1`: **Verified in staging** (completed under old single-PID supervisor; not published).
  2. `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261109_v1`: **Verified in staging** (completed under old single-PID supervisor; not published).
  3. `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261109_v1`: **Failed** (`worker confirmation was cancelled or did not match this run`) — **pending**.
  4. `stage4b_p2_pilot_kproto_k4_gm0p5_seed20261110_v1`: **Pending** (not yet executed).
  5. `stage4b_p2_pilot_kproto_k4_gm1p0_seed20261110_v1`: **Pending** (not yet executed).
  6. `stage4b_p2_pilot_kproto_k4_gm2p0_seed20261110_v1`: **Pending** (not yet executed).

---

## 8. Outstanding Risks

1. **Interactive Worker Confirmation:** Prior run 3 (`gm2p0`) failed on interactive worker confirmation; owner must run in foreground PowerShell and supply exact per-run confirmation phrases.
2. **Staged Run 1 & 2 Telemetry:** Because Runs 1–2 in `1cm7grtk` ran under the pre-4.2 single-PID supervisor, a fresh 6-run execution under the corrected Phase 4.2 Job Object supervisor is required for full 6-run publication.

---

## 9. Final Readiness Decision

**`GO FOR OWNER REVIEW`**
