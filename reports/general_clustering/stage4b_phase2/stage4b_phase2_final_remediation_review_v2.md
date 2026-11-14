# Stage 4B P2-REP Final Remediation Review v2

**Review type:** Fresh, read-only static review. No tests were rerun. The latest recorded 73-test result and its captured output were inspected.

## Key-alignment findings

### Duplicate expected keys

- **Finding:** Expected-side duplicates must be rejected independently from representation-side duplicates.
- **Implementation location:** `src/schememmatch/mixed_representation.py`, `validate_key_alignment()`. It iterates over `(expected_keys, left)` and `(representation_keys, right)` separately and checks each list's unique count against its length.
- **Relevant test:** `test_duplicate_expected_keys_are_rejected_independently` uses duplicate expected values `A002` with unique representation keys `A001`, `A002`, `A003`. Its assertion requires `expected_keys: duplicate keys`.
- **Review outcome:** **PASS.** The expected-side duplicate fails before any cross-set or row comparison, and the error identifies the collection.
- **Residual risk:** None for the supported exact-string inputs.

### Duplicate representation keys

- **Finding:** The earlier shared-input test did not reach representation-side duplicate validation because expected-side validation failed first.
- **Implementation location:** The second iteration of the distinct collection-validation loop in `validate_key_alignment()` checks `representation_keys` independently.
- **Relevant test:** `test_duplicate_representation_keys_are_rejected_independently` has unique expected values `A001`, `A002`, `A003`, and duplicate representation values `A002`. It asserts `representation_keys: duplicate keys`.
- **Review outcome:** **PASS.** Expected-key validation cannot mask this case; the test proves the representation-side branch and its diagnostic.
- **Residual risk:** None for the supported exact-string inputs.

### Exact-string key validation and preservation

- **Finding:** Both key collections must reject bool/int/float/null/other non-strings and blank strings, without coercion or normalization.
- **Implementation location:** `validate_key_alignment()` applies `type(key) is str` and a non-whitespace predicate to each element of each list before set comparisons. `key.strip()` is used only to test emptiness; the original values are not reassigned or changed.
- **Relevant tests:** `test_expected_keys_must_be_non_empty_strings`; `test_representation_keys_must_be_non_empty_strings`; `test_missing_synthetic_key_value_is_rejected`; `test_valid_exact_string_composite_keys_are_accepted`.
- **Review outcome:** **PASS.** Both inputs are tested independently with booleans, integers, floats, `None`, NaN, empty strings, and whitespace-only strings. Fabricated composite strings are accepted unchanged.
- **Residual risk:** The function materializes input iterables, so callers should supply finite, stable key sequences. It does not validate upstream composite-key component or delimiter syntax.

### Strict Boolean order control and retained membership checks

- **Finding:** `require_same_order` must accept only Boolean values; disabling order must not disable other alignment checks.
- **Implementation location:** The first validation in `validate_key_alignment()` requires `type(require_same_order) is bool`. Duplicate checks, set membership differences, sidecar/frame row count, and expected/actual row count are all evaluated before the final conditional list-order check.
- **Relevant tests:** `test_require_same_order_rejects_non_boolean_values`; `test_require_same_order_accepts_true_and_false`; `test_synthetic_key_order_is_preserved_by_default`; plus `test_duplicate_expected_keys_are_rejected_independently`, `test_duplicate_representation_keys_are_rejected_independently`, `test_missing_synthetic_keys_are_reported`, `test_additional_synthetic_keys_are_reported`, and `test_synthetic_key_sidecar_row_count_must_match_representation`.
- **Review outcome:** **PASS.** Actual `True` and `False` are accepted; `0`, `1`, `None`, and string values are rejected before key comparison. With `False`, reordered keys pass only after membership and length checks in source. Independent tests cover duplicate, missing, additional, and row-count errors.
- **Residual risk:** The tests for duplicate/missing/additional/count errors use the default `True`; source inspection confirms those checks precede and do not depend on the order flag.

### Missing/additional membership, lengths, and order

- **Finding:** Duplicate, missing, additional, row-count, and order outcomes must be correct.
- **Implementation location:** After validating each key collection, `validate_key_alignment()` computes set differences, checks representation-sidecar length against frame length and expected-key length against actual-key length, rejects missing/additional values, then checks list equality if order is required.
- **Relevant tests:** `test_missing_synthetic_keys_are_reported`; `test_additional_synthetic_keys_are_reported`; `test_synthetic_key_sidecar_row_count_must_match_representation`; `test_synthetic_key_order_is_preserved_by_default`; and the independent duplicate tests above.
- **Review outcome:** **PASS.** The code and tests cover each required path. Explicit `False` permits a reorder with identical membership, while the default rejects it.
- **Residual risk:** None observed for validated string lists.

## Earlier P2-REP findings

### Strict schema scalar types and exact schema fields

- **Finding:** Python bool/int and float/int equality must not bypass schema type validation; schema structure and values must remain exact.
- **Implementation location:** `_matches_exact_typed_value()` recursively enforces scalar types and JSON-shaped nested mappings/lists; `validate_schema()` applies it to each required field and checks exact top-level keys. `validate_categorical_indices()` checks exact integer types before values.
- **Relevant tests:** `test_schema_rejects_incorrect_scalar_types`; `test_schema_rejects_non_string_field_names`; `test_correct_schema_and_synthetic_frame_are_accepted`; `test_incorrect_categorical_indices_are_rejected`.
- **Review outcome:** **PASS.** Boolean/float versions and indices are rejected; valid schema and exact indices remain accepted.
- **Residual risk:** Deliberately adversarial custom mapping objects may throw from their protocol methods. The shipped config and normal caller schema are JSON/dict-shaped.

### Category mapping structure and category-value validation

- **Finding:** Mapping inputs must have exactly the expected string feature names and valid, non-empty, unique string vocabularies; invalid and unknown categories must fail without coercion.
- **Implementation location:** `validate_category_mapping()` checks mapping type, string keys, exact key set, ordered sequence structure, non-empty string levels, and duplicates. `validate_mixed_frame()` validates each category value and exact vocabulary membership.
- **Relevant tests:** `test_category_mapping_rejects_non_mapping_input`; `test_category_mapping_rejects_non_string_feature_keys`; `test_category_mapping_rejects_missing_feature_key`; `test_category_mapping_rejects_additional_feature_key`; `test_category_mapping_rejects_malformed_vocabulary_structure`; `test_category_mapping_rejects_duplicate_levels`; `test_category_mapping_rejects_missing_or_numeric_levels`; `test_empty_categorical_values_are_rejected`; `test_missing_categorical_values_are_rejected`; `test_unknown_validation_category_is_rejected`; `test_numeric_looking_category_codes_remain_nominal_strings`.
- **Review outcome:** **PASS.** Negative tests assert the relevant contract error, while the correct synthetic mapping/frame is accepted. Nominal numeric-looking values stay strings.
- **Residual risk:** Category meaning and authoritative mapping provenance remain caller responsibilities; no real category mapping is embedded in the config.

### Empty representation and numerical validation

- **Finding:** Empty frames and invalid numeric values must be rejected; valid numeric columns use the contracted dtype.
- **Implementation location:** `validate_mixed_frame()` explicitly requires at least one row, exact feature columns/order, `float64` numerical dtypes, and finite numeric values.
- **Relevant tests:** `test_empty_mixed_frame_is_rejected`; `test_correct_schema_and_synthetic_frame_are_accepted`; `test_nonfinite_numeric_values_are_rejected`; `test_incorrect_feature_order_is_rejected`; `test_missing_feature_is_rejected`; `test_additional_feature_is_rejected`.
- **Review outcome:** **PASS.** Zero rows, NaN, infinities, and schema column deviations are covered; valid non-empty synthetic data passes.
- **Residual risk:** Calling `validate_key_alignment()` alone does not validate the complete mixed-frame schema; callers should also call `validate_mixed_frame()` at the representation boundary.

### Transformation/scaler provenance and GVA

- **Finding:** Metadata must reference approved CORE6 transformations and Discovery-fitted scaler policy, including signed-log GVA.
- **Implementation location:** `validate_transformation_metadata()` checks transformation/scaler IDs, numerical feature order, transform mapping, scaler declaration, and `gva_transform`.
- **Relevant tests:** `test_incorrect_transformation_metadata_is_rejected`; `test_incorrect_signed_log_gva_metadata_is_rejected`; `test_incorrect_numerical_feature_order_is_rejected`; `test_valid_synthetic_transformation_metadata_is_accepted`.
- **Review outcome:** **PASS.** Negative and valid synthetic metadata paths are covered.
- **Residual risk:** These are provenance assertions only; the validator does not load or authenticate referenced artifacts or apply transformations/scalers.

### Serialization and runtime schema configuration

- **Finding:** JSON serialization must be deterministic, and the standalone configuration must match the runtime schema without embedding project values.
- **Implementation location:** `serialize_schema()` validates then emits sorted-key compact JSON. Runtime values are declared in `schema_definition()` and `SCHEMA`; the reviewed config is `configs/general_clustering/stage4b_phase2/mixed_schema_v1.json`.
- **Relevant tests/evidence:** `test_schema_serialization_is_deterministic_and_contains_no_data_values`; the latest remediation report records exact JSON/runtime equality. Static comparison confirms matching ID/version, feature lists/order, categorical indices, dtype map, metadata IDs, constraints, and exclusions.
- **Review outcome:** **PASS.** Serialization is deterministic by test, and the config matches the runtime contract. It contains no category levels/distributions or real project keys.
- **Residual risk:** The recorded JSON/runtime equality check was not rerun during this read-only review.

### No coercion, mutation, or model/data operations

- **Finding:** The P2-REP contract must not alter inputs or perform project data/model operations.
- **Implementation location:** Reviewed validation functions inspect values; no assignment into caller frames/mappings/keys, file loading, matrix construction, gamma computation, estimator creation, fit, or predict path appears in the reviewed module.
- **Relevant tests:** Synthetic fixtures throughout `tests/general_clustering/test_stage4b_phase2_representation_contract.py`, especially valid frame/category tests and exact-string key tests. Tests use fabricated in-memory values.
- **Review outcome:** **PASS.** The inspected implementation and tests remain code-only and synthetic.
- **Residual risk:** The key containers themselves are materialized to lists for validation; the original key values are not modified.

## Test evidence

The latest remediation record reports **73 passed, 0 failed, 0 skipped**, exit code **0**, duration 1.70 seconds. The captured stdout includes both independent duplicate-key test node IDs and PASS outcomes; the captured exit-code file contains `0`. No tests were rerun for this review.

## Recommendation

READY_FOR_GIT_CHECKPOINT
