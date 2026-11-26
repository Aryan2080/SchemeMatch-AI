# P2 Discovery Lineage and Alignment Verification v1

## 1. Audit Objective and Scope

This read-only audit checked the relationship between the authorized Stage 1B Discovery CORE6 numerical matrix and the published P2-DV v2 Discovery key sidecar and mixed representation. It also reviewed existing source, reports and run metadata for evidence that the published numerical data passed through M2-B strict numeric-token validation.

The authoritative key sequence used for this direct comparison was constructed from the four key columns embedded in the Discovery CORE6 matrix in order `fsu`, `segno`, `sss`, `estno`, using the project's U+001F separator. No key values or key-derived fingerprints are included here.

## 2. Explicit Authorization Boundary

Read only:

- `data/processed/general_clustering/matrices/core6_discovery.parquet`
- `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_keys_v2.parquet`
- `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet`
- The relevant Discovery metadata from `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_dv_representation_manifest_v2.json`
- Existing Stage 1A/Stage 1B reports and the Stage 2 aggregation run report
- Current M2-B source, test and report files

The Stage 1A combined split-assignment Parquet was not opened because it contains per-row Holdout assignments. No Validation or Holdout artifacts, keys, or row records were accessed. The source ASUSE CSV, master dataset, intermediate aggregation Parquets, sample-position artifacts, and any model artifacts were not read.

No data-processing output was written. This Markdown report is the only file created by this audit.

## 3. Git HEAD and Initial Worktree State

- HEAD at audit start: `ff3c0fa` (`ff3c0fa455ef82cc821d4e6da31024228e65464b`), dated 2026-11-18.
- The requested M2-D report did not exist at audit start.
- Tracked modifications already present:
  - `scripts/execute_aggregations.py`
  - `src/schememmatch/aggregation.py`
  - `src/schememmatch/io_utils.py`
  - `src/schememmatch/process_telemetry.py`
  - `tests/general_clustering/test_p2_bench_process_telemetry.py`
- The initial `git status --short` also showed pre-existing untracked content under `.agents/`, `backend/`, `configs/`, `reports/`, `scripts/`, `src/`, and `tests/`, including the P2-DV v2 artifacts and M2-B report/test files. These existing paths were not changed, staged, or removed.

## 4. Artifact Inventory

| Artifact | Path | Size (bytes) | SHA-256 | Evidence status |
|---|---|---:|---|---|
| Discovery CORE6 numerical matrix with four key columns | `data/processed/general_clustering/matrices/core6_discovery.parquet` | 7,164,055 | `3b6279775b7962702add993e88fcb87587b1c03afdadcda32ba48156a518205b` | Independently hashed/read |
| P2-DV Discovery key sidecar | `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_keys_v2.parquet` | 1,025,731 | `0bd166dbf40b58f5de5f215a0a06b82cbfd6cb067a0fde220e0612842c1de156` | Independently hashed/read |
| P2-DV Discovery mixed representation | `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet` | 6,191,992 | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | Independently hashed/read |
| P2-DV representation manifest | `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_dv_representation_manifest_v2.json` | 5,861 | `eade80ba385c6b09e3592e4357b40d814a3ef1931d6823e0879bff7cca6b0e1d` | Independently hashed; Discovery fields inspected |

The Discovery matrix hash equals the Discovery input hash declared in the P2-DV manifest. The key sidecar and mixed hashes equal their Discovery output hashes declared in that manifest. Hash agreement establishes artifact identity relative to the manifest bytes; it does not authenticate the manifest's upstream claims.

## 5. Authoritative Discovery Population Membership

### Identified in-scope key source

The Stage 1B CORE6 Discovery matrix is the row-level key source used for this audit. It contains `fsu`, `segno`, `sss`, and `estno` in the first four columns alongside the six CORE6 numerical features. The P2-DV manifest identifies this exact Discovery matrix as its numerical input, with 463,255 rows and the SHA-256 shown above. The Stage 1B matrix-preparation report describes CORE6 Discovery as the CORE6-eligible subset inheriting Discovery membership by composite-key equality.

The actual Stage 1A assignment artifact is `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet`. Existing documentation describes it as a combined 712,651-row manifest with Discovery, Validation, Holdout, and non-split assignment labels. Because it contains Holdout assignments, it was not accessed under this authorization.

### Direct membership comparison

The matrix composite keys were compared to the P2-DV Discovery sidecar without stripping, casting, padding, or normalizing either side. The established key order and U+001F separator were applied to the four matrix components. Component widths documented for the composite (`fsu=5`, `segno=1`, `sss=2`, `estno=3`) were checked as counts only.

| Check | CORE6 Discovery matrix | P2-DV Discovery sidecar | Result |
|---|---:|---:|---|
| Rows / keys | 463,255 | 463,255 | Equal |
| Null or non-string components/key values | 0 | 0 | PASS |
| Empty or whitespace-only composite keys | n/a (component check) | 0 | PASS |
| Component-width / four-nonempty-component format violations | 0 | 0 | PASS |
| Duplicate composite keys | 0 | 0 | PASS |
| Matrix keys absent from P2-DV sidecar | 0 | — | PASS |
| P2-DV sidecar keys absent from matrix | — | 0 | PASS |
| Set equality | — | — | Exact |
| Ordered-sequence positional mismatches | — | — | 0 |

### Membership classification

- **Verified:** the entire P2-DV v2 Discovery sidecar equals the key sequence embedded in the exact CORE6 Discovery numerical input named by the P2-DV manifest.
- **Manifest declaration:** the matrix is a Discovery input, and Stage 1B documentation says its split membership was inherited from Stage 1A.
- **Not independently verified:** each matrix key's `split_assignment == DISCOVERY` against the Stage 1A per-row assignment manifest. That manifest was excluded because it contains Holdout assignments.

Accordingly, P2-DV membership is **PASS relative to its authorized CORE6 Discovery input** and **PARTIAL relative to the upstream Stage 1A assignment authority**. The exact 463,255 count alone was not treated as proof of membership.

## 6. CORE6 Matrix Integrity

The actual Parquet metadata and values were read in bounded, single-threaded row batches after verifying the matrix checksum.

| Property | Actual result | Status |
|---|---|---|
| Shape | 463,255 rows × 10 columns | PASS |
| Row groups | 1 | Recorded |
| First four columns | `fsu`, `segno`, `sss`, `estno`, Arrow `string` | PASS |
| Six feature columns | Exact ordered CORE6 list below, Arrow `double` / float64 | PASS |
| Key-component nulls/non-strings | 0 / 0 | PASS |
| Key uniqueness | 463,255 unique; 0 duplicates | PASS |
| Component widths | 0 violations of documented 5/1/2/3 widths | PASS |
| Numerical nulls | 0 for each of six features | PASS |
| Numerical non-finite values | 0 for each of six features | PASS |

Numerical feature order:

1. `receipts_component_sum_rs__scaled`
2. `employment_total_headcount__scaled`
3. `tenure_under_current_owner_at_location__scaled`
4. `opex_total_rs__scaled`
5. `gross_value_added_market_rs__scaled`
6. `fixed_assets_owned_market_value_rs__scaled`

The matrix stores the key components and numerical features on the same Parquet rows. Thus the key-to-numerical row association is explicit within this artifact, rather than inferred from a separate ordering declaration.

## 7. Numerical-to-Key and CORE6-to-P2-DV Alignment

The matrix key sequence was reconstructed from its four component columns. The P2-DV sidecar stores a single `establishment_key` string column. A strict, unnormalized U+001F composition produced exact equality against the sidecar at every row and exact set equality.

The six CORE6 feature columns were then compared to the same six columns in `discovery_mixed_v2.parquet` in identical row batches using exact float64 bit-pattern comparison. This establishes both feature-value and row-order consistency between the authorized numerical input and the mixed representation.

| Feature | Bitwise value mismatches across 463,255 rows |
|---|---:|
| `receipts_component_sum_rs__scaled` | 0 |
| `employment_total_headcount__scaled` | 0 |
| `tenure_under_current_owner_at_location__scaled` | 0 |
| `opex_total_rs__scaled` | 0 |
| `gross_value_added_market_rs__scaled` | 0 |
| `fixed_assets_owned_market_value_rs__scaled` | 0 |
| **Total cells / rows with any mismatch** | **0 / 0** |

**Result: PASS** for CORE6 matrix row-to-key integrity, CORE6-to-P2-DV sidecar set and order, and exact numerical value/order preservation into the P2-DV mixed representation. The separate upstream Stage 1A split-label qualification in Section 5 still applies.

## 8. M2-B Strict Numeric-Token Validation Lineage

### Source-code evidence

- Current `src/schememmatch/io_utils.py` defines `NumericTokenValidationError` and `strict_numeric_series()`. This is source-code evidence that the current worktree contains the validator; it is not a versioned parser identifier or evidence that it was used for a prior build.
- Current `src/schememmatch/aggregation.py` routes the listed item-code and numeric component conversions through `strict_numeric_series()` before aggregation.
- Current `scripts/execute_aggregations.py::phase_a_l2_to_parquet()` preserves and strictly parses `b2i204`, `b2i220`, and `b2i215` before writing L2 interim output.
- These files were already modified in the worktree relative to HEAD at audit start. No committed source revision or run manifest binds their present contents to the published master or CORE6 matrix.
- `tests/test_strict_numeric_tokens.py` uses fabricated Series and temporary CSV fixtures. The M2-B report records 18 passed synthetic tests and explicitly states that aggregation, raw input and project matrices were not read or rebuilt during that work. This is synthetic test evidence only.

### Execution and cache evidence

- `reports/integration/stage2_aggregation_run.md` records an aggregation run dated **2026-11-08 22:37:33 local time** and lists the aggregator table outputs with `cached=False`. Its post-run amendment says the L8 aggregate and master were patched in place. It records no parser version, source commit, code digest, or run identifier.
- In the current `scripts/execute_aggregations.py`, `_skip_if_exists()` returns true for nonempty cached outputs. `phase_a_l2_to_parquet()`, `phase_a_l2_derived()`, auxiliary aggregation handling, and `phase_e_master()` can reuse existing interim or master Parquets without running the current parser/aggregators.
- `scripts/experiments/general_clustering/build_numerical_matrices.py` reads `master_establishment.parquet` and the split manifest to create matrices. The existing Stage 1B report records the matrix shape and a truncated output hash, while the P2-DV manifest records the full CORE6 matrix hash. Neither records the aggregation parser revision or a strict-token validation attestation.
- The P2-DV manifest identifies `p2_dv_strict_byte_csv_record_width_v1` for its byte-level categorical CSV parser. That is a different parser concern and does not attest to M2-B numeric-token validation in the upstream aggregation path.

### Lineage classification

**M2-B strict numeric-token lineage: NOT VERIFIED.**

The current validator implementation and synthetic tests exist, but no existing artifact or run record establishes that the cached Stage 2 L2/interim/aggregate/master outputs used for the CORE6 matrix were generated or revalidated with this implementation. The recorded Stage 2 run date and cache behavior add concern but do not identify the exact source code used. No raw source was opened and no aggregation was rerun to fill this gap.

## 9. Evidence Limitations and Unresolved Gaps

1. **Stage 1A row-level split membership:** the combined split manifest includes Holdout assignments and was not opened. The observed exact match is to the Stage 1B CORE6 Discovery input, whose Discovery lineage is declared in the Stage 1B report and P2-DV manifest.
2. **M2-B production attestation:** there is no strict-parser version/revision, aggregation run ID, source bundle digest, or validation result bound to the existing aggregation outputs and master.
3. **Historical cache provenance:** existence and reuse of precomputed artifacts are reflected in code/reporting, but the audit cannot prove which source revision created each cache.
4. **Raw token correctness:** no raw ASUSE input was read. Finite numerical output and exact matrix-to-P2-DV equality do not prove that all original tokens were valid before aggregation.

## 10. Commands and Read-Only Methods

All commands ran from `D:\Unsupervised`. No script or temporary audit artifact was written. Parquet content checks used `pyarrow.parquet.ParquetFile.iter_batches()` with one Arrow CPU and I/O thread, reporting only counts and mismatch totals.

| Command / method | Exit/result |
|---|---|
| `git rev-parse --short HEAD; git status --short; Test-Path` for the new report; `Get-Item` for M2-C report | 0; HEAD `ff3c0fa`; target absent; M2-C report present |
| `rg` and `Get-Content` of existing Stage 1A/Stage 1B reports and M2-C report | 0; metadata/documentation only; Stage 1A combined Parquet not opened |
| `Get-FileHash -Algorithm SHA256` on CORE6 Discovery matrix and P2-DV Discovery key sidecar | 0; hashes recorded in Section 4 |
| Single-threaded bounded-batch CORE6 key and numerical inspection, with exact composite-key set/order comparison to P2-DV sidecar | 0; 463,255 rows; zero missing/extra/duplicate/position mismatches |
| Single-threaded bounded-batch bitwise comparison of six CORE6 numerical features against P2-DV Discovery mixed representation | 0; zero mismatches across 2,779,530 feature cells |
| Read-only Discovery-field extraction and SHA-256 of P2-DV v2 manifest | 0; Discovery input hash equals actual matrix hash |
| `rg` source inspection of parser use, cache guards, aggregation, and matrix-builder inputs | 0; source files only; no scripts executed |
| `Get-Content` of Stage 2 aggregation run report and M2-B remediation report | 0; report metadata/evidence only |
| One initial bounded-comparison inline command | 1; Python syntax error before execution; it read no artifact values. Corrected command then completed with exit 0. |

No tests were run for M2-D. The M2-B report's synthetic result (18 passed) is reproduced as historical report evidence, not as a test run in this audit.

## 11. Final Worktree Integrity Check

HEAD remained `ff3c0fa`. The initial tracked modifications and untracked user paths remained present. No existing artifact, source, test, configuration, or report was modified. The only newly created path is this M2-D report. Nothing was staged or committed.

## 12. Overall M2-D Outcome

| Acceptance area | Outcome |
|---|---|
| A. P2-DV Discovery membership vs authorized CORE6 Discovery key source | **PASS relative to CORE6 matrix; PARTIAL relative to Stage 1A assignment authority** |
| B. CORE6 numerical rows aligned with embedded keys and P2-DV Discovery sidecar/values | **PASS**; exact set/order and bitwise numerical equality, zero discrepancies |
| C. Published numeric data passed through M2-B strict-token validation | **NOT VERIFIED** |
| **Overall M2-D** | **PARTIAL — acceptance criteria are not all met** |

The outstanding evidence required for full verification is a safe, Discovery-only attestation linking the Stage 1A Discovery membership to the CORE6 key sequence, plus an upstream aggregation/master lineage record identifying the strict numeric-token implementation and the run that produced or revalidated the cached data. This report does not authorize access to the combined Stage 1A manifest, raw ASUSE data, or any processing run.

## Final Boundary Confirmation

No Validation/Holdout data, records, row keys, or artifacts were read. The combined Stage 1A assignment manifest was not opened. No sample-position artifact was accessed. No gamma was calculated; no estimator was initialized, fitted, or predicted; and no worker, benchmark, pilot, or runner was launched. No dataset, aggregation, matrix, or representation was rebuilt. No configuration or dependency was changed. No pre-existing worktree content was modified, staged, committed, reset, cleaned, deleted, overwritten, or reverted.
