# M2-F Strict Numeric-Validation Independent Audit v1

## 1. Executive conclusion

**Verdict: `IMPLEMENTATION CONDITIONALLY ACCEPTED — SPECIFIC CORRECTIONS REQUIRED`.**

The implementation materially improves the previous existence-only cache path: the standard driver writes to a unique run staging directory, checks input identities before and after each stage, refuses legacy cache files without provenance, records output hashes, and marks failed runs as failed. Static inspection found no Phase D numeric aggregation field that visibly bypasses `strict_numeric_series()` in the current source.

Conditional acceptance is based on four assurance gaps:

1. `validate_cached_artifact()` does not independently resolve or verify its declared parent graph. The synthetic “valid cache” fixture declares a parent while its input list contains no corresponding parent artifact.
2. The validation trace records field names as a set. It cannot attest call multiplicity, row scope, or that the supplied Series represents the complete intended source column. Current aggregator code is consistent with the declared lists, but the trace alone does not prove that.
3. Source and input identity hash filesystem bytes after imports / at separate times from execution. They do not prove that those exact bytes were the code or input bytes consumed if a file changes and is restored during execution.
4. Cache validation verifies artifact bytes against the sidecar hash, but does not recompute the recorded output metadata (Parquet schema, row/column counts, dtypes) from the artifact.

These gaps do not show a current raw-data validation bypass in the ordinary fresh-run path. They do mean the reusable cache contract and recorded provenance are weaker than the implementation report’s broad “complete” wording. This is an implementation-quality decision only. Historical production M2-F lineage remains **OPEN / NOT ESTABLISHED**; this audit does not authorize a production reproduction.

## 2. Scope and authorization confirmation

This was a static source, test, report, configuration, and Git-metadata review. No tests or project scripts were run. No data-processing function was invoked. No project dataset or production artifact was opened.

Inspected the requested files:

- `src/schememmatch/aggregation_provenance.py`
- `scripts/execute_aggregations.py`
- `src/schememmatch/io_utils.py`
- `src/schememmatch/aggregation.py`
- `tests/test_aggregation_provenance_cache.py`
- `tests/test_strict_numeric_tokens.py`
- `src/schememmatch/p2_bench.py`
- `tests/general_clustering/test_p2_execution_source_identity.py`
- `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json` (configuration text only)
- `src/schememmatch/config.py`, `src/schememmatch/__init__.py`, `src/schememmatch/logging_utils.py`, and `requirements.txt`
- The M2-F v2 audit, remediation plan v1, and implementation report v1 named in the request.

No Discovery, Validation, Holdout, CORE6, P2-DV, master, intermediate, production-cache, or sample-position contents were inspected. No gamma was calculated, no estimator was run, and no worker or pipeline was launched.

## 3. Repository and worktree state

- Branch: `master`
- HEAD before audit: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- Audit report target was absent before creation.
- Initial tracked modifications shown by `git status --short`: `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Numerous pre-existing untracked directories and files were present, including `backend/`, `.agents/`, the P2 reports/configuration, `src/schememmatch/aggregation_provenance.py`, `tests/test_aggregation_provenance_cache.py`, and `tests/test_strict_numeric_tokens.py`. Git’s default short status collapsed untracked directory contents; the full status was also inspected.

The Blocker A P2 source and tests are themselves untracked in this worktree, so HEAD is not their source baseline. They were inspected directly. M2-F source changes do not import or call the P2 runner. The current P2 JSON still declares Discovery-only scope, the frozen 20,000-position sampling settings, and the six existing configurations; no M2-F change to that file or to P2 source was observed.

## 4. Validation-trace audit

### Trace lifecycle

`io_utils.py:20-32` stores a mutable list in a `ContextVar`, returns the token from `.set()`, and restores the previous context with `.reset(token)`. `strict_numeric_series()` appends the field name only after all malformed/non-finite checks pass (`io_utils.py:50-85`). A failed call therefore cannot itself add a successful trace entry. `_begin_stage()` starts one trace after input identity capture (`execute_aggregations.py:122-179`); `_record_stage_artifact()` stops it before recording the output (`:182-239`); failure handling in `main()` resets any active trace (`:763-768`). The driver’s module-level active-stage globals and single sequential main flow prevent simultaneous driver stages in the ordinary CLI path.

Nested ContextVar use would restore an outer trace when the inner token is reset, and repeated calls append entries. There are no tests for nested traces, two independent concurrent contexts, repeated stage invocation, or trace cleanup after all failure points. Because the trace value is a mutable list, child asynchronous contexts that inherit the same ContextVar value would share that list; the current driver does not use async tasks.

### Declared field coverage

| Stage | Expected validation | Actual calls in current source | Attestation | Assessment |
|---|---|---|---|---|
| A_L2_BASE | `b2i204`, `b2i220`, `b2i215` | Each selected raw token-preserving field is passed to `strict_numeric_series()` before concatenation (`execute_aggregations.py:304-332`). | `passed`; exact field-set comparison before manifest recording. | **PASS from source inspection.** |
| A_L2_DERIVED | Same three fields | `derive_l2_features()` calls the validator once for each (`aggregation.py:890-921`). | `passed`; direct calls are traced. | **PASS from source inspection.** |
| B_L3_BASE | `not_applicable` | `load_l3()` calls `read_csv_safe()` and does not call the strict validator (`aggregation.py:867-871`). | `not_applicable` (`execute_aggregations.py:364-381`). | **PARTIAL.** The status accurately says no strict call occurred; no field-level schema evidence was inspected to establish that strict validation is unnecessary for all L3 numeric-looking fields. |
| C_L6_ORPHANS | `not_applicable` | Key filtering and orphan copy; no strict validator call (`execute_aggregations.py:388-417`). | `not_applicable` (`:392-397`). | **PASS for “no validator called”; scope caveat:** the reader does not enable nonempty-token preservation (`:404-405`), so this is not a lexical-preservation attestation for the orphan archive. |
| D_L5 | `b4c2`, `b4c3` | Both passed to strict parser before grouping/sums (`aggregation.py:143-176`). | `passed`; declared in `AGG_VALIDATION_FIELDS` (`execute_aggregations.py:436-452`) and compared at `:197-205`. | **PASS from source inspection.** |
| D_L6 | `b5c2`, `b5c4` | Both validated before component/subtotal sums (`aggregation.py:198-223`). | Same field-set contract. | **PASS from source inspection.** |
| D_L7 | `b6c2`, `b6c3` | Both validated before grouped sums (`aggregation.py:250-283`). | Same field-set contract. | **PASS from source inspection.** |
| D_L8 | `b7pt1b7pt2c2`, `b7pt1b7pt2c3` | Item and value columns validated before grouped sums (`aggregation.py:340-365`). | Same field-set contract. | **PASS from source inspection.** |
| D_L9 | `b8c2`, `b8c3`–`b8c9` | Item plus all seven used measurement columns validated once before derived totals and grouped sums (`aggregation.py:416-468`). | Eight declared fields (`execute_aggregations.py:441`). | **PASS from source inspection.** |
| D_L10 | `b9c2`, `b8c3` | Both validated before compensation aggregation (`aggregation.py:507-547`). | Two declared fields (`:442`). | **PASS from source inspection.** |
| D_L11 | `b10c2`–`b10c6` | Item and all four value columns validated per chunk before numeric accumulation (`aggregation.py:631-659`). | Five declared fields (`execute_aggregations.py:443`). | **PASS from source inspection.** |
| D_L12 | `b11c2`–`b11c4` | Item and both value columns validated before sums/flag conversion (`aggregation.py:746-800`). | Three declared fields (`execute_aggregations.py:444`). | **PASS from source inspection.** |
| D_L15 | 22 declared `b13i*` response columns | Every item in `_L15_BINARY_ITEMS` is passed to the validator (`aggregation.py:814-859`). | 22 declared fields (`execute_aggregations.py:445-451`). | **PASS from source inspection.** |
| E_MASTER | Inherit parent evidence | `_begin_stage()` verifies every listed parent before master assembly (`execute_aggregations.py:539-586`). | `inherited`, listing all parent IDs. | **PARTIAL.** See F-04: the record collapses parents with different validation states into one success value. |
| F_RUN_SUMMARY | Inherit from master | Master parent is checked before writing summary (`execute_aggregations.py:593-694`). | `inherited` from master. | **PASS conditional on master attestation semantics.** |

Static inspection found no numeric sum or measurement column in the current Phase D aggregators that lacks a preceding strict parse. `aggregation.py` contains no other `pd.to_numeric()` path for these aggregators. This conclusion is source evidence, not execution evidence.

### Trace assurance limitation

`_record_stage_artifact()` reduces `calls` to `sorted(set(calls))` (`execute_aggregations.py:194`) and compares it with `sorted(set(expected_fields))` (`:196-205`). This proves that at least one successful call with each expected field label occurred; it does not prove a call count or the identity/row coverage of the Series passed under that label. Current aggregators validate each full selected column before using its parsed result, so no current bypass was found. No synthetic test binds each Phase D aggregator to its expected field list or proves that a filtered subset cannot be attested as the full field.

## 5. Source identity and execution identity

### M2-F identity

`aggregation_provenance.py:28-37` uses an explicit allowlist: `requirements.txt`, the aggregation driver, package initializer, aggregator, provenance module, config, I/O helper, and logging helper. Direct project imports from the driver/aggregator are covered by these files. `build_source_identity()` sorts normalized paths, rejects duplicate/missing/unsafe paths and symlink components, hashes exact file bytes, and records HEAD plus a dirty boolean (`:100-173`). The parser and validator IDs both point to the `io_utils.py` digest (`:155-172`). The function does not hash unrelated repository files.

The allowlist is reasonably scoped for the statically inspected direct project import graph, but completeness is not established for all runtime influences. `requirements.txt` is hashed and pins direct package versions, while `runtime_identity()` records Python/platform and only NumPy, pandas, and PyArrow versions (`aggregation_provenance.py:352-364`). It does not assert installed versions against the requirements file or record all transitive packages/native libraries. `logging_utils.py` is included although the driver configures its own logger; conversely, interpreter startup hooks, environment variables, and imported package binaries are not represented by the allowlist.

### Timing and dirty/untracked state

The driver imports its modules at module load, then calls `_capture_git_identity()` and `build_source_identity()` inside `main()` (`execute_aggregations.py:22-85, 107-119, 701-723`). Thus the source digest is of current disk bytes after imported code may already be resident. At end, the driver recomputes allowlisted disk hashes and HEAD (`:751-760`), but it does not prove that these match the loaded code objects. A change-and-restore during execution can evade the before/after disk comparison. The dirty flag is only a boolean; untracked files outside the allowlist are not enumerated in the bundle, although Git status sees them.

`p2_bench.py` retains a separate Blocker A allowlist, including `p2_manifest_audit.py`, telemetry, mixed-representation, runner, worker, and the P2 module (`p2_bench.py:75-83`). Its builder hashes the declared disk files and configuration and captures Git status (`:1691-1769`); verification recomputes that identity (`:1835-1853`). The P2 identity code and tests are separate from M2-F’s aggregation identity; no P2 execution call was introduced by the M2-F driver. Both identities remain integrity evidence, not authenticated proof of loaded code or approval.

## 6. Cache-contract audit

`validate_cached_artifact()` checks:

| Invariant | Source evidence | Result |
|---|---|---|
| Manifest schema and required top-level fields | `aggregation_provenance.py:577-582` | Checked |
| Run ID type/nonempty, originating run schema/status/ID/source identity | `:583-584, 627-633` | Checked; no global registry proves uniqueness, but run directory creation is exclusive |
| Expected stage, artifact, source/parser/validator identity, config, input records, parent list, validation and runtime | `:585-600` | Compared exactly to caller-expected identity |
| Output artifact ID, nonempty size, SHA-256, resolved repo-relative path and recorded size | `:601-616` | Checked |
| Validation status/success/policy when strict validation is required | `:591-600` | Checked against expected contract |
| Duplicate JSON keys | `read_json_strict()`, `:200-219` | Rejected |
| Originating run success and exact sidecar digest binding to exactly one successful matching stage | `:617-647` | Checked |
| Parent graph resolution and recursive parent-sidecar/output verification inside this function | No parent traversal in `:563-657` | **Not checked by helper itself**; current phase call path partly supplies this via `_begin_stage()` |
| Recomputed artifact schema/rows/columns/dtypes against `output.metadata` | Metadata is recorded at `build_artifact_manifest()` `:235-278`, not rechecked in validator | **Not checked** |

`_begin_stage()` validates each declared immediate parent before the phase reaches `_skip_if_exists()` (`execute_aggregations.py:122-179`). It checks that each parent appears exactly once in `input_paths`, and `verify_parent_artifact()` verifies the parent's output hash, source identity, validation state, and binding to exactly one successful stage in the current run manifest (`aggregation_provenance.py:418-449`). Thus the ordinary driver path has a parent precheck that the generic cache helper lacks. This protection depends on every cache call continuing to pass through `_begin_stage()` and on its expected input/parent definitions remaining correct.

The synthetic cache fixture at `tests/test_aggregation_provenance_cache.py:135-204` declares `parents = ["l2_base"]` but its only input is an unrelated synthetic file with identity `input:fixture`; `test_valid_cache_manifest_and_matching_artifact_hash_are_accepted()` at `:206-209` expects it to be accepted. Since the helper only compares the provided `parents` and `inputs` values and does not relate them to one another, this fixture represents an internally inconsistent parent claim as a valid cache. It would not pass the current `_begin_stage()` contract if that stage declared `l2_base` as a parent, but it exposes a real weakness in the reusable validator contract and in its positive fixture.

SHA-256 catches accidental byte changes when the expected chain is trusted. It does **not** authenticate a manifest: a party able to rewrite the artifact, sidecar, and run manifest can recompute all unkeyed hashes and self-report successful validation. The implementation report discloses this limitation. No signature, protected manifest store, or independent trust root was found.

## 7. Phase A–E integration and parent lineage

- **Phase A base/derived:** each stage creates context, hashes inputs, runs the cache gate, writes through `_save()`, then records a sidecar and successful stage. The derived stage verifies its L2 parent before reading it.
- **Phase B L3:** hashes the raw L3 input, writes only into the run staging tree, and records `not_applicable` strict validation. It uses `load_l3()`/`read_csv_safe()` rather than the strict token-preserving numeric path. Its data-field scope should remain explicit; the source does not prove all L3 fields are nonnumeric or irrelevant.
- **Phase C L6 orphans:** records raw L6 and L2 base as inputs and verifies the L2 parent. It uses the run staging tree and has no strict validation call. This output is an orphan-preservation derivative, not a Phase D feature aggregate.
- **Phase D:** iterates all nine configured aggregators; each declares its table/input identity and validation fields, invokes the function only after cache refusal/miss, and writes through `_save()` (`execute_aggregations.py:424-502`). The source-level fields match the strict calls listed above.
- **Phase E master:** declares L2 base/derived, L3 and all aggregate artifacts as parents, verifies each parent before joining, and writes to the staging `processed/` directory (`:539-586`).
- **F_RUN_SUMMARY:** records the master as parent and writes a row-value-free summary into the run root (`:593-694`).

`main()` creates a unique `data/staging/aggregation_runs/<run-id>` directory with `exist_ok=False`, then runs stages in order. `_interim_dir()` and `_processed_dir()` resolve only under that recorder root. Legacy canonical output paths are not consulted for reuse. A missing-provenance artifact inside the new run path raises `CACHE_REBUILD_REQUIRED`; no automatic deletion or replacement occurs. The normal unique-root path means the driver is primarily a fresh-build flow; it does not automatically promote or reuse existing canonical production caches.

Potential TOCTOU limitation: `_begin_stage()` hashes input paths before the stage, and `_record_stage_artifact()` hashes them again afterwards (`:135-147, 220-226`). The aggregator separately opens the paths. A file changed during the read and restored before the second hash could leave recorded hashes describing the original bytes rather than the bytes consumed. No file lock, immutable input snapshot, or open-descriptor hashing binds the actual parser stream to the recorded hash. For outputs, the digest is captured when the sidecar is built; `mark_complete()` does not rehash every artifact immediately before marking the run successful (`aggregation_provenance.py:555-560`, driver `:751-761`). Later cache validation detects output-hash mismatch, but the run may already be marked `SUCCEEDED` if a staged artifact changes after sidecar creation.

## 8. Non-destructive writer audit

`_save()` writes a UUID-named sibling partial and calls `publish_temp_exclusive()` (`execute_aggregations.py:242-260`). The writer requires a sibling temp and uses `os.link()` to create the destination atomically without replacement (`aggregation_provenance.py:333-350`). JSON and summary outputs use exclusive hard-link creation; `run_manifest.json` is atomically replaced only inside the unique, newly created run directory (`:281-330, 400-406`). A collision raises rather than replacing the destination. Failed temp files are generally left for diagnosis; run failure remains in the staging run manifest where it can be written.

The design is non-destructive on filesystems supporting same-volume hard links. On a filesystem that does not support hard links or denies them, output creation fails closed; there is no unsafe replace fallback. This is appropriate for Windows NTFS but portability and failure recovery are not covered by tests. Concurrent writes to the same destination are protected by exclusive link creation, but concurrent writers to one run recorder/manifest are not synchronized and are not used by the serial driver.

## 9. Synthetic test-coverage assessment

No tests were run in this audit. The previous implementation report records `49 passed, 1 skipped`; that result is historical report evidence, not a result of this audit.

| Invariant | Test evidence | Classification |
|---|---|---|
| Source identity sorted/canonical and included file change/restoration | `test_source_identity_canonical_order_and_config_binding`, `test_source_bundle_changes_for_included_file_and_restores_exact_digest` | DIRECT |
| Missing/duplicate/unsafe/non-file/symlink allowlist path | `test_source_identity_missing_duplicate_and_unsafe_paths_fail_closed`, `test_source_identity_rejects_symlink_when_platform_allows` | DIRECT; symlink coverage is platform-limited |
| Validator trace logs success and excludes a failing call | `test_strict_validation_trace_records_only_successful_calls` | DIRECT for one context; nested/concurrent/reset isolation is MISSING |
| Matching cache manifest/output hash accepted | `test_valid_cache_manifest_and_matching_artifact_hash_are_accepted` | DIRECT, but fixture’s parent/input relationship is inconsistent |
| Manifest schema, identities, config, input, parent list, validation and output-hash mismatch | `test_manifest_contract_mismatches_fail_closed` | DIRECT for listed mutations; not a recursive parent graph test |
| Legacy cache refusal A–E | `test_phase_a_to_e_legacy_cache_is_rejected_without_running_aggregator` | DIRECT for `_skip_if_exists()` at representative stage IDs; it does not execute each full phase |
| Refusal precedes Phase D aggregator call | `test_phase_d_legacy_cache_does_not_call_aggregator` | DIRECT |
| Missing/empty output, missing/malformed/duplicate-key manifest | `test_missing_cache_is_a_miss_and_empty_output_fails_closed`, `test_missing_manifest_duplicate_keys_and_malformed_json_fail_closed` | DIRECT |
| Input change, failed origin run, sidecar/run binding tampering | `test_input_bytes_changed_after_identity_capture_reject_cache`, `test_incomplete_originating_run_or_tampered_manifest_binding_is_rejected`, `test_run_manifest_artifact_binding_detects_manifest_tampering` | DIRECT for fixtures |
| Existing destination not replaced | `test_non_destructive_writers_refuse_existing_destinations` | DIRECT for existing file collision; directory collision/partial-write recovery/concurrent writers are MISSING |
| Strict parser token policy | `tests/test_strict_numeric_tokens.py` cases for malformed, whitespace, non-finite, boolean, missing, and sum failure | DIRECT for parser/helper; production aggregator integration is MISSING |
| All Phase D expected field lists are complete and integrated | No test invokes all actual aggregators with synthetic fixtures and asserts resulting traces | MISSING (source inspection found no current omitted field) |
| Recursive parent-chain tampering / missing parent artifact | No corresponding test; positive cache fixture uses declared parent without matching input | MISSING / positive fixture contradicts the intended graph contract |
| Cross-run verified cache reuse and `record_cache_hit()` | No test exercises a full old-run to new-run cache-hit record | MISSING |
| Artifact metadata/schema revalidation | No test mutates recorded Parquet metadata independently of output bytes/schema | MISSING |
| Windows junction/reparse-point paths | No aggregation cache/source test for junctions | MISSING |

The implementation report’s combined count cannot substitute for these specific integration assertions. The test source is synthetic and appropriately avoids production artifacts.

## 10. Blocker A compatibility

The P2-BENCH `SOURCE_IDENTITY_FILES` still lists `p2_manifest_audit.py`, worker/runner, telemetry, mixed representation, and `p2_bench.py` (`p2_bench.py:75-83`). The identity builder validates supplied config paths, hashes the explicit files, binds the configuration digest, records scoped Git status, and has a corresponding verifier (`:1652-1769, 1835-1853`). Its tests include allowlist, digest, config-path symlink, and canonical path assertions (`test_p2_execution_source_identity.py:75-290`).

M2-F’s driver/source identity is separate and does not modify or invoke the P2 identity path. The inspected P2 configuration still lists the six expected seed/multiplier combinations, `k=4`, Cao, `n_init=1`, `n_jobs=1`, `max_iter=50`, and frozen sampling metadata. These files are untracked in the current repository, so there is no HEAD diff against which to verify their full historical contents. No P2 worker/coordinator was executed.

## 11. Findings ranked by severity

### M2F-IA-01 — Parent declarations are not self-validating in the cache helper

- **Severity:** Medium
- **Status:** Confirmed helper-contract defect; current driver call path partly compensates.
- **Evidence:** `validate_cached_artifact()` compares `parents` and `inputs` independently to `expected` (`aggregation_provenance.py:585-590`) and then validates only the artifact’s own output and run-stage binding (`:601-647`). It does not require each declared parent ID to resolve to exactly one input artifact record or recursively validate the referenced parent manifest. The positive fixture uses `parents=["l2_base"]` but only `input:fixture` (`test_aggregation_provenance_cache.py:151-152`) and expects a cache hit (`:206-209`).
- **Practical impact:** Direct or future callers can receive `CACHE_HIT_VERIFIED` for a self-consistent artifact manifest whose declared parent lineage is not represented by its input records. The current `execute_aggregations.py` `_begin_stage()` checks immediate parents before `_skip_if_exists()`, which mitigates the existing phase path; it does not make the reusable helper contract complete.
- **Narrow correction:** Make the cache validator enforce parent-to-input mapping and resolve each parent’s sidecar/output/run binding, or narrow its API so it can only accept a caller-supplied verified-parent set and validate that set explicitly. Repair the positive fixture and add missing/tampered/duplicate/cyclic parent tests.
- **Required before production reproduction:** Required before enabling/depending on cross-run cache hits. Fresh unique staging with legacy-cache refusal avoids this path, but the implementation should not claim the generic cache contract is independently complete.

### M2F-IA-02 — Validation trace records names, not scope or exact evidence

- **Severity:** Medium
- **Status:** Assurance limitation; no missing current Phase D field found by source inspection.
- **Evidence:** `strict_numeric_series()` appends only `field_name` (`io_utils.py:82-85`); `_record_stage_artifact()` compares sets (`execute_aggregations.py:191-205`). Thus duplicate calls are collapsed, and the trace cannot distinguish a full selected column from a filtered subset passed under the same name. Current aggregator functions validate the full selected column before aggregating its parsed result (`aggregation.py` call sites in the table above).
- **Practical impact:** A future code path could validate a subset under the expected field name and still produce the expected observed field set. The source bundle would change, but a manifest would not encode the validated row count/scope or prove that the whole input field was parsed.
- **Narrow correction:** Record field name plus invocation count and validated element count/source scope; compare against a stage-declared contract. Add synthetic phase-level tests that deliberately omit a field, validate only a subset, duplicate a call, and raise mid-stage.
- **Required before production reproduction:** Recommended before using the trace as an independent claim that every intended row was validated. Static current-code coverage is complete for the declared Phase D inputs, but synthetic integration proof is absent.

### M2F-IA-03 — Disk hashes do not establish loaded code or consumed input bytes

- **Severity:** Medium
- **Status:** Confirmed design limitation, disclosed in part by the implementation report.
- **Evidence:** Project modules are imported before `main()` captures source identity (`execute_aggregations.py:22-85, 701-723`). Source bytes are hashed at identity capture and again at the end, not tied to loaded code objects (`aggregation_provenance.py:128-173`, driver `:751-760`). Inputs are independently hashed before and after stage execution while parsers reopen the path (`execute_aggregations.py:135-147, 220-226`).
- **Practical impact:** A source or input file changed after import / during reading and restored before the final hash can leave a successful record describing different disk bytes from those consumed. Allowlisted disk state and boolean dirty status are integrity evidence, not an immutable execution snapshot.
- **Narrow correction:** Run from an immutable source/input snapshot or open and hash the exact descriptors consumed; capture imports from that snapshot. For the approved raw inputs this requires a separate future data/execution authorization.
- **Required before production reproduction:** Required if the run manifest is to be presented as exact source/input execution identity rather than best-effort before/after integrity evidence.

### M2F-IA-04 — Output schema metadata is recorded but not verified on cache acceptance

- **Severity:** Medium
- **Status:** Confirmed cache-contract gap.
- **Evidence:** `_save()` records Parquet row count, columns, and dtypes in `output.metadata` (`execute_aggregations.py:242-260`; `aggregation_provenance.py:255-270`). `validate_cached_artifact()` verifies output bytes, size, path, and artifact ID (`:601-616`) but never reads the Parquet footer or compares it with the recorded metadata/expected schema.
- **Practical impact:** A cache can satisfy its byte/hash chain while representing an artifact whose recorded structural metadata is malformed or inconsistent. The stage may fail later when consumed, but the cache gate itself labels it verified without a schema check.
- **Narrow correction:** Add stage-specific expected schema metadata and compare it to the Parquet metadata on cache acceptance; test row/column/dtype mismatch and malformed Parquet failure.
- **Required before production reproduction:** Required before relying on `CACHE_HIT_VERIFIED` as including schema validity. The current fresh-build path still has existing stage-level assertions, but not all artifacts have comprehensive schema assertions.

### M2F-IA-05 — Inherited validation can collapse mixed parent states into one success

- **Severity:** Low to Medium
- **Status:** Confirmed semantic ambiguity.
- **Evidence:** `verify_parent_artifact()` accepts parent validation states `inherited` or `not_applicable` without validating their success/policy/parent-scope fields (`aggregation_provenance.py:431-439`). `E_MASTER` records one `inherited` status with `success=True` and lists every parent, including B_L3_BASE whose status is `not_applicable` (`execute_aggregations.py:539-555`).
- **Practical impact:** The record does not clearly distinguish strict-validated parents from parents where strict numeric validation was not applicable or not performed. A reviewer can overread the master’s single inherited success as a pass over every constituent field.
- **Narrow correction:** Represent inherited evidence per parent with that parent’s validation status and validated field scope; validate status-specific invariants when verifying a parent. Preserve `not_applicable` as distinct from `passed`.
- **Required before production reproduction:** Required for an unambiguous claim about the master’s strict-validation coverage; not evidence that Phase D source calls are missing.

### M2F-IA-06 — Test coverage does not establish successful Phase A–E integration

- **Severity:** Medium
- **Status:** Confirmed test gap.
- **Evidence:** Legacy refusal uses representative stage IDs (`test_phase_a_to_e_legacy_cache_is_rejected_without_running_aggregator`, lines 272-291); only Phase D has a phase-level forbidden-aggregator assertion (`:293-333`). The valid cache fixture is manually assembled (`:135-204`) and does not build a successful recorder stage or parent graph. No test exercises `record_cache_hit()` end-to-end, all Phase D field lists against actual synthetic aggregator functions, or successful A–E stage-to-run completion.
- **Practical impact:** Passing unit tests can coexist with call-order, recorder-state, or parent-binding defects in the real phase orchestration. The implementation report’s 49/1 count is historical and this audit ran no tests.
- **Narrow correction:** Add isolated synthetic integration tests for each stage’s recorder/manifest transition, a successful parent graph, one verified cross-run cache hit, and failure before artifact/run success. Keep all fixtures in temporary directories.
- **Required before production reproduction:** Required to establish the stated Phase A–E integration acceptance criteria.

### M2F-IA-07 — Local SHA-256 manifests are not authenticated attestations

- **Severity:** Low (known limitation, not an undisclosed implementation defect)
- **Status:** Confirmed and documented.
- **Evidence:** The provenance module explicitly says hashes do not authenticate operator, signer, approval, or historical execution (`aggregation_provenance.py:1-4`). No signature or protected trust root appears in the inspected source.
- **Practical impact:** A writer able to replace artifact, sidecar, and run manifest can recompute the hashes and self-report validation. The mechanism detects inconsistent bytes and stale identities when the recorded chain is trusted; it does not establish who created the chain.
- **Narrow correction:** Keep the claim limited to local integrity/provenance metadata; any authenticated approval or independent attestation requires separate governance and trust-root decisions.
- **Required before production reproduction:** Does not block a separately authorized technical reproduction if its evidentiary limits are accepted; it blocks claims of independently authenticated approval.

## 12. Required corrections before implementation acceptance

1. Make parent graph requirements explicit in the cache helper and repair the positive synthetic fixture that currently has a parent ID without a matching parent input.
2. Add successful synthetic A–E orchestration coverage, including parent lineage and `record_cache_hit()` behavior.
3. Record validation scope strongly enough to distinguish full-column validation from a subset and keep inherited/not-applicable parents distinct.
4. Verify output schema metadata on cache acceptance.
5. Either bind execution to immutable source/input snapshots or state that run identities are best-effort disk observations and do not attest exact consumed bytes.

Items 1–4 are narrow M2-F corrections. Item 5 may require future execution architecture and, for project inputs, separate authorization. No correction was implemented in this audit.

## 13. M2-F implementation acceptance and historical status

The current source is substantially safer than the old existence-and-size check. For the normal driver path, new outputs are isolated in a unique staging tree; legacy output paths are not reused; mismatching/missing sidecars fail closed; and current Phase D numeric fields appear covered by direct strict parser calls.

However, the reusable cache helper can accept incomplete parent claims if a caller supplies inconsistent expected data, cache schema metadata is not checked, and the tests do not establish successful Phase A–E integration. Therefore the implementation is **conditionally accepted**, pending the narrow corrections above. Do not interpret that decision as production data-quality validation or as permission to run a strict reproduction.

The historical lineage finding remains unchanged: **M2-F production strict-validation lineage is NOT ESTABLISHED**. A future strict staged run could establish new current validation evidence but cannot retrospectively prove which parser produced historical cached outputs. The M2-E membership gap, Stage 1B full-master-loading discrepancy, Blocker A identity review, external approval trust, and fresh preflight remain separate.

## 14. Final preservation verification

- Final branch: `master`.
- Final HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- No tests or project scripts ran during this audit.
- No protected data or production artifacts were accessed.
- No source, test, configuration, dependency, cache, or production artifact was changed.
- This audit report is the only path created by this audit. The existing M2-F reports were read only.
- No files were staged or committed; no destructive Git operation was run.
- Existing tracked modifications and untracked paths were preserved. The post-audit `git status --short` should differ from the pre-audit status only by this new report path (which is under a directory Git already reported as untracked).

