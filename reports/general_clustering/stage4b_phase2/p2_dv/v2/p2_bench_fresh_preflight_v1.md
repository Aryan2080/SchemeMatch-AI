# P2-BENCH Fresh Preflight v1

**Preflight timestamp:** 2026-11-22 12:46:20 UTC
**Machine:** `Aryan`
**Verdict:** **PREFLIGHT BLOCKED**

This was a read-only preflight. No execution-mode runner, coordinator, worker, or estimator was started. System resources, configuration, source identity, and the authorized Discovery representation were inspected; two readiness gaps remain: the execution source identity omits the six-run manifest-audit module, and the configured output parent does not yet exist.

## 1. Environment and dependencies

The shell reported `VIRTUAL_ENV=D:\Unsupervised\.venv`; its default `python` resolves to `D:\Unsupervised\.venv\Scripts\python.exe`, which failed with exit code 103 because its base Python path is unavailable (`No Python at 'C:\Users\Balaji\AppData\Local\Programs\Python\Python311\python.exe'`).

The intended environment, invoked explicitly as `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe`, is usable and satisfies the frozen runtime contract. It was the interpreter used for this preflight.

| Component | Required | Observed | Result |
|---|---:|---:|---|
| Python | 3.11.9 | 3.11.9 | PASS |
| kmodes | 0.12.2 | 0.12.2 | PASS |
| NumPy | 1.26.4 | 1.26.4 | PASS |
| pandas | 2.2.3 | 2.2.3 | PASS |
| PyArrow | 17.0.0 | 17.0.0 | PASS |
| SciPy | 1.15.3 | 1.15.3 | PASS |
| scikit-learn | 1.6.1 | 1.6.1 | PASS |
| joblib | 1.6.0 | 1.6.0 | PASS |

**Environment result:** the approved environment is available by explicit interpreter path, but it is not the active `VIRTUAL_ENV`. A future separately authorized invocation must use `.venv_kprototypes\Scripts\python.exe`; invoking bare `python` in the current shell fails.

## 2. Physical memory, system commit, and telemetry

The existing `WindowsSystemMemoryReader` was called directly twice during the preflight, with no process or worker launch. The final reading below was captured at 2026-11-22 12:46:20 UTC. Its returned UTC timestamp and monotonic observation instant were checked using the existing evaluator with a 20% physical-availability floor, a 90% commit hard-stop ceiling, and a 5-second freshness interval.

| Measurement | Observed | Policy | Result |
|---|---:|---:|---|
| Total physical RAM | 16,803,053,568 bytes | — | Complete |
| Available physical RAM | 4,561,731,584 bytes (27.1482%) | At least 20% | PASS |
| System commit used | 14,956,003,328 bytes | — | Complete |
| System commit limit | 17,559,322,624 bytes | — | Complete |
| System commit utilization | 85.1741% | 85% warning; 90% hard stop | WARNING; below hard stop |
| Observation age | 0.0 seconds by monotonic clock | At most 5 seconds | PASS |
| Reader status | `complete`; no error | Complete, valid, fresh | PASS |
| Worker working-set cap | 6,442,450,944 bytes (6 GiB) | Preserve independently | Configuration PASS |
| Worker timeout | 1,800 seconds | Preserve independently | Configuration PASS |

The system evaluator reported `within_thresholds`. Commit warning is permitted to continue under the configured policy; it is not a hard stop. This is a point-in-time reading, not an OS-level memory reservation. Resources can change before a future execution, which must perform its own fresh preflight.

## 3. Frozen configuration verification

`load_pilot_config()` and `validate_sampling_frozen()` accepted `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json`. The source constants and parsed config agree on the required sampling protocol:

- Population: 463,255 Discovery rows.
- Sample size: 20,000.
- Method: `numpy_default_rng_choice_without_replacement_v1`.
- Seed: 20261120; generator: PCG64.
- Sampling without replacement; preserve NumPy returned order.
- The same ordered sample identity is intended across the six configurations. No positions were generated or inspected in this preflight.
- Features: six ordered numerical features followed by five nominal categorical features; categorical indices `[6, 7, 8, 9, 10]`.

The parsed run list contains exactly the expected Cartesian product:

| Estimator seed | Gamma multipliers |
|---:|---|
| 20261109 | 0.5, 1.0, 2.0 |
| 20261110 | 0.5, 1.0, 2.0 |

Every run specifies `k=4`, `init=Cao`, `n_init=1`, `n_jobs=1`, and `max_iter=50`. No configuration or sampling parameter was changed.

## 4. Worker confirmation and publication safeguards

Static inspection of the current code found:

- `request_worker_operator_confirmation()` checks for a TTY, displays the experiment/run configuration and identity digests, and rejects missing, cancelled, or mismatched input. `execute_worker()` reads from its original process stdin; it has no caller-supplied stream parameter. The P2 parent opts into inherited stdin because the generic supervisor otherwise defaults to `DEVNULL`.
- Worker confirmation is bound to the experiment ID, run ID, frozen and selected-run configuration digests, receipt digest, and ordered sample digest. A supplied JSON file or its unkeyed self-digest cannot substitute for the worker prompt. The record is explicitly `unauthenticated_local_attestation`; this is not cryptographic identity authentication.
- Parent-side local confirmation remains in place. SHA-256 confirms byte consistency only; it does not prove who approved a receipt. This preflight did not read a receipt or establish a trusted signer/key channel.
- The CLI rejects independent frozen `--run-id` execution. `execute_selected_run()` can stage a run but does not publish it individually. The six-run coordinator validates all six staged run manifests through the existing manifest audit before promoting the experiment directory; it checks that the final destination is absent and records failures in staging.

### Source identity gap — BLOCKER

The source identity builder produced an internally consistent identity for the explicit allowlist and current config:

- Git HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- Execution worktree state: `dirty`.
- Config SHA-256: `5054ac26178497121a5af59ed5b1ac00a1ff04b16aaae0c9b1fa8770e56ae32b`.
- Source-bundle SHA-256: `efd96b3acf0c852d1c524d788fec08b1439fcdd5122edd1dac44f76f9fea6d15`.

The allowlist hashes `__init__.py`, `p2_bench.py`, `process_telemetry.py`, `mixed_representation.py`, the parent runner, the worker, and the config. However, `execute_six_run_experiment()` dynamically imports `src/schememmatch/p2_manifest_audit.py` to validate all six manifests before publication, and that module is **not** in `SOURCE_IDENTITY_FILES`. Therefore the generated identity does not cover an execution-relevant publication-gate dependency. The identity is dirty-worktree integrity evidence, not an authenticated or complete source identity. This gap must be resolved and re-reviewed before execution readiness can pass.

## 5. Discovery artifact verification

The exact configured Discovery mixed representation was loaded through the existing `_load_discovery_inputs()` validation path. That path verifies the manifest declaration and actual SHA-256, checks the declared Discovery population, reads only the configured Discovery mixed representation, and invokes the existing schema/value validator. It does not calculate gamma, sample positions, or call an estimator. No Validation or Holdout artifact was opened.

| Artifact | Actual size | Declared SHA-256 | Actual SHA-256 | Result |
|---|---:|---|---|---|
| `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet` | 6,191,992 bytes | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | PASS |
| `reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_category_mapping_v2.json` | 1,723 bytes | `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668` | `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668` | PASS |

Manifest ID is `stage4b_p2_dv_representation_v2`, status `validated`, output version `v2`. The mixed representation has 463,255 rows and exactly 11 columns in the configured order. The six numerical columns are `float64`; the five categorical columns are pandas `object` containing values accepted by the existing nominal-category validator. The Discovery mapping declares `fit_split=DISCOVERY`, has five feature vocabularies, with category counts 6, 15, 2, 2, and 2 respectively. `_load_discovery_inputs()` completed successfully.

These checks establish current byte integrity and the configured representation contract. They do not authenticate manifest approval or establish historical production lineage. Historical M2-B strict numeric-token validation lineage remains **NOT VERIFIED**. Independent Stage 1A Discovery membership provenance remains **PARTIAL/NOT VERIFIED**, as documented in prior investigations.

## 6. Output destination

- Configured output root: `D:\Unsupervised\data\processed\general_clustering\stage4b_phase2\p2_pilot_v1\runs` — absent.
- Intended experiment destination: `D:\Unsupervised\data\processed\general_clustering\stage4b_phase2\p2_pilot_v1\runs\stage4b_p2_pilot_core6_v1_six_run` — absent; no collision found.
- Immediate output parent `...\stage4b_phase2\p2_pilot_v1` — absent. No directory or output was created to test it.
- Nearest existing ancestor `D:\Unsupervised\data\processed\general_clustering\stage4b_phase2` — exists; `os.access(..., W_OK)` returned true. This does not directly test write access to the absent immediate parent. The coordinator creates output directories at execution time, but that behavior was not invoked.

**Output result:** no existing destination would be overwritten, but immediate-parent availability/writability is not directly verified.

## 7. Repository state and preservation

- Branch: `master`.
- HEAD before and after inspection: `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- No staged paths were reported; no commit was made.
- Existing tracked modifications at start: `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Existing untracked paths at start were preserved:

```text
.agents/
backend/
configs/general_clustering/stage4b_phase2/p2_pilot_v1.json
reports/environment/git_checkpoint_review_v1.md
reports/final_ieee_report/
reports/general_clustering/stage4b_phase2/p2_bench/kprototypes_independent_audit_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/kprototypes_synthetic_implementation_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/kprototypes_targeted_remediation_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_bench_independent_audit_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_bench_provenance_receipt_v1.json
reports/general_clustering/stage4b_phase2/p2_bench/p2_consolidated_execution_readiness_review_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_dataset_to_feature_pipeline_audit_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_execution_readiness_audit_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_manifest_audit_targeted_remediation_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_parent_periodic_telemetry_remediation_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_pilot_pre_execution_readiness_audit_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_pilot_runner_design_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_pilot_sampling_methodology_decision_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_provenance_remediation_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_runner_system_memory_publication_integration_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_six_run_manifest_consistency_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_strict_numeric_token_validation_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_system_memory_parent_integration_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_system_memory_supervisor_in_run_diagnostics_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_system_memory_supervisor_in_run_verification_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/p2_system_memory_supervisor_integration_design_v1.md
reports/general_clustering/stage4b_phase2/p2_bench/resource_monitor.json
reports/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_config.json
reports/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_manifest.json
reports/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_report.md
reports/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_result.json
reports/general_clustering/stage4b_phase2/p2_dv/discovery_categorical_distributions_v1.csv
reports/general_clustering/stage4b_phase2/p2_dv/discovery_category_mapping_v1.json
reports/general_clustering/stage4b_phase2/p2_dv/p2_dv_final_audit_v1.md
reports/general_clustering/stage4b_phase2/p2_dv/p2_dv_parser_remediation_v1.md
reports/general_clustering/stage4b_phase2/p2_dv/p2_dv_representation_construction_blocker_v1.md
reports/general_clustering/stage4b_phase2/p2_dv/p2_dv_representation_manifest_v1.json
reports/general_clustering/stage4b_phase2/p2_dv/p2_dv_validation_report_v1.md
reports/general_clustering/stage4b_phase2/p2_dv/validation_categorical_distributions_v1.csv
reports/general_clustering/stage4b_phase2/p2_dv/v2/
reports/general_clustering/stage4b_phase2/p2_dv_access_boundary_amendment_v1.md
reports/general_clustering/stage4b_phase2/p2_dv_extract_acceptance_checklist_v1.md
reports/general_clustering/stage4b_phase2/p2_dv_safe_source_inventory_v1.md
reports/general_clustering/stage4b_phase2/p2_dv_split_only_extract_handover_spec_v1.md
reports/general_clustering/stage4b_phase2/p2_independent_provenance_publication_audit_v2.md
reports/general_clustering/stage4b_phase2/stage4b_phase2_approval_checklist_v1.md
reports/general_clustering/stage4b_phase2/stage4b_phase2_code_review_v1.md
reports/general_clustering/stage4b_phase2/stage4b_phase2_experiment_matrix_v1.csv
reports/general_clustering/stage4b_phase2/stage4b_phase2_methodology_v1.md
reports/general_clustering/stage4b_phase2/stage4b_phase2_resource_plan_v1.md
scripts/experiments/general_clustering/run_stage4b_p2_bench.py
scripts/experiments/general_clustering/stage4b_p2_bench_worker.py
src/schememmatch/p2_bench.py
src/schememmatch/p2_manifest_audit.py
tests/general_clustering/test_kprototypes_synthetic_component.py
tests/general_clustering/test_p2_bench_runner.py
tests/general_clustering/test_p2_provenance.py
tests/general_clustering/test_p2_six_run_manifest_audit.py
tests/general_clustering/test_system_memory_telemetry.py
tests/test_strict_numeric_tokens.py
```

Only this requested report was created by this task. Existing modifications and untracked work were not edited, staged, or committed.

## 8. Checks not performed

- No `--execute`, coordinator execution, `execute_selected_run()`, worker, benchmark, or estimator was invoked; execution is prohibited by this task.
- No sample-position vector or artifact was generated, read, or reused. No sample receipt was read or authenticated.
- No gamma was calculated. No K-Prototypes fit, prediction, or optimization was run.
- No Validation or Holdout data/artifact was opened. The required P2-DV manifest contains declarations for multiple splits, but only Discovery declarations and the configured Discovery artifacts were used for checks.
- No output directory was created and no write test file was made; the immediate configured parent is absent.
- No tests were run; this is a preflight, and existing synthetic test results are not production-data validation.

## 9. Verdict and authorization

**PREFLIGHT BLOCKED.** The runtime contract, frozen six-run configuration, current Discovery artifact checks, and point-in-time resource thresholds pass (with a commit warning). Before a future execution preflight can pass, the execution source identity must include and verify the manifest-audit module used by the coordinator. The intended Python environment must be invoked explicitly, and the absent output-parent path must be rechecked when it is available. Receipt SHA-256 and local operator attestations remain integrity/local-attestation evidence, not authenticated approval.

A preflight result does not authorize experiment execution. This task did not execute P2-BENCH or P2-PILOT. Any future experiment execution requires a separate explicit authorization and a passing fresh preflight. Historical strict-validation lineage and independent Discovery membership provenance remain unresolved as stated above.
