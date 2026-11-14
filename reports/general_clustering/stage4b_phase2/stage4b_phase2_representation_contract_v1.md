# P2-REP — Mixed-Data Representation Contract

**Status:** Implemented and synthetically tested. This authorizes no data access, matrix construction, or model fitting beyond the code-only P2-REP scope.

## Implementation

Reusable implementation: `src/schememmatch/mixed_representation.py`.

Public schema constants include `SCHEMA_ID`, `SCHEMA_VERSION`, `NUMERICAL_FEATURES`, `CATEGORICAL_FEATURES`, `FEATURE_ORDER`, `CATEGORICAL_INDICES`, transformation/scaler/category-map metadata IDs, and exclusions. `schema_definition()` returns a fresh JSON-serializable definition; `serialize_schema()` emits deterministic compact JSON.

Public validation interfaces:

- `validate_schema(schema=None)` enforces exact schema fields and values.
- `validate_categorical_indices(indices)` requires exactly `[6, 7, 8, 9, 10]`.
- `validate_category_mapping(mapping)` requires one explicit, non-empty, duplicate-free string vocabulary per categorical feature. Callers must source it from the approved Phase 1 mapping; the module does not load or invent category meanings.
- `validate_mixed_frame(frame, category_mapping, categorical_indices=...)` requires exact column order, float64 finite numeric columns, string-valued nominal columns, no missing/empty/unknown category values, and no extra columns. It never coerces or modifies input.
- `validate_transformation_metadata(metadata)` checks the Stage 1B CORE6 transformation/scaler references, numeric order, approved transformation names, frozen Discovery median/IQR scaler declaration, and signed-log GVA assertion. It only validates metadata; it does not load or apply a scaler.
- `validate_key_alignment(expected_keys, representation_keys, representation, require_same_order=True)` checks missing/duplicate keys, expected versus representation sidecar membership, row count against the mixed representation, and row order. The caller supplies all keys; only synthetic keys were used in this test phase.

  Keys must be exact non-empty strings; whitespace-only strings and non-string values are rejected without coercion. `require_same_order` accepts only actual Boolean values (`True` or `False`).

Invalid values raise `RepresentationContractError` with field/row context. The categorical vocabulary is supplied explicitly and checked by exact string membership. Numeric-looking codes such as `"1"` and `"2"` remain strings. There is no ordinal encoding, category pooling, imputation, matrix generation, or estimator call in the module.

Schema configuration: `configs/general_clustering/stage4b_phase2/mixed_schema_v1.json`. It stores the exact ordered schema, dtypes, categorical indices, metadata references, constraints, and explicit exclusions. It contains no category distribution, real row count, establishment identifier, or dataset-derived value. A code-only check confirmed the JSON definition matches `schema_definition()`.

## Synthetic test execution

The initial P2-REP run recorded 29 passing cases; the scalar/mapping/empty-frame remediation run recorded 48. The latest key-alignment remediation run collected 71 cases and passed all 71 (0 failed, 0 skipped). The expanded suite also covers exact-string keys and strict Boolean order-control validation; see `stage4b_phase2_key_alignment_remediation_v1.md` for the latest command and captured result paths.

Dedicated tests: `tests/general_clustering/test_stage4b_phase2_representation_contract.py`. All categories, numeric values, keys, and row-count stand-ins are fabricated in memory.

Command:

```text
.venv_kprototypes\Scripts\python.exe -m pytest --noconftest -p no:cacheprovider -v --tb=short --basetemp .tmp\p2rep\pytest_tmp_final2 tests/general_clustering/test_stage4b_phase2_representation_contract.py
```

Environment: Python 3.11.9, pytest 8.3.3, `.venv_kprototypes`. Pytest plugin autoload and conftest loading were disabled; only the dedicated file was selected. **Initial run: exit code 0; 29 passed, 0 failed, 0 skipped** (pytest-reported duration 0.88 seconds). The latest remediation run used the same environment and collection isolation and reports 48 passed, 0 failed, 0 skipped, exit code 0 (1.22 seconds). Its stdout, stderr, and exit code are captured at `.tmp/p2rep/pytest_remediation_stdout.txt`, `.tmp/p2rep/pytest_remediation_stderr.txt`, and `.tmp/p2rep/pytest_remediation_exit_code.txt`. The initial named output remains at `.tmp/p2rep/pytest_final_stdout.txt`; stderr is `.tmp/p2rep/pytest_final_stderr.txt`.

| Test | Result |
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

## Limitations and boundaries

- The module validates a caller-supplied mapping but does not contain or load real Phase 1 row-level categories. Supplying an incorrect authoritative mapping is outside this validator; the mapping provenance ID is a metadata contract, not a cryptographic verification.
- This is a representation contract only. It does not build or transform project data, calculate gamma, or call `KPrototypes.fit`, `fit_predict`, or `predict`.
- Only P2-REP was authorized. Discovery/Validation data access, mixed-matrix generation, P2-BENCH, pilot/full fits, baseline artifact access, and Validation evaluation require separate approval.
- No packages were installed, removed, or upgraded. Existing project modifications and untracked files were preserved; no files were staged or committed.
