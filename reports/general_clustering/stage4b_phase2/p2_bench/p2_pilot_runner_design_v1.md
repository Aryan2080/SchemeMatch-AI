# P2-PILOT Runner Infrastructure Design v1

## Status and authorization boundary

This deliverable implements configuration validation, a parent/worker execution path, provenance writing, and synthetic-only tests. It did not execute a benchmark fit or open Discovery/Validation data. The P2-DV data, historical P2-BENCH outputs, models, and Holdout artifacts were not accessed by the dry-run or tests.

**The runner implementation, sampling approval, and synthetic tests do not authorize or execute the controlled P2-PILOT.** The sampling policy is now frozen in configuration, but execution still requires separate explicit authorization and runtime input, mapping, output-destination, environment, and resource preflight checks. The dry-run performs none of those project-input or resource checks and therefore reports `execution_ready: false`.

## Inspected contracts and recorded versions

- Current checkpoint: `ff3c0fa`.
- Mixed representation: schema `stage4b_core6_mixed_schema_v1`; six ordered float64 CORE6 numeric features, then `ownership_form`, `nic_section`, `b2i227`, `b2i222`, `b2i223`; categorical indices `[6, 7, 8, 9, 10]`.
- Transformation/scaler provenance references the approved Stage 1B CORE6 transformation and Discovery-fitted RobustScaler metadata. Runtime verifies the provenance declaration and reuses already scaled input; it does not load or fit a scaler.
- Input contract references only `discovery_mixed_v2.parquet`, its validated P2-DV v2 manifest, and the Discovery category mapping. The worker checks Discovery row count 463,255, feature order, schema, source checksum, frozen mapping and transformation metadata before sampling.
- Methodology specifies full-Discovery `gamma_ref = 0.5 * mean_j(std_j(Xnum_Discovery))`, with population standard deviation (`ddof=0`), and pilot multipliers `{0.5, 1.0, 2.0}`. The versioned config records this convention; no real gamma was calculated.
- Existing environment metadata inspected: Python 3.11.9, `kmodes==0.12.2`, NumPy 1.26.4, pandas 2.2.3, PyArrow 17.0.0, SciPy 1.15.3, scikit-learn 1.6.1, joblib 1.6.0. The worker checks these exact versions and fails closed; it never installs or upgrades packages.
- The 20,000-row protocol is approved in `p2_pilot_sampling_methodology_decision_v1.md`: population 463,255, method `numpy_default_rng_choice_without_replacement_v1`, sampling seed 20261120, PCG64, no replacement, returned order preserved, and one ordered vector reused across all six configurations. The seed is distinct from estimator seeds 20261109 and 20261110. NumPy remains pinned to 1.26.4.
- The earlier 10,000-row benchmark's sampling seed 20261109 is not reused. The dedicated sampling seed makes sampling provenance distinct from estimator initialization provenance.

## Parent, worker, and immutable run configuration

`scripts/experiments/general_clustering/run_stage4b_p2_bench.py` is the parent CLI. It accepts exactly one of `--dry-run` or `--execute`; execution requires a single explicit `--run-id`. One run is supervised per invocation, so the six configurations are launched serially and independently. The parent calls the committed `supervise_process()` helper and carries its process status, actual/null exit code, timeout flag, cleanup state/errors, memory telemetry, and supervisor exception into `supervision.json` and the run manifest.

`scripts/experiments/general_clustering/stage4b_p2_bench_worker.py` is a separate child entry point and also requires `--execute`. It captures worker stdout/stderr in run-specific files. `src/schememmatch/p2_bench.py` holds the shared frozen dataclasses, config contract, parent orchestration, result/provenance writer, worker-only data/fit code, cost decomposition, and convergence interpretation.

`configs/general_clustering/stage4b_phase2/p2_pilot_v1.json` contains six independent `(gamma multiplier, estimator seed)` run records:

| Estimator seed | Gamma multipliers | k / init / n_init / n_jobs / max_iter |
|---:|---|---|
| 20261109 | 0.5, 1.0, 2.0 | 4 / Cao / 1 / 1 / 50 |
| 20261110 | 0.5, 1.0, 2.0 | 4 / Cao / 1 / 1 / 50 |

Each run ID is derived from those immutable parameters, and runtime config objects are frozen dataclasses. All six runs share the single configured sampling policy. The policy is `FROZEN` with sample size 20,000, method `numpy_default_rng_choice_without_replacement_v1`, seed 20261120, PCG64, no replacement, and returned order preserved. The implementation explicitly checks the `default_rng` bit-generator type before drawing. Configuration approval is distinct from execution authorization; dry-run reports zero fit calls and is not execution-ready because it does not perform source, destination, environment, or machine-resource preflight.

## Input and feature safeguards

- The fit scope must be exactly `DISCOVERY`; Validation and Holdout scopes are rejected.
- The worker reads only the approved Discovery mixed Parquet and its manifest/mapping metadata. It does not load key sidecars; mixed features must exactly match the eleven-column P2-REP schema, which excludes keys and administrative features.
- P2-REP validates numerical float64/finite values, categorical string/nonempty/exact-vocabulary values, feature order, and categorical indices. Categories remain nominal strings; no one-hot encoding, ordinal encoding, rare pooling, recoding, imputation, or rescaling occurs.
- The sample uses NumPy `default_rng(20261120).choice(463255, size=20000, replace=False)` after runtime verification that the generator is PCG64. The returned position order is preserved. The first authorized worker atomically creates the immutable `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1.json` artifact; subsequent workers load and validate that same ordered vector against the Discovery input manifest and checksum. Each run records its vector digest and the parent checks assignments against the shared vector. Dry-run neither creates nor reads it; the actual vector has not been generated.
- The worker resolves gamma from all six full-Discovery scaled numerical columns using the methodology-confirmed `ddof=0` convention, then applies the run's configured multiplier. It does not use Validation to derive or tune gamma.

## Worker outputs and convergence interpretation

After a future authorized run, the first worker creates one immutable shared sample-position artifact at `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1.json`. It contains ordered row positions, protocol/input provenance and a stable SHA-256 of the little-endian int64 position vector; publication uses a same-directory hard link that refuses replacement. Later workers reuse that artifact and fail closed if its schema, provenance, bounds, uniqueness or digest is invalid. Each immutable run ID gets its own directory under `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/`. A unique same-volume staging directory is built first; a final directory is published by rename only after process telemetry is acceptable and required worker results exist. Existing final run directories are refused. Failed or partial runs remain in the unique staging directory for diagnosis and are never represented as completed output.

The worker is designed to write `model.joblib`, `prototypes.json`, `sample_assignments.parquet` (row positions and labels only, no establishment keys), `worker_result.json`, and per-run stdout/stderr logs. The parent writes `run_config.json`, `supervision.json`, and `run_manifest.json`; the manifest includes input provenance, config hash, helper telemetry, and SHA-256 inventory for staged output files. No shared mutable output names are used across configurations.

The worker records `cost_`, `n_iter_`, `epoch_costs_`, cluster sizes/shares, occupied count, and independent numeric squared-distance plus gamma-weighted categorical-mismatch contributions. Their sum must reconcile with estimator cost within `rel_tol=1e-6` and `abs_tol=1e-6` or the run fails output validation.

For installed `kmodes==0.12.2`, source inspection confirms the iteration rule stops if `moves == 0` or `ncost >= prior_cost`, otherwise continuing until `max_iter`. Public estimator attributes expose the epoch-cost trace and iteration count but not which of those stop conditions fired. The result therefore reports `converged: null`, distinguishes a stop before the iteration boundary from reaching the final permitted iteration (where exact trigger is unavailable), and never treats a zero process exit as evidence of model convergence.

## Resource and telemetry policy

- Per-run timeout: 1,800 seconds, passed to `supervise_process()`.
- Worker working-set cap: `min(6 GiB, 60% of physical RAM)`, passed to the helper's Windows PSAPI monitoring. Any observed exceedance, incomplete cap monitoring, launch failure, nonzero exit, timeout, or unresolved cleanup prevents final publication. Actual exit/cleanup status is retained; no exit code is invented.
- Pre-run system-memory gate: `GlobalMemoryStatusEx` must report at least 20% available physical RAM before starting. This check is a preflight only; the committed helper monitors the worker's working set, not system-wide available RAM throughout the fit. The runner does not claim continuous enforcement of the system-wide floor.
- Missing or failed telemetry with a configured cap remains incomplete and blocks publication. A worker that cannot be reaped remains explicitly unresolved. Output-writing failures leave staging artifacts for review and do not publish the final run directory.
- These limits follow the existing provisional P2-BENCH resource plan. Their use in a real pilot remains subject to separate approval and machine-capacity review.

## Synthetic validation evidence

`tests/general_clustering/test_p2_bench_runner.py` uses fabricated in-memory frames, temporary directories, fake telemetry, synthetic manifests/mappings, synthetic Parquet assignments and a fake estimator. It does not load project Parquet, project manifests, real category mappings, model artifacts, or the real worker estimator implementation. Tests cover the six-run config, approved sampling configuration and altered-setting rejection, explicit execution flag, split-scope restrictions, schema and category rejection, key exclusion, gamma validation/reference formula, output overwrite refusal, telemetry propagation and failures, non-convergence inference, cost reconciliation, runtime pins, resource-gate calculation, and independent parent validation of worker outputs.

`tests/general_clustering/test_p2_bench_process_telemetry.py` is the directly relevant previously established synthetic child-process and mocked-Windows-API suite.

Observed checks for this implementation and final pre-pilot hardening:

- Runner synthetic tests: **67 passed, 0 failed, 0 skipped**.
- Process telemetry tests: **32 passed, 0 failed, 0 skipped**.
- Parent CLI `--dry-run`: exit code 0; displayed the frozen policy (population 463,255; 20,000 rows; method `numpy_default_rng_choice_without_replacement_v1`; seed 20261120; PCG64; preserve order), `fit_calls: 0`, `sample_positions_generated: false`, and `execution_ready: false` with four execution/preflight blockers.
- The real K-Prototypes estimator `.fit()` / `.predict()` was not called. One fake estimator fit method ran only against a two-row fabricated frame.

### Final pre-pilot hardening evidence

- `_load_discovery_inputs()` now reads the actual P2-DV v2 manifest checksum map using the documented key `reports/discovery_category_mapping_v2.json`. It validates the SHA-256 syntax and exact file checksum before reading the mapping, and requires the manifest's Discovery-observed vocabulary provenance plus the v2 Discovery mapping identifier and `fit_split`.
- Before publication, the parent validates worker experiment/run/scope, frozen sampling fields, estimator parameters, gamma metadata and resolved value, feature schema, source manifest/input checksum, iteration and cost-trace consistency, cluster counts, cost decomposition, and nonempty required artifacts. Invalid results remain in their unique staging directory and are not published.
- The parent independently parses `prototypes.json` and checks exact schema, numeric/categorical prototype dimensions, finite numeric centroids, and categorical centroid membership in the verified Discovery vocabulary. It reads only the worker's run-specific assignment artifact to check exact column names, int64 types, 20,000-row count, label range/count consistency, unique positions, and exact equality with the shared ordered sample-position artifact. The parent never deserializes `model.joblib`; it checks its nonempty file SHA-256 against the worker result and writes that digest explicitly into the publication manifest and artifact inventory.
- The worker result now includes the Discovery mapping SHA-256. The parent obtains the authoritative mapping digest from the P2-DV manifest's `reports/discovery_category_mapping_v2.json` entry, verifies the mapping file against it, and requires the worker result to match. Missing, malformed, or mismatched digests prevent worker launch or publication as appropriate.
- New synthetic tests exercise valid publication; malformed prototype JSON and dimensions; missing/unexpected assignment columns, wrong dtype/count, invalid labels, duplicate and order-inconsistent positions; model checksum mismatch; worker-result run/sample/input/mapping checksum mismatch; missing mapping checksum; mapping provenance acceptance; required-artifact rejection; worker execution with a fake K-Prototypes class over a tiny in-memory frame; non-Discovery worker rejection before input access; estimator-parameter mismatch; cost-decomposition inconsistency; exact approved sample settings; altered-setting rejection; and one-time shared position-artifact creation/reuse. Synthetic sample position fixtures are fabricated; the approved Discovery sample was not drawn. The fake worker test intercepts the `kmodes.kprototypes` import; it does not call or import the real estimator implementation.
- Final regression additions explicitly reject a worker-result `mapping_sha256` mismatch, categorical-centroid dimension errors, and categorical centroid values outside the verified synthetic Discovery vocabulary. Each case verifies that artifacts remain in staging and the final run directory is absent.
- The approved sampling protocol and seed are recorded in `p2_pilot_sampling_methodology_decision_v1.md`; the actual sample-position vector remains ungenerated until a separately authorized pilot execution.
- The mapping-provenance tests use fabricated JSON and placeholder bytes in temporary directories. The synthetic worker and parent tests use fabricated frames, fake telemetry, temporary artifact files, and no project input paths.
- Final `git diff --check` and trailing-whitespace scan passed. No files were staged or committed, and pre-existing untracked files were preserved.

## Remaining decisions before a separately authorized pilot

1. Separately authorize actual pilot execution; sampling methodology approval alone does not authorize it.
2. During that separately authorized task, verify input manifest/data/mapping provenance, output destination absence, exact runtime packages, and resource availability/cap before launching a worker.
3. During separately authorized execution, generate the approved 20,000-position vector once, preserve its exact order, and persist it with its checksum; later configurations reuse that artifact. Dry-run does not create it.
4. Review the first run's actual telemetry and fit evidence before deciding whether to launch the remaining five runs. No automatic batch loop or tuning is implemented.

## Explicit stop statement

The runner implementation, sampling approval, and synthetic tests do not authorize or execute the controlled P2-PILOT. No actual 20,000-row sample was drawn, no pilot worker was launched, and no model fit on project data, prediction, optimization, gamma calculation from project data, Discovery data load, Validation/Holdout access, package installation, experimental-output artifact write, staging, or commit occurred. The fake estimator in the synthetic worker test was invoked only on a two-row fabricated frame; dry-run only prints its plan and does not write experiment outputs. Sampling configuration is approved; pilot execution remains separately unauthorized.
