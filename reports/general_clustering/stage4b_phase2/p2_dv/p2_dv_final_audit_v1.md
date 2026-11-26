# P2-DV Final Audit and Git Checkpoint Review

**Audit scope:** Read-only review of the P2-DV extraction implementation, existing execution report and manifest, and current Git state. No source CSV, D/V matrix, generated Parquet data, Holdout information, or checksum-bearing data artifact was opened or recomputed during this audit. No extraction or test was rerun.

## Extraction implementation audit

### Keys and split restriction

The implementation is `scripts/experiments/general_clustering/build_stage4b_p2_dv_representations.py`. It imports the existing Phase 1 key serializer and normalizer without invoking the Phase 1 `main()` or manifest-based key selection. Its only extraction allowlists come from the separate Stage 1B Discovery and Validation matrices, read for their four key components and six approved numerical columns. It rejects overlapping split keys and compares each raw-source key to the appropriate D/V allowlist.

Key composition uses the established `fsu`, `segno`, `sss`, `estno` ordering and U+001F separator. Source key components are decoded strictly as UTF-8, must be non-empty and are not stripped or cast. Quoted source key components are rejected because the parser cannot establish exact component preservation for them. Matrix-side component validation checks empty values but does not explicitly reject whitespace-only components; the completed exact reconciliation and key validation are reported as passing, but adding symmetric component-level whitespace validation would strengthen the reusable script.

### CSV parser and access boundary

The header is parsed separately. The recorded header positions are key fields 0, 9, 10, 11 and selected categorical fields 14, 18, 36, 37, 41. To reach non-contiguous key fields, the parser structurally recognizes CSV separators and quote syntax in intervening columns, without decoding or capturing their values. After a key miss, it discards the remaining bytes without decoding or retaining field values. For a D/V key match, it traverses the intervening CSV structure to capture only the five approved source cells; it does not store the other matched-row values.

The matched-cell parser supports quoted commas, doubled quote escapes, LF and CRLF record endings, and quoted multiline selected fields. It uses strict UTF-8 decoding for key and selected category bytes; malformed selected rows stop extraction. Multiline fields before the complete key is available stop extraction safely. The opaque-tail discard routine tracks quotes so a quoted newline does not end the record prematurely.

**Residual parser issue:** Opaque-tail quote tracking toggles on quote bytes without validating that a quote occurs at a legal CSV field boundary or that a closing quote is followed only by a delimiter/record end. A malformed unmatched row can therefore make the boundary tracker continue across a later record (or treat a later newline as a boundary) rather than immediately rejecting malformed quote structure. The successful D/V reconciliation is strong output evidence, but does not prove all malformed unmatched tails are handled safely. The synthetic self-check does not exercise invalid quote placement, quoted commas, doubled quotes, CRLF, or chunk-boundary quote escapes. The existing self-check does cover a synthetic key/mapping row, invalid UTF-8 in an unmatched tail, and a quoted multiline opaque tail.

The access amendment report accurately states that the raw L2 CSV was scanned sequentially under the amended authorization; it does not claim that the CSV was not scanned. The implementation does not retain or log unmatched keys, unmatched record counts, or unmatched feature values. It logs only D/V matched totals and final paths. It does not open the Stage 1A manifest or parse Holdout features. The prior Holdout key-prefix exception is used only for transient allowlist membership checks.

### Semantics, mapping and P2-REP integration

The script reuses the Phase 1 `normalize()` logic and NIC section crosswalk. The audited feature manifest identifies `ownership_form` from `b2i204` (gender-neutral collapse of raw codes 1/2/3 to `PROPRIETARY`), `nic_section` from `b2i202a`, and the documented Yes/No mappings for `b2i227`, `b2i222`, and `b2i223`. `b2i209`, `b2i210`, sensitive/contextual variables, administrative fields, and `mlt` are excluded.

Discovery vocabulary is built from valid mapped Discovery values in Phase 1 category order. Validation is checked against that frozen vocabulary; unseen levels are rejected rather than pooled or added. The P2-REP validators check exact mixed feature order, categorical indices, dtypes, finite numerical values, category membership, and sidecar ordering. The script compares the numerical arrays against the selected source matrix columns before writing.

## Output and provenance review

The existing validation report and manifest agree on:

- Discovery: 463,255 rows; Validation: 99,255 rows.
- Categorical extracts: six columns in the required key-plus-five-feature order.
- Mixed representations: eleven columns in committed P2-REP order; categorical indices `[6, 7, 8, 9, 10]`.
- Separate, unique, complete D/V key sidecars in their own matrix order.
- Six finite float64 numerical features preserved unchanged.
- Five non-empty categorical features and no unknown Validation category.
- Discovery-derived frozen vocabulary and separate D/V distributions.

The manifest records Python 3.11.9 and package versions, transformation/scaler provenance, D/V matrix checksums, and checksums for the six D/V data outputs plus the mapping and distribution outputs. This review did not reopen outputs or recalculate hashes; checksum values are accepted as execution-record evidence only. No Holdout checksum appears in the manifest.

The Discovery vocabulary records six observed ownership labels (SHG is a valid Phase 1 level but was not observed in Discovery), 15 observed NIC sections, and both levels for each Yes/No indicator. The distribution tables cover all rows in their respective splits according to the recorded validation report.

## Git checkpoint preparation

`git status --short` shows no staged or tracked modifications. `git diff --stat` is empty and `git diff --cached --name-status` is empty. P2-DV execution files and numerous earlier planning/review files are untracked. The `.gitignore` excludes `.venv*`, `.tmp/`, logs, `data/processed/`, and Parquet files; the D/V Parquet outputs are ignored. No files were staged or committed.

### Proposed exact P2-DV execution checkpoint paths

After resolving the parser finding and completing a fresh review, the execution checkpoint should contain only:

1. `scripts/experiments/general_clustering/build_stage4b_p2_dv_representations.py`
2. `reports/general_clustering/stage4b_phase2/p2_dv_access_boundary_amendment_v1.md`
3. `reports/general_clustering/stage4b_phase2/p2_dv/discovery_category_mapping_v1.json`
4. `reports/general_clustering/stage4b_phase2/p2_dv/discovery_categorical_distributions_v1.csv`
5. `reports/general_clustering/stage4b_phase2/p2_dv/validation_categorical_distributions_v1.csv`
6. `reports/general_clustering/stage4b_phase2/p2_dv/p2_dv_representation_manifest_v1.json`
7. `reports/general_clustering/stage4b_phase2/p2_dv/p2_dv_validation_report_v1.md`
8. `reports/general_clustering/stage4b_phase2/p2_dv/p2_dv_final_audit_v1.md`

No new configuration file was created for P2-DV; the implementation uses the already committed P2-REP schema and existing Phase 1 manifest/code. Do not stage the generated Parquet representations, categorical extracts, or key sidecars. Keep `.agents/`, `.tmp/`, environment/cache files, the earlier BLOCKED construction report, the source-inventory/handover documents, and unrelated Phase 2 planning/review files out of this execution checkpoint. The BLOCKED report is historical but its status is superseded by the amended access authorization and completed execution.

## Findings and unresolved risks

- **PASS:** Split-specific D/V allowlists, exact key serialization, separate extraction, frozen vocabulary, and numerical value preservation are implemented and supported by the existing execution record.
- **PASS:** The access-boundary report distinguishes the authorized key-prefix scan from prohibited Holdout feature access and does not conceal the raw CSV scan.
- **PASS:** The recorded schemas, row counts, output checksum inventory, and P2-REP validation statements are internally consistent. Checksums were not recalculated for this review.
- **ISSUE REQUIRING FIX BEFORE CHECKPOINT:** Harden the opaque-tail CSV state machine so malformed quote placement is rejected deterministically rather than merely toggling quote state. Add synthetic coverage for quoted commas, escaped quotes, CRLF and LF, malformed quote structures, and boundaries crossing reader chunks. Add whitespace-only matrix key-component rejection for symmetry with source key validation.

The project data outputs remain in the ignored processed-data directory and are not candidates for Git. No Holdout feature values or protected experiment artefacts were accessed during this review.

NOT_READY_FOR_GIT_CHECKPOINT
