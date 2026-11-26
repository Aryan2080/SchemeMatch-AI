# SchemeMatch Sprint 8B — Sample-Anchor Publication

**Date:** 2026-11-24
**Repository:** `D:\Unsupervised`
**HEAD:** `ff3c0fa455ef82cc821d4e6da31024228e65464b`

## Result

The approval-status defect was corrected, the frozen sample was regenerated in memory and matched its previously reviewed ordered digest, and the approved sample-anchor receipt was published without replacing an existing file. The published receipt was reopened and independently hashed from its raw bytes, then loaded and validated using that observed digest.

This work does **not** authorize or perform resource preflight or the six-run experiment.

## Approval semantics correction

In `src/schememmatch/p2_bench.py`, `build_sample_anchor_receipt()` now defaults to an explicit `pending_approval` receipt with a null approval reference. An approved receipt can be built only with the exact project-owner reference `ARYAN-SCHEMEMATCH-P2PILOT-APPROVAL-20261124-01`. Other strings, including the former preview placeholder, are rejected.

`validate_sample_anchor_receipt()` requires both approved status and that exact reference. `publish_sample_anchor_receipt()` checks for the same status/reference pair before creating a parent directory or staging bytes. The no-replace publication mechanism and the existing frozen sampling, receipt schema, and digest checks remain in place.

The reference is a project-owner declaration. It does not authenticate the person's identity and is not a digital signature. The validator enforces the approved reference for this specific receipt path; this is not a general cryptographic authorization system.

## Synthetic verification

Command, using the intended Python 3.11.9 environment:

```powershell
.venv_kprototypes\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/general_clustering/test_p2_provenance.py tests/general_clustering/test_p2_bench_runner.py
```

Final result: **156 passed in 23.19 seconds**. The tests cover pending preview status, placeholder rejection, acceptance of the project-owner reference, inconsistent status/reference rejection, publication refusal before directory creation, receipt no-replace behavior, and independent raw-byte digest loading, alongside the existing synthetic runner/provenance regression suite.

An initial run before correcting an assertion message pattern had 154 passed and 2 test assertion failures; the assertion pattern was corrected and the exact combined command above was rerun against the final source and test files.

## Frozen sample verification

The configured experiment was loaded with `.venv_kprototypes\Scripts\python.exe` and the existing functions `sample_discovery_positions()` and `sample_positions_sha256()` were used. Positions remained in memory.

| Setting | Verified value |
|---|---|
| Experiment ID | `stage4b_p2_pilot_core6_v1` |
| Population | 463,255 |
| Sample | 20,000 |
| Method | `numpy_default_rng_choice_without_replacement_v1` |
| Seed | 20261120 |
| Bit generator | PCG64 |
| Replacement | False |
| Order | NumPy returned order preserved |
| Ordered-position SHA-256 | `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900` |
| Match to expected digest | PASS |

## Published receipt and independent verification

| Field | Value |
|---|---|
| Receipt | `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1_anchor.json` |
| Receipt size | 803 bytes |
| Raw-byte SHA-256, independently observed after reopening | `9f40e4444452a76ca98e30169fb85e17358e289b49b622bea5cade92a1220299` |
| Ordered-position SHA-256 | `db4e98ffd9e2465ff9df7431dfe8844ae153c5eb351c46a50cd0237d676bf900` |
| Approval reference | `ARYAN-SCHEMEMATCH-P2PILOT-APPROVAL-20261124-01` |
| Approval status | `approved` |
| Receipt creation UTC | `2026-11-24T04:04:41.922841+00:00` |
| Publication observation (filesystem last-write UTC) | `2026-11-24T04:04:41.9258401Z` |
| Independent verification UTC | `2026-11-24T04:04:57.460166+00:00` |
| Python | 3.11.9 |
| Receipt load/validation with observed raw digest | PASS |
| In-memory anchored sample regeneration | PASS |

The observed digest was calculated by reopening the published receipt in binary mode; it was not taken from the candidate or publisher return value. No sample-position file was generated.

## Separate approval record

The dated local record is [p2_pilot_sample_anchor_approval_record_20261124.json](p2_pilot_sample_anchor_approval_record_20261124.json). It binds the exact receipt raw-byte digest and sample-position digest to the experiment and records the validation method and timestamps.

The record is stored separately from the receipt and outside the experiment output directory, but both files are in the same local repository. It is not tamper-proof or independently authenticated. For stronger retention, the owner should store the reported raw receipt digest in a separately controlled location.

## Files changed or added for Sprint 8B

- Modified `src/schememmatch/p2_bench.py` — explicit pending versus approved status, exact owner-reference validation, and publication gate.
- Modified `tests/general_clustering/test_p2_provenance.py` — focused approval semantics and publication/digest tests; valid fixtures use the explicit owner reference.
- Modified `tests/general_clustering/test_p2_bench_runner.py` — existing synthetic positive receipt fixtures updated for the stricter reference contract.
- Added the approved receipt at the path listed above.
- Added the separate approval record and this Sprint 8B report.

## Preservation and limits

- Git branch remains `master`; HEAD remains `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- All pre-existing tracked modifications and untracked work were preserved. Nothing was staged or committed.
- No Parquet feature rows were read. No sample-position artifact was created or read.
- No preflight, telemetry readiness check, worker, coordinator, gamma calculation, estimator initialization, K-Prototypes fit/predict, or experiment output was executed.
- The approval reference and local record do not provide cryptographic identity authentication.
- Receipt integrity and sample determinism do not establish historical artifact-generation provenance or historical M2-F strict-validation lineage.
