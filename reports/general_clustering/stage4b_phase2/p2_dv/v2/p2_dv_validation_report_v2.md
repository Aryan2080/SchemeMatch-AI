# P2-DV V2 Mixed-Data Representation Validation Report

**Outcome: PASS.** Output version `v2` was constructed and validated under the amended P2-DV access policy using parser `p2_dv_strict_byte_csv_record_width_v1`.

## Split results

- Discovery: 463,255 rows; categorical extract 6 columns; mixed representation 11 columns.
- Validation: 99,255 rows; categorical extract 6 columns; mixed representation 11 columns.
- Both split-specific row counts matched their authorized expected counts.
- Both key sidecars were unique, complete against their own D/V matrix allowlists, and in the same row order. Discovery and Validation allowlists had no overlap.

## Feature and validation checks

- Exact mixed feature order and categorical indices `[6, 7, 8, 9, 10]` matched the committed P2-REP schema.
- Six numerical columns were `float64` and finite. Their values were unchanged from the selected Stage 1B CORE6 matrix columns.
- Five categorical columns were non-empty string-valued nominal categories with no missing values.
- Discovery vocabulary was derived from observed valid Discovery categories using Phase 1 mappings, then frozen. Validation contained no category outside that vocabulary.
- `validate_mixed_frame`, `validate_key_alignment`, and transformation metadata validation passed independently for both splits.
- No gamma calculation, estimator operation, clustering, or optimization was performed.

## Categorical distributions

Separate split distributions are in `discovery_categorical_distributions_v2.csv` and `validation_categorical_distributions_v2.csv`. Percentages are unweighted sample proportions within each authorized split.

## Provenance and checksums

Input matrix checksums and approved D/V output checksums are recorded in `p2_dv_representation_manifest_v2.json`. No raw full-population source checksum or Holdout-derived checksum was calculated.

The sequential raw L2 scan and no-Holdout-feature boundary are documented separately in `p2_dv_access_boundary_amendment_v2.md`.

## Stop boundary

P2-DV is complete. P2-BENCH and all model fitting remain unauthorized and were not started.
