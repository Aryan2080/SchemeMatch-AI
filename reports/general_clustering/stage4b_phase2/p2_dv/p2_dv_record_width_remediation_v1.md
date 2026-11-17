# P2-DV Record-Width Validation Remediation

## Changes made

The CSV header is now parsed by `_parse_header_bytes()` using the strict byte-level CSV parser. It rejects malformed quoting, invalid UTF-8, empty or duplicate header names, and returns the header's actual field count. Before scanning records, the extractor verifies that the parsed width includes all required key and categorical columns.

Each source row is wrapped in `CSVRecordReader` initialized with that header-derived count. `_read_key_prefix()`, `_read_selected_source_cells()`, and `discard_to_record_end()` all use the same record reader, which counts every field whether captured or opaque.

- A record ending early by LF, CRLF, or EOF fails with expected and observed counts.
- A comma after the expected final field fails immediately as an extra-column record. No recovery is attempted.
- Empty fields, including trailing empty fields, count toward width.
- Unmatched rows are structurally checked with `capture=False`; values are not decoded, returned or passed to the category mapping functions.
- Matched rows count the key prefix, selected categories and all remaining fields before acceptance.
- A short record ending at the last selected categorical field is rejected before the next record can be read.

The prior quote state, doubled-quote, quoted multiline, LF/CRLF and buffer-boundary behavior remains in the shared byte parser. Composite keys remain ordered `fsu`, `segno`, `sss`, `estno` and joined with U+001F.

The script's in-memory `--self-test` fixture was updated to provide a header-width row, but it was not executed because the authorized test command was limited to the dedicated pytest file.

## Synthetic test execution

Environment: `.venv_kprototypes` (Python 3.11.9).

Command:

`D:\Unsupervised\.venv_kprototypes\Scripts\python.exe -m pytest -v tests/general_clustering/test_stage4b_p2_dv_parser.py`

Final run: **47 passed, 0 failed, 0 skipped; exit code 0; 1.57 seconds.** The preceding attempt had 46 passed and one test-harness assertion failure because the test called `read_byte()` on the `CSVRecordReader` wrapper. The assertion was corrected to use its underlying byte reader, and the complete dedicated file was rerun successfully.

Every final collected test case passed:

| Test case(s) | Individual result |
|---|---|
| `test_quoted_comma_is_cell_content` | PASS |
| `test_doubled_quote_escape_is_unescaped_once` | PASS |
| `test_lf_and_crlf_record_endings` (`LF`, `CRLF`) | PASS, PASS |
| `test_quoted_multiline_field_preserves_newline_bytes` | PASS |
| `test_malformed_quote_or_record_structure_fails_closed` (unclosed quote; quote in unquoted field; post-close character; invalid post-close CR; bare CR) | PASS for all 5 cases |
| `test_empty_fields_are_permitted_at_delimiters` | PASS |
| `test_multiple_consecutive_records_parse_in_order` | PASS |
| `test_doubled_quote_split_across_reader_chunks` | PASS |
| `test_crlf_split_across_reader_chunks` | PASS |
| `test_quoted_field_split_across_reader_chunks` | PASS |
| `test_valid_quoted_record_parses_next_record_correctly` | PASS |
| `test_malformed_unmatched_record_is_rejected_without_newline_recovery` | PASS |
| `test_unmatched_payload_is_not_decoded_or_returned` | PASS |
| `test_matched_row_extracts_only_selected_cells_and_maps_them` | PASS |
| `test_source_and_matrix_key_policies_reject_empty_or_whitespace` (empty; spaces; tab; Unicode whitespace; mixed whitespace) | PASS for all 5 cases |
| `test_source_key_decoder_rejects_non_bytes_cleanly` (`None`; integer; float; Boolean; bytearray) | PASS for all 5 cases |
| `test_matrix_key_component_rejects_non_string_values` (`None`; integer; float; Boolean; bytes) | PASS for all 5 cases |
| `test_valid_key_components_preserve_exact_string_identity` | PASS |
| `test_key_serialization_order_and_separator_remain_unchanged` | PASS |
| `test_strict_header_parser_returns_header_width` | PASS |
| `test_malformed_header_quoting_is_rejected` (invalid post-quote bytes; unclosed quote) | PASS for both cases |
| `test_exact_header_width_record_is_counted_structurally` | PASS |
| `test_missing_trailing_column_fails_without_consuming_next_record` | PASS |
| `test_additional_column_fails_before_parser_can_reach_next_record` | PASS |
| `test_wrong_width_unmatched_record_is_rejected` (missing field; extra field) | PASS for both cases |
| `test_early_termination_at_last_selected_categorical_field_is_rejected` | PASS |
| `test_empty_trailing_fields_are_counted_as_valid_columns` | PASS |
| `test_unmatched_field_counting_handles_chunk_boundaries_without_capture` | PASS |

All tests use fabricated in-memory byte streams or synthetic key values and exercise functions used by the extraction parser. No extraction run was performed.

## Restrictions and verification

No project datasets, matrices, generated P2-DV outputs, manifests, real keys or Holdout information were accessed. No hashes were recalculated. No gamma, model fitting or prediction occurred. No dependencies changed, and nothing was staged or committed.

`git diff --check` passed. A trailing-whitespace and final-newline check passed for the changed and created text files.

Modified:

- `scripts/experiments/general_clustering/build_stage4b_p2_dv_representations.py`
- `tests/general_clustering/test_stage4b_p2_dv_parser.py`

Created:

- `reports/general_clustering/stage4b_phase2/p2_dv/p2_dv_record_width_remediation_v1.md`

P2-DV outputs were not changed. Stop here for fresh independent review.
