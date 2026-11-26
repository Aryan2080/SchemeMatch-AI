# Independent K-Prototypes Implementation Audit v1

## Executive verdict

**Conditional technical pass for the ordinary fitted path, with medium-severity validation and provenance gaps.** The installed kmodes 0.12.2 objective is consistent with the component's numeric-plus-categorical decomposition, and the worker calls the component with the fixed mixed schema and chosen run. The component outputs are substantially validated. The audit found no evidence of a mathematical mismatch for the actual installed estimator on a nondegenerate input.

The audit is **not** an execution-readiness approval. In particular, the current parent does not yet pass system-memory monitoring through invoke_supervised_worker() or enforce it in process_run_state(); this previously documented operational gap remains outside this audit's authorized scope. The experiment matrix also still labels P2-PILOT PROPOSED_NOT_APPROVED_FOR_EXECUTION.

No implementation code or tests were changed. No estimator was instantiated or fitted during this audit. The previously reported synthetic fit/test results were inspected as recorded evidence; tests were not rerun.

## Repository and worktree inspected

- Branch: master
- HEAD: ff3c0fa455ef82cc821d4e6da31024228e65464b (Add bounded P2-BENCH process telemetry)
- No staged paths.
- Existing modified paths: src/schememmatch/process_telemetry.py, tests/general_clustering/test_p2_bench_process_telemetry.py.
- Existing untracked paths include the P2-BENCH runner/worker/configuration/reports/tests and other unrelated user work. All were preserved.

Audited files and source:

- src/schememmatch/p2_bench.py: validate_mixed_input() (line 377), calculate_gamma_reference() (504), decompose_cost() (519), interpret_convergence() (567), fit_kprototypes_component() (593), validate_worker_result_contract() (approximately 930), validate_worker_artifacts() (1033), execute_selected_run() (1111), and execute_worker() (1268).
- tests/general_clustering/test_kprototypes_synthetic_component.py: all 10 collected synthetic cases, including the six-run actual-estimator loop, deterministic repeat, input rejection, empty-cluster fake, and estimator exception cases.
- Installed .venv_kprototypes source for kmodes.kprototypes and kmodes.util.dissim.
- The frozen config, methodology, P2-REP contract, and previous synthetic implementation report.

Installed metadata was read without running an estimator: Python 3.11.9, kmodes 0.12.2, NumPy 1.26.4, pandas 2.2.3.

## Mathematical verification

### Installed objective

In kmodes 0.12.2, KPrototypes defaults to euclidean_dissim for numeric fields and matching_dissim for categorical fields (kprototypes.py, constructor around line 117). euclidean_dissim returns the sum of squared coordinate differences (kmodes/util/dissim.py); matching_dissim returns the number of unequal categorical values. labels_cost() combines them per row as:

    numeric_squared_distance + gamma * categorical_mismatch_count

It sums the selected cluster costs across rows (or applies sample weights when supplied). The worker supplies no sample weights. The package also uses this same expression for assignment decisions, and the post-iteration cost_ is produced by labels_cost() (kprototypes.py, lines around 219–241 and 443–450).

### Component decomposition

decompose_cost() computes:

- sum((xnum - numeric_centroid[label]) ** 2);
- the total elementwise mismatch count across the five categorical columns;
- gamma * mismatch_count;
- their sum, checked against estimator cost_ with explicit relative/absolute tolerances.

The estimator's decoded categorical prototypes are compared against each feature's supplied exact-string Discovery vocabulary. The frame is validated against the six numerical/five categorical P2-REP order, all numerical values are finite float64, and categories remain nominal strings. The component passes categorical indices [6,7,8,9,10]; no one-hot or ordinal scaling is applied by SchemeMatch.

execute_worker() calculates the reference from the full numeric matrix supplied by its Discovery input loader with the configured ddof=0, multiplies by the selected configuration's gamma multiplier, and passes the resulting value to the component. The sample-position seed is carried separately in worker sampling metadata; estimator_seed is part of the selected PilotRunConfig. The source therefore does not conflate 20261120 with estimator seeds 20261109/20261110.

For the installed version and ordinary path, gamma is passed once to the estimator and the objective decomposition multiplies mismatch count by gamma once. One hardening gap is that the component does not explicitly assert estimator.gamma equals resolved_gamma after fitting. The installed version stores and returns the explicitly supplied gamma, so no mismatch was found in its source behavior; the missing assertion weakens result-contract validation for estimator substitutions or future package changes.

## Initialization and fitting behavior

fit_kprototypes_component() passes the selected configuration values directly to the estimator factory: n_clusters, init, n_init, n_jobs, max_iter, random_state=estimator_seed, and explicit resolved gamma. It invokes estimator.fit() once. The worker calls this component once for the chosen run.

The installed package's k_prototypes() creates n_init seeds and calls one _k_prototypes_single() per seed when n_jobs=1. Thus the approved n_init=1 produces one outer run in the normal path. Cao is used by init_cao() for the categorical centroids. The package initializes numerical centroids from the feature means and standard deviations using the run's random state; Cao does not make the full mixed initialization deterministic without that seed.

There are package-internal initialization retries distinct from n_init: _k_prototypes_single() retries when initial assignment leaves empty clusters; at MAX_INIT_TRIES=20 it changes its local init variable to random, and at RAISE_INIT_TRIES=100 it raises. Those retry/fallback details are not returned as public estimator attributes. Consequently, metadata's init: Cao accurately records the requested configuration, but does not prove that the successful initialization ultimately used Cao rather than the package's random fallback. This is a reproducibility/provenance limitation, not evidence that more than one .fit() call occurred.

The package also special-cases n_unique <= n_clusters by replacing max_iter with 0 and n_clusters with the number of unique rows. The component then rejects zero iterations or a prototype shape differing from configured k. This fails closed after estimator work, but there is no focused real-estimator degenerate-input test or explicit pre-fit diagnostic.

## Convergence and iteration evidence

The installed algorithm initializes epoch_costs with the initial cost, appends one cost after every iteration, and stops when (moves == 0) or (ncost >= cost) or when itr == max_iter. Thus len(epoch_costs_) == n_iter_ + 1 is appropriate.

The package exposes n_iter_ and epoch_costs_, but not its local moves, local converged flag, initialization retry count, or final stop reason. For n_iter_ < max_iter, the package stopped before its iteration ceiling under its stop predicate (except the special unique-row branch, which this component rejects). For n_iter_ == max_iter, the trace alone may show a non-decreasing final cost, but does not expose the moves == 0 branch; otherwise the ceiling may have ended the run. The component's converged: null is conservative and avoids claiming a scientific optimum. Its status distinguishes a pre-limit package stop from the ambiguous max-iteration boundary.

A defensible additive report can name package_stop_before_limit when n_iter_ < max_iter, and max_iter_boundary_stop_reason_unavailable when equal, while retaining converged: null. At the boundary, cost-trace comparisons may be recorded as evidence but should not be elevated to a stronger claim without the package's hidden move count. The current conservative interpretation is acceptable.

One validation gap remains: the component checks trace length and finite values but does not require the final trace value to equal estimator cost_. The installed package assigns cost_ from the final ncost, so its own normal output is consistent. The parent contract only rejects a final epoch cost that exceeds cost_ beyond tolerance; a final epoch cost lower than cost_ can pass. A malformed or substituted worker result could therefore carry an internally inconsistent trace while passing that particular check.

## Cluster assignments and prototypes

The component checks label vector length, integer dtype, and label range [0,k), then derives a length-k bincount. Therefore counts sum to n for accepted labels, and empty cluster positions are retained as zero counts. It records occupied_cluster_count, empty_cluster_count, and fit_completed_with_empty_clusters rather than hiding empty clusters.

The component checks prototype shape (k,11), finite numeric centers, and exact categorical membership in supplied vocabularies. execute_worker() persists the resulting schema, numeric centroids, and categorical centroids. The parent additionally validates assignment schema, int64 dtypes, row count, unique positions, exact ordered positions against the shared sample vector, label ranges, and count consistency.

The component copies row_positions into sample_row_position without sorting; execute_worker() slices with the same position vector before calling it. This preserves intended correspondence in the production path. However, the component test only asserts assignment positions are unique; it does not assert exact ordered equality to the supplied positions. The parent artifact gate does enforce the exact vector.

The numeric centroid validation first casts the object slice to float64. This is suitable for the installed estimator's numeric centers but can silently accept malformed numeric strings from a substitute estimator. Strict raw-scalar numeric type validation would make the component's stated output validation more robust.

The empty-cluster test uses a fake estimator, not a real degenerate K-Prototypes input. It validates count/status bookkeeping only. That distinction is important: kmodes itself retries empty initializations and can revive an empty cluster during iteration.

## Configuration, reproducibility, and metadata

The config contains six unique PilotRunConfig entries: both approved estimator seeds crossed with gamma multipliers 0.5, 1.0, and 2.0; k=4, Cao, one initialization, one job, max_iter=50. The component independently validates those immutable run fields and run ID. No sampling setting was modified or regenerated.

The synthetic repeatability test repeats one run on the same 160 fabricated rows and compares labels, counts, cost, and epoch trace at tight tolerance. This supports repeatability in the current pinned environment; it does not prove cross-platform or cross-version identity. It does not compare prototypes, actual estimator attributes/parameters, or the exact copied row-position sequence.

The worker result adds sample seed/method/order, input and mapping provenance hashes, sample-position digest, source manifest, and runtime package versions. The component metadata itself records run configuration, gamma formula/ddof, schema, dataset identifier, counts, costs, trace, and fit duration. The synthetic fixture seed (27011) is documented in the test/report but is not part of returned component metadata; adding a synthetic generator seed is optional for this test harness, not a project-run provenance substitute.

## Findings by severity

### Critical

None identified in the normal installed-estimator synthetic path.

### High

None identified in the audited fit mathematics or six-run parameter wiring.

### Medium

1. **Estimator gamma is not cross-checked against resolved metadata.** fit_kprototypes_component() decomposes with float(estimator.gamma) but reports the separately calculated resolved_gamma. The installed package returns the explicit value unchanged, but the component should assert finite and tolerance-consistent equality before producing metadata.
2. **Final objective trace is not checked against cost_.** interpret_convergence() validates trace shape/finiteness only; the parent result validator's comparison is one-sided. Require final epoch cost and cost_ to agree within the same documented tolerance.
3. **Cao retry/random fallback is not observable in output metadata.** The installed implementation can switch from Cao to random during initialization retries without exposing a public flag. Record configured_init separately from actual initialization status and explicitly mark fallback evidence unavailable, or use a reviewed instrumented package boundary before claiming actual Cao completion.
4. **No real-estimator degenerate-input test.** The current empty-cluster test uses a fake estimator. Add a synthetic actual-estimator case for duplicate/low-unique rows and assert controlled fail-closed behavior, including the package's n_unique <= k special case.

### Low

1. Numeric prototype validation coerces before validating raw scalar types; numeric strings (and potentially booleans) can convert to float64.
2. The actual six-run test compares metadata copied from run but does not assert the fitted estimator object's gamma, init, n_clusters, n_init, n_jobs, max_iter, or random state.
3. Assignment test checks uniqueness but not exact ordered equality with input row_positions.
4. Internal initialization attempt count is not recorded. This is related to the Cao fallback limitation and should not be misrepresented as six independent fits or as an exposed n_init_ metric.

## Minimal recommended corrections

For a separate, narrowly scoped remediation:

1. Assert post-fit estimator.gamma is finite and equal to gamma_ref * gamma_multiplier; record the validated actual value.
2. Assert epoch_costs_[-1] equals cost_ within the documented tolerance in both component and parent worker-result validation.
3. Tighten raw numeric prototype type checks before conversion, and add synthetic malformed-output cases for gamma, trace, and prototype types.
4. Assert actual estimator parameters and exact assignment-position order in the synthetic tests.
5. Preserve the conservative converged: null; optionally make the package-stop-before-limit vs iteration-limit-boundary status more explicit. Do not claim convergence from a successful process exit.
6. Document that init=Cao is the configured method and kmodes 0.12.2 may internally retry/fallback without exposing a reliable actual-init flag. If exact fallback accounting is required, decide how to instrument or upgrade/replace the package in a separately reviewed dependency task; do not patch site-packages informally.

## Verification boundary

This review inspected source and installed package code and read package version metadata only. No tests were run. No project Discovery, Validation, or Holdout values, canonical data, sample-position artifact, project gamma, saved model, or experiment output was accessed. No estimator was instantiated, fitted, predicted, or deserialized. No source code or tests were changed; only this audit report was created. Nothing was staged or committed. P2-BENCH/P2-PILOT remains unauthorized.
