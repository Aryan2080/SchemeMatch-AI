# P2-BENCH Independent Artifact Audit v1

## Audit scope

Read-only audit of experiment `stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1`. Read the P2-BENCH output files, approved Discovery mixed input, P2-DV v2 manifest, and approved methodology/experiment matrix/resource plan. The model `.joblib` was not deserialized; it was only existence/SHA checked. No Validation/Holdout data, raw CSV, split manifest, fitting, prediction, optimization, or benchmark rerun was performed.

Independent measurements are marked as such; saved report/config/manifest metadata are described as recorded metadata.

## Artifact inventory

- Data: `stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_model.joblib`, `stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_sample_assignments.parquet`, `stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_prototypes.json`.
- Reports/config: `stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_config.json`, `stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_result.json`, `stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_manifest.json`, `stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_report.md`, `execution_stdout.log`, `execution_stderr.log`, `resource_monitor.json`.
- Independently observed: 3/3 data artifacts and 7/7 expected report/config artifacts existed before this audit; no unexpected benchmark output files were present. This audit report is an additional audit deliverable, not a benchmark output.

## Configuration and methodology

Configuration records sample size=10000, seed=20261109, NumPy default_rng PCG64 choice without replacement with returned order preserved. Estimator: `kmodes.kprototypes.KPrototypes`, k=4, init=Cao, n_init=1, n_jobs=1, max_iter=10, random_state=20261109. Categorical indices=[6, 7, 8, 9, 10]. Gamma=0.46355323142314858; formula `0.5 * mean(std(sample Discovery numeric columns))`; convention `NumPy population standard deviation, ddof=0`.

Independent recomputation on the prescribed 10,000 ordered Discovery sample yielded gamma=0.46355323142314858. Methodology reference defines gamma_ref as 0.5 times the mean of the six Discovery scaled-feature population standard deviations. The experiment matrix/resource plan were read and checked against the single 10k k=4 benchmark and resource limits.

## Deterministic sample-position verification

Discovery mixed input rows=463255. Independent RNG regenerated 10000 unique positions, all within [0,463254]. Saved assignment position column=`sample_row_position`; exact ordered sequence equality=True. Assignment artifact columns are `['sample_row_position', 'cluster_label']`; config says sample keys exported=False. No establishment keys are stored in that artifact.

## Cluster assignment audit

Independent counts from saved labels: `{"0": 571, "1": 4424, "2": 2948, "3": 2057}`; total=10000, distinct labels=4, no missing labels=True. Min=571; max=4424; largest/smallest=7.7478108581436.

## Prototype, objective and iteration metadata

Prototype JSON records 4 prototypes in cluster order [0, 1, 2, 3], each with six named numerical and five named categorical dimensions. Feature names agree with config; prototype IDs match assignment labels. Recorded objective=33544.89128217021062; result and manifest agree; benchmark report rounds it to 33544.8912822. Recorded iterations=10, max_iter=10, iteration_limit_reached=True. The iteration ceiling was reached; this is not evidence of convergence.

## Resource and termination telemetry

Recorded fit time=11.517265700000s (report rounds to 11.517s); parent-observed duration=24.2202645s (report rounds to 24.220s). Supervisor exit code=None; peak process working set/RSS=None; minimum available physical memory=3,939,680,256 bytes of 16,803,053,568 (23.4462%, report rounds to 23.4%). No stop reason or estimator warnings are recorded. Available physical memory is distinct from process RSS; because RSS and exit status are unavailable, per-process cap compliance is unverified. No RSS estimate is made.

## Manifest and checksums

Manifest ID=stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_manifest; experiment ID=stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1; status=completed_and_validated; source manifest ID=stage4b_p2_dv_representation_v2; fit calls=1. It has no Validation or Holdout artifact/identifier references. The model was not deserialized.

Independently SHA-256 checked all 8 manifest-listed files: 8 matched; 0 mismatched. The input Discovery Parquet SHA and P2-DV manifest SHA also match config references. Manifest checksum coverage omits `stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_report.md` (and, as expected, does not self-hash the manifest); the report checksum omission is a provenance coverage gap.

## Check-by-check findings

- PASS ? Expected data inventory: actual=['stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_model.joblib', 'stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_prototypes.json', 'stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_sample_assignments.parquet']
- PASS ? Expected report inventory before audit report: actual=['execution_stderr.log', 'execution_stdout.log', 'resource_monitor.json', 'stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_config.json', 'stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_manifest.json', 'stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_report.md', 'stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_result.json']
- PASS ? Data file present: stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_model.joblib: 22551
- PASS ? Data file present: stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_sample_assignments.parquet: 55544
- PASS ? Data file present: stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_prototypes.json: 2961
- PASS ? Report file present: stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_config.json: 3931
- PASS ? Report file present: stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_result.json: 2017
- PASS ? Report file present: stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_manifest.json: 4842
- PASS ? Report file present: stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_report.md: 4319
- PASS ? Report file present: execution_stdout.log: 259
- PASS ? Report file present: execution_stderr.log: 0
- PASS ? Report file present: resource_monitor.json: 775
- PASS ? Experiment/config identity: config=stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1; manifest=stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_manifest
- PASS ? Sample procedure: {"bit_generator": "PCG64", "method": "numpy.random.default_rng(20261109).choice(n, size=10000, replace=False); preserve returned order", "seed": 20261109, "size": 10000}
- PASS ? Estimator settings: {"class": "kmodes.kprototypes.KPrototypes", "init": "Cao", "max_iter": 10, "n_clusters": 4, "n_init": 1, "n_jobs": 1, "random_state": 20261109, "verbose": 0}
- PASS ? Gamma configuration: {"formula": "0.5 * mean(std(sample Discovery numeric columns))", "numeric_population_std_by_feature": {"employment_total_headcount__scaled": 1.0699616389698157, "fixed_assets_owned_market_value_rs__scaled": 0.8587578413474654, "gross_value_added_market_rs__scaled": 0.909827450482837, "opex_total_rs__scaled": 0.7948042823904117, "receipts_component_sum_rs__scaled": 1.1247935769856636, "tenure_under_current_owner_at_location__scaled": 0.8044939869015904}, "reference_population": "deterministic 10,000-row Discovery benchmark sample only", "resolved_value": 0.4635532314231486, "sample_rows": 10000, "std_convention": "NumPy population standard deviation, ddof=0"}
- PASS ? Methodology gamma definition: approved definition uses mean of scaled numeric feature stds and population convention
- PASS ? Benchmark matrix agreement: the P2-BENCH row specifies a deterministic 10,000-row Discovery subset, k=4, gamma_ref, Cao, seed 20261109, and max_iter<=10; the row was marked proposed in the design matrix, with execution subsequently authorized separately.
- PASS ? Resource plan inspected: documented cap/floor/time stop criteria
- PASS ? Discovery input schema: columns=['receipts_component_sum_rs__scaled', 'employment_total_headcount__scaled', 'tenure_under_current_owner_at_location__scaled', 'opex_total_rs__scaled', 'gross_value_added_market_rs__scaled', 'fixed_assets_owned_market_value_rs__scaled', 'ownership_form', 'nic_section', 'b2i227', 'b2i222', 'b2i223']; categorical_indices=[6, 7, 8, 9, 10]
- PASS ? P2-DV manifest reference: bench source=stage4b_p2_dv_representation_v2; dv status=validated
- PASS ? Discovery input checksum: sha256=91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03
- PASS ? P2-DV manifest checksum: sha256=eade80ba385c6b09e3592e4357b40d814a3ef1931d6823e0879bff7cca6b0e1d
- PASS ? Sample positions: rows=10000; unique=10000; min=8; max=463237; exact_order=True
- PASS ? Assignments have no keys: ['sample_row_position', 'cluster_label']
- PASS ? Gamma reproduced from sample: calculated=0.46355323142314858; configured=0.46355323142314858; ddof=0
- PASS ? Assignment counts: counts={'0': 571, '1': 4424, '2': 2948, '3': 2057}; sum=10000
- PASS ? Cluster size ratio: min=571; max=4424; ratio=7.7478108581436
- PASS ? Prototype count/dimensions: count=4; ids=[0, 1, 2, 3]; dimensions=[(6, 5), (6, 5), (6, 5), (6, 5)]
- PASS ? Prototype feature names/order: numerical and categorical dictionary keys match configured feature orders
- PASS ? Prototype IDs follow assignment labels: prototype IDs [0, 1, 2, 3] match assignment labels [0, 1, 2, 3] after comparing values as integers.
- PASS ? Result/manifest objective agreement: cost=33544.89128217021; manifest=33544.89128217021
- PASS ? Iteration metadata agreement: iterations=10; max=10; limit=True
- PASS ? No convergence claim: report does not claim convergence
- PASS ? Fit duration agreement: 11.51726570000028 seconds
- PASS ? Parent duration agreement: 24.2202645 seconds
- PASS ? Exit status unavailable/null: null in monitor and result
- PASS ? Peak RSS unavailable: null; no RSS estimate substituted
- PASS ? Memory availability telemetry: min=3939680256; total=16803053568; percent=23.4462%
- PASS ? No stop reason or warnings: stopped_reason=None; warnings=[]; stderr_bytes=0
- PASS ? Memory cap interpretation: RSS cap recorded; actual process RSS unavailable, so compliance is unverified
- PASS ? Manifest-listed checksums: [{"path": "data/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_model.joblib", "match": true}, {"path": "data/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_sample_assignments.parquet", "match": true}, {"path": "data/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_prototypes.json", "match": true}, {"path": "reports/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_config.json", "match": true}, {"path": "reports/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_result.json", "match": true}, {"path": "reports/execution_stdout.log", "match": true}, {"path": "reports/execution_stderr.log", "match": true}, {"path": "reports/resource_monitor.json", "match": true}]
- ISSUE ? Generated output checksum coverage: the manifest omits the generated benchmark narrative report checksum; its own manifest checksum is naturally not self-listed. This is a provenance coverage gap.
- PASS ? No Validation/Holdout identifiers in manifest: manifest contains no Validation/Holdout references
- PASS ? Manifest identity/status/fit count: id=stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_manifest; status=completed_and_validated; fit_calls=1

## Overall conclusion

**PARTIAL** ? 44/45 checks passed. Sampling, gamma, assignment counts, prototypes, objective/iteration metadata and all eight manifest-listed checksums were independently verified. One issue remains: the generated benchmark report is not checksum-listed. Process RSS and supervisor exit status are unavailable. Do not interpret this audit as evidence of convergence or per-process memory-cap compliance.

