# M2-F Corrective Implementation v2 â€” Independent Audit

**Review type:** static source and test-code review
**Review date:** 2026-11-23
**Verdict:** `IMPLEMENTATION CONDITIONALLY ACCEPTED â€” SPECIFIC CORRECTIONS REQUIRED`

## 1. Executive conclusion

The corrective implementation materially addresses the prior audit findings. The cache validator now recursively traverses parent sidecars and checks their bytes, run manifests, stage bindings, validation states, and cycles. Validation traces record stage/scope, successful call counts, and element counts. Parquet structural metadata is recomputed from the footer. The synthetic integration test exercises actual Phase Aâ€“E driver/aggregator interfaces, all nine Phase D aggregate functions, run-summary recording, and a cache hit.

Static review found one **High** remaining parent-graph defect: the recursively verified parent output path and digest are not compared with the child input record that names that parent. The sidecar/output check binds only the basename. A child can therefore name one file as its parent input while recursive verification validates a different same-named file elsewhere in the repository. The same basename-only check can make a requested cached path differ from the path whose bytes are checked.

Two further assurance gaps remain:

- The validation helper proves full-column validation relative to the DataFrame supplied to it. The trace does not independently establish that this DataFrame covers the entire intended source scope, nor does it identify unique aligned batches. The current aggregator call sites appear to validate the DataFrames/chunks they consume, with L6 explicitly filtered to the declared L2 key set; that is source evidence, not a row-scope binding enforced by the reusable trace contract.
- Cache checks recompute structural metadata and compare it with the sidecar. The current driver does not supply a stage-specific expected output schema to `validate_cached_artifact()`. No authoritative expected schema registry was found in the inspected orchestration. The optional validator parameter is covered by a negative synthetic test, but phase-level schema binding is not established.

This review did not run tests. The preceding implementation report documents 72 passing focused tests plus one skip and 20 source-identity tests, but those are historical results and were not independently rerun here. M2-F historical production lineage remains **NOT ESTABLISHED**. SHA-256 values do not authenticate the producer or prove loaded-code or consumed-input-byte identity.

## 2. Scope and authorization confirmation

Inspected source code, test code, the previous independent audit, the corrective implementation report, and Git metadata. No project tests or scripts were executed. No raw ASUSE, master/intermediate, production-cache, CORE6, P2-DV, Discovery, Validation, Holdout, sample-position, or receipt contents were accessed. No gamma, estimator, aggregation, validator, worker, coordinator, benchmark, pilot, or preflight was run.

Only this audit report was created. No implementation, tests, configuration, dependency, data, or existing report was modified. Nothing was staged or committed.

## 3. Repository state

- Branch: `master`
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- Audit report target was absent before creation.
- Existing modified tracked paths included `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Existing untracked paths included the M2-F implementation module, tests, prior reports, and unrelated project work. They were preserved.
- `git diff --check` returned exit 0. No test suite was run for this audit.

Git emitted warnings that the user's global ignore file could not be read and that several modified files have LF-to-CRLF working-tree conversion configured. These were informational; no Git configuration or files were changed.

## 4. Files and functions inspected

### Source

- `src/schememmatch/aggregation_provenance.py`: `parquet_structural_metadata()`, `_validate_validation_record()`, `_verify_artifact_chain()`, `build_artifact_manifest()`, `write_json_exclusive()`, `write_json_atomic_replace()`, `write_bytes_exclusive()`, `publish_temp_exclusive()`, `AggregationRunRecorder.begin_stage()`, `verify_parent_artifact()`, `record_artifact()`, `record_cache_hit()`, `mark_failed()`, `mark_complete()`, and `validate_cached_artifact()`.
- `scripts/execute_aggregations.py`: `_begin_stage()`, `_record_stage_artifact()`, `_save()`, `_skip_if_exists()`, Phase Aâ€“F functions, `AGG_VALIDATION_FIELDS`, and failure handling.
- `src/schememmatch/io_utils.py`: `StrictValidationTrace`, `start_strict_validation_trace()`, `strict_validation_evidence()`, `stop_strict_validation_trace()`, `strict_numeric_series()`, `strict_numeric_frame_column()`, and `iter_csv_chunks()`.
- `src/schemematch/aggregation.py`: input readers and strict-validation calls in all Phase D aggregators, `load_l3()`, and `derive_l2_features()`.

### Tests and reports

- `tests/test_aggregation_provenance_cache.py`
- `tests/test_strict_numeric_tokens.py`
- `tests/test_aggregation_provenance_integration.py`
- `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_strict_numeric_validation_independent_audit_v1.md`
- `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_strict_numeric_validation_corrective_implementation_v2.md`

## 5. Parent graph audit

### Verified improvements

`build_artifact_manifest()` checks that parent IDs are unique and that declared parents map one-to-one to `artifact:<parent-id>` input identities. `_verify_artifact_chain()` rejects duplicate parent IDs and duplicate input identities, recursively opens parent sidecars, checks artifact ID and source identity, checks byte hashes and sizes, verifies a successful originating run and exactly one successful stage-to-sidecar binding, compares inherited validation evidence, and detects cycles using a `visiting` set. Tests cover valid and invalid graphs, parent sidecar/output tampering, failed parent runs, duplicate bindings, and cycles.

These controls close the original fixture defect: the positive cache fixture now contains an actual synthetic `l2_base` parent artifact and a matching `artifact:l2_base` input.

### Finding PARENT-01 â€” parent input is not bound to recursively verified output

**Severity: HIGH**
**Affected code:** `src/schememmatch/aggregation_provenance.py`, `_verify_artifact_chain()` around lines 363â€“368 and 403â€“424; `validate_cached_artifact()` around lines 851â€“855.

The input loop verifies the child manifest's `item.path`, size, and SHA-256 (lines 403â€“409), derives a parent sidecar from that input path, and recursively verifies the sidecar (lines 415â€“424). However, it does not compare the child's input record path/hash/size with the recursively verified parent's `output.path`/`sha256`/`size_bytes`. In addition, the recursive verifier checks only that the output basename matches the sidecar basename (lines 363â€“368); it does not require the full normalized output path to be the path corresponding to that sidecar. `validate_cached_artifact()` also does not pass its requested `artifact_path` into `_verify_artifact_chain()` as an expected output path.

**Failure scenario:** a sidecar beside `run/interim/l2_base.parquet` can declare an output at another repository location whose filename is also `l2_base.parquet`. The child input record can hash the file beside its own sidecar, while recursion validates the different file declared by the parent sidecar. Both byte checks can pass independently, yet the childâ€™s declared parent input is not the verified parent output. Likewise, a caller can request a cache path whose basename matches the sidecar while the sidecar points elsewhere.

**Evidence/test gap:** current parent tests exercise missing IDs, duplicate mappings, tampering, failed runs, duplicate stage binding, and cycles. They do not exercise a parent with a same-basename output path elsewhere or assert equality between the child parent-input record and the recursively verified parent output identity.

**Narrow correction:** pass the expected artifact path through the verifier and require canonical repository-relative path equality between the requested artifact, sidecar-bound output, and parent input. After recursive verification, require exact equality of the child parent-input identity (`path`, `sha256`, and `size_bytes`) to the verified parent output identity. Add synthetic same-basename/different-directory and altered-parent-input-hash tests. Until fixed, recursive graph verification does not establish exact parent-to-input binding for all manifests.

## 6. Validation trace and full-column coverage

### Verified improvements

`StrictValidationTrace` is immutable and context-local. It records stage ID, scope ID, expected fields, and successful validation events. The strict parser appends an event only after malformed, boolean, and non-finite checks complete. `strict_numeric_frame_column()` obtains the named column from a DataFrame and supplies that frame's row count to `strict_numeric_series()`. `strict_validation_evidence()` rejects missing declared fields, wrong scopes, failed events, unaligned field invocation counts, empty calls, and multiple calls under `single` mode. It serializes invocation count, validated element count, per-invocation element counts, scope, coverage, and success outcome without raw values.

The synthetic tests directly cover expected-field omission, full-frame helper acceptance, a Series subset with mismatched declared length, single-mode duplicate rejection, aligned-chunk duplicate acceptance, failed validation not recording success, and context isolation/nested reset.

### Finding VALIDATION-01 â€” scope/batch identity is not independently bound

**Severity: MEDIUM**
**Affected code:** `src/schemematch/io_utils.py`, `strict_validation_evidence()` lines 57â€“104, `strict_numeric_series()` lines 146â€“187, and `strict_numeric_frame_column()` lines 191â€“204.

The helper proves that the entire named column of the DataFrame passed to that call was validated. It does not prove that the supplied DataFrame is the complete intended scope. A caller can pass a subset DataFrame while retaining the same declared `scope_id`; the helper sets `expected_length=len(frame)` from that subset and records `coverage="full_named_frame_column"`. In `aligned_chunks` mode, calls are compared by element-count sequence only. There is no batch identity, row-scope token, uniqueness check, or independently declared expected total row count. Replaying a batch can therefore increase the recorded invocation/element counts without proving additional rows were covered.

**Current-path qualification:** static inspection shows current aggregators call the helper on the DataFrame they then aggregate; L6's filtered scope is explicitly named, and L11 validates each chunk before accumulation. No current call site was found that validates a known subset and then sums the unvalidated remainder. This mitigates the ordinary source path but does not make the reusable evidence contract independently prove complete intended-source coverage.

**Evidence/test gap:** the subset test supplies a sliced Series but manually supplies the original frame length. It does not pass a sliced DataFrame to `strict_numeric_frame_column()`. The aligned-chunk duplicate test confirms duplicate invocations are accepted by that mode; it does not prove that each event corresponds to a distinct reader batch.

**Narrow correction:** bind validation to a reader-issued scope/batch token or explicit expected row/chunk contract. Each field event for a batch should share that token; repeated tokens should fail, and the recorded total should match the completed scope. Keep tokens or digests data-free in manifests. Add tests for a subset DataFrame under the original scope and replayed aligned chunks. The present trace can be described as call evidence over supplied frames, not independent row-membership evidence.

## 7. Parquet metadata audit

### Verified improvements

`parquet_structural_metadata()` uses `pyarrow.parquet.read_metadata()` and `read_schema()` to inspect the footer/schema without loading all rows. `_verify_artifact_chain()` checks nonempty output, byte size, SHA-256, reads Parquet metadata, and compares recomputed row count, ordered columns, pandas dtypes, and Arrow schema with the sidecar. Malformed Parquet and absent/inconsistent sidecar metadata fail closed. `validate_cached_artifact()` compares with `expected["output_metadata"]` when supplied. Synthetic tests cover these structural mismatches, sidecar tampering, and an expected-schema mismatch.

### Finding SCHEMA-01 â€” expected stage schema is not bound in the driver

**Severity: MEDIUM**
**Affected code:** `src/schemematch/aggregation_provenance.py`, `validate_cached_artifact()` lines 851â€“855; `scripts/execute_aggregations.py`, `_skip_if_exists()` lines 299â€“320 and `_begin_stage()` lines 126â€“210.

The optional `expected.output_metadata` comparison is implemented, but `_begin_stage()` does not place `output_metadata` in its expected contract, and `_skip_if_exists()` passes that contract unchanged. No stage-specific expected output-schema registry was found in the inspected driver. Consequently, ordinary cache acceptance proves that Parquet bytes agree with the sidecar's self-reported structural metadata, but does not compare them with an independently declared stage schema. A wrong-schema artifact created with a matching output hash and matching sidecar/run binding could pass structural self-consistency checks.

The nested metadata version identifier (`metadata_schema`) is returned by `parquet_structural_metadata()` but is not compared to the recomputed version in `_verify_artifact_chain()`; the validator checks the Parquet format marker and structural fields. This is a smaller versioning gap.

**Evidence/test gap:** the expected-schema test directly calls the utility with a deliberately mismatched schema. The integration test does not demonstrate a positive phase-specific expected schema being passed through `_begin_stage()` to cache validation.

**Narrow correction:** decide whether Stage 2 has exact output-schema contracts. If it does, declare them per stage and pass them into the expected cache identity. If it does not, document that current cache verification is structural self-consistency only. Also reject unsupported `metadata_schema` values and test both supported and unsupported versions. Metadata verification remains separate from numeric-value validation.

## 8. Phase Aâ€“E and run-level integration coverage

The integration test creates temporary synthetic raw-path placeholders and monkeypatches the readers to return fabricated frames. It invokes the actual driver functions for L2 base, L2-derived, L3, L6 orphan preservation, all Phase D entries, master assembly, and run summary. The test checks successful run completion; `not_applicable` status for B/C; the Phase A declared/observed fields; all nine Phase D declared and observed fields plus positive element counts; inherited parent statuses; and one second-run cache hit recorded with `reused_from_run_id`. A separate test injects a malformed synthetic numeric token and checks failure status, trace reset, no successful artifacts, and refusal to mark the run complete.

**Coverage limitation:** tests are substantial and use real orchestration interfaces, but they assert only a subset of the evidence schema in Phase Aâ€“D (for example, they do not assert each field's scope, invocation count, element vector, coverage label, or outcome in the integration test). Those properties have unit-level checks. The source field declaration table and actual functions are manually duplicated in the test, so a simultaneous incorrect edit to both could preserve agreement; direct cross-reference to `AGG_VALIDATION_FIELDS` would be stronger.

The integration suite is synthetic. It proves that the orchestrated code path works for those fabricated inputs and environment, not that production data passed validation or that historical artifacts came from that code.

## 9. Source/execution identity limitation

The corrective report accurately discloses that source/input hashes are best-effort disk observations. Source files may already be imported before hashing; input files may be read after their hashes are captured. Before/after disk checks do not prove the identity of loaded Python code or exclude a change-and-restore interval. Hashes are not authenticated provenance. Immutable snapshots or descriptor-bound reads are reasonable future architectural options, but were not implemented and require separate authorization.

This item is **documented, not technically closed**. No source allowlist expansion or P2 identity change was made by this audit.

## 10. Synthetic test coverage assessment

The table below reflects static assertions inspected in test source; tests were not executed during this audit.

| Invariant | Test evidence | Assessment |
|---|---|---|
| Parent graph positive and inconsistent declaration refusal | `test_parent_graph_is_verified_and_inconsistent_mappings_are_rejected` | DIRECT, with path/hash equivalence gap remaining |
| Duplicate parent input mapping | `test_duplicate_parent_input_mapping_is_rejected` | DIRECT for duplicate input ID |
| Parent sidecar/output/run/stage tampering | `test_parent_artifact_tampering_and_run_binding_fail_closed` | DIRECT |
| Cycle rejection | `test_parent_cycle_fails_closed` | DIRECT |
| Same-basename parent path substitution | No test found | MISSING |
| Missing expected validation field | `test_trace_rejects_an_omitted_expected_field` | DIRECT |
| Full named frame and Series length mismatch | `test_full_frame_column_is_accepted_and_subset_is_rejected` | DIRECT for Series-length mismatch; subset DataFrame under same scope MISSING |
| Single duplicate call and aligned chunk duplicate behavior | `test_duplicate_invocations_follow_explicit_single_or_aligned_chunk_contract` | DIRECT; uniqueness of chunks MISSING |
| Failed validation call is not recorded | `test_wrong_element_count_and_failed_call_do_not_record_success` | DIRECT |
| Context isolation and nested reset | `test_trace_isolation_between_contexts_and_nested_reset` | DIRECT |
| Parquet structural metadata mismatch cases | `test_parquet_metadata_is_recomputed_and_mismatches_fail_closed` | DIRECT by static assertion inspection |
| Expected schema mismatch | `test_expected_stage_output_schema_is_checked_on_cache_acceptance` | DIRECT at helper API; phase contract wiring MISSING |
| Phase Aâ€“F synthetic integration and cache hit | `test_synthetic_phase_a_to_f_lineage_and_cross_run_cache_hit` | DIRECT for core orchestration and hit recording; evidence-field depth partial |
| Mid-stage failure and run failure state | `test_mid_stage_failure_resets_trace_and_cannot_complete_run` | DIRECT |
| Historical production lineage | No synthetic test can establish this | NOT TESTABLE HERE |

The implementation report records the focused suites as 72 passed/1 skipped and source identity tests as 20 passed. Those counts are **historical reported results**, not results produced by this independent audit.

## 11. Findings register

| ID | Severity | Status | Required narrow action |
|---|---|---|---|
| PARENT-01 | HIGH | Unresolved | Bind the exact child parent-input path/hash/size to the recursively verified parent output and bind requested cache path to sidecar output path. Add same-basename substitution tests. |
| VALIDATION-01 | MEDIUM | Partially resolved | Add reader-issued scope/batch identity or expected row/chunk contract; reject replayed batch identities and subset DataFrames represented under a full-scope label. |
| SCHEMA-01 | MEDIUM | Partially resolved | Declare per-stage expected schemas if they are part of the contract, wire them through cache validation, and validate metadata schema version. Otherwise explicitly limit assurance to sidecar structural self-consistency. |
| IDENTITY-01 | MEDIUM | Documented limitation | Retain the explicit caveat. Exact loaded-code and consumed-input-byte identity require a separately authorized architecture change. |
| HISTORY-01 | HIGH | Not established | No historical production attestation binds strict-validator identity and successful execution to cached aggregation outputs and the downstream CORE6 matrix. Synthetic tests cannot close this gap. |

No evidence was found that the current fresh synthetic path bypasses strict parser calls for the declared Phase D fields. This is a source-code observation, not historical production proof.

## 12. Acceptance decision

`IMPLEMENTATION CONDITIONALLY ACCEPTED â€” SPECIFIC CORRECTIONS REQUIRED`

The v2 corrective implementation resolves the original parent-recursion, trace detail, metadata recomputation, and integration-coverage gaps substantially. The independent acceptance remains conditional because PARENT-01 is a concrete parent/input identity defect, VALIDATION-01 leaves the intended row scope and unique batches unbound, and SCHEMA-01 leaves expected phase schema binding absent from the actual driver. These findings concern implementation assurance. Historical production M2-F lineage remains unestablished separately.

## 13. Preservation and boundary confirmation

- Branch/HEAD before and after review: `master` / `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- `git diff --check`: exit 0.
- No tests or project scripts ran.
- No protected data, production artifact contents, sample positions, gamma, estimator, worker, coordinator, benchmark, pilot, or preflight were accessed or executed.
- No source, test, configuration, dependency, dataset, or existing report was modified.
- Only this new independent audit report was created.
- Nothing was staged or committed; pre-existing modifications and untracked paths were preserved.
