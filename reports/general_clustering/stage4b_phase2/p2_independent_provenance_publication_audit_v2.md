# P2 Independent Provenance and Publication Gate Audit v2

## 1. Executive verdict

**CONDITIONAL PASS** for the implemented validation mechanics; **NOT READY** to rely on them as an authenticated provenance control until the external receipt-hash approval channel is defined and enforced operationally.

The parent and worker require the receipt SHA-256, validate the same receipt and ordered sample digest, and bind those values and a source identity into the worker result and parent manifest. A party who can alter the receipt and sample artifact but cannot alter the independently supplied expected digest cannot make the changed receipt pass SHA-256 validation, absent a SHA-256 second-preimage break.

However, the repository does not implement the trusted channel that supplies that expected digest. The CLI accepts a caller-provided hash. Receipt fields `approval_status="approved"` and a nonempty `approval_reference` are schema assertions, not proof of approval. Also, source identity is a content fingerprint of an explicit project-file set, not a signed snapshot of the exact code objects already loaded into a process. These limitations preclude an unconditional provenance-readiness finding. P2-PILOT remains unauthorized.

This audit used static source/test inspection only. No synthetic tests were run for this audit.

## 2. Repository and files inspected

Repository state at audit start: branch `master`, HEAD `ff3c0fa455ef82cc821d4e6da31024228e65464b`. No staged paths were present. Existing modified files were `src/schemematch/process_telemetry.py` and `tests/general_clustering/test_p2_bench_process_telemetry.py`. The worktree also contained numerous pre-existing untracked files, including the P2 runner, worker, configuration, tests, prior reports, and other unrelated work. None were changed by this audit.

Inspected implementation and test files:

- `src/schemematch/p2_bench.py`: constants and imports (lines 7–95); receipt and vector functions (`sample_positions_sha256`, `_canonical_json_bytes`, `sample_anchor_path`, `build_sample_anchor_receipt`, `publish_sample_anchor_receipt`, `validate_sample_anchor_receipt`, `load_sample_anchor_receipt`, `publish_anchored_sample_positions`, `load_or_create_pilot_sample_positions`; lines 430–751); runner state and supervision (`process_run_state`, `invoke_supervised_worker`; lines 1065–1207); source identity (`validate_runtime_environment`, `build_execution_source_identity`, `validate_source_identity`, `verify_execution_source_identity`; lines 1260–1436); worker-result validator (1501–1565); parent orchestration/publication (`execute_selected_run`; 1699–1860); Discovery input contract (1863–1904); worker (`execute_worker`; 1907–1997); CLI (`main`; 2000–2025).
- `scripts/experiments/general_clustering/run_stage4b_p2_bench.py`: CLI import/entry point.
- `scripts/experiments/general_clustering/stage4b_p2_bench_worker.py`: required arguments and worker invocation.
- `src/schememmatch/mixed_representation.py`: embedded P2-REP schema/validation implementation.
- `src/schememmatch/process_telemetry.py`: included supervisor implementation and imports.
- `tests/general_clustering/test_p2_provenance.py`.
- Relevant provenance and publication cases in `tests/general_clustering/test_p2_bench_runner.py`.
- `reports/general_clustering/stage4b_phase2/p2_bench/p2_provenance_remediation_v1.md`.

The directly imported project modules from `p2_bench.py` are `mixed_representation` and `process_telemetry`; both appear in `SOURCE_IDENTITY_FILES` along with package `__init__.py`, `p2_bench.py`, parent entrypoint, worker entrypoint, and dynamically selected configuration. `mixed_representation.py` defines its schema in code and does not load a separate schema file. No further direct project-module import from these execution entry points was found. External package implementation files are not hashed; package versions are captured instead.

## 3. S-1 — Independent receipt enforcement

### Verified enforcement path

`execute_selected_run()` rejects a missing or malformed `sample_anchor_receipt_sha256` argument (lines 1708–1717). It validates the receipt and shared sample vector before creating/launching the worker (1722–1730). The worker command carries the expected hash as the required `--sample-anchor-receipt-sha256` argument (1740–1746); the parent CLI also requires that argument for `--execute` (2000–2023). The worker parser marks it required and forwards it to `execute_worker()` (`stage4b_p2_bench_worker.py`, lines 18–34).

`execute_worker()` validates source identity and receipt before `_load_discovery_inputs()` (1919–1939), loads positions only via `load_or_create_pilot_sample_positions()` with the expected receipt hash (1940–1943), and rechecks receipt/vector consistency after fitting, before creating worker artifacts/result (1954–1997). The parent rechecks receipt and vector after successful supervised execution and before worker-result/artifact validation (1793–1815).

`load_sample_anchor_receipt()` rejects absent/malformed expected hashes, reads exact receipt bytes, checks SHA-256 before JSON parsing, then validates exact schema and approved configuration metadata (584–608). There is no default hash, environment-variable override, or optional validation flag in the production call chain. The `path` override is an optional helper argument but production call sites do not pass it; `sample_anchor_path()` resolves the configured output-root parent. `create_if_missing` remains in the historical loader signature but cannot regenerate: a missing sample artifact fails closed regardless of the argument (685–751).

The receipt binds the experiment and frozen sampling fields; sample metadata also binds input manifest ID and input SHA. The ordered vector is checked for one-dimensional int64 in digesting, exact length, unique and in-range values, metadata equality, embedded digest equality, and digest equality to the receipt. Reordering changes the digest. The parent manifest includes the receipt ID/hash and ordered-vector digest (1822–1845). The same shared artifact path plus supplied receipt digest is used by all run configurations.

### Threat-model answer and limitation

If the trusted expected receipt SHA is genuinely fixed outside the attacker’s control, editing both the receipt and sample artifact cannot make a different ordered digest pass the parent/worker verification. The SHA is checked against the receipt’s exact bytes and the vector digest is checked against the receipt’s declared ordered digest.

The trust premise is not implemented in this repository. `main()` accepts a hash from the command line; `execute_selected_run()` accepts it as a normal function argument. No approval service, signature, protected hash file, identity check, or policy lookup verifies that the supplied hash came from an authorized approver. `build_sample_anchor_receipt()` places an approval status and caller-provided nonempty reference in JSON, but these fields are not authentication. `publish_sample_anchor_receipt()` explicitly disclaims authentication/immutability and returns the hash for external recording (490–525). Thus a caller who can choose both a newly generated receipt and the CLI hash can self-select a different anchor. This is not a bypass of the fixed-hash check; it is the unresolved provenance trust boundary.

`publish_sample_anchor_receipt()` and `publish_anchored_sample_positions()` use atomic no-replace hard links and reject conflicting existing content. This protects against accidental overwrite on supported filesystems; unsupported link operations fail closed. It does not prevent an actor with filesystem permissions from replacing/deleting the artifact outside the helper. There is no receipt expiry policy. Staleness is therefore determined only by whether the externally supplied trusted hash still identifies an approved receipt; the code itself does not age out a receipt.

### S-1 result

**PASS, conditional on an independently controlled expected digest; HIGH operational limitation.** The validation implementation is fail-closed. The trusted source and authorized distribution of the digest must be established before any execution. No actual receipt/sample was opened or generated in this audit.

## 4. P-1 — Source identity completeness

### What is bound

`SOURCE_IDENTITY_FILES` (p2_bench.py lines 69–77) covers the parent and worker entry scripts and directly imported in-project modules, plus package initializer. The selected config path is resolved, required to be within repo root, added to the file list, read and SHA-256 hashed (1280–1313). The identity records Git HEAD and a scoped `git status --porcelain --untracked-files=all -- <declared paths>` value, not whole-repository state (1315–1325). It hashes exact configuration file bytes and canonical normalized configuration document separately; runtime Python and validated package versions are included (1328–1362). Bundle hash excludes its own `source_bundle_sha256` field (1365–1415), so there is no direct self-reference.

The production selected config is included dynamically; the six-run data and settings are loaded from it and validated before worker launch. `mixed_representation.py` embeds the P2-REP schema constants/functions rather than loading the JSON schema at runtime. `p2_bench.py` directly imports only `mixed_representation` and `process_telemetry` as project modules. The wrapper scripts import `p2_bench` and are themselves fingerprinted. Other Python dependencies are identified by version, not package-file hashes.

The parent writes the identity before launch, includes it in worker arguments via a staged `source_identity.json`, and records it in run configuration/manifest. The worker recomputes before reading Discovery input and again after fit. The parent recomputes after worker exit and compares before accepting worker result or artifacts. Worker result source identity/environment are compared exactly to parent-captured identity by `validate_worker_result_contract()` (1501–1543). Persistent changes to listed source/config files during the run are therefore detected before result acceptance/publication.

### Limits and risks

1. **Not a complete immutable execution snapshot (MEDIUM).** The worker imports the worker entry script and `schemematch.p2_bench` before `execute_worker()` performs its first identity verification. Checks hash current disk files, not the bytecode/code objects already imported. Parent and worker pre/post checks detect ordinary persistent edits, but cannot prove against a transient source swap-and-restore or establish atomic snapshot semantics. No such attack was tested or executed.
2. **Declared set only (MEDIUM).** Direct project import closure is covered from the inspected entry points, but source identity is not a recursive dependency scanner. Future dynamically imported project modules, runtime-loaded plugins, schema/config assets, or helper files must be added deliberately. The audit did not find a current omitted direct project import in the P2 execution path. The broader dynamic dependency closure is not proven complete.
3. **Git cleanliness is scoped, not global.** Git status uses explicit pathspecs. An unrelated dirty path does not set the execution worktree dirty flag; this is by design and the content identity is scoped. Ignored files may not appear in Git status, but an explicitly listed file is still read and hashed. No unlisted ignored runtime dependency is covered.
4. **Path/symlink race (LOW/MEDIUM).** Candidate paths are resolved and checked to remain beneath repository root before `candidate.read_bytes()`. This rejects a static escaping symlink. Resolve/read are separate operations and no descriptor-based anti-race mechanism is used; a concurrent symlink replacement could create a TOCTOU window. The configuration path has the same class of filesystem race.
5. **Canonical configuration has two representations.** Raw file bytes are hashed, and a normalized config object is hashed separately. This does not hide byte-level edits because the raw hash changes. JSON duplicate keys are parsed using Python’s default last-key-wins semantics; the raw hash preserves the exact bytes, but semantic ambiguity in duplicate-key config documents is not separately rejected here. The checked-in config was not opened for row data; it is code/config only. This is a hardening opportunity.
6. **No cryptographic authenticity.** Source bundle SHA is unkeyed. Parent/worker consistency detects accidental mismatch but does not authenticate code against an actor controlling the runner, worker, staging area, and process. A separately reviewed checkpoint and execution control remain necessary.

### P-1 result

**CONDITIONAL PASS for current declared project-source coverage; MEDIUM residual snapshot/completeness limitations.** Direct imports and selected config are represented, and persistent source changes are checked at multiple boundaries. A strict claim that the exact code bytes executing are immutable or that every possible dynamic dependency is included is unsupported.

## 5. Publication and manifest audit

`execute_selected_run()` rejects existing run output before staging (1735–1739), writes source identity and run configuration into a unique staging directory, invokes the supervisor, serializes supervision, and returns `published=False` on any non-successful process state (1757–1787). On the successful path it rechecks source identity and sample receipt/vector, validates the worker result and artifacts, then constructs the parent manifest (1788–1847). It checks destination absence again and renames staging to final (1848–1850). Exceptions return `published=False` and preserve staging for diagnosis (1851–1860). The manifest artifact inventory is created before adding the manifest itself, excluding `run_manifest.json` to avoid self-reference.

Artifact presence is not sufficient: the process state must be `worker_succeeded_fit_result_required`; worker result fields must match the immutable run, receipt digest, sample digest, source identity, environment, configuration, and input/mapping checksums; `validate_worker_artifacts()` validates required output content and hashes before manifest publication. Staged artifacts accompanying worker failure remain in staging and are not renamed to the final run directory.

The run manifest binds experiment/run ID, config hash, input/mapping checksums, model checksum, receipt ID/hash, ordered sample digest and sample-artifact hash, source identity/bundle digest, process telemetry, convergence/fit status, and staged artifact inventory. Each invocation uses the shared sample artifact and requires a caller-supplied receipt digest. However, the implementation does not consult a persistent six-run ledger to compare a new run against already published run manifests. Identical digest across all six runs is enforced only when each invocation receives the same trusted receipt hash and uses the same immutable receipt/sample artifacts. The synthetic test loops over the six configured run definitions using one receipt but does not exercise six separate parent publications or a cross-manifest consistency audit.

Destination collision handling checks absence before staging and immediately before `Path.rename()`. On the project’s Windows target, rename to an existing destination fails rather than replacing it; there is no directory-level atomic no-replace abstraction independent of OS semantics. A concurrent publisher/race should be covered in a real filesystem contract test before relying on multi-process publication. Normal runner configuration is serial.

**Publication result: PASS for normal serial control flow; MEDIUM gaps for cross-run ledger enforcement and race-specific publication proof.**

## 6. Test-quality assessment

The synthetic test file directly checks receipt tampering with embedded digest unchanged and recomputed, reordered vectors, missing receipt/sample, wrong metadata, invalid vectors, no-replace conflicts, concurrent receipt writers, shared digest across six run definitions, source/config mutations, identity validation, and post-capture change detection. Parent runner tests mock the supervisor and synthetic worker artifacts to exercise successful publication and provenance mismatch blocking. These are meaningful synthetic assertions and do not access project data.

Limitations in current evidence:

- Parent/worker identity agreement test calls identity helper functions with temporary source files; it is not a real subprocess boundary test.
- Parent execution tests use a fake supervisor/worker path and do not exercise actual worker CLI argument parsing and process serialization end-to-end together.
- The fake `execute_worker()` synthetic estimator tests monkeypatch source identity verification and receipt loading in places; those prove worker result construction, not the complete integrity boundary.
- No explicit test demonstrates that the external expected digest itself is sourced from an approval-controlled provider; none exists in the implementation.
- No six-run parent publication test compares all six resulting manifests to one authoritative digest.
- No test covers transient source change and restoration during execution or source symlink replacement races.
- Receipt timestamp parsing validates UTC syntax/offset but no age/expiry policy is present.

No tests were run during this read-only audit. Existing test names and assertions were inspected statically.

## 7. Findings by severity

| ID | Severity | Finding | Evidence / recommendation |
|---|---|---|---|
| S1-A | High | External trusted receipt hash is mandatory at API/CLI boundaries, but no approval-controlled provider or identity mechanism is implemented. Receipt “approved” fields are self-asserted. | `build_sample_anchor_receipt()` 446–487; `publish_sample_anchor_receipt()` 490–525; CLI 2000–2023. Define and document a controlled out-of-band record/distribution process before execution. |
| S1-B | Medium | Same digest across six run definitions is validated by shared receipt/sample use, but there is no cross-run manifest ledger enforcing equality across separately executed runs. | `execute_selected_run()` 1714–1815; six-run test in `test_p2_provenance.py` 203–220. Ensure each run receives the same approved digest; preferably audit all six manifests before interpreting a complete matrix. |
| P1-A | Medium | Source identity hashes an explicit dependency set; current direct project imports appear covered, but future/dynamic project dependencies are not discovered automatically. | `SOURCE_IDENTITY_FILES` 70–77; imports 30–44; worker/runner wrappers. Maintain a reviewed dependency inventory and test it when imports change. |
| P1-B | Medium | Disk-file checks are not an immutable code snapshot and occur after worker modules import; transient swap/restore and concurrent filesystem races are not ruled out. | Worker script import at line 13; `execute_worker()` verifies at 1924 then 1954; parent checks at 1732 and 1788. Consider immutable/versioned source bundle or launch from read-only snapshot if stronger adversarial integrity is required. |
| P1-C | Low | Config JSON parser duplicate-key semantics are not explicitly rejected; raw bytes still change hash, but semantic interpretation is last-key-wins. | `load_pilot_config()` 191 onward; source identity canonicalization 1335–1362. Reject duplicate JSON keys if config ambiguity must be impossible. |
| PUB-A | Medium | No cross-run publication ledger independently verifies all six manifests share one sample digest. | Parent writes per-run manifest at 1822–1847; no cross-run comparison path in inspected execution entry points. Add a separate read-only matrix audit before aggregate use. |
| PUB-B | Low/Medium | Destination absence checks and rename are safe for normal serial Windows use but do not have a separately tested directory no-replace concurrency primitive. | `_assert_output_absent()` 1448–1450; final check/rename 1848–1849. Keep execution serial; add filesystem-specific race test if concurrent callers become possible. |

## 8. Minimal recommended remediation

1. Before any real execution, designate an approval-controlled channel for the receipt’s exact SHA-256 and require operators to obtain the expected hash from that record. Do not treat `approval_status` or `approval_reference` fields as authentication.
2. Require the same receipt SHA-256 for each of the six runs in the approved execution record; after all runs, perform a separate manifest consistency check that compares receipt ID, receipt hash, ordered sample digest, and configuration/run IDs across the complete set.
3. Keep the explicit source file inventory under review. Add any future project module/schema/config dependency to it. If adversarial tampering is in scope, execute from a read-only source snapshot or signed bundle rather than relying on pre/post file hashes alone.
4. Consider rejecting duplicate JSON object keys in configuration loading and documenting receipt age/revocation policy.
5. Retain the existing fail-closed publication gate and serial runner behavior.

## 9. Protected-data and execution confirmation

This audit did not access Discovery, Validation, or Holdout row-level project data; did not read, generate, or validate the real sample-position artifact or receipt; did not calculate project gamma; did not instantiate or execute K-Prototypes on SchemeMatch data; did not launch P2-BENCH/P2-PILOT workers; and did not publish benchmark results. No implementation, test, or configuration file was modified. Only this audit report was created. Nothing was staged, committed, reset, cleaned, reverted, or overwritten. P2-PILOT is not authorized by this audit.
