# Stage 4B P2-REP Code Review

**Review type:** Read-only static technical review  
**Scope:** The five P2-REP implementation, configuration, test, and report files named in the review request.  
**Recommendation:** **NOT READY for a Git checkpoint** until the schema scalar-type validation issue below is corrected and covered by a focused regression test.

## Findings

### ISSUE REQUIRING FIX — `validate_schema` accepts wrong scalar types

In `src/schememmatch/mixed_representation.py`, `validate_schema` compares values to the expected schema using ordinary Python equality. Python treats `True == 1` and `6.0 == 6` as true. Consequently, a schema with `schema_version: true` or categorical indices containing floating-point values can pass the corresponding value comparison. The function does not call the stricter `validate_categorical_indices` helper, and the current tests do not cover these malformed schema values.

This weakens the stated exact schema contract and lets malformed JSON types pass validation and serialization. Enforce exact primitive/container types (including integer-but-not-boolean version and integer indices), and add tests for these cases before checkpointing.

### MINOR IMPROVEMENT — malformed category-mapping keys can escape as `TypeError`

`validate_category_mapping` sorts unexpected keys to construct its error. If a caller supplies unexpected keys of mutually incomparable types, such as both an integer and a string, `sorted(...)` raises a raw `TypeError` instead of `RepresentationContractError` with an actionable field description. Format unexpected keys safely or validate their types before sorting.

### MINOR IMPROVEMENT — empty frames pass vacuous value checks

`validate_mixed_frame` checks columns, dtypes, and per-value constraints, but does not reject a zero-row frame. This is not an explicit violation of the requested P2-REP contract, but a later caller could mistake an empty representation for a validated usable input. Consider making non-empty row count an explicit precondition at the appropriate boundary and test it.

## Checks that passed

- **Feature order and categorical indices — PASS.** The runtime schema lists the six approved numerical features first and the five categorical features second; categorical positions are `[6, 7, 8, 9, 10]`. Frame validation checks exact ordered columns, and the dedicated indices helper checks integer positions.
- **Dtypes and missing values — PASS with the schema-type issue above.** Numeric columns require exact `float64` and finite values. Categorical columns require object or pandas string dtype, actual string values, non-empty content, and exact membership in the supplied mapping. No coercion or imputation occurs.
- **Unknown categories and mapping — PASS.** Mappings require the exact five categorical feature keys, ordered non-empty string vocabularies, and no duplicate levels. Frame values outside that vocabulary are rejected. The implementation does not invent meanings or pool rare levels; mapping provenance remains the caller's responsibility, as documented.
- **Numeric-looking categorical values — PASS.** Values such as `"1"` remain strings and are treated as nominal categories. No ordinal encoding is performed.
- **Transformation/scaler provenance — PASS as metadata assertions.** The validator checks the Stage 1B references, numerical feature order, declared CORE6 transforms, frozen Discovery RobustScaler definition, and `signed_log1p` for GVA. It does not load, fit, refit, or apply a scaler. These are declarations, not cryptographic verification of referenced artefacts.
- **Synthetic key alignment — PASS for covered cases.** The helper detects missing values, duplicate keys, missing/additional keys, sidecar/frame row-count mismatch, and order mismatch by default. Hashability errors are translated to the contract exception. Comparisons use Python set/equality semantics, so callers should provide stable, hashable key values of consistent types.
- **Serialization — PASS for valid schema values.** `serialize_schema` validates then emits compact JSON with sorted object keys and a terminal newline; repeated serialization is deterministic. Its protection is limited by the scalar-type validation issue above.
- **Configuration/runtime correspondence — PASS by static comparison.** `mixed_schema_v1.json` contains the same schema ID/version, feature lists and order, categorical indices, dtype map, metadata IDs, constraints, and exclusions as the runtime schema definition. JSON object key order is immaterial.
- **Scope boundaries — PASS.** The implementation imports NumPy and pandas for validation but contains no project-data loader, file reader, matrix-construction path, gamma calculation, or estimator import/call. The test fixtures are fabricated in memory. The reviewed execution report records a single dedicated synthetic test file with 29 passed, 0 failed, 0 skipped, exit code 0; this review did not rerun it.

## Test evidence inspected

The existing execution record reports 29 passing synthetic cases, including feature order, missing/extra columns, categorical indices, finite numeric values, missing/empty/unknown category rejection, numeric-looking nominal codes, mapping duplicates, synthetic key alignment, transformation metadata, signed-log GVA, and deterministic serialization. The missing regression cases are strict schema scalar types (especially boolean schema version and floating-point categorical indices) and mixed-type unexpected mapping keys.

No test suite was run as part of this review.

## Git and scope notes

The read-only `git status --short` showed the P2-REP paths among untracked project paths and also showed unrelated existing untracked paths (`.agents/` and `reports/environment/git_checkpoint_review_v1.md`). No files were staged or committed. Git emitted a permission warning while attempting to read the user's global ignore file; this did not affect the source review.

No datasets, matrices, manifests, experiment outputs, Holdout information, or model artefacts were accessed. No model-fitting or prediction operation was performed. No reviewed file was modified. This review creates only this report.
