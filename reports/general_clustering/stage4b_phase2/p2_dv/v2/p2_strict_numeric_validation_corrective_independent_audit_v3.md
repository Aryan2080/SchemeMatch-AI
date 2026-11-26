# M2-F Corrective Implementation v3 — Independent Source-Level Audit

## 1. Executive conclusion

**Overall decision: `CONDITIONALLY ACCEPTED — implementation substantially addresses the findings, but validation-scope and schema-assurance gaps remain`.**

The current source materially strengthens the previous implementation:

- **PARENT-01: PARTIAL.** Recursive verification now binds requested artifact paths and child parent-input path, SHA-256, and size to recursively verified parent outputs. The core identity defect is addressed. Windows reparse-point/junction behavior is not explicitly detected or covered by tests, so the platform-specific path claim is not independently closed.
- **VALIDATION-01: PARTIAL.** Actual CSV-reader completion is only set after normal iterator exhaustion, and the driver’s ordinary aggregation loops consume the streams. But `issue_validation_scope_for_frame()` can mark any caller-supplied frame complete using caller-supplied logical source labels and a row count defaulted from that frame. Scope and batch inventory are mutable. Reassigning a replayed equal-length chunk to another valid batch ID is not detected. The system therefore does not establish source-row uniqueness or independently authenticate complete scope.
- **SCHEMA-01: PARTIAL.** The driver supplies a stage contract to cache validation and `_save()` for the 14 requested Parquet artifacts; metadata version and footer metadata are checked. The master contract derives ordered columns from parents but broadens each non-key field to all supported Arrow scalar families, rather than preserving each parent’s per-column type contract. All columns are marked nullable. The schema check is structural and does not inspect row nulls or values.

The v3 report’s claim that all three findings are resolved is therefore too strong. The reports’ claimed 87 passed / 1 skipped result is not independently verified here; no tests were run for this audit. Historical production M2-F lineage remains **NOT ESTABLISHED**.

## 2. Scope and authorization confirmation

This was a static inspection of source, test definitions, existing reports, and Git metadata. I did not import or execute project modules, run tests, run project scripts, or inspect production artifact contents. No source, tests, configuration, dependencies, existing report, or data file was modified. The only created file is this report.

No raw ASUSE data, master/intermediate contents, production caches, CORE6/P2-DV contents, Validation/Holdout data, or sample-position artifacts were accessed. No gamma, estimator, worker, coordinator, benchmark, pilot, preflight, or production reproduction was run.

## 3. Repository/worktree state

- Branch before audit: `master`
- HEAD before audit: `ff3c0fa455ef82cc821d4e6da31024228e65464b`
- Target report existed before audit: **No**
- Tracked modifications before audit: `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Pre-existing untracked roots/files included `.agents/`, `backend/`, `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json`, `reports/environment/`, `reports/final_ieee_report/`, multiple P2-BENCH/P2-DV reports and outputs, `reports/general_clustering/stage4b_phase2/p2_dv/v2/`, P2 runner/worker source, `src/schememmatch/aggregation_provenance.py`, P2 source, and synthetic tests under `tests/`. Git’s `status --short` represented directory trees as untracked directories; their contents were not altered.
- Existing M2-B/M2-F tracked work and untracked implementation files, reports, tests, Blocker A files, and unrelated project work were treated as pre-existing and preserved.

The final preservation check is in Section 16.

## 4. Files inspected

### Source

- `src/schememmatch/aggregation_provenance.py`: `_safe_relative_path()` (103–128), `_verify_artifact_chain()` (348–509), `build_artifact_manifest()` (511–560), `publish_temp_exclusive()` (620–636), `AggregationRunRecorder.verify_parent_artifact()` (705–726), `record_cache_hit()` (780–807), `mark_failed()` / `mark_complete()` (809–840), `validate_cached_artifact()` (844–935), and `validate_parquet_schema_contract()` (938–999).
- `src/schememmatch/io_utils.py`: `ReaderIssuedValidationScope` (30–42), `issue_validation_scope_for_frame()` (48–82), trace lifecycle/evidence (85–215), strict parser / frame helper (233–342), and `iter_csv_chunks()` (413–469).
- `src/schememmatch/aggregation.py`: `_stream_filtered()` (65–106), `_read_filtered_full()` (109–132), Phase D validators, `aggregate_l11()` (620–716), `load_l3()` (912 onward), and `derive_l2_features()` (935–968).
- `scripts/execute_aggregations.py`: schema definitions (101–261), `_begin_stage()` (291–387), `_record_stage_artifact()` (389–461), `_save()` (463–484), `_skip_if_exists()` (486–521), Phases A–F (527–935), `main()` and failure handling (942–1018).
- `src/schememmatch/config.py`: composite key declaration (`COMPOSITE_KEY`, line 74).

### Tests

- `tests/test_aggregation_provenance_cache.py`
- `tests/test_aggregation_provenance_integration.py`
- `tests/test_strict_numeric_tokens.py`

### Reports

- `p2_strict_numeric_validation_independent_audit_v1.md`
- `p2_strict_numeric_validation_corrective_implementation_v2.md`
- `p2_strict_numeric_validation_corrective_independent_audit_v2.md`
- `p2_strict_numeric_validation_corrective_implementation_v3.md`
- `p2_strict_numeric_validation_production_lineage_v2.md`
- `p2_strict_numeric_validation_remediation_plan_v1.md`
- `p2_strict_numeric_validation_implementation_v1.md`
- `p2_strict_numeric_validation_production_lineage_v1.md`

## 5. PARENT-01 — exact parent-to-child artifact identity

**Finding status: PARTIAL. Core path/hash/size binding is implemented; Windows reparse-point assurance is not established.**

### Requested artifact and sidecar binding

`validate_cached_artifact()` passes its requested `artifact_path` to `_verify_artifact_chain()` as `expected_output_path` (aggregation_provenance.py:895–900). The verifier normalizes the manifest sidecar under the repository root, validates the sidecar path, derives the exact sibling output path, and rejects a sidecar whose declared output path differs (348–395). When an expected output path is supplied, its repository-relative representation must exactly equal the sidecar’s declared output path (391–395). It does not use basename-only equality.

`_safe_relative_path()` rejects absolute/traversal/backslash paths, checks components with `lstat()` for symbolic links, resolves strictly, and ensures the resolved target remains inside the repository (103–128). Manifest paths are emitted in POSIX form (`build_artifact_manifest()`, 542–560). These controls make ordinary symlink and traversal substitution fail closed. However, the check only explicitly recognizes `stat.S_ISLNK`; junction/reparse-point handling is not named or tested. `Path.resolve()` containment and exact path comparisons appear to make ordinary aliases fail, but static inspection cannot establish behavior for all Windows reparse-point types or race conditions. There are no Windows junction/reparse tests in the inspected M2-F test files.

### Recursive parent binding

For each child input, `_verify_artifact_chain()` validates the input path and its current size/hash, derives the sidecar from that exact path, and recursively verifies that sidecar with the input path as `expected_output_path` (415–450). It then compares the child input’s `path`, `sha256`, and `size_bytes` with the recursively verified parent output (451–461). Parent IDs must be unique and map one-to-one to `artifact:<parent>` inputs (415–431). The visiting set rejects cycles (365–368). The originating run must have an acceptable status and matching run/source identity, and exactly one successful stage binding must bind the sidecar path and digest (482–505). Inherited validation evidence is compared with the recursively verified parents (463–480).

`AggregationRunRecorder.verify_parent_artifact()` supplies the expected artifact path, checks artifact and source identity, and requires exactly one corresponding successful stage in the active run (705–726). `_begin_stage()` requires exactly one input path for each declared parent and calls that verifier before creating stage context (execute_aggregations.py:304–316). Cache acceptance reaches the same recursive verifier from `validate_cached_artifact()` (aggregation_provenance.py:895–900), and `_skip_if_exists()` supplies the active stage identity and expected contract (execute_aggregations.py:486–520). Cross-run cache hits pass through `validate_cached_artifact()` before `record_cache_hit()` is called (execute_aggregations.py:500–518; aggregation_provenance.py:780–807).

These checks verify current on-disk bytes and recorded identity. They do not prove the exact bytes a prior child process consumed; the source and input TOCTOU limitation is distinct and remains open (aggregation_provenance.py:138–143).

### Test-code coverage

| Test | Static assertion inspected | Assessment |
|---|---|---|
| `test_parent_graph_is_verified_and_inconsistent_mappings_are_rejected` (cache tests:577–589) | Accepts the corrected synthetic graph; rejects missing, unknown, and duplicate parent declarations. | DIRECT |
| `test_duplicate_parent_input_mapping_is_rejected` (591–601) | Duplicate artifact input ID raises. | DIRECT |
| `test_child_parent_input_must_equal_verified_parent_output` (605–625) | Alters path, hash, or size independently and expects refusal. | DIRECT |
| `test_same_basename_parent_sidecar_output_substitution_fails` (628–642) | Parent sidecar points at same basename in another directory and is rejected. | DIRECT |
| `test_requested_cache_path_must_equal_sidecar_output_path` (644–655) | Requested child output differs from sidecar-bound output and is rejected. | DIRECT |
| `test_missing_parent_artifact_fails_closed` (657–661) | Missing parent output is rejected. | DIRECT |
| `test_parent_artifact_tampering_and_run_binding_fail_closed` (664–685) | Sidecar, output, failed run, and duplicate successful stage binding tampering are rejected. | DIRECT |
| `test_parent_cycle_fails_closed` (687–699) | Synthetic recursive cycle is rejected. | DIRECT |
| `test_synthetic_phase_a_to_f_lineage_and_cross_run_cache_hit` (integration:87–265) | A second run records a verified cache hit via `_begin_stage()` / `_skip_if_exists()`. Its cached D_L5 input is a raw synthetic input and declares no parent. | DIRECT for cross-run cache acceptance; **not** a cross-run parent-graph case |

A missing-parent-sidecar-specific test and Windows junction/reparse tests were not found. Source code fails closed if recursive sidecar resolution encounters a missing/unreadable path; the platform-specific path condition remains unverified.

### Verdict

The original PARENT-01 identity defect is resolved in the recursive verification logic. The full requested assurance is **PARTIAL** because Windows junction/reparse handling is not specifically rejected or tested, and the tests do not combine cross-run cache reuse with a non-empty recursively verified parent graph. No same-basename/path/hash/size bypass was found in the ordinary supported path.

## 6. VALIDATION-01 — reader-issued scope and batch evidence

**Finding status: PARTIAL. The production reader path records completion on exhaustion; the reusable scope contract can be caller-created, mutated, or relabelled.**

### Scope issuance and authenticity

`ReaderIssuedValidationScope` is a mutable dataclass: `batch_ids`, `batch_rows`, `expected_row_count`, and `complete` can be changed after construction (io_utils.py:30–42). `issue_validation_scope_for_frame()` is a public helper accepting a caller-supplied DataFrame, `scope_id`, `source_ref`, and optional expected row count. If omitted, the expected count is set to `len(frame)`; it creates a UUID, one batch, and `complete=True` (48–82). It verifies that the labels match the currently active trace, but it does not verify that the DataFrame came from the named reader/source. Thus an arbitrary caller can mint a “complete” scope for a subset frame and label it with the expected logical source. This is in-process evidence, not authentication.

The CSV chunk reader creates a scope when a matching trace is active, uses its configured path’s basename as `source_ref`, appends sequential integer batch IDs and row counts, and marks the scope complete only after its `for` loop exhausts normally (io_utils.py:435–469). A normal early `break`/generator close or an exception during iteration does not reach the completion assignment. The current Phase A and Phase D reader loops exhaust the reader; `_read_filtered_full()` and `_stream_filtered()` also iterate to completion (aggregation.py:65–132; execute_aggregations.py:545–558, 637–650; aggregate_l11():672–716). `_record_stage_artifact()` then requires `strict_validation_evidence()` before writing a successful stage binding (execute_aggregations.py:389–458). Ordinary interruption therefore does not produce completed reader evidence.

There is no `finally` path that marks a failed/closed generator scope complete; this is fail-closed. The trace is stopped/reset before stage recording and the main failure handler records failure (execute_aggregations.py:401–425, 1004–1018). But a caller holding the mutable scope object can manually set `complete=True` or edit its batch inventory; helper APIs do not make these objects immutable or maintain a private reader registry.

The `source_ref` is a logical basename or manually supplied label, not a path-and-content identity. `_begin_stage()` separately captures input artifact hashes, and `_record_stage_artifact()` recomputes them (execute_aggregations.py:305–308, 441–448), but those are disk observations before/after processing; they do not bind the validator to descriptor-stable bytes actually consumed.

### Batch replay, subsets, and counts

`strict_validation_evidence()` checks successful events, exact declared field names, one scope identity, scope completeness, batch membership, matching element counts, unique scope batch IDs, total observed rows, and identical per-field batch coverage (io_utils.py:113–210). Repeated validation of the same field/batch ID is rejected (148–155). `strict_numeric_frame_column()` checks that the batch ID exists and the scope’s row count equals the DataFrame length, then records the event only after numeric parsing succeeds (io_utils.py:301–342).

These are count/label checks, not row-identity checks. The DataFrame attrs carrying scope and batch ID are mutable. If two batches have equal row counts, a caller can replay one chunk and change its batch attr to the other valid batch ID; current evidence checks accept the label/count shape and has no per-batch row digest or object identity registry. Likewise, a same-length subset/replacement frame may satisfy the row count. A random scope UUID identifies a scope instance, not distinct rows. Out-of-order reader batches are intentionally accepted because events are checked in the scope’s batch order; the current API does not require consumption order.

### Stage-specific path review

| Stage | Current source path | Static assessment |
|---|---|---|
| A_L2_BASE | `execute_aggregations.py:527–561` | Real CSV chunk iterator called for three declared fields; it is exhausted, then row count is asserted as `L2_ROW_COUNT`. Completion relies on the CSV reader’s mutable scope. |
| A_L2_DERIVED | `execute_aggregations.py:564–592`; `aggregation.py:935–968` | Parent L2 artifact is declared/verified; selected columns are loaded and checked against `L2_ROW_COUNT`, then the frame helper mints a complete scope. This verifies count, not exact row sequence against parent bytes. |
| D_L5 | `aggregation.py:161–210` | `_read_filtered_full()` consumes the CSV reader, then validates b4c2/b4c3 on that returned frame before aggregation. |
| D_L6 | `aggregation.py:217–262`; helper 65–106 | Raw L6 stream is fully iterated, filtered by the provided L2 key set, then the filtered result alone is scoped and validated for b5c2/b5c4. The scope is explicitly filtered and is not labeled as all raw rows. It does not independently attest key-row uniqueness or exact membership. |
| D_L7 | `aggregation.py:275–322` | Full reader result, b6c2/b6c3 strict calls before grouping. |
| D_L8 | `aggregation.py:352–407` | Full reader result, item/value strict calls before grouping. |
| D_L9 | `aggregation.py:440–525` | Declared item and value columns are strict-parsed before aggregation; source list in driver is `execute_aggregations.py:672–688`. |
| D_L10 | `aggregation.py:534–589` | Item and value strict calls precede component/subtotal sums. |
| D_L11 | `aggregation.py:620–716` | Each actual chunk validates b10c2 and b10c3–b10c6 before accumulation. The final evidence requires the reader’s completed batch list. |
| D_L12 | `aggregation.py:776–852` | Item, loan amount/code, and interest fields are strict-parsed before aggregation. |
| D_L15 | `aggregation.py:886–905` | Each configured binary field is strict-parsed before conversion; declared list is driver:682–687. |
| B_L3_BASE | `execute_aggregations.py:599–616`; `aggregation.py:912–916` | Explicit `not_applicable`; no successful strict-validation claim. |
| C_L6_ORPHANS | `execute_aggregations.py:623–653` | Explicit `not_applicable`; raw rows are streamed for orphan preservation, not claimed as numeric validation. |
| E_MASTER | `execute_aggregations.py:780–827` | Inherits parent validation evidence. `_begin_stage()` verifies parents and copies their validation summaries (291–355). |
| F_RUN_SUMMARY | `execute_aggregations.py:834–935` | Inherits master evidence; report is written through exclusive byte writer and then recorded. |

The declared Phase D fields are consumed from `AGG_VALIDATION_FIELDS` (execute_aggregations.py:672–713). Actual aggregator paths call the strict helper for the listed columns (aggregation.py references listed in the table). If a declared field is omitted or an extra field is not called, `_record_stage_artifact()` compares observed evidence against the declared contract and fails (execute_aggregations.py:401–426). The integration test duplicates its `FIELDS` mapping (integration.py:30–46) but invokes actual aggregate functions and asserts their declared/observed fields (87–240); a direct static equality test between the driver's field declaration and an independent registry is absent.

### Test-code coverage and gaps

Direct source assertions include expected-field omission (`test_trace_rejects_an_omitted_expected_field`, cache tests:158–171), short subset rejection (`test_full_frame_column_is_accepted_and_subset_is_rejected`, 174–203), duplicate same-batch invocation rejection in single mode and two actual CSV batch IDs (`test_duplicate_invocations_and_replayed_reader_chunk_are_rejected`, 206–239), source-label and supplied-row-count mismatch (`test_scope_source_and_expected_row_contract_reject_arbitrary_label_or_subset`, 241–271), actual synthetic L11 unique reader batches (`test_l11_real_aggregator_records_each_unique_reader_batch`, 274–308), wrong count/failed parser call (`test_wrong_element_count_and_failed_call_do_not_record_success`, 310–327), missing batch/row-total tampering (329–346), per-field batch coverage (349–364), mixed scopes (366–380), L6 filtered scope (383–413), and ContextVar isolation/nested reset (416–445). Integration failure/trace cleanup is covered by `test_mid_stage_failure_resets_trace_and_cannot_complete_run` (integration.py:268–300).

Not covered by assertions: early close/break of the real reader generator; exception halfway through the source iterator; caller mutation of a scope; same-length subset/replacement under one scope; replay of one chunk relabelled with another valid batch ID; reuse/second iteration of the same reader generator; incorrect source path with the same basename; and exact row-sequence binding for A_L2_DERIVED or L6. The v3 integration replaces CSV and filtered-reader functions for most phases (integration.py:140–194), so it exercises stage orchestration and actual aggregators but does not test reader completion for those phases. The separate L11 test uses actual synthetic CSV chunk iteration.

### Verdict

The intended controlled execution path rejects ordinary early termination and parses all listed numeric fields before aggregation. The **reader-issued scope/full-source evidence contract is not fully resolved** because the scope can be minted or modified by callers and batch labels do not prove distinct rows. The evidence supports successful parsing of supplied frames/batches, not authenticated or independently row-bound source coverage.

## 7. SCHEMA-01 — stage-specific expected schemas

**Finding status: PARTIAL. Contracts are wired to the driver, but the E_MASTER type contract is materially broader than its verified parents and all fields are declared nullable.**

### Driver and cache/publication wiring

`_begin_stage()` calls parent verification, computes `_stage_output_schema()`, and stores the contract in the active context and expected cache identity (execute_aggregations.py:291–387). `_skip_if_exists()` passes that expected contract to `validate_cached_artifact()` (486–520). The cache validator recursively verifies bytes and recomputed Parquet metadata, checks `metadata_schema`, and then calls `validate_parquet_schema_contract()` with `expected.output_schema` (aggregation_provenance.py:844–935, 938–999). `_save()` writes a unique sibling temporary Parquet, reads footer metadata, checks the same schema contract, and only then uses exclusive hard-link promotion; it records the artifact after promotion (execute_aggregations.py:463–484; aggregation_provenance.py:620–636).

If schema validation or later validation evidence fails after temporary output promotion, the artifact remains in the unique run staging tree, but `_record_stage_artifact()` does not bind it as a successful artifact and the main handler marks the run failed (execute_aggregations.py:389–461, 1004–1018). Existing destination collisions are refused by `os.link` and are not replaced (aggregation_provenance.py:620–636). This is non-destructive for existing files; platform/filesystem support for hard links is a runtime limitation that fails closed.

The validator rejects missing/unsupported `metadata_schema`, compares recomputed `rows`, ordered `columns`, pandas `dtypes`, and `arrow_schema` against the sidecar, and separately checks expected contract fields (aggregation_provenance.py:402–413, 938–999). It does not load full Parquet values. A schema check is not numeric-value validation or actual key-null validation.

### Inventory: all 14 requested artifacts

The key order is `fsu, segno, sss, estno` (`config.py:74`; `aggregation.py:47`). Unless noted, the contract helper sets Arrow and pandas field metadata `nullable` allowance to `[True]` for **every** field (execute_aggregations.py:172–185). That is a field-schema nullability allowance, not a check that key values are non-null.

| Artifact / stage | Exact ordered columns or derivation | Key and type constraints | Row constraint / contract nature |
|---|---|---|---|
| L2 base / `A_L2_BASE` | Dynamic exact ordered L2 CSV header. | Composite/admin fields use `default_dtype_map`: Arrow string, pandas string/object family. Other fields allow Arrow string/int64/double/bool/null and broad supported pandas families. | Exactly `L2_ROW_COUNT` (712,651 constant). Header-derived, dynamic. |
| L2 derived / `A_L2_DERIVED` | Keys, `ownership_form`, `is_exporter`, `tenure_under_current_owner_at_location`, `b2i215_invalid_year_flag` (execute_aggregations.py:205–218). | Keys Arrow string; category/flag string/null, exporter bool/null, tenure double/null; pandas families string/object, bool/boolean/object, numeric family respectively. | Exactly 712,651. Static ordered columns. |
| L3 base / `B_L3_BASE` | Dynamic exact ordered L3 CSV header. | Same pass-through type families as L2 base. | Exactly 712,651. Header-derived, dynamic. |
| L6 orphans / `C_L6_ORPHANS` | Dynamic exact ordered L6 CSV header. | Same pass-through type families as L2 base. | No fixed count. Header-derived, dynamic. |
| D_L5 | Keys; `l5_record_count`, `l5_record_present`, `opex_total_rs`, `opex_electricity_rs`, `opex_fuel_rs`, `opex_rental_fixed_assets_rs`, `opex_communication_rs`, `opex_banking_commission_rs`, `opex_insurance_rs`, `opex_subtotal_crosscheck_rs`, `opex_distinct_items_count` (`execute_aggregations.py:105–110`). | Keys Arrow string; present bool/null; numeric/count outputs Arrow int64/double/null. pandas families string/object; boolean-like flags; numeric-like measures. | 0–712,651. Static ordered output list. |
| D_L6 | Keys; `l6_record_count`, `l6_record_present`, `receipts_component_sum_rs`, `receipts_subtotal_crosscheck_rs`, `receipts_distinct_items_count` (111–112). | Keys string; presence bool/null; other outputs int64/double/null and numeric-like. | 0–712,651. Static. |
| D_L7 | Keys; `l7_record_count`, `l7_record_present`, `other_receipts_component_sum_rs`, `grants_donations_component_sum_rs`, `other_receipts_subtotal_crosscheck_rs`, `pct_receipts_761`, `_762`, `_763`, `_764` (113–115). | Keys string; presence bool/null; all remaining outputs int64/double/null and numeric-like. | 0–712,651. Static. |
| D_L8 | Keys; `l8_record_count`, `l8_record_present`, `intermediate_consumption_market_rs`, `output_market_rs`, `gross_value_added_market_rs`, `taxes_on_production_rs`, `emoluments_non_market_rs`, `intermediate_consumption_non_market_rs`, `subtotal_non_market_rs`, `net_value_added_non_market_rs`, `pct_block7_761`, `_762`, `_763`, `_764` (116–120). | Keys string; presence bool/null; remaining numeric-like measures allow int64/double/null. | 0–712,651. Static. |
| D_L9 | Keys; `l9_record_count`, `l9_record_present`, `employment_total_from_789`, `employment_total_from_components`, `employment_total_headcount`, `employment_working_owners`, `employment_formal_hired`, `employment_informal_hired`, `employment_unpaid_family`, `employment_other_workers`, `employment_voluntary`, `employment_contractor_based`, `employment_shg_members`, `employment_male_count`, `employment_female_count`, `employment_transgender_count`, `employment_full_time_count`, `employment_part_time_count` (121–129). | Keys string; presence bool/null; remaining numeric-like int64/double/null. | 0–712,651. Static. |
| D_L10 | Keys; `l10_record_count`, `l10_record_present`, `compensation_total_from_939`, `compensation_total_from_components`, `compensation_total_rs`, `compensation_cash_kind_rs`, `compensation_social_security_rs`, `compensation_welfare_rs`, `compensation_working_owner_cash_rs`, `compensation_formal_hired_cash_rs`, `compensation_informal_hired_cash_rs`, `compensation_distinct_items_count` (130–135). | Keys string; presence bool/null; remaining numeric-like int64/double/null. | 0–712,651. Static. |
| D_L11 | Keys; `l11_record_count`, `l11_record_present`, `fixed_assets_owned_market_value_rs_from_1019`, `fixed_assets_owned_market_value_rs_from_components`, `fixed_assets_owned_market_value_rs`, `fixed_assets_hired_market_value_rs`, `fixed_assets_net_additions_owned_rs`, `fixed_assets_rent_payable_hired_rs`, `fixed_assets_land_owned_market_value_rs`, `fixed_assets_land_hired_market_value_rs`, `fixed_assets_land_rent_payable_rs`, `fixed_assets_distinct_categories` (136–142). | Keys string; presence bool/null; remaining numeric-like int64/double/null. | 0–712,651. Static. |
| D_L12 | Keys; `l12_record_count`, `l12_record_present`, `outstanding_loan_total_from_1119`, `outstanding_loan_total_from_components`, `outstanding_loan_total_rs`, `outstanding_loan_interest_total_rs`, `loans_source_count`, `loans_collateral_free_or_subsidized_any`, `loans_advanced_from_1129`, `loans_advanced_from_components`, `loans_advanced_total_rs`, `loans_advanced_interest_total_rs` (143–148). | Keys string; `l12_record_present` and `loans_collateral_free_or_subsidized_any` bool/null; other outputs numeric-like int64/double/null. | 0–712,651. Static. |
| D_L15 | Keys; 22 configured ICT booleans (`ict_has_web_presence`, `ict_has_intranet`, `ict_received_orders_internet`, `ict_placed_orders_internet`, `ict_connection_narrowband`, `ict_connection_fixed_broadband`, `ict_connection_mobile_broadband`, `ict_has_lan`, `ict_has_extranet`, `ict_item_1311`–`ict_item_1319`, `ict_recruitment_via_internet`, `ict_staff_training`, `ict_item_1323`, `ict_item_1324`); `l15_record_present` (149–156). | Keys string; all `ict_*` plus presence bool/null; remaining pandas families boolean-like. | 0–712,651. Static ordered list. |
| Master / `E_MASTER` | Ordered union of parent sidecar column names in declared join order, excluding `sch, sec, nssreg, dist, strm, sstrm, subrnd, sro, level, mlt` (236–260). | Keys Arrow string. **Every non-key column** permits Arrow string/int64/double/bool/null and pandas string/object/numeric/boolean families, without carrying the individual parent field’s allowed type forward. | Exactly 712,651. Parent-derived ordered columns, but type contract is broad. |

The `F_RUN_SUMMARY` markdown report is outside this 14-artifact Parquet inventory; `_stage_output_schema()` returns `None` for it (test source asserts this at cache tests:778–792). Its writer is exclusive, and its provenance is recorded separately.

### Type/nullability assessment

For D outputs, numeric fields cannot structurally be Arrow strings or booleans: the generated contract gives them int64/double/null; flags receive bool/null (execute_aggregations.py:219–235). Key fields are Arrow string. However, the contract helper allows pandas `object` for numeric-like and boolean-like fields and marks every field nullable. The Arrow family narrows actual Parquet Arrow types, but no row-level null count is checked by this structural metadata path.

The main weakness is E_MASTER: its contract reads each parent’s recorded column names after `_begin_stage()` verifies the parents, but it discards each column’s parent Arrow type, pandas dtype family, and nullability and replaces them with broad type unions (execute_aggregations.py:236–260). A wrong string or boolean type for a numeric master feature can therefore fit the broad schema family. Join promotion may require a controlled union of known parent types, but the current code does not calculate that union per column or reject incompatible parent types. Thus a self-consistent master with incorrect per-feature types can satisfy the expected contract. This is a confirmed schema-contract weakness.

For pass-through tables, ordered names are independently derived from the declared input header, but non-key type families are broad rather than per-column expectations. That may be intentional for CSV inference, yet it means these contracts establish allowed reader scalar families, not the semantic type of every source field. No raw or production rows were inspected to assess actual type distributions.

### Test-code coverage

- `test_parquet_metadata_is_recomputed_and_mismatches_fail_closed` (cache tests:701–736): direct wrong row count, missing/extra/order/type errors via changed Parquet, missing metadata, malformed Parquet, sidecar metadata tampering, unsupported metadata version.
- `test_expected_stage_output_schema_is_checked_on_cache_acceptance` (739–750): direct utility-to-cache schema mismatch refusal.
- `test_parquet_schema_contract_accepts_expected_schema_and_rejects_differences` (752–776): direct order/type-family/version rejection.
- `test_stage_schema_contracts_are_distinct_and_integration_uses_all_stages` (778–792): checks nine D stage keys, D_L5/D_L6 contract inequality, and F summary schema absence; it does not independently assert every contract’s full field/type/nullability map.
- `test_synthetic_phase_a_to_f_lineage_and_cross_run_cache_hit` (integration:87–265): drives actual stage functions and `_save()` for synthetic inputs; all stage output schemas must pass the write path to reach completion. It does not exercise a cross-run E_MASTER cache hit or independently verify all expected schema entries against a separately defined schema source.
- `test_phase_a_to_e_legacy_cache_is_rejected_without_running_aggregator` and `test_phase_d_legacy_cache_does_not_call_aggregator` (cache tests:861–922): cache refusal happens before an aggregation call for legacy files. These test missing provenance, not schema-invalid artifacts with otherwise valid sidecars through every stage.

No test was found that constructs two different parent schemas for the same E_MASTER field and proves incompatible types are rejected. No test directly asserts that every non-key master field retains the verified parent’s type family. Tests are synthetic source definitions only; they were not run in this audit.

### Verdict

Stage-specific expected schema is connected to actual stage setup, cache acceptance, and new Parquet write validation for the requested 14 artifacts. Metadata version checks are present. But the contract does not fully enforce parent-derived per-column types for E_MASTER; nullable flags are permissive, and null values are not checked by design. **SCHEMA-01 is PARTIAL, not fully resolved.**

## 8. Reader lifecycle and batch evidence analysis

The normal `iter_csv_chunks()` generator is fail-closed on partial consumption because `complete=True` appears after the `for` loop (io_utils.py:450–469). Normal early close, `break`, and mid-iteration read failure do not reach that line. Full-scan helpers retain the scope and require completion before returning a frame (aggregation.py:94–105, 125–131); `strict_validation_evidence()` also rejects `complete=False` (io_utils.py:135–170). A failed parse appends no event because `strict_numeric_frame_column()` appends only after `strict_numeric_series()` returns (301–337). The driver failure handler resets the active trace and marks the run failed (execute_aggregations.py:1004–1018).

The critical limit is the alternative frame-scope helper. It takes a DataFrame from the caller and declares it complete with one batch; its default expected row count is simply that frame’s length (io_utils.py:48–82). In addition, scope objects and `DataFrame.attrs` are mutable. Validation counts do not bind rows to reader output. A same-length replacement can pass the count checks, and an equal-sized chunk can be replayed under a changed valid batch label. So the normal driver’s reader exhaustion is useful evidence, but it does not make the generic contract resistant to accidental or deliberate scope fabrication within the process.

L6 is correctly labeled as a filtered logical scope in orchestration (execute_aggregations.py:709–712); `_stream_filtered()` exhausts raw L6 before minting the filtered result frame (aggregation.py:75–105). This is evidence that the implemented function follows the intended filter path, not an independent proof that every row in the resulting frame is distinct or exactly the L2-matched population. L11’s real synthetic aggregator test covers unique reader-issued sequential chunks; no source-row digest or anti-replay binding exists.

## 9. Synthetic test-code coverage assessment

Coverage below is from static inspection of assertions, not test execution.

| Invariant | Test evidence | Rating |
|---|---|---|
| Valid recursive parent graph | `test_parent_graph_is_verified_and_inconsistent_mappings_are_rejected` | DIRECT |
| Same-basename substitution | `test_same_basename_parent_sidecar_output_substitution_fails` | DIRECT |
| Child parent path/hash/size exactness | `test_child_parent_input_must_equal_verified_parent_output` | DIRECT |
| Requested artifact path binding | `test_requested_cache_path_must_equal_sidecar_output_path` | DIRECT |
| Missing parent artifact | `test_missing_parent_artifact_fails_closed` | DIRECT |
| Missing parent sidecar | No named specific case; recursive safe path error should reject | MISSING test; source fail-closed path exists |
| Duplicate/missing parents | `test_parent_graph_is_verified_and_inconsistent_mappings_are_rejected`; duplicate input test | DIRECT |
| Failed run / duplicate stage binding / parent tamper | `test_parent_artifact_tampering_and_run_binding_fail_closed` | DIRECT |
| Cycle | `test_parent_cycle_fails_closed` | DIRECT |
| Cross-run cache hit | `test_synthetic_phase_a_to_f_lineage_and_cross_run_cache_hit` | DIRECT, but no non-empty recursive parent graph in that hit |
| Actual reader early close/exception | No test found | MISSING |
| Subset frame shorter than issued frame | `test_full_frame_column_is_accepted_and_subset_is_rejected` | DIRECT |
| Same-length subset/replacement under original scope | No test found | MISSING |
| Replayed batch with different valid batch label | No test found | MISSING |
| Duplicate same batch event/missing batch | `test_duplicate_invocations_and_replayed_reader_chunk_are_rejected`; `test_scope_rejects_missing_batch_and_incorrect_reader_row_total` | DIRECT for unchanged label / missing coverage |
| Failed parser does not record success | `test_wrong_element_count_and_failed_call_do_not_record_success`; integration failure test | DIRECT |
| L6 filtered scope distinction | `test_l6_filtered_scope_is_not_attested_as_full_raw_input` | DIRECT |
| L11 actual unique reader chunks | `test_l11_real_aggregator_records_each_unique_reader_batch` | DIRECT for synthetic reader path |
| ContextVar isolation/nested reset | `test_trace_isolation_between_contexts_and_nested_reset` | DIRECT |
| Expected schema mismatch and footer metadata | Metadata and schema cache tests cited in Section 7 | DIRECT at utility/cache API |
| Per-field E_MASTER parent schema compatibility | No test found | MISSING |
| Stage-specific schema wiring | Integration calls actual stage functions and `_save`; distinct-schema test checks only selected contracts | INDIRECT for write path; PARTIAL for exhaustive contract verification |
| Failure cannot complete run | `test_mid_stage_failure_resets_trace_and_cannot_complete_run` | DIRECT |

The v3 report records `87 passed, 1 skipped` for a combined focused command and notes earlier integration fixture failures. Those are **implementation-report claims only**. This audit executed no test suite and does not independently confirm those outcomes.

## 10. Driver/cache/publication integration

- `_begin_stage()` hashes/identifies inputs, resolves each parent, generates the expected schema, and starts a strict-validation trace for passed stages (execute_aggregations.py:291–387).
- New Parquet writes are confined beneath the active run root (463–479). A unique `.partial` sibling is written and schema-checked before exclusive hard-link publication. `_record_stage_artifact()` then checks validation evidence and re-identifies inputs before writing its sidecar/run binding (389–484).
- Cache acceptance requires the active stage context; `CACHE_HIT_VERIFIED` stops the empty new trace and records reuse metadata only after recursive validation (486–520).
- `record_cache_hit()` records the old run/artifact manifest path and digest in the new run (aggregation_provenance.py:780–807).
- Run success is prohibited with an active stage or any failed stage; run failure is recorded on exceptions (aggregation_provenance.py:809–840; execute_aggregations.py:1004–1018).
- There is no automatic deletion or replacement fallback. A failure after output promotion can leave an unbound artifact in that run’s staging directory; it does not create a successful stage/run binding. This is preserved failure evidence, not a published successful cache parent.
- `_stage_output_schema()` returns `None` for unregistered stage IDs, including F_RUN_SUMMARY. The 14 specified Parquet IDs are registered; unexpected future stage IDs could lack a schema unless the caller explicitly checks for `None`. Current named Phase A–E Parquet paths are all mapped.

## 11. Remaining limitations

1. **Validation evidence is not authenticated.** Scope issuance is an in-process helper; mutable tokens and counts do not establish source row uniqueness or consumed-byte identity.
2. **Windows path aliasing is not fully characterized.** Symbolic links are explicitly checked; junction/reparse-point behavior and races are not tested. Exact path and resolved containment checks are present, but platform proof is absent.
3. **E_MASTER per-column types are overbroad.** Parent-derived ordering is checked, but parent field type families are discarded and replaced with universal supported families for non-key fields.
4. **Nullability is permissive.** Every generated field contract currently allows Arrow `nullable=True`; structural metadata does not calculate null counts. Key-value null checks belong to a separate content-quality check and were not performed here.
5. **Source/input identity is best-effort.** `build_source_identity()` explicitly hashes current disk bytes and disclaims loaded-code / consumed-input identity (`aggregation_provenance.py:131–181`). Driver input rehashing before/after a stage does not close TOCTOU or bind a file descriptor to parser reads.
6. **Historical production lineage remains unestablished.** M2-F v2 states no production run ID/parser digest/validation attestation binds the cached outputs to the strict implementation. Synthetic tests do not change that status.
7. **Other blockers remain separate:** M2-E Discovery membership evidence, Stage 1B full-master-loading discrepancy, Blocker A P2 identity, approval trust, fresh preflight, and separate P2-BENCH/P2-PILOT authorization were not evaluated or altered here.

## 12. Findings register

| ID | Severity | Status | Finding and narrow follow-up |
|---|---|---|---|
| PARENT-01 | Medium | PARTIAL | Exact sidecar/request/parent-input path-hash-size equality and recursive run/stage binding are present. Add Windows junction/reparse-specific canonical path tests and a cross-run cache test with a recursive parent graph; keep disk-byte/TOCTOU caveat separate. |
| VALIDATION-01 | High | PARTIAL | Normal CSV completion is exhaustion-gated, but generic frame scopes are caller-minted, scope/batch state is mutable, and equal-sized replay/replacement is not detected. Use a private reader-issued registry or immutable reader tokens bound to batch identity and expected scope; test early close/errors, mutation, relabelled replay, and same-length replacements. Do not call this cryptographic authentication. |
| SCHEMA-01 | Medium | PARTIAL | Driver cache/write wiring and metadata version checks exist. E_MASTER type constraints are broadened across parent fields and all columns are nullable. Compose type families per column from verified parents and reject incompatible promotions; add master-specific positive/negative schema tests. |
| IDENTITY-01 | Medium | DOCUMENTED LIMITATION | Current disk hashes expressly do not prove exact loaded code/input bytes consumed. Immutable snapshots or descriptor-bound reads require a separate design/authorization. |
| HISTORY-01 | High | NOT VERIFIED | No evidence inspected here establishes that historical cached production artifacts passed through M2-B strict validation. M2-F v2 classifies lineage as open; no production artifact was inspected. |

## 13. Required corrections before production reproduction

Before relying on M2-F as a complete provenance assurance contract:

1. Make reader scope issuance non-forgeable through ordinary public helper arguments within the process, or narrow the claim to counts over caller-supplied frames. Bind each batch to a reader-owned immutable identity and prevent mutable attr relabelling/replay.
2. Add actual reader lifecycle tests for early close, mid-read exception, and successful exhaustion, plus equal-size chunk replay, scope mutation, and same-length row substitution cases.
3. Derive E_MASTER per-field Arrow/pandas allowed types from verified parent contracts and define compatible join promotion explicitly. Do not replace source field types with a universal set.
4. Add Windows-specific reparse/junction tests or explicit platform-safe rejection for path components; retain fail-closed behavior when the platform cannot establish safe canonical paths.
5. Keep the loaded-code/consumed-input TOCTOU caveat explicit. A future stronger identity design needs separate authorization.

These are implementation assurance recommendations. This audit does not authorize production revalidation, rebuild, or P2 execution.

## 14. Overall implementation acceptance decision

`CONDITIONALLY ACCEPTED — SPECIFIC ASSURANCE GAPS REMAIN`

The implementation closes the core PARENT-01 byte-identity mismatch and adds actual driver-level schema wiring. It does not fully establish reader-issued source-scope identity against a caller-created/mutated frame or relabelled batch. E_MASTER expected types are not carried forward from the verified parents. Therefore all three findings are not independently resolved to the stated acceptance standard. The issues are bounded and correctable, but must remain visible before treating the M2-F implementation assurance as complete.

## 15. Historical production-lineage status

`M2-F OPEN — strict-validation production lineage not established`.

The M2-F v2 report records that current source implementation and synthetic tests exist, while historical production aggregation run/source identity/strict-validation attestation is absent. No production artifact contents or execution records were opened in this audit. Nothing in this review proves that cached historical outputs were generated or revalidated using the strict validator.

## 16. Final preservation verification

- Branch before/after: `master`.
- HEAD before/after: `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- Initial tracked modifications remain the same five paths listed in Section 3; no source, test, configuration, dependency, or existing report was edited.
- Pre-existing untracked files/directories remain preserved. The only new path is this audit report inside the already-untracked `reports/general_clustering/stage4b_phase2/p2_dv/v2/` directory.
- No tests or project scripts were executed; no modules were imported for execution.
- No protected or production data/artifacts were accessed.
- Nothing was staged or committed; no reset, clean, stash, checkout, deletion, or overwrite occurred.

