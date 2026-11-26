# SchemeMatch — Sprint 6 Preflight Blocker Resolution Plan

**Audit date:** 2026-11-24 UTC
**Repository:** `D:\Unsupervised`
**Scope:** Static, read-only source/report/test inspection and execution planning
**Decision:** The three Sprint 5 blockers have small, separate next steps; none was resolved in this sprint.

## 1. Executive decision

| Area | Conclusion |
|---|---|
| Sample-anchor lifecycle | `EXISTING_WORKFLOW_NEEDS_DOCUMENTATION` |
| Mixed-artifact integrity check | `EXISTING_HELPER_AVAILABLE` |
| Output-directory readiness | Not ready; provision only under a separate, non-destructive authorization |
| Resource supervision | Source enforces the existing thresholds; last observation was near the hard stop and is stale |
| Real experiment | Not authorized or run |

The existing code can generate an in-memory position vector and build/publish an anchor without fitting a model. The technical receipt functions exist, but the repository has no designated trusted approval-reference/digest channel. The existing `_sha256()` helper already streams file bytes in bounded 1 MiB blocks, so a separately authorized integrity-only check does not require a new framework or reading Parquet rows. The coordinator creates a run root, random staging directories, per-run products, manifests, and then promotes one complete experiment directory; the final destination is checked for collisions.

Sprint 5’s **89.23% commit** and **30.25% available physical RAM** are historical observations, not current readiness. The supervisor permits the 85–<90% commit warning band, blocks at 90%, checks physical availability against 20%, and applies the independent 6 GiB worker working-set cap. This does not prove the full-frame worker will fit: it loads all 463,255 Discovery rows and computes gamma on the full Discovery numerical frame before fitting the 20,000-row sample.

No recommendation here supplies authorization to generate positions, create an anchor, provision directories, compute hashes, run a fresh preflight, or execute clustering.

## 2. Evidence labels and scope

- **Source fact:** established by static inspection of current source code and call paths.
- **Existing report claim:** reported by Sprint 5 or earlier documentation; not rerun here.
- **Synthetic-test evidence:** test definitions and prior reports inspected, not rerun.
- **Recommendation/inference:** proposed safe next action based on the inspected contracts.
- **Unverified:** requires a separately authorized operation or evidence not present in the repository.

No production function, test, preflight, worker, coordinator, or estimator was executed in Sprint 6. No sample vector or receipt was generated, no checksum was calculated, and no feature rows were read.

## 3. Sample-anchor receipt lifecycle

### Existing code contract

**Source facts:** In `src/schememmatch/p2_bench.py`:

- `sample_discovery_positions()` (line 423) validates the frozen policy and exact population of 463,255, then uses `np.random.default_rng(seed).choice(..., replace=False)`. It returns NumPy’s order without sorting.
- `sample_positions_sha256()` (line 436) hashes the ordered vector as contiguous signed 64-bit little-endian bytes in C order. The digest is order-sensitive.
- `_canonical_json_bytes()` (line 444) serializes JSON using UTF-8, sorted keys, compact separators, and non-ASCII preservation.
- `generate_anchored_sample_positions_in_memory()` (line 448) regenerates the frozen vector in memory and compares its ordered digest with an already verified receipt. This function creates no sample-position file.
- `sample_anchor_path()` (line 746) resolves the receipt beside the configured `runs` output root: `data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/sample_positions_v1_anchor.json`.
- `build_sample_anchor_receipt()` (line 750) accepts an already supplied vector and builds the receipt in memory. It is independent of estimator fitting.
- `publish_sample_anchor_receipt()` (line 794) serializes the receipt plus a final newline, writes a same-directory temporary file, flushes it, then uses a hard link for no-replace publication. It creates missing parent directories. Existing identical content is accepted; conflicting content is rejected.
- `validate_sample_anchor_receipt()` (line 832) checks exact required fields and frozen policy values.
- `load_sample_anchor_receipt()` (line 888) hashes the raw receipt bytes, compares the digest to a separately supplied expected SHA-256, then parses and validates the JSON.
- `execute_selected_run()` obtains the expected digest through the runner call/CLI and regenerates the in-memory sample against the receipt before worker execution (lines 2119 onward). The parent verifies it again after worker completion; the worker also verifies the anchor.

Mandatory receipt fields are: `schema_id`, `schema_version`, `receipt_id`, `experiment_id`, `sampling_method`, `bit_generator`, `sampling_seed`, `population_size`, `sample_size`, `replace`, `preserve_order`, `ordered_positions_sha256`, `digest_algorithm`, `canonical_serialization`, `created_utc`, `approval_status`, and `approval_reference`.

Expected frozen values are schema `stage4b_p2_pilot_sample_anchor_v1`, version 1, experiment `stage4b_p2_pilot_core6_v1`, method `numpy_default_rng_choice_without_replacement_v1`, bit generator `PCG64`, seed 20261120, population 463,255, sample 20,000, `replace=false`, `preserve_order=true`, SHA-256 digest over the ordered little-endian int64 vector, and UTC creation time. `approval_status` must be the literal `approved`; `approval_reference` must be a nonempty string.

### Trust and missing workflow details

**Source fact:** The receipt digest is supplied as a caller/CLI argument (`--sample-anchor-receipt-sha256`); the worker and coordinator compare bytes to that value. The publisher provides no authentication or immutable storage. The code only checks that `approval_reference` is nonempty; it does not identify an approver, enforce an approval record format, or verify an authority. Atomic no-replace publication prevents a conflicting second publication through that helper, but it does not prevent later deletion/replacement by a process with filesystem permissions. A protected, independently retained expected digest detects such a change.

The receipt binds the experiment ID and sampling protocol plus the ordered position digest. It does **not** contain the full frozen configuration digest or source-bundle digest. The local operator approval separately binds the full configuration, receipt digest, sample digest, and one-time experiment scope in `request_local_operator_approval()` (line 581), but is explicitly a local, unauthenticated attestation—not receipt authentication.

**Existing report claim:** `reports/general_clustering/stage4b_phase2/p2_bench/p2_provenance_remediation_v1.md` documents the receipt fields, no-replace helper, synthetic coverage, and says the expected receipt digest must be recorded in a trusted approval-controlled channel. It also states no such authenticated immutable channel is supplied by the repository. Test definitions include synthetic receipt/vector checks in `tests/general_clustering/test_p2_provenance.py`, including valid anchor load, mismatch rejection, overwrite refusal, and concurrent first-writer behavior. Tests were not executed here and do not establish an actual project approval.

**Finding:** `EXISTING_WORKFLOW_NEEDS_DOCUMENTATION`. Code can build and publish an anchor independently of model fitting, but the project has not appointed/designated the source of `approval_reference` or the independent channel that supplies the receipt digest. The minimum workable process is a separate project-owner decision identifying the exact approval record/reference and how the owner/operator will independently receive and supply the receipt’s raw-byte digest. The operator must review the generated receipt fields and ordered digest before that reference/digest is accepted. Do not treat the receipt’s `approved` string or its unkeyed SHA-256 as authenticated approval.

### Approval boundary

A future anchor-creation task must separately authorize generation of the 20,000-position vector and receipt publication. Position generation can be performed in memory without feature rows or estimator initialization, but the receipt publisher writes a receipt and may create parent directories/temp files. It is therefore not permitted by this read-only Sprint 6 task.

## 4. Independent streaming checksum verification

### Source facts

- The representation manifest declares the mixed artifact digest under the Discovery output checksum map. The declared digest is `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03`.
- `_sha256(path)` in `src/schememmatch/p2_bench.py` (line 1564) uses `hashlib.sha256()` and reads the file in 1 MiB binary blocks until EOF. It does not parse Parquet or create a temporary file.
- `_load_discovery_inputs()` (line 2495) calls `_sha256(data_path)` before `pd.read_parquet(data_path)` (lines 2508 and 2532). Thus the worker path couples byte hashing with full feature-row loading; it was not invoked.
- `_expected_discovery_provenance()` (line 1881) separately verifies the mapping file’s bytes against its declared digest. The worker repeats that mapping hash check.
- Sprint 5 recorded the mixed Parquet size as 6,191,992 bytes. That size is prior report evidence; it was not remeasured in Sprint 6.

A bounded loop using the existing helper can independently hash the complete current byte stream without decoding or materializing feature rows. The expected manifest digest and observed digest can be compared directly. The operation is read-only and needs no temporary files. It does not technically require the project interpreter, but using the pinned interpreter provides consistent project tooling. It must not call `_load_discovery_inputs()` because that then reads all rows.

### Conclusion

**`EXISTING_HELPER_AVAILABLE`**. Reuse `_sha256()` under a separately scoped read-only checksum authorization or use the same standard-library 1 MiB loop; do not duplicate a framework. Hash the mapping JSON separately because its integrity is a distinct required input. Record path, byte size, manifest ID and declared digest, observed digest, equality result, UTC timestamp, interpreter/software version, and explicit statement that the bytes were streamed without Parquet decoding or feature-row access.

A matching hash proves current file-byte integrity relative to the declared digest only. It does not prove Parquet schema correctness, numeric-value validity, historical M2-F execution, artifact generation lineage, or authenticated origin. Footer/schema inspection and value validation remain separate evidence types.

No checksum was calculated in Sprint 6.

## 5. Output directory and publication safety

### Current paths and creation order

The configured output root is:

`data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs`

The expected final directory is:

`data/processed/general_clustering/stage4b_phase2/p2_pilot_v1/runs/stage4b_p2_pilot_core6_v1_six_run`

Sprint 5 reported the receipt path, `p2_pilot_v1` parent, `runs` root, and final experiment directory absent. A read-only path existence check in Sprint 6 again found the anchor, output root, and final experiment directory absent. No directory was created and no writeability test was made.

`execute_six_run_experiment()` (line 2346) performs this sequence:

1. Calls `output_root.mkdir(parents=True, exist_ok=True)` (line 2376), creating `p2_pilot_v1` and `runs` if absent.
2. Checks that the final experiment path is absent (`_assert_output_absent`, line 1865).
3. Creates a unique same-root experiment staging directory using `tempfile.mkdtemp()` (line 2379), writes `experiment_progress.json`, and runs the six configs serially.
4. Each `execute_selected_run()` (line 2119) validates into a unique temporary subdirectory inside experiment staging, writes parent records before launch, and passes that staging path to the worker. The worker writes stdout/stderr logs plus worker artifacts. Successful run staging is validated, receives `run_manifest.json`, and is renamed to its run-ID directory inside experiment staging (lines 2327–2329); that is not an individual public experiment release.
5. After all six succeed, the coordinator requires six manifests, runs `audit_six_run_manifests()`, writes `experiment_manifest.json`, rechecks the final path, and renames the entire experiment staging directory to the final destination (lines 2426 onward and 2468–2471).
6. Failure handling writes progress/failure evidence and returns without final promotion. Staging is retained for diagnosis.

### Directory tree (proposed runtime shape; not created)

```text
D:\Unsupervised\data\processed\general_clustering\stage4b_phase2\
└── p2_pilot_v1\                         # created by anchor publishing and/or coordinator
    ├── sample_positions_v1_anchor.json  # anchor receipt; no sample vector file for in-memory mode
    └── runs\                            # configured output root; coordinator creates if absent
        ├── .stage4b_p2_pilot_core6_v1.six-run-staging-<unique>\
        │   ├── experiment_progress.json
        │   ├── <run_id>\                 # completed run directory inside staging
        │   │   ├── source_identity.json
        │   │   ├── operator_approval.json
        │   │   ├── run_config.json
        │   │   ├── supervision.json
        │   │   ├── worker_stdout.log
        │   │   ├── worker_stderr.log
        │   │   ├── worker_operator_confirmation.json
        │   │   ├── model.joblib
        │   │   ├── prototypes.json
        │   │   ├── sample_assignments.parquet
        │   │   ├── worker_result.json
        │   │   └── run_manifest.json
        │   ├── experiment_manifest.json  # only after all six pass
        │   └── experiment_failure.json   # failure path, if applicable
        └── stage4b_p2_pilot_core6_v1_six_run\  # promoted complete experiment
```

During an individual run, a random `.<run_id>.staging-<unique>` directory exists below experiment staging. On success, it is renamed to `<run_id>` within the still-unpublished experiment stage. Each run’s files include the four required worker artifacts and worker confirmation plus parent provenance/config/supervision records.

### Collision and capacity assessment

**Source facts:** The coordinator checks the final experiment directory before staging and immediately before final promotion. The parent checks per-run staging destinations before their rename. It never intentionally deletes or replaces prior output. `Path.rename()` promotes within the same configured output volume. The complete experiment is not promoted until six run manifests exist and the six-run manifest audit accepts them.

**Risk/limitation:** There is no separate inter-coordinator lock; a concurrent coordinator can race the absence check. The OS rename should fail if the destination has appeared, but the caller must treat that as a collision and preserve staging. Do not start concurrent coordinators. Atomic namespace rename is not a claim of storage durability after power loss. The final experiment path must remain absent; any pre-existing destination is a hard stop, not a cleanup target.

The smallest preparation is to create only the missing parent/output-root path (not the final experiment directory), under explicit file-modification authorization, then verify the final name remains absent and confirm access under the intended execution identity. The coordinator itself can create the path during execution, so separate pre-provisioning is optional from a source-code perspective; if the owner requires writeability assurance before execution, authorize the minimal parent creation separately. Directory existence alone is not proof of writeability.

No representative six-run output-size estimate was found in the source or synthetic test definitions. Fake-worker test artifacts are not a valid workload-size estimate. Historical report outputs do not establish the size of this exact six-run output. D: free-space observation from Sprint 5 was about 11.78 GiB, but disk sufficiency is unverified until a defensible output-size estimate and fresh capacity check exist.

## 6. Resource supervision and commit pressure

### Source behavior

`WindowsSystemMemoryReader` in `src/schememmatch/process_telemetry.py` (lines 53–125) reads:

- `GlobalMemoryStatusEx`: total/available physical bytes and physical load percent.
- `GetPerformanceInfo`: system commit total and limit in pages plus page size, converted to bytes.
- UTC and monotonic observation times, completeness status, and errors.

The P2-BENCH policy constants in `src/schememmatch/p2_bench.py` are a 20% minimum available physical RAM, 85% commit warning, 90% commit hard stop, 6 GiB working-set cap, and 1,800-second timeout (lines 57, 84, 86, 98–99). `resolve_resource_limits()` (line 1549) checks available physical RAM before run staging and caps the worker at the lesser of 6 GiB and 60% of total physical RAM. The process supervisor independently checks system-wide physical availability and commit.

`supervise_process()` (process telemetry line 565) performs a fresh system telemetry prelaunch check before `Popen` (lines 618–704). Missing, invalid, or stale readings fail closed. Available physical memory below 20% or commit at/above 90% refuses launch. Commit at/above 85% sets a warning; 85% to below 90% is allowed by the current policy.

After launch, the supervisor samples system telemetry and worker working set each polling interval (default 0.25 seconds), in `take_system_sample()` and the loop at lines 801–856 and 944–979. It independently checks commit >=85% (warning), commit >=90% (pressure), physical available <20% (pressure), and process peak working set > cap. A telemetry failure or pressure requests bounded termination/reaping. Worker timeout and cap violations are also supervised independently. Parent `process_run_state()` requires both preflight and periodic system observations and complete worker/supervision evidence before a run can be staged; failed run evidence does not qualify for final experiment promotion.

Thus the 85% warning is enforced as a warning and can proceed under existing code; 90% is the hard stop. Do not change these thresholds. Under conservative review, >=85% should trigger an explicit owner/operator review or defer decision even though the current supervisor permits it. >=90%, <20% physical availability, stale/incomplete telemetry, or working-set cap violation means stop/refusal and no complete experiment publication.

### Sprint 5 evidence and remaining risk

**Existing report claim:** Sprint 5 measured 30.25% physical RAM available and 89.23% commit. This was below the 90% hard stop but in the warning band, only 0.77 percentage points below the hard stop. It is stale and must not be treated as current.

The worker loads the complete 463,255-row mixed frame in `_load_discovery_inputs()` before deriving the shared 20,000-row fit sample. `calculate_gamma_reference()` is based on the full Discovery numerical matrix. Therefore the sample size is not a proxy for worker memory. No real workload memory or runtime measurement exists. A fresh preflight GO would show thresholds passed at that time; it would not prove the workload fits.

### Recommended future resource review policy

Immediately before execution review, collect a complete fresh physical and commit reading from the existing reader. Apply unchanged: at least 20% physical available; warning at/above 85% commit; hard stop at/above 90%; 6 GiB process working-set cap; 1,800-second timeout; fresh in-run system and process supervision. Stop on stale/unavailable telemetry or any hard-stop condition. Treat the warning band as requiring explicit review; do not silently override it or change thresholds.

## 7. Minimal future execution sequence

| Step | Required input and output | File/data effects | Separate authorization and stop conditions |
|---|---|---|---|
| 1. Verify current input bytes | Manifest declaration plus mixed file; separately hash mapping file; record declared/actual digests and equality | Read-only bounded byte reads; no Parquet decoding, feature rows, temp files, sample positions, or estimator | Separate read-only checksum authorization. Stop on absent/unreadable file or mismatch. |
| 2. Resolve anchor workflow | Frozen config and 463,255 population contract; generate ordered positions in memory, obtain project-owner approval reference, build/publish anchor, and independently retain/return receipt-byte SHA-256 | Generates sample positions; writes anchor JSON; publisher may create parent directories/temp file; no feature rows or estimator | Separate explicit owner authorization for sample generation and receipt publication, plus agreement on where reference and independent digest are controlled. Stop if approval reference/digest source is not explicit, vector conflicts, or receipt path already has different content. |
| 3. Prepare output parent | Exact configured root; create only missing `p2_pilot_v1\runs` path and preserve final experiment name as absent | Modifies filesystem by creating directories only; no feature rows, sample generation, or estimator | Separate file-modification authorization. Stop if any path component is a file, permissions are unclear, or final destination exists. Manual provisioning is optional because coordinator creates the root, but is required if pre-execution writeability must be checked. |
| 4. Fresh resource preflight | Intended Python/environment, source/config identity, verified input hashes, anchor metadata, output path, live RAM/commit/disk | Read-only; no feature-row decode, sample generation, estimator, or output writes | Separate read-only preflight authorization. Stop if deps/source/config mismatch, hash/receipt mismatch, collision, <20% available, >=90% commit, or telemetry unavailable/stale. >=85% commit requires explicit warning review. |
| 5. Owner evidence review | Reports from steps 1–4, frozen settings, known historical M2-F limitation | No writes, row reads, sample generation, or estimator | Project-owner decision. Stop until each required evidence item is reviewed; do not treat accepted M2-F limitation as validation evidence. |
| 6. Authorize exact six-run fit | Frozen experiment identity and current readiness record | This authorization permits later feature reads, in-memory positions, estimator fits, workers, and output writes | Separate explicit authorization limited to the specified six-run Discovery experiment. Any config drift or stale preflight returns to review. |
| 7. Confirm at execution boundary | Current run prompt, exact experiment/run/receipt/sample identities | Local interactive attestation records may be written to staging; position vector is recreated in memory; full Discovery rows are read by worker; estimator will run | Keep parent and worker interactive confirmation. Stop on missing/cancelled confirmation, stale/mismatched receipt, digest, source, or config. This prompt is not digital signature authentication. |
| 8. Execute coordinator only | Passing fresh preflight, valid anchor and explicit authorization | Creates staging, launches six supervised workers serially, reads full Discovery feature frame, calculates full-Discovery gamma, fits six estimators, writes staged results; publishes only complete audited experiment | Existing coordinator and supervisor; no independent `--run-id`. Stop on any failed run, timeout, telemetry issue, mismatch, audit failure, or destination collision; keep staging evidence. |
| 9. Independent results review | Published experiment directory and manifests | Reads only authorized output artifacts; may inspect assignments/prototypes/reports; no new fitting | Separate review scope for reading generated outputs. Reject incomplete lineage, missing artifacts, inconsistent manifests, or unsupported interpretations. |

No step above was performed in Sprint 6. The actual execution sequence necessarily reads the complete Discovery matrix and performs gamma/fit; that access is outside this sprint’s authorization.

## 8. Final blocker decision matrix

| Blocker | Current status | Smallest resolution | Requires separate approval? | Can modify project files? |
|---|---|---|---|---|
| Sample-anchor receipt | Missing at configured path; approval/digest channel not designated | Use existing sampler/builder/publisher; document owner’s approval reference and independently supplied receipt digest | Yes—sample generation, receipt publication, and approval-reference/digest handling | Yes; receipt file and possibly parent dirs |
| Mixed artifact checksum | Declared digest present; current bytes unverified | Call existing `_sha256()` in bounded streaming mode and compare directly with manifest; hash mapping separately | Yes—separate read-only checksum check | No |
| Output directory | Parent/root/final absent; effective writeability unknown | Optionally create only configured parent/output root; leave final experiment path absent; verify intended identity and collisions | Yes—directory creation / writeability preparation | Yes—directories only |
| System commit | Warning at last observation (89.23%); stale | Collect fresh telemetry and apply unchanged thresholds | Yes—fresh preflight scope | No |
| Physical RAM | Passed at last observation (30.25%); stale | Collect fresh telemetry immediately before review | Yes—fresh preflight scope | No |
| Historical M2-F lineage | Unverified; owner accepted limitation for this experiment | Disclose; use existing P2-DV v2; no rebuild | No rebuild required by current owner decision | No |
| Discovery membership | Verified by Sprint 3A/3B receipt/report | Reuse existing membership evidence; do not regenerate | No additional membership action | No |
| P2-DV structural contract | Verified by Sprint 4 and Sprint 5 metadata footers | Reuse existing artifact; no rebuild | No rebuild required | No |
| Workload memory/runtime | Not measured | Fresh threshold check plus acknowledge residual risk; no workload probe without separate authorization | Yes for any pilot/benchmark | Would generate outputs/run worker |

## 9. Exact remaining authorizations

Before execution can be considered, the project owner must separately authorize: (1) a read-only streaming hash check of the mixed and mapping artifacts; (2) sample-position generation in memory and anchor receipt publication, with an explicit approval reference and independent digest channel; (3) optional creation of only the output parent/root; (4) a fresh resource/config/input/output preflight; (5) a final review decision; and then (6) the exact six-run K-Prototypes execution. The existing local interactive confirmation remains mandatory at execution. No approval in Sprint 6 substitutes for any of these.

## 10. Limitations and operations not performed

- No checksum was computed.
- No sample positions or anchor receipt were generated, read, signed, or approved.
- No directories or temporary files were created.
- No feature rows, Parquet row groups, feature values, Validation/Holdout rows, raw ASUSE data, or master feature values were read.
- No gamma, distances, cluster metrics, estimator, fit, prediction, aggregation, preprocessing, worker, coordinator, benchmark, pilot, or fresh preflight was run.
- No new disk/resource observation was collected in Sprint 6. Sprint 5’s available RAM, commit percentage, disk space, and artifact size are reported only as prior evidence.
- Test files and existing reports were inspected statically; no tests were executed. Existing synthetic results are not proof of real-data readiness.
- The Sprint 3B membership receipt is not cryptographically signed. Historical M2-F strict-validation lineage remains unverified, though accepted as a current-experiment limitation by the project owner.
- A preflight pass would be point-in-time threshold evidence, not proof that the full-frame workload fits or that clustering is statistically useful.

## 11. Git preservation

**Initial state:** branch `master`; HEAD `ff3c0fa455ef82cc821d4e6da31024228e65464b`. The worktree was already dirty. Existing tracked modifications were:

- `scripts/execute_aggregations.py`
- `scripts/experiments/general_clustering/build_numerical_matrices.py`
- `src/schemematch/aggregation.py`
- `src/schemematch/io_utils.py`
- `src/schememmatch/process_telemetry.py`
- `tests/general_clustering/test_p2_bench_process_telemetry.py`

The initial status also contained the previously untracked `.agents/`, `backend/`, P2 pilot configuration, existing audit/report directories and files (including the existing v2 report directory), P2-BENCH scripts/modules, and synthetic tests. They were preserved.

**Final state:** branch and HEAD are unchanged. The tracked modifications remain; existing untracked paths remain, plus only `reports/general_clustering/stage4b_phase2/p2_dv/v2/kprototypes_preflight_blocker_resolution_sprint6.md`. Nothing was staged or committed. No existing report, source, configuration, test, data artifact, receipt, or output was overwritten or removed.
