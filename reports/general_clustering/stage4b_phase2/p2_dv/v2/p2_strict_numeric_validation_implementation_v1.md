# M2-F Strict Numeric-Validation Implementation v1

## 1. Executive summary

Implemented a provenance-aware Stage 2 aggregation execution path and fail-closed cache contract using source-code changes and synthetic fixtures only. New executions write to a unique run-specific staging directory. Existing production outputs are not opened, reused, replaced, or promoted by this implementation task.

The strict numeric parser remains fail-closed. Stage manifests identify the parser/validator source bytes, validation policy, fields actually observed by a validation trace, configuration, inputs, outputs, runtime, and parent lineage. Cache reuse requires a matching artifact sidecar and successful originating run record. An artifact's existence or nonzero size is insufficient.

Verification: **49 passed, 1 skipped** across the focused provenance/cache tests and existing strict-token synthetic tests. Four changed Python files compiled, and `git diff --check` completed without whitespace errors. No aggregation pipeline or protected dataset was accessed or executed.

## 2. Pre-edit repository state

- Branch: `master`
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- The worktree was already modified and contained numerous unrelated/pre-existing untracked files.
- Pre-existing modified tracked paths included `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Pre-existing untracked work included the M2-B test `tests/test_strict_numeric_tokens.py`, prior P2 reports and configurations, and other project files. Those were preserved.
- The requested report path did not exist before creation.

The M2-B parser changes in `io_utils.py` and existing aggregation changes were retained; no reset, staging, commit, cleanup, or dependency operation occurred.

## 3. Files modified and created

- Modified `scripts/execute_aggregations.py`: unique staging roots, provenance-aware stage flow, strict validation trace checks, and no-overwrite artifact writes.
- Modified `src/schememmatch/io_utils.py`: context-local validation tracing records successful calls to `strict_numeric_series()` without changing its parsing/error policy.
- Created `src/schememmatch/aggregation_provenance.py`: canonical identities, manifests, run recorder, and fail-closed cache validator.
- Created `tests/test_aggregation_provenance_cache.py`: synthetic provenance/cache regression tests.
- Created this report.

No frozen clustering configuration, sampling setting, dependency, data artifact, or P2-BENCH implementation was changed.

## 4. Provenance manifest and identity schema

The implementation uses versioned `schememmatch.aggregation-run-provenance.v1` and `schememmatch.aggregation-artifact-provenance.v1` records. Canonical JSON is UTF-8 with sorted object keys, compact separators, and `allow_nan=false`; SHA-256 is applied to canonical manifests and exact artifact bytes. Duplicate JSON keys, non-object roots, symlink artifact paths, missing files, unsafe source paths, and malformed manifests fail closed.

The source identity includes Git HEAD, a dirty-worktree boolean, a sorted explicit source-file digest list, and an aggregate source-bundle digest. The reviewed allowlist is:

| File | Reason |
|---|---|
| `requirements.txt` | Declared runtime dependency set |
| `scripts/execute_aggregations.py` | Stage orchestration, cache decisions, and artifact writes |
| `src/schememmatch/__init__.py` | Package initialization dependency |
| `src/schememmatch/aggregation.py` | Aggregator and L2-derived feature implementations |
| `src/schememmatch/aggregation_provenance.py` | Identity, manifest, writer, and cache logic |
| `src/schememmatch/config.py` | Input and project path/configuration definitions |
| `src/schememmatch/io_utils.py` | CSV parser and strict numeric validator |
| `src/schememmatch/logging_utils.py` | Execution logging dependency |

The parser and validator identities reference the `io_utils.py` digest; the validator identity also records policy `m2b_strict_numeric_tokens_v1`. Per-stage configuration is canonicalized and hashed separately. Runtime identity records Python, platform, and NumPy, pandas, and PyArrow versions. These hashes provide integrity comparisons, not authenticated provenance or approval. A dirty worktree is explicitly represented; it is not claimed to be an authenticated source snapshot.

Each artifact sidecar records run/stage/artifact identity, source and configuration identity, input paths/hashes/sizes, parent IDs, validation scope/result, cache disposition, runtime, output hash/size/metadata, and the run-manifest reference. The run manifest records stage outcomes and binds each successful stage to the sidecar hash.

## 5. Strict validator and validation-attestation semantics

`strict_numeric_series()` behavior was preserved. A context-local trace records only calls that return successfully; exceptions do not produce a success entry. A stage declaring `status: passed` is attested only after the stage completes and the observed field set exactly equals its declared field set. A mismatch fails the run. The stage record includes `success: true` and the observed fields only after this comparison succeeds.

Current driver scopes are:

| Stage | Validation record |
|---|---|
| A_L2_BASE | Strictly validates `b2i204`, `b2i220`, `b2i215` during token-preserving CSV ingestion |
| A_L2_DERIVED | Strictly validates those three fields in `derive_l2_features()`; observed trace must match |
| B_L3_BASE | `not_applicable`; this loader does not call the strict numeric validator |
| C_L6_ORPHANS | `not_applicable`; key-based orphan extraction does not call the strict numeric validator |
| D_L5, D_L6, D_L7, D_L8, D_L9, D_L10, D_L11, D_L12, D_L15 | Declared field list must exactly match successful validator calls in the aggregator |
| E_MASTER | `inherited`; parent artifact validation records are checked before assembly |
| F_RUN_SUMMARY | `inherited`; the master artifact is the validated parent |

An inherited or not-applicable status is not represented as a direct strict-parser execution. Parent links require the parent's sidecar, output checksum, source identity, validation state, and exactly one successful stage binding in the current run manifest.

## 6. Cache decision contract

`validate_cached_artifact()` returns `CACHE_HIT_VERIFIED` only when the artifact and provenance contract match the current expected stage/artifact/source/parser/validator/configuration/input/parent/validation/runtime identity, the output SHA-256 and size match, and the referenced originating run is successful and binds the exact sidecar digest to exactly one successful stage.

Fail-closed outcomes:

- Absent output: `CACHE_MISS`.
- Existing output without sidecar: `CACHE_REBUILD_REQUIRED` (the function does not rebuild or delete it).
- Malformed, unsupported, tampered, unsafe, or structurally inconsistent provenance: `CACHE_PROVENANCE_INVALID`.
- Identity or validation mismatch: `CACHE_REVALIDATION_REQUIRED`.
- A verified hit is recorded in the current run manifest with its original run ID and sidecar digest.

Across Phases A–E, `_skip_if_exists()` now consults this contract. In ordinary new execution the output paths are under a newly created unique `data/staging/aggregation_runs/<run-id>/` root, so legacy production paths are not candidates for cache reuse. If an unexpected path already exists in that new run, it is not overwritten and cannot be silently accepted. Old production artifacts are left untouched; no automatic rebuild or revalidation occurs.

## 7. Non-destructive staging and publication

`main()` creates an exclusive run-specific staging root and puts interim files, the master candidate, provenance sidecars, run manifest, and run summary under that root. `_save()` writes a sibling temporary file and promotes it with an exclusive hard link; an existing destination is refused. Provenance JSON and summary output use corresponding exclusive writers. The run manifest is atomically refreshed only within the new run's private directory.

The driver does **not** promote candidate outputs to legacy production locations. Failed runs are marked `FAILED` and staging evidence is retained. Hard-link promotion is required for no-overwrite atomicity; if unavailable on the filesystem, the write fails closed rather than falling back to replacement.

## 8. Synthetic test coverage and results

Focused tests covered:

- Canonical serialization/order, configuration digest binding, source bundle change/restoration, unrelated-file exclusion, missing/duplicate/unsafe/non-file source paths, and platform-available symlink rejection.
- Strict validation trace records successful calls only.
- Valid cache acceptance; missing, malformed, duplicate-key, unsupported, tampered, empty, or mismatched output/manifest rejection.
- Stage/artifact/source/parser/validator/config/input/parent/runtime/validation identity mismatches.
- Legacy cache refusal across representative Phase A, B, C, D, and E paths; Phase D confirms the aggregator is not called after refusal.
- Failed originating runs and incorrect sidecar-to-run-manifest bindings.
- Existing destination preservation by non-destructive writers.
- Existing M2-B synthetic tests for valid numeric tokens, missing values, malformed/non-finite tokens, whitespace, booleans, partial-sum prevention, and token-preserving ingestion.

Exact final test command:

```powershell
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -p no:cacheprovider tests/test_aggregation_provenance_cache.py tests/test_strict_numeric_tokens.py
```

Result: **exit code 0; 49 passed, 1 skipped in 2.85s**. The skip was the symlink test because the environment did not permit creating a symlink. An earlier collection attempt failed because `schememmatch` was not on `PYTHONPATH`; the corrected command above ran the suites successfully. No test failure was suppressed and no retry was used to hide a test failure.

## 9. Compilation and whitespace checks

In-memory compilation command:

```powershell
& '.venv_kprototypes/Scripts/python.exe' -B -c "from pathlib import Path; files=['src/schememmatch/aggregation_provenance.py','src/schememmatch/io_utils.py','scripts/execute_aggregations.py','tests/test_aggregation_provenance_cache.py']; [compile(Path(name).read_text(encoding='utf-8'), name, 'exec') for name in files]; print('compiled', len(files), 'Python files')"
```

Result: exit code 0; four Python files compiled.

`git diff --check`: exit code 0; no whitespace errors. Git emitted line-ending normalization warnings for existing modified Windows-worktree files; no conversion or line-ending command was run. A static search found no remaining `config.INTERIM_DIR`, `config.PROCESSED_DIR`, or `config.REPORTS_DIR` output-path use in `scripts/execute_aggregations.py`.

An additional trailing-whitespace scan of this report and the authorized Python files returned no trailing-whitespace lines (exit code 0).

## 10. Limitations and remaining work

- SHA-256 and local Git state do not authenticate an operator, signer, or approval. No trusted signer/key process was added.
- The source allowlist is explicit and reviewable, but this implementation does not prove completeness beyond the inspected dependency path. It hashes disk bytes after modules may already have been imported; transient change-and-restore and loaded-code TOCTOU risks are not eliminated.
- Runtime package identity is version metadata, not a locked environment image or full transitive binary digest.
- Existing production caches were neither read nor validated. This implementation creates new staged artifacts and refuses unverified cache reuse; it does not establish historical M2-B execution.
- The separate M2-E Discovery-membership gap and Stage 1B full-master-loading discrepancy remain outside scope.
- Synthetic tests establish control behavior only. They do not validate project rows or historical production outputs.
- No production publication/promotion, cache migration, rebuild, or revalidation was implemented or authorized.

## 11. Worktree preservation

Final HEAD remained `ff3c0fa455ef82cc821d4e6da31024228e65464b`; branch remained `master`. No files were staged or committed. The pre-existing modified tracked files and unrelated untracked paths remained present. The authorized additions are `src/schememmatch/aggregation_provenance.py`, `tests/test_aggregation_provenance_cache.py`, and this report; authorized existing modifications are limited to the M2-F changes in `scripts/execute_aggregations.py` and trace instrumentation in `src/schememmatch/io_utils.py`. No unrelated source, test, configuration, or report file was edited for this task.

## 12. Execution-boundary confirmation

No raw ASUSE, master, intermediate, Validation, Holdout, CORE6, P2-DV, production-cache, or sample-position contents were accessed. No production aggregation, validation, preprocessing, matrix build, gamma calculation, K-Prototypes fit/predict, worker, coordinator, benchmark, pilot, preflight, or publication was run. No dependency was installed or changed. No frozen configuration was changed. Nothing was staged or committed.
