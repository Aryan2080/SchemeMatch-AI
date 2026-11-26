# M2-F Strict Numeric-Validation Remediation Plan v1

## 1. Executive recommendation

**Recommendation: use a controlled, non-destructive reproduction in a new staging area, then compare candidate outputs with the existing artifacts. Do not treat inspection of existing Parquet files alone as proof that their source tokens passed M2-B.**

The M2-F audit found that the current worktree contains a strict parser and current aggregation rebuild functions call it, but the production outputs have no historical source/parser identity, per-stage input/output hash manifest, or validation attestation. The aggregation driver's `_skip_if_exists()` checks only existence and nonzero file size. Existing Parquet outputs cannot recover malformed raw tokens that an earlier permissive conversion may have collapsed to missing values or omitted from a partial sum.

The minimum defensible path is therefore:

1. After separate approval for protected input access and execution, capture hashes and provenance for the exact currently approved raw inputs and source snapshot.
2. Recompute the Stage 2 inputs needed for the master in an isolated, versioned staging location with strict token preservation and validation enabled. Do not accept legacy caches as validated hits.
3. Build a candidate master and the required CORE6 and P2-DV candidates from that candidate lineage, also in staging.
4. Compare candidate hashes and structural contracts with the currently published master, CORE6 and P2-DV artifacts. Do not overwrite them. Exact matches permit an attestation that the current artifacts are byte-identical to the outputs of this new strict, reproducible run; they still do not prove what code ran historically. Differences require a separately approved new artifact version and downstream handoff.
5. Publish no candidate or replace no existing artifact until validation succeeds and an explicit publication/replacement authorization is granted.

This is a new verified reproduction/attestation, not retroactive proof that the 2026 historical execution used M2-B. If the requirement is specifically to prove historical parser execution, the existing evidence is insufficient and cannot be repaired by a new run.

**No M2-F remediation, project-data validation, rebuild, publication, preflight, or K-Prototypes execution is authorized by this design-only plan.**

## 2. Scope and evidence basis

This plan is based on:

- `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_strict_numeric_validation_production_lineage_v2.md`.
- Current source inspection of `src/schememmatch/io_utils.py`, `src/schememmatch/aggregation.py`, `scripts/execute_aggregations.py`, and `src/schememmatch/config.py`.
- Existing Stage 2 and Stage 2.2 promotion documentation referenced in the M2-F report.

The M2-F report records that `strict_numeric_series()` is present in the current worktree, with aggregation call sites in L5, L6, L7, L8, L9, L10, L11, L12, L15 and L2-derived fields. It records 18 synthetic tests in the M2-B report, but those tests do not establish production execution. The driver cache guard at `scripts/execute_aggregations.py:79-80` accepts any nonempty path; cache hits in Phases A-E can bypass current parsing, aggregation, or assembly. The Stage 2 report records a later in-place L8/master patch without a complete patch provenance record. The Stage 2.2 promoted-master SHA is useful byte-identity evidence, but it does not prove strict parsing.

This is design-only. No datasets, raw tokens, matrix contents, cache files, or protected split records were opened for this plan. No source, test, configuration, or artifact was modified.

## 3. Option A — Revalidate existing artifacts

### What artifact-only validation can establish

An authorized read-only audit of existing Parquet files could check current bytes against a recorded checksum, file readability, schema, expected columns, key integrity, null/non-finite output values, and other output-level invariants. It can detect some present artifact defects. If a historical expected checksum exists, comparison can establish whether current bytes match that recorded digest.

These checks do **not** establish that original raw numeric tokens were valid. Aggregation is lossy: the final Parquet no longer contains all source lexemes, row-level item inputs, or the evidence needed to tell whether an earlier `errors="coerce"` conversion converted malformed tokens to missing values before a sum. A clean finite aggregate does not prove its components were parsed strictly. The M2-F audit found no per-aggregate historical hashes or parser attestations that would close this gap.

### What a meaningful revalidation would require

To validate original tokens, a future authorized process would need the exact relevant input bytes (or a defensible identity binding to them), parser field coverage, and the approved missing-token policy. It must run the strict parser against those inputs. To bind the result to an existing aggregate/master, it must additionally reproduce the relevant transformation in isolated staging and compare the resulting candidate artifact with the existing artifact by exact content hash (and, where serialization can differ, by a documented canonical semantic comparison plus schema/key checks).

The current records do not identify immutable hashes of the exact historical source inputs or every aggregate output. Consequently, a new scan of the current raw input files could attest that those **current input bytes** pass the strict policy; it cannot prove the bytes were identical to those used historically. A fresh reproduction that matches the current output can establish that the current artifact equals a result produced from the captured current inputs under the strict implementation. It cannot establish the historical process's parser identity.

### Can existing artifacts remain unchanged?

Yes, conditionally. A future staging reproduction may leave the promoted master, CORE6 matrix and P2-DV representation unchanged if:

- A strict rebuild from identified current inputs succeeds.
- Candidate outputs match the existing outputs under an explicit comparison contract (exact SHA-256 preferred for deterministic Parquet serialization; otherwise a separately specified canonical semantic equality check).
- Existing CORE6 and P2-DV bytes are verified against their recorded identities and their required row/order/schema relationships are re-established from the candidate parent lineage.
- The run attestation describes this as a new strict reproduction and records that historic parser execution is unknown.

Without those checks, simply scanning an existing master or CORE6 matrix is insufficient. Whether reproduction can be done while retaining all current downstream bytes is **not known in advance**; existing reports do not prove it. The plan must fail closed on differences and preserve both existing outputs and staging evidence.

### Option A decision

**Artifact-only revalidation is insufficient for closing the data-token lineage gap.** “Revalidate existing artifacts” is acceptable only if it includes a strict validation/reproduction from original relevant inputs, immutable current input identity, and a binding comparison to the existing aggregate/master outputs. At that point it is an isolated fresh execution, even if no production output is replaced.

## 4. Option B — Controlled rebuild

### Rebuild scope

The exact minimum depends on a reviewed feature-to-source dependency map for the approved 11-feature P2-DV contract. That map must be checked before execution; do not infer it from table names. For a defensible **full current master** lineage using the existing Stage 2 driver, the proposed candidate path is:

| Stage | Proposed treatment | Reason |
|---|---|---|
| A: L2 base and L2-derived | Rebuild in staging from identified L2 input bytes, preserving selected nonempty tokens and applying `strict_numeric_series()` to the documented L2 fields. | L2 supplies the key population and derived fields. A legacy L2 cache can bypass raw token validation; a derived Parquet cannot recover lost lexemes. |
| B: L3 base | Either rebuild in staging from identified L3 input under a reviewed L3 parsing/schema policy, or reuse only if its bytes, schema, key alignment and upstream identity are independently verified and captured in the new attestation. | L3 is merged into the master but is not one of the M2-B strict-parser call paths identified in the audit. It still needs an explicit lineage edge for a newly built master. |
| C: L6 orphan preservation | Exclude from the minimum CORE6/master lineage if it is only the separate audit orphan output and is not consumed by the master or selected features. If claiming a complete Stage 2 reproduction, regenerate/attest it separately. | Driver phase C is an auxiliary orphan-preservation artifact; it is not an input in Phase E's master merge. Confirm this from source before future run. |
| D: L5, L6, L7, L8, L9, L10, L11, L12, L15 | Rebuild all outputs used in the full master in staging with current strict parser calls. Narrowing to only feature contributors is possible only after a reviewed feature dependency map proves which aggregates feed the exact P2-DV schema and proves excluded outputs cannot affect its input. | Every Phase D cache hit skips its aggregator. Current source calls the strict parser in the listed aggregator rebuilds. |
| E: master assembly | Rebuild candidate master in staging from the captured A/B/D parent artifacts; verify one-to-one/key/row invariants and capture inputs and output hash. | Existing master cache returns before assembly. The historical L8/master in-place patch lacks a complete before/after provenance record. |
| CORE6 matrix / P2-DV v2 | Rebuild candidates from the candidate master and approved transformation/schema contracts, or independently verify the existing bytes against the candidate chain and record a direct parent-child binding. | Required to bind strict-validated inputs through to the exact model input. If candidates differ, the existing downstream artifacts cannot be assumed to represent the new lineage. |

Phase C is not necessary for the strict numeric-to-master-to-P2-DV path if source inspection confirms it is not consumed; this exclusion must be recorded in the run scope rather than silently omitted. Phase B may be reused only under the conditions in the table; because the existing driver has no provenance-aware cache, its mere presence is not sufficient. The M2-F audit did not establish the exact eleven-feature dependency map, so a narrower feature-only rebuild is not approved by this plan.

### L8/master patch treatment

The historical L8 and master in-place patch is a provenance break unless its original and resulting bytes, procedure, source identity, operator/process and post-patch validation can be independently recovered. Do not attempt to reconstruct that history by inference. The safe candidate process reads current inputs and creates a new staged L8 and master lineage; it never edits the old artifacts. If the candidate equals current bytes, record an equivalence/reproduction attestation. If it differs, retain the old artifacts and require explicit approval for a new versioned lineage and downstream rebuild.

### How strict validation must be applied

- Preserve source numeric tokens for the fields governed by the policy before broad NA parsing can collapse malformed values.
- Run the existing strict parser at every documented numeric/item-code conversion and aggregation point.
- Treat actual nulls and permitted exact blanks according to the approved policy; reject malformed nonempty tokens, whitespace-only values and non-finite values as specified by M2-B.
- On any parser error, stop the stage, write a structured failure record without raw token values, and do not promote partial outputs.
- Record counts by field and error class, not raw offending tokens or beneficiary rows.
- Ensure output construction cannot continue with partial sums after an invalid component.

### Option B decision

Controlled rebuild-to-staging is the clearest and simplest path to establish a new defensible lineage. It must be non-destructive and versioned. It does **not** retroactively prove historical execution. If the candidate reproduces current outputs exactly, those existing artifacts may remain in place while their present equivalence to the new strict run is documented. If it does not, replacement/publication is a separate approval decision.

## 5. Decision matrix

| Criterion | Option A: existing-artifact revalidation | Option B: controlled staged rebuild/reproduction |
|---|---|---|
| Data access required | Output-only checks need existing artifacts; meaningful raw-token validation requires authorized access to exact relevant original input files. | Authorized read of source inputs required for every rebuilt stage; no Validation/Holdout access is implied. |
| Information required | Existing input identities, output hashes, parser policy, and enough raw source detail to reproduce/compare. Current historical records are missing key bindings. | Current input hashes, reviewed source snapshot, configuration/policy, stage graph and output hashes captured during the new run. |
| Technical feasibility | Output-only portion feasible but cannot close M2-F. Revalidation plus deterministic reproduction may be feasible, but historical equality cannot be presumed. | Feasible in principle using existing strict parser and aggregation paths; execution, storage capacity, deterministic output behavior and exact dependencies must be preflighted under separate authorization. |
| Main risk | False assurance from validating only finite/schema-correct aggregates; raw malformed tokens may have been lost. | Resource/time cost; candidate outputs may differ; dirty or incomplete execution identity; accidental overwrite if staging is not isolated. |
| Artifact preservation | Can be fully read-only if limited to output checks; full revalidation needs temporary candidates. | Preserve all existing artifacts. Write only to a new run-specific staging/version path; never overwrite legacy paths. |
| Evidence produced | At best output-content assessment; with raw-input strict scan and exact reproduction, a new reproduction attestation. | Complete new run/stage/artifact lineage from captured inputs through candidate master and downstream model input. |
| Acceptable when | Only for a clearly labeled artifact-level assessment, or when it includes strict raw-input validation plus staged recomputation and exact output binding. Not acceptable as proof of historic parser use. | Recommended when the goal is to establish defensible current lineage for a future P2-BENCH input. Requires separate data-access, execution and any publication approvals. |
| Historical claim | Cannot prove historical M2-B execution without contemporaneous source/run evidence. | Also cannot prove historical M2-B execution; can establish that the current artifact equals a new strict-run output if comparison succeeds. |

## 6. Minimum provenance contract

Use a versioned machine-readable run manifest plus one stage record per stage. Each record must contain at least:

| Field | Requirement |
|---|---|
| `run_id` | Unique, non-reused run identifier. |
| `started_at_utc`, `completed_at_utc` | UTC timestamps; incomplete runs have no successful completion state. |
| `git_head`, `worktree_state` | Commit plus clean/dirty state, including modified, deleted, untracked and relevant ignored execution files. |
| `source_bundle` | Explicit reviewed file manifest with normalized paths, exact-byte SHA-256 values, canonical manifest format, and bundle digest. Do not hash the whole repository blindly or only the parser file. |
| `parser_identity` | `io_utils.py`/strict parser implementation digest, dependency source identity, parser version, and runtime dependency versions. |
| `validation_policy` | Versioned policy ID/digest defining covered fields and null/blank/malformed/non-finite rules. |
| `configuration_identity` | Canonical digest of stage settings, paths/selection rules and schema; separate from source digest. |
| `input_artifacts[]` | Stable artifact ID, logical role, captured byte checksum, size/format, schema/version, source path or approved alias, and parent ID. Raw data values/tokens are not embedded. |
| `output_artifacts[]` | Stable artifact ID, exact byte checksum, size/format, schema/version, row/column metadata where safe, and parent IDs. |
| `stages[]` | Stage name, status, start/end, source/config IDs, input/output IDs, validation result, structured diagnostics, and cache disposition. |
| `validation` | `passed` only if required fields were processed and no invalid token remained; include per-field invalid/missing counts and policy identity, never raw offending tokens. |
| `cache_disposition` | One of `CACHE_MISS`, `VALIDATED_CACHE_HIT`, `UNVALIDATED_CACHE`, `STALE_CACHE`, `CORRUPT_CACHE`, `REBUILD_REQUIRED`, `VALIDATION_FAILED`. |
| `environment` | Python/platform and installed dependency versions already required by the project; no dependency change is part of this plan. |
| `lineage` | Parent-child artifact IDs from input files through L2/L3 and Phase D outputs, master, CORE6 matrix and P2-DV representation. |
| `failure` | On failure, terminal status and structured stage/reason fields; no successful/published flag for partial work. |

Verification: recompute hashes only for artifacts whose access is separately authorized, compare them with manifest values, verify the canonical source manifest and configuration digest, validate parent-child references and stage success, then check output schema/key invariants. A checksum proves byte identity relative to a supplied value, not who approved it, semantic validity, or historical execution. Authentication requires a separately approved trusted channel; this plan does not establish a signer or trust root.

Write stage outputs to a run-specific staging root. Write each file to a temporary sibling and atomically rename it within that staging root only after the write is complete. Record failed/incomplete status and preserve diagnostics. Final promotion, if separately approved, must use a new versioned destination and an atomic directory promotion where supported; if a destination exists, refuse rather than replace it.

## 7. Cache safeguards

Replace existence-only acceptance with a fail-closed contract. A cache is eligible for `VALIDATED_CACHE_HIT` only when all of the following hold:

1. A versioned manifest exists and identifies the exact artifact byte hash.
2. The actual artifact hash matches that manifest hash.
3. Input artifact hashes, source bundle, parser and policy identities, configuration, schema, and relevant environment match the expected cache key.
4. Validation attestation is successful and bound to the exact output hash and strict parser/policy identity.
5. Parent lineage is complete and every referenced artifact identity resolves.
6. The artifact passes structural/schema checks required by that stage.

| Cache state | Required behavior |
|---|---|
| `CACHE_MISS` | Build into new staging output; write manifest only after successful validation. |
| `VALIDATED_CACHE_HIT` | Reuse read-only after verifying all contract hashes and identities. Record the hit and its evidence in the current run. |
| `UNVALIDATED_CACHE` | Do not use as a successful cache hit. Quarantine/rebuild only in a new path after explicit authorization; preserve original. |
| `STALE_CACHE` | Refuse reuse when inputs, code, policy, config, schema or environment identity differs. Create new versioned output only after authorization. |
| `CORRUPT_CACHE` | Refuse reuse; preserve evidence, record mismatch; do not repair in place. A separately approved rebuild may create a new artifact. |
| `REBUILD_REQUIRED` | Terminal gate state until a new authorized staged build produces and validates a candidate. |
| `VALIDATION_FAILED` | Stop dependent stages; preserve failed-stage evidence; never mark output publishable. |

Legacy files with no provenance record are `UNVALIDATED_CACHE`, regardless of file existence, nonzero size, or an old report claiming successful generation. Missing manifests, checksum mismatch, partial runs, interrupted writes and unrecorded manual patches fail closed. A manual change changes the hash and invalidates prior validation/cache state. Do not automatically delete or overwrite legacy artifacts. A cache exception should not be allowed for production model-input lineage; any proposed exception requires explicit risk acceptance and cannot be mislabeled validated.

## 8. Testable acceptance criteria

### Synthetic-only software acceptance

Before any authorized production-data task, synthetic tests must establish:

1. **Strict parser integration:** each documented current rebuild call site passes selected fields through `strict_numeric_series()` and diagnostics identify field/count without leaking tokens.
2. **Token preservation:** CSV reader fixtures preserve whitespace and malformed nonempty tokens in governed columns while retaining approved blank/null semantics.
3. **Invalid input rejection:** malformed nonempty tokens, whitespace-only tokens, booleans where disallowed, `NaN`/infinity spellings and parsed non-finite values fail closed; no partial aggregate is returned or written.
4. **Valid behavior compatibility:** fabricated valid inputs and legitimate missing values produce the existing expected aggregation result/schema.
5. **Phase records:** success, failure, cache disposition, input/output hashes and parser/policy identities are recorded consistently for A-E and downstream stages.
6. **Cache hit:** only a fixture artifact with matching bytes, inputs, source, config, schema and validation attestation is accepted as `VALIDATED_CACHE_HIT`.
7. **Cache negative cases:** absent/legacy manifest, changed input/source/policy/config, missing artifact, hash mismatch, corrupt bytes, interrupted stage and patch without attestation all fail closed and preserve original fixture files.
8. **Lineage:** synthetic parent-child graph covers L2, each included aggregate, master, CORE6 and P2-DV; missing, duplicate, cyclic or contradictory references fail.
9. **Publication failure:** any parser, cache, hash, schema, stage or lineage failure prevents final promotion; existing final fixture destination remains byte-identical.
10. **Non-destructive behavior:** all tests use temporary synthetic inputs and verify no writes outside the temporary test root.

These tests prove software behavior on fabricated data only. They do not establish actual ASUSE token quality, production parser execution, or P2-DV readiness.

### Separately authorized project-data acceptance

Only after explicit data/execution authorization, the production run must establish:

- Input file hashes and approved source population recorded before processing.
- All strict validation fields processed successfully with counts and policy identity recorded.
- Every required aggregate and master candidate created in isolated staging with matching parent hashes.
- Candidate master schema, composite-key invariants, row counts and expected joins pass existing contracts.
- Candidate CORE6 and P2-DV representation satisfy their approved feature order, types, categories and key alignment.
- Candidate-vs-existing comparisons are recorded; no destination is replaced.
- A reviewer verifies hashes, attestations, lineage and failures before any separate publication decision.

This authorization is separate from the synthetic test authorization and does not authorize gamma calculation, K-Prototypes execution, benchmark publication or a pilot.

## 9. Implementation sequence

1. **Policy/source snapshot review.** Confirm the parser field list and token policy; define version identifiers and an explicit source allowlist covering ingestion, aggregation, driver, schemas/configuration and output assembly. Review source identity completeness and dirty-worktree handling. No raw data access.
2. **Synthetic provenance/cache implementation.** Add versioned run/stage/artifact manifest writers and validators; implement the cache state machine; atomic writes inside temporary/staging roots; prevent existence-only cache acceptance. No production outputs.
3. **Synthetic end-to-end tests.** Exercise valid, invalid, cached, corrupted, interrupted and mismatch cases across all planned lineage nodes. Obtain independent source review.
4. **Separate authorization for production input access and strict reproduction.** Confirm the exact Discovery-independent upstream inputs and allowed raw input scope; approve compute/storage limits and staging location. This step is not covered by this plan.
5. **Run new strict lineage in staging.** Capture input hashes before parsing, validate raw tokens, build only scoped candidate outputs, write all stage records, and stop on any failure. Do not touch old canonical artifacts.
6. **Reconcile candidates.** Compare aggregate/master outputs against any existing recorded identity; compare candidate master to the existing master and candidate downstream artifacts to CORE6/P2-DV. Explain differences; do not normalize them away.
7. **Independent verification and classification.** A reviewer verifies manifest hashes, source/policy identity, cache state, validation evidence, and the full artifact graph. Historical outputs retain an explicit historical classification; a new run cannot backdate provenance.
8. **Separate publication approval, if needed.** If all candidate bytes match, issue a new equivalence/attestation without rewriting existing artifacts. If any differ, preserve the old outputs and request a separately approved new version and downstream handoff. No automatic replacement.
9. **Only after unrelated blockers are closed and a new explicit authorization:** perform a fresh P2-BENCH preflight and, if separately authorized, run the frozen experiment. This plan grants neither.

## 10. Remaining blockers and separation of scope

| Blocker | Current implication | Does M2-F remediation close it? |
|---|---|---|
| **M2-F strict numeric lineage** | Historical production execution is not established; a new strict reproduction can establish present reproducibility/validation lineage. | This is the target of this plan, subject to successful authorized work and independent verification. |
| **M2-E Discovery-membership provenance** | Stage 1A-to-CORE6 authoritative membership remains partial/not verified under the separate M2-E investigation. | No. Requires its own approved Discovery-only membership evidence. |
| **Stage 1B full-master-loading discrepancy** | Separate discrepancy documented in prior audits; not reassessed here. | No. It must be reviewed separately and cannot be inferred resolved from strict parsing. |
| **Blocker A source identity** | P2-BENCH explicit source allowlist was remediated, but source identity is integrity evidence and must be captured for the exact future execution; it is not authenticated approval. | No. Validate current state in its own fresh preflight/review. |
| **Approval trust** | Local/operator or caller-provided digest is not an institutional/cryptographic trust root. | No. Do not make an authenticated-approval claim absent an approved trust authority/channel. |
| **Fresh preflight** | Runtime, memory, exact inputs, output destination and current source/configuration need a new read-only check. | No. A successful lineage reproduction does not itself satisfy a later preflight. |

The first P2-BENCH experiment remains blocked until the relevant data lineage is accepted and all independent source identity, membership, approval, supervision, artifact and preflight conditions are satisfied. A complete M2-F result is necessary evidence, not sufficient operational authorization.

## 11. Explicit future authorization required

Before any future restricted action, obtain separately scoped explicit authorization for:

1. **Implementation:** changes to the aggregation driver, parser integration, manifest/cache contract, and synthetic tests. This plan is not implementation approval.
2. **Protected input inspection and strict validation:** opening the specific raw inputs needed by the approved scope, hashing those input bytes, and running strict validation. This plan does not grant raw-data access.
3. **Staged aggregation/reproduction:** execution of the approved Phase A/B/D/E subset and candidate master construction using those protected inputs. No pipeline execution is authorized here.
4. **Downstream lineage verification/build:** reading or rebuilding CORE6/P2-DV candidates, with explicit authorization for exact Discovery-only artifacts and methods. No matrix or representation operation is authorized here.
5. **Artifact publication or replacement:** separate approval to publish a new version or repoint downstream consumers. Existing artifacts must remain preserved; no overwrite is authorized.
6. **P2-BENCH execution:** a separate, explicit authorization after fresh preflight and review of the independent blockers. M2-F planning does not authorize gamma calculation or any model/worker execution.

Approval for one item does not imply approval for the others. Any unexpected input, schema change, validation failure, source mismatch, destination collision or candidate difference must stop the relevant future run for review.

## 12. Worktree and verification summary

- Initial branch: `master`.
- Initial HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- Target report was absent at the start.
- Existing tracked modifications and untracked paths were recorded before writing and preserved; no source, test, configuration, cache or production artifact was changed.
- No files were staged or committed.
- No project tests, scripts, parser, pipeline, or data-processing commands were run.
- This report is the sole new file for this task. Final status should be rechecked after the report is written.

**M2-F remediation planning outcome:** recommended strategy is a controlled, strict, staging-only reproduction with a full provenance chain and no automatic replacement. Artifact-only inspection is not sufficient. The historical claim remains unprovable unless contemporaneous evidence is recovered; the new reproduction must be labeled as new evidence, never backdated.
