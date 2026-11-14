# Stage 4B P2-REP Key-Alignment Remediation

**Status:** Implemented and synthetically verified. This work is limited to the P2-REP key-alignment contract and tests.

## Exact-string key policy

`validate_key_alignment()` now requires every item in both `expected_keys` and `representation_keys` to have exact type `str` and contain at least one non-whitespace character. It rejects booleans, integers, floats, `None`, NaN, other non-string objects, empty strings, and whitespace-only strings with `RepresentationContractError` identifying the sidecar and position.

The validator does not convert, strip, normalize, or coerce key values. The whitespace check examines `key.strip()` only as a predicate; the original string remains unchanged for duplicate, membership, and order comparisons. Exact string duplicates, missing/additional membership, sidecar-to-frame row counts, and order checks remain enforced.

## Strict order-control policy

`require_same_order` is checked at function entry using an exact Boolean type check. Only `True` and `False` are accepted. Integers `0` and `1`, `None`, strings, and other values raise `RepresentationContractError` before key comparison. `True` requires exact order; `False` permits a different order only after membership and row-count validation pass.

## Synthetic test additions and updates

Existing duplicate, missing, additional, row-count, and reordered-key tests were retained and converted from tuple keys to fabricated composite strings. The key-missing test now verifies that `None` is rejected as a non-string key.

Added coverage:

- `test_expected_keys_must_be_non_empty_strings` and `test_representation_keys_must_be_non_empty_strings`: booleans, integer, float, `None`, NaN, empty string, and whitespace-only string on both key inputs.
- `test_valid_exact_string_composite_keys_are_accepted`: valid fabricated composite identifier remains exact and accepted.
- `test_require_same_order_rejects_non_boolean_values`: `0`, `1`, `None`, `"True"`, and `"False"` are rejected.
- `test_require_same_order_accepts_true_and_false`: both actual Boolean values are accepted under their documented behavior.
- `test_synthetic_key_order_is_preserved_by_default`: reordered valid strings fail with the default `True`; the explicit `False` behavior is also covered.

All test keys are synthetic strings; no real establishment keys were read or used.

## Test execution

- **Test file:** `tests/general_clustering/test_stage4b_phase2_representation_contract.py`
- **Environment:** `.venv_kprototypes\Scripts\python.exe`; no dependency changes.
- **Command:** `.venv_kprototypes\Scripts\python.exe -m pytest --noconftest -p no:cacheprovider -v --tb=short --basetemp .tmp\p2rep\pytest_key_alignment_tmp tests/general_clustering/test_stage4b_phase2_representation_contract.py`
- **Result:** Exit code **0**; **71 passed, 0 failed, 0 skipped**; pytest duration **1.84 seconds**.
- **Per-test output:** `.tmp/p2rep/pytest_key_alignment_stdout.txt` contains every collected node ID and result. `.tmp/p2rep/pytest_key_alignment_stderr.txt` contains stderr. `.tmp/p2rep/pytest_key_alignment_exit_code.txt` contains `0`.
- No unrelated test files or complete project suite ran.

## Final verification

- **JSON configuration/runtime schema consistency:** PASS. Parsed `configs/general_clustering/stage4b_phase2/mixed_schema_v1.json` equals `schema_definition()` exactly. The configuration itself was not modified.
- **`git diff --check`:** PASS.
- No project data, matrices, manifests, real keys, Holdout information, or experimental artifacts were accessed. No estimator, clustering, optimization, or gamma operation was executed.
- No package was installed or upgraded. No files were staged or committed.

## Remaining limitations

- The validator enforces that a key is an exact non-empty string, but does not parse or validate the internal components or delimiter convention of a composite key. That format remains the upstream key-construction contract.
- `validate_key_alignment()` accepts iterable key containers and materializes them into lists; callers should provide finite, stable sequences. Key values themselves are never changed.

## Files changed

- Updated `src/schememmatch/mixed_representation.py`.
- Updated `tests/general_clustering/test_stage4b_phase2_representation_contract.py`.
- Updated `reports/general_clustering/stage4b_phase2/stage4b_phase2_representation_contract_v1.md`.
- Created this remediation report.
- Captured the test transcript and exit code under `.tmp/p2rep/` as listed above.
