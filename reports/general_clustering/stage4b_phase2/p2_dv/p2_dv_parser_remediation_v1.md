# P2-DV Parser and Key-Validation Remediation

## Scope and restrictions

This remediation changed only the extraction script's byte-parser/key-validation logic and added synthetic tests. The raw extraction script was not run. No ASUSE CSV, D/V matrix, real establishment key, split manifest, Holdout information, generated P2-DV output, or checksum was accessed. No model or estimator operation was performed and no dependency was installed or upgraded.

## Original findings and corrections

### Opaque-tail CSV state

The previous `discard_to_record_end()` toggled quote state for each quote byte without validating whether a quote was legal at a field boundary or whether trailing characters followed a close quote. This could let malformed unmatched rows alter record boundaries.

The parser now uses `_read_csv_cell()` as the shared byte-level state machine for selected fields and opaque tail traversal. It enforces these transitions:

- At a field start, a quote opens a quoted field; commas, LF, CRLF, and empty fields are recognized as structural delimiters.
- Inside a quoted field, commas and line endings remain content; doubled quotes (`""`) become one quote byte when capture is enabled.
- Outside a quoted field, a quote in an unquoted field is an error.
- After a closing quote, only comma, LF, CRLF, or EOF is accepted. Spaces and other trailing bytes are not trimmed or normalized.
- Unclosed quotes, bare CR outside quotes, malformed quote placement, and invalid post-quote characters raise deterministic `P2DVError` messages. The parser does not seek a later newline to recover.

LF and CRLF endings, quoted multiline fields, quoted commas, escaped quotes, consecutive records, and delimiters split across reader chunks are covered by fabricated byte-buffer tests. The implementation decodes only the explicitly selected source cells and key components; `capture=False` returns no field bytes while checking structural delimiters and quoting. Unmatched rows never reach `_map_selected_cells()` or `phase1.normalize()`.

### Key components

`_validate_key_component()` is shared by source-decoded strings and matrix-side components. It accepts only exact `str` values and rejects empty or whitespace-only strings without stripping or changing valid values. `_decode_key_component()` now rejects non-byte inputs cleanly, applies strict UTF-8 decoding, rejects quoted key components as before, and delegates to the shared string validator. Matrix-side values use the same validator before composite-key construction.

Composite key serialization remains the established order `fsu`, `segno`, `sss`, `estno`, joined by U+001F. Unmatched components are dropped from the scan loop immediately after a no-match result; their category values are neither decoded nor returned.

## CSV dialect assumptions and limitations

The parser preserves the existing comma-delimited, double-quote CSV dialect, permits doubled quote escapes and quoted multiline fields, and supports LF and CRLF record endings. It deliberately rejects bare CR record endings, quoted key components, malformed quoting, and whitespace after a closing quote. These rules are explicit and fail closed; no source file was reopened to reassess the source dialect during this code-only task.

The test proving opaque unmatched handling uses an invalid UTF-8 payload containing a quoted comma and multiline field, and replaces the Phase 1 category normalizer with a failure sentinel. It verifies the unmatched path returns no categories, does not invoke the category decoder, and advances to the next record. As with any buffered stream reader, input bytes transiently occupy the bounded I/O buffer; no unmatched cell value is captured in a parser result, decoded, logged, or stored in an output structure.

## Synthetic execution

Command:

`D:\Unsupervised\.venv_kprototypes\Scripts\python.exe -m pytest -v tests/general_clustering/test_stage4b_p2_dv_parser.py`

Result: **36 passed, 0 failed, 0 skipped; exit code 0; 0.68 seconds.** All fixtures use in-memory fabricated bytes or fabricated key components. The tests invoke the actual parser and key-validation functions in `build_stage4b_p2_dv_representations.py`.

Individual outcomes:

| Test node | Result |
|---|---|
| `test_quoted_comma_is_cell_content` | PASS |
| `test_doubled_quote_escape_is_unescaped_once` | PASS |
| `test_lf_and_crlf_record_endings[\\n]` | PASS |
| `test_lf_and_crlf_record_endings[\\r\\n]` | PASS |
| `test_quoted_multiline_field_preserves_newline_bytes` | PASS |
| `test_malformed_quote_or_record_structure_fails_closed[unclosed]` | PASS |
| `test_malformed_quote_or_record_structure_fails_closed[quote-in-unquoted]` | PASS |
| `test_malformed_quote_or_record_structure_fails_closed[post-close-character]` | PASS |
| `test_malformed_quote_or_record_structure_fails_closed[post-close-bare-CR]` | PASS |
| `test_malformed_quote_or_record_structure_fails_closed[bare-CR]` | PASS |
| `test_empty_fields_are_permitted_at_delimiters` | PASS |
| `test_multiple_consecutive_records_parse_in_order` | PASS |
| `test_doubled_quote_split_across_reader_chunks` | PASS |
| `test_crlf_split_across_reader_chunks` | PASS |
| `test_quoted_field_split_across_reader_chunks` | PASS |
| `test_valid_quoted_record_parses_next_record_correctly` | PASS |
| `test_malformed_unmatched_record_is_rejected_without_newline_recovery` | PASS |
| `test_unmatched_payload_is_not_decoded_or_returned` | PASS |
| `test_matched_row_extracts_only_selected_cells_and_maps_them` | PASS |
| `test_source_and_matrix_key_policies_reject_empty_or_whitespace[empty]` | PASS |
| `test_source_and_matrix_key_policies_reject_empty_or_whitespace[space]` | PASS |
| `test_source_and_matrix_key_policies_reject_empty_or_whitespace[tab]` | PASS |
| `test_source_and_matrix_key_policies_reject_empty_or_whitespace[unicode-space]` | PASS |
| `test_source_and_matrix_key_policies_reject_empty_or_whitespace[mixed-whitespace]` | PASS |
| `test_source_key_decoder_rejects_non_bytes_cleanly[None]` | PASS |
| `test_source_key_decoder_rejects_non_bytes_cleanly[int]` | PASS |
| `test_source_key_decoder_rejects_non_bytes_cleanly[float]` | PASS |
| `test_source_key_decoder_rejects_non_bytes_cleanly[bool]` | PASS |
| `test_source_key_decoder_rejects_non_bytes_cleanly[bytearray]` | PASS |
| `test_matrix_key_component_rejects_non_string_values[None]` | PASS |
| `test_matrix_key_component_rejects_non_string_values[int]` | PASS |
| `test_matrix_key_component_rejects_non_string_values[float]` | PASS |
| `test_matrix_key_component_rejects_non_string_values[bool]` | PASS |
| `test_matrix_key_component_rejects_non_string_values[bytes]` | PASS |
| `test_valid_key_components_preserve_exact_string_identity` | PASS |
| `test_key_serialization_order_and_separator_remain_unchanged` | PASS |

Pytest's actual parametrized node IDs are preserved in the execution output; the bracket labels above summarize those synthetic parameter values.

## Verification and modified paths

`git diff --check` passed. A trailing-whitespace/newline check was also applied to the modified script, test file, and this report. Existing P2-DV data and reports were not opened or modified. No staging or commit occurred.

Modified:

- `scripts/experiments/general_clustering/build_stage4b_p2_dv_representations.py`

Created:

- `tests/general_clustering/test_stage4b_p2_dv_parser.py`
- `reports/general_clustering/stage4b_phase2/p2_dv/p2_dv_parser_remediation_v1.md`

P2-DV extraction was not repeated. This code-only remediation is ready for a fresh independent read-only review.
