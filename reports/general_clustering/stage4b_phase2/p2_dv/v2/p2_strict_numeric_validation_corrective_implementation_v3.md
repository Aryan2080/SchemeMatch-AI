# M2-F Corrective Implementation v3

## 1. Executive summary

Implemented synthetic-only corrections for the three findings in the independent v2 audit:

- **PARENT-01 — RESOLVED:** recursive verification binds the requested output path to the sidecar's exact sibling output path. Each child parent-input path, SHA-256, and byte size must equal the recursively verified parent's output.
- **VALIDATION-01 — RESOLVED WITH A BOUNDED SCOPE CONTRACT:** validation events are bound to an in-memory reader-issued scope and batch inventory. Stage contracts check the expected logical source and any independently declared row count. The L6 contract attests only the completely read, L2-key-filtered population. This is execution evidence, not authenticated provenance.
- **SCHEMA-01 — RESOLVED FOR DECLARED STRUCTURAL CONTRACTS:** all 14 requested artifacts have expected ordered-column contracts connected to stage creation, cache acceptance, and new Parquet writes. Arrow types, pandas dtype representations, row counts/ranges where known, nullability, and metadata schema version are checked. Pass-through stages derive column names from their source CSV header and allow source-grounded parser type families; E_MASTER composes ordered columns from verified parents.

The source/input digest limitation remains: hashes are best-effort disk observations and do not prove which Python bytes were already loaded or the exact input bytes consumed. No immutable snapshots or descriptor-bound reads were added.

The final focused test command passed **87 tests, 1 skipped**. In-memory compilation of six changed Python files and git diff --check passed. No production data or artifacts were accessed.

## 2. Original audit findings and status

| Finding | Status | Resolution |
|---|---|---|
| PARENT-01 | RESOLVED | Exact requested/sidecar/output path and recursively verified parent-to-child path/hash/size identity checks; duplicate, missing, mismatched, failed, tampered, and cyclic graph tests. |
| VALIDATION-01 | RESOLVED WITH BOUNDED CONTRACT | Reader-issued opaque scope and batch IDs, exact expected fields/source, full reader completion, per-field unique batch coverage, row counts, and explicit filtered L6 scope. No claim of cryptographic source authentication. |
| SCHEMA-01 | RESOLVED | Versioned Parquet metadata plus stage-specific schema contracts used before write promotion and during cache validation. |

## 3. Files modified and created

Modified:

- src/schememmatch/aggregation_provenance.py
- src/schememmatch/io_utils.py
- src/schememmatch/aggregation.py
- scripts/execute_aggregations.py
- tests/test_aggregation_provenance_cache.py
- tests/test_aggregation_provenance_integration.py

Created:

- reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_strict_numeric_validation_corrective_implementation_v3.md

The source/test files already contained prior user work. This task added to those existing changes. No earlier report was rewritten. Temporary schema-print instrumentation used during synthetic schema inspection was removed before final tests.

## 4. PARENT-01 — exact parent graph binding

The recursive verifier accepts an expected output path. It canonicalizes the requested path relative to the repository root and requires exact equality with both the output path recorded in the sidecar and the output path implied by the sidecar's exact sibling location.

Recursive parent verification receives the child input path as its expected output path. After recursion, the verifier compares the child's parent input against the verified parent's output for path, SHA-256, and size_bytes. Parent IDs must map one-to-one to artifact inputs. Cycles are rejected through the visiting set. The originating run must be successful (or running only for the active parent recorder path), and exactly one successful stage binding must identify the sidecar digest.

AggregationRunRecorder.verify_parent_artifact() supplies the requested artifact path to the recursive verifier before accepting a parent in a new stage.

Synthetic cases cover:

- Valid parent graph.
- Missing or duplicate parent input mapping.
- Parent input path, digest, or size mismatch.
- Same-basename output substitution in another directory.
- Requested cache output differing from sidecar output.
- Missing parent output.
- Tampered parent sidecar or output.
- Failed originating run.
- Duplicate successful parent stage binding.
- Cyclic graph.

Every mismatch fails closed; no fallback path is accepted.

## 5. VALIDATION-01 — reader scope and batch evidence

### Evidence model

ReaderIssuedValidationScope is issued by the CSV chunk reader or controlled frame-ingestion helper while a stage trace is active. It contains a random scope token, declared scope/source reference, expected fields, ordered batch IDs, per-batch row counts, total observed rows, and a completion flag. It contains no raw values.

Each successful field event records the stage and scope IDs, source field, reader scope and batch IDs, element count, and successful outcome.

strict_validation_evidence() rejects incomplete readers, unknown or duplicate/replayed batches, absent field/batch combinations, inconsistent row counts, mixed reader-scope identities, wrong source references, and mismatched explicitly expected row totals. Every declared field must cover the same complete batch inventory. Single mode requires one batch; aligned_chunks permits multiple batches but requires each field to cover each batch exactly once.

Validation events are appended only after numeric parsing succeeds. A failed or partial stage is reset by the driver failure path and cannot be recorded as successful. The strict parser's existing handling of missing values, malformed tokens, non-finite values, and booleans is unchanged.

### Stage scope semantics

- **A_L2_BASE:** CSV reader consumes to exhaustion; the declared Stage 2 row count is checked against L2_ROW_COUNT; all three declared L2 numeric tokens are validated.
- **A_L2_DERIVED:** selected columns are read from the recorded L2 base Parquet; frame length is checked against L2_ROW_COUNT before scope issuance; all three derived source fields are validated.
- **D_L5, D_L7–D_L10, D_L12, D_L15:** the full CSV chunk reader is exhausted and its completed batch inventory defines input scope; source reference is checked against the configured table file.
- **D_L11:** uses aligned chunks. The reader marks completion after exhaustion; tests run the actual L11 aggregator over two unique synthetic chunks and verify two successful invocations for every declared field.
- **D_L6:** the raw L6 stream must be completely consumed before validation scope issuance. Its scope is explicitly filtered_input:asuseL6:l2_keyset; its row count represents only the L2-key-matched filtered population, not all raw L6 rows.
- **B_L3_BASE and C_L6_ORPHANS:** remain explicitly not_applicable for numeric validation; no successful strict-validation claim is added.
- **E_MASTER and F_RUN_SUMMARY:** inherit parent validation states and preserve distinctions, including not_applicable.

For full CSV streams without an independent row-count declaration, expected count is the completed reader's batch inventory. This establishes full consumption by that reader invocation, not authenticated historical source identity. L6 filtered rows are counted after the specified filter and are not mislabeled as the raw population.

### Scope limitations

Reader-issued tokens and expected logical source references are in-process evidence. They are not cryptographic attestations and cannot defend against malicious code running inside the same Python process. The frame scope helper is intended only for controlled ingestion/transform boundaries. Source bytes remain subject to the disk-hash/TOCTOU limitation in Section 13.

## 6. SCHEMA-01 — cache-bound stage schemas

### Verification path

_begin_stage() verifies declared parents, constructs _stage_output_schema(), and stores the contract in active stage context and expected cache identity. _skip_if_exists() passes that identity to validate_cached_artifact(). The cache verifier checks byte hash/size, recomputed Parquet footer metadata, supported metadata schema, and expected stage schema. _save() checks the temporary Parquet against the same contract before no-overwrite promotion and before recording stage success.

The Parquet metadata schema identifier is schememmatch.parquet-structure.v1. Missing or unsupported identifiers fail closed. Recomputed footer metadata includes row count, ordered columns, pandas dtype representation, and Arrow field names/types/nullability. This is structural validation only; it does not establish numeric value validity.

### Stage contract inventory

| Artifact | Stage | Expected ordered schema source | Row constraint |
|---|---|---|---|
| L2 base | A_L2_BASE | Exact raw L2 CSV header; key/admin types use default_dtype_map; other types use supported CSV-reader scalar families | Exactly L2_ROW_COUNT |
| L2 derived | A_L2_DERIVED | Code-declared columns: keys, ownership_form, is_exporter, tenure_under_current_owner_at_location, b2i215_invalid_year_flag | Exactly L2_ROW_COUNT |
| L3 base | B_L3_BASE | Exact raw L3 CSV header; dynamic pass-through types as above | Exactly L2_ROW_COUNT |
| L6 orphans | C_L6_ORPHANS | Exact raw L6 CSV header; dynamic pass-through types as above | Data-dependent |
| D_L5 | D_L5 | Keys; l5_record_count, l5_record_present, opex_total_rs, opex_electricity_rs, opex_fuel_rs, opex_rental_fixed_assets_rs, opex_communication_rs, opex_banking_commission_rs, opex_insurance_rs, opex_subtotal_crosscheck_rs, opex_distinct_items_count | 0 through L2_ROW_COUNT |
| D_L6 | D_L6 | Keys; l6_record_count, l6_record_present, receipts_component_sum_rs, receipts_subtotal_crosscheck_rs, receipts_distinct_items_count | 0 through L2_ROW_COUNT |
| D_L7 | D_L7 | Keys; l7_record_count, l7_record_present, other_receipts_component_sum_rs, grants_donations_component_sum_rs, other_receipts_subtotal_crosscheck_rs, pct_receipts_761–764 | 0 through L2_ROW_COUNT |
| D_L8 | D_L8 | Keys; l8_record_count, l8_record_present, intermediate_consumption_market_rs, output_market_rs, gross_value_added_market_rs, taxes_on_production_rs, emoluments_non_market_rs, intermediate_consumption_non_market_rs, subtotal_non_market_rs, net_value_added_non_market_rs, pct_block7_761–764 | 0 through L2_ROW_COUNT |
| D_L9 | D_L9 | Keys; l9_record_count, l9_record_present, employment_total_from_789, employment_total_from_components, employment_total_headcount, employment_working_owners, employment_formal_hired, employment_informal_hired, employment_unpaid_family, employment_other_workers, employment_voluntary, employment_contractor_based, employment_shg_members, employment_male_count, employment_female_count, employment_transgender_count, employment_full_time_count, employment_part_time_count | 0 through L2_ROW_COUNT |
| D_L10 | D_L10 | Keys; l10_record_count, l10_record_present, compensation_total_from_939, compensation_total_from_components, compensation_total_rs, compensation_cash_kind_rs, compensation_social_security_rs, compensation_welfare_rs, compensation_working_owner_cash_rs, compensation_formal_hired_cash_rs, compensation_informal_hired_cash_rs, compensation_distinct_items_count | 0 through L2_ROW_COUNT |
| D_L11 | D_L11 | Keys; l11_record_count, l11_record_present, fixed_assets_owned_market_value_rs_from_1019, fixed_assets_owned_market_value_rs_from_components, fixed_assets_owned_market_value_rs, fixed_assets_hired_market_value_rs, fixed_assets_net_additions_owned_rs, fixed_assets_rent_payable_hired_rs, fixed_assets_land_owned_market_value_rs, fixed_assets_land_hired_market_value_rs, fixed_assets_land_rent_payable_rs, fixed_assets_distinct_categories | 0 through L2_ROW_COUNT |
| D_L12 | D_L12 | Keys; l12_record_count, l12_record_present, outstanding_loan_total_from_1119, outstanding_loan_total_from_components, outstanding_loan_total_rs, outstanding_loan_interest_total_rs, loans_source_count, loans_collateral_free_or_subsidized_any, loans_advanced_from_1129, loans_advanced_from_components, loans_advanced_total_rs, loans_advanced_interest_total_rs | 0 through L2_ROW_COUNT |
| D_L15 | D_L15 | Keys; 22 code-declared ICT boolean fields (ict_has_web_presence, ict_has_intranet, ict_received_orders_internet, ict_placed_orders_internet, ict_connection_narrowband, ict_connection_fixed_broadband, ict_connection_mobile_broadband, ict_has_lan, ict_has_extranet, ict_item_1311–ict_item_1319, ict_recruitment_via_internet, ict_staff_training, ict_item_1323, ict_item_1324); l15_record_present | 0 through L2_ROW_COUNT |
| Master | E_MASTER | Ordered union from verified parents, following documented join order and administrative-column removal | Exactly L2_ROW_COUNT |

Keys are constrained to Arrow string and documented pandas string/object representations. Aggregator numeric values allow nullable integer/double/null families produced by existing aggregation operations; flags use boolean/null. Pass-through tables retain dynamic source columns, so non-key types are restricted to types the current CSV reader can produce rather than guessed from protected values. E_MASTER is dynamic because it is assembled from verified parent schemas.

## 7. Synthetic test coverage

- Exact parent output-path binding and same-basename substitution rejection.
- Parent-input path/hash/size equality.
- Missing/duplicate parent mappings; tampered parent artifacts/sidecars; failed run; duplicate stage binding; cycle rejection.
- Reader scope/source mismatch, expected row-count mismatch, subset rejection, missing fields/batches, duplicate/replayed batches, mixed reader scopes, field coverage, failed parse, trace reset, ContextVar isolation, nested trace reset, and L6 filtered-scope semantics.
- Actual L11 aggregator over two temporary CSV batches with unique batch IDs and per-field invocation counts.
- Parquet metadata tampering, malformed metadata/Parquet, wrong row/column order/dtypes, unsupported metadata version, and expected stage schema comparisons.
- Synthetic A–F driver integration verifies Phase A base/derived, Phase B, Phase C, all nine Phase D aggregators, Phase E master, run success, inherited validation states, a cross-run cache hit through _begin_stage() and _skip_if_exists(), and artifact lineage.
- Failure-path integration confirms a malformed token prevents successful completion and clears the active trace.

All test artifacts were fabricated and stored under pytest temporary directories. No test referenced a production cache or dataset path.

## 8. Exact verification results

Final focused command:

~~~powershell
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -p no:cacheprovider tests/test_aggregation_provenance_cache.py tests/test_strict_numeric_tokens.py tests/test_aggregation_provenance_integration.py
~~~

Result: exit code 0; **87 passed, 1 skipped**. Two pandas FutureWarning messages were emitted by the existing aggregate_l11 fallback .fillna() expression; they did not fail tests and were not changed because aggregation calculations were out of scope.

Earlier synthetic integration attempts in this task failed before the final passing run:

~~~powershell
$env:PYTHONPATH='D:/Unsupervised/src'; $env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:NUMEXPR_NUM_THREADS='1'; & '.venv_kprototypes/Scripts/python.exe' -B -m pytest -q -p no:cacheprovider tests/test_aggregation_provenance_integration.py
~~~

This exact command initially reported 1 failed, 1 passed for each of the first three attempts. The following fixture problems were corrected before running the final combined command:

1. One fixture header builder evaluated FIELDS['L2'] eagerly and raised KeyError; fixed to branch only when a synthetic stage header was not explicitly defined.
2. The L6 orphan fixture omitted a column in the declared raw header; fixture corrected to retain both declared columns.
3. One mocked source reference did not match the production logical filename; corrected to match the stage contract.

These were fixture-contract failures; no project-data path was used. The final suite was rerun after corrections and passed.

Compilation command:

~~~powershell
& '.venv_kprototypes/Scripts/python.exe' -B -c "from pathlib import Path; files=['src/schememmatch/aggregation_provenance.py','src/schememmatch/io_utils.py','src/schememmatch/aggregation.py','scripts/execute_aggregations.py','tests/test_aggregation_provenance_cache.py','tests/test_aggregation_provenance_integration.py']; [compile(Path(p).read_text(encoding='utf-8'), p, 'exec') for p in files]; print('compiled', len(files), 'files')
~~~

Result: exit code 0; 6 files compiled in memory.

Whitespace command: git diff --check; exit code 0. Git emitted only line-ending conversion notices for pre-existing modified files. Target report existence was checked before creation and returned False.

## 9. Limitations and uncompleted items

- Source and input SHA-256 values are integrity observations of files on disk. They do not establish exact already-loaded Python code or exact bytes consumed by a reader; TOCTOU remains possible.
- Hashes do not authenticate provenance or approval.
- Reader-issued scope evidence is an in-process contract, not a defense against malicious code in the same process. Scope/source linkage is bounded by the controlled driver and logical input identity.
- Dynamic pass-through schemas use source headers and supported type families because protected row values are prohibited here and are not needed to define a header contract.
- E_MASTER derives its dynamic contract from verified parent schemas and allows known join-promotion type families; no production Parquet files were opened.
- Historical M2-F production lineage remains unestablished. Synthetic tests do not prove prior outputs used the strict validator.
- No production cache acceptance, revalidation, aggregation, or rebuild was performed.
- No full production-scale test was run. Synthetic integration uses monkeypatched readers/inputs while exercising actual driver orchestration.

## 10. Source/execution identity caveat

Current M2-F source bundle and input digests are best-effort disk-integrity/provenance observations. They do not prove exact already-loaded code objects or precise bytes consumed under concurrent mutation. Immutable source/input snapshots or descriptor-bound reads are possible future improvements and require separate review and authorization. The separate Blocker A P2 execution identity system was not modified or merged with M2-F.

## 11. Protected-data and execution confirmation

This implementation used source inspection and isolated synthetic fixtures only. It did not access raw ASUSE or other protected project rows, production master/intermediate/CORE6/P2-DV artifacts, production caches, Validation/Holdout data, or sample-position artifacts. It did not run production aggregation, parsing/validation against project data, preprocessing, matrix building, gamma calculation, K-Prototypes fitting/prediction, P2-BENCH/P2-PILOT workers, fresh preflight, rebuild, or publication. No dependencies or frozen configurations were changed.

## 12. Git preservation and acceptance

- Branch: master
- HEAD before and after: ff3c0fa455ef82cc821d4e6da31024228e65464b
- No files staged or committed.
- No reset, clean, checkout, stash, deletion, or overwrite was performed.
- Existing tracked modifications and untracked paths were preserved. Authorized M2-F source/test files received edits; this report is the only newly created path for this task.
- Final test status: 87 passed, 1 skipped; compilation and whitespace checks passed.

**Implementation status: READY FOR INDEPENDENT REVIEW, not historical production-lineage closure.** No production reproduction or clustering execution is authorized by this report.
