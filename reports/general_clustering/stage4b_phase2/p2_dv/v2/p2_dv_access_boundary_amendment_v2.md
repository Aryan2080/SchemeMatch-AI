# P2-DV V2 Access-Boundary Amendment Execution Record

**Output version:** `v2`. **Parser:** `p2_dv_strict_byte_csv_record_width_v1`.

**Authorization:** The user amended the prior restriction and approved Approach B for this P2-DV extraction only: sequential raw L2 scanning may inspect key prefixes solely to identify approved Discovery and Validation rows. This does not authorize Holdout feature access or model evaluation.

## Access boundary recorded for this extraction run

- The raw `asuseL2.csv` source was scanned sequentially as bytes after parsing its header.
- For each logical CSV record, only the four composite-key components `fsu`, `segno`, `sss`, and `estno` were captured/decoded for membership checks. Header positions were recorded from the header: `fsu` 0, `segno` 9, `sss` 10, `estno` 11.
- Bytes in intervening non-key prefix fields were traversed only to locate key-field delimiters; their values were not decoded, captured, logged, or retained.
- The key was serialized using the established Phase 1 U+001F separator logic and checked only against the independent Discovery and Validation key allowlists.
- For an allowlist match, only `b2i204`, `b2i202a`, `b2i227`, `b2i222`, and `b2i223` were captured and mapped. Other matched-row field values were not retained.
- For every unmatched record, the key string and component tuple were discarded immediately; the remaining record bytes were advanced through to the next logical CSV record boundary as opaque bytes. Quote bytes were tracked only for boundary detection; unmatched fields were not decoded, tokenized into values, captured, or retained. Unmatched records were not counted, classified, logged, or reported.
- The Stage 1A split manifest was not opened or queried.

- The selected v2 data destination is `D:\Unsupervised\data\processed\general_clustering\stage4b_phase2\p2_dv\v2` and the report destination is `D:\Unsupervised\reports\general_clustering\stage4b_phase2\p2_dv\v2`.

## Boundary distinction

This narrowly authorized key-prefix scan is the only exception to the previous prohibition on inspecting Holdout key prefixes, and is limited to D/V membership identification. No Holdout categorical or numerical feature values were parsed, retained, summarized, or used. No Holdout keys or assignments were retained, reported, hashed, joined, or evaluated. No Holdout model fitting or evaluation occurred.
