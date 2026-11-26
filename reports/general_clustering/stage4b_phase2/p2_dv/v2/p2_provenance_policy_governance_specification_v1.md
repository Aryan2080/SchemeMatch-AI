# M2-H — Provenance Policy and Governance Specification v1

> **Decision-only proposal.** This report recommends governance and technical defaults for review. It does not appoint people, establish an organization or trust root, approve a policy, or authorize implementation or execution. Every proposed role assignment remains pending until explicitly confirmed.

## 1. Executive Summary

M2-G proposed an append-only provenance chain, validator identity, run attestations, fail-closed cache states, artifact lineage, a Discovery-only membership receipt, patch-as-new-artifact handling, and atomic publication. M2-H converts those proposals into decision options and a decision register.

Recommended direction:

- Use separated technical ownership and independent review. Do not assume the repository owner is also the data-lineage approver or production execution authority.
- Identify source using a reviewed, explicit source bundle and canonical digest, not the whole repository or parser file alone. Production execution should use an immutable source snapshot. Default to clean, committed source.
- Record synthetic tests separately from production validation. Every production run and stage should have an immutable attestation linking exact input/output bytes, parser/policy identity, runtime, cache state, and parent artifacts.
- Reuse a cache only when its exact bytes and complete matching provenance validate. Treat existing outputs without that evidence as `UNVALIDATED_CACHE`; preserve them and do not consume or overwrite them automatically.
- Use SHA-256 for artifact integrity. For authenticated approval, Ed25519 is the preferred future option because verification does not distribute a signing secret; however, signer authority, private-key custody, public-key pinning, rotation, and revocation are all `PENDING_APPROVAL`.
- For a privacy-conscious Discovery membership receipt, prefer a keyed HMAC digest computed or verified in a controlled service, with an authenticated approval envelope only after a trust authority is appointed. This is not deployable until key custody and independent verifier access are approved.
- Classify historical artifacts honestly. Missing provenance is not proof of bad data; exact downstream alignment does not retroactively prove upstream validation.

The decision register contains **23 decisions: 12 proposed technical defaults and 11 pending human/organizational approvals**. The pending items block production attestations that claim trusted approval, safe membership authorization, historical revalidation, or execution by an appointed authority. They do not block synthetic-only implementation of canonical hashes, source-bundle identity, unsigned attestation schemas, or cache-state logic, provided those features make no authentication or production-validation claim.

## 2. Scope, Authorization, and Evidence Basis

### Scope

This is a governance specification based on existing reports and the completed M2-G design. No project data or artifact contents were inspected for M2-H. No tests, scripts, validators, aggregation, preprocessing, matrix building, gamma calculation, estimator, worker, or runner were executed.

### Evidence basis

| Evidence | Finding relevant to governance |
|---|---|
| M2-A, `p2_dataset_to_feature_pipeline_audit_v1.md` | Earlier aggregation conversions could coerce malformed numeric tokens into missing values before summation; final finite-value checks cannot prove raw-token validity. |
| M2-B, `p2_strict_numeric_token_validation_v1.md` | `strict_numeric_series()` and `NumericTokenValidationError` were added; report records 18 synthetic tests passing. It does not establish production execution. |
| M2-C, `p2_discovery_data_quality_audit_v1.md` | Published Discovery representation checks were strong at the artifact level, but some upstream population and numeric-row lineage remained unverified. |
| M2-D, `p2_discovery_lineage_alignment_verification_v1.md` | CORE6 and P2-DV Discovery keys and numeric feature order/values were independently aligned; authoritative Stage 1A row membership and M2-B lineage were not established. |
| M2-E, `p2_discovery_membership_provenance_investigation_v1.md` | No independent Discovery-only Stage 1A membership attestation was identified; source and report do not bind the exact CORE6 matrix to a historical execution. |
| M2-F, `p2_strict_numeric_validation_production_lineage_v1.md` | Production use of the strict parser was not verified. Existing cache paths can bypass parsing; the Stage 2 report records a later in-place L8/master patch without complete validation provenance. |
| M2-G, `p2_provenance_cache_integrity_architecture_design_v1.md` | Proposed the source identity, attestation, cache state machine, lineage graph, membership receipt, patch handling, failure controls, and migration phases addressed below. |

These are findings recorded by the cited investigations, not new data verification in M2-H. No current role, signer, key, trust root, immutable store, or approval process is asserted to exist.

## 3. Governance Principles

1. **Separate authorship from approval.** A person implementing a pipeline change should not be its sole reviewer and sole authority to approve production data use.
2. **Make authority explicit.** A repository commit, self-reported `approved` field, test pass, or file hash does not grant permission to read data, revalidate historical outputs, rebuild artifacts, or execute a pilot.
3. **Use least privilege.** Operators should receive only the data and artifact access needed for an explicitly approved run. A Discovery-only receipt process must not export non-Discovery assignment information.
4. **Preserve evidence.** Failures, cache conflicts, and old artifacts are recorded and retained; no automatic deletion, patching, or replacement.
5. **Distinguish facts from attestations.** A checksum supports byte identity. A source manifest supports a code identity claim. A production validation record supports only the validation it directly records. A signature supports authentication only relative to a governed trust root.
6. **Default to fail closed.** Missing or contradictory evidence blocks consumption and publication; it does not silently downgrade checks.
7. **Do not retrofit claims.** Current or synthetic results cannot be used to claim historical production validation.

## 4. Detailed Governance Decisions

### A. Governance Roles and Approval Authority

#### Decision

Select a governance model and appoint accountable people to the roles below. No person or organization is appointed by this report. All appointments are `PENDING_APPROVAL`.

| Proposed role | Responsibility | Separation requirement |
|---|---|---|
| Validation-policy owner | Maintains field-level parser semantics, missing-value rules, and policy version. | Must receive independent review for policy changes that alter accepted values or missingness. |
| Source-allowlist maintainer | Proposes and documents execution-relevant files/import dependencies. | Changes require review by someone other than the implementer. |
| Pipeline implementation owner | Implements approved policy and provenance behavior. | Cannot alone approve production lineage or a sensitive data operation. |
| Production execution operator | Runs only a separately authorized pipeline command and preserves its evidence. | Must not self-authorize access or publish an exception. |
| Provenance reviewer/verifier | Independently checks source bundle, manifests, hashes, validation coverage, and lineage. | Must not be the sole author of the reviewed run. |
| Approval authority | Approves policy, data access, production execution, revalidation, and artifact promotion within delegated scope. | Identity and authority must be established outside self-reported repository fields. |
| Cryptographic key custodian | Protects signing/HMAC secrets, records key IDs, and carries out approved rotation. | Distinct from routine pipeline operator; access is logged. |
| Incident/revocation authority | Can suspend a key/approval trust path and coordinate incident handling. | Must have an identified escalation path and backup. |

#### Governance-model options

| Model | Advantages | Disadvantages |
|---|---|---|
| Single project owner handles all roles | Simple and fast for a small prototype. | No independent review; one compromised or mistaken account can alter code, attestations, and approval claims. Poor fit for production claims. |
| Separated technical owner and approval reviewer | Practical for a college project; enables review of source, data lineage, and run evidence without creating a large committee. | Requires at least two available people and a written delegation; reviewer may still lack institutional authority for sensitive data. |
| Institutional/organizational authority | Clearer data governance, signer authority, retention, and incident escalation. | Requires an actual institution/process to identify; slower and cannot be invented by the implementation team. |
| Multi-party approval for sensitive operations | Reduces single-person risk for raw-data access, historical revalidation, key rotation, and publication. | Operational overhead; must specify quorum, unavailable approvers, and emergency process. |

#### Recommendation and status

For the current student project, adopt **separated technical owner + independent reviewer**, with a multi-party check for sensitive data access, historical revalidation, key changes, and production publication. If the project later becomes institutional production, transfer approval authority and retention policy to a formally designated organization.

This is a recommended model, not an appointment. Named role holders, delegation limits, institutional authority, and incident escalation are `PENDING_APPROVAL`. Until assigned, source hashing and synthetic cache tests can be developed, but production approval/authentication must remain unavailable.

#### Consequence and acceptance criteria

Without appointments, no run can claim an authorized production approval. Implementation acceptance must verify role separation, recorded reviewer identity, explicit authorization scope, conflict-of-interest handling, and a documented escalation contact; tests use synthetic identities only.

### B. Cryptographic Trust Model

#### Options

| Mechanism | Integrity | Authenticity / independent verification | Custody and operational tradeoffs | Suitability |
|---|---|---|---|---|
| Plain SHA-256 | Detects byte changes if compared with an independently held expected digest. | Does not authenticate the producer or approver. A digest stored beside an artifact can be replaced with it. | Very low complexity; no secret keys. Expected digest still needs protected custody. | Recommended for artifact content identity, not approval. |
| HMAC-SHA-256 | Provides integrity and keyed authenticity among holders of a shared secret; useful against offline guessing of a membership digest. | Every verifier with the secret can also forge a value; a recipient without the secret cannot independently recompute it. | Secret custody, access, rotation, revocation, and verifier availability are required. | Potentially useful for privacy-protected membership digest, preferably behind a verifier service. |
| Ed25519 detached signature | Signature binds a canonical payload to a private key; verification uses public key. | Independently verifiable only if public key/key ID comes from a separately trusted, pinned channel. Signature alone does not prove authority. | Private key protection and public-key distribution, rotation, revocation, incident response required. | Preferred future approval authentication for a small project if governance can be established; not currently deployable as trusted approval. |

#### Separate recommendations

**Artifact integrity:** Use SHA-256 over exact artifact bytes and record the digest, byte length, schema, and immutable artifact ID in a separately stored manifest. Recompute on every cache use. The expected manifest/digest must be independently protected from the bytes it describes. A hash is not a human approval.

**Approval authentication:** Prefer Ed25519 detached signatures over a deterministic canonical approval payload for future approvals. Require an externally pinned trust configuration that maps key IDs to approved roles, validity windows, and revocation status. Never accept a public key supplied only alongside the signature. Until a signer authority and key process are appointed, label records `unsigned`/`unauthenticated`; do not treat self-reported approval fields as proof.

**Discovery membership receipt:** For privacy, recommend HMAC-SHA-256 over the canonical ordered Discovery key sequence, with the HMAC secret held outside the repository and verification performed by a controlled service or separately protected verifier. An Ed25519 signer can authenticate the receipt payload/result only after the trust root is established. A plain SHA digest may be retained as an internal integrity fingerprint but should not be treated as private or authenticated. If no protected verifier is feasible, a restricted Discovery-only sidecar plus external approval may be simpler, but access controls and possible key disclosure must be explicitly accepted.

#### Pending authority decisions

No signer, key custodian, trust anchor, public-key distribution source, HMAC service, or revocation owner is established by existing evidence. All are `PENDING_APPROVAL`. HMAC cannot support independent verification without controlled secret access. Ed25519 cannot authenticate project approval without a trusted external key-pinning/authority process. No keys should be generated or embedded until those decisions are approved.

#### Consequence and acceptance criteria

Artifact checksums and unsigned attestations can be implemented and tested synthetically without claiming authorization. No “approved,” signed, authenticated, or independently trusted production receipt may be issued until key governance is approved. Synthetic tests must cover tampered payloads, unknown/revoked keys, expired approvals, digest mismatch, and explicit unauthenticated mode; they do not prove organizational authority.

### C. Source Allowlist and Validator Identity Governance

#### Decision and options

The allowlist must be neither the entire repository by default nor only `io_utils.py`. Whole-repository hashing creates irrelevant churn and may include secrets/data; parser-only hashing omits call sites, token preservation, configuration, schemas, imported helpers, and execution behavior.

Recommended ownership: the source-allowlist maintainer proposes a narrow, documented set; a second reviewer checks the import graph and behavior-affecting dependencies. Candidates include parser module, aggregation call sites, input readers, aggregation driver, validation policy, relevant schemas/configuration, and direct project imports. Generated code, native dependencies, and environment lock/image identity must be considered explicitly.

The process should:

1. Start from a reviewed allowlist and recursively inspect static imports from execution entry points.
2. Include configuration and schema files whose values alter validation or outputs.
3. Record generated-code identity or fail if generation is nondeterministic/untracked.
4. Record native/runtime package identity for libraries affecting parsing, grouping, and serialization.
5. Reject unsafe paths, undeclared symlinks, path traversal, duplicate/case-colliding normalized names, and missing files.
6. Produce a sorted canonical file manifest of path, size, and content SHA-256, then a source-bundle digest.
7. Require review when imports or call paths change; a change in any included file yields a new bundle identity automatically.

#### Version changes

Parser source changes always produce a new source digest. A semantic change to accepted/missing token behavior requires a new validation-policy version. A documentation-only or refactor change may retain policy version only if reviewers establish behavior equivalence; it still gets a distinct source digest and cannot reuse cache entries bound to the prior digest.

#### Approval and acceptance criteria

The maintainer/reviewer appointments are pending. The technical default is proposed and can be implemented with synthetic bundles. Acceptance requires tests for modified/untracked/ignored execution files, omitted imports, symlinks/path traversal, canonicalization, source changes between capture and run, and exact bundle reproduction.

### D. Dirty Worktree and Execution Identity Policy

#### Options

| Option | Advantages | Disadvantages |
|---|---|---|
| Clean committed worktree only | Simple, reviewable, Git commit provides a stable tree identity. | Does not include ignored external dependencies automatically; commit alone does not bind data outputs or runtime. |
| Dirty worktree with immutable source snapshot | Can represent exact modified/untracked bytes and isolate execution from later edits. | Requires snapshot creation, permissions, dependency/source completeness, and snapshot retention. |
| Dirty worktree with before/after digests | Lower implementation cost; detects many concurrent edits. | TOCTOU remains; already-imported code can differ from disk; restoration between checks may evade detection. |
| Explicitly approved exceptional execution | Supports urgent/debug cases with clear exception record. | High governance burden; can normalize unsafe exceptions if overused. |

#### Recommendation

Default production policy: **clean committed worktree only**, with a recorded source-bundle digest and environment identity. Development and synthetic tests may run from dirty worktrees but are labeled development/test and cannot generate production validation status. If a future exceptional production run is necessary, require explicit approval and execute from an immutable content-addressed snapshot that includes modified, added, deleted, untracked, and relevant ignored execution files. Before/after hashing alone is not an acceptable production identity mechanism.

The snapshot must be the actual import/execution root. Capture identity before module imports, launch a fresh process from that snapshot, make it read-only, and verify the same bundle digest at completion. Ignored files that affect execution must be either included explicitly or prohibited from the execution path. Concurrent modifications to the source checkout must not alter the snapshot. Record Git HEAD and dirty status separately from source-bundle digest.

#### Approval and acceptance criteria

Clean-only default is a technical recommendation. Approval for exceptions and the responsible approver are pending. Synthetic acceptance must prove dirty runs cannot be mistaken for production, the immutable snapshot is used, deleted/untracked/ignored dependencies are detected, TOCTOU changes fail, and pre-import identity is bound to executed bytes.

### E. Attestation Storage, Protection, and Retention

#### Options

| Storage | Advantages | Risks/limits |
|---|---|---|
| Repository-managed records | Reviewable diffs, version history, easy for schemas and non-sensitive metadata. | Mutable history absent protected hosting controls; public leakage risk; ignored outputs not automatically tracked; commits do not equal approval. |
| Separate local provenance directory | Low setup cost and keeps logs beside local artifacts. | Single-machine loss, weak access control/backup, easy alteration, not independently trusted. |
| Protected external storage | Access control, backup, separation from data artifacts, auditable access. | Requires an existing provider/owner, retention, access policy, and export/availability decisions; none is assumed. |
| Append-only/immutable storage | Stronger tamper evidence and retention controls. | More operations complexity and cost; not justified until authority and threat model are defined. |

#### Recommendation

Initial student-project phase: version schemas, policy documents, and non-sensitive source manifests through the repository's normal review process; store run/stage/artifact attestations alongside each immutable artifact version in a separate provenance path, not embedded in the artifact itself. Keep Discovery keys and any HMAC secrets out of the repository. Make backups and access limitations explicit. Clearly label local unsigned records as integrity metadata, not authenticated approval.

Future production phase: use access-controlled, backed-up external storage with append-only/object-lock behavior for attestations, signature trust configuration, source bundles, and approval records. Store large outputs in immutable versioned object paths and attestations by content digest. Retention duration and legal/institutional requirements need organizational approval.

#### Approval and acceptance criteria

Choosing an actual external provider, access-control owner, retention duration, backup recovery objective, and immutable-storage mode requires approval. Synthetic acceptance must test missing/partial records, append-only version behavior, hash recomputation, backups/recovery procedure, and that secrets/keys/row identifiers never appear in repository records.

### F. Cache-Integrity Policy

#### Governance meaning and behavior

| State | Governance decision | Who may authorize next action |
|---|---|---|
| `CACHE_MISS` | No output exists for the requested identity. Build only in a new staging/version path. | A separately authorized run operator may execute the approved pipeline. |
| `VALIDATED_CACHE_HIT` | Exact bytes, schema, source/policy/config/environment cache key, parent lineage, and successful required validation all match the trusted attestation. | No exception needed for normal reuse; provenance reviewer may audit. |
| `UNVALIDATED_CACHE` | Output exists without complete evidence bound to those bytes. Do not consume. Preserve it. | Data/approval authority must approve a new-version rebuild or a specifically scoped historical revalidation; operator cannot self-approve. |
| `STALE_CACHE` | Valid record exists but cache identity no longer matches current inputs/source/policy/schema/runtime. Do not consume. | New version/rebuild requires separately authorized execution; old artifact remains immutable. |
| `CORRUPT_CACHE` | Digest, parsing, schema, or lineage check fails. Do not consume, repair, delete, or overwrite. Preserve and report. | Incident/approval authority decides whether to investigate, retain, or create a new version. |
| `REBUILD_REQUIRED` | No acceptable artifact satisfies current requested identity. Stop safely by default. | Authorized approval plus a new unique output destination. |
| `VALIDATION_FAILED` | Current parser or artifact validation failed. Do not publish stage/run. Keep prior artifacts and diagnostic counts. | Correct source/policy only through reviewed change control; rerun requires separate authorization. |

No production cache exception is recommended. A “force use” flag would undermine the validation guarantee and must not silently downgrade the status. If a future emergency waiver is considered, it requires explicit human approval, narrow scope, expiry, reason, downstream prohibition or warning, and independent review; default remains fail-closed.

Stale/corrupt outputs are never overwritten in place. New outputs use immutable version paths. Promotion to a current pointer is a separate reviewed operation. Existing unvalidated outputs may not be silently adopted; historical revalidation can only establish the checks it actually performs and cannot prove that raw tokens were validated in an earlier run if those inputs are unavailable.

#### Acceptance criteria

Cache identity includes input/output hashes, parser/source identity, policy, config, schema, runtime and parent lineage. Every hit recomputes current artifact checksum and validates attestation. Synthetic tests cover all states and prove failed/stale/corrupt/unvalidated artifacts cannot enter downstream stages or publication.

### G. Historical Artifact Governance

| Classification | Evidence threshold | Meaning and treatment |
|---|---|---|
| `HISTORICAL_PROVENANCE_VERIFIED` | Complete evidence binds exact artifact bytes to source/config, inputs, production run, relevant validation execution, output validation, parent lineage, and any required authenticated approval. Independent verification succeeds. | Provenance is established for the recorded claims only. Does not imply scientific quality or correctness beyond tested invariants. |
| `HISTORICAL_PROVENANCE_PARTIAL` | At least one material link is independently verified or well-documented, but another required link is absent/ambiguous (e.g., downstream equality known but source run missing). | Preserve partial claim boundaries; no unsupported inherited validation status. |
| `HISTORICAL_PROVENANCE_UNKNOWN` | No adequate execution/lineage evidence; checksums or narrative reports are insufficient to identify producing run/validation. | Unknown is not invalid. Do not consume for a strict-validation-dependent production path without approved revalidation or new version. Preserve it. |
| `HISTORICAL_ARTIFACT_INVALID` | Direct evidence demonstrates corruption, schema violation, checksum mismatch against a trusted expected value, or a documented validation failure. | Invalid for the identified use; preserve evidence and block use. Do not infer invalidity from missing provenance alone. |

Separate tags may be used for “strict validation unverified,” “downstream alignment independently verified,” and “approval unauthenticated.” A verified edge does not promote the whole chain. Synthetic test passes are never evidence that historical production artifacts passed validation. M2-F currently supports `HISTORICAL_PROVENANCE_UNKNOWN` for production strict-parser lineage; M2-D supports a verified downstream alignment claim only. This is a report-based status, not a new inspection of artifacts.

Reclassification requires an independent reviewer and evidence record. A historic revalidation is a new execution, not retroactive proof of the original execution; it requires separate data-access approval and a new output/attestation or a clearly scoped validation record.

### H. Policy and Schema Versioning

#### Recommended lightweight model

- **Validation policy:** semantic version. Major = changes accepted tokens, missingness, field coverage, or failure semantics; minor = additive field/stage coverage without changing prior field outcomes; patch = documentation/diagnostic correction that does not change validation outcomes. Any source change still changes source-bundle digest.
- **Source-bundle manifest:** integer schema version plus canonical content digest. Schema change controls serialization compatibility; content digest changes whenever included bytes change.
- **Run/artifact attestations:** integer major schema version. Major increments for required-field or meaning changes; optional additive fields can use a backward-compatible minor schema revision if consumers reject unknown required semantics.
- **Cache identity:** explicit algorithm/version prefix, e.g. `cache_key_schema_version`; any change to included identity dimensions forces cache miss/stale state.
- **Membership receipt:** integer schema version and canonical key serialization version; changing key order, encoding, digest, or HMAC domain creates a new receipt version and cannot silently compare equal.
- **Canonical serialization:** choose one deterministic JSON profile, reject duplicate keys and non-finite numbers, define Unicode and path normalization, and add golden synthetic vectors. Do not change canonicalization in place; version it.

The alternatives are one global schema version (simple but causes unrelated migrations) or no explicit version (low ceremony but ambiguous). The recommended per-record schema version plus policy semantic version and source digest provides sufficient distinction without introducing a registry service.

#### Approval and acceptance criteria

This version model is a technical default, proposed for user approval. Acceptance requires golden serialization tests, old-schema rejection/compatibility tests, and evidence that any policy/source change yields a distinct cache identity.

### I. Incident Response and Exceptional Operations

#### Proposed procedure

1. **Suspected artifact tampering / invalid cache hit:** stop downstream use and publication; preserve the original artifact, manifests, logs, timestamps, and relevant hashes; mark the run/cache suspect; notify the provenance reviewer and approval authority. Do not rewrite or quarantine automatically.
2. **Invalid/revoked signature key or compromised HMAC secret:** stop accepting that key ID/secret version; preserve signed payloads and verification logs; notify the key custodian, incident authority, and affected approval owners; issue a replacement key only through approved rotation and independent pin update. Re-evaluate only affected records; never silently re-sign history.
3. **Incomplete/interrupted run:** treat as incomplete; retain staging and terminal status evidence; do not publish based on artifact presence. A new run has a new run ID; continuation requires explicit approval and a linked recovery record.
4. **Incorrectly published artifact:** freeze promotion/use, preserve published bytes and pointer history, notify approval authority and downstream consumers, publish a correction as a new immutable version after review. Do not delete prior bytes without a separately approved retention action.
5. **Manual patch without provenance:** mark old validation/cache claim invalid for use, preserve both original and changed bytes if available, notify technical owner and reviewer, require a new patch record and post-patch validation before any new use.
6. **Unauthorized production execution:** stop further processing where safely possible, preserve run records and access logs, mark outputs unauthorized/unpublishable, notify the designated approval and incident authorities. Do not attempt to conceal, overwrite, or retrospectively authorize the run.

No incident authority, notification list, or operational response is currently established by this specification. These appointments are `PENDING_APPROVAL`. Any emergency action must preserve evidence and must not exceed existing data-access permissions.

#### Acceptance criteria

An implementation must have a documented contact/escalation map, key revocation mechanism, immutable incident record, publication freeze, restoration/recovery test using synthetic records, and explicit approval gates for reissue or promotion. No incident process is executed by M2-H.

## 5. Decision Register

`PROPOSED` means a recommendation is ready for an explicit project decision; it is not approved. `PENDING_APPROVAL` marks an appointment, trust, storage, data-access, or authority choice that existing evidence cannot establish.

| Decision ID | Topic | Decision | Recommended option | Recommendation rationale | Decision owner role | Approval required | Current status | Blocks implementation | Consequence if unresolved |
|---|---|---|---|---|---|---|---|---|---|
| GOV-001 | Governance model | Adopt a separated technical owner/reviewer model and define sensitive-operation approvals? | Technical owner plus independent reviewer; multi-party review for sensitive actions. | Practical at college-project scale while reducing single-person failure. | Project sponsor / governance lead (not appointed) | Yes | `PENDING_APPROVAL` | No for synthetic utilities; yes for production authority claims | No independent approval can be claimed. |
| GOV-002 | Validation policy owner | Who owns field rules and policy releases? | Appoint a named policy owner with independent review. | M2-B semantics affect missingness and derived sums. | Governance lead | Yes | `PENDING_APPROVAL` | Yes for production policy release | Policy changes lack accountable ownership. |
| GOV-003 | Source allowlist | Who maintains and reviews execution source dependencies? | Named maintainer plus second-person import/allowlist review. | Parser-only hashing is incomplete; whole-repo hashing is noisy. | Technical lead / reviewer | Yes | `PENDING_APPROVAL` | Yes for production source identity | Bundle completeness is not accountable. |
| GOV-004 | Production authority | Who may authorize data access, historical revalidation, publication, and production execution? | Explicit delegated authority; operator cannot self-approve. | Repo ownership is not proof of data/production authority. | Project sponsor / institution if applicable | Yes | `PENDING_APPROVAL` | Yes for these operations | No legitimate production authorization path. |
| GOV-005 | Cryptographic trust | Who is signer authority, key custodian, public-key pin owner, and revocation authority? | Establish separated Ed25519 signing and key-custody roles before signatures. | Signature verification requires a trusted key source and lifecycle. | Approval authority / security custodian (not appointed) | Yes | `PENDING_APPROVAL` | Yes for authenticated approval | Records remain unauthenticated. |
| GOV-006 | Validator semantics | Freeze explicit field/missing/token rules and policy versioning? | Versioned field-level policy; reject malformed, whitespace-only, boolean, NaN/infinity values; preserve approved null/empty semantics. | Prevents partial sums and silent coercion. | Validation-policy owner | Yes for production use | `PROPOSED` | Yes for production validation; no for generic schema tooling | Production validation outcome is ambiguous. |
| GOV-007 | Source identity | Define canonical manifest and digest over reviewed source bundle plus config/policy/runtime? | SHA-256 canonical file manifest, Git identity, dirty-state record, environment digest. | Binds exact relevant bytes without hashing unrelated repository content. | Source-allowlist maintainer | Review required | `PROPOSED` | No for synthetic hashing; yes for production claims | Source identity may omit behavior-affecting code. |
| GOV-008 | Allowlist completeness | Require reviewed transitive imports, schemas, generated code, and native/runtime dependencies? | Static import inventory plus explicit reviewed allowlist; unresolved dependency means identity incomplete. | Avoids parser-only and repository-wide extremes. | Source-allowlist maintainer + reviewer | Review required | `PROPOSED` | Yes for production bundle identity | Hidden dependencies can alter execution. |
| GOV-009 | Runtime identity | What environment evidence is sufficient? | Lockfile plus runtime/platform and relevant dependency versions; image/binary digest when available. | Versions alone may not identify binary builds, but offer a practical baseline. | Runtime owner (not appointed) | Yes for production baseline | `PROPOSED` | No for synthetic schema; yes for production validation | Results may not be reproducible across environments. |
| GOV-010 | Dirty worktree | Are dirty production runs allowed? | Clean committed worktree by default; exceptional approved run only from immutable snapshot. | Avoids mutable-source and TOCTOU ambiguity. | Production approval authority | Yes for exception | `PROPOSED` | No for synthetic dev; yes for production | Dirty/untracked code can be mistaken for reviewed source. |
| GOV-011 | Immutable snapshot | Must execution use the exact content-addressed bundle captured before imports? | Yes; fresh process from read-only snapshot; before/after digest as defense-in-depth. | Disk hashing alone cannot identify already-loaded code. | Technical owner | Review required | `PROPOSED` | Yes for production source identity | TOCTOU and import-state risks remain. |
| GOV-012 | Attestation storage | Which protected store, access controls, backup, retention, and immutability level will be used? | Repository for non-sensitive schemas; protected external append-only store for production records and receipts. | Separates data/approval evidence from mutable working copies. | Data/provenance steward (not appointed) | Yes | `PENDING_APPROVAL` | No for synthetic local records; yes for trusted production record | Single-machine/repo records can be lost or altered. |
| GOV-013 | Run/record schema | Adopt canonical versioned stage/run/artifact attestations? | Canonical JSON, duplicate-key rejection, terminal status, stable artifact/run IDs, atomic manifest-last publication. | Supports machine verification and incomplete-run detection. | Technical owner + reviewer | Review required | `PROPOSED` | No for synthetic schema; yes for production adoption | Records remain ad hoc and self-inconsistent. |
| GOV-014 | Cache policy | Require exact artifact checksum and matching provenance before reuse? | Fail closed; only `VALIDATED_CACHE_HIT` may be consumed. | Existence/nonzero size cannot show parser ran. | Validation-policy owner + pipeline owner | Yes for production change | `PROPOSED` | No for synthetic state machine; yes for pipeline enforcement | Unvalidated cached output may bypass strict parsing. |
| GOV-015 | Historical rebuild/revalidation | Who may approve a new-version rebuild or scoped revalidation of old outputs? | Approval authority plus independent reviewer; never auto-rebuild or overwrite. | Requires data access and cannot manufacture old-run evidence. | Production approval authority | Yes | `PENDING_APPROVAL` | Yes for historical data operations | Existing unknown artifacts remain unusable for strict-validation-dependent production. |
| GOV-016 | Patch handling | Must repairs create a new immutable artifact version and validation record? | Yes; in-place changes invalidate previous validation/cache evidence. | Resolves undocumented L8/master patch lineage risk. | Pipeline owner + reviewer | Review required | `PROPOSED` | No for schema work; yes for patch tooling | Patched bytes may inherit unsupported status. |
| GOV-017 | Membership generation | Who may produce a Discovery-only receipt and approve its source-read boundary? | Restricted generator emits D-only receipt; separate approval of source access and output handling. | Current safe D-only attestation was not found. | Data/provenance authority (not appointed) | Yes | `PENDING_APPROVAL` | Yes for authoritative membership receipt | CORE6 membership remains unverified against Stage 1A. |
| GOV-018 | Membership digest/authentication | Use HMAC verifier, signed public digest, or restricted key sidecar? | HMAC-SHA-256 in controlled verifier plus Ed25519 approval envelope when governance exists. | Limits offline key-digest guessing and allows later authenticated approval. | Key custodian + privacy reviewer (not appointed) | Yes | `PENDING_APPROVAL` | Yes for privacy-protected authenticated receipt | Digest privacy and trust cannot be claimed. |
| GOV-019 | Historical classification | Adopt the four M2-G evidence thresholds? | Yes; partial/unknown are not invalid; classify edge-level evidence separately. | Avoids retroactive validation claims and false invalidity. | Provenance reviewer | Review required | `PROPOSED` | No for synthetic tooling; yes for official inventory | Historical claims may overstate or understate evidence. |
| GOV-020 | Incident/revocation | Who handles signer revocation, HMAC compromise, tampering, and unauthorized runs? | Named incident/revocation authority with backup and preservation steps. | Trust fails without an owner who can suspend compromised credentials. | Governance/security lead (not appointed) | Yes | `PENDING_APPROVAL` | Yes for signed approvals | Compromise may go undetected or uncontained. |
| GOV-021 | Versioning | Adopt semantic validator-policy versions and integer manifest schema versions? | Yes; every source change changes digest; semantic changes increment policy major/minor as defined. | Keeps compatibility simple while preventing cache identity reuse. | Policy owner + technical owner | Review required | `PROPOSED` | No for prototype; yes for production format | Consumers cannot determine compatibility. |
| GOV-022 | Independent verification | Which checks must a reviewer reproduce before accepting attestations? | Verify bytes, canonical form, source bundle, cache identity, validation coverage, parent chain, signature trust if claimed. | Independent verification is distinct from producer self-report. | Provenance reviewer | Review required | `PROPOSED` | No for synthetic tests; yes for trusted release | A valid-looking record may conceal omissions. |
| GOV-023 | Publication/recovery/authorization | Require separate explicit authorization, staging-only failure handling, manifest-last publication, and no automatic cleanup? | Yes; every data access, revalidation, rebuild, publication, benchmark, and pilot gets separately scoped authorization. | Preserves user/project control and avoids implicit authorization from this policy. | Project approval authority (not appointed) | Yes for each operation | `PENDING_APPROVAL` | Yes for any real operation | Design could be misconstrued as permission to execute. |

## 6. Implementation-Readiness Matrix

“Synthetic-only” means fabricated inputs and local temporary directories. It does not permit production data or pipeline execution.

| Workstream | Required decisions | Prerequisites | Later technical task | Synthetic-only acceptance tests | Independent review | Separate authorization |
|---|---|---|---|---|---|---|
| Validator identity and source allowlist | GOV-002, 003, 006–008 | Appointed owner/reviewer; approved field policy | Version parser/policy identity and canonical source manifest | Import closure, dirty/untracked files, digest changes, invalid tokens, no raw values in diagnostics | Required | Needed before production validation; not for synthetic helper tests |
| Immutable source snapshot | GOV-009–011 | Runtime criteria and source allowlist | Capture read-only bundle and execute from it before imports | TOCTOU change, ignored/untracked dependencies, loaded-module mismatch, clean/dirty policy | Required | Production run requires separate approval |
| Validation policy | GOV-002, 006 | Field dictionary and owner | Versioned field policy and parser coverage attestation | Null/empty/space/malformed/boolean/non-finite and field-specific behavior | Policy reviewer | Production data parsing needs separate approval |
| Run/stage/artifact attestation | GOV-012, 013, 021, 022 | Schema and storage choice | Atomic run record and artifact inventory writer/verifier | Success/fail/incomplete, partial outputs, tampering, canonical JSON, recovery | Required | Synthetic implementation may be separately authorized |
| Cache state machine | GOV-014, 015 | Attestation and cache identity | Replace existence-only path with explicit states | All seven states, mismatch/missing attestation, prior output preserved | Required | Pipeline modification/rebuild separately authorized |
| Aggregation lineage | GOV-006–016, 022 | Validator policy and run recorder | Bind L2/interim, aggregate, and master nodes to parents | Fabricated source chain and cache hit/rebuild/failure | Required | Production data access/revalidation separately authorized |
| Master-to-CORE6 lineage | GOV-007–013, 017, 022 | Stage 1A/1B source identity and membership source | Record master, split/filter, builder, scaler, matrix links | Synthetic key sequence, input/output hashes, eligibility predicate | Independent lineage review | Any existing project artifact access separately authorized |
| Discovery-only membership receipt | GOV-004, 005, 017, 018 | Approved source boundary, authority, digest privacy, key custody | Restricted generator/verifier and receipt | Synthetic Discovery-only keys; no other split fields/logs; order/count/digest mismatch | Data/privacy reviewer | Explicit source-access and receipt-generation approval |
| Cryptographic approval authentication | GOV-001, 004, 005, 012, 018, 020 | Appointed authority, external key pinning, custody and revocation | Detached approval payload/signature verifier | Unknown/revoked/expired key, tampering, canonical payload, wrong scope | Independent security/governance review | Explicit approval before production trust claims |
| Historical artifact classification | GOV-015, 019, 022 | Criteria and evidence inventory | Report-only classification tool and records | Synthetic complete/partial/unknown/invalid evidence sets | Independent reviewer | Historical revalidation requires separate data authorization |
| Independent verification | GOV-001, 004, 005, 022 | Reviewer appointment and trust configuration | Verifier for manifests, signatures, lineage and cache state | Altered digest, absent parent, invalid signature, false self-approval | Required by a different reviewer | Needed before production release |
| Publication and recovery controls | GOV-004, 012–016, 020, 022–023 | Authorized operator, storage, approval and incident procedure | Staging, manifest-last publication, immutable versioning | Interrupted writes, collision, failed validation, recovery, no overwrite | Required | Separate approval for any actual output publication |

## 7. Recommended Approval Sequence

### 7.1 Technical defaults that can be adopted without choosing a signer

The project can approve and implement, in a separately authorized synthetic-only task:

1. Canonical file manifests and SHA-256 artifact digests.
2. A reviewed explicit source allowlist and source-bundle digest.
3. Clean committed worktree as the production default, with development/test records clearly separated.
4. Versioned validation policy and attestation schemas.
5. Unsigned run/stage/artifact attestations labeled unauthenticated.
6. Cache states and fail-closed behavior, exercised only with fabricated artifacts.
7. Immutable versioned outputs, staging, manifest-last completion markers, and patch-as-new-artifact rules.
8. Historical classification tooling that does not access or alter project artifacts.

These do not create a trusted approval claim and do not authorize a production parser run.

### 7.2 Decisions requiring the user's explicit choice

1. Accept role separation and appoint actual project role holders.
2. Select the policy owner, source allowlist maintainer, independent reviewer, and production operator.
3. Select initial attestation storage and retention/backup expectations.
4. Decide whether any dirty snapshot exception is allowed.
5. Decide whether unvalidated historical outputs may be revalidated and what output/version rules apply.
6. Approve the separate scope for any future source access, revalidation, rebuild, or publication.

### 7.3 Decisions requiring organizational authority

1. Identify any institution or organization with authority over data use, production execution, and retention; none is assumed here.
2. Approve signer authority, key custodian, external public-key pinning, key rotation/revocation, and incident response.
3. Approve any protected external storage provider and access-control policy.
4. Approve privacy treatment for keyed membership digests and any verifier service.

### 7.4 Decisions dependent on a trusted signer/key custodian

Authenticated approval, signed membership receipts, trusted key revocation, and claims that a receipt is externally approved cannot be implemented as trusted production controls before authority, key custody, and distribution are established. SHA-based integrity, source identity, unsigned synthetic records, and synthetic cache tests can progress independently, with explicit `unauthenticated` status.

## 8. Unresolved Risks and Dependencies

- No person or institution is appointed to any approval, custody, or incident role.
- No trusted public-key distribution or HMAC verifier exists in the inspected evidence.
- Local/repository hashes can be changed by an actor able to change both artifact and expected digest; external protection remains a governance decision.
- Existing production validation and cache lineage remain historically unknown; policy cannot retroactively improve that evidence.
- The permitted privacy level and access controls for Discovery key digests need review before receipt creation.
- Source allowlist completeness and dependency binary identity need independent technical review.
- Retention periods, backup, external storage, legal obligations, and incident notification paths are not established.
- Strict cache enforcement may stop on legacy artifacts; any historical revalidation or new-version rebuild needs explicit data and operational authorization.
- A governance report does not change present runner, cache, publication, or P2 authorization behavior.

## 9. No-Implementation / No-Execution Confirmation

M2-H created governance documentation only. No source code, tests, configuration, manifest, dependency, or data file was changed. No project data or artifact contents were accessed. No test, script, validation, aggregation, preprocessing, matrix build, gamma calculation, estimator operation, worker, runner, benchmark, or pilot was executed. Nothing was staged or committed. This specification is not implementation approval, production-validation approval, benchmark authorization, or P2-PILOT authorization.

## 10. Worktree Integrity Confirmation

- HEAD at start and final check: `ff3c0fa455ef82cc821d4e6da31024228e65464b`.
- The report target did not exist before M2-H.
- Pre-existing tracked modifications remain the same five paths recorded at start: `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`.
- Pre-existing untracked paths were preserved. The initial inventory was:
  - `.agents/`, `backend/`, `configs/general_clustering/stage4b_phase2/p2_pilot_v1.json`
  - `reports/environment/git_checkpoint_review_v1.md`, `reports/final_ieee_report/`
  - `reports/general_clustering/stage4b_phase2/p2_bench/`: `kprototypes_independent_audit_v1.md`, `kprototypes_synthetic_implementation_v1.md`, `kprototypes_targeted_remediation_v1.md`, `p2_bench_independent_audit_v1.md`, `p2_bench_provenance_receipt_v1.json`, `p2_consolidated_execution_readiness_review_v1.md`, `p2_dataset_to_feature_pipeline_audit_v1.md`, `p2_execution_readiness_audit_v1.md`, `p2_manifest_audit_targeted_remediation_v1.md`, `p2_parent_periodic_telemetry_remediation_v1.md`, `p2_pilot_pre_execution_readiness_audit_v1.md`, `p2_pilot_runner_design_v1.md`, `p2_pilot_sampling_methodology_decision_v1.md`, `p2_provenance_remediation_v1.md`, `p2_runner_system_memory_publication_integration_v1.md`, `p2_six_run_manifest_consistency_v1.md`, `p2_strict_numeric_token_validation_v1.md`, `p2_system_memory_parent_integration_v1.md`, `p2_system_memory_supervisor_in_run_diagnostics_v1.md`, `p2_system_memory_supervisor_in_run_verification_v1.md`, `p2_system_memory_supervisor_integration_design_v1.md`, `resource_monitor.json`, and the existing benchmark config/result/manifest/report files.
  - `reports/general_clustering/stage4b_phase2/p2_dv/`: `discovery_categorical_distributions_v1.csv`, `discovery_category_mapping_v1.json`, `p2_dv_final_audit_v1.md`, `p2_dv_parser_remediation_v1.md`, `p2_dv_representation_construction_blocker_v1.md`, `p2_dv_representation_manifest_v1.json`, `p2_dv_validation_report_v1.md`, `validation_categorical_distributions_v1.csv`, `p2_dv_access_boundary_amendment_v1.md`, `p2_dv_extract_acceptance_checklist_v1.md`, `p2_dv_safe_source_inventory_v1.md`, `p2_dv_split_only_extract_handover_spec_v1.md`, and `v2/`.
  - `reports/general_clustering/stage4b_phase2/p2_independent_provenance_publication_audit_v2.md` and the existing Stage 4B phase reports/configuration files.
  - `scripts/experiments/general_clustering/run_stage4b_p2_bench.py`, `scripts/experiments/general_clustering/stage4b_p2_bench_worker.py`, `src/schememmatch/p2_bench.py`, `src/schememmatch/p2_manifest_audit.py`.
  - `tests/general_clustering/test_kprototypes_synthetic_component.py`, `test_p2_bench_runner.py`, `test_p2_provenance.py`, `test_p2_six_run_manifest_audit.py`, `test_system_memory_telemetry.py`, and `tests/test_strict_numeric_tokens.py`.
- The only new path is this report.
- No changes were staged or committed.
- Documentation whitespace and Markdown heading checks were run; `git diff --check` passed.
