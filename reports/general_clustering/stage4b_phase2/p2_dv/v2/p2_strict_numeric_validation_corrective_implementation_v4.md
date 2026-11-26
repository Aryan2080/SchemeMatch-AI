# M2-F Corrective Implementation v4

## 1. Executive summary

Implemented focused corrections for the three v3 audit findings:

- **VALIDATION-01 — addressed for the controlled driver path.** Successful evidence now comes from private reader state created by the CSV chunk reader or by the driver's verified-parent-frame path. Immutable scope snapshots, frame-object registration, per-batch value fingerprints, one-time field consumption, ordered batch evidence, and normal iterator exhaustion are enforced. This is an in-process misuse barrier, not cryptographic protection from malicious code in the same process.
- **SCHEMA-01 — addressed for E_MASTER.** The master contract now derives each column's Arrow type, pandas dtype family, and parent nullability from the actual parent Parquet footer after checking the sidecar metadata against that footer. It applies narrow left-join promotions supported by synthetic pandas joins and rejects unsupported types, key-schema differences, duplicate non-key columns, and parent-schema inconsistency.
- **PARENT-01 — addressed in the inspected supported path.** Repository path checking rejects symlinks, Windows junctions, and detectable reparse points. A synthetic cross-run cache test exercises the existing recursive verifier over a non-empty parent graph and rejects byte, sidecar, path, and missing-parent tampering.

The final combined synthetic regression run passed **114 tests**, with **1 skipped** and **2 existing pandas FutureWarnings**. A real Windows junction test passed on this Windows host. A symlink test was skipped because this environment does not permit symlink creation.

**Implementation status: ready for independent review.** This does not establish historical production lineage, validate production data, authorize production reproduction, or authorize P2-BENCH/P2-PILOT.

## 2. Scope and authorization boundaries

Work was limited to source changes, temporary synthetic CSV/Parquet fixtures, focused tests, compilation, whitespace checking, and this report. No protected or production dataset contents, production caches, CORE6/P2-DV artifacts, Validation/Holdout data, or sample-position artifacts were read. No production aggregation, preprocessing, matrix construction, gamma calculation, estimator fit/predict, worker, coordinator, benchmark, pilot, or fresh preflight was run.

The Phase A–F synthetic integration test invokes existing driver/aggregation functions with fabricated data under pytest temporary directories. This is synthetic code-path coverage, not production-data validation.

No dependency or frozen configuration changed. Nothing was staged or committed.

## 3. Initial repository state

- Branch: `master`
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- Initial tracked modifications: `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Pre-existing untracked content included `.agents/`, `backend/`, P2-BENCH/P2-DV reports and outputs, `scripts/experiments/general_clustering/`, `src/schememmatch/aggregation_provenance.py`, P2 source files, and synthetic test files. These paths were preserved. Some authorized M2-F source and test paths were already untracked before this task.
- The requested v4 report path did not exist before creation.

## 4. Files changed for this task

- `src/schememmatch/io_utils.py`
- `src/schememmatch/aggregation.py`
- `src/schememmatch/aggregation_provenance.py`
- `scripts/execute_aggregations.py`
- `tests/test_aggregation_provenance_cache.py`
- `tests/test_aggregation_provenance_integration.py`
- `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_strict_numeric_validation_corrective_implementation_v4.md` (new)

Pre-existing edits in `src/schemematch/process_telemetry.py` and `tests/general_clustering/test_p2_bench_process_telemetry.py` were not changed in this task. Blocker A source identity code and frozen P2 configuration were not changed.

## 5. VALIDATION-01 — reader-owned scope and batch evidence

### Implementation

`io_utils.py` now uses frozen `ReaderIssuedValidationScope`, `StrictValidationTrace`, and `ValidationEvent` records. Mutable lifecycle state is held in private registries keyed by random reader-scope identity; each issued DataFrame has a weak-reference binding to its private scope and batch state. DataFrame attributes are checked for accidental relabelling but are not the source of authority.

`iter_csv_chunks()` is the CSV issuance boundary. It records the resolved source path, reader-issued sequence number, row count, random batch token, and per-declared-field fingerprints. It marks the scope complete only in the normal-exhaustion branch, after optional expected-row-count validation. Exceptions, generator close, and a caller that stops after receiving the last visible chunk but before requesting exhaustion leave the scope incomplete. Empty readers and total-count mismatches fail closed.

`strict_numeric_frame_column()` accepts only the exact registered DataFrame object, checks its field fingerprint and reader labels, rejects repeated field validation for the same batch, and appends an immutable successful event only after `strict_numeric_series()` returns. Evidence requires all declared fields, a single completed reader scope, sequential batch IDs, unique batch tokens, matching per-batch row counts, and one event per field per batch. Same-length replacement/subset DataFrames are unregistered and rejected; mutation of a registered field after issuance is detected by the fingerprint check.

The driver reads validation evidence before stopping the trace and clearing private reader state. It records event attributes using the immutable event shape. Phase A supplies its expected row count. Direct CSV stages bind evidence to the resolved configured input path. L2-derived validation binds through the driver's verified `l2_base` artifact frame. L6 retains an explicit `filtered_l2_key_match` child scope whose parent is the fully exhausted raw L6 reader scope; it is not represented as validation of the full raw L6 row population. L11 remains a chunked reader path and validates each unique reader-issued chunk before accumulation.

### Security and source limits

The private registry prevents ordinary public-API evidence fabrication and accidental mutation/replay. Python module internals remain reachable to arbitrary same-process code; there is no cryptographic authenticity. Batch fingerprints bind the values seen in memory at issuance to later validation but do not establish source-row uniqueness or prove immutable source bytes. Resolved paths are logical source context; exact bytes consumed under concurrent file mutation remain unproven. These are documented limitations, not claims of authenticated data lineage.

### Synthetic coverage

Reader-focused tests cover normal exhaustion, early close, reader exception, unconsumed final yield, declared row-total mismatch, frozen scope mutation attempts, batch inventory mutation attempts, external same-length replacement, same-length subset, mutated issued frame, relabelling, replay/duplicate validation, out-of-order events, missing fields, failed numeric parse, ContextVar isolation/nesting, L6 filtered scope semantics, and actual L11 chunk validation.

The existing `strict_numeric_series()` policy was preserved: genuine null/empty values remain missing; malformed nonempty tokens, whitespace-only values, booleans, NaN, and infinity remain rejected.

## 6. SCHEMA-01 — E_MASTER parent-derived schemas

### Contract construction and enforcement

`_stage_output_schema("E_MASTER", ...)` now reads each declared parent's sidecar and independently recomputes its footer metadata with `parquet_structural_metadata()`. It rejects unsupported metadata-schema versions, incomplete schemas, or sidecar/footer disagreement. Parent columns must preserve the configured composite-key order.

The contract records ordered output columns and `parent_schema_sources` per column, including each parent-specific Arrow type, pandas dtype, and Arrow nullability. It excludes only the documented administrative columns. Duplicate non-key columns are refused because the current merge path does not define a safe collision/promotion rule for them.

The current Phase E code uses pandas left joins. Narrow promotions are:

| Parent Arrow family | Master Arrow family | pandas dtype family allowed | Basis |
|---|---|---|---|
| `int64` | `int64` or `double` | parent's recorded dtype or `float64` | A left join may preserve integer dtype if every key matches, or promote to float when unmatched keys require missing values. |
| `double` | `double` | Exact parent pandas dtype | Left join preserves the numerical family. |
| `bool` | `bool` | Exact parent dtype or `object` | pandas may use object dtype for a boolean column containing unmatched-key nulls; Arrow remains boolean. |
| `string` | `string` | Exact parent dtype or `object` | Existing string/object representation through pandas left join. |
| `null` | `null` | Exact parent dtype | All-null source column remains null-typed. |

Other Arrow types fail closed until a legitimate transformation is established. Key columns must remain Arrow string with pandas `string` or `object`. Structural nullability is recorded separately from actual value-null validation; all master output fields are permitted to be structurally nullable because of left-join semantics. This does not certify which row values may be null.

The actual driver wires the contract through `_begin_stage()` into expected cache identity, `_skip_if_exists()` into `validate_cached_artifact()`, and `_save()` before exclusive promotion. The integration test executes real synthetic Phase E master construction and the schema validator; schema-specific tests exercise compatible and incompatible type combinations and parent metadata tampering.

## 7. PARENT-01 — path safety and recursive cross-run cache verification

`_safe_relative_path()` now checks each path component without following it. `_is_link_or_reparse_point()` rejects symbolic links, `Path.is_junction()` entries where supported, and entries whose Windows `st_file_attributes` include `FILE_ATTRIBUTE_REPARSE_POINT` (`0x400`). On Windows, missing reparse status fails closed. Absolute paths, traversal, missing components, outside-root resolution, and non-files remain rejected.

The synthetic cross-run test builds Run A parent and child Parquet artifacts with sidecars and successful stage bindings, verifies the recursive child cache, then records reuse in Run B. Negative variants tamper with parent output bytes, parent sidecar metadata, substitute a same-byte artifact under another path, or remove the parent output. Existing tests cover same-basename substitutions, requested-child-path mismatch, parent input path/hash/size mismatch, missing parent, failed parent run, duplicate parent bindings, duplicate parent inputs/declarations, and recursive cycles.

On this Windows host, `test_reparse_attribute_detection_and_windows_junction_if_available` passed, including the real junction creation and rejection path. The separate symlink test skipped because symlink creation was unavailable. This does not establish behavior for every filesystem or reparse-point provider; the implementation fails closed when the standard metadata it relies on is unavailable.

## 8. Synthetic integration coverage

`test_synthetic_phase_a_to_f_lineage_and_cross_run_cache_hit` now writes fabricated CSV inputs and exercises the actual driver orchestration and aggregation functions in temporary directories:

- Phase A L2 base reader and derived parent artifact.
- Phase B `not_applicable` validation.
- Phase C L6 orphan preservation.
- All nine configured Phase D aggregators, including L11's actual chunk path.
- Phase E master assembly with parent-derived schema validation.
- Phase F summary lineage.
- Successful run completion and a cross-run cache reuse check.

`test_mid_stage_failure_resets_trace_and_cannot_complete_run` exercises the actual CSV reader and strict validation on a fabricated malformed token, then verifies failure state and trace cleanup. Cache tests exercise recursive verification and `record_cache_hit()` with temporary artifacts. No fixture points at a production data or cache path.

## 9. Verification results

### Combined relevant regression command

```powershell
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -rs -p no:cacheprovider tests/test_aggregation_provenance_cache.py tests/test_strict_numeric_tokens.py tests/test_aggregation_provenance_integration.py tests/general_clustering/test_p2_execution_source_identity.py
```

Exit code **0**. Result: **114 passed, 1 skipped**. The skipped test was `test_source_identity_rejects_symlink_when_platform_allows` because this environment could not create a symlink. The actual Windows junction test passed separately:

```powershell
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -v -p no:cacheprovider tests/test_aggregation_provenance_cache.py::test_reparse_attribute_detection_and_windows_junction_if_available
```

Exit code **0**; **1 passed** on `win32`, Python 3.11.9. The combined run emitted two existing `FutureWarning` messages from `src/schememmatch/aggregation.py:745` in synthetic L11 execution; they concern pandas downcasting behavior and were not changed as aggregation calculations were outside this task.

### Compilation and whitespace

Compilation command used the existing `.venv_kprototypes` Python and compiled six changed Python files in memory: `aggregation_provenance.py`, `io_utils.py`, `aggregation.py`, `execute_aggregations.py`, and the two changed test modules. Exit code **0**; `compiled 6 files`.

`git diff --check` exit code **0**. Git printed line-ending conversion notices for existing modified files; no whitespace errors were reported. No package installation occurred.

Earlier in-task test iterations exposed and corrected synthetic fixture/assertion issues. The final commands above were rerun after those corrections and are the reported results.

## 10. Remaining limitations and status

- **VALIDATION-01:** controlled-driver reader lifecycle is enforced and synthetic-tested. This is not cryptographic protection against hostile same-process code, nor proof of unique source-row identity or exact bytes consumed under concurrent mutation.
- **SCHEMA-01:** E_MASTER now preserves and enforces parent-specific per-column structural schema and the explicitly listed join promotions. Structural validation does not inspect row values or establish value-level missingness policy. Any unlisted Arrow type is intentionally refused.
- **PARENT-01:** exact recursive parent path/hash/size and stage/run bindings are covered by synthetic tests; Windows junction handling was exercised here. TOCTOU remains possible between file checks and later reads, and other platform-specific reparse providers were not exercised.
- **Historical production lineage:** remains **NOT ESTABLISHED**. Synthetic tests cannot establish that historical cached production outputs were generated or revalidated by M2-B.
- **Execution identity:** source and input disk hashes remain best-effort integrity observations, not proof of loaded code or exact bytes consumed. Immutable snapshots/descriptor-bound reads require separate review and authorization.
- M2-E Discovery membership, the Stage 1B full-master-loading discrepancy, Blocker A preflight state, external approval trust, and any future P2-BENCH/P2-PILOT authorization remain separate and unresolved by this task.

**M2-F corrective implementation v4 status: ready for independent review; historical M2-F lineage remains open.**

## 11. Preservation and boundary confirmation

- Branch and HEAD after implementation: `master`, `ff3c0fa455ef82cc821d4e6da31024228e65464b` (unchanged).
- Existing tracked modifications remain present; the pre-existing telemetry files were not modified during this task.
- Pre-existing untracked work remains present. The authorized M2-F source/test files remain untracked as before; this report is the only newly created report path.
- No file was staged or committed. No reset, clean, checkout, stash, deletion, or overwrite was performed.
- No dependencies or frozen settings changed.
- No protected production data or production artifacts were accessed. No production pipeline, gamma, K-Prototypes, P2-DV, P2-BENCH/P2-PILOT, or preflight operation was executed.
