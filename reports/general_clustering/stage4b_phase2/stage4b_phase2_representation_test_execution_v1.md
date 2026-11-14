# P2-REP Synthetic Test Execution Record

**Result: PASS**
**Test file:** `tests/general_clustering/test_stage4b_phase2_representation_contract.py`
**Environment:** `.venv_kprototypes\Scripts\python.exe` — Python 3.11.9, pytest 8.3.3.
**Exit code:** 0. **Passed:** 29. **Failed:** 0. **Skipped:** 0.
**Pytest duration:** 0.88 seconds (pytest summary).

## Command

```text
.venv_kprototypes\Scripts\python.exe -m pytest --noconftest -p no:cacheprovider -v --tb=short --basetemp .tmp\p2rep\pytest_tmp_final2 tests/general_clustering/test_stage4b_phase2_representation_contract.py
```

Plugin autoload and conftest loading were disabled. Exactly one test file was selected. Full named stdout and stderr were captured under `.tmp/p2rep/pytest_final_stdout.txt` and `.tmp/p2rep/pytest_final_stderr.txt` respectively. The stdout contains the pytest environment banner, each node ID and individual outcome, and the final test summary.

## Individual outcomes

| Test case | Result |
|---|---|
| `test_correct_schema_and_synthetic_frame_are_accepted` | PASS |
| `test_incorrect_feature_order_is_rejected` | PASS |
| `test_missing_feature_is_rejected` | PASS |
| `test_additional_feature_is_rejected` | PASS |
| `test_incorrect_categorical_indices_are_rejected` | PASS |
| `test_nonfinite_numeric_values_are_rejected[nan]` | PASS |
| `test_nonfinite_numeric_values_are_rejected[inf]` | PASS |
| `test_nonfinite_numeric_values_are_rejected[-inf]` | PASS |
| `test_missing_categorical_values_are_rejected[None]` | PASS |
| `test_missing_categorical_values_are_rejected[bad_value1]` | PASS |
| `test_missing_categorical_values_are_rejected[nan]` | PASS |
| `test_empty_categorical_values_are_rejected[]` | PASS |
| `test_empty_categorical_values_are_rejected[   ]` | PASS |
| `test_numeric_looking_category_codes_remain_nominal_strings` | PASS |
| `test_unknown_validation_category_is_rejected` | PASS |
| `test_category_mapping_rejects_duplicate_levels` | PASS |
| `test_category_mapping_rejects_missing_or_numeric_levels[None]` | PASS |
| `test_category_mapping_rejects_missing_or_numeric_levels[1]` | PASS |
| `test_duplicate_synthetic_keys_are_rejected` | PASS |
| `test_missing_synthetic_key_value_is_rejected` | PASS |
| `test_missing_synthetic_keys_are_reported` | PASS |
| `test_additional_synthetic_keys_are_reported` | PASS |
| `test_synthetic_key_sidecar_row_count_must_match_representation` | PASS |
| `test_synthetic_key_order_is_preserved_by_default` | PASS |
| `test_incorrect_transformation_metadata_is_rejected` | PASS |
| `test_incorrect_signed_log_gva_metadata_is_rejected` | PASS |
| `test_incorrect_numerical_feature_order_is_rejected` | PASS |
| `test_valid_synthetic_transformation_metadata_is_accepted` | PASS |
| `test_schema_serialization_is_deterministic_and_contains_no_data_values` | PASS |

All fixtures used fabricated in-memory feature values and synthetic keys. No project data, matrices, manifests, category distributions, models, or protected artifacts were read. No estimator fit/predict operation was called. No dependency installation or upgrade was performed.
