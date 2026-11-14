# Stage 4B P2-REP Remediation Review

**Review type:** Fresh, read-only static review. No tests were rerun. The remediation report's recorded result of 48 passed, 0 failed, 0 skipped was inspected as supplied evidence.

## Finding A — Python scalar equality/type ambiguity

- **Original issue:** `validate_schema()` compared nested schema values using ordinary equality, so `True == 1` and `6.0 == 6` could satisfy integer fields.
- **Corrected implementation:** `src/schememmatch/mixed_representation.py`, `_matches_exact_typed_value()` recursively checks exact scalar types and JSON-shaped list/mapping structure. `validate_schema()` applies it to each expected field and rejects non-string schema keys. `validate_categorical_indices()` checks `type(value) is int` before comparing expected positions.
- **Relevant tests:** `test_schema_rejects_incorrect_scalar_types` (boolean/float versions, mistyped identifiers, float/bool indices); `test_schema_rejects_non_string_field_names`; `test_correct_schema_and_synthetic_frame_are_accepted`; `test_schema_serialization_is_deterministic_and_contains_no_data_values`.
- **Review result:** **PASS** for ordinary JSON/Python schema inputs. Booleans and floats cannot pass integer schema fields, nested schema lists and maps are checked recursively, and valid schema values still pass.
- **Residual risk:** `_matches_exact_typed_value()` accepts arbitrary `Mapping` implementations and invokes their `len`, iteration and item access without translating arbitrary exceptions. This does not affect the JSON dict schema in use, but exotic caller-provided mappings could leak implementation exceptions.

## Finding B — malformed category mapping keys and values

- **Original issue:** Mixed-type unexpected keys could fail during `sorted(...)` with raw `TypeError`, before a contract error was produced.
- **Corrected implementation:** `validate_category_mapping()` first checks for `Mapping`, materializes keys under exception handling, requires exact string key types before set/sort comparisons, checks the exact expected feature set, and catches vocabulary lookup/materialization exceptions. It then requires a non-empty ordered sequence of non-empty strings with no duplicates. `validate_mixed_frame()` rejects observed categories outside the supplied mapping.
- **Relevant tests:** `test_category_mapping_rejects_non_mapping_input`; `test_category_mapping_rejects_non_string_feature_keys`; `test_category_mapping_rejects_missing_feature_key`; `test_category_mapping_rejects_additional_feature_key`; `test_category_mapping_rejects_malformed_vocabulary_structure`; `test_category_mapping_rejects_duplicate_levels`; `test_category_mapping_rejects_missing_or_numeric_levels`; `test_unknown_validation_category_is_rejected`; `test_correct_schema_and_synthetic_frame_are_accepted`.
- **Review result:** **PASS** for ordinary malformed mappings covered by the public contract. These cases raise `RepresentationContractError`, and valid fabricated mapping/frame inputs remain accepted.
- **Residual risk:** As with most Python protocols, a deliberately adversarial custom `Mapping` or `Sequence` whose special methods have side effects can behave outside the intended plain-data contract. The validator does not mutate ordinary input mappings or vocabularies.

## Finding C — empty representation

- **Original issue:** A zero-row frame passed column and per-value checks vacuously.
- **Corrected implementation:** `validate_mixed_frame()` checks `len(frame) > 0` before further validation and raises the stable message: `frame: an empty mixed representation is invalid; at least one row is required`.
- **Relevant tests:** `test_empty_mixed_frame_is_rejected`; `test_correct_schema_and_synthetic_frame_are_accepted`.
- **Review result:** **PASS.** Empty frames are rejected explicitly and the valid non-empty synthetic frame remains accepted. There is no fallback path.
- **Residual risk:** `validate_key_alignment()` is a separate helper and can accept empty key sequences paired with a zero-row frame when called by itself. Callers must run mixed-frame validation at the representation boundary; alternatively, the key helper could repeat the non-empty precondition for a stronger standalone contract.

## Additional validation review

### Mixed-frame feature and dtype checks — PASS

`validate_mixed_frame()` compares the complete ordered column list against the eleven-feature schema, thereby rejecting missing, reordered, or additional columns. It requires each numerical column to have NumPy `float64` dtype and rejects non-finite values. Categorical columns must use object or pandas string dtype; each value must be a non-empty Python string and must appear exactly in that feature's supplied vocabulary. Numeric-looking strings such as `"1"` are tested as nominal strings; there is no ordinal encoding or coercion.

Relevant tests include `test_incorrect_feature_order_is_rejected`, `test_missing_feature_is_rejected`, `test_additional_feature_is_rejected`, `test_incorrect_categorical_indices_are_rejected`, `test_nonfinite_numeric_values_are_rejected`, `test_missing_categorical_values_are_rejected`, `test_empty_categorical_values_are_rejected`, `test_numeric_looking_category_codes_remain_nominal_strings`, and `test_unknown_validation_category_is_rejected`.

### Key alignment — PARTIALLY RESOLVED; additional issue requires correction

The helper checks hashability, missing values, duplicate keys, set membership, row counts, and order by default. Existing synthetic tests cover duplicate/missing/additional keys, missing key components, count mismatch, and order handling.

However, Python key equality still permits a type collision: `expected_keys=[1]` and `representation_keys=[True]` compare equal and form the same set, so the helper can accept different typed keys as aligned. Also, `require_same_order=0` is false-like and disables the order check despite not being a boolean. These are validation bypasses for malformed caller inputs. Validate key values with an explicit supported type contract (or require corresponding key types to match exactly), and require `type(require_same_order) is bool`. Add negative tests for bool/int key collisions and non-boolean order flags.

Relevant implementation: `validate_key_alignment()` in `src/schememmatch/mixed_representation.py`. Existing tests do not cover these bypass cases.

### Transformation and scaler metadata — PASS with provenance limitation

`validate_transformation_metadata()` checks the expected metadata IDs, numeric feature order, transform mapping, frozen Discovery median/IQR scaler declaration, and `gva_transform == "signed_log1p"`. Synthetic negative and positive tests cover wrong transformation ID, wrong GVA transform, wrong numerical order, and valid metadata. These are declaration checks only; they do not open or cryptographically verify the referenced artifacts or load/apply a scaler.

### Serialization/configuration — PASS

`serialize_schema()` validates before compact, sorted-key JSON serialization and appends a newline. The deterministic test calls it twice and compares output. The reviewed JSON configuration lists the matching schema ID/version, feature order, five categorical indices, dtype map, metadata IDs, constraints, and exclusions. The remediation report records a successful exact runtime/config equality check. No configuration mismatch was found.

### Side effects and test quality — PASS

The module is limited to validation of supplied in-memory values and imports NumPy/pandas; no file-loading, matrix construction, gamma calculation, estimator, fit, or predict path was found. The test fixtures use fabricated categories, numbers, keys, and data frames. Tests are deterministic parameterized unit cases and call no estimator. No test was run during this review.

The existing execution report predates the remediation and records the original 29-case run. The remediation report records the later 48-case run and captured logs. This review relies on that record and source inspection as requested.

## Overall recommendation

The three original remediation findings are resolved for ordinary inputs. The separate key-alignment type bypass is a concrete validation issue, so a Git checkpoint should wait for its correction and focused synthetic tests.

**NOT_READY_FOR_GIT_CHECKPOINT**
