# P2 Execution Readiness Audit v1

**Audit type:** Read-only implementation, configuration, contract, and provenance review
**Audit date:** 2026-11-21 (Asia/Calcutta)
**Execution boundary:** No benchmark or worker execution; no protected row-level data access.

## 1. Executive verdict

**Overall verdict: NOT READY.** The inspected source and frozen configuration are substantially aligned on the representation, sampling, gamma, estimator parameters, supervision thresholds, and fail-closed publication flow. Existing reports record broad synthetic test coverage. However, this audit does not certify the live project inputs, sample artifact, present machine readiness, or real-data behavior. In addition, the runner/configuration/worker implementation is untracked and absent from the current Git checkpoint, while the shared sample-position file's content digest is only stored inside that same file. These are material provenance and checkpoint-readiness gaps.

The result is separated by evidence type:

- **Software correctness:** Code-level contracts and synthetic test sources are internally consistent in the reviewed paths; tests were not run in this read-only audit.
- **Data-contract compatibility:** Static P2-REP and manifest metadata align. Current Parquet rows, runtime checksum matches, and current source-mapping values are **NOT VERIFIED** here because row-level project inputs were not opened.
- **Experimental-methodology compliance:** The frozen sample protocol, six-run Cartesian product, gamma formula, and estimator settings match the approved methodology documents and config.
- **Operational safety:** The inspected process lifecycle and publication gate fail closed on missing system/worker evidence, pressure, unsuccessful exit, timeout, unresolved cleanup, or invalid artifacts. No resource profile for the 20,000-row workload is established.
- **Actual clustering quality:** **NOT VERIFIED**. Synthetic results do not establish real-data cluster validity, interpretability, stability, or suitability.

This report does not authorize P2-PILOT, P2-BENCH, any fit, or any project-data access.

## 2. Repository and worktree state

Initial state observed:

- Branch: `master`
- HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b` (`Add bounded P2-BENCH process telemetry`)
- Staged paths: none
- Pre-existing tracked modifications: `src/schememmatch/process_telemetry.py`, `tests/general_clustering/test_p2_bench_process_telemetry.py`
- Pre-existing untracked paths include the P2-BENCH/P2-PILOT implementation, configuration and tests, P2-DV/P2-BENCH reports and artifacts, plus unrelated `.agents/`, `backend/`, and `reports/final_ieee_report/` content.

The complete initial status was preserved in the worktree. The P2-PILOT config, runner, worker, `src/schememmatch/p2_bench.py`, synthetic tests, and multiple reports are untracked; they are not part of HEAD. Therefore the current commit hash alone does not identify the code/configuration inspected in this audit. No source, test, config, or prior report was modified. This new audit report is the only file created by this audit.

No tests, scripts, dry-run, package inspection command, estimator, or worker were executed. Source and test code were read statically. The P2-DV v2 manifest and independent audit report were inspected as provenance/report metadata only; their referenced Parquet inputs and outputs were not opened and their checksums were not recomputed.

## 3. Dataset compatibility findings

### 3.1 Representation contract

`src/schememmatch/mixed_representation.py` defines the six numerical features followed by five nominal strings in the required order, with categorical indices `(6, 7, 8, 9, 10)`. The matching JSON contract is `configs/general_clustering/stage4b_phase2/mixed_schema_v1.json`. `p2_bench.validate_mixed_input()` delegates to the P2-REP validator, and `prepare_estimator_input()` selects exactly the feature order; keys or extra columns are rejected.

The contract requires finite `float64` numerics and non-empty string categories from the supplied vocabulary. It rejects missing/unknown categories and does not encode, scale, impute, pool, strip, or coerce nominal values. Keys are separately validated as exact non-empty strings and are not estimator features. Transformation metadata references the approved CORE6 Discovery-fitted transformations and RobustScaler median/IQR metadata; the worker validates those declarations and uses the already-scaled input rather than refitting transformations.

The inspected P2-DV v2 manifest metadata reports the expected 11-column order, indices, six-column categorical extracts, separate Discovery/Validation row counts, transformation metadata, frozen Discovery vocabulary source, and `gamma_or_model_fit: false`. Those are **reported metadata**, not independently revalidated data facts in this audit.

### 3.2 Population boundaries and source path

Configuration and worker code specify Discovery as the only fit scope. `_load_discovery_inputs()` references the configured `discovery_mixed_v2.parquet`, validated P2-DV v2 manifest, and Discovery-frozen mapping; it verifies the manifest's approved-output checksum entries and mapping identity/checksum before reading the Discovery frame. It checks the frame's row count and P2-REP contract. No Validation or Holdout fit path is accepted by `validate_fit_scope()` / `fit_kprototypes_component()`.

Static code supports separation of fitting responsibility. Whether the current data files still match the approved checksums, whether every real row conforms to the schema, and whether source values still map correctly are **NOT VERIFIED** without the prohibited input reads. The mapping digest is checked against the P2-DV manifest at runtime, which is a positive control.

### 3.3 Classification

| Requirement | Result | Evidence / limitation |
|---|---|---|
| Exact 11-feature order and categorical indices | PASS (static) | `mixed_representation.py` constants/validators; `p2_bench.validate_mixed_input()`; config and manifest metadata |
| Numerical/categorical type separation | PASS (static) | P2-REP frame validator, estimator input preparation and worker validation |
| No key leakage into estimator matrix | PASS (static) | Exact feature-list selection; sidecar-only key contract |
| Missing/unknown-category rejection; no nominal recoding | PASS (static) | P2-REP validation and Discovery mapping checks |
| Current project row-level conformance | NOT VERIFIED | Project Parquet rows were not opened |
| Current mapping and input checksum match | NOT VERIFIED | Runtime checks exist; this audit did not open/hash referenced data artifacts |
| Actual real-data fit behavior or clustering quality | NOT VERIFIED | No estimator or project data used |

## 4. Sampling protocol findings

`p2_pilot_v1.json`, the approved sampling decision report, `validate_sampling_frozen()`, `sample_discovery_positions()`, and `load_or_create_pilot_sample_positions()` agree on:

- Population size 463,255, Discovery only.
- Sample size 20,000.
- Uniform sampling without replacement through `numpy.default_rng(seed).choice(...)`.
- Seed 20261120, with runtime verification that the bit generator class is `PCG64`.
- The returned order is retained; the vector is not sorted.
- One shared artifact path is used across the six serial run configurations.
- Sampling seed is distinct from estimator seeds 20261109 and 20261110.

The vector loader validates exact metadata types/values, one-dimensional count, strict integer elements, uniqueness, range `[0, 463255)`, and an ordered signed-int64 digest. Creation writes a same-directory temporary file, flushes/fsyncs, and uses atomic hard-link publication that refuses overwrite; a concurrent existing-file winner is read and validated. Parent assignment validation compares the ordered positions against the shared vector. The worker's sampled frame uses that vector directly, preserving its order.

**Finding S-1 — embedded digest is not independently anchored (High).** The `positions_sha256` digest is computed from the vector, stored beside it, then compared with that stored digest on reuse. A party or accidental process that changes both the positions and embedded digest while preserving metadata can pass the integrity check. The run manifest records the same sample digest and artifact file digest only after a run succeeds; this is not an independent pre-use anchor for the first worker and the loader does not require consistency with all prior run manifests. Recommend a separately protected experiment-level receipt/anchor, established once under authorized execution and verified on every worker and parent reuse, with the identical digest recorded in every run manifest. Fail closed on conflict; do not regenerate or overwrite the shared artifact.

Additional boundaries: the sample artifact itself was not read or generated. Filesystem support for hard-link publication at the configured destination was not exercised. NumPy's cross-version Generator bitstream caveat is correctly documented; retaining realized positions is the exact replay mechanism.

| Requirement | Result | Evidence / limitation |
|---|---|---|
| Frozen algorithm, seed, PCG64, size, no replacement | PASS (static) | Config, decision record, `validate_sampling_frozen()` and sampler |
| Preserve returned order / no sorting | PASS (static) | `choice()` result returned directly; serialized ordered list and digest |
| Shared vector across six runs | PASS (static) | Experiment-level artifact path, serial runner, same metadata, exact parent assignment check |
| Position type/count/uniqueness/range validation | PASS (static) | Existing artifact read/create branches |
| Independent digest anchor before reuse | FAIL | Digest is co-located with vector; can be recomputed along with tampered vector |
| Actual sample artifact validity or cross-run identity | NOT VERIFIED | Explicitly not accessed; no six-run artifacts for this pilot exist as audit evidence |

## 5. Gamma methodology findings

The methodology report specifies `gamma_ref = 0.5 * mean_j(std_j(Xnum_Discovery))` using `ddof=0` on the six numerical columns of the full eligible Discovery representation. `calculate_gamma_reference()` checks six columns, `float64`, finiteness and `ddof == 0`, then implements `0.5 * mean(np.std(..., axis=0, ddof=0))`. `execute_worker()` applies that to the full loaded Discovery numerical frame before sampling, not Validation/Holdout or only the sampled subset. The selected `PilotRunConfig` multiplier is multiplied once to resolve gamma and passed explicitly once to the estimator constructor.

Post-fit, `fit_kprototypes_component()` validates that the estimator's actual `gamma` is numeric, finite and matches the resolved value within the named tolerance. Cost decomposition uses this validated estimator gamma. Worker metadata carries formula, `ddof`, reference, multiplier, resolved value and fitted gamma; the parent worker-result validator checks multiplier consistency, gamma consistency and objective reconciliation. No project gamma was calculated.

| Requirement | Result | Evidence / limitation |
|---|---|---|
| Full Discovery, six numerical columns, `ddof=0` formula | PASS (static) | Config, methodology, `calculate_gamma_reference()`, `execute_worker()` |
| Multipliers `{0.5, 1.0, 2.0}` crossed with both estimator seeds | PASS (static) | Frozen config parser and six immutable run definitions |
| Gamma passed exactly once and post-fit verified | PASS (static) | Estimator constructor and post-fit gamma check |
| Objective uses validated gamma and result cross-checks | PASS (static) | `decompose_cost()`, worker result and parent contract validation |
| Actual project gamma/input convention and value | NOT VERIFIED | No project numeric values were read or calculated |

## 6. K-Prototypes implementation findings

The six immutable configurations each specify `k=4`, configured `init="Cao"`, `n_init=1`, `n_jobs=1`, `max_iter=50`, one of seeds 20261109/20261110, and one of multipliers 0.5/1/2. `fit_kprototypes_component()` validates those settings against the expected run ID, constructs one estimator, calls `.fit()` once, and does not implement retries or tuning. Existing synthetic tests assert the six configurations, fitted parameter values, deterministic repeated behavior on synthetic rows, malformed outputs, gamma consistency and degenerate input handling. These tests were inspected, not run in this audit.

The implementation validates labels, prototype shape and values, vocabulary membership, trace shape/finiteness and final trace-to-`cost_` consistency, gamma, cluster counts and objective decomposition. Assignment positions preserve input order and are independently checked at parent artifact validation. Convergence remains `null`, correctly avoiding unsupported claims based only on process exit or `n_iter_`.

`configured_init: Cao` is distinguished from `actual_init_status: not_observable_from_kmodes_public_attributes`. Prior source/package audit and remediation documentation state that kmodes 0.12.2 can internally fall back to random initialization after initialization retries without reliable public fallback/attempt metadata. This limitation is disclosed and no claim of actual Cao completion is made. Numeric prototype validation relies on the installed package's `_enc_cluster_centroids` private attribute, which is version-sensitive; exact dependency pinning and synthetic regression tests mitigate but do not remove this maintenance risk.

The config pins Python 3.11.9 and the listed package versions; the P2-DV manifest reports versions at representation construction. This audit did not query installed package metadata anew. `validate_runtime_environment()` checks versions at worker start. No source Git commit or dirty-tree identity is recorded in the worker runtime metadata or parent manifest (see Finding P-1).

| Requirement | Result | Evidence / limitation |
|---|---|---|
| Six run definitions and required estimator parameters | PASS (static) | Frozen config and `load_pilot_config()` / component validation |
| One component fit call per invocation | PASS (static) | Single constructor and `.fit()` call; no SchemeMatch retry loop |
| Gamma, trace, prototype and assignment validation | PASS (static) | Component and parent contract/artifact validators |
| Conservative convergence claim | PASS | `converged: null`; configured vs actual Cao status separated |
| Actual package stop trigger and Cao fallback outcome | NOT VERIFIED for future runs | Public API does not expose reliable exact trigger/fallback; documented limitation |
| Current installed environment matches pins | NOT VERIFIED in this audit | Runtime validation exists; this audit did not query the environment |

## 7. Operational supervision and publication audit

### 7.1 Reader flow and policy

`p2_bench.invoke_supervised_worker()` passes distinct factories for `WindowsProcessMemoryReader` (worker working set) and `WindowsSystemMemoryReader` (system-wide counters) into `process_telemetry.supervise_process()`. System policy constants are minimum available physical fraction 0.20, commit warning 0.85, commit hard stop 0.90, and max observation age 5 seconds. The config has timeout 1,800 seconds, worker working-set cap 6 GiB, and physical fraction cap 0.60; `resolve_resource_limits()` uses the lesser of 6 GiB and 60% of total physical RAM, after enforcing available RAM >=20%. Thus 6 GiB is an upper bound, not necessarily the resolved cap.

The supervisor obtains a system preflight sample before `Popen`, samples periodically at the existing polling cadence, records each sample, validates counters and UTC time with the system evaluator, and uses monotonic observation age for live freshness. It does not treat a failed poll as permission to reuse an earlier valid sample. System-wide physical availability and commit utilization are independent from worker working-set current/peak values. Commit warning is recorded while continuing; physical availability below 20% and commit utilization at/above 90% trigger cleanup. Invalid/unavailable/stale samples fail closed.

Primary resource reason precedence is worker working-set breach, then system commit pressure, then physical-memory pressure. Secondary system evidence is preserved in separate fields. Termination/reap attempts are bounded; `worker_reaped` and cleanup status distinguish confirmed from unresolved cleanup. Memory telemetry distinguishes incomplete lifetime peak from completed post-exit measurement. System telemetry is point-in-time Windows API telemetry; it does not reserve resources and cannot guarantee workload completion. Available-memory and commit readings may change between polls; telemetry does not constitute a Windows job-object hard memory limit.

### 7.2 Parent gate and publication

`process_run_state()` requires successful exit/code 0, worker memory monitoring enforced with complete lifetime peak within cap, complete valid system-memory evidence including a preflight sample, valid freshness, physical and commit policy compliance, warning consistency, no timeout, confirmed reaping, no termination request or cleanup errors. A commit warning alone is allowed. It preserves resource precedence and rejects missing/invalid evidence.

`execute_selected_run()` records supervision into staging and checks `run_process_status` before loading worker result or validating artifacts. A failed/unknown process result returns unpublished and leaves staging for diagnosis. On successful supervision it validates the detailed worker-result contract, shared sample-position equality, required model/prototype/assignment artifacts and hashes, writes the run manifest in staging, rechecks final destination absence, and renames staging to the immutable run directory. It does not deserialize the model in parent validation. Artifact presence alone cannot bypass supervision.

These gates were verified by source inspection and corresponding synthetic tests in `test_p2_bench_process_telemetry.py` and `test_p2_bench_runner.py`; reported prior test results are not rerun evidence. No actual worker was launched in this audit.

### 7.3 Classification

| Requirement | Result | Evidence / limitation |
|---|---|---|
| Separate system/worker readers and system preflight | PASS (static) | `invoke_supervised_worker()` and `supervise_process()` |
| Periodic sample, monotonic freshness, no stale-value reuse | PASS (static) | Supervisor loop and sample records |
| 20% / 85% / 90% policy and 5-second age | PASS (static) | Constants, config and evaluator/supervisor checks |
| 6 GiB cap and 1,800s timeout preserved | PASS (static) | Config parsing and resource resolution/supervisor call |
| Simultaneous-pressure precedence and secondary evidence | PASS (static/test source) | Supervisor ordering and named synthetic test |
| Bounded cleanup, unresolved state blocks publish | PASS (static/test source) | `_terminate_and_reap()`, parent state gate and tests |
| Failed supervision/artifacts prevent final publish | PASS (static/test source) | `execute_selected_run()` staging gate and validation functions |
| Actual 20,000-row resource feasibility or successful cleanup under load | NOT VERIFIED | No workload profile or execution permitted |

## 8. Artifact and provenance audit

| Artifact | Producer / validation | Audit assessment |
|---|---|---|
| `model.joblib` | Worker serializes estimator; worker result records SHA-256; parent requires nonempty file and verifies the declared digest without deserializing | PASS (static contract). Actual artifact not accessed. |
| `sample_assignments.parquet` | Worker writes positions/labels; parent checks exact columns, row count, strict integer dtypes, unique positions, exact ordered match to shared vector, labels/range/count consistency | PASS (static contract). Actual pilot assignment does not exist/was not accessed. |
| `prototypes.json` | Worker writes schema, numeric and categorical centroids; parent checks JSON structure, k-by-6 / k-by-5 dimensions, finite numeric prototypes, categorical Discovery-vocabulary membership | PASS (static contract). Actual artifact not accessed. |
| `worker_result.json` | Worker records selected run, fit scope, sample/gamma/schema/input/mapping/environment/estimator/cost/trace/cluster metadata; parent cross-checks run identity, provenance, sample digest, parameters, costs, counts, iterations and convergence claims | PASS (static contract), subject to run source identity gap below. |
| Parent `run_manifest.json` | Parent records run/config/input/mapping/sample/model/artifact digests, process state, fit/convergence and timestamp before staging rename | PARTIAL: useful artifact hashes and provenance; no code commit or dirty-tree identity; sample digest not independently anchored before first run. |

The parent checks the Discovery mixed and mapping hashes against the P2-DV v2 manifest using its documented `sha256_approved_discovery_validation_outputs_only` structure. The v2 manifest read as metadata shows expected IDs/schema/row-count claims and nine listed approved D/V output hashes. This audit did not recompute the hashes or inspect the referenced artifacts; therefore current input and output integrity remains **NOT VERIFIED**. The parent does recompute relevant artifact hashes during a future execution.

**Finding P-1 — executed code is not immutably identified (High).** `validate_runtime_environment()` returns Python/package versions only. The worker result and parent manifest do not bind the run to a source commit or source-tree digest/dirty-state declaration. In this worktree the runner, worker, config and `p2_bench.py` are untracked, while HEAD remains `ff3c0fa...`; a future run could therefore execute code not represented by the recorded commit. Before a pilot, checkpoint the reviewed source/config/tests as approved and record the exact source revision plus whether the worktree was clean (or an equivalent source bundle digest) in run provenance. This report does not perform or authorize that checkpoint.

### Artifact/provenance status

| Requirement | Result | Evidence / limitation |
|---|---|---|
| Artifact schemas and parent validation | PASS (static) | `validate_worker_artifacts()` and result contract |
| Staging, no-overwrite and validation-before-publication | PASS (static) | `execute_selected_run()` |
| Input/mapping hash checked against approved manifest at execution | PASS (static) | `_expected_discovery_provenance()` and worker loader |
| Source revision bound in run provenance | FAIL | Worker environment/parent manifest omit commit or source-tree identity |
| Shared vector digest independently anchored | FAIL | Finding S-1 |
| Actual generated artifacts and hashes valid | NOT VERIFIED | Protected outputs were not opened or hashed in this audit |

## 9. Cross-component traceability matrix

| Contract / decision | Methodology/config source | Implementation path | Synthetic evidence reviewed | Audit status |
|---|---|---|---|---|
| 11 features, numeric then categorical, indices `[6..10]` | P2-REP schema JSON and methodology | `mixed_representation.py`; `p2_bench.validate_mixed_input()`; worker input | Schema/invalid input tests in runner and component test sources; prior reports | PASS static; real rows NOT VERIFIED |
| Discovery-only fitting; no key feature | Pilot config / P2-DV manifest metadata | `validate_fit_scope()`, `_load_discovery_inputs()`, `prepare_estimator_input()` | Scope and key-exclusion synthetic tests | PASS static |
| Frozen 20k sample and one shared order | Approved sampling decision + config | `validate_sampling_frozen()`, `sample_discovery_positions()`, `load_or_create_pilot_sample_positions()` | PCG64/order/reuse synthetic test sources | PASS except independent digest anchor (FAIL) |
| Full Discovery `ddof=0` gamma, multipliers .5/1/2 | Methodology, config | `calculate_gamma_reference()`, `execute_worker()`, fit component | Formula/multiplier and estimator consistency test sources | PASS static; value NOT VERIFIED |
| k4/Cao/n_init1/n_jobs1/max_iter50; seeds 20261109/20261110 | Six config entries | `load_pilot_config()`, `fit_kprototypes_component()` | Six-run synthetic component test source | PASS static; Cao fallback unobservable is documented |
| Cost and convergence interpretation | K-Prototypes methodology/remediation report | component `decompose_cost()` and convergence metadata; parent result validator | Synthetic cost/trace tests | PASS static; convergence correctly conservative |
| 20% physical / 85% warning / 90% hard stop; 5s age | Approved system-memory design and pilot config | `process_telemetry.supervise_process()`, `p2_bench.invoke_supervised_worker()` and `process_run_state()` | Boundary, stale/invalid, simultaneous-pressure tests | PASS static/source; no actual runtime profile |
| Worker cap and timeout | Pilot config | `resolve_resource_limits()` and supervisor | Telemetry/runner tests | PASS static: 6 GiB max with 60%-RAM upper fraction; 1800s timeout |
| Artifacts validated before publication | Runner design | `validate_worker_result_contract()`, `validate_worker_artifacts()`, `execute_selected_run()` | Synthetic parent publication/rejection tests | PASS static; actual files NOT VERIFIED |
| Run reproducibility identity | Methodology says versions, hashes, configurations and environment | worker result + run manifest | Metadata contract tests | PARTIAL/FAIL: version and artifact provenance exist; code revision absent and shared sample digest weakly anchored |

No discrepancy was found in the frozen six-run configuration or sampling seed. The implementation appropriately distinguishes approved configuration from execution authorization. The experiment matrix still classifies P2-PILOT as `PROPOSED_NOT_APPROVED_FOR_EXECUTION`, consistent with the separate approval boundary.

## 10. Findings by severity and minimal corrective actions

### High

1. **S-1: Shared sample integrity has no independent digest anchor.** A modified vector plus recomputed embedded digest passes the local checksum test. Add an experiment-level protected anchor and require the same ordered digest from each run manifest; do not overwrite or regenerate on mismatch.
2. **P-1: Code/config revision is absent from run provenance, and current implementation is untracked.** Checkpoint the reviewed version through the project's normal approval process and bind future result/manifest to exact source revision and clean/dirty state (or an equivalent code bundle digest).
3. **No current real-input or actual resource-readiness evidence.** This is a readiness block rather than a source defect: under separate authorization, verify current approved input and mapping hashes and obtain a fresh system resource snapshot. The historical readiness audit reports only marginal memory headroom and no 20k fit memory profile; do not infer completion feasibility from cap/thresholds.

### Medium

1. **Hard-link filesystem behavior is not exercised at the intended output destination.** The code fails closed if `os.link()` is unsupported, but the first authorized execution should validate this capability before worker fit or use an already approved atomic no-replace mechanism.
2. **K-Modes public API limits exact initialization/convergence provenance.** Cao fallback and exact stop predicate are unavailable. Current metadata correctly avoids false claims. Preserve this limitation or resolve through separately reviewed instrumentation before requiring exact cause attribution.
3. **Private K-Modes centroid attribute is version-sensitive.** `_enc_cluster_centroids` is used for raw numeric centroid validation. The pinned runtime check reduces drift risk; future dependency changes require renewed compatibility review.

### Low

1. **Windows memory telemetry is observational rather than reservation/enforcement by OS job object.** The worker cap is monitored with bounded termination; transient pressure between polls is possible. Current code records this limitation and does not claim guaranteed completion.
2. **Audit does not prove current installed environment.** Worker startup checks the pinned Python/package versions; this review did not query current metadata. Execution-time version verification remains required.

## 11. Requirement classification summary

| Area | Classification |
|---|---|
| Representation source contract and feature schema | PASS (static); row-level conformity NOT VERIFIED |
| Discovery/Validation/Holdout responsibility separation | PASS (static); actual data separation NOT re-exercised |
| Frozen sample method/seed/PCG64/order/shared vector logic | PASS (static) |
| Shared sample digest integrity | FAIL (independent anchor missing) |
| Gamma formula, data scope, `ddof=0`, multiplier and post-fit consistency | PASS (static); actual project gamma NOT VERIFIED |
| Six K-Prototypes run settings and conservative convergence | PASS (static) |
| System/worker memory supervision and threshold logic | PASS (static and prior synthetic evidence); actual resource sufficiency NOT VERIFIED |
| Timeout, bounded cleanup and publication gate | PASS (static and prior synthetic evidence) |
| Artifact schemas, provenance hashes and staged publication logic | PASS (static); actual pilot outputs NOT VERIFIED |
| Run source revision provenance | FAIL |
| Real-data behavior and clustering quality | NOT VERIFIED |
| Pilot execution authorization | BLOCKED / NOT GRANTED |

## 12. Priority-ordered actions before a separate authorization review

1. Resolve S-1 with an independent, immutable experiment-level ordered-sample digest anchor; specify first-writer and conflict behavior.
2. Resolve P-1 by checkpointing the exact reviewed implementation/configuration and adding source revision plus tree cleanliness or source bundle digest to future run provenance.
3. Conduct an independently authorized pre-execution review of current Discovery and mapping artifact checksum/schema provenance; this audit did not access the row-level inputs or calculate hashes.
4. Reassess live physical memory/commit pressure and resource controls immediately before requesting execution authorization. The prior resource report's snapshot is historical and there is no measured 20,000-row workload profile.
5. Confirm the configured output filesystem supports the same-directory atomic no-replace operation before fitting begins; if not, resolve the publication mechanism through review without deleting or replacing existing paths.
6. Keep model execution, any subsequent validation/evaluation, and authorization as separate explicit project decisions. No inference about clustering quality follows from synthetic tests.

## 13. Explicit boundaries and evidence limits

This audit did not read Discovery, Validation, or Holdout row-level values; open the raw ASUSE CSV or Stage 1A split manifest; read, generate, or verify the actual sample-position artifact; calculate actual project gamma; load or deserialize a project model; fit/predict an estimator; launch a worker; run P2-BENCH/P2-PILOT; write project outputs; or install/change dependencies. No tests or scripts were run. The prior reports' test outcomes are cited only as reported synthetic evidence, not as fresh execution results.

Nothing was staged, committed, reset, cleaned, or reverted. P2-PILOT remains unauthorized.

## Final readiness verdict

**NOT READY.** Static implementation is broadly coherent, but the independently unanchored shared sample digest and absent source revision provenance are concrete reproducibility gaps. Current input integrity, live resource sufficiency, actual runtime environment, real-data contract compliance, and clustering quality were not verified and cannot be inferred from synthetic tests or historical reports. Resolve the high-priority provenance items and obtain a separate fresh readiness review before considering a request for P2-PILOT execution authorization.
