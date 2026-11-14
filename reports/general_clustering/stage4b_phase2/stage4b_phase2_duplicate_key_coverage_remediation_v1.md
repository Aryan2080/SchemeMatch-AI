# Stage 4B P2-REP Duplicate-Key Coverage Remediation

**Status:** Coverage gap closed with two independent synthetic tests. No implementation change was needed.

## Original coverage gap

The earlier duplicate-key test passed the same duplicate list as both `expected_keys` and `representation_keys`. Since `validate_key_alignment()` checks `expected_keys` first, the test failed on that first collection and did not independently demonstrate rejection of duplicate sidecar keys.

## Existing implementation behavior

Inspection confirmed that `src/schememmatch/mixed_representation.py`, in `validate_key_alignment()`, iterates over both collections separately:

- The first pass validates key type/content and checks duplicates for `expected_keys`.
- The second pass performs the same checks for `representation_keys`.

The resulting errors identify the collection name (`expected_keys: duplicate keys detected` or `representation_keys: duplicate keys detected`). The implementation already had independent checks and was left unchanged.

## New tests

Added two tests to `tests/general_clustering/test_stage4b_phase2_representation_contract.py`:

- `test_duplicate_expected_keys_are_rejected_independently` supplies duplicate expected keys and unique representation keys, and asserts the error identifies `expected_keys`.
- `test_duplicate_representation_keys_are_rejected_independently` supplies unique expected keys and duplicate representation keys, and asserts the error identifies `representation_keys`.

Both use fabricated strings only. All previous tests remain in the file, including exact-string key validation and strict Boolean `require_same_order` cases.

## Test execution

- **Environment:** `.venv_kprototypes\Scripts\python.exe`.
- **Command:** `.venv_kprototypes\Scripts\python.exe -m pytest --noconftest -p no:cacheprovider -v --tb=short --basetemp .tmp\p2rep\pytest_duplicate_key_coverage_tmp tests/general_clustering/test_stage4b_phase2_representation_contract.py`
- **Result:** Exit code **0**; **73 passed, 0 failed, 0 skipped**; pytest duration **1.70 seconds**.
- **Individual outcomes:** Every collected node ID and outcome is captured in `.tmp/p2rep/pytest_duplicate_key_coverage_stdout.txt`; stderr is in `.tmp/p2rep/pytest_duplicate_key_coverage_stderr.txt`; exit code `0` is in `.tmp/p2rep/pytest_duplicate_key_coverage_exit_code.txt`.
- Only the dedicated P2-REP test file ran.

## Verification

- Independent coverage of duplicate expected keys and duplicate representation keys: **PASS**.
- Strict key-type and Boolean order-flag tests remain in the same test file.
- JSON configuration/runtime schema consistency: **PASS**; parsed JSON exactly equals `schema_definition()`.
- `git diff --check`: **PASS**.
- No source implementation file changed; no packages installed or upgraded; no files staged or committed.

## Remaining limitations

Key containers are materialized as finite iterables; callers should provide stable finite sequences. Key component syntax and delimiter semantics remain upstream responsibilities. No project data, real establishment identifiers, matrices, manifests, Holdout information, or model operations were accessed.

## Files changed

- Updated `tests/general_clustering/test_stage4b_phase2_representation_contract.py`.
- Created this report.
- Captured the test transcript and exit code under `.tmp/p2rep/` as listed above.
