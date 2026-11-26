# M2-F Strict Numeric-Validation Corrective Implementation v2

## 1. Executive summary

Implemented the corrective controls requested by the independent M2-F audit using source changes and fabricated fixtures only. The changes add recursive parent-artifact verification, richer field-and-scope validation evidence, recomputation of Parquet structural metadata during cache checks, and synthetic driver integration through Phases A–E plus the run-summary stage.

The focused suites passed: **72 passed, 1 skipped** for the provenance/cache, strict-token, and synthetic integration tests; the isolated Blocker A source-identity regression suite passed **20 tests**. The one skip is an environment/platform-dependent case in the cache test suite. The suites emitted one pandas `FutureWarning` from synthetic L11 processing.

The implementation is **CONDITIONALLY ACCEPTED**. The corrective synthetic and source-level criteria are covered, but SHA-256 values remain integrity observations, not authenticated provenance. They do not establish the bytes of already-loaded code or the exact bytes consumed by a parser. Historical production M2-F lineage remains unestablished. This task did not access production data or execute the production pipeline.

## 2. Scope and safety confirmation

Authorized work was limited to M2-F source changes, isolated synthetic tests, compilation/whitespace checks, and this report. Tests used temporary fabricated input and output files. No project dataset, production cache, master/intermediate artifact, CORE6/P2-DV content, Validation/Holdout data, sample-position artifact, receipt, or project gamma was accessed.

No aggregation or validation was run against project data. No clustering estimator, worker, coordinator, benchmark, pilot, or preflight was executed. Dependencies and frozen settings were not changed. Nothing was staged or committed.

## 3. Initial repository state

- Branch: `master`
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- The worktree was already modified before this corrective task. Tracked modifications included `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Numerous untracked project files and directories were already present, including the M2-F provenance module/tests and prior reports. They were preserved.
- The requested report target did not exist before creation.

The source and test changes described below were layered onto this existing state; no reset, restore, cleanup, or checkout operation was used. The prior M2-F implementation and remediation reports were read for context and were not modified.

## 4. Audit findings addressed

| Audit area | Correction | Status |
|---|---|---|
| Parent graph integrity | Parent IDs must map one-to-one to `artifact:<id>` inputs; recursive validation checks sidecars, bytes, run/stage bindings, inherited evidence, and cycles. | Implemented; synthetic-tested |
| Strict-validation evidence | Context-local traces bind stage/scope, declared fields, successful invocation counts and element counts; full named-frame-column calls are required by aggregation paths. | Implemented; synthetic-tested |
| Parquet output metadata | Cache validation reads Parquet footer/schema metadata and compares it with recorded metadata; callers may additionally supply the expected stage schema. | Implemented; synthetic-tested |
| Phase orchestration coverage | Fabricated driver integration executes actual Phase A–E orchestration, all nine Phase D aggregators, Phase F summary, and a second-run cache hit. | Implemented; synthetic-tested |
| Execution identity caveat | Documentation states source/input digests are best-effort disk observations and do not prove loaded-code or consumed-input-byte identity. | Documented; architectural limitation remains |

## 5. Exact files changed or created

The authorized files touched during this corrective implementation are:

- `src/schememmatch/aggregation_provenance.py`
- `scripts/execute_aggregations.py`
- `src/schememmatch/io_utils.py`
- `src/schememmatch/aggregation.py`
- `tests/test_aggregation_provenance_cache.py`
- `tests/test_aggregation_provenance_integration.py` (synthetic integration test file)
- This report.

The first five source/test paths were already modified or untracked as part of the pre-existing M2-B/M2-F work. Existing M2-B strict-token tests were run but not changed in this corrective pass. The only new report created by this task is this file.

## 6. Parent graph design and verification

`build_artifact_manifest()` rejects blank or duplicate parent IDs and requires every declared parent to correspond to exactly one input identity with the `artifact:` prefix. It rejects missing, extra, duplicate, and mismatched parent mappings.

`_verify_artifact_chain()` recursively validates each parent artifact. It checks:

- Safe repository-relative file paths and regular non-symlink artifacts.
- Artifact byte size and SHA-256 against the sidecar.
- Parent artifact ID against the declared parent ID.
- Parent sidecar output hash and size.
- Parent Parquet metadata against recomputed metadata.
- Parent source identity consistency with the child.
- Parent run manifest schema, run ID, status, and source identity.
- Exactly one successful stage binding to the exact sidecar path and digest.
- Inherited validation evidence against the recursively verified parent sidecar.
- Cycles using a recursion `visiting` set.

`validate_cached_artifact()` accepts a cache only after the recursive graph validates. The synthetic cache fixture now creates internally consistent parent and child artifacts rather than declaring an unrelated input as a parent.

Added/updated cases cover a valid parent graph, missing and inconsistent declarations, duplicate parent input mapping, parent sidecar tampering, parent output tampering, failed parent run, duplicate stage binding, and a cycle. Each invalid graph raises `CacheProvenanceError`; no fixture artifact is deleted or replaced to obtain a passing result.

## 7. Validation trace schema and full-column coverage

`StrictValidationTrace` is held in a `ContextVar` and contains a stage ID, scope ID, unique expected field list, and immutable successful-call events. `start_strict_validation_trace()` returns a reset token, so nested scopes restore the prior context; independent copied contexts do not share appended events.

For each successful call, `strict_numeric_series()` records only data-free evidence: stage, scope, field name, element count, and success. It appends evidence only after token validation succeeds. When tracing is active, it requires the supplied Series length to equal the declared call length, the source field name to match, and the scope ID to match. Failed calls append no success event.

`strict_numeric_frame_column()` obtains the complete named column from the provided DataFrame and checks the length against that same frame. The Phase A–E orchestration declares a stage-specific expected field list and scope; `_record_stage_artifact()` requires the successful trace to match the declaration. `single` mode requires exactly one nonempty full-column invocation per field. `aligned_chunks` mode requires each declared field to have the same per-invocation element-count sequence and rejects empty chunks. The serialized evidence includes invocation count, total validated elements, per-invocation counts, scope, coverage label, and outcome. No raw values are written to provenance records.

Strict parsing behavior remains fail-closed: actual nulls and exact empty strings remain missing; malformed nonempty tokens, whitespace-only tokens, non-finite values, and booleans are rejected.

**Scope limitation:** the trace establishes validation calls over the complete named column of the DataFrame/chunk supplied by the aggregator and records the declared scope and counts. It does not cryptographically bind the trace to source-row identities or prove that a historical parser consumed particular bytes. For filtered L6 data, the declared scope is specifically the L2-key-matched input; for chunked L2/L11 flows the trace records aligned chunk counts. These are execution-time structural attestations, not authenticated historical evidence.

## 8. Parquet metadata verification

`parquet_structural_metadata()` reads Parquet footer/schema information without materializing the complete dataset. It records row count, ordered columns, pandas dtype mapping, and Arrow schema under a metadata schema identifier.

At cache acceptance, `_verify_artifact_chain()` verifies that output bytes exist, are nonempty, match the recorded size and SHA-256, and are valid Parquet. It recomputes structural metadata and compares the recorded rows, columns, dtypes, and Arrow schema. Malformed files, absent metadata, and inconsistent sidecar metadata fail closed. `validate_cached_artifact()` also compares against `expected["output_metadata"]` when a stage supplies an expected schema.

Structural metadata validation is distinct from strict numeric-value validation. A Parquet schema match does not prove that numeric values passed strict token validation. The separate validation attestation and parent lineage are required for cache acceptance.

Synthetic checks cover valid metadata; wrong row count; missing and extra columns; column-order mismatch; dtype mismatch; malformed Parquet; missing metadata; tampered sidecar metadata; and mismatch against the expected stage schema.

## 9. Synthetic A–E integration architecture

`tests/test_aggregation_provenance_integration.py` loads the actual driver and actual aggregation functions while monkeypatching the raw reader interfaces to return fabricated frames. All paths, run roots, and outputs are isolated under pytest temporary directories.

The integration test exercises:

- **Phase A:** L2 base creation with aligned chunk validation, followed by derived L2 features with full-column validation.
- **Phase B:** L3 base creation with explicit `not_applicable` validation status; it does not claim strict numeric validation succeeded.
- **Phase C:** orphan-row preservation with input/parent identities and explicit `not_applicable` validation status.
- **Phase D:** all nine configured aggregators; generated stage manifests are checked for the expected validation field declarations and successful trace evidence.
- **Phase E:** master creation with all declared parents resolved and inherited validation states preserved distinctly.
- **Phase F/run-level summary:** summary creation, successful run completion, and artifact/run manifest binding.
- **Cross-run cache:** a second synthetic run validates and records a cache hit against the first run's verified artifact.
- **Failure:** an injected stage failure resets active trace state and prevents successful run completion.

The test does not assert that real raw CSV bytes or historical production outputs passed M2-B validation. It verifies orchestration behavior against fabricated inputs only.

## 10. Phase A–E integration coverage

| Stage | Expected validation | Actual calls | Attestation | Assessment |
|---|---|---|---|---|
| A — L2 base | `b2i204`, `b2i220`, `b2i215` | Strict validation on each input chunk | `passed`, aligned chunks with per-field counts | Synthetic integration passed |
| A — L2 derived | Same three L2 fields | Strict validation on complete L2 artifact columns | `passed`, one full-column call per field | Synthetic integration passed |
| B — L3 base | No strict numeric fields declared by this stage | No strict validator call | `not_applicable`, `success: null` | Synthetic integration passed; no unsupported pass claim |
| C — L6 orphan preservation | No numeric aggregation validation declared | No strict validator call | `not_applicable`, `success: null` | Synthetic integration passed; parent/input identities recorded |
| D — L5 | `b4c2`, `b4c3` | Actual aggregator validates both fields | `passed`, trace matches declaration | Synthetic integration passed |
| D — L6 | `b5c2`, `b5c4` | Actual aggregator validates both fields on the L2-matched scope | `passed`, filtered-input scope recorded | Synthetic integration passed |
| D — L7 | `b6c2`, `b6c3` | Actual aggregator validates both fields | `passed`, trace matches declaration | Synthetic integration passed |
| D — L8 | `b7c2`, `b7c3` | Actual aggregator validates item and numeric fields | `passed`, trace matches declaration | Synthetic integration passed |
| D — L9 | `b8c2`, declared value columns | Actual aggregator validates declared fields | `passed`, trace matches declaration | Synthetic integration passed |
| D — L10 | `b9c2`, `b8c3` | Actual aggregator validates both fields | `passed`, trace matches declaration | Synthetic integration passed |
| D — L11 | `b10c2`–`b10c6` | Actual chunked aggregator validates each field on each chunk | `passed`, aligned chunk counts | Synthetic integration passed |
| D — L12 | `b11c2`, `b11c3`, `b11c4` | Actual aggregator validates all declared fields | `passed`, trace matches declaration | Synthetic integration passed |
| D — L15 | Declared binary item fields | Actual aggregator validates each declared field | `passed`, trace matches declaration | Synthetic integration passed |
| E — master | Inherited states from parents | No direct strict parser call | `inherited`; verified parent evidence retained per parent | Synthetic integration passed |

Exact Phase D field lists are declared in `scripts/execute_aggregations.py` in `phase_d_aggregates()` and exercised through the corresponding functions in `src/schememmatch/aggregation.py`. The integration test asserts that manifest evidence is consistent with those declarations.

## 11. Test cases and actual results

### Final test commands

1. Focused M2-F suites, sequential constrained environment:

```powershell
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -p no:cacheprovider tests/test_aggregation_provenance_cache.py tests/test_strict_numeric_tokens.py tests/test_aggregation_provenance_integration.py
```

Result: **exit 0; 72 passed, 1 skipped**. One pandas `FutureWarning` was emitted during synthetic L11 integration. The skipped test reports that symlink creation is unavailable where applicable.

2. Isolated Blocker A regression suite:

```powershell
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -p no:cacheprovider tests/general_clustering/test_p2_execution_source_identity.py
```

Result: **exit 0; 20 passed**. The test suite uses synthetic temporary source roots; it did not access project data.

3. In-memory compilation of all six changed Python source/test files:

```powershell
$paths = @('src/schememmatch/aggregation_provenance.py','scripts/execute_aggregations.py','src/schememmatch/io_utils.py','src/schememmatch/aggregation.py','tests/test_aggregation_provenance_cache.py','tests/test_aggregation_provenance_integration.py'); $resolved = $paths | ForEach-Object { (Resolve-Path -LiteralPath $_).Path }; & '.venv_kprototypes/Scripts/python.exe' -B -c "import pathlib,sys; fs=sys.argv[1:]; [compile(pathlib.Path(f).read_text(), f, 'exec') for f in fs]; print('compiled', len(fs), 'files')" @resolved
```

Result: **exit 0; compiled 6 files**. An earlier malformed PowerShell/Python quoting attempt and a wrong relative path attempt exited nonzero; the corrected command above completed successfully. These were command-construction errors, not source compilation failures.

4. `git diff --check`: **exit 0** before this report was created. Final documentation whitespace check is recorded in Section 13.

### Earlier test failures and retries

Failures were not suppressed. The following issues arose during test development and were corrected before the final passing runs:

- First provenance/token run: **55 passed, 13 failed, 1 skipped**. The failures were stale test assertions expecting a byte-string output after fixtures became real synthetic Parquet files; assertions were changed to compare the preserved fixture bytes appropriately.
- First combined integration attempt: **68 passed, 2 failed, 1 skipped**. One synthetic L12 fixture omitted `b11c4`; another exposed that a failed run could be marked complete. The fixture was corrected and `mark_complete()` was hardened to accept only a running run with no active or failed/incomplete stages.
- Next integration attempt: **1 failed, 1 passed**. The L15 fixture duplicated composite keys and the summary path relied on optional `tabulate`; the fixture was corrected and the synthetic summary formatter was monkeypatched without adding dependencies.
- Subsequent combined attempt: **69 passed, 1 failed, 1 skipped**. Inherited evidence omitted normalized empty field evidence for a not-applicable parent; normalization and a shadowed path variable were corrected. A temporary indentation error during that correction was fixed before tests were rerun.
- Integration-only rerun then failed because `phase_f_report()` used `write_bytes_exclusive()` without importing it. The driver import was added; the next integration-only run passed **2 passed**.
- Final required focused run passed **72 passed, 1 skipped**. The source-identity suite separately passed **20 passed**.

## 12. Remaining limitations

1. **Historical production M2-F lineage remains NOT ESTABLISHED.** Synthetic tests cannot prove that existing cached aggregation outputs were generated or revalidated using the strict M2-B validator.
2. **No authenticated provenance.** SHA-256 verifies bytes against recorded digests but does not establish who approved or produced them.
3. **Loaded-code identity is not established.** Source digests observe files on disk and do not prove the exact code objects already imported by the process.
4. **Consumed-input-byte identity is not established.** Input hashes are best-effort disk observations; a file could change between hashing and parser reads. Immutable snapshots or descriptor-bound reads are potential future designs and require separate authorization.
5. **No production-data validation was performed.** The integration suite verifies code paths with fabricated fixtures only.
6. **Platform-specific atomic publication behavior was not exercised against production destinations.** Temporary synthetic destinations were used; no production output was promoted.
7. The integration suite exercises Phase A–E and the summary stage with injected readers. It does not prove historical outputs, upstream raw-token quality, or real data lineage.

## 13. Verification and preservation

- Final branch remains `master`.
- Final HEAD remains `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- `git diff --check` returned exit 0 before report creation. The report was written with plain Markdown and is checked for trailing whitespace as part of final verification.
- Existing modified tracked paths and pre-existing untracked paths remain present. No unrelated files were staged, committed, reset, cleaned, deleted, or overwritten.
- The requested M2-F report target was absent before creation; no existing report was overwritten.
- No dependency was installed or changed.

## 14. Acceptance decision

**CONDITIONALLY ACCEPTED.** The requested corrective behaviors are implemented and covered by synthetic tests. The implementation must still be independently reviewed. This status is not a claim that historical M2-F production lineage is verified, that any production artifact passed strict validation, or that a production rebuild or P2 experiment is authorized.

No subsequent production reproduction, data validation, rebuild, preflight, benchmark, pilot, or clustering execution is authorized by this implementation task.
