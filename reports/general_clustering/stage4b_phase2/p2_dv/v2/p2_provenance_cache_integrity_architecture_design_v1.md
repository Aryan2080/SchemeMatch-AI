# P2 Provenance and Cache-Integrity Architecture Design v1

> **Status: proposed design only.** No implementation, data processing, tests, validation, or pipeline execution was authorized or performed for M2-G. The examples and schemas below are illustrative contracts, not existing project artifacts.

## 1. Executive Summary

M2-A through M2-F found that the project has useful source code, synthetic validation evidence, and exact downstream artifact comparisons, but lacks the production execution attestations needed to connect those facts. The current Stage 2 driver can reuse existing outputs based on existence and nonzero size. The Stage 2 report does not identify the parser/source revision and records a later in-place L8/master patch without an artifact-level validation record. Stage 1A/1B reports document intended membership and CORE6 selection, but there is no independent Discovery-only membership attestation bound to the exact current CORE6 matrix. M2-D verified the current CORE6-to-P2-DV key/numeric alignment; that does not establish upstream production lineage.

This design proposes an append-only provenance chain with:

1. A versioned strict-validation policy and an immutable digest of the exact source bundle used.
2. Separate identities for source state, synthetic test executions, and production validation executions.
3. A machine-readable run attestation for every pipeline invocation and stage, including inputs, outputs, validation results, cache disposition, errors, and parent runs.
4. Cache reuse only when artifact bytes and a complete, matching provenance attestation validate against the requested cache identity.
5. A lineage graph from parser through P2-DV, plus a Discovery-only membership receipt produced without exporting other split assignments.
6. Patch-as-new-artifact handling; in-place edits invalidate prior provenance.
7. Staging and atomic publication with failed/incomplete records and no automatic deletion or replacement of existing artifacts.

SHA-256 and HMAC values provide integrity or keyed comparison, not human authorization. A signature can authenticate a receipt only after the project establishes a signer authority, key custody, pinning, rotation, and revocation process. Those governance decisions are unresolved and are not invented in this design.

## 2. M2-A Through M2-F Evidence Context

| Work | Relevant evidence | Design implication |
|---|---|---|
| M2-A | Audited the feature-preparation path and identified upstream numeric parsing as a risk. | Validation policy must identify the parser and the precise fields/stages it covers. |
| M2-B | Added `strict_numeric_series()` and `NumericTokenValidationError`; its report records 18 passing synthetic tests. | Synthetic test success must be recorded separately from production execution and must not certify cached production data. |
| M2-C | Inspected the published Discovery representation; row-level upstream membership and strict parser lineage remained limited. | Downstream schema/content checks do not prove source-token validity or split membership. |
| M2-D | Independently verified exact CORE6-to-P2-DV Discovery key order and bitwise equality of numerical values. | Preserve this edge as an explicit content-hash lineage link, without claiming upstream validation. |
| M2-E | Did not find a separate authoritative Discovery-only Stage 1A membership receipt or execution binding for the exact CORE6 matrix. | Introduce a restricted Discovery-only membership attestation bound to the exact CORE6 output. |
| M2-F | Could not establish production use of M2-B; current existence-based cache paths can bypass parser execution; the Stage 2 report notes an in-place L8/master patch. | Cache hits need artifact-bound attestations, and patches must become new lineage nodes. |

These reports are evidence about the inspections performed. They do not substitute for future production records.

## 3. Current-State Weaknesses

Static source/report evidence relevant to this design:

- `src/schememmatch/io_utils.py::strict_numeric_series()` and `NumericTokenValidationError` are present in the current worktree. The source is modified relative to HEAD; the M2-B test and report files are untracked. No immutable parser version identifier or source digest is recorded in the existing production run report.
- `scripts/execute_aggregations.py::_skip_if_exists()` returns true for an existing nonempty file. Phase A L2, L2-derived, Phase B L3, Phase C orphan, Phase D aggregates, and Phase E master have skip paths. Phase D records a `cached` boolean for aggregate entries, but no parser identity or “validated against exact artifact bytes” status. Other phase cache dispositions are not comprehensively recorded.
- `reports/integration/stage2_aggregation_run.md` records a local timestamp and aggregate summary, including uncached Phase D entries. It does not bind inputs/outputs to a source revision, validation identity, or unique run ID. Its amendment documents an in-place L8/master patch without a complete patch or post-patch validation record.
- The Stage 1A report/configuration and Stage 1B report describe split/CORE6 methodology, but the combined split manifest has no safe separately published Discovery-only membership attestation. The Stage 1B output hash is documented only in truncated form and not bound to a run/source identity.
- M2-D verified current CORE6 and P2-DV artifact alignment, but M2-E could not establish the exact CORE6 matrix's Stage 1A row membership. M2-F could not establish strict numeric validation of the existing aggregation outputs.

The design therefore treats existing historical outputs as unverified until evidence already exists; it does not infer validation from dates, source imports, file presence, synthetic tests, or downstream numerical cleanliness.

## 4. Architecture Principles and Trust Boundaries

1. **Content-address every artifact.** Store SHA-256, byte size, schema/version, stable artifact ID, and parent references. Recompute checksums when consuming a cache.
2. **Bind execution to exact code/configuration.** Record Git revision and dirty state, and digest an explicit reviewed source bundle. Execute from an immutable snapshot or verify the exact bundle used; a commit ID alone is insufficient for dirty or untracked code.
3. **Separate claim types.** Source identity, synthetic-test result, production validation result, content integrity, and authorized approval are different claims.
4. **Fail closed.** Unknown, missing, malformed, stale, or mismatched provenance is not a cache hit.
5. **Append rather than mutate.** Runs, artifact versions, attestations, and patches are immutable records. New versions supersede old versions by explicit reference; no implicit in-place overwrite.
6. **Protect sensitive content.** Never record source tokens, row payloads, or establishment keys in diagnostics. Use field names, aggregate invalid counts, and run/stage context only.
7. **Keep trust explicit.** Unsigned hashes detect accidental changes only when the expected value is independently protected. A manifest's own `approved` property is not approval.
8. **Preserve current data.** Failed or stale artifacts are marked and isolated from use; no automatic delete, move, quarantine, or replacement is performed.

### Distinct identity layers

| Identity | Answers | Does not answer |
|---|---|---|
| Source identity | Which exact source/config bytes were selected for execution? | Whether a trusted person approved them. |
| Synthetic test execution | Which test code/environment ran against fabricated fixtures, and with what result? | Whether production inputs were validated. |
| Production validation execution | Which exact inputs were parsed under which policy, and did the run complete? | Whether the source data is semantically correct or an operator was authorized. |
| Artifact integrity | Do the current bytes match an expected digest? | Who produced or approved those bytes. |
| Approval authentication | Did a recognized authority sign a defined payload? | Whether the authority/key governance is legitimate unless governance is established. |

## 5. Design A — Immutable Validator Identity

### 5.1 Identity content

Define a versioned validator identity as a canonical digest over:

- `validator_id` and semantic version, for example a future stable name such as `schememmatch.strict_numeric_tokens` plus an explicit policy version. The example is a proposed naming convention, not a current identifier.
- Digest of an explicit source bundle containing the parser module, aggregation call sites, input-token preservation code, aggregation driver, relevant schemas/configuration, and direct project imports required for those paths.
- Canonical validation-policy document: selected fields, stages, accepted numeric syntax, missing-value policy, failure classes, and diagnostic contract.
- Required schema and artifact-format versions.
- Runtime identity: Python implementation/version, OS/platform, and versions of libraries that can affect token conversion or CSV/Parquet semantics (at minimum pandas, NumPy, and PyArrow where used).
- A canonical file manifest sorted by normalized repository-relative POSIX path, with each entry's byte length and SHA-256.

Do not hash the entire repository. Maintain a reviewed allowlist and test it against import references. Reject absolute paths, `..`, duplicate normalized paths, case-colliding paths on case-insensitive filesystems, and symlinks unless the target is explicitly resolved and included. Exclude generated outputs and secrets.

### 5.2 Dirty worktrees and time-of-check/time-of-use

Record both:

- `git_head`: exact commit hash, or null for an uncommitted/unborn repository.
- `worktree_state`: `clean` or `dirty`, with an explicit list of modified, added, deleted, and untracked execution-relevant files and each effective content digest.

For a dirty run, compute the source bundle digest from the actual selected file contents, not `git diff` text alone. The manifest distinguishes committed tree digest from bundle digest. Recommended safe execution is to create a content-addressed immutable source snapshot, set it read-only, and launch the process from that snapshot. If execution cannot be isolated from concurrent source edits, capture bundle identity before and after; any change invalidates the run. A future production policy should reject dirty execution by default, with any exception explicitly configured and reviewed. No current policy is silently changed by this design.

Disk hashes alone do not prove the bytes of already-imported Python modules. The execution snapshot/subprocess boundary is intended to make the executable import path correspond to the recorded bundle. If the implementation instead imports the mutable checkout before identity capture, it must report identity as incomplete and fail production attestation.

### 5.3 Validation semantics

The versioned policy must state explicitly:

- Actual null and exact empty string: missing according to field policy.
- Whitespace-only strings: invalid unless a field-specific approved rule says otherwise.
- Other malformed nonempty strings: invalid; never silently coerced to missing or zero.
- Boolean scalars: invalid for numeric measurement fields.
- Parsed `NaN`, positive/negative infinity, and non-finite numeric scalars: invalid.
- Legitimate missing values remain missing; no imputation is introduced by validation.
- Numeric token syntax follows the documented ASUSE field format. Any nonstandard sentinel must be explicitly declared per field; no broad inferred missing vocabulary.

The policy enumerates table, field, semantic role (item code/value/indicator), missingness treatment, and downstream aggregation use. Validation fails before item filtering or accumulation where malformed values could otherwise disappear. Diagnostics contain stage, field, malformed count, non-finite count, and chunk ordinal if useful—never offending tokens or row keys.

### 5.4 Propagation

The validator identity and validation policy digest must be repeated by reference in every production stage record that consumes numeric source fields, all derived aggregate artifact manifests, the master lineage record, and the CORE6 build record. A downstream stage may inherit a validated status only by following a checksum-verified parent attestation chain.

## 6. Design B — Production Execution Attestation

Use a versioned JSON schema with a deterministic canonical serialization (UTF-8, normalized POSIX path strings, sorted object keys, fixed separators, no NaN/Infinity JSON values, and no ambiguous duplicate keys). Store the attestation outside the artifact bytes it describes to avoid self-reference. Define `attestation_sha256` over the canonical record excluding that self-hash field.

Illustrative shape (placeholders only):

```json
{
  "schema": "schemematch.pipeline_run_attestation",
  "schema_version": 1,
  "run_id": "<generated-unique-id>",
  "run_status": "RUNNING | SUCCEEDED | FAILED | INCOMPLETE",
  "started_at_utc": "<UTC timestamp>",
  "completed_at_utc": null,
  "git": {
    "head": "<commit-or-null>",
    "worktree_state": "clean | dirty",
    "source_bundle_sha256": "<digest>",
    "source_manifest": "<content-addressed manifest reference>"
  },
  "configuration": {
    "config_id": "<stable ID>",
    "schema_version": 1,
    "canonical_config_sha256": "<digest>"
  },
  "validator": {
    "validator_id": "<versioned ID>",
    "source_bundle_sha256": "<digest>",
    "policy_id": "<versioned policy ID>",
    "policy_sha256": "<digest>"
  },
  "runtime": {"python": "<version>", "platform": "<platform>", "dependencies": {}},
  "stages": [],
  "parent_run_ids": [],
  "errors": [],
  "attestation_sha256": "<digest>"
}
```

Each stage record contains stable `stage_id`, operation/version, start/end times, status, cache disposition, parser identity when relevant, validation completion and counts, input artifact references, output artifact references, and structured safe diagnostics. Each artifact reference contains stable ID, version, media/schema type, relative immutable path, byte size, SHA-256, and parent artifact IDs. Record output checksums only after close and successful validation.

### Atomic and incomplete-run behavior

1. Create a unique non-existing staging run directory; refuse collisions.
2. Write an initial `RUNNING` record atomically before work starts.
3. Write each output to a temporary file in the same filesystem, close it, flush/fsync where supported, validate it, calculate its digest, then atomically rename it inside staging.
4. On every controlled error, preserve completed staging outputs and write a terminal `FAILED` record with stage/error diagnostics. On abrupt termination, absence of a terminal record means `INCOMPLETE`; do not infer success from output presence.
5. After all stages pass, write the final immutable attestation atomically. Publish a final pointer/manifest last, so its presence is the completion marker. Never publish a partial run.

Filesystem durability and atomic rename semantics vary by platform. The implementation must validate the chosen same-volume publication primitive and handle interrupted writes conservatively. No signing authority is assumed. A signature envelope can be added only after signer/key governance is approved.

## 7. Design C — Cache-Integrity State Machine

### 7.1 Cache identity

Derive a canonical `cache_key` from:

- Exact checksums of all input artifacts and their schema versions.
- Parent artifact lineage IDs and checksums.
- Source bundle and parser identities.
- Validation policy identity and field coverage.
- Stage operation/configuration digest.
- Output schema/format version.
- Relevant runtime/dependency identity.
- Any transformation/scaler identity applicable to that stage.

The output artifact's own checksum is stored in its attestation and verified on every hit. Timestamps, filenames, row count, nonzero size, or a self-declared `validated=true` flag are never cache identity.

### 7.2 Required states and behavior

| State | Definition | Allowed behavior |
|---|---|---|
| `CACHE_MISS` | No output/attestation exists for the requested cache key. | Build in a unique staging location; publish only after validation succeeds. |
| `VALIDATED_CACHE_HIT` | Output bytes match recorded digest; complete attestation is valid; inputs, source, policy, schema and runtime identity match request; required validation succeeded. | Reuse read-only and record the hit in the new run attestation. |
| `UNVALIDATED_CACHE` | Output exists but lacks a complete attestation proving its validation lineage. | Do not consume. Preserve it. Require explicit authorization to generate a new version or to perform a separately approved revalidation. |
| `STALE_CACHE` | Attestation is structurally valid but cache key differs from current request (e.g., source, policy, input, schema, or environment changed). | Do not consume. Mark `REBUILD_REQUIRED`; preserve the existing version. |
| `CORRUPT_CACHE` | Bytes fail checksum, file/schema validation, manifest parse, or lineage consistency. | Do not consume or repair in place. Record refusal; preserve the artifact for review. Any quarantine is a separate approved operation. |
| `REBUILD_REQUIRED` | A stale/unvalidated/corrupt or incompatible output cannot satisfy the request. | Stop by default. A new version can be built only with explicit authorization; never silently replace. |
| `VALIDATION_FAILED` | Current parsing or artifact validation detects an error. | Abort publication for the stage/run, record safe diagnostics, retain staging evidence, and keep any prior artifact unchanged. |

An absent or malformed provenance record cannot be reconstructed from output appearance. Manual edits invalidate the previous checksum and therefore the previous cache status.

### 7.3 Exceptional cases

- **Dirty source:** cache hit requires exact recorded dirty-source bundle digest; default policy should force `REBUILD_REQUIRED` or refuse production use unless dirty snapshots are explicitly allowed.
- **Partial/interrupted run:** staging without a valid terminal record is `INCOMPLETE`; no output is published. Preserve it; recovery is a new run or an explicitly authorized continuation with a new record.
- **Manual patch:** never patch in place; see Section 10. Any detected checksum change invalidates old cache evidence.
- **Stale manifest:** reject if its schema or cache identity does not match, even when the artifact bytes remain unchanged.
- **Existing destination:** fail closed on path collision. Use immutable versioned paths or an explicit reviewed promotion pointer; never overwrite.

## 8. Design D — Artifact Lineage Graph

Represent the pipeline as immutable artifact nodes and transformation edges:

```mermaid
flowchart LR
  P[Strict parser + policy identity] --> L2[L2/interim artifact]
  P --> A[Auxiliary and Phase D aggregates]
  L2 --> D[L2-derived artifacts]
  L2 --> M[Master dataset]
  D --> M
  A --> M
  M --> C[CORE6 Discovery matrix]
  S[Stage 1A split-run identity] --> C
  E[CORE6 eligibility/filter policy] --> C
  C --> K[Discovery key membership receipt]
  C --> V[P2-DV v2 representation]
  K --> V
```

Each node records stable artifact ID/version, content SHA-256, size, media/schema version, creation timestamp, generating run ID, source/config identity, validation-attestation reference, cache disposition, and immutable storage reference. Each edge records the transformation ID/version, ordered parent IDs/checksums, configuration digest, and resulting artifact ID/checksum. A downstream attestation is valid only if every referenced parent checksum and attestation chain validates.

The strict-validation evidence belongs to the relevant parser-consuming stage and flows as a reference through the output node; it is not a free-standing boolean copied onto later artifacts. The CORE6 node must point to the exact master checksum, Discovery membership receipt, split/filter identities, builder bundle, and output checksum. The P2-DV node must point to the exact CORE6 checksum and mapping/schema identities.

This graph can establish byte-level lineage without exposing tokens or rows: artifact references and checksums are sufficient to connect stages. It does not establish semantic correctness or authorization without a trusted verification/approval process. Hashes are integrity identifiers, not signatures.

## 9. Design E — Safe Discovery-Only Membership Attestation

### 9.1 Generation boundary

In a future separately authorized operation, a controlled Stage 1A attestation process reads the assignment source internally, filters to Discovery, and emits only a Discovery-scoped receipt. It must not export, log, hash individually, or expose Validation/Holdout keys or assignment rows. If reading the combined assignment file is not allowed, the process requires a separately authorized source/read boundary or an already-created Discovery-only source. This design does not authorize that read now.

The receipt records:

- Receipt schema/version and stable Discovery population ID.
- Stage 1A run/config/source identity and input manifest checksum.
- Split algorithm/policy identity and `split_assignment == DISCOVERY` predicate ID.
- CORE6 eligibility/filter identity and implementation digest.
- Exact Discovery CORE6 count.
- Key schema: component names, string types, required component widths, and canonical serialization version.
- Ordered key sequence digest and digest algorithm.
- CORE6 matrix artifact ID/version and checksum once built.
- Creation timestamp and approval/authentication status based on an actual trusted process, not a self-reported field.

### 9.2 Canonical key encoding and privacy

Canonicalize each exact string key component as UTF-8 with unambiguous length-prefix encoding; concatenate records in the declared matrix row order (or define one stable key sort order and require the matrix to use it). Record count and serialization version in the digest domain. Do not normalize keys by trimming or numeric conversion. The verifier streams the CORE6 key columns in order, recomputes the digest, checks uniqueness/count/schema, and compares it with the receipt. This does not need row-level keys in logs.

A plain SHA-256 of a key sequence is an integrity fingerprint, not an authenticated membership claim, and may have privacy risks if candidate keys are guessable. Recommended privacy option: use HMAC-SHA-256 with a protected key held outside the repository and expose only a verifier service or controlled verification process. The HMAC secret/key must not be embedded in the receipt or runner. Alternatively, a cryptographically signed receipt can authenticate a public digest, but key exposure risk still needs review.

### 9.3 Trust and approval decisions

No signer, key, authority, or trust root is established by this design. Before relying on signatures, the project must define authorized signer roles, protected private-key custody, public-key pinning outside untrusted run inputs, key IDs, expiry, revocation, rotation, emergency response, and audit retention. A repository-held public key is not trusted merely because it is in the repository. Until that process exists, receipts can be classified as structurally consistent but unauthenticated.

## 10. Design F — Manual Patch and Repair Provenance

Treat a patch as a transformation creating a new artifact node; never mutate the prior artifact in place. A patch record must include:

- Patch schema/version and unique patch/run ID.
- Original artifact ID/version/checksum and immutable location.
- Resulting artifact ID/version/checksum and new immutable location.
- Parent run ID and upstream lineage references.
- Reason/change request reference and approved operator/process identity.
- UTC start/completion timestamps.
- Patch procedure/source bundle and configuration digests.
- Validation plan and completed results, including relevant strict-token/data invariants.
- Status `SUCCEEDED`, `FAILED`, or `INCOMPLETE`.

Do not store sensitive tokens or row data in the patch record. A checksum mismatch against the original invalidates its previous cache/validation state. If an existing workflow performs an in-place edit, its old attestation must be marked invalid and the artifact remains untrusted until an explicitly authorized migration creates a new version and validates it. The historical L8/master patch is not reconstructed by M2-G.

## 11. Design G — Failure, Publication, and Recovery Controls

1. Parsing, validation, input checksum, cache identity, schema, source identity, or lineage failure sets a terminal failed/incomplete status and blocks downstream publication.
2. A stage cannot proceed on an `UNVALIDATED_CACHE`, `STALE_CACHE`, `CORRUPT_CACHE`, or `VALIDATION_FAILED` input.
3. Outputs are written to unique staging locations. Validate the closed bytes, then atomically finalize within a run directory. The final run manifest/pointer is written last as the publication marker.
4. Existing published outputs are immutable. No failed run overwrites a prior run. Promotion to a “current” pointer is a separate atomic, reviewed operation with collision checks.
5. On interruption, absence of the terminal attestation/publication marker means incomplete, even if files exist. Recovery reads only manifests and checksums; it does not infer success from timestamps or filenames.
6. Preserve failed staging output and diagnostic records for review. Do not automatically delete or quarantine files. Any cleanup/rebuild/replacement requires explicit authorization and a recorded action.
7. Downstream P2-DV and benchmark publication gates validate the complete upstream attestation chain and exact artifact hashes before use. Existing safety and authorization gates remain independent.

This is a proposed architecture. It does not change current P2-BENCH/P2-PILOT runner behavior or authorize execution.

## 12. Design H — Phased Migration

### Phase 0 — Design and policy decisions

Approve schemas and canonical serialization; source allowlist; parser policy version; artifact IDs/versioning; cache state transitions; Discovery key serialization/privacy method; trust authority and approval boundary; retention and recovery behavior.

### Phase 1 — New-run provenance

Add run/source/policy attestations for future authorized runs. Validate them with synthetic fixtures. Do not edit historical artifacts. Store test-run records separately from production records.

### Phase 2 — Cache enforcement

Replace existence-only acceptance with the state machine. Existing outputs without attestations classify as `UNVALIDATED_CACHE`; no automatic rebuild or deletion. Require explicit authorization to produce new immutable versions or conduct controlled revalidation.

### Phase 3 — Downstream lineage

Link aggregation outputs to master, master to CORE6, and CORE6 to P2-DV through verified content checksums and transformation/source identities. Make downstream publication require the chain.

### Phase 4 — Discovery membership attestation

Implement a Discovery-only receipt generator and verifier after the protected source boundary, key digest privacy method, approval authority, and storage/custody procedures are separately approved. Verify against the existing CORE6 key sequence only under future authorization; do not regenerate or reorder historical artifacts implicitly.

### Phase 5 — Historical artifact classification

Classify each existing artifact individually as:

- `HISTORICAL_PROVENANCE_VERIFIED`: trusted complete evidence binds exact bytes to source, inputs, validation execution, and lineage.
- `HISTORICAL_PROVENANCE_PARTIAL`: some links are independently supported, but at least one required link is missing.
- `HISTORICAL_PROVENANCE_UNKNOWN`: evidence cannot establish producing execution or validation.
- `HISTORICAL_ARTIFACT_INVALID`: direct integrity/schema contradiction is demonstrated.

Do not retrospectively label existing outputs validated based on the current source or synthetic tests. M2-F evidence supports `HISTORICAL_PROVENANCE_UNKNOWN` for strict-parser production validation of the affected cached outputs, pending any independent existing attestation. This is not a claim that their values are wrong. No automatic historical rebuild is part of migration.

## 13. Unresolved Design Decisions and Risks

- Who owns and approves the validator policy/version and source allowlist?
- Is dirty-source production execution prohibited, or can an immutable dirty snapshot be approved?
- What is the canonical JSON/signature serialization standard and schema migration policy?
- Where are immutable attestations and source bundles stored, with what access controls and retention?
- Who is authorized to attest Discovery membership and approve data lineage?
- Is HMAC verification via a protected service feasible, or will a signed public digest be used? Which method meets privacy and independent verification needs?
- What are signer roles, key custody, external public-key pinning, rotation, revocation, and incident response? No authority is currently assumed.
- What policy permits revalidation of unvalidated historical artifacts versus producing new versioned outputs? This requires authorization and may require data access not covered here.
- How are dependency environments captured reproducibly without treating package version strings as proof of binary identity? A lockfile plus environment/image digest may be needed.
- Filesystem-specific atomicity, fsync, and immutable storage semantics require platform testing under a separately authorized implementation task.
- Key digests can still reveal membership through correlation if unsalted; keyed digests create key-custody and verifier-availability requirements.
- A complete source allowlist must cover direct/indirect imports, generated code, configuration, schemas, and native libraries that affect behavior. Incomplete inventory yields an incomplete source identity, not a passing result.

## 14. Security and Trust-Boundary Analysis

- **SHA-256:** suitable for identifying exact bytes, provided an expected digest is independently held. A digest beside the artifact can be rewritten with it and is not authentication.
- **HMAC:** protects a digest from offline guessing only while the secret remains protected; verification access and rotation must be designed.
- **Digital signature:** verifies that a private key signed a payload. It does not prove the signer is authorized until a separately governed trust root and signer process are established.
- **Repository controls:** Git commit history aids source identity but does not bind ignored/untracked data outputs or authenticate human approval. Dirty state requires an exact source bundle digest.
- **Execution records:** self-reported `SUCCEEDED` or `approved` fields are not proof. Consumers independently verify hashes, schema, stage completeness, validation coverage, and trust references.
- **Privacy:** attestations exclude raw numeric tokens, row-level records, and establishment keys. Only aggregate validation counts and opaque references are persisted.
- **TOCTOU:** a mutable checkout can change after hashing or have modules already imported from different bytes. Immutable source snapshots and execution from the snapshot are preferred; otherwise before/after digest mismatch fails the run.

## 15. Implementation Dependencies and Sequencing

Recommended implementation sequence after separate approval:

1. Approve policy/schema and canonical serialization, including allowed token/missing semantics.
2. Define and review the complete execution source allowlist and dependency capture.
3. Implement source snapshot identity and synthetic-only unit tests.
4. Implement run/stage/artifact attestation writer with atomic failure-safe behavior.
5. Implement cache-key calculation and all cache states, initially in report-only synthetic fixtures.
6. Add synthetic tests for tampering, missing attestations, stale/corrupt inputs, interrupted writes, dirty snapshots, and patch lineage.
7. Integrate aggregation stages, then master/CORE6/P2-DV edges; preserve current outputs and require explicit versioned destinations.
8. Separately approve a Discovery-only membership receipt and trust/custody process.
9. Classify historical artifacts from existing evidence; do not create retroactive proof.
10. Complete independent review before any production revalidation, rebuild, or P2 execution authorization.

No item in this sequence is implemented by M2-G.

## 16. Future Implementation Acceptance Criteria

The future implementation should be accepted only if:

- Validator identity uniquely binds source bundle, policy/schema, fields, and runtime dependencies.
- Synthetic test execution records cannot be confused with production validation records.
- Every production stage has a terminal status and complete input/output checksum inventory.
- Strict validation cannot be skipped by an existence-only cache path.
- Cache hits require byte checksum and complete matching attestation validation.
- Missing/stale/corrupt provenance fails closed and preserves existing outputs.
- The lineage graph connects parser through L2/aggregates/master/CORE6/P2-DV with exact artifact identities.
- Discovery membership is verified by a restricted Discovery-only receipt without exporting other split assignments; trust limitations are explicit.
- Manual patches create new artifact versions and revalidation records.
- Failed/incomplete runs cannot publish and recovery is auditable.
- Cryptographic authority and key handling are approved and implemented before any claim of authenticated approval.
- Existing historical outputs retain honest provenance classifications.
- Independent tests demonstrate all state transitions using synthetic fixtures only.
- This design does not itself authorize a benchmark or pilot.

## 17. Read-Only Commands and Methods

From `D:\Unsupervised`, this design task used:

- `git rev-parse HEAD` and `git status --short`.
- `Test-Path` and `Get-Item` for M2-A through M2-F report existence and target-path conflict checks.
- `Select-String`, `rg -n`, and static `Get-Content` inspection of the authorized aggregation/parser source, synthetic test source, Stage 2 run report, and M2-A–M2-F reports.
- No source, tests, configs, data artifacts, or pipeline scripts were executed. No tests were run. No data-artifact contents or checksums were read or computed.

## 18. Final Worktree Integrity Confirmation

HEAD remained `ff3c0fa455ef82cc821d4e6da31024228e65464b`. The five pre-existing tracked modifications and the pre-existing untracked paths were preserved. The only new file is this design report. `git diff --check` passed; the report has no trailing whitespace. Nothing was staged or committed.

## 19. Explicit No-Implementation / No-Execution Confirmation

M2-G produced design documentation only. No source code, test, configuration, manifest, dataset, dependency, or existing report was changed. No test, aggregation, strict validation, preprocessing, matrix build, gamma calculation, estimator operation, worker, runner, benchmark, or pilot was executed. No raw ASUSE, master/intermediate/final dataset content, CORE6 matrix content, Validation/Holdout data or keys, combined split assignment artifact, or sample-position artifact was accessed. M2-G does not authorize any future production validation, rebuild, benchmark, or pilot; each requires separate explicit authorization.
