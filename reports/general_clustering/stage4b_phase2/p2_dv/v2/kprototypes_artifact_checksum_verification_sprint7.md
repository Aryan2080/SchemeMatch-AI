# SchemeMatch — Artifact Checksum Verification (Sprint 7)

**Verification date:** 2026-11-24 UTC
**Python:** 3.11.9 (`D:\Unsupervised\.venv_kprototypes\Scripts\python.exe`)
**Method:** Existing `schememmatch.p2_bench._sha256(path)`; `hashlib.sha256` over bounded 1 MiB binary reads.

## 1. Scope and read-only boundary

This verification compared the current byte streams of the P2-DV v2 mixed Discovery Parquet file and its configured versioned Discovery category-mapping JSON against the digests declared by the P2-DV v2 manifest. Both files were hashed as opaque bytes. No Parquet reader was called; no feature rows or values were decoded or loaded. File size and modification time were checked before/after each hash and were unchanged during the checks.

No sample positions or receipt were accessed or generated. No output directory was created. No resource check, preflight, pipeline, worker, coordinator, gamma calculation, or estimator was executed. No source, configuration, manifest, mapping, data artifact, test, or prior report was modified.

## 2. Manifest references

The manifest was `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_dv_representation_manifest_v2.json`, with ID `stage4b_p2_dv_representation_v2`, status `validated`, and output version `v2`.

The manifest declares the mixed-artifact digest under logical checksum key `data/discovery_mixed_v2.parquet`. The runner configuration resolves that artifact to:

`data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet`

The manifest declares the mapping digest under logical checksum key `reports/discovery_category_mapping_v2.json`. The runner configuration identifies the versioned physical mapping file as:

`reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_category_mapping_v2.json`

The manifest and runner config were read as JSON metadata only to obtain these declarations and paths. No checksum entry for another split was used.

## 3. Verification results

| Artifact | Size (bytes) | Manifest-declared SHA-256 | Independently observed SHA-256 | Match | Verification time (UTC) | Result |
|---|---:|---|---|---|---|---|
| `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet` | 6,191,992 | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | Yes | 2026-11-24 03:47:06.216 UTC | **PASS** |
| `reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_category_mapping_v2.json` | 1,723 | `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668` | `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668` | Yes | 2026-11-24 03:47:06.227 UTC | **PASS** |

Both artifacts' sizes and modification times remained stable during their respective hash operations.


## 4. Method and source references

`src/schememmatch/p2_bench.py` defines `_sha256()` at line 1564. It opens the requested path in binary mode and repeatedly reads 1 MiB blocks into `hashlib.sha256()` until EOF. It does not invoke `pd.read_parquet`, PyArrow, or project-data validation. The mixed-file hash path in `_load_discovery_inputs()` is not used; that function also loads the full Parquet frame and was deliberately not called.

The exact helper was imported from the intended project interpreter and invoked only with the two paths listed above. The helper returned the same digest as each manifest declaration.

## 5. Interpretation and limitations

**Result:** Both current files match their manifest-declared SHA-256 digests at the recorded verification times.

A matching digest establishes byte-for-byte integrity relative to the digest written in the manifest. It does not establish:

- Historical M2-F strict numeric-validation lineage.
- Feature-value correctness or semantic validity.
- Historical artifact-generation provenance.
- Authenticated origin or trusted approval for the manifest.
- Parquet schema correctness (no schema inspection was performed in this task).
- Readiness or authorization to execute the experiment.

The historical M2-F limitation remains unverified and is accepted for the current experiment by the project owner. This checksum report does not change that status.

## 6. Repository preservation

Initial branch: `master`. Initial HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`. The report target did not exist before this task.

Pre-existing tracked modifications remain unchanged:

- `scripts/execute_aggregations.py`
- `scripts/experiments/general_clustering/build_numerical_matrices.py`
- `src/schemematch/aggregation.py`
- `src/schememmatch/io_utils.py`
- `src/schememmatch/process_telemetry.py`
- `tests/general_clustering/test_p2_bench_process_telemetry.py`

All pre-existing untracked paths remain untouched. The only file created by Sprint 7 is this report. Final branch and HEAD are unchanged; nothing was staged or committed.
