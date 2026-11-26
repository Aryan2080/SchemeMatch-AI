# SchemeMatch Sprint 9 — Fresh Read-Only Execution Preflight

**Decision: `NO_GO`**
**Observation time (UTC):** 2026-11-24, approximately 04:12:02–04:12:27 UTC
**Repository:** `D:\Unsupervised`
**Branch / HEAD:** `master` / `ff3c0fa455ef82cc821d4e6da31024228e65464b`

## Executive result

The frozen configuration, intended Python environment, mixed artifact, category mapping, sample-anchor receipt, and separate approval record passed the read-only checks. Physical-memory availability was 34.43%, above the 20% minimum. **System commit was 90.1943%, above the 90% hard stop**, so the machine is NO-GO for execution review at this observation. Do not start the experiment while this hard-stop condition holds.

The configured output root does not exist. The final experiment destination is absent, so no collision was found. Writeability could not be established without creating a test file, which this task prohibits. Available disk space was observed, but the workload's required disk capacity cannot be estimated from existing evidence.

This is a fresh, manually collected read-only assessment; the existing coordinator was not invoked. A GO result would not prove that the workload fits, and this report does not authorize execution.

## Read-only method and execution-path inspection

The following direct helpers were used because they do not launch the experiment or decode feature rows:

- `load_pilot_config()` reads and validates the small JSON configuration (`src/schememmatch/p2_bench.py:194`).
- `validate_runtime_environment()` checks interpreter and installed package metadata (`p2_bench.py:1592`).
- `_sha256()` streams exact file bytes in 1 MiB blocks (`p2_bench.py:1580`).
- `WindowsSystemMemoryReader.read()` calls Windows telemetry APIs and returns physical-memory and system-commit counters (`src/schememmatch/process_telemetry.py:85`); `windows_memory_status()` independently reads physical totals (`p2_bench.py:1551`).
- `load_sample_anchor_receipt()` reads only the receipt bytes, checks their SHA-256, parses its JSON and validates the receipt (`p2_bench.py:904`).
- `generate_anchored_sample_positions_in_memory()` regenerates the frozen vector without artifact I/O (`p2_bench.py:449`).
- `build_execution_source_identity()` reads the allowlisted source/configuration files and Git state, without writing (`p2_bench.py:1707`).

There is no standalone read-only execution-preflight entry point in the inspected runner. `execute_selected_run()` also requests interactive approval, creates run staging, writes provenance files and invokes the supervisor (`p2_bench.py:2135–2358`). `execute_six_run_experiment()` creates the output root and experiment staging before calling run execution (`p2_bench.py:2362–2508`). The worker entry point creates staging and log files (`scripts/experiments/general_clustering/stage4b_p2_bench_worker.py:20–43`). Those paths were inspected but not invoked.

`_load_discovery_inputs()` is not a metadata-only helper: after checksum and metadata checks it calls `pd.read_parquet()` and validates the mixed frame (`p2_bench.py:2511–2552`). It was not called. No Parquet reader was called.

## Resource observations

### Physical memory

Two read-only Windows observations were obtained seconds apart. `windows_memory_status()` reported total physical RAM of **16,803,053,568 bytes** and available physical RAM of **5,785,387,008 bytes (5.388 GiB, 34.4306%)**. The system reader independently reported 5,785,305,088 bytes available (34.4301%). The 20% physical-memory floor passes.

### System commit

`WindowsSystemMemoryReader.read()` reported:

| Metric | Observation |
|---|---:|
| Commit used | 17,915,994,112 bytes |
| Commit limit | 19,863,769,088 bytes |
| Commit utilization | **90.1943%** |
| Warning threshold | 85% |
| Hard-stop threshold | 90% |
| Reading timestamp | `2026-11-24T04:12:02.903Z` |
| Measurement status | `complete` |

The reading was fresh (within the configured five-second maximum age) and internally consistent. It exceeds the hard stop, so resource status is **NO-GO**, not merely a warning. At 85% to below 90%, policy records a warning and requires owner review or deferral; at or above 90%, policy hard-stops.

### Supervisor and workload limits

Source constants remain: 20% available physical-memory floor (`p2_bench.py:87`), 85% commit warning and 90% commit hard stop (`p2_bench.py:99–101`), 6 GiB worker working-set cap (`p2_bench.py:85`), and 1,800-second timeout (`p2_bench.py:57`). `execute_selected_run()` resolves the process cap and timeout before worker invocation (`p2_bench.py:2199–2231`). `invoke_supervised_worker()` passes both system-memory thresholds to `supervise_process()` (`p2_bench.py:1515–1531`).

The supervisor obtains a system-memory observation before launching the process and refuses launch when it is invalid, stale, below the physical-memory floor, or at/above the commit hard stop (`process_telemetry.py:620–704`). During execution it samples system memory periodically and checks physical availability and commit (`process_telemetry.py:801–858, 958–970`), alongside worker working-set sampling. Commit warning at 85% is recorded and may continue; commit hard stop or physical pressure requests worker termination. Telemetry and termination failures are treated as incomplete/failing supervision. `process_run_state()` and the run publication gate reject incomplete or exceeded memory evidence (`p2_bench.py:1386–1512`).

The coordinator stages progress before a worker's supervised prelaunch check. A hard stop prevents worker launch and successful run/experiment publication, but a future authorized attempt could leave failure/staging evidence. No worker existed to terminate in this preflight.

The worker reads and validates the full 463,255-row Discovery mixed frame before selecting the 20,000-row fit sample. It calculates the gamma reference using the full Discovery numerical matrix, then selects sample rows for fitting (`p2_bench.py:2630–2642`). Thus the 20,000-row estimator sample is not the full memory requirement. Actual workload memory and runtime remain unmeasured; the 6 GiB process cap does not prove that the workload will complete.

### Disk and output paths

Read-only `System.IO.DriveInfo` observation for D: at `2026-11-24T04:12:27.0559001Z`:

| Metric | Observation |
|---|---:|
| Volume capacity | 170,007,719,936 bytes |
| Available space | 12,635,795,456 bytes (11.768 GiB) |
| Configured output root | `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs` — absent |
| Expected final experiment directory | `.../runs/stage4b_p2_pilot_core6_v1_six_run` — absent |
| Existing matching experiment staging directories | None observed under the output root (root absent) |
| Parent directory | Present |
| Writeability | Not tested; no test file/directory was created |

The `Get-CimInstance` volume query was denied by the environment; the read-only `DriveInfo` query supplied capacity and free-space values instead. No required disk threshold or expected output size is established in source/evidence, so sufficiency is **unverified**. No writeability claim is made from directory existence or permissions alone.

## Environment

Interpreter was invoked explicitly as `.venv_kprototypes\Scripts\python.exe`; ambient `VIRTUAL_ENV` was not used.

| Component | Expected | Observed | Result |
|---|---:|---:|---|
| Python | 3.11.9 | 3.11.9 | PASS |
| kmodes | 0.12.2 | 0.12.2 | PASS |
| NumPy | 1.26.4 | 1.26.4 | PASS |
| pandas | 2.2.3 | 2.2.3 | PASS |
| PyArrow | 17.0.0 | 17.0.0 | PASS |
| SciPy | 1.15.3 | 1.15.3 | PASS |
| scikit-learn | 1.6.1 | 1.6.1 | PASS |
| joblib | 1.6.0 | 1.6.0 | PASS |

OS reported by Python: Windows 10 build 10.0.26100; logical CPU count: 16. No workload or system-load probe was run.

## Frozen configuration

`load_pilot_config()` accepted the configured JSON. It enforces Discovery-only scope, the 20,000 sample, frozen sampling settings, exact six-run Cartesian product, representation order, environment pins, and resource limits (`p2_bench.py:194–346`). The source identity was also computed read-only.

Verified values: population 463,255; sample 20,000; uniform `numpy_default_rng_choice_without_replacement_v1`; seed 20261120; PCG64; no replacement; preserve NumPy returned order; six configurations with k=4, Cao, n_init=1, n_jobs=1, max_iter=50; estimator seeds 20261109/20261110 crossed with gamma multipliers 0.5/1.0/2.0. No configuration values changed.

## Source identity and Git

The P2-BENCH allowlist includes `src/schememmatch/p2_manifest_audit.py`, the runner, worker, telemetry, representation code, package initializer, and the selected config (`p2_bench.py:76–83`). The source identity helper completed with:

- Git HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- Allowlisted execution worktree state: `dirty`.
- Configuration SHA-256: `5054ac26178497121a5af59ed5b1ac00a1ff04b16aaae0c9b1fa8770e56ae32b`.
- Source-bundle SHA-256: `56680c6b5a8e1451d36022968bd2c27d1202525f6348137f77075b74f225bea6`.

These hashes are integrity observations of current disk bytes and scoped Git state, not authenticated provenance or proof of exact loaded code.

## Discovery artifact and receipt integrity

Manifest identity/status/version were `stage4b_p2_dv_representation_v2` / `validated` / `v2`; its Discovery row metadata declares expected and actual rows as 463,255. `_manifest_checksum()` read the declared checksums from the manifest schema; `_sha256()` streamed the two files as opaque bytes, without parsing Parquet.

| Artifact | Size | Manifest-declared SHA-256 | Independently observed SHA-256 | Result |
|---|---:|---|---|---|
| `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet` | 6,191,992 bytes | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | PASS |
| `reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_category_mapping_v2.json` | 1,723 bytes | `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668` | `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668` | PASS |

The sample-anchor receipt was reopened in binary mode and validated using its observed raw-byte digest. Positions were regenerated only in memory.

| Receipt evidence | Value |
|---|---|
| Path | `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1_anchor.json` |
| Size | 803 bytes |
| Expected and observed raw-byte SHA-256 | `9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299` |
| Ordered sample-position SHA-256 | `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900` |
| Receipt load/validation | PASS |
| Approval reference/status | `ARYAN-SCHEMEMATCH-P2PILOT-APPROVAL-20261124-01` / `approved` |
| Separate approval record | Present; receipt digest, approval reference, and sample digest agree |

The record is a local project-owner declaration record, not an authenticated signature. Matching digests establish current byte integrity against the declarations, not historical generation or trusted origin.

## Output staging and publication behavior

Inspected source uses experiment-level staging and a final-directory absence check. `execute_six_run_experiment()` creates the configured output root and a unique `.stage4b_p2_pilot_core6_v1.six-run-staging-*` directory, writes progress metadata, and invokes six serial run executions (`p2_bench.py:2392–2419`). Each run writes into a temporary run staging directory with source/config/approval/supervision metadata and worker outputs; individual frozen runs are kept within experiment staging (`p2_bench.py:2201–2358`). After all six manifests exist and the six-run manifest audit passes, the coordinator writes an experiment manifest, rechecks the final destination, and renames the whole experiment staging directory into place (`p2_bench.py:2444–2487`). Existing destinations are refused by `_assert_output_absent()` (`p2_bench.py:1881`).

The source provides a final absence check and directory rename, but it does not establish writeability or disk durability in this read-only assessment. A concurrent creator between the final existence check and rename remains a race to be handled by the filesystem operation; no concurrent publication test was run here. There is no automatic cleanup of failed experiment staging; it is retained as evidence.

## Decision matrix

| Gate | Result | Evidence | Remaining issue |
|---|---|---|---|
| Physical memory | PASS | 34.43% available; 20% floor | Recheck only immediately before a separately authorized attempt |
| System commit | **FAIL — hard stop** | 90.1943%; hard stop is 90% | Defer; obtain fresh telemetry later |
| Worker cap / timeout | PASS (source/config) | 6 GiB / 1,800 seconds | Does not prove workload fits |
| Disk capacity | NOT VERIFIED for sufficiency | 11.768 GiB free on D: | Required output size is not evidenced |
| Python environment | PASS | All pinned versions match | None observed |
| Frozen configuration | PASS | Parser accepted exact six-run design | No changes permitted |
| Source identity | PASS with dirty-state disclosure | Bundle digest computed; scoped worktree is dirty | Integrity only, not authentication |
| Mixed input checksum | PASS | Streamed file SHA-256 matches manifest | No Parquet rows read |
| Mapping checksum | PASS | Streamed file SHA-256 matches manifest | None observed |
| Sample receipt/sample digest | PASS | Raw receipt digest, validation, and in-memory digest match | Owner reference is a declaration, not a signature |
| Approval record | PASS | Record agrees on receipt digest/reference/sample digest | Local record is not independently trusted |
| Output destination | No collision; writeability unverified | Root/final absent; parent exists | No write test allowed; root would be created by coordinator |
| Read-only checks | PASS | Only metadata, opaque bytes, telemetry, and in-memory positions | No worker or estimator was run |

## Overall decision

**`NO_GO` — system commit is at the hard stop (90.1943%).** The successful artifact/configuration checks do not override this resource stop. Output capacity sufficiency and writeability also remain unverified, and actual workload memory/runtime have not been measured.

## Limitations and unperformed operations

- No feature rows were read or decoded; the mixed Parquet file was treated as opaque bytes.
- No `_load_discovery_inputs()`, Parquet reader, preflight worker, coordinator, or benchmark worker was invoked.
- Sample positions were regenerated in memory and not persisted.
- No gamma, distances, metrics, estimator initialization, fit, or prediction occurred.
- No directories, temporary files, lock files, receipts, or experiment outputs were created by this Sprint 9 task. The existing Sprint 8B receipt and approval record were only read.
- No pytest suite or project script was run; this preflight used direct read-only metadata, hashing, configuration, receipt, sampling, and telemetry helpers after static path inspection.
- No output writeability test or disk requirement estimate was performed.
- Historical M2-F strict-validation lineage remains unverified, as accepted for this experiment; this is not proof of historical validation.
- No fresh preflight can predict whether the full Discovery matrix and fit will remain within the 6 GiB cap or 1,800-second limit.

## Repository preservation

Initial and final branch/HEAD are `master` / `ff3c0fa455ef82cc821d4e6da31024228e65464b`. The same six tracked files were modified before and after this sprint: `scripts/execute_aggregations.py`, `scripts/experiments/general_clustering/build_numerical_matrices.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`. Existing untracked work under `.agents/`, `backend/`, `configs/`, `reports/`, `scripts/`, `src/`, and `tests/` remained; the only new path for this sprint is this report. Nothing was staged or committed. `git diff --check` completed; Git emitted line-ending normalization warnings for the pre-existing modified tracked files, and none of those files were changed by this task.

**Stop condition:** Do not execute the experiment. Reconsider only after the system-commit hard stop clears, a fresh resource reading is obtained, and the owner separately reviews and authorizes the exact experiment.
