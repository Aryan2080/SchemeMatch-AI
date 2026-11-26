# P2 Six-Run Manifest Consistency Audit v1

## Design and implementation

Added a separate read-only utility in `src/schememmatch/p2_manifest_audit.py`:

- `audit_six_run_manifests()` accepts exactly six manifest mappings or paths, the frozen configuration path, and mandatory expected receipt and source-bundle SHA-256 values. Optional expected Discovery input and category-mapping hashes allow external pinning of those values as well.
- The utility reads only the supplied manifest JSON files and frozen configuration JSON. It does not open run directories, model/assignment/prototype artifacts, sample artifacts, receipts, or project data.
- It derives the six expected run IDs from `load_pilot_config()` and checks the approved experiment identity and full frozen configuration digest. It verifies run IDs are present exactly once and rejects missing, duplicate, unexpected, malformed, or contradictory records.
- It validates each run's process/supervision success state, worker-memory evidence, preflight and system-memory sample evidence, required artifact inventory names and SHA-256 syntax, and manifest timestamps.
- It compares receipt ID/hash, ordered sample digest, sample artifact hash/path, source bundle and complete source identity, input manifest identity/checksum, mapping checksum, experiment identity, and full configuration digest across all six manifests.
- `main()` exposes the same read-only audit as a CLI. It prints a JSON consistency result or exits with code 2 on a validation failure.

The output explicitly reports `receipt_hash_authenticated: false` and `source_identity_authenticated: false`. Supplied expected values are compared, not authenticated. An `approval_status` or similar self-report is not treated as evidence; unknown manifest fields fail the strict manifest schema check.

### Configuration binding detail

The current parent manifest schema records `run_id` and `config_sha256`, where `config_sha256` is the canonical digest of the complete frozen six-run `PilotConfig`; it does not separately store a selected-run configuration digest or repeat the estimator parameter object. The run ID is the deterministic identifier produced from that config's estimator seed and gamma multiplier and is matched to exactly one entry in the frozen config. The shared full-config digest commits to the complete six-entry Cartesian matrix and all fixed estimator parameters, while the run ID selects the corresponding entry. Together these provide structural matrix binding for each manifest.

This does not independently prove which parameters the estimator actually received. The manifest-only audit does not inspect `worker_result.json` content; it relies on the parent publication gate, which validated the worker result before writing the manifest. The artifact inventory hash identifies bytes only if separately checked against those bytes; it does not prove or reveal their contents. A future manifest schema could include the selected run configuration object plus its canonical per-run digest, and an independent artifact audit could read and validate the worker result, for direct per-run parameter verification.

## Exact fields validated

### Top-level run manifest

The utility requires the current exact `stage4b_p2_pilot_run_manifest_v1` field set and validates:

- `manifest_schema_id`, `experiment_id`, `run_id`, `input_manifest_id`.
- `input_sha256`, `mapping_sha256`, `model_sha256`.
- `sample_positions_sha256`, `sample_positions_artifact_sha256`, `sample_positions_artifact`.
- `sample_anchor_receipt_id`, `sample_anchor_receipt_sha256`.
- `source_identity`, `source_bundle_sha256`.
- `config_sha256`, `process`, `fit_status`, `convergence`, `artifacts_sha256`, `created_utc`.

Hashes must be lowercase 64-character SHA-256 hex strings. Receipt ID must agree with experiment ID and ordered sample digest. Nested source identity must pass the source-identity schema/digest checks and match the top-level bundle digest. Configuration digest must equal the canonical digest of the loaded frozen `PilotConfig`.

### Run matrix

The frozen configuration loader validates the exact six-run Cartesian product of estimator seeds `20261109`, `20261110` and gamma multipliers `0.5`, `1.0`, `2.0`, along with `k=4`, `init=Cao`, `n_init=1`, `n_jobs=1`, and `max_iter=50`. The manifest audit requires each expected run ID exactly once and checks the common frozen configuration digest on every record.

### Process/supervision evidence

Each run must report successful worker exit (status `success`, code 0), confirmed reaping, cleanup status `reaped`, no termination request or cleanup errors, no timeout, enforced worker memory cap with complete lifetime measurement under cap, successful system-memory preflight, at least one valid preflight observation and at least one valid periodic observation, complete/fresh evidence for every observation, no physical or commit hard-stop, no supervision exception, and the expected process state `worker_succeeded_fit_result_required`. Commit warning evidence is accepted only when it agrees with the included samples and no hard-stop occurred. Preflight-only evidence is insufficient.

### Artifact inventory

Each manifest must contain hashes for `model.joblib`, `prototypes.json`, `sample_assignments.parquet`, `worker_result.json`, `worker_stdout.log`, `worker_stderr.log`, `source_identity.json`, `run_config.json`, and `supervision.json`. All inventory keys must be simple filenames and all inventory digest values must be valid SHA-256 strings. `model_sha256` must agree with the inventory's `model.joblib` digest. The utility validates manifest-declared hashes structurally; it does not open or rehash the corresponding artifacts.

## Synthetic test matrix

Tests use fabricated manifest dictionaries, synthetic source identity payloads, temporary manifest JSON files, and the checked-in configuration contract. They do not read actual run manifests or artifacts.

| Scenario | Test(s) | Result |
|---|---|---|
| Valid six-run set; reports expected digests as unauthenticated; input dictionaries unchanged | `test_valid_six_manifest_matrix_is_read_only_and_reports_untrusted_digests` | PASS |
| Valid preflight plus periodic memory evidence | `test_valid_preflight_and_periodic_memory_evidence_is_accepted` | PASS |
| Manifest paths are read-only inputs | `test_manifest_paths_are_read_only_inputs` | PASS |
| Missing run | `test_missing_run_fails_closed` | PASS |
| Duplicate run ID | `test_duplicate_run_fails_closed` | PASS |
| Unexpected run ID | `test_unexpected_run_fails_closed` | PASS |
| Receipt hash, ordered digest, sample-artifact hash, input checksum, mapping checksum disagreement | `test_cross_run_receipt_sample_and_input_provenance_mismatches_fail` (parameterized) | PASS |
| Expected source digest mismatch and malformed/inconsistent nested source identity | `test_external_source_digest_and_nested_identity_must_match` | PASS |
| Frozen config digest / run binding mismatch; unsupported estimator parameter claim | `test_run_id_and_frozen_config_digest_bind_selected_run`; `test_unexpected_estimator_parameter_claim_is_not_accepted_as_run_binding` | PASS |
| Worker exit, timeout, cleanup, worker-memory, system-memory and telemetry failures | `test_invalid_process_or_supervision_evidence_blocks_audit` (parameterized) | PASS |
| Preflight-only, periodic-only, repeated preflight without periodic, and missing sample list rejected | `test_system_memory_requires_preflight_and_periodic_samples` (parameterized) | PASS |
| Missing or malformed artifact inventory entries; model digest disagreement | `test_artifact_inventory_fails_closed` (parameterized); `test_model_digest_must_agree_with_inventory` | PASS |
| Missing or malformed expected receipt/source digest | `test_missing_or_malformed_external_digest_fails_closed` (parameterized) | PASS |
| Self-reported approval field is rejected and never yields trust status | `test_self_reported_approval_is_neither_accepted_as_schema_nor_trusted`; `test_extra_receipt_approval_claim_is_rejected_as_untrusted_metadata` | PASS |

## Test and verification results

Focused synthetic audit suite:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=short --basetemp '.tmp\p2_manifest_targeted_tests' tests/general_clustering/test_p2_six_run_manifest_audit.py
```

Result after periodic-evidence correction: **34 passed, 0 failed, 0 skipped**.

Audit plus directly relevant provenance and parent-runner regression suites:

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q --tb=no --basetemp '.tmp\p2_manifest_combined_retry' tests/general_clustering/test_p2_six_run_manifest_audit.py tests/general_clustering/test_p2_provenance.py tests/general_clustering/test_p2_bench_runner.py
```

Result after periodic-evidence correction: **147 passed, 0 failed, 0 skipped**. A preceding combined invocation reported two failures and then hit a pytest `MemoryError` while formatting failure details; it did not yield a usable traceback. The focused audit suite and provenance/runner suites passed separately, and the combined retry above passed. The initial unexplained invocation is retained here as an environment/test-run limitation rather than silently omitted.

Compilation command:

```powershell
.\.venv_kprototypes\Scripts\python.exe -m py_compile src/schememmatch/p2_manifest_audit.py tests/general_clustering/test_p2_six_run_manifest_audit.py
```

Result: passed. `git diff --check` and a trailing-whitespace scan of the new files passed.

## Trust limitations and residual risks

1. **Expected digest authentication is external.** The caller supplies expected receipt and source hashes. There is no trusted provider, signature validation, or approval identity integration. The result intentionally does not claim authentication.
2. **Audit is manifest-only.** Artifact hashes are checked for presence, syntax, and internal model-hash consistency; artifacts are not opened or independently rehashed. This preserves the requested scope.
3. **Per-run estimator parameters are represented indirectly.** The current manifest binds a specific run ID to the digest of the full frozen six-run config. It does not carry a separate per-run config digest. The worker artifact inventory hash is not a substitute for examining worker-result contents; the earlier parent publication gate is relied upon for that validation.
4. **No six-run ledger or output is created.** The tool only returns a consistency summary and does not persist a ledger or change run directories.
5. **External input/mapping pins are optional parameters.** Even when omitted, all six manifests must agree and values must be well-formed; callers seeking independent expected input/mapping provenance should supply those expected hashes.

## Files changed

- Created `src/schememmatch/p2_manifest_audit.py`.
- Created `tests/general_clustering/test_p2_six_run_manifest_audit.py`.
- Created this report.

Existing modifications and unrelated untracked files were preserved. No file was staged or committed.

## Safety confirmation

Only source/configuration contracts and synthetic fixtures were inspected or exercised. No Discovery, Validation, or Holdout row-level data was accessed. The real sample-position artifact and receipt were not read, generated, or validated. No project gamma was calculated; no K-Prototypes model was loaded or fit; no worker was launched; and no run was published or modified. P2-PILOT remains unauthorized.
