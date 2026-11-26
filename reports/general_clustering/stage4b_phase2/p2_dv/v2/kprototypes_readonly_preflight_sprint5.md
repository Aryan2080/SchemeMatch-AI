# SchemeMatch — Fresh Read-Only Resource Preflight (Sprint 5)

**Preflight observation window:** 2026-11-23 19:23:39–19:27:10 UTC (2026-11-24 local, Asia/Calcutta)
**Machine/runtime:** Windows 10, build 10.0.26100; Intel64 Family 6 Model 186 Stepping 2; 16 logical processors.
**Decision:** `BLOCKED_READ_ONLY_PREFLIGHT_INCOMPLETE`

## 1. Executive result

The fresh read-only checks confirm that the explicitly selected `.venv_kprototypes` interpreter matches all pinned dependency versions; the frozen six-run configuration is unchanged; the P2-DV Discovery artifacts have the expected footer schemas and row counts; and the recorded Discovery membership digest matches the Sprint 3B receipt. Source identity can be constructed for the current dirty worktree, and its explicit allowlist includes `p2_manifest_audit.py`.

The preflight is **not complete and does not pass**. The expected sample-anchor receipt is absent. The configured output parent and run root are absent, and safe write access cannot be established without creating a directory or writing a test file. The existing input-verification function requires hashing the mixed Parquet bytes and then loads all Discovery feature rows; there is no dedicated metadata-only preflight path. Because this task permits metadata-only inspection and prohibits feature-row loading, I did not invoke that function or independently recompute the declared mixed-artifact checksum.

Physical memory currently passes the 20% floor. System commit is at **89.23%**, in the warning band and 0.77 percentage points below the 90% hard stop. This is a point-in-time measurement. It is not a workload memory test. The current worker loads the full 463,255-row matrix and calculates the gamma reference over all Discovery numerical rows before fitting the 20,000-row sample; memory and runtime requirements remain unmeasured.

The project owner’s acceptance of historical M2-F lineage limitations is recorded as applicable to this experiment. It remains an unverified historical fact, not evidence that past outputs were strictly validated.

## 2. Read-only method and preflight implementation review

### Method used

- Recorded branch, HEAD, and `git status --short` before inspection; checked that this report path did not exist.
- Statically inspected `src/schememmatch/p2_bench.py`, `src/schememmatch/process_telemetry.py`, the P2-BENCH runner/worker entry points, and the frozen JSON configuration.
- Called only the configuration parser, pinned-runtime checker, and explicit source-identity builder from the intended interpreter. These read the config, allowlisted source bytes, package metadata, and Git metadata; they do not access project data or start an estimator.
- Called `WindowsSystemMemoryReader.read()` and `evaluate_system_memory_reading()` directly. No worker or supervisor was started.
- Inspected only Parquet footer metadata with `pyarrow.parquet.ParquetFile`, plus the configured manifest, category mapping, scaler metadata, and Discovery membership receipt. No Parquet rows were read.
- Used path-existence checks, OS/runtime metadata, and `shutil.disk_usage`; no output directory or temporary file was created.

### Existing preflight call chain is not read-only

There is no separate read-only resource-preflight command in the inspected runner. `main()` offers `--dry-run` and `--execute` ([p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:2674)). `make_dry_run_plan()` is config-only and explicitly says that resource, input, output, and anchor checks have not been performed ([p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:369)). It is not a preflight.

The execution path is not safe to invoke for this task:

- `execute_six_run_experiment()` creates the configured output root and staging directory, and writes progress/manifest files ([p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:2346), [p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:2375)). It then calls six selected runs and may launch workers.
- `execute_selected_run()` generates the in-memory sample, verifies the anchor, asks for interactive approval, validates runtime/source identity, reads resource telemetry, creates staging, writes records, and invokes the supervised worker ([p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:2119), [p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:2164), [p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:2187), [p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:2212)).
- The worker’s `_load_discovery_inputs()` verifies the manifest and full-file SHA-256, then calls `pd.read_parquet(data_path)` to load the complete mixed frame ([p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:2495), [p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:2508), [p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:2532)). The gamma reference uses the full Discovery numerical matrix.
- `WindowsSystemMemoryReader.read()` itself performs only Windows `GlobalMemoryStatusEx` and `GetPerformanceInfo` reads ([process_telemetry.py](/D:/Unsupervised/src/schememmatch/process_telemetry.py:53), [process_telemetry.py](/D:/Unsupervised/src/schememmatch/process_telemetry.py:85)). The direct telemetry call used here does not supervise or launch a process.

The only checks not performed because they would cross the requested boundary are the execution loader’s full mixed-file hash/value validation, actual writeability verification by writing, and any sample-vector/anchor comparison requiring sample generation.

## 3. Resource measurements

Fresh telemetry was collected at **2026-11-23 19:23:40.030 UTC**. The telemetry status was `complete`; the existing evaluator classified the observation as fresh and `within_thresholds` at the 90% commit ceiling. The 85% warning threshold is applied separately below.

| Measurement | Observation | Policy | Result |
|---|---:|---:|---|
| Total physical RAM | 16,803,053,568 bytes (15.65 GiB) | — | Measured |
| Available physical RAM | 5,082,869,760 bytes (4.73 GiB; 30.2497%) | At least 20% | PASS at observation time |
| System commit used | 17,724,092,416 bytes | — | Measured |
| System commit limit | 19,863,769,088 bytes | — | Measured |
| Commit utilization | 89.2282% | Warning at 85%; hard stop at 90% | WARNING; not hard-stop level |
| Worker working-set cap | 6,442,450,944 bytes (6 GiB) | Preserve configured cap | PASS as configuration only |
| Worker timeout | 1,800 seconds | Preserve configured timeout | PASS as configuration only |
| D: volume free | 12,643,991,552 bytes (about 11.78 GiB) | No approved workload-size estimate | Capacity adequacy NOT VERIFIED |

The commit reading is close to the hard-stop boundary and can change before an execution. The 6 GiB worker cap does not show that the full-frame load plus estimator will fit. No workload was started and no memory/runtime estimate was produced.

`Get-CimInstance` queries for Windows OS/processor/system details returned Access Denied in this environment. Python’s read-only platform APIs reported Windows 10 build 10.0.26100, Intel64 Family 6 Model 186 Stepping 2, and 16 logical CPUs. No current load average was collected; a safe, existing project load-telemetry path was not identified.

## 4. Python environment and dependencies

The intended interpreter exists and was used by explicit path:

`D:\Unsupervised\.venv_kprototypes\Scripts\python.exe`

It reports Python **3.11.9**. The process environment’s `VIRTUAL_ENV` points to `D:\Unsupervised\.venv`; its `Scripts\python.exe` exists but fails to start because its configured base interpreter is missing (`C:\Users\Balaji\AppData\Local\Programs\Python\Python311\python.exe`). Bare `python` resolves to this broken environment. The intended `.venv_kprototypes` works when invoked explicitly; it is not the active `VIRTUAL_ENV`.

| Package | Expected | Observed | Result |
|---|---:|---:|---|
| kmodes | 0.12.2 | 0.12.2 | PASS |
| NumPy | 1.26.4 | 1.26.4 | PASS |
| pandas | 2.2.3 | 2.2.3 | PASS |
| PyArrow | 17.0.0 | 17.0.0 | PASS |
| SciPy | 1.15.3 | 1.15.3 | PASS |
| scikit-learn | 1.6.1 | 1.6.1 | PASS |
| joblib | 1.6.0 | 1.6.0 | PASS |

No package was installed or changed. Any future separately authorized execution must call the intended interpreter explicitly.

## 5. Frozen experiment configuration

`configs/general_clustering/stage4b_phase2/p2_pilot_v1.json` was parsed by `load_pilot_config()` and accepted by `validate_runtime_environment()`. The source constant fixes the Discovery population at 463,255. The frozen configuration remains:

- Fit scope `DISCOVERY`; sample size 20,000.
- Uniform sample without replacement using `numpy_default_rng_choice_without_replacement_v1`.
- Sampling seed 20261120; PCG64; returned order preserved.
- Shared ordered positions for the six runs.
- `k=4`, Cao initialization, `n_init=1`, `n_jobs=1`, `max_iter=50`.
- Estimator seeds 20261109 and 20261110 crossed with gamma multipliers 0.5, 1.0, and 2.0.
- Six numerical then five categorical features; categorical indices `[6, 7, 8, 9, 10]`.

The existing gamma definition is `0.5 * mean_j(std_j(Xnum_Discovery))`, `ddof=0`, over full Discovery scaled numerical features. It was read from configuration/source only; gamma was not calculated. No sample positions were generated or calculated.

## 6. Source identity and Git preservation

- Branch: `master`.
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b` (same as the previously recorded HEAD).
- Worktree: dirty; pre-existing changes are listed in Section 12.
- The current explicit source allowlist includes the coordinator audit dependency `src/schememmatch/p2_manifest_audit.py`.

The current source identity was built in memory from the source allowlist and config:

- Config file SHA-256: `5054ac26178497121a5af59ed5b1ac00a1ff04b16aaae0c9b1fa8770e56ae32b`.
- Config document SHA-256: `515e7415fabf93144599a4d2dfcff25cafd4716bec3c5d23d25b01571e9b3fe2`.
- Source-bundle SHA-256: `94755dbc42d30931ee71b49530592779080215cee59656e743b00c91b689a151`.
- Source identity reports `execution_worktree_state=dirty`; status digest: `83177aa42618e452ef6e4eaf95ecb7dac48a750442a45cba076e62aeccaa64ab`.

Allowlist (sorted identity output):

- `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json`
- `scripts/experiments/general_clustering/run_stage4b_p2_bench.py`
- `scripts/experiments/general_clustering/stage4b_p2_bench_worker.py`
- `src/schememmatch/__init__.py`
- `src/schememmatch/mixed_representation.py`
- `src/schememmatch/p2_bench.py`
- `src/schememmatch/p2_manifest_audit.py`
- `src/schememmatch/process_telemetry.py`

The source identity function hashes those exact disk files and records Git state; it does not include every repository file. This demonstrates a current integrity observation for the declared set, not authenticated approval, exact loaded-code identity, or proof of bytes consumed by a future process. The current worktree is dirty, and the source identity was not persisted as an execution record.

## 7. Discovery artifact metadata

Only Parquet footers and metadata were inspected. No feature rows or values were read.

| Artifact | Exists | Footer rows | Footer schema | File size |
|---|---|---:|---|---:|
| `discovery_mixed_v2.parquet` | Yes | 463,255 | 11 ordered fields: six Arrow `double`, then five Arrow `string`; nullable in footer; pandas metadata declares six `float64` and five object/unicode | 6,191,992 bytes |
| `discovery_keys_v2.parquet` | Yes | 463,255 | `establishment_key: string` | 1,025,731 bytes |
| `discovery_categorical_v2.parquet` | Yes | 463,255 | `establishment_key: string` plus five categorical `string` fields | 1,339,875 bytes |

The mixed column order is:

1. `receipts_component_sum_rs__scaled`
2. `employment_total_headcount__scaled`
3. `tenure_under_current_owner_at_location__scaled`
4. `opex_total_rs__scaled`
5. `gross_value_added_market_rs__scaled`
6. `fixed_assets_owned_market_value_rs__scaled`
7. `ownership_form`
8. `nic_section`
9. `b2i227`
10. `b2i222`
11. `b2i223`

The parseable representation manifest declares ID `stage4b_p2_dv_representation_v2`, status `validated`, output version `v2`, Discovery expected/actual rows 463,255, the above feature order, and categorical indices `[6, 7, 8, 9, 10]`. Its declared Discovery mixed checksum is `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03`; this value was read from metadata and **not recomputed** in this preflight.

The category mapping is present and parseable: mapping ID `stage4b_phase1_discovery_observed_category_vocabulary_v2`, `fit_split=DISCOVERY`; vocabulary lengths are 6, 15, 2, 2, and 2 in the five categorical fields. `core6_scaler_params.json` is present and parseable; it declares fit cohort `CORE_6 Discovery`, cohort size 463,255, the six numerical base features, and quantile range `[25.0, 75.0]`.

The Sprint 3B membership receipt is present and reports `VERIFIED`, 463,255 eligible Discovery keys, no null/malformed/duplicate Discovery keys, exact ordered matches for CORE6 and P2-DV, and digest:

`ab1031b9bdbac4e141b9b1c88bbf3c6f22843ade3550980e5ddce2a7cfddd7a1`

That recorded digest matches the expected receipt metadata. This preflight did not reopen key values or recompute the digest. The receipt states `authenticated_signature=false`; it is a membership/integrity record, not authenticated provenance.

### Checksum limitation

The P2-BENCH worker’s configured validation requires the actual mixed-artifact SHA-256 and mapping SHA-256. The mixed file is 6,191,992 bytes. A streaming hash could read its bytes without decoding/materializing feature rows, but the inspected existing verification path is worker-side and continues into a full `pd.read_parquet()` load. There is no separate metadata-only checksum/preflight interface. In accordance with the metadata-only boundary, no full-file artifact checksum was computed; the declared manifest digest is not an independently verified current digest.

## 8. Sample anchor and operator approval

The source defines the default anchor path as the parent of the configured output root plus `sample_positions_v1_anchor.json` ([p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:746)). That path is:

`data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1_anchor.json`

It does **not** exist. No anchor JSON was read. The adjacent sample-position artifact was not read or reused; no sample positions were generated.

The loader requires an independently supplied receipt SHA-256 and validates the exact receipt schema, experiment ID, frozen sampling settings, ordered position digest, serialization, UTC timestamp, `approval_status`, and nonempty `approval_reference` ([p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:832), [p2_bench.py](/D:/Unsupervised/src/schememmatch/p2_bench.py:888)). The receipt binds the experiment’s sampling identity and ordered-position digest. The inspected receipt contract does not bind to a source-bundle digest or a full configuration digest. SHA-256 confirms bytes match an independently supplied digest; it does not authenticate who approved that digest. The required receipt is missing, so it is not valid for this experiment. The local operator confirmation remains a separate interactive action at execution time; it was not simulated or answered.

## 9. Output destination

Configured output root:

`data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs`

The output root, its immediate parent `.../p2_pilot_v1`, and intended final experiment directory `.../runs/stage4b_p2_pilot_core6_v1_six_run` are absent. No collision exists at those paths. The coordinator creates the output root with `mkdir(parents=True, exist_ok=True)` when execution starts; this task did not invoke that behavior.

D: has 12,643,991,552 bytes free, but expected output size is not established, so disk adequacy is **NOT VERIFIED**. The missing immediate parent means its effective writeability could not be established without creating a directory or test file; no such write was attempted. `Get-CimInstance` volume/OS queries were denied, while the Python disk-usage query succeeded.

## 10. Decision matrix

| Gate | Result | Evidence | Remaining issue |
|---|---|---|---|
| Physical memory | PASS (point-in-time) | 30.2497% available at 19:23:40 UTC | Must be sampled again immediately before any separately authorized execution |
| System commit | WARNING | 89.2282%; 85% warning, below 90% hard stop | Only 0.77 percentage points below hard stop; recheck at execution |
| Worker cap | PASS as configured | 6 GiB cap; 1,800 s timeout in source/config | Does not prove full-frame workload fits |
| Disk capacity | NOT VERIFIED | D: free 11.78 GiB | Output estimate unavailable; no writeability test allowed |
| Python environment | PASS by explicit interpreter | Python 3.11.9 and all seven pinned packages match | `VIRTUAL_ENV` points to broken `.venv`; use intended interpreter explicitly |
| Frozen configuration | PASS | Parser accepted exact six frozen runs and sample contract | No sample vector was generated |
| Source identity | PASS with limitations | Current dirty-worktree bundle built; audit module included | Disk integrity only, not authentication or loaded-code identity |
| Discovery input metadata | PASS for schema/row metadata | Footer schemas and 463,255 rows; manifest declares expected fields | Full current artifact checksum not recomputed |
| Manifest and mapping | PASS for metadata | Validated v2 manifest and Discovery-frozen mapping present | Declared checksum is not current byte verification |
| Membership receipt | PASS as recorded metadata | Receipt says VERIFIED and digest matches stated Sprint 3B value | Not independently recomputed or signed |
| Sample anchor | FAIL — missing | Expected receipt path absent | Required receipt and independently distributed digest not available at expected location |
| Output destination | NOT VERIFIED | Parent/root/final absent; no collision | Cannot verify writeability or disk sufficiency without prohibited writes/known size |
| Read-only integrity checks | INCOMPLETE | Metadata-only checks completed | Worker’s required mixed-artifact checksum was not recomputed |

## 11. Final decision and next action

**`BLOCKED_READ_ONLY_PREFLIGHT_INCOMPLETE`**

The environment version contract and physical-memory floor pass, with a system-commit warning. The configuration, current declared source identity, and Discovery metadata contract are consistent. The preflight cannot establish current input-byte integrity under the authorized metadata-only boundary, the required sample-anchor receipt is absent, and output-parent writeability/disk adequacy are unverified.

Smallest next actions before another execution-readiness review:

1. Separately authorize creation/provisioning of the required anchor receipt and its independent digest record; do not generate sample positions until specifically authorized.
2. Provide a dedicated read-only preflight method that can stream-check the approved Discovery artifact hash without loading/returning feature rows, or separately authorize the existing worker input-verification path with its full-frame read implications clearly accepted.
3. Provision the output parent only under a separate execution-preparation authorization, then verify destination absence and write permissions under the actual execution identity without replacing existing content.
4. Re-run resource telemetry immediately before any separately authorized experiment review; 89.23% commit usage is close to the hard stop.
5. Obtain a separate explicit execution authorization after reviewing a fresh preflight. This report does not grant it.

No P2-BENCH or P2-PILOT execution is authorized by this result.

## 12. Preservation and operations not performed

### Initial repository state

- Branch: `master`.
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- Existing tracked modifications:
  - `scripts/execute_aggregations.py`
  - `scripts/experiments/general_clustering/build_numerical_matrices.py`
  - `src/schemematch/aggregation.py`
  - `src/schemematch/io_utils.py`
  - `src/schemematch/process_telemetry.py`
  - `tests/general_clustering/test_p2_bench_process_telemetry.py`
- Existing untracked files and directories were preserved. The initial status listed `.agents/`, `backend/`, the P2 pilot config, numerous existing audit/design/receipt files under `reports/`, the pre-existing `reports/general_clustering/stage4b_phase2/p2_dv/v2/` directory, and P2-BENCH runner/source/test files. No existing entry was intentionally changed or removed.
- The requested report target did not exist before this task.

### Explicitly not performed

- No aggregation, preprocessing, matrix builder, data rebuild, or production validation was run.
- No feature rows or values, raw ASUSE data, MASTER values, Validation/Holdout features, or sample-position file contents were accessed.
- No sample positions were generated, calculated, persisted, or reused.
- No gamma, distance, cluster metric, estimator initialization, fit, prediction, or optimization was performed.
- No worker, coordinator, benchmark, P2-BENCH, P2-PILOT, or execution-mode preflight was launched.
- No receipt or approval was created; no interactive confirmation was simulated.
- No tests were run; no dependencies or configurations were changed.
- No existing artifact or report was overwritten; nothing was staged or committed.

After report creation, branch and HEAD were rechecked; HEAD remained `ff3c0fa455ef82cc821d4e6da31024228e65464b`. The worktree retains all pre-existing modifications and untracked files, plus only this requested new report.
