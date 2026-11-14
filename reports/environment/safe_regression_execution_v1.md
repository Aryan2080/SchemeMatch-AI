# Safe Regression Subset Execution v1

**Status:** COMPLETE. Tests were selected individually from the reviewed allowlist and run serially, one fresh subprocess per node ID, using `.venv_regression\Scripts\python.exe`.

## Results

- Allowlisted functions: 35 unique.
- Attempted: 35.
- PASS: 35.
- FAIL: 0.
- BLOCKED: 0.
- NOT EXECUTED: 0.

Plugin autoload, conftest loading, and pytest cache provider were disabled. Each subprocess used an isolated temporary directory. Complete stdout/stderr are saved per test under `.tmp/safe_regression/logs/`; the CSV records paths, exact node IDs, exit codes, counts, duration, result, and error summary. No excluded tests were selected.

## Per-test results

| # | Result | Exit | Duration (s) | Pytest node ID |
|---:|---|---:|---:|---|
| 1 | PASS | 0 | 4.350472 | `tests/test_clustering_synthetic.py::test_nmi_identical_labels` |
| 2 | PASS | 0 | 1.064716 | `tests/test_clustering_synthetic.py::test_ari_identical_labels` |
| 3 | PASS | 0 | 1.414040 | `tests/test_clustering_synthetic.py::test_ari_random_labels_near_zero` |
| 4 | PASS | 0 | 1.542493 | `tests/test_clustering_synthetic.py::test_cramers_v_perfect_association` |
| 5 | PASS | 0 | 3.828995 | `tests/test_fi_option_b_c_refinement.py::test_pb_02_w2_total_weight_is_6_1463` |
| 6 | PASS | 0 | 3.137350 | `tests/test_fi_option_c_policy_a.py::test_policy_01_constants_and_registry_present` |
| 7 | PASS | 0 | 2.700532 | `tests/test_fi_option_c_policy_a.py::test_policy_02_default_is_policy_A` |
| 8 | PASS | 0 | 2.728643 | `tests/test_fi_option_c_policy_a.py::test_policy_03_policy_B_historical_uses_half_range` |
| 9 | PASS | 0 | 2.915524 | `tests/test_fi_option_c_policy_a.py::test_policy_04_invalid_policy_raises_valueerror` |
| 10 | PASS | 0 | 2.921335 | `tests/test_fi_option_c_policy_a.py::test_policy_05_zero_range_feature_is_zero_variance` |
| 11 | PASS | 0 | 2.732070 | `tests/test_fi_option_c_policy_a.py::test_policy_06_iqr_positive_uses_iqr_x_1_5_regardless_of_policy` |
| 12 | PASS | 0 | 3.036107 | `tests/test_fi_option_c_policy_a.py::test_policy_07_policy_A_dissimilarities_on_lsc_match_standard_gower` |
| 13 | PASS | 0 | 2.648167 | `tests/test_fi_option_c_policy_a.py::test_policy_08_policy_B_dissimilarities_cap_at_1` |
| 14 | PASS | 0 | 2.789742 | `tests/test_fi_option_c_policy_a.py::test_policy_09_policy_B_historical_name_preserved_for_reproducibility` |
| 15 | PASS | 0 | 2.842158 | `tests/test_general_clustering_matrices.py::test_signed_log1p_01_zero_maps_to_zero` |
| 16 | PASS | 0 | 2.632019 | `tests/test_general_clustering_matrices.py::test_signed_log1p_02_preserves_sign` |
| 17 | PASS | 0 | 2.517653 | `tests/test_general_clustering_matrices.py::test_signed_log1p_03_monotone_increasing` |
| 18 | PASS | 0 | 2.585258 | `tests/test_general_clustering_split.py::test_cfg_01_config_contains_source_sha` |
| 19 | PASS | 0 | 2.620483 | `tests/test_general_clustering_split.py::test_cfg_02_config_seed_is_20261111` |
| 20 | PASS | 0 | 2.476283 | `tests/test_general_clustering_split.py::test_cfg_03_config_proportions` |
| 21 | PASS | 0 | 2.643869 | `tests/test_general_clustering_split.py::test_cfg_04_config_records_manifest_sha` |
| 22 | PASS | 0 | 2.944660 | `tests/test_general_clustering_split.py::test_cfg_05_config_records_signed_log1p_convention` |
| 23 | PASS | 0 | 1.338985 | `tests/test_optimization/test_objective.py::test_sse_hand_computed_tiny` |
| 24 | PASS | 0 | 1.160748 | `tests/test_optimization/test_objective.py::test_sse_tiny_with_empty_cluster_is_penalised` |
| 25 | PASS | 0 | 1.251622 | `tests/test_optimization/test_objective.py::test_sse_matches_full_broadcast` |
| 26 | PASS | 0 | 1.364305 | `tests/test_optimization/test_objective.py::test_sse_chunk_independence` |
| 27 | PASS | 0 | 1.419174 | `tests/test_optimization/test_objective.py::test_empty_cluster_penalised` |
| 28 | PASS | 0 | 1.176768 | `tests/test_optimization/test_objective.py::test_assignment_distances_shape_and_consistency` |
| 29 | PASS | 0 | 1.160883 | `tests/test_optimization/test_objective.py::test_nonfinite_centroids_return_inf` |
| 30 | PASS | 0 | 2.700569 | `tests/test_optimization/test_stage4a_tpe.py::test_tpe_objective_has_no_validation_or_holdout_access` |
| 31 | PASS | 0 | 2.519141 | `tests/test_stage4_preprocessing.py::test_s4p2_12_nic_section_crosswalk_sanity` |
| 32 | PASS | 0 | 2.831281 | `tests/test_stage4_preprocessing.py::test_s4p2_u01_log1p_refuses_negatives` |
| 33 | PASS | 0 | 2.658308 | `tests/test_stage4_preprocessing.py::test_s4p2_u02_signed_log1p_preserves_sign` |
| 34 | PASS | 0 | 2.537123 | `tests/test_stage4_preprocessing.py::test_s4p2_u03_onehot_nan_becomes_all_zero` |
| 35 | PASS | 0 | 1.370094 | `tests/test_stage4b_categorical_audit.py::test_raw_csv_scan_retains_only_approved_source_cells` |

## Restrictions and scope

Only the 35 unique functions in `safe_regression_test_allowlist_v1.csv` were individually selected. No whole test file or full suite was run. Holdout data, canonical master data, split manifests, and protected experiment artefacts were not intentionally accessed. No model fitting, clustering, optimization, refinement, training, matrix generation, or Stage 4B Phase 2 work was performed.

Detailed machine-readable results: `safe_regression_execution_results_v1.csv`; summary: `safe_regression_execution_summary_v1.json`.
