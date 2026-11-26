# P2 Consolidated Execution-Readiness Review v1

**Review type:** Read-only source, configuration, report, and synthetic-test audit
**Review date:** 2026-11-22
**Overall verdict: NOT READY**

## 1. Executive verdict

The implementation is substantially aligned across the approved P2-REP contract, frozen sampling configuration, gamma formula, six-run estimator matrix, worker checks, process telemetry, parent staging, and the separate six-run manifest auditor. The synthetic regression set run for this review passed. This does not establish compatibility with protected project rows or real-data clustering quality.

Two blockers remain. First, the external expected sample-receipt digest is mandatory in code but no trusted approval-controlled provider or authenticated distribution channel is implemented. The receipt’s `approval_status` and `approval_reference` are self-reported. Second, the live parent publication gate accepts healthy preflight-only system-memory evidence, while the six-run manifest auditor requires both preflight and periodic observations. A worker that exits before the first polling interval can reach the parent success state with only a preflight sample. The published manifest can then fail the later six-run audit.

The source identity improves reproducibility, but is an unkeyed integrity record and not proof of the exact code bytes already loaded or executed. The six-run utility is intentionally a manifest-structure auditor: it validates hash syntax and cross-run claims, but does not open artifacts and recompute their hashes. These limits should remain explicit.

**Disposition:** `NOT READY` for a separate execution-authorization review. This is not pilot authorization. The protocol approvals do not authorize execution.

## 2. Review scope and safety boundaries

Inspected current source, tests, configuration, and prior audit/remediation reports. No protected row-level data was needed. The candidate test files were inspected for isolation: project input loaders are mocked in worker/parent tests; K-Prototypes fits in the component suite use fabricated data; process tests use mocked processes or a synthetic child process, never the benchmark worker. The six-run audit fixtures are synthetic manifests in temporary locations.

No source, test, configuration, or prior report was edited. The only created file is this requested audit report. One sequential synthetic/unit regression invocation was run; details are in §7.

## 3. Repository and worktree state

- Branch: `master`
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- No staged paths were present.
- Pre-existing tracked modifications: `src/schememmatch/process_telemetry.py` and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Numerous pre-existing untracked files were present, including the pilot config, runner/worker/source modules, synthetic tests, prior reports, and P2-DV report artifacts. They were preserved and not treated as committed merely because they exist in the worktree.
- No reset, clean, revert, staging, or commit operation was performed.

The current review therefore applies to the inspected worktree files, not to HEAD alone. Most P2 pilot implementation/configuration/test files are untracked; the checkpoint does not contain the complete implementation under review.

Reviewed-path classification: `src/schememmatch/process_telemetry.py` and `tests/general_clustering/test_p2_bench_process_telemetry.py` are tracked and modified; `src/schememmatch/p2_bench.py`, `src/schememmatch/p2_manifest_audit.py`, both P2 runner/worker scripts, `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json`, and the K-Prototypes, runner, provenance, six-run-audit, and system-memory test files are untracked. `src/schememmatch/mixed_representation.py` and `src/schememmatch/__init__.py` are tracked and clean. The reviewed P2 reports are untracked, including the five prior reports, and this requested consolidated report is newly created and untracked.

## 4. Files and functions inspected

Core implementation and contracts:

- `src/schememmatch/p2_bench.py`: `validate_mixed_input`, `prepare_estimator_input`, `sample_discovery_positions`, `build_sample_anchor_receipt`, `publish_sample_anchor_receipt`, `validate_sample_anchor_receipt`, `load_sample_anchor_receipt`, `publish_anchored_sample_positions`, `load_or_create_pilot_sample_positions`, `calculate_gamma_reference`, `decompose_cost`, `interpret_convergence`, `fit_kprototypes_component`, `process_run_state`, `invoke_supervised_worker`, `build_execution_source_identity`, `validate_source_identity`, `verify_execution_source_identity`, `validate_worker_result_contract`, `_validate_worker_artifacts`, `execute_selected_run`, `_load_discovery_inputs`, `execute_worker`, and CLI authorization handling.
- `src/schememmatch/process_telemetry.py`: `WindowsSystemMemoryReader`, `evaluate_system_memory_reading`, `supervise_process`, `take_system_sample`, `take_sample`, `observe_normal_exit`, bounded cleanup, final measurement, and `ProcessTelemetry` serialization.
- `src/schememmatch/mixed_representation.py`: schema constants, `schema_definition`, category mapping validation, `validate_mixed_frame`, and transformation metadata validation.
- `src/schememmatch/p2_manifest_audit.py`: `_validate_process`, `audit_six_run_manifests`, artifact inventory checks, expected-digest handling, and CLI.
- `scripts/experiments/general_clustering/run_stage4b_p2_bench.py` and `scripts/experiments/general_clustering/stage4b_p2_bench_worker.py`.
- `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json`.

Test suites inspected and run are listed in §7. Prior reports inspected include the P2 execution readiness audit v1, provenance remediation v1, independent provenance/publication audit v2, six-run manifest consistency v1, and targeted manifest audit remediation v1.

## 5. Findings and evidence

### F-01 — Parent publication does not require periodic system-memory evidence

**Severity: High | State: Unresolved**
**Area:** Process/memory supervision; artifact publication.

`process_run_state()` in `src/schememmatch/p2_bench.py` validates every provided system sample and confirms `preflight_seen`, but its final sample-stage requirement is only `system_evidence_valid and preflight_seen` (around lines 1075–1155). It does not require a sample whose stage is `periodic`.

By contrast, `_validate_process()` in `src/schememmatch/p2_manifest_audit.py` collects sample stages and explicitly requires `{"preflight", "periodic"}` (around lines 130–161). The runner test helper `_healthy_system_memory_evidence()` in `tests/general_clustering/test_p2_bench_runner.py` constructs only one `preflight` sample; `test_parent_publishes_only_contract_valid_synthetic_worker_result` expects publication to succeed with that evidence. Thus the parent and later audit contracts disagree, and current tests encode the weaker parent rule.

The supervisor checks worker exit before sleeping and taking the next periodic sample (`supervise_process()`, around lines 938–967). A fast successful child can therefore finish with preflight-only evidence. `process_run_state()` can classify that as `worker_succeeded_fit_result_required`; the six-run auditor will subsequently reject its manifest. Artifact staging/publication does not repair this evidence gap.

**Impact:** A successful publication may be unauditable by the project's own cross-run manifest utility.
**Remediation:** Require at least one complete, fresh `periodic` sample in `process_run_state()` and align the healthy synthetic fixtures and publication tests. Re-run the supervisor, parent, and manifest suites. This is code remediation and requires a separate implementation authorization; it is not permission to execute the pilot.

### F-02 — Receipt digest has no implemented trusted approval channel

**Severity: High | State: Partially resolved; operational trust blocker remains**
**Area:** Sample provenance; external approval/authorization.

The loader is materially stronger than the original embedded-only digest: `load_sample_anchor_receipt()` requires an externally supplied expected SHA-256, hashes the raw receipt bytes before JSON parsing, and validates receipt metadata. `load_or_create_pilot_sample_positions()` requires the receipt and compares the ordered vector digest and sample metadata to it. Parent and worker paths pass the same expected digest and repeat verification around worker execution. The six-run auditor also compares every manifest’s receipt digest and ordered-sample digest against shared values and caller-supplied expected values.

However, `execute_selected_run()` and the worker CLI receive the digest as a normal argument. `p2_manifest_audit.main()` likewise takes caller-supplied expected digests. `build_sample_anchor_receipt()` writes `approval_status: "approved"` and a nonempty `approval_reference`, but neither authenticates the approver. The receipt publisher documents that it provides no authentication or immutable storage. No signature, approval service, protected digest store, or identity/policy check was found. If an authorized operator supplies an independently fixed trusted receipt hash, receipt/vector tampering is detected; if the caller can choose both the receipt and expected hash, the code alone cannot establish approval.

**Impact:** Cryptographic comparison is implemented, but approval authenticity is not.
**Remediation:** Before execution authorization, designate and verify an approval-controlled out-of-band source for the receipt digest and its authorized operator/process. Do not treat receipt JSON fields as that source. This requires a project governance decision, not just a code test.

### F-03 — Source identity is useful integrity evidence, not an authenticated execution snapshot

**Severity: Medium | State: Partially resolved**
**Area:** Execution-source identity.

`SOURCE_IDENTITY_FILES` in `p2_bench.py` explicitly covers the package initializer, `p2_bench.py`, `process_telemetry.py`, `mixed_representation.py`, and parent/worker entry scripts; the selected config is added dynamically. The record includes HEAD, scoped Git status, source/config file hashes, canonical config digest, and validated runtime versions. Parent and worker compare expected and observed identities before/after relevant execution stages. The direct in-project imports observed in these entry paths are covered by this list.

The identity digest is unkeyed and only proves equality to the expected record supplied/created in that execution flow. It does not authenticate who approved the source. The source files are read from disk after Python has imported some modules; the check cannot prove that the bytes already loaded into process memory match the disk bytes. Re-resolve/read checks reduce persistent change risk but do not create an immutable snapshot; a mutation-and-restoration race or symlink replacement between resolution and reading is not excluded. Dynamic dependencies outside the explicit list are represented by package version metadata, not source bytes. The current broad structure covers apparent direct runtime modules, but does not support an unlimited “all executable dependencies” claim.

**Impact:** Better reproducibility and change detection, but no cryptographic authenticity or immutable-code guarantee.
**Remediation:** Review and checkpoint the exact execution-relevant source/config set before any authorized run, and execute from that reviewed snapshot. If stronger hostile-tampering resistance is required, separately design authenticated source identity and race-resistant snapshot semantics.

### F-04 — Six-run audit verifies structural hash claims, not artifact bytes

**Severity: Medium | State: Scope limitation, accurately disclosed**
**Area:** Manifest consistency; artifact integrity.

`audit_six_run_manifests()` is deliberately manifest-only: its docstring states it never opens non-manifest artifacts. It requires exactly six expected run IDs, verifies the frozen Cartesian configuration digest, receipt/source/input/mapping shared claims, nested source identity, run/receipt linkage, process evidence, and required artifact inventory names. For each inventory hash, `_sha()` checks lowercase SHA-256 syntax; it verifies `model.joblib`’s declared digest equals the manifest’s `model_sha256`, but does not recompute hashes from artifact files. It has no filesystem artifact root parameter and no persistent ledger.

The parent’s `execute_selected_run()` separately hashes artifacts while constructing a manifest and validates model, prototypes, assignments, and worker result before rename. That is useful publication-time validation, but the six-run auditor cannot independently confirm those bytes after publication. A self-reported hash is not proof of artifact contents.

**Impact:** The utility establishes cross-manifest structural consistency only. It cannot detect a file changed after manifest creation or a manifest and artifact changed together.
**Remediation:** Keep the current utility’s scope label explicit. If independent byte-level audit is required, add a separate read-only artifact auditor that accepts approved run directories and recomputes each listed hash. Do not imply the manifest-only utility does this.

### F-05 — Full configuration digest binds the matrix, not independently observed estimator execution

**Severity: Medium | State: Partially resolved**
**Area:** Manifest consistency; configuration provenance.

The run ID identifies a configuration in the frozen six-entry config. Each manifest records the same canonical digest of the full config, while the auditor maps each expected run ID back to that matrix. This is a valid structural binding to the approved matrix. The manifest-only auditor does not read `worker_result.json`; it therefore does not independently verify actual per-run estimator parameters or prove which parameters the estimator received. The parent worker-result validator does check the selected configuration before publication, and the worker records its parameters, but the later cross-run audit relies on the manifest’s fit status/config digest rather than reopening that result artifact.

**Impact:** A structurally valid manifest is not standalone proof of estimator arguments.
**Remediation:** For stronger independent auditability, add a selected-run configuration digest/parameter block to each run manifest and have the audit compare it to the run ID’s expected config. Preserve the existing full-matrix digest as a separate field.

### F-06 — Source/configuration checkpoint is absent from the reviewed Git commit

**Severity: High | State: Unresolved worktree/provenance readiness issue**
**Area:** Execution-source identity; auditability.

HEAD is `ff3c0fa...`, while the runner, worker, P2 config, `p2_bench.py`, manifest auditor, and most relevant tests/reports are untracked. Source identity records dirty/untracked execution files, but a reviewer cannot use HEAD alone to retrieve the exact code/config state. The current implementation itself acknowledges this by recording file hashes and scoped status.

**Impact:** The execution candidate is not represented by a reviewed, immutable Git checkpoint.
**Remediation:** Independently review and checkpoint only the approved source/config/test/report paths through the normal project process before requesting pilot authorization. This audit did not stage or commit them.

### F-07 — Cao initialization and convergence remain conservatively reported

**Severity: Low | State: Verified limitation**
**Area:** Algorithm/component correctness.

`fit_kprototypes_component()` validates configured `init="Cao"`, `k=4`, `n_init=1`, `n_jobs=1`, `max_iter=50`, approved estimator seeds, and the run ID. It passes the resolved gamma once, verifies estimator gamma, reconciles numeric squared-distance plus gamma-weighted categorical mismatch cost, and checks the final epoch cost against `cost_`. It validates labels, cluster counts, row positions, prototypes and category vocabulary. Convergence metadata intentionally sets `converged` to `null`; reaching `max_iter` is not described as convergence. The code documents the kmodes 0.12.2 fallback/initialization observability limitation.

Prototype validation reads the installed package’s private `_enc_cluster_centroids` field, while the package version is pinned to 0.12.2. This is a compatibility risk on dependency changes, not an unnoticed assumption. Synthetic tests include actual installed-estimator fitting only on fabricated data and fake-estimator assertions. No quality conclusion for project data follows.

### F-08 — Resource telemetry is sampled evidence, not an enforceable OS reservation

**Severity: Medium | State: Controls implemented; workload risk unverified**
**Area:** Process and memory supervision.

The runner supplies separate worker working-set and system-memory readers. `supervise_process()` performs a preflight before process creation, polls system and worker memory during execution, uses monotonic age for in-run freshness, preserves UTC timestamps, fails closed on invalid/missing/stale readings, and uses bounded cleanup with explicit unresolved child state. Policy constants align with available RAM minimum 20%, commit warning 85%, hard stop 90%, and five-second maximum age. The config retains the 6 GiB working-set upper cap, 60% physical-RAM cap modifier, and 1,800-second timeout. The effective worker cap is resolved under the configured policy; 6 GiB is an upper bound.

These are sampled Windows observations and termination thresholds, not a Windows job-object memory reservation. System memory can change between polls, and no measured 20,000-row workload profile was established in this review. A passing preflight cannot guarantee completion or per-process cap compliance between observations.

## 6. Cross-component traceability and classification

| Area | Verdict | Evidence and disposition |
|---|---|---|
| Algorithm/component correctness | **PASS (synthetic scope)** | `fit_kprototypes_component()`, its validations, conservative convergence metadata, and synthetic component suite. Actual project-data behavior and cluster quality are **NOT VERIFIED**. |
| Data and feature-contract enforcement | **PASS (code contract); NOT VERIFIED (live data)** | `mixed_representation.py` specifies 11 ordered features, six finite float64 numerics, five exact nominal strings, categorical indices `[6,7,8,9,10]`, and excludes keys/admin codes/`mlt`; worker validation and estimator preparation enforce exact order. Actual row-level compliance is not inspected. |
| Sampling protocol | **PASS (implementation/config)** | Config freezes N=20,000, seed 20261120, default_rng/PCG64, no replacement and preserved order; loader verifies the externally anchored ordered digest. Actual vector intentionally not accessed. |
| Sample provenance | **BLOCKED** | Receipt/vector validation exists; trusted external receipt hash provider and authenticated approval channel do not. See F-02. |
| Execution-source identity | **CONDITIONAL** | Explicit source allowlist and parent/worker comparisons exist, but no authenticated immutable source snapshot; current files are largely untracked. See F-03/F-06. |
| Gamma methodology | **PASS (code contract); NOT VERIFIED (actual value)** | Six Discovery numeric features, `ddof=0`, formula `0.5 * mean(std)`, multiplier applied once, estimator gamma checked. Actual project gamma was not calculated. |
| Six-run design | **PASS (config/static)** | Six unique combinations of seeds `{20261109, 20261110}` and multipliers `{0.5,1.0,2.0}`, with `k=4`, Cao, `n_init=1`, `n_jobs=1`, `max_iter=50`. No parameter changes made. |
| Process/memory supervision | **CONDITIONAL / BLOCKED BY F-01** | Preflight and periodic sampling/threshold logic exist; cleanup is bounded and unresolved state explicit. Parent success gate does not require periodic sample. Resource profile is unverified. |
| Manifest consistency | **PASS (structural contract); LIMITED** | Exactly six expected manifests, config/run mapping, shared provenance and preflight+periodic sample checks. No persistent ledger and no artifact-byte recomputation. |
| Artifact integrity/publication | **CONDITIONAL** | Parent validates and hashes staged worker artifacts before final rename; later manifest-only audit does not verify actual file bytes. Publication gate has F-01 mismatch. |
| External approval/authorization | **BLOCKED** | No receipt digest trust provider. Pilot execution remains unauthorized regardless of config approval. |
| Clustering quality | **NOT VERIFIED** | Synthetic tests cannot establish real-data cluster quality or stability. No real estimator was run. |

## 7. Test evidence

### Tests executed during this review

The six candidate files were inspected for safe isolation. The runner’s data-loading and worker tests use monkeypatched loaders, temporary fabricated data, fake supervision, and a fake estimator; the K-Prototypes component test fits only a generated synthetic dataset. Process supervision tests use mocks or a synthetic child program, not the benchmark worker. The manifest/provenance tests use fabricated objects and temporary directories.

Command (single pytest process, sequential; numerical thread pools constrained; bytecode/cache disabled; basetemp outside the repository):

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; .\.venv_kprototypes\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp "$env:TEMP\p2_consolidated_audit_20261122" tests/general_clustering/test_kprototypes_synthetic_component.py tests/general_clustering/test_p2_provenance.py tests/general_clustering/test_p2_six_run_manifest_audit.py tests/general_clustering/test_p2_bench_runner.py tests/general_clustering/test_p2_bench_process_telemetry.py tests/general_clustering/test_system_memory_telemetry.py
```

**Result:** exit code 0; **257 passed, 0 failed, 0 skipped** in 10.55 seconds.

This result is evidence for the tests as written. In particular, the parent publication success fixture’s preflight-only sample demonstrates the weaker parent gate; the manifest-auditor tests separately demonstrate the stricter preflight-plus-periodic contract. The passing aggregate does not resolve that discrepancy.

Historical test counts in earlier reports were not substituted for this run. No actual project input path was loaded by these tests.

## 8. Previous findings disposition

| Previous finding | Current disposition |
|---|---|
| Execution readiness v1 S-1: sample digest embedded only | **Partially resolved.** Independent expected hash is mandatory and checked before parsing, but trusted approval-controlled delivery is not implemented (F-02). |
| Execution readiness v1 P-1: source/config identity absent | **Partially resolved.** Source identity records scoped file/config hashes, HEAD, state, and runtime versions. Authenticity/snapshot limits and untracked checkpoint remain (F-03/F-06). |
| Independent provenance audit v2: expected hashes unauthenticated | **Unresolved as an operational trust boundary**, accurately disclosed by the audit utility. |
| Six-run audit v1: no cross-run consistency auditor | **Resolved structurally.** Current utility validates six IDs/config, cross-run shared provenance, and process evidence. It does not create a persistent ledger or inspect artifact bytes. |
| Manifest targeted remediation: periodic memory evidence | **Resolved in the manifest auditor and tests, not in the parent publication gate.** This exposes F-01. |

## 9. Consolidated finding register

| ID | Severity | Area | State | Required action |
|---|---|---|---|---|
| F-01 | High | Supervision/publication | Unresolved | Require periodic evidence in `process_run_state()`; update synthetic success fixture and test fast-exit behavior. |
| F-02 | High | Sample provenance/approval | Partially resolved | Establish an approval-controlled external receipt-digest source and verify its operational use. |
| F-03 | Medium | Source identity | Partially resolved | Use reviewed immutable source snapshot; define whether stronger authentication/snapshot guarantees are required. |
| F-04 | Medium | Artifact audit | Scope limitation | Keep structural-only claims; create separate byte-level audit if independent artifact integrity is required. |
| F-05 | Medium | Config/manifest binding | Partially resolved | Add selected-run config digest/parameters to manifest for independent auditability. |
| F-06 | High | Checkpoint/provenance | Unresolved | Review and checkpoint the exact execution source/config before requesting execution authorization. |
| F-07 | Low | Estimator observability | Verified limitation | Preserve conservative convergence/init claims; re-audit private API use on dependency changes. |
| F-08 | Medium | Resource safety | Limitation | Treat telemetry as sampled monitoring; obtain approved workload-specific resource evidence only under separate authorization. |

## 10. Recommended remediation order

1. Resolve F-01 and add a fast-success worker test that proves publication requires both preflight and periodic observations. Confirm agreement with `_validate_process()`.
2. Define the trusted approval-controlled distribution/verification process for the expected sample receipt SHA-256 (F-02). Keep the sample vector and receipt untouched until separately authorized.
3. Review the current untracked source/configuration and create a separately approved checkpoint (F-06); execute only from that reviewed state. Decide whether the residual snapshot/authentication limits in F-03 are acceptable.
4. Add selected-run configuration binding to manifests if independent six-run review must prove estimator parameter claims (F-05).
5. If post-run byte integrity must be independently established, implement a read-only artifact hash verifier separate from the manifest-only audit (F-04).
6. Keep resource telemetry and real-data readiness unverified until a separately authorized preflight/execution process produces admissible evidence (F-08). Do not infer workload success from available RAM or synthetic tests.

## 11. Authorization status and closing statement

Sampling-method approval and a frozen configuration are not pilot-execution authorization. P2-PILOT remains unauthorized. Any future execution requires separate explicit user authorization after the high-priority provenance and publication-gate blockers are resolved and independently reviewed.

This review did not access protected project rows, generate or read the real sample receipt/vector, calculate actual gamma, fit or execute K-Prototypes on project data, launch a real P2 worker, publish benchmark results, or stage/commit source changes. No implementation, test, configuration, or prior report was modified. The requested audit report is the only file created by this review.
