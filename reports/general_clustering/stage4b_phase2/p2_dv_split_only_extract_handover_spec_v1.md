# P2-DV Split-Only Categorical Extract Handover Specification

**Purpose:** Request safe, split-specific row-level categorical inputs needed to unblock P2-DV representation construction.  
**Current status:** P2-DV remains blocked until a qualifying source and provenance package are provided and reviewed.

## Authorization boundary

This document is a data-preparation specification only. It does not authorize a new data-access operation, extraction, source scan, matrix read, key read, or Holdout access. Any source preparation must already operate on split-restricted data under an existing authorization, or receive separate explicit authorization before work begins.

If the provider cannot demonstrate that the requested split can be retrieved without reading or scanning Holdout records or keys, the provider must stop and report that safe preparation is unavailable. Do not substitute a full-population read followed by filtering.

## Requested deliverables

Provide two distinct Parquet files through an agreed secure handover location:

| Split | Filename | Required rows |
|---|---|---:|
| Discovery | `discovery_categorical_v1.parquet` | 463,255 |
| Validation | `validation_categorical_v1.parquet` | 99,255 |

Each file must contain exactly these six columns, in this order:

1. `establishment_key`
2. `ownership_form`
3. `nic_section`
4. `b2i227`
5. `b2i222`
6. `b2i223`

No index column, row number, extra feature, source administrative field, survey weight, sensitive attribute, or additional population may be included. Composite keys remain in this separate categorical extract and must never be included in a model representation.

## Key contract

- `establishment_key` must be the exact original composite-key string used by the corresponding approved split key allowlist.
- Preserve leading zeros, component text, ordering, case, and encoding. Do not recast components, reconstruct keys independently, strip whitespace, normalize, or change delimiters.
- The provider must document the exact composite-key serialization contract (component order, delimiter/escaping, and string encoding) and confirm that output strings are byte-for-byte/value-for-value identical to the source split key strings.
- Keys must be exact strings, non-empty and unique within each extract. No key from another split may be included.
- Do not include the allowlist itself in this handover document or provenance report. Any key-by-key comparison is performed only later under separate acceptance authorization.

## Approved categorical meanings and source mappings

Use the Phase 1 semantic authority:

- `reports/general_clustering/stage4b_phase1/stage4b_categorical_feature_manifest_v1.csv`
- `reports/general_clustering/stage4b_phase1/stage4b_phase1_audit_report_v1.md`
- `src/schememmatch/nic_sections.py` for the documented NIC-2008 division-to-section crosswalk.

The provider must use the exact Phase 1 source mapping and documented category labels. Do not infer meanings from numeric-looking values or invent, pool, reorder, or silently replace category levels.

| Output field | Source mapping | Approved semantic interpretation |
|---|---|---|
| `ownership_form` | `b2i204` through the Phase 1 gender-neutral mapping | Raw codes `1`, `2`, and `3` map to `PROPRIETARY`; `4` to `PARTNERSHIP_SAME_HOUSEHOLD`; `5` to `PARTNERSHIP_OTHER_HOUSEHOLDS`; `6` to `SHG`; `7` to `SOCIETY_TRUST_ASSOCIATION`; `8` to `COOPERATIVE`; `9` to `OTHER`. Preserve the approved named categories as strings. |
| `nic_section` | `b2i202a` through the documented NIC-2008 division-to-section crosswalk | Nominal NIC section label from the approved A–U crosswalk. Retain the exact documented Phase 1 category labels; do not treat the division code as continuous. |
| `b2i227` | `b2i227` | Registration under any act/authority: code `1` = Yes; code `2` = No. Output category values as strings using the Phase 1 documented labels. |
| `b2i222` | `b2i222` | Computer use during the last 365 days: code `1` = Yes; code `2` = No. Output category values as strings using the Phase 1 documented labels. |
| `b2i223` | `b2i223` | Internet use during the last 365 days: code `1` = Yes; code `2` = No. Output category values as strings using the Phase 1 documented labels. |

`b2i209` and `b2i210` are excluded. Do not use `b2i209` to derive population scope. Do not include sensitive/contextual attributes, administrative codes, identifiers beyond the required separate key column, or `mlt`.

### Categorical dtype and missing-value policy

- `ownership_form`, `nic_section`, `b2i227`, `b2i222`, and `b2i223` must be string-valued nominal categories. Numeric-looking codes, where used, remain strings.
- Use explicit code-to-label mappings documented by Phase 1. Do not use indiscriminate string casts that could hide malformed source values or lose leading zeros.
- Do not one-hot encode, ordinal encode, scale, calculate on, impute, or automatically pool categorical values.
- Do not turn missing, invalid, or unknown raw values into a valid category. Report any missing/invalid source value and stop delivery of that split pending review.
- Validation values must use the frozen Discovery vocabulary. A Validation category not present in the Discovery vocabulary must be reported as unseen and left unaccepted; do not extend, pool, or encode it as an unknown value.

## Mandatory source-access controls

The provider must use an existing split-restricted source or retrieval mechanism that resolves only the requested split before reading its categorical payload. For each split independently, document and demonstrate all of the following:

1. Discovery retrieval cannot read or scan Holdout records or keys.
2. Validation retrieval cannot read or scan Holdout records or keys.
3. Exact-key lookups are restricted to the matching approved Discovery or Validation allowlist.
4. No full-population table is materialized before filtering.
5. No full raw CSV scan is performed.
6. No new index is created by scanning the full raw CSV or canonical master.
7. The Stage 1A split manifest is not opened or queried under the current authorization.
8. No Holdout rows, keys, assignments, feature values, counts, distributions, hashes, or other Holdout-derived information are accessed or included in reporting.

If any control cannot be demonstrated, stop. Return a blocker statement naming the source format and the missing partition/index guarantee. Do not attempt an alternative extraction method.

## Required provider provenance report

Supply a report alongside the two Parquet files containing:

- Responsible data-preparation process name/version or identifier and responsible provider.
- Source system and precise split-partition/source description (without exposing Holdout-derived details).
- Retrieval mechanism and the control proving the split boundary is enforced before categorical payload access.
- Extraction date/time and declared split identity for each file.
- Expected and actual row counts for Discovery and Validation only.
- Exact output column names/order, Parquet logical and physical dtypes, nullability, and string encoding.
- Exact composite-key serialization contract and checks for non-empty values, uniqueness, completeness, and split membership.
- Source-field mappings and versioned Phase 1 semantic references, including the NIC crosswalk version.
- Confirmation that no Holdout rows, keys, assignments, values, counts, distributions, or hashes were accessed.
- Confirmation that no full-population scan/materialization occurred and that no index was built by a full-source scan.
- SHA-256 checksum for each delivered Discovery/Validation extract only.

Do not report or request any Holdout-derived statistic or identifier.

## Handover contents

The provider package consists only of:

- `discovery_categorical_v1.parquet`
- `validation_categorical_v1.parquet`
- A provenance report meeting the requirements above.

The files are inputs for a later, separately authorized acceptance and P2-DV representation-construction task. This specification itself grants no authority to access, inspect, validate, transform, join, hash, or use the delivered data.
