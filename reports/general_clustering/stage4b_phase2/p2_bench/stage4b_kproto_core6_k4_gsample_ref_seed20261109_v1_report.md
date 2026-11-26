# P2-BENCH 10,000-Record Discovery K-Prototypes Benchmark

**Outcome: PASS WITH TELEMETRY LIMITATION — one authorized fit completed and its outputs validated; per-process peak RSS and the supervisor exit code were unavailable.**

## Configuration

- Experiment ID: `stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1`.
- Input: `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet`; source manifest `stage4b_p2_dv_representation_v2`.
- Population: Discovery only; 10,000 records sampled without replacement.
- Sampling: NumPy `default_rng` PCG64 `choice`, seed 20261109; returned sample order preserved.
- Gamma: `0.46355323142314858`. Formula: `0.5 × mean(std)` over the six numerical columns of this deterministic sample, using NumPy population standard deviation (`ddof=0`).
- Estimator: `KPrototypes(n_clusters=4, init='Cao', n_init=1, n_jobs=1, max_iter=10, random_state=20261109, gamma=resolved gamma)`.
- Categorical indices: `[6, 7, 8, 9, 10]`.
- Estimator fit calls: 1.

## Results

- Fit wall time: 11.517 seconds; parent-observed process duration: 24.220 seconds.
- Process supervisor exit status was unavailable (`null`); the runner recorded a validated completed result with exactly one fit call, and no resource-stop reason was recorded.
- Peak process working set: not reliably measurable (Windows process counter returned an implausible value); no peak RSS claim is made.
- Minimum available physical memory during monitoring: 3,939,680,256 bytes (23.4% of total).
- Final objective cost: 33544.8912822.
- Iterations: 10 of maximum 10; iteration-limit indicator: True.
- Cluster membership counts: cluster 0 = 571, cluster 1 = 4424, cluster 2 = 2948, cluster 3 = 2057.
- Empty clusters: []; all four populated: True.
- Clusters below 0.5% (50 records): []; below 500 records: [].
- Largest-to-smallest cluster-size ratio: 7.747810858143608.
- Warnings: none captured.
- Termination note: iteration ceiling reached (or stopped on final permitted iteration).
- Estimator warnings: none captured.

## Interpretation

This single Cao initialization establishes feasibility and records the behavior of this one 10,000-record run. It does not establish global optimality or seed stability, and it does not identify an optimal gamma. No silhouette or additional evaluation metric was calculated. The methodology's small-cluster thresholds are reported without altering the partition. A larger pilot requires separate authorization.

## Reproducibility and artifacts

Environment versions, input hash, source hashes, schema hash, sample method, and resolved gamma are recorded in the configuration JSON. Result metadata and output checksums are in the manifest JSON. The sample assignment Parquet contains sample row positions and labels only; it contains no establishment keys.

### Data artifacts

- `data/processed/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_model.joblib`
- `data/processed/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_sample_assignments.parquet` (sample row positions and labels; no keys)
- `data/processed/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_prototypes.json`

### Report artifacts

- `reports/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_config.json`
- `reports/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_result.json`
- `reports/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_manifest.json`
- `reports/general_clustering/stage4b_phase2/p2_bench/stage4b_kproto_core6_k4_gsample_ref_seed20261109_v1_report.md`
- `reports/general_clustering/stage4b_phase2/p2_bench/execution_stdout.log`
- `reports/general_clustering/stage4b_phase2/p2_bench/execution_stderr.log`
- `reports/general_clustering/stage4b_phase2/p2_bench/resource_monitor.json`

## Access boundary

Only the approved Discovery mixed representation was loaded. Validation and Holdout features, keys, and assignments were not accessed for this benchmark. No second fit, prediction, gamma tuning, or optimization was performed.
