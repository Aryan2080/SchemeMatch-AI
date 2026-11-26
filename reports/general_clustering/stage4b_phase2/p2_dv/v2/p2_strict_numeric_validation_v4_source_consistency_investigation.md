# M2-F V4 — Source/Test Consistency Investigation

## 1. Executive verdict

The two reported source/test mismatches are **not present in the current worktree**:

1. `aggregation.py` does not call `strict_numeric_series()` directly for Phase D fields. It calls `strict_numeric_frame_column()` and supplies the active scope ID at every inspected Phase D validation call.
2. `_stream_filtered()` accepts the `validation_scope_id` keyword used by the current L6 test.

The current reader/trace path and the current test suite are internally consistent on these points. The exact six-file byte state used by the earlier v4 test run cannot be independently proven: the v4 report records the command and result but no per-file hashes. I reran that exact combined command against the current files; it returned **114 passed, 1 skipped, exit code 0**, with two pandas `FutureWarning`s.

One L6 assurance gap remains in the current source: the normal `aggregate_l6()` → `_stream_filtered()` path filters the exhausted raw reader correctly, but the lower-level `_bind_derived_frame(..., selection_applied=True)` accepts any caller-supplied frame whose row count does not exceed the parent count. It does not prove that the child rows came from the parent rows. Thus the normal aggregator path is supported by the inspected code, while the broader claim that an arbitrary same-length replacement cannot be rebound through internal helpers is not established. No source or test changes were made. A narrow correction proposal is in Section 6 and requires separate approval before implementation.

Historical production validation lineage remains unestablished; this investigation and its synthetic tests do not close M2-F historical lineage.

## 2. Scope and authorization

Inspected source, tests, reports, and Git metadata only. Ran the exact combined synthetic test command documented in the v4 implementation report. The tests use temporary fabricated inputs; no production aggregation or project-data path was invoked.

No source, test, configuration, dependency, data, cache, or existing report was modified. No protected production data, Validation/Holdout data, CORE6/P2-DV artifacts, or sample-position artifacts were accessed. No project aggregation, preprocessing, gamma calculation, model fit/predict, worker, coordinator, benchmark, pilot, or preflight was run. Nothing was staged or committed.

## 3. Repository and version evidence

- Branch: `master`
- HEAD before/after: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- The required tracked modifications and untracked paths were present before and after this investigation. The only new path is this report.
- The implementation report target did not exist before report creation.

Current SHA-256 values identify the exact inspected source/test bytes. They were calculated after the combined test run in this investigation; they are not evidence of the bytes used by the earlier v4 run.

| Current file | SHA-256 |
|---|---|
| `src/schememmatch/io_utils.py` | `0D27D0B4B29A8A75D601338CDBACA7DFB6B5D19178D9F2F1330F4E87E90D94D4` |
| `src/schememmatch/aggregation.py` | `CD596DE9CEF68745559EEA93E06C0DC9C4847B8CF464A95552D30478E6C5E723` |
| `src/schememmatch/aggregation_provenance.py` | `3D46B2B0A6F9B7C75ADA097EDA5A076FB673B037F0DEAD61368247FC9C5040E9` |
| `scripts/execute_aggregations.py` | `868571CCC3012EBE5BED13C48F4B0481034198EC42955063A6869C56182C4520` |
| `tests/test_aggregation_provenance_cache.py` | `2D028DCBAA7947811882B6D3D76E7EC96FBBA0548813A273E62461D42164D130` |
| `tests/test_aggregation_provenance_integration.py` | `46BF6DFEC07F87BC9D71C2EDAF48F4B84ADE5B801564E1E575C00CB7226E0654` |

**Exact historical source/test identity: NOT VERIFIABLE.** The v4 report at `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_strict_numeric_validation_corrective_implementation_v4.md` states the combined command and results at lines 111–123 but contains no hashes or immutable source bundle reference for these six files. Current execution verifies the current worktree only.

## 4. Source/test consistency findings

### Observation 1 — Driver starts scoped validation traces

**Confirmed.** `scripts/execute_aggregations.py::_begin_stage()` (lines 359–457) captures the validation contract, requires `scope_id` and `source_ref` for `status="passed"`, then calls `start_strict_validation_trace()` with the declared stage ID, scope ID, and expected fields. Phase D sets its per-stage fields and source scope in `phase_d_aggregates()` (lines 743–786).

### Observation 2 — Aggregators omit the required scope

**Not confirmed; current source contradicts the observation.** All Phase D calls found in `src/schememmatch/aggregation.py` use `strict_numeric_frame_column()` with their stage scope. The helper calls `strict_numeric_series()` internally with `expected_length=len(frame)` and the caller's `scope_id` (`io_utils.py:491–543`).

No direct `strict_numeric_series()` call exists in `aggregation.py` for Phase D. The call-site inventory is in Section 5.

### Observation 3 — `io_utils.py` requires matching active scope

**Confirmed.** `strict_numeric_series()` rejects a mismatched scope under an active trace (`io_utils.py:429–488`). `strict_numeric_frame_column()` additionally checks that the exact frame object is reader-registered, bound to the active trace and expected fields, has an unchanged batch fingerprint, and has not already been consumed for the field (`io_utils.py:491–543`).

### Observation 4 — L6 test keyword does not match `_stream_filtered()`

**Not confirmed; current source and test match.** `_stream_filtered()` has `validation_scope_id: str | None = None` in its signature (`aggregation.py:66–71`) and forwards it to `iter_csv_chunks()` (`aggregation.py:76–81`). The L6 test passes that keyword (`test_aggregation_provenance_cache.py::test_l6_filtered_scope_is_not_attested_as_full_raw_input`, lines 492–527).

### Observation 5 — Phase D requires evidence before artifact recording

**Confirmed with a staging nuance.** `_record_stage_artifact()` calls `strict_validation_evidence()` and raises `ProvenanceError` if the scope/evidence contract fails; it records the artifact manifest only afterward (`execute_aggregations.py:459–530`). `_save()` writes a temporary Parquet file, validates its schema, publishes it into the run staging directory, then calls `_record_stage_artifact()` (`execute_aggregations.py:533–553`). Thus successful validation is required before the artifact is recorded or the run can be marked successful, but the bytes may already exist in that run's staging directory if evidence verification fails. The run failure path prevents them from becoming successful manifest artifacts; this sequence is not an external production publication.

## 5. Phase D validation-flow assessment

The field declaration is `AGG_VALIDATION_FIELDS` at `scripts/execute_aggregations.py:743–759`. Each Phase D iteration selects its declared fields, establishes the stage/scope/source contract, and calls the configured aggregator before `_save()` (`execute_aggregations.py:762–803`).

| Stage | Reader and aggregation call path | Declared fields | Scope and exhaustion evidence | Assessment |
|---|---|---|---|---|
| D_L5 | `_read_filtered_full("asuseL5", ...)`; `aggregate_l5()` | `b4c2`, `b4c3` | `input:asuseL5`; materializer requires completed reader and exact row-count equality | Pass in inspected normal path |
| D_L6 | `_stream_filtered("asuseL6", ...)`; `aggregate_l6(l2_keys)` | `b5c2`, `b5c4` | Child `filtered_input:asuseL6:l2_keyset`, parent raw reader must be complete; explicit filtered scope | Normal path passes; see L6 internal-helper caveat below |
| D_L7 | `_read_filtered_full("asuseL7", ...)`; `aggregate_l7()` | `b6c2`, `b6c3` | `input:asuseL7`; complete materialized reader | Pass |
| D_L8 | `_read_filtered_full("asuseL8", ...)`; `aggregate_l8()` | `b7pt1b7pt2c2`, `b7pt1b7pt2c3` | `input:asuseL8`; complete materialized reader | Pass |
| D_L9 | `_read_filtered_full("asuseL9", ...)`; `aggregate_l9()` | `b8c2`–`b8c9` | `input:asuseL9`; complete materialized reader | Pass |
| D_L10 | `_read_filtered_full("asuseL10", ...)`; `aggregate_l10()` | `b9c2`, `b8c3` | `input:asuseL10`; complete materialized reader | Pass |
| D_L11 | `iter_csv_chunks("asuseL11", ...)`; `aggregate_l11()` | `b10c2`–`b10c6` | `input:asuseL11`; each chunk is validated before accumulation; iterator must exhaust normally | Pass |
| D_L12 | `_read_filtered_full("asuseL12", ...)`; `aggregate_l12()` | `b11c2`–`b11c4` | `input:asuseL12`; complete materialized reader | Pass |
| D_L15 | `_read_filtered_full("asuseL15", ...)`; `aggregate_l15()` | 23 declared `b13i...` fields | `input:asuseL15`; complete materialized reader | Pass |

Per-call inspection found all declared fields called once in the normal full-frame paths. L9 loops over all seven value fields plus item code; L15 loops over its declared item map. L11 validates item and all four value columns for each reader-issued chunk before adding values to accumulators. `strict_validation_evidence()` requires each declared field's event batch sequence to equal the full ordered batch inventory (`io_utils.py:300–426`).

`_read_filtered_full()` exhausts its `for` loop before creating the derived frame and rejects a missing/incomplete scope or row-count discrepancy (`aggregation.py:114–146`). The CSV generator marks complete only in its normal exhaustion `else` branch, and marks failed/incomplete on any `BaseException` including generator close (`io_utils.py:620–686`).

The synthetic integration test executes actual Phase A–F driver functions with fabricated temporary CSVs, checks all nine Phase D artifacts' declared and observed field lists and complete-scope evidence, then validates a cross-run cache hit (`test_aggregation_provenance_integration.py::test_synthetic_phase_a_to_f_lineage_and_cross_run_cache_hit`, lines 87–231). The L11-specific synthetic test calls the actual aggregator and checks per-batch coverage (`test_aggregation_provenance_cache.py::test_l11_real_aggregator_records_each_unique_reader_batch`, lines 381–433).

## 6. L6 filtered-scope assessment and narrow correction proposal

### Normal call path

`aggregate_l6()` calls `_stream_filtered()` and supplies the L2 key set (`aggregation.py:231–253`). `_stream_filtered()` consumes `iter_csv_chunks()` to exhaustion, constructs the composite key from the reader's actual chunk rows, applies `key.isin(l2_keys_str)`, and retains only `chunk.loc[mask].copy()` (`aggregation.py:66–110`). After the loop, it requires the last reader-issued scope snapshot to be complete and then binds the result as `scope_kind="filtered_l2_key_match"`, naming the completed raw reader scope as its parent (`aggregation.py:89–110`). It does not claim the child is the full raw L6 population. `aggregate_l6()` validates `b5c2` and `b5c4` on that returned registered child frame (`aggregation.py:245–253`).

The test creates a two-row synthetic raw input, selects one key, validates both fields, and asserts the filtered scope kind, parent scope reference, and child count (`test_l6_filtered_scope_is_not_attested_as_full_raw_input`).

### Remaining internal-helper gap

`_bind_derived_frame(..., selection_applied=True)` checks that the parent reader is complete and that the child row count is no greater than the parent, but it does not validate that the child rows/field fingerprints correspond to the actual selection from that parent (`io_utils.py:174–221`). The normal `_stream_filtered()` call constructs the child correctly, but a same-process caller that can invoke this underscore helper with a completed parent scope can bind an arbitrary equal-sized DataFrame as a filtered child. The current test checks arbitrary replacement against `strict_numeric_frame_column()` without attempting to mint a child via `_bind_derived_frame()`.

**Assessment: normal L6 aggregation path — PASS; general anti-substitution guarantee — PARTIAL.** This is an in-process API integrity limitation, not evidence that the current `aggregate_l6()` selects the wrong records. The reader evidence is explicitly non-cryptographic and does not establish exact source-byte identity.

### Minimal correction proposal (not implemented)

If the intended contract includes resistance to ordinary callers rebinding arbitrary filtered data, modify only:

- `src/schememmatch/io_utils.py`: replace the permissive `selection_applied=True` branch with a controlled child-selection receipt bound to the active trace, exact parent reader scope, issued batch IDs, selected row positions or row fingerprints, and selected field fingerprints. The receipt should be created only while selecting from registered parent batches, consumed once, and not accepted from a free caller-supplied scope ID.
- `src/schememmatch/aggregation.py`: route L6 filtering through the controlled selection API and pass its resulting child frame/receipt, without changing the key-match semantics.
- `tests/test_aggregation_provenance_cache.py`: add positive real-reader L6 selection and negative same-length arbitrary child, replayed receipt, mismatched parent, and altered child-value assertions.

This requires explicit approval before source/test edits. It would reduce ordinary API misuse but would not be a cryptographic boundary against malicious code running in the same Python process.

## 7. Synthetic verification

Exact command executed from the v4 implementation report:

```powershell
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -rs -p no:cacheprovider tests/test_aggregation_provenance_cache.py tests/test_strict_numeric_tokens.py tests/test_aggregation_provenance_integration.py tests/general_clustering/test_p2_execution_source_identity.py
```

- Exit code: **0**
- Result: **114 passed, 1 skipped**
- Skipped: `test_source_identity_rejects_symlink_when_platform_allows` — symlink creation unavailable in this environment.
- Warnings: **2 existing pandas `FutureWarning`s** from synthetic L11 execution at `aggregation.py:745`, concerning future downcasting behavior of `.fillna()`.
- Tests ran only on synthetic/temporary fixtures; the Blocker A source identity suite is included as in the v4 command. No production data was used.

This is current-source test evidence from this investigation. It does not prove the exact bytes used in the prior v4 run and does not establish historical production validation.

## 8. Remaining limitations

1. Earlier v4 test-run source identity is not independently bound to the six inspected file hashes.
2. L6's normal filter path is correct by static inspection and synthetic test, but the internal `_bind_derived_frame(selection_applied=True)` API does not itself prove selected-row membership.
3. Reader source references identify resolved paths, not exact consumed input bytes. The evidence is not authenticated and is not a cryptographic trust boundary within one Python process.
4. The skipped symlink test means symlink behavior was not exercised by this combined run; v4's separate report states a real Windows junction test passed, but that is prior reported evidence, not rerun here.
5. Historical M2-F strict-validation production lineage remains open.

## 9. Final preservation verification

- HEAD and branch remained `ff3c0fa455ef82cc821d4e6da31024228e65464b` / `master`.
- Tracked modifications and untracked paths listed by the initial `git status --short` remain present; no existing work was changed by this investigation.
- Only this new report was created.
- No source/test/configuration/dependency files changed.
- No staging or commit occurred.
- `git diff --check` was run after report creation. It emitted only Git's existing LF-to-CRLF advisory messages for pre-existing modified Python files and no whitespace-error diagnostics. The untracked report was also checked directly for trailing whitespace and reported clean.

