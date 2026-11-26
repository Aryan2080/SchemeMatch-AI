# Sprint 3B — CORE6 Discovery Eligibility Verification

**Verification time:** 2026-11-24 00:10:51 +05:30
**Outcome:** **VERIFIED — eligible Discovery, CORE6 Discovery, and P2-DV Discovery key sequences match exactly in identity and order.**

## Executive summary

The Stage 1A manifest was scanned with a reader-level Discovery filter and only the four key components plus `core6_eligible` projected. The source-defined eligibility contract is unambiguous and Boolean: `prepare_split.py` sets `core6_eligible` to `m[CORE_6].notna().all(axis=1)`. Among Discovery-filtered rows, 463,255 eligible keys were found. Their normalized ordered key digest exactly matches the CORE6 Discovery sequence and the P2-DV Discovery key sidecar. All three sequences are unique, well-formed, and identical in order.

The Discovery membership question is closed for these artifacts. This receipt does not establish historical strict numeric-validation lineage, authenticated provenance, or full physical isolation of the underlying combined file.

## Source scope and field interpretation

Authoritative source: `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet`.

The scan projected only `fsu`, `segno`, `sss`, `estno`, and `core6_eligible`; `split_assignment` was used only as the Arrow scanner predicate `split_assignment == "DISCOVERY"`, and was not returned in scan batches. The six permitted fields have Arrow types `string`, `string`, `string`, `string`, `string`, and `bool`, respectively. They are nullable in the file schema; the Discovery rows contained no null key components or null eligibility values.

The existing eligibility source contract is:

```python
m["core6_eligible"] = m[CORE_6].notna().all(axis=1)
```

The Stage 1B matrix builder selects CORE6 Discovery using Discovery assignment AND the Boolean `core6_eligible` field. No eligibility was inferred from CORE6 membership.

## Key normalization, ordering, and serialization

The established component order is `(fsu, segno, sss, estno)`, widths `(5, 1, 2, 3)`, and normalization is `str(value).zfill(width)`. No trimming or sorting was applied. Null, empty, non-ASCII-digit, over-width, and duplicate normalized keys were rejected.

The ordered digest is SHA-256 over UTF-8 records formed by joining the four normalized components with U+001F (`\x1f`) and appending LF (`\n`) after every record. Source order was preserved.

## Exact comparison results

| Sequence | Rows | Null/malformed/duplicate checks | Ordered SHA-256 | Comparison |
|---|---:|---|---|---|
| Discovery rows with `core6_eligible == True` | 463,255 | 0 null or malformed Discovery keys; 0 invalid/null eligibility values; 0 duplicate Discovery keys; 0 duplicate eligible keys | `ab1031b9bdbac4e141b9b1c88bbf3c6f22843ade3550980e5ddce2a7cfddd7a1` | Reference sequence |
| CORE6 Discovery keys | 463,255 | 0 null, malformed, or duplicate keys | `ab1031b9bdbac4e141b9b1c88bbf3c6f22843ade3550980e5ddce2a7cfddd7a1` | 0 eligible keys missing; 0 extra CORE6 keys; exact ordered equality: **true** |
| P2-DV Discovery key sidecar | 463,255 | 0 null, malformed, or duplicate keys | `ab1031b9bdbac4e141b9b1c88bbf3c6f22843ade3550980e5ddce2a7cfddd7a1` | Exact ordered equality to CORE6 and eligible Discovery: **true** |

No keys were printed or included in either output file. The exact equality is based on ordered normalized key sequences, not row counts alone.

## Receipt

Discovery-only evidence receipt: [discovery_core6_eligibility_receipt_v1.json](D:/Unsupervised/reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_core6_eligibility_receipt_v1.json).

The receipt records the schema, source fields, eligibility interpretation, key normalization and serialization, counts, ordered digests, comparisons, runtime, Git identity, source-file hashes, and access boundary. It intentionally contains no whole-file hash for the combined split manifest. SHA-256 values are integrity fingerprints, not cryptographic signatures or authenticated approval.

## Commands and checks

- Schema-only inspection used `pyarrow.parquet.ParquetFile` and inspected only the six authorized fields.
- The membership scan and comparisons ran with `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe -`, using an Arrow dataset scanner filtered to Discovery and projecting only the authorized six fields. CORE6 and P2-DV reads selected only their permitted key columns. Exit code: 0.
- Synthetic in-memory checks passed for key zero-padding, Boolean eligibility interpretation, stable canonical digest, order sensitivity, and rejection of null, empty, non-ASCII-digit, and over-width key components. Exit code: 0. These checks used fabricated keys only.
- Python 3.11.9; PyArrow 17.0.0.

## Repository preservation

Initial and final branch/HEAD: `master` / `ff3c0fa455ef82cc821d4e6da31024228e65464b` (expected HEAD matched). Pre-existing tracked modifications remain the same six files recorded before this sprint: `scripts/execute_aggregations.py`, `scripts/experiments/general_clustering/build_numerical_matrices.py`, `src/schemematch/aggregation.py`, `src/schemematch/io_utils.py`, `src/schemematch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`. The repository already contained numerous untracked paths, including the `v2/` report directory; none were overwritten or removed. The only new files from this sprint are this report and the JSON receipt. No files were staged or committed.

## Access confirmation and limitations

The source scan applied the Discovery predicate before returning rows and projected no other fields. No non-Discovery keys, assignments, counts, or feature values were displayed, exported, or persisted. CORE6 and P2-DV reads were key-column-only. No raw ASUSE data, MASTER feature values, Validation/Holdout records, sample positions, gamma, estimator, aggregation, preprocessing, benchmark, pilot, or preflight operation was accessed or run.

This is a reproducible membership/integrity receipt for the observed ordered sequences. It does not prove that historical source code generated the existing artifacts, does not close M2-F strict-validation production lineage, and does not authenticate the receipt through a trusted signer.
