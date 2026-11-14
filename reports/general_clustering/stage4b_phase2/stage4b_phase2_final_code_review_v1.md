# Stage 4B P2-REP Final Independent Code Review

**Review type:** Read-only static review. Tests were not rerun. The recorded latest result of 71 passed, 0 failed, 0 skipped was inspected in the key-alignment remediation report and captured stdout/exit-code files.

## Previous finding: key-alignment type bypass

### A. Exact-string keys

- **Original finding:** Python equality allowed unlike key types such as `1` and `True` to compare equal; other non-string and blank key forms were accepted by the generic key contract.
- **Current implementation:** `src/schememmatch/mixed_representation.py`, `validate_key_alignment()`, validates each item on both sides with `type(key) is str` and a non-whitespace check before set or list comparison. It uses `key.strip()` only as a predicate; it does not assign the stripped value, so comparison and identity use the original string. Invalid key iterables are translated to `RepresentationContractError`.
- **Relevant tests:** `test_expected_keys_must_be_non_empty_strings`; `test_representation_keys_must_be_non_empty_strings`; `test_missing_synthetic_key_value_is_rejected`; `test_valid_exact_string_composite_keys_are_accepted`.
- **Review result:** **PASS.** Both sides independently reject booleans, integers, floats, `None`, NaN, empty strings, and whitespace-only strings. No conversion or normalization occurs.
- **Residual risk:** The helper accepts iterable containers and materializes them; callers should provide finite, stable sequences. It validates key string shape, not composite-key component syntax or delimiters.

### B. Strict Boolean `require_same_order`

- **Original finding:** `require_same_order=0` was false-like and disabled ordering without being a Boolean.
- **Current implementation:** At the start of `validate_key_alignment()`, `type(require_same_order) is bool` is required before frame/key validation or key comparisons.
- **Relevant tests:** `test_require_same_order_rejects_non_boolean_values`; `test_require_same_order_accepts_true_and_false`; `test_synthetic_key_order_is_preserved_by_default`.
- **Review result:** **PASS.** Actual `True` and `False` are accepted; `0`, `1`, `None`, and string values are rejected. With `False`, membership, duplicate, and row-count checks precede the conditional order check in the implementation.
- **Residual risk:** The test suite verifies reordered membership with `False`, and separately exercises duplicate/missing/additional/count checks using the default `True`. It does not repeat each of those negative membership/count cases with `False`, although source ordering confirms these checks are outside the conditional.

### C. Key-alignment correctness and test coverage

- **Original finding:** Verify duplicate, missing, additional, row-count, and order validation under the string-only contract.
- **Current implementation:** `validate_key_alignment()` separately checks duplicates in `expected_keys` and `representation_keys`, computes missing/additional set differences, checks sidecar length against frame rows and expected-vs-actual lengths, then checks exact list order when requested.
- **Relevant tests:** `test_duplicate_synthetic_keys_are_rejected`; `test_missing_synthetic_keys_are_reported`; `test_additional_synthetic_keys_are_reported`; `test_synthetic_key_sidecar_row_count_must_match_representation`; `test_synthetic_key_order_is_preserved_by_default`; `test_require_same_order_accepts_true_and_false`.
- **Review result:** **PARTIALLY RESOLVED.** The implementation contains distinct duplicate checks for both sequences and the other requested controls are present. However, the duplicate test passes the same duplicate list as both expected and representation keys. Validation rejects the expected list first, so no test currently proves that duplicates confined to `representation_keys` are rejected. Add a case with unique expected keys and duplicate representation keys to cover that branch.
- **Residual risk:** This is a test-coverage gap, not an observed implementation failure. The representation-key duplicate check is present in source but not independently exercised by the recorded suite.

## Earlier remediation findings

### Boolean/integer and float/integer schema equality

- **Original finding:** Ordinary equality allowed boolean and floating-point values to satisfy integer schema fields.
- **Current implementation:** `_matches_exact_typed_value()` recursively requires exact scalar types and exact JSON-shaped list/mapping structure; `validate_schema()` uses it for every schema field. `validate_categorical_indices()` checks exact integer type before position equality.
- **Relevant tests:** `test_schema_rejects_incorrect_scalar_types`; `test_schema_rejects_non_string_field_names`; `test_correct_schema_and_synthetic_frame_are_accepted`.
- **Review result:** **PASS.** Boolean and float schema versions/indices are rejected, and valid schema remains accepted.
- **Residual risk:** The recursive comparator accepts the `Mapping` protocol; exotic custom mappings whose special methods throw can leak their own exceptions. Normal dict/JSON schema values are handled by the contract.

### Category mapping shape, keys, and vocabularies

- **Original finding:** Malformed mapping keys could cause raw errors during sorting or lookup; missing, unexpected, or malformed values needed clear contract errors.
- **Current implementation:** `validate_category_mapping()` checks mapping type, materializes and type-checks keys before set operations, enforces the exact five feature names, catches key/vocabulary access and materialization errors, then checks ordered non-empty string levels and duplicates.
- **Relevant tests:** `test_category_mapping_rejects_non_mapping_input`; `test_category_mapping_rejects_non_string_feature_keys`; `test_category_mapping_rejects_missing_feature_key`; `test_category_mapping_rejects_additional_feature_key`; `test_category_mapping_rejects_malformed_vocabulary_structure`; `test_category_mapping_rejects_duplicate_levels`; `test_category_mapping_rejects_missing_or_numeric_levels`; `test_unknown_validation_category_is_rejected`; `test_correct_schema_and_synthetic_frame_are_accepted`.
- **Review result:** **PASS** for ordinary malformed inputs. Invalid cases assert `RepresentationContractError`; valid synthetic mappings and frame values pass.
- **Residual risk:** Meanings and provenance of a supplied vocabulary remain caller responsibilities; the validator does not load or authenticate Phase 1 category data.

### Empty representation

- **Original finding:** Zero-row frames passed value checks vacuously.
- **Current implementation:** `validate_mixed_frame()` rejects zero rows with a deterministic message requiring at least one row.
- **Relevant tests:** `test_empty_mixed_frame_is_rejected`; `test_correct_schema_and_synthetic_frame_are_accepted`.
- **Review result:** **PASS.** The empty frame negative case and non-empty valid frame case are both covered; no fallback exists.
- **Residual risk:** `validate_key_alignment()` alone does not establish that its representation is a valid non-empty mixed frame; callers must apply `validate_mixed_frame()` at the representation boundary.

## Complete P2-REP contract review

- **Feature schema — PASS:** Runtime constants define six numerical features followed by five categorical features in the required order. Categorical indices are exactly `[6, 7, 8, 9, 10]`; the JSON config matches the runtime schema by the recorded exact-equality check.
- **Numeric validation — PASS:** Numeric frame columns require `float64`; NaN and both infinities are rejected by `np.isfinite`.
- **Categorical semantics — PASS:** Values must be string-valued, non-empty and members of the caller-provided feature vocabulary. Numeric-looking strings remain nominal. Missing and unknown values are rejected; no coercion, ordinal encoding, or category pooling occurs.
- **Transformation metadata — PASS:** Metadata checks cover the approved CORE6 references, numerical feature order, transforms, Discovery-fitted/frozen RobustScaler declaration, and `signed_log1p` GVA. This is metadata validation only and does not inspect or apply scaler artifacts.
- **Serialization — PASS:** `serialize_schema()` validates and emits sorted-key compact JSON with a final newline; deterministic serialization has a synthetic test.
- **Schema contents — PASS:** The reviewed JSON contains feature/schema metadata and exclusions, with no category distributions, row-level category data, establishment keys, or project-derived values.
- **Mutation/side effects — PASS:** The reviewed validators inspect caller values without assigning transformed values or mutating frames, mappings, keys, or schema inputs. The test source uses fabricated in-memory fixtures and no estimator. No data-loading, matrix construction, gamma, fit, or predict operation appears in the reviewed P2-REP module/tests.

## Test evidence

The remediation report records 71 passing cases (0 failed, 0 skipped, exit code 0). The inspected captured output ends with `71 passed in 1.84s`, and the recorded exit code is `0`. This review did not rerun tests. The tests are deterministic, use synthetic values, and assert both accepted valid cases and rejected invalid cases. The duplicate representation-key branch noted above lacks an isolated test.

## Recommendation

The implementation is consistent with the requested P2-REP contract. The duplicate representation-key branch is present but lacks a direct negative test, so the exact requested regression coverage is not yet complete.

NOT_READY_FOR_GIT_CHECKPOINT
