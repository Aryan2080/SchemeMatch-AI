# SchemeMatch — Sample-Anchor Preparation Preview (Sprint 8A)

**Purpose:** In-memory preview for project-owner review only.
**Candidate constructed:** 2026-11-24T03:52:48.724Z
**Status:** Candidate validated structurally; not approved, published, or independently anchored.

## 1. Scope and preservation

The preview used the existing configuration and sampling/receipt functions only. The 20,000 positions were generated in memory and were not printed, persisted, or reused from a file. The receipt candidate remained an in-memory mapping. No Parquet reader, project-data loader, gamma calculation, estimator, worker, coordinator, preflight, or pipeline function was invoked.

The report target did not exist before the task. The only file created by this task is this report. No directory, temporary file, sample-position artifact, receipt, or other project file was created.

## 2. Frozen configuration checked

Read from `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json` using the intended `.venv_kprototypes\Scripts\python.exe` interpreter and the existing configuration parser:

| Setting | Value |
|---|---|
| Experiment ID | `stage4b_p2_pilot_core6_v1` |
| Population size | 463,255 |
| Sample size | 20,000 |
| Sampling method | `numpy_default_rng_choice_without_replacement_v1` |
| Seed | 20261120 |
| Bit generator | `PCG64` |
| Replacement | `false` |
| Preserve NumPy returned order | `true` |

The configuration and implementation were not modified.

## 3. Existing functions used

In `src/schememmatch/p2_bench.py`:

- `sample_discovery_positions()` (line 423) used `numpy.random.default_rng(seed).choice(population, size=sample_size, replace=False)` and returned NumPy’s order.
- `sample_positions_sha256()` (line 436) computed SHA-256 over ordered signed 64-bit little-endian position bytes in C order.
- `build_sample_anchor_receipt()` (line 750) created the candidate mapping in memory.
- `validate_sample_anchor_receipt()` (line 832) checked the candidate’s required fields and frozen policy values.

The separate `publish_sample_anchor_receipt()` function (line 794) was **not called**. It writes a temporary file, creates parent directories as needed, and publishes with no-replace semantics; none of those operations occurred.

## 4. Sampling result

- Positions generated in memory: **20,000** (`int64`).
- Ordered-position SHA-256: **`db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900`**.
- Sample-position file: not created, read, or reused.

## 5. Candidate receipt for owner review

```json
{
  "schema_id": "stage4b_p2_pilot_sample_anchor_v1",
  "schema_version": 1,
  "receipt_id": "stage4b_p2_pilot_core6_v1:db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900",
  "experiment_id": "stage4b_p2_pilot_core6_v1",
  "sampling_method": "numpy_default_rng_choice_without_replacement_v1",
  "bit_generator": "PCG64",
  "sampling_seed": 20261120,
  "population_size": 463255,
  "sample_size": 20000,
  "replace": false,
  "preserve_order": true,
  "ordered_positions_sha256": "db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900",
  "digest_algorithm": "sha256",
  "canonical_serialization": "ordered positions as contiguous signed int64 little-endian bytes, C-order, no framing",
  "created_utc": "2026-11-24T03:52:48.724Z",
  "approval_status": "approved",
  "approval_reference": "TEMPORARY_IN_MEMORY_PREVIEW_ONLY_NOT_APPROVAL"
}
```

The `approval_reference` is a temporary placeholder used only because the existing builder and validator require a nonempty string. It is not a real reference, approval, or approver identity. The builder hard-codes `approval_status` to `approved`; in this preview that literal is not evidence that an owner approved this receipt. The validator checks the approval reference only for non-emptiness and does not authenticate it.

## 6. Validation outcome and digest limitation

`validate_sample_anchor_receipt()` accepted the in-memory candidate’s schema and frozen sampling fields. **Outcome: structural/policy validation PASS.** This does not mean the receipt has been approved, published, or authenticated.

The validator API requires a syntactically valid `expected_receipt_sha256` parameter. To make the in-memory call, the candidate’s canonical JSON bytes plus the publisher’s newline convention were hashed in memory and supplied to that parameter. The value was not independently sourced, retained, published, or presented as an independent anchor. The current mapping validator checks the parameter’s format but does not compare a serialized receipt’s bytes against it. Accordingly, no independently retained receipt-byte digest exists from this task.

The candidate’s sampling contract and ordered-position digest are established for this preview. The receipt does not authenticate the approver or prove that the `approval_reference` is authorized. An owner-provided approval reference and an independently controlled receipt-byte digest remain necessary before any future publication/use decision.

## 7. Operations not performed

- No receipt was published or written.
- No sample-position artifact was created, read, or reused.
- No directory or temporary file was created.
- No feature rows or project dataset values were read.
- No gamma, estimator initialization, fit, prediction, worker, coordinator, preflight, benchmark, or pilot was run.
- No code, configuration, test, manifest, mapping, data artifact, or earlier report was changed.

## 8. Git preservation

Initial branch: `master`. Initial HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`. The pre-existing tracked modifications and untracked paths were present before this preview and were preserved.

Final branch and HEAD are unchanged. The existing tracked modifications and untracked work remain, plus this requested report. Nothing was staged or committed.
