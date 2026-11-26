# P2 Discovery Membership Provenance Investigation v1

## 1. Objective and Authorization Scope

This read-only investigation asked whether existing authorized evidence can independently connect the Stage 1A authoritative Discovery population to the 463,255-row Stage 1B CORE6 Discovery matrix and onward to P2-DV v2.

The investigation used existing reports, configuration metadata, source code, Git history, and the already authorized Discovery-only artifacts evaluated during M2-D. No source or data artifact was changed. No row key or key-derived fingerprint is reproduced here.

The combined Stage 1A split-assignment artifact at `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet` was not opened, read, hashed, queried, or otherwise inspected. It contains assignments beyond Discovery and is excluded by this authorization. No raw ASUSE data, master/intermediate dataset, Validation/Holdout records or keys, or split-specific data artifact was opened. A metadata-only directory listing of the P2-DV v2 folder displayed filenames and sizes, including the name and size of a Validation distribution report; that file was not opened or hashed. This metadata listing did not inspect its contents.

## 2. Git HEAD and Initial Worktree State

- HEAD at start: `ff3c0fa455ef82cc821d4e6da31024228e65464b` (`ff3c0fa`).
- M2-C report existed: `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_discovery_data_quality_audit_v1.md`.
- M2-D report existed: `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_discovery_lineage_alignment_verification_v1.md`.
- M2-E target did not exist at start.

Pre-existing tracked modifications:

- `scripts/execute_aggregations.py`
- `src/schememmatch/aggregation.py`
- `src/schememmatch/io_utils.py`
- `src/schememmatch/process_telemetry.py`
- `tests/general_clustering/test_p2_bench_process_telemetry.py`

Pre-existing untracked paths included `.agents/`, `backend/`, `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json`, `reports/environment/`, `reports/final_ieee_report/`, the P2-BENCH/P2-DV reports and artifacts under `reports/general_clustering/`, `scripts/experiments/general_clustering/`, `src/schememmatch/` P2 modules, and synthetic tests under `tests/`. The full initial status was captured before investigation; no pre-existing item was modified.

## 3. M2-D Findings Relevant to Membership

M2-D independently read the authorized Discovery CORE6 matrix and the P2-DV v2 Discovery key sidecar and found:

- Both sequences contain 463,255 keys.
- The CORE6 matrix's four key columns, assembled using the established separator and component order, match the sidecar as a set and in exact order.
- Duplicate, missing, extra, and positional mismatch counts are all zero.
- The six numerical CORE6 columns match the P2-DV v2 Discovery mixed representation bit-for-bit across 2,779,530 values.

The matrix SHA-256 recorded by M2-D is `3b6279775b7962702add993e88fcb87587b1c03afdadcda32ba48156a518205b`; the P2-DV sidecar SHA-256 is `0bd166dbf40b58f5de5f215a0a06b82cbfd6cb067a0fde220e0612842c1de156`. Those facts independently establish artifact-to-artifact alignment. They do not prove that the matrix's keys were assigned to Discovery in Stage 1A.

**Classification:** artifact alignment is **INDEPENDENTLY VERIFIED** (M2-D); Stage 1A population membership remains **NOT VERIFIED** against the authoritative row-level assignment source.

## 4. Candidate Discovery-Only Evidence Inventory

| Candidate | Type and declared purpose | Discovery-only status / safety | What it establishes | Classification |
|---|---|---|---|---|
| `data/processed/general_clustering/matrices/core6_discovery.parquet` | Parquet containing four composite-key columns and six scaled numerical CORE6 columns; Stage 1B report identifies it as the Discovery CORE6 matrix. | The report and file are explicitly Discovery-specific. M2-D inspected this authorized artifact. | Its own key sequence and values are real artifact contents; its keys align exactly with the P2-DV sidecar. It does not independently certify how each key was assigned to Discovery. | **INDEPENDENTLY VERIFIED** for its contents/alignment; membership provenance **NOT VERIFIED**. |
| `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_keys_v2.parquet` | One-column Discovery key sidecar for the published P2-DV v2 representation. | Explicitly Discovery-specific; M2-D inspected it. | It matches CORE6 matrix keys exactly, but is downstream of that representation input and is not an independent Stage 1A assignment list. | **INDEPENDENTLY VERIFIED** for match; not an independent authority. |
| `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet` | Published mixed representation, without establishment-key columns. | Discovery-specific per the P2-DV manifest. M2-D inspected only the authorized Discovery artifact. | Its six numerical columns match the CORE6 input, but without keys it cannot establish population membership. | **INDEPENDENTLY VERIFIED** for numeric equality; no membership proof. |
| `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_dv_representation_manifest_v2.json` | P2-DV metadata manifest. | Only the Discovery metadata fields relevant to this audit were used. | Declares the CORE6 input path, row count and checksum and the Discovery key/mixed outputs. It does not provide a Stage 1A key membership attestation. | **MANIFEST DECLARATION**; selected artifact hash and equality were independently checked in M2-D. |
| `reports/general_clustering/stage1a_scope_split_reconciliation_v1.md` | Stage 1A narrative report describing split assignment methodology and reconciliation. | Documentation; includes aggregate discussion of multiple split categories but no row-level keys were accessed. | Documents deterministic split design, the general-clustering eligibility rule, and the all-split assignment manifest. It is not a row-level Discovery membership list. | **DOCUMENTED**. |
| `reports/general_clustering/stage1b_matrix_preparation_v1.md` | Stage 1B report for numerical matrix preparation. | Documentation; no row-level assignments or keys in the report. | Documents CORE6 selection as Discovery membership plus CORE6 eligibility, inherited by composite-key equality, and reports the resulting matrix shape. It does not bind the exact matrix bytes to a source revision/run. | **DOCUMENTED**. |
| `configs/splits/general_clustering_split_v1.json` | Stage 1A configuration and manifest metadata. | Mixed-split protocol metadata, not a Discovery-only key artifact. It was inspected as permitted configuration metadata; the referenced Parquet was not opened. | Declares the Stage 1A manifest path and SHA-256, source master SHA, deterministic split protocol, and aggregate metadata. It cannot prove the actual contents of the existing CORE6 matrix. | **MANIFEST DECLARATION**. |
| Stage 1A split-count and reconciliation CSVs referenced by Stage 1A documentation | Aggregate report outputs. | Aggregate, multi-category metadata; not row-level Discovery key artifacts. | Can document aggregate totals and reconciliation claims, but cannot compare the matrix's individual keys to the authoritative Discovery assignment. | **DOCUMENTED** only; not an independent membership attestation. |

No separate Discovery-only Stage 1A key export, signed membership receipt, row-key digest, or Discovery-only split assignment manifest was identified in the reviewed reports and inventories. The CORE6 matrix and P2-DV key sidecar are both Discovery-specific artifacts, but their mutual agreement is not independent evidence of Stage 1A assignment.

## 5. Stage 1A Assignment Provenance Findings

### Documented method

The Stage 1A report documents a deterministic split over the general-clustering-eligible population, using a configured seed and deterministic composite-key ordering with a per-stratum shuffle. It identifies `split_assignment` as one of the columns in `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet`. The report and configuration declare a SHA-256 for that combined manifest.

The generating source `scripts/experiments/general_clustering/prepare_split.py` is committed and clean in the current worktree. Static source inspection shows that it constructs the full manifest, assigns split values, verifies uniqueness, writes the combined manifest, then writes a JSON configuration containing the manifest hash and source-master identity. The source code does not create a separate Discovery-only key attestation or Discovery-only assignment export.

### Verification limit

The combined split manifest is specifically excluded from this audit. Consequently, its declared checksum was not recalculated and its Discovery rows were not compared with the CORE6 matrix. The Stage 1A report/configuration are evidence of intended and reported execution, not direct verification of current row-level membership.

**Classification:** split methodology **DOCUMENTED**; actual per-key membership of the existing CORE6 artifact against Stage 1A **NOT VERIFIED**; combined manifest contents **EXCLUDED BY AUTHORIZATION**.

## 6. Stage 1B CORE6 Selection Provenance Findings

### Documented and source-level selection

The Stage 1B report states that CORE6 inherits each row's split assignment from CORE3 by composite-key equality. It describes CORE6 Discovery as the subset of the general population satisfying CORE6 eligibility and reports 463,255 rows. This is a documented method and count.

Static inspection of `scripts/experiments/general_clustering/build_numerical_matrices.py` found:

- Lines 36–45 identify the canonical master, combined Stage 1A manifest and expected master checksum.
- Lines 162–183 calculate and print the master and split-manifest checksums, load the full split manifest, and assert aggregate split counts.
- Lines 194–200 load requested master feature/key columns and construct a composite-key index.
- Lines 294–316 define CORE6 Discovery as the Discovery assignment intersected with CORE6 eligibility, check subset membership against CORE3 Discovery, and select features by those keys.
- Lines 339–353 write the Discovery and Validation matrix artifacts.
- Lines 523–526 print output checksums; the script does not persist a run ID or a source/configuration revision identity alongside the matrix.

The code reads the combined assignment manifest, including assignments beyond Discovery, and its later integrity section explicitly references the holdout-key set (lines 505–517). In addition, line 197 calls `pq.read_table(MASTER, columns=NEED).to_pandas()` before selecting matrix rows by split keys. As written, this materializes those key and six feature columns for the entire master, rather than first restricting the master read to Discovery/Validation keys. This conflicts with the Stage 1B report's statement that Holdout feature values were never loaded. This is a static source-code finding; the script was not executed during M2-E, the master was not accessed, and this investigation cannot establish what happened in the historical run.

The Stage 1B report documents the CORE6 output hash only by a 16-character prefix and reports the input manifest hash by prefix. The M2-D checksum is a current full-file checksum of the matrix, but no existing run record binds that exact checksum to a particular invocation of the builder, the exact split-manifest bytes, or the builder source revision.

**Classification:** CORE6 selection mechanism **SOURCE-CODE EVIDENCE** and **DOCUMENTED**; execution of that precise source against the declared Stage 1A manifest to produce the current exact matrix **NOT VERIFIED**.

## 7. Git and Source-Revision Provenance

Read-only Git history reports the latest relevant committed source revision for both:

- `scripts/experiments/general_clustering/prepare_split.py`
- `scripts/experiments/general_clustering/build_numerical_matrices.py`

as commit `32ba039e46377976e59092a7f0764917dd87cb74` (`2026-11-14`, “Initial SchemeMatch project baseline: preprocessing, clustering and optimisation”). Neither file is locally modified. Current repository HEAD is `ff3c0fa455ef82cc821d4e6da31024228e65464b`.

The Stage 1B builder source is part of the committed repository history, but the output artifact is ignored under `/data/` and is not Git-tracked. Git therefore does not bind the current matrix bytes to that source revision. The builder prints hashes at runtime but does not persist a run record containing its Git revision, dirty state, command/configuration digest, input manifest checksum, output checksum, and timestamp. The Stage 1B narrative report supplies partial checksum prefixes, not a complete execution attestation.

The Stage 1A JSON config declares the combined split manifest checksum, but it does not declare the code revision that produced it. Its declaration does not independently prove the manifest content or establish that the later CORE6 matrix builder consumed those exact bytes.

**Classification:** source code revision **INDEPENDENTLY VERIFIED** in Git history; binding from that revision and a particular execution to the existing CORE6 matrix **NOT VERIFIED**. The matrix SHA is an integrity fingerprint of the matrix currently observed, not authenticated proof of how it was produced.

## 8. Evidence Classification Register

| Claim | Classification | Basis / limit |
|---|---|---|
| Current CORE6 Discovery matrix has 463,255 rows and carries four key fields plus six numerical fields. | **INDEPENDENTLY VERIFIED** in M2-D | Direct authorized artifact inspection. |
| CORE6 matrix keys and P2-DV Discovery sidecar keys have exact set and ordered-sequence equality. | **INDEPENDENTLY VERIFIED** in M2-D | Direct key sequence comparison; zero discrepancies. |
| CORE6 six-feature values equal P2-DV mixed numerical values bit-for-bit. | **INDEPENDENTLY VERIFIED** in M2-D | Direct bounded comparison; zero mismatched values. |
| Stage 1A used deterministic split assignment and declares a combined-manifest checksum. | **DOCUMENTED** / **MANIFEST DECLARATION** | Stage 1A report/config; actual combined artifact is excluded. |
| Stage 1B intended to select CORE6 rows using Discovery assignment plus CORE6 eligibility and composite-key equality. | **SOURCE-CODE EVIDENCE** / **DOCUMENTED** | Builder and Stage 1B report; source execution is not bound to current matrix. |
| Stage 1B source guarantees that Holdout feature values are not loaded. | **FAIL as a source-code guarantee; historical execution NOT VERIFIED** | Builder line 197 loads the requested master columns before split-based key selection; this conflicts with the Stage 1B report's claim. No master or combined manifest was accessed in M2-E. |
| The exact current CORE6 keys are all assigned to Discovery in the authoritative Stage 1A manifest. | **NOT VERIFIED** | Requires comparing against excluded row-level assignment artifact or an already-existing trusted Discovery-only attestation; none was found. |
| A separate safe Discovery-only Stage 1A membership attestation already exists. | **NOT VERIFIED** (no candidate identified) | Reviewed artifact inventories and reports identify the combined manifest and downstream matrix/sidecar, but no independent attestation. |
| The current CORE6 matrix was produced by the current committed builder revision in a specific execution. | **NOT VERIFIED** | No persisted execution ID/source revision binding; output is ignored by Git. |
| The contents of the combined Stage 1A manifest. | **EXCLUDED BY AUTHORIZATION** | Not opened, read, hashed or queried. |

## 9. Excluded Artifacts and Reasons

| Artifact/source | Reason not inspected |
|---|---|
| `data/processed/general_clustering/general_clustering_split_manifest_v1.parquet` | Combined per-row assignment artifact includes non-Discovery split information; expressly prohibited. |
| Canonical master and upstream/intermediate aggregation data | Full-population or mixed-split contents; expressly prohibited. |
| Any Validation or Holdout matrix, key list, row, or split-specific data output | Expressly prohibited. |
| Raw ASUSE input files | Expressly prohibited. |
| Stage 1A or Stage 1B generating scripts at runtime | Execution could access prohibited data, rebuild outputs, or modify artifacts; static source inspection only. |

The Stage 1B report and split configuration contain aggregate multi-split metadata. They were inspected as documentation/configuration expressly allowed for understanding the Discovery process; no row-level Validation/Holdout values or keys were read. The separate Validation distribution file surfaced only as a filename and size in a directory metadata listing; its contents were not opened or hashed.

## 10. Exact Unresolved Gaps

1. **No independent safe membership anchor located.** There is no identified Discovery-only Stage 1A assignment/key artifact or trusted attestation that can be compared to the CORE6 keys under this authorization.
2. **No exact output-to-execution binding.** The current CORE6 matrix checksum is known from M2-D, but no persisted Stage 1B run record binds it to the Stage 1A manifest checksum, builder source revision, code/worktree state, and execution parameters.
3. **No independent verification of historical input use.** The Stage 1B source and report describe the intended selection process, but the builder was not rerun and the combined assignment manifest was not opened.
4. **No authenticated provenance.** File hashes establish byte identity when independently compared; they do not authenticate the author, split semantics, or the semantic correctness of historical selection.
5. **Source/report discrepancy in Holdout access claim.** The committed Stage 1B builder reads requested feature columns from the full master before restricting rows, while its report says Holdout feature values were never loaded. The actual historical execution cannot be adjudicated without new authorized evidence; no data was read to investigate this discrepancy.

Closing these gaps requires a future, separately authorized source of evidence. A safe option would be a pre-existing, independently reviewed Discovery-only membership receipt or attestation that contains no non-Discovery assignments and binds the Discovery key sequence/digest to the Stage 1A run identity. Creating such a receipt now from the combined manifest would violate this task's authorization and is not proposed here.

## 11. Read-Only Commands and Methods

Commands and methods used from `D:\Unsupervised`:

- `git rev-parse HEAD` and `git status --short` for initial worktree state.
- `Test-Path` / `Get-Item` for M2-C, M2-D, and target-report existence.
- `Get-Content` for authorized Stage 1A/Stage 1B/M2-C/M2-D reports, safe source inventory, and split configuration metadata.
- `Select-String` and `rg -n` for static source/document references; no source was executed.
- `git log -1 --format=... -- <source path>` and `git status --short -- <source path>` for read-only source revision state.
- `git ls-files` / `git check-ignore` for Git tracking metadata on the CORE6 artifact path; no content access through Git.
- M2-D's prior checksums and comparisons were cited as existing evidence; no sample artifact or prohibited split manifest was accessed.
- `git diff --check` and a trailing-whitespace scan of the new report for final verification.

Two investigative commands did not complete as intended: one used an incorrect path for the safe-source inventory report (the corrected path was subsequently read), and one PowerShell command had a parse error before execution. Neither command read a protected artifact or changed the worktree. No tests, project scripts, or data-generation commands were run.

## 12. Final Worktree Integrity Check

Final HEAD remained `ff3c0fa455ef82cc821d4e6da31024228e65464b`. The five pre-existing tracked modifications listed in Section 2 remain present. All pre-existing untracked paths remain present. The only new path is this M2-E report. `git diff --check` passed; the new report has no trailing whitespace. Nothing was staged or committed.

## 13. Overall M2-E Conclusion

**M2-E outcome: PARTIAL.**

The existing authorized evidence establishes that the current Discovery CORE6 matrix and P2-DV v2 Discovery artifacts agree exactly, and it documents a deterministic Stage 1A split plus a Stage 1B CORE6 selection method based on composite-key equality. It does **not** independently establish that every key in the exact current CORE6 matrix belongs to the authoritative Stage 1A Discovery assignment, nor does it bind the matrix checksum to a specific historical builder execution and source revision. No separate safe Discovery-only authoritative membership attestation was identified.

No Validation/Holdout artifact contents, row keys, or records were accessed. The combined Stage 1A manifest was not opened. No sample positions, gamma, estimator, worker, benchmark, pilot, rebuild, or data-processing run was accessed or executed. No source, data, configuration, or dependency was modified; nothing was staged or committed.
