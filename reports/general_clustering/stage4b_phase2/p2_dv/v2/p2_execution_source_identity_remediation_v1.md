# P2-BENCH Execution Source Identity Remediation v1

## Outcome

Blocker A is corrected for the inspected P2-BENCH dependency path. The explicit source identity now includes the six-run manifest auditor, and its builder rejects unsafe or ambiguous allowlist paths. The source identity remains a scoped integrity record; it is not authenticated approval and does not prove which code was already loaded into a running process.

## Original defect and impact

`build_execution_source_identity()` in `src/schememmatch/p2_bench.py` hashed an explicit source allowlist, but the six-run coordinator imported `audit_six_run_manifests()` dynamically from `src/schememmatch/p2_manifest_audit.py`. Because that module was omitted, edits to the final cross-run publication gate did not affect the source-bundle digest. A parent and worker could therefore agree on an identity that did not bind the code responsible for accepting the six manifests.

## Dependency inspection and scope

Inspection used static import searches and direct source review of the coordinator, worker, supervision module, manifest auditor, mixed-representation validator, and both CLI entry points. The direct project-source dependency chain found was:

```text
parent CLI ─┐
            ├─> schememmatch.p2_bench ──> mixed_representation
worker CLI ┘                          ├─> process_telemetry
                                      └─> p2_manifest_audit (dynamic import at six-run audit)
                                           └─> p2_bench contracts
```

`p2_manifest_audit.py` imports validation and configuration contracts from `p2_bench.py`; it does not import another local project module. The import review found no additional dynamic project-source imports in the inspected execution path.

## Implemented allowlist

The `SOURCE_IDENTITY_FILES` allowlist now contains:

| Path | Why included |
|---|---|
| `src/schememmatch/__init__.py` | Package initialization runs when the package is imported. |
| `src/schememmatch/p2_bench.py` | Contains configuration, source-identity, worker, parent, coordinator, and publication orchestration logic. |
| `src/schememmatch/p2_manifest_audit.py` | Coordinator dynamically imports it to validate all six run manifests before promotion. |
| `src/schememmatch/process_telemetry.py` | Supplies process and system-memory supervision called by the parent lifecycle. |
| `src/schememmatch/mixed_representation.py` | Defines the mixed-feature validation and schema contracts used by the worker. |
| `scripts/experiments/general_clustering/run_stage4b_p2_bench.py` | Parent CLI entry point. |
| `scripts/experiments/general_clustering/stage4b_p2_bench_worker.py` | Isolated worker CLI entry point. |

The selected configuration file is added separately to the identity as the sole `configuration` entry. It is not duplicated in `SOURCE_IDENTITY_FILES`.

External packages are not copied into the source manifest. Their versions are recorded in `runtime_environment`, and the builder requires the configured Python and package versions. Python standard-library implementation bytes are not separately hashed; the Python version is recorded. Data, receipts, reports, tests, aggregation code, unrelated pipeline modules, caches, and generated outputs are excluded because they are not imported or called by the inspected P2-BENCH execution/publication chain.

This is an explicit allowlist based on the paths inspected, not a claim of complete coverage of every operating-system or interpreter dependency. A future code-path/import change must trigger review of this list.

## Identity and path handling

The source identity schema remains `stage4b_p2_execution_source_identity_v1` (version 1). No identity format change was required: the existing `execution_files` list now has one additional source entry.

For every included file, the builder:

1. Requires a canonical repository-relative POSIX path; absolute paths, traversal components, backslashes, drive/colon forms, duplicate or case-ambiguous names, and symlink components are rejected.
2. Requires the resolved path to remain within the repository and identify a regular file. Missing, unreadable, or non-file paths fail closed.
3. Hashes the exact file bytes with SHA-256.
4. Sorts entries by normalized path before serializing the identity.

The configuration has a separate raw-file SHA-256 and a canonical-document SHA-256. Both are included in the overall canonical source-bundle payload. The source identity also records Git HEAD, dirty/clean state and a digest of Git status scoped to the allowlisted files and configuration. This intentionally excludes unrelated worktree paths.

This identity proves consistency of the captured bytes and declared metadata only. It is not cryptographic approval. It does not authenticate the caller, prove a human approved the source, or by itself eliminate loaded-module and time-of-check/time-of-use risks.

## Synthetic verification

The new tests use temporary directories, synthetic source bytes, a fabricated config, and a fake Git command runner. They do not read project datasets or run the P2-BENCH workflow.

| Test | Result |
|---|---|
| `test_manifest_audit_module_is_in_the_identity_allowlist` | PASS |
| `test_included_dependency_change_changes_digest_and_restore_restores_it` | PASS |
| `test_unrelated_file_does_not_change_digest` | PASS |
| `test_missing_or_ambiguous_allowlist_paths_fail_closed` (5 cases) | PASS |
| `test_directory_cannot_be_used_as_allowlisted_file` | PASS |
| `test_symlink_component_is_rejected` | PASS |
| `test_recomputed_identity_with_unsafe_path_is_rejected` | PASS |
| `test_allowlist_order_does_not_change_canonical_identity` | PASS |
| `test_configuration_digest_is_separate_and_bound_to_bundle` | PASS |
| `test_inspected_execution_dependency_allowlist_is_explicit` | PASS |

The missing-path, traversal, noncanonical, drive-form, duplicate, and directory cases verify fail-closed path handling. An operating-system ACL denial was not separately induced; unreadable-file behavior is handled by the same caught read failure and raises `PilotExecutionError`.

### Exact test commands and results

First focused attempt omitted `PYTHONPATH=src` and failed during collection with `ModuleNotFoundError: No module named 'schememmatch'` (exit 1). No test body ran. Retried with the repository source path set:

```powershell
$env:PYTHONPATH='src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes\Scripts\python.exe' -m pytest -q tests/general_clustering/test_p2_execution_source_identity.py
```

Result: **11 passed, 0 failed** at that point in the edit sequence (exit 0).

After the final path-validation test was added, the identity suite was run independently again with the same constrained environment:

```powershell
$env:PYTHONPATH='src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes\Scripts\python.exe' -m pytest -q tests/general_clustering/test_p2_execution_source_identity.py
```

Final standalone result after adding the symlink-path case: **14 passed, 0 failed** in 0.78 seconds (exit 0).

The first combined runner regression exposed a defect in the initial implementation: normalized `(path, role)` tuples were passed to `git status` as pathspec arguments (**52 failed, 82 passed**, exit 1). The pathspec construction was corrected to pass only normalized path strings. After adding validation for unsafe serialized paths and its regression test, the final combined command was:

```powershell
$env:PYTHONPATH='src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes\Scripts\python.exe' -m pytest -q tests/general_clustering/test_p2_execution_source_identity.py tests/general_clustering/test_p2_bench_runner.py
```

Result: **137 passed, 0 failed** in 19.52 seconds (exit 0). The runner suite uses synthetic fixtures and mocked worker/process interfaces. It exercises parent/coordinator logic under those mocks; no actual benchmark worker process or project-data run was launched.

Compilation used Python's in-memory `compile()` on the two changed Python files, avoiding generated bytecode files:

```powershell
& '.venv_kprototypes\Scripts\python.exe' -c "from pathlib import Path; files=[Path('src/schememmatch/p2_bench.py'),Path('tests/general_clustering/test_p2_execution_source_identity.py')]; [compile(p.read_bytes(),str(p),'exec') for p in files]; print('compiled',len(files),'files')"
```

Result: **compiled 2 files**, exit 0.

## Before/after identity behavior

Using the same current source bytes, frozen configuration, runtime metadata, Git HEAD, and worktree state, an identity built with the pre-remediation allowlist (omitting the audit module) had source-bundle SHA-256:

`f9bcceb0403fab12c30584f90e30a1d2f77dcda9c2630cab2c425458c65e7afb`

With the corrected allowlist, it is:

`bd1041abb31636c5a4f1f8015a29ca82b0fee95c75ecf74da4302d4eeb22aaba`

These are comparison identities computed during this remediation, not previously recorded production identities. The corrected configuration raw SHA-256 is `5054ac26178497121a5af59ed5b1ac00a1ff04b16aaae0c9b1fa8770e56ae32b`; its canonical document SHA-256 is `41418e64171834f110393b4ddcb696592a6bd9f6f40094c7541c1f02cdcc4147`.

## Worktree preservation and checks

Initial state was branch `master`, HEAD `ff3c0fa455ef82cc821d4e6da31024228e65464b`. Five tracked files were already modified: `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`. The P2-BENCH source, manifest-audit module, runner scripts, and runner tests were already untracked before this task. The requested report path and new test path were absent initially.

Changed by this task:

- `src/schememmatch/p2_bench.py` — allowlist and canonical path validation.
- `tests/general_clustering/test_p2_execution_source_identity.py` — synthetic source-identity tests.
- `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_execution_source_identity_remediation_v1.md` — this report.

Final branch and HEAD are unchanged. All five pre-existing tracked modifications and pre-existing untracked paths remain present. No files were staged or committed.

`git diff --check`: **PASS**, exit 0. It emitted existing LF-to-CRLF working-copy warnings for the five pre-existing tracked files. Report trailing-whitespace check: **0 lines**.

## Limitations and execution boundary

The allowlist is complete only for the statically inspected P2-BENCH source and publication-gate dependency paths. Dynamically imported modules introduced later must be added through review. Hashes do not authenticate the source identity or the operator approval, and this change does not establish a trusted receipt authority.

No project data, sample-position artifact, receipt, gamma, estimator fit/prediction, benchmark worker, six-run coordinator execution, or experiment publication was accessed or performed. Frozen settings and dependencies were not changed. This work does not authorize execution.

## Configuration-path symlink validation follow-up

An independent review found that `build_execution_source_identity()` resolved the supplied configuration path before checking its components. The implementation now retains the supplied path, rejects `..` traversal, checks that its original absolute form is under the resolved repository root, checks each original path component with `is_symlink()`, and only then resolves the file. The resolved file must remain inside the repository and be a regular file. The source identity schema, canonical digest, allowlist, and separate configuration digest fields are unchanged.

New focused cases cover the configuration file itself as a symlink, a symlinked configuration parent directory, an in-repository symlink target, an out-of-repository symlink target, an ordinary canonical path, and a direct out-of-repository path. The Windows test account did not permit creation of filesystem symlinks; the four symlink tests used a synthetic `Path.is_symlink()` response after the real creation attempt failed. This verifies rejection occurs before path resolution/following, independent of target location.

Final requested synthetic commands, run sequentially with the existing Python 3.11.9 environment and constrained numerical thread pools:

```powershell
$env:PYTHONPATH='src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes\Scripts\python.exe' -m pytest -q tests/general_clustering/test_p2_execution_source_identity.py
```

Result: **20 passed, 0 failed, 0 skipped**, exit 0.

```powershell
$env:PYTHONPATH='src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes\Scripts\python.exe' -m pytest -q tests/general_clustering/test_p2_bench_runner.py
```

Result: **123 passed, 0 failed**, exit 0. An earlier invocation returned partial progress at its initial 30-second wait with no final pytest summary captured; this command was run again and completed with the result above.

Python in-memory compilation of `src/schememmatch/p2_bench.py` and `tests/general_clustering/test_p2_execution_source_identity.py` passed (2 files, exit 0). `git diff --check` passed (exit 0); the separate trailing-whitespace scan found zero lines in the report and test file. No tracked pre-existing work was changed, no existing untracked files were removed or overwritten, and nothing was staged or committed.
