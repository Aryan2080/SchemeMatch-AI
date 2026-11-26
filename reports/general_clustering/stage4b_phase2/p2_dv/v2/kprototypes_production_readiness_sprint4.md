# SchemeMatch Sprint 4 — Production Data and K-Prototypes Readiness Audit

**Audit date:** 2026-11-24
**Repository:** `D:\Unsupervised`
**Scope:** Read-only source, report, test-definition, configuration, and Parquet-footer metadata review. No project feature rows were loaded.

## 1. Executive decision

The published P2-DV v2 Discovery representation is **structurally compatible** with the existing K-Prototypes input validator: its footer declares the expected 11 features in order, numerical Arrow `double`/pandas `float64` fields, and nominal string categorical fields. Its 463,255-row count, separate key sidecar, Discovery vocabulary/scaler metadata, and exact membership relationship are supported by the Sprint 3B receipt and earlier P2-DV audit reports. This sprint did not inspect feature values; the value-level checks below are attributed to those existing reports.

Historical M2-F strict-token-validation lineage cannot be established. My decision is **`NOT_VERIFIED_BUT_ACCEPTABLE_FOR_NEW_CONTROLLED_REBUILD`**: existing source and synthetic evidence support future strict validation, while the historical artifacts remain unverified. For a first fit requiring defensible strict-token provenance, rebuild the relevant aggregation-to-CORE6/P2-DV chain into new, provenance-bound outputs before fitting. This does not retroactively certify prior artifacts.

The Stage 1B boundary is **`ACCEPTABLE_FOR_EXISTING_VERIFIED_ARTIFACT`**. Its builder can transiently materialize projected feature cells from non-requested records in bounded Arrow batches, but the inspected code discards unrequested records before converting their feature cells or applying transforms/scaling. The already published Discovery artifact does not require a Stage 1B rebuild for model-input compatibility. If a future rebuild must guarantee that non-Discovery feature bytes are never read/materialized, the current row layout is insufficient and needs a targeted physical split boundary.

No code-level K-Prototypes defect was found in static inspection. The outstanding gates are historical data lineage (if strict validation is required), current resource/output preflight, a valid sample-anchor receipt and operator confirmation, and separate authorization for the actual six-run execution. No fit or preflight was performed.

## 2. M2-F historical lineage decision

### Current implementation

- `src/schememmatch/io_utils.py::strict_numeric_series` (lines 552–611) preserves legitimate missing tokens and rejects malformed nonempty tokens, non-finite values, and booleans. `strict_numeric_frame_column` (lines 614 onward) binds traced validation to reader-issued frames/scopes.
- `scripts/execute_aggregations.py::phase_a_l2_to_parquet` validates the selected L2 tokens before writing (around lines 597–633). `phase_a_l2_derived` and `aggregation.py::derive_l2_features` validate the L2 fields used in derivation.
- Phase D source call sites use `strict_numeric_frame_column` in `aggregate_l5` (197–198), `aggregate_l6` (254–259), `aggregate_l7` (309–310), `aggregate_l8` (401–406), `aggregate_l9` (479–481), `aggregate_l10` (569–570), `aggregate_l11` (698–704), `aggregate_l12` (812–814), and `aggregate_l15` (917). The L6 scope is explicitly filtered to the L2 key set. Stage E records inherited validation status rather than claiming it re-parsed raw tokens.
- The current driver uses `_begin_stage` (359 onward), `_skip_if_exists` (556–590), `phase_d_aggregates` (762 onward), and `AggregationRunRecorder` to require provenance-aware cache validation and per-stage evidence on new runs. This is current source evidence, not proof of historical execution. The v4 source-consistency report identifies a remaining same-process limitation around the internal L6 derived-frame binding; normal `aggregate_l6` filtering is separately described as correct. Execution hashes remain best-effort disk observations, not proof of loaded code or consumed bytes.

### Historical evidence

The M2-F v2 audit records the historical Stage 2 run on 2026-11-08 and correction/promotion work through 2026-11-09. The Stage 2 report documents Phase D generation, but not the parser source revision, dirty state, run/source digest, strict-validation result, or per-stage output checksums. Its post-run amendment records an in-place L8/master patch without before/after hashes or a validation attestation. Later Stage 2.1/2.2 reports and promotion hashes establish some artifact identity, but do not bind the artifacts to M2-B.

Current strict-validation source is present in the worktree and has synthetic test evidence. The M2-F v4 report records a synthetic suite result; the v4 source-consistency investigation records 114 passed, 1 skipped, and two warnings for its run. Neither is historical production evidence. The old cache artifacts cannot be retroactively attested without contemporaneous run records, exact source identity, input/output hashes, and post-patch validation records; where those records were never retained, the historical claim is unrecoverable.

**Decision: `NOT_VERIFIED_BUT_ACCEPTABLE_FOR_NEW_CONTROLLED_REBUILD`.** A future controlled run can establish forward lineage using the current strict parser, validated stage/cache contracts, and new run-specific outputs. Legacy outputs without supported validation provenance must not be silently inherited as validated. This is a data-processing action requiring separate authorization. If a rebuilt master changes the pinned input identity in `build_numerical_matrices.py` (`MASTER_SHA`, line 45), that expected identity and output version must be explicitly updated for the new build; do not overwrite historical outputs.

## 3. Stage 1B data-access boundary

### Inspected behavior

- `build_numerical_matrices.py` reads the combined split manifest as a full table at line 122. It normalizes the key columns and computes split/eligibility masks at lines 124–141. It resolves ordered Discovery and Validation keys before reading master feature columns at lines 143–157.
- The master stream requests only the four keys and six CORE6 source columns, in batches of 65,536, into separate Discovery and Validation frames (`build_numerical_matrices.py:160–177`).
- `read_partitioned_keyed_parquet` iterates projected Arrow batches (`numerical_matrix_utils.py:112–122`). It checks a row’s key against the requested-key map and skips it at lines 123–127 before converting feature-array cells to Python values at line 132. Only requested Discovery/Validation rows are retained, in their requested order (`:134–147`).
- Thus non-requested feature cells can be resident transiently in the current Arrow batch. They do not enter retained frames, Discovery transforms, the Discovery-only RobustScaler fit, or output matrices through the inspected normal path. Validation values are intentionally retained/transformed separately; no Holdout matrix is written. The source docstring explicitly discloses the bounded-batch limitation.
- Synthetic source tests cover separate requested cohorts, sentinel exclusion, order, duplicate/missing keys, and Discovery-only scaler fitting (`tests/test_numerical_matrix_discovery_boundary.py::test_discovery_rows_are_filtered_and_returned_in_requested_order`, `test_duplicate_requested_or_source_keys_fail_closed`, `test_missing_requested_key_fails_closed`, `test_synthetic_split_assignments_select_only_requested_splits_in_source_order`, `test_discovery_scaler_uses_only_synthetic_discovery_values`). These are inspected test definitions, not rerun results.

**Conclusion: `ACCEPTABLE_FOR_EXISTING_VERIFIED_ARTIFACT`.** Sprint 3B now verifies the eligible Discovery keys equal CORE6 and P2-DV keys exactly, and the published P2-DV artifact has independent Discovery-only quality-report evidence. No rebuild is needed to fix the transient batch issue for this artifact. For a future strict no-read rebuild, the smallest adequate boundary is a physically Discovery-filtered/partitioned master input (or equivalent row-group partitioning) and an Arrow projection/filter that does not materialize other-population feature pages; merely discarding rows after `iter_batches` is not physical isolation. Also narrow the split-manifest read to the columns and partition required by that rebuild. No builder change is made in this sprint.

## 4. P2-DV v2 Discovery artifact readiness

### Independently inspected structural metadata

Only Parquet footer/schema metadata was inspected; no matrix rows or feature values were loaded.

| Artifact | Footer rows | Footer columns and types | pandas Parquet metadata |
|---|---:|---|---|
| `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet` | 463,255 | Six ordered numerical features are Arrow `double`, followed by `ownership_form`, `nic_section`, `b2i227`, `b2i222`, `b2i223` as Arrow `string` | Numerical fields `float64`; categorical fields `unicode` |
| `.../discovery_categorical_v2.parquet` | 463,255 | `establishment_key` plus the five categorical fields, all Arrow `string` | `unicode` |
| `.../discovery_keys_v2.parquet` | 463,255 | `establishment_key`, Arrow `string` | `unicode` |

The mixed artifact has exactly this source-defined order (`src/schememmatch/mixed_representation.py:30–48`):

1. `receipts_component_sum_rs__scaled`
2. `employment_total_headcount__scaled`
3. `tenure_under_current_owner_at_location__scaled`
4. `opex_total_rs__scaled`
5. `gross_value_added_market_rs__scaled`
6. `fixed_assets_owned_market_value_rs__scaled`
7. `ownership_form`
8. `nic_section`
9. `b2i227`
10. `b2i222`
11. `b2i223`

The categorical indices are `[6, 7, 8, 9, 10]`. Keys are outside the estimator frame and stored separately. All footer fields are marked nullable, which is structural metadata only; it does not prove row-level nulls are present or absent.

### Metadata and evidence classification

- **Independently verified here:** footer row counts, exact ordered names, Arrow types, and pandas dtype metadata for the three named Discovery artifacts. The mixed artifact has no key column, as expected.
- **Sprint 3B verified receipt:** eligible Discovery keys, CORE6 keys, and P2-DV sidecar sequence are exactly equal, unique and ordered; common digest `ab1031b9bdbac4e141b9b1c88bbf3c6f22843ade3550980e5ddce2a7cfddd7a1`. The worker intentionally does not load keys; it relies on the validated input manifest/checksum and the separately established sidecar lineage.
- **Manifest declaration:** `p2_dv_representation_manifest_v2.json` declares manifest ID `stage4b_p2_dv_representation_v2`, status `validated`, the Discovery CORE6 input and its hash, and output hashes. The declared mixed artifact SHA-256 is `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03`. This sprint did not recompute the hash because that would read feature bytes.
- **Metadata independently present:** the versioned Discovery category mapping declares `fit_split: DISCOVERY`; vocabulary entries exist for the five categorical fields (metadata cardinalities 6, 15, 2, 2, 2). `core6_scaler_params.json` declares `fit_cohort: CORE_6 Discovery`, `fit_cohort_size: 463255`, the six-feature order, and the 25th/75th percentile scaling metadata. The manifest records approved transformations and scaler reference.
- **Existing report claim, not repeated here:** `p2_dv_v2_independent_audit_v1.md` reports that the Discovery values passed `validate_mixed_frame`, numeric finiteness checks, categorical nonempty/string/vocabulary checks, and checksum/alignment checks. This sprint did not reproduce those row-value checks.

`validate_mixed_frame` requires exact columns/order, numeric `float64` and finite values, and nonempty string categories in the supplied mapping (`mixed_representation.py:219–264`). The P2-BENCH loader verifies the validated manifest, mixed-file hash, feature order, Discovery row count, mapping hash/identity, transformations, then reads the full Discovery mixed frame and invokes `validate_mixed_input` (`p2_bench.py:2495–2536`). That runtime check is a suitable pre-fit gate, but it was not executed in this audit.

**Artifact conclusion:** structurally compatible and membership-linked. Value-level readiness is supported by an existing Discovery-only audit report, not freshly revalidated here. There is no structural schema defect requiring a rebuild for K-Prototypes.

## 5. K-Prototypes implementation and frozen experiment

Static inspection found the intended implementation and no fit-path defect:

- `validate_mixed_input` rejects extra/key columns, incorrect feature order, and incorrect categorical indices; `prepare_estimator_input` returns exactly the 11 ordered features (`p2_bench.py:408–420`). The shared validator enforces finite float64 numerics and vocabulary membership for nominal strings.
- `calculate_gamma_reference` requires a finite float64 six-column numeric matrix and computes `0.5 * mean_j(std_j(Xnum))` with `ddof=0` (`p2_bench.py:1058–1070`). The worker computes this reference from the full Discovery numeric matrix, then fits on the configured sampled frame (`:2613–2624`). No project gamma was calculated here.
- `fit_kprototypes_component` enforces the frozen run values and calls `kmodes.kprototypes.KPrototypes.fit(..., categorical=[6,7,8,9,10])` (`p2_bench.py:1147–1223`). The synthetic test source includes real kmodes fits on fabricated rows (`test_kprototypes_synthetic_component.py::test_real_kprototypes_fits_all_six_configured_runs`); no test ran in this audit.
- `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json` still specifies Discovery scope, 20,000 rows, uniform no-replacement NumPy default RNG sampling, seed 20261120, PCG64, preserve order, one shared sample, and six runs crossing seeds 20261109/20261110 with gamma multipliers 0.5/1/2. Each run retains `k=4`, `init=Cao`, `n_init=1`, `n_jobs=1`, `max_iter=50`. `load_pilot_config`, `validate_sampling_frozen`, and the six-run coordinator enforce these values (`p2_bench.py:193–343, 360–373, 2346–2373`). No configuration was changed.
- `execute_six_run_experiment` requires all six runs, stages them under one experiment directory, audits all run manifests, and promotes only the complete directory (`p2_bench.py:2346–2485`). `main` rejects independent frozen `--run-id` execution and requires `--execute`, an anchor digest, and `in_memory` sample source (`:2674–2701`). The in-memory sample generator checks the frozen receipt/digest; workers confirm sample identity independently.
- Worker artifacts are defined as `model.joblib`, `prototypes.json`, `sample_assignments.parquet`, `worker_result.json`, and the worker confirmation (`p2_bench.py:2035–2040, 2639–2670`). Run and experiment manifests are written by the parent (`:2297–2327, 2448–2475`). Configured output root is `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs`; final experiment directory is formed as `<experiment_id>_six_run`. No destination existence/writability check was performed in this read-only audit.

The source allowlist now includes `src/schememmatch/p2_manifest_audit.py` (`p2_bench.py:75–78`), addressing the previously reported missing dependency. This static finding does not replace a fresh source-identity/preflight check. Operator approval is an explicit local interactive project-owner/operator attestation; it is not cryptographic or institutional identity authentication. A valid sample-anchor receipt and its expected digest remain mandatory execution inputs.

**Implementation conclusion:** source/configuration are ready for a fresh preflight. No project-data fit occurred, and this read-only authorization does not authorize a future fit.

## 6. Resource readiness

The older 2026-11-20 pilot pre-execution audit records 3.58 GiB available RAM and a 6 GiB worker cap, with no measured 20,000-row workload profile. A newer 2026-11-22 preflight report records 4,561,731,584 bytes available (27.15%), above the 20% floor, and commit utilization 85.17% (warning range, below the 90% hard stop). That report’s overall verdict was `PREFLIGHT BLOCKED` for source-identity coverage and output-parent readiness at that time. Subsequent source changes include the missing manifest-audit dependency, but there is no fresh full preflight in this audit. Both resource snapshots are historical and cannot establish current readiness.

The supervisor source/reports retain the 20% physical-memory floor, 85% commit warning, 90% hard stop, separate worker working-set cap up to 6 GiB, and 1,800-second timeout. No code-level telemetry defect is identified from the reviewed implementation/reports. Workload memory and runtime remain unknown; the worker loads all 463,255 mixed Discovery rows before selecting the 20,000-row fit sample and computes gamma over the full Discovery numeric matrix. A fresh preflight must establish current telemetry, environment, inputs/mapping/checksums, source identity, required anchor/approval records, and a collision-free writable output destination. It must also report the configured 6 GiB upper bound without treating it as proof of workload fit.

## 7. Final decision matrix

| Area | Status | Evidence | Remaining action |
|---|---|---|---|
| Discovery membership | **VERIFIED** | Sprint 3A/3B reports and receipt; eligible Discovery = CORE6 = P2-DV ordered sequences | None for current artifacts |
| M2-F historical lineage | **NOT_VERIFIED_BUT_ACCEPTABLE_FOR_NEW_CONTROLLED_REBUILD** | Historical run reports lack exact parser identity and validation attestation; L8/master patch was in-place; current strict source and synthetic evidence concern future execution | If strict lineage is a prerequisite, separately authorize a non-overwriting controlled rebuild of the required upstream lineage and regenerate downstream CORE6/P2-DV artifacts with current provenance records |
| Stage 1B access boundary | **ACCEPTABLE_FOR_EXISTING_VERIFIED_ARTIFACT** | Source selects requested keys before master streaming and filters before feature conversion; bounded Arrow batches can transiently contain non-requested cells | No change for current artifact. If a rebuild must guarantee no transient non-Discovery feature read, partition the source physically by split and narrow the split-manifest projection |
| P2-DV artifact contract | **STRUCTURALLY READY** | Current Parquet footer matches 11-feature contract; membership receipt; manifest/mapping/scaler metadata; existing audit reports value checks | No schema change. Fit-time loader still must pass hash and value validation |
| K-Prototypes implementation | **SOURCE-READY** | Existing kmodes fit path, frozen six-run configuration, Discovery scope, in-memory sampling and atomic experiment publication; synthetic tests are documented | Fresh preflight and separate execution authorization; satisfy anchor and local operator-confirmation gates |
| Resource readiness | **NOT CURRENTLY VERIFIED** | Latest recorded resource snapshot is 2026-11-22; overall preflight was blocked and is now stale | Fresh separately authorized preflight; no worker launch during preflight |
| First real K-Prototypes fit | **NOT EXECUTED / NOT AUTHORIZED BY THIS SPRINT** | This audit ran no estimator, coordinator, worker, or preflight | After resolving lineage choice and passing preflight, obtain separate explicit authorization for the exact six-run experiment |

## 8. Minimum remaining actions and next sprint

1. **Resolve the M2-F policy choice:** for strict data provenance, authorize a controlled new aggregation run into distinct destinations; do not reuse legacy artifacts as validated cache hits. Preserve all historical artifacts. Rebuild only the upstream artifacts needed for the CORE6 feature lineage, with stage attestations and hashes; then regenerate CORE6/P2-DV using versioned outputs and the correct master identity. If the project chooses to use the historical artifact with a disclosed lineage limitation instead, that is a separate project-owner risk acceptance, not a finding that historical validation was verified.
2. **Keep the existing Stage 1B artifact path:** no Stage 1B code change is needed merely to fit the already verified P2-DV Discovery representation. If rebuilding under a strict physical no-read boundary, authorize a narrow split-partitioned source/read-path change; do not broaden it into a general pipeline redesign.
3. **Run a fresh read-only preflight later:** use the intended `.venv_kprototypes` interpreter and check current resources, frozen dependencies, source bundle, Discovery manifest/mapping, output collision/writability, receipt anchor, and policy gates. The 2026-11-22 snapshot is not current evidence.
4. **Obtain separate execution authorization:** this Sprint 4 task is read-only. The actual six-run coordinator requires the exact frozen scope, a valid anchor digest, interactive project-owner/operator confirmation, supervised workers, and complete six-run publication. Its local approval is not a cryptographic signature.

No new architecture or K-Prototypes implementation is needed. The smallest next engineering action is a narrowly scoped M2-F controlled-rebuild implementation/execution plan only if the project requires strict numeric-token provenance before fitting; otherwise the remaining steps are preflight and separately authorized execution with explicit disclosure of historical lineage limits.

## 9. Methods, files reviewed, and preservation

Reviewed source: `src/schememmatch/io_utils.py`, `aggregation.py`, `aggregation_provenance.py`, `numerical_matrix_utils.py`, `mixed_representation.py`, `p2_bench.py`, `p2_manifest_audit.py`; `scripts/execute_aggregations.py`; `scripts/experiments/general_clustering/build_numerical_matrices.py`, `build_stage4b_p2_dv_representations.py`, `stage4b_p2_bench_worker.py`, `run_stage4b_p2_bench.py`, and `prepare_split.py`; the P2-PILOT JSON config; synthetic test source for numerical-matrix boundaries and K-Prototypes; P2-DV manifests/schema and Discovery-only mapping/scaler metadata; Sprint 3A/3B evidence; M2-F reports; Stage 2 reports; and P2-BENCH resource/readiness reports.

No tests were executed. No project module was imported for execution. Artifact inspection was limited to Parquet footer/schema/row-count metadata and existing manifest/sidecar metadata; no feature matrix values were loaded. No raw ASUSE, MASTER feature values, Validation/Holdout feature rows, sample positions, gamma, estimator, aggregation, preprocessing, worker, coordinator, benchmark, pilot, or fresh preflight was run.

Initial and final Git branch/HEAD: `master` / `ff3c0fa455ef82cc821d4e6da31024228e65464b`. The pre-existing tracked modifications were the six paths listed by the initial `git status --short`; pre-existing untracked files and directories, including the existing untracked `v2/` report directory, remain preserved. This report is the only file created by Sprint 4. No source, test, configuration, dependency, data, or existing report was modified. Nothing was staged or committed.
