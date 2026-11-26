# P2-PILOT Pre-execution Readiness Audit v1

**Audit date:** 2026-11-20 (Asia/Calcutta)
**Scope:** Read-only readiness review. No project data rows, sample positions, project-derived gamma values, or estimator results were generated or inspected.

## Executive decision

**NO-GO to request P2-PILOT execution authorization at this time.** The runtime matches the frozen environment, and the configured output and shared-sample paths were absent at audit time. However, actual input/mapping provenance has not been revalidated, and current available RAM is only marginally above the configured pre-run floor while the permitted worker working-set cap is substantially higher than currently available RAM. This audit cannot establish 20,000-row workload memory feasibility without running the prohibited estimator. Reassess machine resource readiness before requesting separate execution authorization. This is not an authorization to run the pilot.

The dry-run's `execution_ready: false` is expected: dry-run intentionally does not perform artifact provenance, resource/output preflight, or sample-artifact verification, and cannot supply the separately required `--execute` authorization.

## 1. Four-blocker investigation

| Dry-run blocker | Code path and exact behavior | Audit finding |
|---|---|---|
| Separate execution authorization | `main()` accepts `--dry-run` and `--execute` as exclusive modes; execution calls `validate_execution_authorization()`. `execute_selected_run()` independently requires `authorized=True`. | Remains a separate user authorization gate. No `--execute` was used. |
| Input and mapping provenance not checked by dry-run | `_expected_discovery_provenance()` reads the configured v2 manifest, validates its ID/status/version and Discovery-frozen vocabulary source, obtains mixed-data and mapping SHA-256 entries from `sha256_approved_discovery_validation_outputs_only`, checks the mapping file checksum and mapping document identity/split/version/categories. Worker `_load_discovery_inputs()` additionally checks the Discovery mixed file hash, manifest schema/feature order/category indices/row-count provenance, transformation metadata, mapping provenance, then reads and validates the Discovery mixed frame. | File existence was checked only. Manifest, mapping contents, and mixed-data contents/checksums were not read or recomputed in this audit. The provenance gate remains unverified until an authorized execution preflight. No Discovery rows were loaded. |
| Output destination and resource preflight not checked by dry-run | `execute_selected_run()` resolves current Windows physical-memory status and resource limits, resolves the selected final run directory, refuses an existing final directory via `_assert_output_absent()`, creates a unique sibling staging directory, validates results/artifacts, then rechecks final-path absence and renames staging into place. | Configured `runs` root and shared sample-position artifact were absent at audit time. The runner's per-run overwrite guard and staging/rename publication were inspected in source; they were not exercised against project outputs. RAM arithmetic is shown in section 4. |
| Shared ordered sample positions not generated/verified by dry-run | `make_dry_run_plan()` explicitly reports both `sample_positions_generated` and `sample_positions_reused` as false. `load_or_create_pilot_sample_positions()` validates provenance/metadata and validates existing positions, or creates a new artifact only when called with `create_if_missing=True`. | The shared artifact did not exist at audit time. This is expected before execution; dry-run did not read or create it. First authorized worker is the creation point. |

The approved frozen sampling settings observed in config and dry-run were: population 463,255, sample size 20,000, `numpy_default_rng_choice_without_replacement_v1`, seed 20261120, PCG64, no replacement, preserve returned order. Dry-run listed six configurations, serial execution, and `fit_calls: 0`.

### Input checks that remain unverified

Because no project data or input checksums were read, this audit does **not** certify:

- The configured manifest's current bytes, schema, status, ID, v2 designation, Discovery row-count evidence, or approved output checksum entries.
- Whether the manifest's mixed-data checksum matches `discovery_mixed_v2.parquet`.
- Whether the manifest's mapping checksum matches the current Discovery mapping file, or whether that mapping's identity, version, split, and vocabulary are valid.
- Whether the actual Discovery Parquet currently has the configured 463,255 rows, exact 11-column order and dtypes, finite numeric values, valid category vocabulary, or valid transformation metadata.
- Whether the environment at execution time still has the verified package versions.

On a separately authorized run, the parent reads and validates manifest/mapping provenance before output staging; the worker independently checks the mixed input SHA-256 against the manifest before loading the Discovery Parquet, checks mapping provenance and representation metadata, validates the loaded Discovery frame, then creates/reuses the sample positions. These are runtime gates, not evidence supplied by this audit.

## 2. Output destination readiness

Configured output root: `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs`. It was absent at audit time. The shared position artifact path is the parent of that root plus `sample_positions_v1.json`; it was also absent. No pilot directories or artifacts were created.

For an individual run, the runner:

1. Refuses to start if that run's final directory already exists.
2. Creates a unique `.staging-...` sibling directory.
3. Writes worker config and supervision metadata there.
4. Keeps partial output in staging for diagnosis when supervision or validation fails.
5. Validates the worker result contract and required artifacts before publication.
6. Writes the run manifest in staging, rechecks the final destination, and renames the staged directory to the final run directory.

This protects prior per-run outputs from intentional overwrite and avoids publishing incomplete results. The output root itself may legitimately exist to contain other serial run directories; protection is per immutable run ID. The publication code was inspected, not executed.

## 3. Runtime environment readiness

Commands used:

```powershell
.\.venv_kprototypes\Scripts\python.exe --version
.\.venv_kprototypes\Scripts\python.exe -c "import importlib.metadata as m, platform; print('python='+platform.python_version()); names=['numpy','kmodes','pandas','pyarrow','scipy','scikit-learn','joblib']; [print(n+'='+m.version(n)) for n in names]"
```

Observed versions all match the frozen config; no mismatch was found:

| Component | Expected | Observed |
|---|---:|---:|
| Python | 3.11.9 | 3.11.9 |
| kmodes | 0.12.2 | 0.12.2 |
| NumPy | 1.26.4 | 1.26.4 |
| pandas | 2.2.3 | 2.2.3 |
| PyArrow | 17.0.0 | 17.0.0 |
| SciPy | 1.15.3 | 1.15.3 |
| scikit-learn | 1.6.1 | 1.6.1 |
| joblib | 1.6.0 | 1.6.0 |

The command queried installed distribution metadata only. No packages were installed, removed, or changed. This verifies the current `.venv_kprototypes` snapshot, not a future process environment.

## 4. Resource readiness

The runner reads Windows `GlobalMemoryStatusEx`; `resolve_resource_limits()` rejects when available physical memory is below the configured fraction, then resolves the worker cap as the lesser of the configured absolute cap and the configured fraction of total physical RAM.

Read-only memory query:

```powershell
.\.venv_kprototypes\Scripts\python.exe -c "from src.schememmatch.p2_bench import windows_memory_status; print(windows_memory_status())"
```

Observed at audit time:

- Total physical RAM: **16,803,053,568 bytes** (about **15.65 GiB**).
- Available physical RAM: **3,840,991,232 bytes** (about **3.58 GiB**).
- Available fraction: **22.86%**.
- Configured minimum available fraction: **20%**; threshold is **3,360,610,714 bytes** (about **3.13 GiB**).
- Available headroom over the pre-run floor: **480,380,518 bytes** (about **0.45 GiB**).
- Configured working-set cap: **6,442,450,944 bytes (6 GiB)**.
- 60% of observed physical RAM: **10,081,832,141 bytes** (about **9.39 GiB**).
- Resolved cap under the runner formula: **6,442,450,944 bytes (6 GiB)**.
- Configured per-run timeout: **1,800 seconds** (30 minutes).

The pre-run memory floor passes at this snapshot, but narrowly. The permitted worker cap is approximately 1.68 times currently available physical memory. It is a ceiling, not a memory reservation or evidence that enough physical RAM is presently free. The floor check does not ensure that the worker can stay below current available RAM, and available system RAM can change before and during execution. The worker would run serially (`max_concurrent_workers: 1`); the timeout applies to each selected run invocation.

There is no measured 20,000-row memory profile, and this audit did not run an estimator. Thus the machine's suitability for a pilot cannot be established from the preflight snapshot alone. The current narrow headroom and higher cap present a material resource-pressure risk. No actual duration estimate is made. A fresh resource snapshot and a separately approved resource-readiness decision are needed before requesting pilot execution authorization.

## 5. Shared ordered sample artifact review

The helper `load_or_create_pilot_sample_positions()` is the single shared-vector path:

- The artifact path is adjacent to the configured `runs` root, named `sample_positions_v1.json`.
- Dry-run does not call it; the dry-run plan reports no creation or reuse.
- The worker calls it with `create_if_missing=True` only after the explicit execution path has loaded and validated the Discovery representation. Parent publication later calls it with `create_if_missing=False` to verify the same saved vector.
- The saved metadata binds schema ID, experiment ID, `DISCOVERY` scope, population size, sample size, method, sampling seed, PCG64, replacement/order policy, input manifest ID, and the Discovery input SHA-256.
- Existing artifacts require exact metadata types/values, a list of exactly 20,000 strict integer positions, uniqueness, range `[0, 463255)`, and an ordered-position SHA-256 match. Existing artifacts are reused unchanged; conflicting or malformed files fail closed.
- Creation uses the approved NumPy `default_rng(seed).choice(..., replace=False)` implementation, checks the returned integer vector's size/uniqueness/range, serializes the vector and digest to a same-directory temporary file, flushes and `fsync`s it, then publishes with a same-directory hard link. Hard-link publication is atomic and fails instead of replacing an existing file; a concurrent winner is read and validated. Temporary staging is cleaned in `finally` when possible.
- Each worker receives positions from that artifact and records the ordered-vector digest; the parent requires assignment positions to equal the shared vector. The six runs have serial configuration and use the same experiment-level artifact path, so successful runs are constrained to the identical ordered positions.

**Safeguard limitation:** the artifact checksum detects accidental/tampered position changes only if the stored digest is not also recomputed. The code verifies content against its embedded digest and metadata, but does not regenerate the expected vector on reuse and compare it to the saved vector. Exact replay therefore relies on the protected artifact and recorded checksum. Also, the helper's atomic hard-link behavior is fail-closed if the filesystem does not support same-directory hard links; that has not been tested for this actual output location. No artifact was created or inspected during this audit.

## 6. Commands and evidence

Commands actually run (read-only):

```powershell
git branch --show-current
git rev-parse HEAD
git status --short
git diff --cached --name-status
Get-Content configs/general_clustering/stage4b_phase2/p2_pilot_v1.json
Get-Content src/schememmatch/p2_bench.py   # targeted function ranges and module constants
Get-Content scripts/experiments/general_clustering/run_stage4b_p2_bench.py
Test-Path for configured input, manifest, mapping, output-root, shared-sample, and report paths
.\.venv_kprototypes\Scripts\python.exe --version
.\.venv_kprototypes\Scripts\python.exe -c "import importlib.metadata as m, platform; ..."
.\.venv_kprototypes\Scripts\python.exe -c "from src.schememmatch.p2_bench import windows_memory_status; print(windows_memory_status())"
.\.venv_kprototypes\Scripts\python.exe scripts/experiments/general_clustering/run_stage4b_p2_bench.py --dry-run
```

Dry-run exited **0**, reported `execution_ready: false`, `fit_calls: 0`, sampling policy `FROZEN`, `sample_positions_generated: false`, and `sample_positions_reused: false`. The configured input, manifest, and mapping paths existed by metadata only. Their contents and checksums were not accessed. The configured output root and shared position artifact were absent before report creation.

Repository state at inspection: branch `master`, HEAD `ff3c0fa455ef82cc821d4e6da31024228e65464b`. No staged paths were present. Numerous pre-existing untracked paths were present; they were preserved.

## 7. Remaining risks and prerequisites

1. **Resource readiness is the current decision blocker.** Available RAM barely exceeds the configured pre-run floor and is below the configured process cap. Do not infer a safe fit from this check; reassess under a suitable machine state or obtain an explicit resource-policy decision before execution authorization.
2. **Input integrity is not certified by this audit.** The runtime checks are implemented, but the current manifest/mapping/input hashes and Discovery data validation were deliberately not run/read here.
3. **Output and sample-artifact checks are time-of-execution checks.** Their absence was observed now, not guaranteed later. The runner rechecks run-output absence; sample publication uses no-overwrite atomic linking.
4. **No execution authorization was provided.** A frozen configuration is not execution permission. The parent requires `--execute` and a selected run ID, and execution must be separately authorized.
5. **Telemetry does not establish workload suitability in advance.** The 6 GiB cap and 30-minute timeout are controls, not predictions. Do not claim a future process will finish or remain within the cap based on this audit.

No Validation or Holdout values, assignments, or artifacts were accessed. No estimator/model was fitted, predicted, or deserialized. No sample positions, project matrices, gamma, or pilot outputs were generated. No packages were changed. No files were staged or committed.
