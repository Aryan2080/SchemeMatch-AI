# P2 Provenance Remediation v1

## Scope and initial repository state

This remediation addresses the sample-position digest anchor finding (S-1) and source/configuration identity finding (P-1) from `p2_execution_readiness_audit_v1.md`. The work was limited to provenance code, synthetic tests, and this report. No execution was authorized or performed.

At inspection, the repository was on branch `master` at `ff3c0fa455ef82cc821d4e6da31024228e65464b`. There were no staged paths. Pre-existing changes included modifications to `src/schememmatch/process_telemetry.py` and `tests/general_clustering/test_p2_bench_process_telemetry.py`, and numerous unrelated untracked files. Those were preserved. The P2-BENCH runner, worker, configuration, and some tests already existed as untracked worktree files; therefore HEAD alone could not identify the executed source.

## Existing artifact lifecycle and changes

The parent runner (`execute_selected_run()` in `src/schememmatch/p2_bench.py`) validates inputs, creates a unique staging directory, invokes the supervised worker, validates its result and artifacts, then writes a run manifest and publishes the completed directory. The worker entry point is `scripts/experiments/general_clustering/stage4b_p2_bench_worker.py`; it calls `execute_worker()` in `p2_bench.py`. Previously, sample positions carried an embedded digest but had no independently supplied expected digest. Worker and parent result metadata did not bind execution to an explicit, content-addressed identity for the actual dirty/untracked source set.

The remediation adds independent verification contracts while retaining the existing sampling policy, six-run design, estimator, supervision, and staging/publication architecture. It does not create the actual sample vector or receipt.

## S-1 — Sample-position receipt

### Receipt and digest contract

`build_sample_anchor_receipt()` creates a versioned in-memory receipt contract (`stage4b_p2_pilot_sample_anchor_v1`). The contract records the experiment identifier, receipt schema version, sampling method, PCG64 bit generator, seed `20261120`, Discovery population size `463255`, sample size `20000`, no replacement, returned-order preservation, ordered-vector digest, digest algorithm, canonical serialization description, creation timestamp, approval status, and approval reference.

The ordered positions digest is SHA-256 over the positions encoded as signed 64-bit little-endian integers in C order. The serialization is order-sensitive and does not sort or normalize positions. Approved population, sample size, method, generator, seed, and order policy are validated against the existing configuration; they have not been changed.

### Validation and publication behavior

`load_sample_anchor_receipt()` requires an independently supplied expected SHA-256 for the exact receipt bytes. It verifies that digest before parsing and schema validation. `load_or_create_pilot_sample_positions()` validates the sample artifact's own structure and embedded digest, then independently compares the ordered vector digest to the externally anchored receipt. A missing receipt, missing sample artifact, malformed or conflicting receipt, digest mismatch, duplicate position, invalid type, incorrect length, or out-of-range position fails closed. The legacy `create_if_missing` argument is retained for compatibility but no longer permits regeneration through this load path.

Receipt and explicitly supplied anchored-vector publication use no-replace first-writer semantics via atomic same-directory hard-link publication. An identical first-writer receipt is accepted; conflicting bytes are rejected. Unsupported publication behavior fails closed. No sample generation was added to the runner or worker by this remediation.

The parent passes the expected receipt digest to the worker and verifies the receipt and vector before launch and again after worker completion. The worker performs the same checks. The parent run manifest records the verified receipt identifier, receipt SHA-256, and ordered sample-position SHA-256. This gives all six run configurations a shared expected digest.

### Trust limitation

Repository inspection found no existing signature, protected artifact store, or approval-controlled immutable receipt location. A separate JSON file and atomic no-replace write do not make the receipt cryptographically immutable or authenticate its approver. The mechanism is an independent *validation interface* only when the expected receipt SHA-256 is obtained out of band from a trusted approval-controlled record. Until the project designates that channel and records the digest there, S-1 is technically supported but its trust anchor is operationally unresolved. No signature key or new security system was invented.

## P-1 — Execution source identity

`build_execution_source_identity()` records a versioned, explicit source identity. It includes Git HEAD, an execution-scope clean/dirty state, scoped Git status evidence, an explicit sorted manifest of execution-relevant source files and their SHA-256 digests, the exact configuration file digest and normalized configuration-document digest, and runtime Python/dependency versions validated by the existing runtime contract. The source file set is explicit and includes the package initializer, `p2_bench.py`, process telemetry, mixed-representation contract, parent runner, worker, and the selected configuration. It does not hash the entire repository indiscriminately.

The canonical source-bundle digest is calculated over the identity payload without its own digest, avoiding self-reference. `validate_source_identity()` validates schema, required fields, paths, digest formats, manifest ordering, configuration identity, and bundle digest. `verify_execution_source_identity()` recomputes the current identity and requires equality.

The parent captures the identity before worker launch, writes it into the run staging area, and passes its path to the worker. The worker verifies it before loading execution inputs and again after fitting before writing `worker_result.json`. The worker result contains the source identity and environment. The parent validates both against its expected identity, recomputes source identity after worker completion to detect changes during execution, and records the same identity and bundle digest in `run_manifest.json`. Missing, malformed, mismatched, or changed identity blocks publication.

Git revision, scoped dirty state, source-bundle digest, and exact configuration digest remain distinct fields. The digest identifies the declared execution source; it does not authenticate that source or replace review/checkpoint controls. Unrelated worktree files are deliberately outside the explicit execution-source set.

## Synthetic test matrix

All tests below use fabricated vectors, temporary receipt/source directories, synthetic configuration documents, and mocked parent/worker paths. No project sample artifact or project data was opened.

| Requirement | Test(s) |
|---|---|
| Valid independently anchored receipt and vector | `test_valid_independent_receipt_and_matching_vector_load` |
| Modified/reordered vector conflicts with original receipt digest | `test_sample_vector_tampering_or_reordering_conflicts_with_anchor` |
| Missing receipt and missing sample fail closed; no regeneration | `test_missing_receipt_fails_closed_before_sample_is_used`; `test_missing_sample_does_not_regenerate_even_when_caller_requests_creation` |
| Receipt metadata, experiment, seed, size and expected digest validation | `test_receipt_contract_rejects_changed_experiment_or_sampling_metadata`; `test_receipt_digest_must_match_independent_expected_value` |
| Invalid vector length, duplicate and out-of-range values | `test_anchor_creation_rejects_invalid_ordered_positions` |
| Conflicting publication, overwrite prevention and concurrent first writer | `test_receipt_publication_is_no_replace_and_conflicts_fail_closed`; `test_concurrent_receipt_first_writer_has_one_winner_and_no_overwrite`; `test_anchored_sample_artifact_refuses_conflicting_overwrite` |
| Six configurations share one receipt and ordered digest | `test_all_six_runs_share_one_receipt_identity_and_ordered_digest` |
| Clean, dirty, untracked, source/config change detection | `test_source_identity_records_clean_and_dirty_or_untracked_execution_files`; `test_source_identity_detects_source_and_configuration_changes` |
| Parent/worker identity agreement and change after capture | `test_parent_worker_source_identity_match_and_change_after_capture` |
| Missing/malformed source identity fails closed | `test_source_identity_validation_fails_closed` (parameterized) |
| Parent publication rejects missing or mismatched receipt/source provenance | `test_parent_rejects_final_sampling_provenance_and_categorical_prototype_gaps`; `test_parent_rejects_worker_result_mismatch_and_keeps_staging`; `test_parent_refuses_unverified_mapping_before_launch` |

The test contracts also exercise rejection of a vector whose embedded digest is recomputed after mutation: because the expected digest comes from separately supplied receipt bytes, updating only the sample artifact cannot satisfy the anchor.

## Verification

Commands were run with `.venv_kprototypes` and numerical-library thread pools limited to one thread. Both test invocations were sequential; no worker CLI or benchmark command was run.

Focused provenance and parent-runner tests:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=short --basetemp '.tmp\p2_provenance_final_focus5' tests/general_clustering/test_p2_provenance.py tests/general_clustering/test_p2_bench_runner.py
```

Result: **113 passed, 0 failed, 0 skipped**.

Combined relevant synthetic regression suite:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=short --basetemp '.tmp\p2_provenance_final_regression' tests/general_clustering/test_p2_provenance.py tests/general_clustering/test_p2_bench_runner.py tests/general_clustering/test_kprototypes_synthetic_component.py tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_system_memory_telemetry.py
```

Result: **223 passed, 0 failed, 0 skipped**.

Python compilation completed successfully for `p2_bench.py`, the worker entry point, and the two changed/created test files. Final `git diff --check` and trailing-whitespace scan are recorded after report creation in the task completion summary.

## Files changed for this task

- Updated `src/schememmatch/p2_bench.py`.
- Updated `scripts/experiments/general_clustering/stage4b_p2_bench_worker.py`.
- Updated `tests/general_clustering/test_p2_bench_runner.py`.
- Created `tests/general_clustering/test_p2_provenance.py`.
- Created this report.

Pre-existing worktree modifications and unrelated untracked files were preserved. Nothing was staged or committed.

## Remaining limitations and approval decisions

1. The expected receipt digest must be placed in a designated approval-controlled channel before a real run. The repository does not currently supply authenticated immutable anchoring.
2. The source identity is reproducible identification, not a digital signature. Review and a separately authorized Git checkpoint remain necessary.
3. The source manifest is intentionally scoped; changes outside its declared execution-relevant files do not alter the source-bundle digest.
4. The actual sample vector and receipt have not been generated, and no real-data execution has been validated.

## Execution boundary

No Discovery, Validation, or Holdout row-level values were accessed. The real sample-position artifact was neither read nor generated. No project gamma was calculated; no model was loaded, fitted, or predicted; no P2-BENCH/P2-PILOT worker was launched; and no benchmark result was published. No dependencies were installed or changed, and no files were staged or committed. P2-PILOT remains unauthorized.
