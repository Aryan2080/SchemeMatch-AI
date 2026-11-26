# Sprint 3A — Authoritative Discovery Membership Verification

**Verification time:** 2026-11-23 23:59:58 +05:30
**Repository:** `D:\Unsupervised`
**Outcome:** **PARTIAL — Discovery membership inclusion, order, and P2-DV alignment verified; complete CORE6 eligibility membership is not verified.**

## Scope and access boundary

This was a read-only membership check. The Stage 1A Parquet scan used `split_assignment == "DISCOVERY"` as a filter and projected only `fsu`, `segno`, `sss`, and `estno`. The CORE6 read projected only those four key columns. The P2-DV read projected only `establishment_key` from the Discovery key sidecar. No feature columns or non-Discovery key rows were returned for analysis. No Validation/Holdout keys, assignments, counts, or row-level information are included in this report.

No pipeline, preprocessing, aggregation, gamma calculation, estimator, worker, benchmark, pilot, or resource preflight was executed. No sample-position artifact was read or created. No source code or configuration was changed.

## Authoritative source and key contract

| Artifact | Path | Inspected fields | Relevant schema / count |
|---|---|---|---|
| Stage 1A split manifest | `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet` | `fsu`, `segno`, `sss`, `estno`, `split_assignment` (assignment used only as the Discovery predicate) | Key components and assignment are nullable Arrow strings; 475,971 selected Discovery rows |
| CORE6 Discovery matrix | `data/processed/general_clustering/matrices/core6_discovery.parquet` | `fsu`, `segno`, `sss`, `estno` only | Nullable Arrow strings; 463,255 rows |
| P2-DV Discovery key sidecar | `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_keys_v2.parquet` | `establishment_key` only | Nullable Arrow string; 463,255 rows |

The established Stage 1B key normalization is `astype(str).str.zfill(width)` in component order `(fsu, segno, sss, estno)` with widths `(5, 1, 2, 3)`. It does not trim or sort keys. The scan rejected null, empty, non-ASCII-digit, over-width, and duplicate normalized composite keys. No malformed or duplicate keys were found in any of the three authorized Discovery sequences.

P2-DV serializes each normalized key as the four components joined by U+001F (`\x1f`). The ordered digest used here is SHA-256 over the UTF-8 bytes of each normalized record in artifact order, serialized as `fsu<US>segno<US>sss<US>estno` followed by LF (`\n`). There is no sorting. The key alphabet is numeric, so U+001F is not ambiguous within a component.

## Evidence receipt (Discovery-only)

```json
{
  "receipt_schema": "schemematch.discovery-membership-receipt.v1",
  "receipt_status": "PARTIAL",
  "source_artifact": "data/processed/general_clustering/general_clustering_split_manifest_v1.parquet",
  "source_artifact_sha256": null,
  "source_hash_note": "A whole-file hash was not calculated because the source file contains non-Discovery assignments and keys outside the authorized projection. The digest below is over the filtered Discovery key sequence only.",
  "source_fields": {
    "key_components": ["fsu", "segno", "sss", "estno"],
    "assignment_filter_field": "split_assignment",
    "key_component_arrow_types": ["string", "string", "string", "string"],
    "assignment_arrow_type": "string"
  },
  "normalization": "str(value).zfill(width), in component order fsu/segno/sss/estno, widths 5/1/2/3; no trimming; reject null, empty, non-ASCII-digit, over-width, or duplicate normalized keys",
  "ordering": "preserve Stage 1A manifest row order; no sorting",
  "serialization": "UTF-8; components joined by U+001F; LF after each record",
  "discovery_row_count": 475971,
  "discovery_ordered_key_sha256": "73e6e760cc1da109a1ffd49872071338e914139f51f7de5db0975391c71aed79",
  "discovery_key_quality": {
    "null_or_malformed_rows": 0,
    "duplicate_normalized_keys": 0
  },
  "core6_discovery": {
    "artifact": "data/processed/general_clustering/matrices/core6_discovery.parquet",
    "row_count": 463255,
    "ordered_key_sha256": "ab1031b9bdbac4e141b9b1c88bbf3c6f22843ade3550980e5ddce2a7cfddd7a1",
    "null_or_malformed_rows": 0,
    "duplicate_normalized_keys": 0,
    "keys_missing_from_authoritative_discovery": 0,
    "ordered_subsequence_of_authoritative_discovery": true,
    "complete_core6_eligibility_membership_verified": false
  },
  "p2dv_discovery_keys": {
    "artifact": "data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_keys_v2.parquet",
    "row_count": 463255,
    "ordered_key_sha256": "ab1031b9bdbac4e141b9b1c88bbf3c6f22843ade3550980e5ddce2a7cfddd7a1",
    "null_or_malformed_rows": 0,
    "duplicate_keys": 0,
    "exact_ordered_match_to_core6_discovery": true
  },
  "git_head": "ff3c0fa455ef82cc821d4e6da31024228e65464b",
  "verification_method": "Discovery-filtered Arrow dataset scan of key columns; key-only Parquet reads for CORE6 and P2-DV; in-memory ordered comparison and SHA-256",
  "software": "Python 3.11.9; PyArrow from existing .venv_kprototypes environment",
  "authenticated_signature": false,
  "access_statement": "Only Stage 1A Discovery-selected keys, CORE6 Discovery key columns, and the P2-DV Discovery key sidecar were inspected. No project feature values or non-Discovery row-level key information were returned for analysis."
}
```

SHA-256 here is a deterministic integrity fingerprint of the ordered key serialization. It is not a digital signature, proof of authorization, or authenticated attestation. A whole-file source hash is deliberately omitted.

## Comparison results

1. **Authoritative Discovery keys:** 475,971 selected rows; zero null, malformed, or duplicate normalized keys. Ordered Discovery digest: `73e6e760cc1da109a1ffd49872071338e914139f51f7de5db0975391c71aed79`.
2. **CORE6-to-Discovery:** all 463,255 CORE6 keys occur in the authoritative Discovery sequence; there are zero missing keys. Their order is an exact ordered subsequence of the authoritative Discovery sequence. CORE6 digest: `ab1031b9bdbac4e141b9b1c88bbf3c6f22843ade3550980e5ddce2a7cfddd7a1`.
3. **P2-DV-to-CORE6:** all 463,255 P2-DV Discovery keys match the CORE6 Discovery key sequence exactly, including order. Their ordered digest is identical.
4. **CORE6-to-full-Discovery equality:** false, as expected for the documented CORE6 eligibility-filtered population; CORE6 has fewer rows than the full Discovery assignment. Row-count difference alone was not used as membership proof.

The Stage 1B source defines CORE6 Discovery as Discovery assignment intersected with `core6_eligible` (`build_numerical_matrices.py`, around lines 261–274). Reading `core6_eligible` from the combined split artifact was outside this task’s authorized field scope. Therefore, this audit verifies that every published CORE6 key is a Stage 1A Discovery key, and that CORE6 ordering and P2-DV key alignment are correct; it does **not** prove that the CORE6 artifact contains every and only row selected by the `core6_eligible` predicate.

## Canonical serialization synthetic checks

Three in-memory-only checks passed: repeated serialization is stable; reversing a two-key sequence changes the digest; and the component delimiter/record format matches the specified U+001F plus LF serialization. No project keys were used in these checks.

## Source and artifact identity limits

The Stage 1A split file’s whole-file checksum was not computed because that would read bytes containing information outside the authorized Discovery projection. The receipt instead binds the observed Discovery sequence using its ordered-key digest and identifies the source by path and inspected schema. The CORE6 whole-file checksum was not computed because it includes numerical feature values; its manifest-declared checksum was not used as independently verified evidence. The P2-DV key sidecar’s identity is represented by its verified ordered key digest rather than a whole-file hash.

Relevant source-file SHA-256 values (implementation identity only):

| Source file | SHA-256 |
|---|---|
| `scripts/experiments/general_clustering/build_numerical_matrices.py` | `7538fd09caf5f921bbd95444d5a541a911a7abd09369b3ebe98dc9cbedb559b4` |
| `scripts/experiments/general_clustering/build_stage4b_p2_dv_representations.py` | `e28fc2bdaeab98a1e6bde907c8d2912d2d4553288e7647fd2c04da0bc39b5002` |
| `scripts/experiments/general_clustering/audit_stage4b_categoricals.py` | `84e55b6cea5f66181dd5bb3dc943cd3daf84fa6c4f7c4cdb333d8bfca1b782b2` |

Git HEAD was `ff3c0fa455ef82cc821d4e6da31024228e65464b`. These source hashes are integrity observations, not authenticated execution provenance.

## Commands and methods

- Schema-only checks used `pyarrow.parquet.ParquetFile` on the three named artifacts, inspecting only their file metadata and the authorized column schemas. The first attempt used `D:\Tools\Python3119\python.exe`, which lacks PyArrow and exited 1 (`ModuleNotFoundError`). No data was read by that failed attempt.
- Successful restricted scan and key comparisons ran with `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe -` using PyArrow dataset predicate filtering for `split_assignment == "DISCOVERY"`, projected key columns only, and key-only `pq.read_table` calls for CORE6 and the P2-DV Discovery sidecar. Exit code: 0.
- Synthetic digest checks ran with `D:\Unsupervised\.venv_kprototypes\Scripts\python.exe -`. Exit code: 0; three assertions passed.
- Git inspection: `git branch --show-current`, `git rev-parse HEAD`, and `git status --short`. Branch `master`; HEAD unchanged. Git emitted a warning that the user-level Git ignore file was not accessible; status still listed the worktree.

## Verification outcome and next evidence needed

**Outcome: PARTIAL.** Independently verified evidence establishes that all CORE6 Discovery keys belong to authoritative Stage 1A Discovery, that CORE6 preserves the authoritative Discovery order as a subsequence, and that P2-DV’s Discovery key sidecar is an exact ordered match to CORE6. It does not establish the complete intended CORE6 eligibility population because `core6_eligible` was not in the authorized source-field set.

To close that final gap without inspecting non-Discovery membership details, authorize either (a) a Discovery-only projection of `fsu`, `segno`, `sss`, `estno`, `split_assignment`, and `core6_eligible`, filtered to `split_assignment == "DISCOVERY"`, or (b) provide an existing trusted Discovery-only CORE6 membership receipt that binds the eligibility predicate and ordered keys. No such extra access or receipt was used here.

## Worktree preservation

Before this report was created, branch and HEAD were `master` / `ff3c0fa455ef82cc821d4e6da31024228e65464b`. Pre-existing tracked modifications were:

- `scripts/execute_aggregations.py`
- `scripts/experiments/general_clustering/build_numerical_matrices.py`
- `src/schemematch/aggregation.py`
- `src/schemematch/io_utils.py`
- `src/schemematch/process_telemetry.py`
- `tests/general_clustering/test_p2_bench_process_telemetry.py`

The worktree also already contained numerous untracked files and directories, including the `reports/general_clustering/stage4b_phase2/p2_dv/v2/` directory; the target report path was confirmed absent before creation. These pre-existing files were not modified. No files were staged or committed. No source, test, configuration, dependency, dataset, or existing report was modified. This new Markdown report is the only file created by this task.
