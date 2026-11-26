# M2-F — Strict Numeric-Validation Production Lineage v1

## 1. Objective and Authorization Scope

This read-only investigation assessed whether existing evidence proves that the cached production aggregation outputs feeding the CORE6 Discovery matrix were generated or revalidated with the M2-B strict numeric-token validator.

Inspected source, tests, reports, Git metadata, and configuration metadata only. No data artifact contents or new data checksums were accessed. No script, test, aggregation, validator, preprocessing pipeline, matrix builder, worker, runner, or estimator was executed.

Prohibited artifacts not opened or read include raw ASUSE CSVs, the canonical master, interim and aggregate Parquets, CORE6 matrix contents, any Validation/Holdout data or keys, the combined Stage 1A split manifest, and sample-position artifacts. Existing reports may contain aggregate descriptions; no row-level values or keys were sought or reproduced.

## 2. Git HEAD and Initial Worktree State

- HEAD at start: `ff3c0fa455ef82cc821d4e6da31024228e65464b` (`ff3c0fa`).
- M2-B report exists: `reports/general_clustering/stage4b_phase2/p2_bench/p2_strict_numeric_token_validation_v1.md`.
- M2-C report exists: `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_discovery_data_quality_audit_v1.md`.
- M2-D report exists: `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_discovery_lineage_alignment_verification_v1.md`.
- M2-E report exists: `reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_discovery_membership_provenance_investigation_v1.md`.
- M2-F target did not exist at start.

Pre-existing tracked modifications:

- `scripts/execute_aggregations.py`
- `src/schememmatch/aggregation.py`
- `src/schememmatch/io_utils.py`
- `src/schememmatch/process_telemetry.py`
- `tests/general_clustering/test_p2_bench_process_telemetry.py`

Pre-existing untracked paths included `.agents/`, `backend/`, the P2 pilot configuration, `reports/environment/`, `reports/final_ieee_report/`, existing P2-BENCH/P2-DV reports and artifacts, Stage 4B runner/worker source, P2 modules, and synthetic test files, including `tests/test_strict_numeric_tokens.py`. The full `git status --short` was captured before inspection. No pre-existing path was modified.

## 3. M2-B Validator Implementation Identity

### Current source implementation

Static inspection of the current worktree found:

- `src/schememmatch/io_utils.py::strict_numeric_series(values, *, field_name)` is the reusable parser.
- `src/schememmatch/io_utils.py::NumericTokenValidationError` is the controlled exception; it carries the field name, malformed-token count, and non-finite count.
- `strict_numeric_series()` preserves actual nulls and exact empty strings as missing, rejects malformed nonempty and whitespace-only tokens, rejects non-finite parsed values and booleans, and uses `pd.to_numeric(..., errors="coerce")` only as an intermediate classification step guarded by checks against original missingness.
- `iter_csv_chunks()` can preserve nonempty tokens for selected columns so pandas' broader NA token handling cannot hide malformed values before validation.

In `scripts/execute_aggregations.py::phase_a_l2_to_parquet()`, selected L2 fields `b2i204`, `b2i220`, and `b2i215` are preserved and strictly parsed before the L2 interim write. `phase_a_l2_derived()` subsequently derives ownership/exporter/tenure values from those fields.

In `src/schememmatch/aggregation.py`, strict parsing is wired into the current conversions for:

- `aggregate_l5()`: item code `b4c2` and value `b4c3`.
- `aggregate_l6()`: item code `b5c2` and value `b5c4`.
- `aggregate_l7()`: item code `b6c2` and value `b6c3`.
- `aggregate_l8()`: item code `b7pt1b7pt2c2` and selected numeric field `b7pt1b7pt2c3`.
- `aggregate_l9()`: item code `b8c2` and selected value fields `b8c3` through `b8c9`.
- `aggregate_l10()`: item code `b9c2` and value field `b8c3` as named in the current implementation.
- `aggregate_l11()`: item code `b10c2` and value fields `b10c3` through `b10c6`, before accumulator aggregation.
- `aggregate_l12()`: item code `b11c2` and fields `b11c3`, `b11c4`.
- `aggregate_l15()`: selected yes/no source indicators.

The corresponding current parser calls are source-code evidence only. They establish what the current worktree code would do if those paths execute; they do not identify the code used by a historical production run.

### Revision and parser-version identity

The three M2-B source files are tracked files with local modifications relative to HEAD. The M2-B test file and report are untracked. Git history identifies the last committed versions of the tracked files at `32ba039e46377976e59092a7f0764917dd87cb74` (2026-11-14); the strict-parser changes visible in the worktree are not part of that committed revision. No immutable parser version string, parser implementation digest, signed source manifest, or production parser identifier was found in the inspected source/report contract.

The M2-B report records that its synthetic test suite passed against the implementation at that time. It does not record a source-file digest, committed revision, clean/dirty state, or immutable source bundle identity tying the test execution to a uniquely recoverable implementation snapshot. Thus the present parser is inspectable, while the exact implementation snapshot behind the historical synthetic test result is not independently pinned.

**Classification:** current parser behavior — **SOURCE-CODE EVIDENCE**; immutable M2-B implementation identity — **NOT VERIFIED**.

## 4. Existing Synthetic-Test Evidence

The M2-B report describes fabricated Series and temporary CSV tests in `tests/test_strict_numeric_tokens.py`. It records a final result of **18 passed, 0 failed, 0 skipped**, including a rerun after an L2 conversion change. The tests cover numeric tokens, missing values, malformed/non-finite/boolean values, diagnostics, component sums, and CSV token preservation.

The report explicitly states that project aggregation-contract tests were not run because they access processed project artifacts, and that no raw dataset or project matrix was read during M2-B. These test results are evidence for synthetic behavior only. They do not establish that any production input was parsed, that an aggregation job completed with strict validation, or that cached outputs were revalidated.

No tests were executed for M2-F.

**Classification:** synthetic test result — **DOCUMENTED**; production validation — **NOT VERIFIED**.

## 5. Existing Aggregation Execution Evidence

The inspected Stage 2 report is `reports/integration/stage2_aggregation_run.md`. It records a local run date of `2026-11-08 22:37:33`, a master output path, aggregate summary metadata, and `cached=False` for the listed L5/L6/L7/L8/L9/L10/L11/L12/L15 aggregators in that reported run. This is evidence that the report describes those aggregate functions as recomputed in that run, not that strict numeric validation was active.

The report does not identify:

- Git commit, dirty/clean source state, source digest, or parser version.
- A command-line/configuration digest or unique execution/run ID.
- Input file checksums for each aggregation stage.
- Output checksums for the aggregate files or master.
- A strict-token validation result, invalid-token count, or attestation.
- Whether the L2 base, L2-derived, L3, orphan, or master phases were cache hits or rebuilt.

The same report contains a post-run amendment dated 2026-11-08 stating that the L8 aggregate and master were patched in place after the run. It does not identify the patch's source revision, exact artifact hashes, validation status, or whether strict numeric parsing was used during that amendment.

The run date precedes the current M2-B source changes visible as uncommitted worktree modifications. The date alone cannot establish which implementation was used, and no evidence shows that the outputs were revalidated after M2-B.

**Classification:** run date and aggregate `cached=False` fields — **DOCUMENTED**; parser use, full-stage cache state, manual-patch validation, and production validation success — **NOT VERIFIED**.

## 6. Cache-Bypass Analysis

Static inspection of `scripts/execute_aggregations.py` found `_skip_if_exists(path)` at lines 79–80. It returns true when a path exists and is nonempty; it does not inspect a provenance record, checksum, parser version, or validation status.

Call sites and effects:

| Stage / function | Current cache behavior | Can current strict parsing be bypassed? | Existing evidence recorded |
|---|---|---|---|
| Phase A `phase_a_l2_to_parquet()` (lines 87–107) | Returns an existing `l2_base.parquet` before reading source CSV or validating tokens. | **Yes.** | Log message only; not represented in Stage 2 aggregate table. |
| Phase A `phase_a_l2_derived()` (lines 110–121) | Returns existing derived output before reading validated source fields. | **Yes.** | Log message only; not represented in Stage 2 aggregate table. |
| Phase B `phase_b_l3()` (lines 129–139) | Returns existing L3 output. | **Yes**, although this phase is not the CORE6 numeric aggregation path under review. | Log message only. |
| Phase C `phase_c_orphans()` (lines 147–165) | On cache hit, reads only Parquet metadata row count and returns. | The phase does not run the numeric parser on cache hit. | Log message and row count only. |
| Phase D `phase_d_aggregates()` (lines 188–220) | Skips the aggregator when each output already exists; on cache hit records rows, columns, elapsed `0.0`, and `cached=True`. | **Yes.** | Cache boolean is recorded for these aggregate outputs, but parser/version/validation identity is not. |
| Phase E `phase_e_master()` (lines 257–288) | Returns an existing master Parquet without rebuilding its inputs. | **Yes.** | Log message only; not represented as a master cache field in Stage 2 report. |

There is no inspected validation pass over cached aggregate outputs or cached master that applies `strict_numeric_series()` or otherwise attests to raw-token validity. Cache reuse is not distinguished as “validated with parser version X” versus “unvalidated.” The execution report's `cached` field is limited to Phase D aggregate entries and says nothing about their validation provenance.

**Classification:** existence-based cache bypass — **SOURCE-CODE EVIDENCE**; historical cache status for unreported phases and any cached-output revalidation — **NOT VERIFIED**.

## 7. Aggregation-to-CORE6 Lineage Analysis

Declared and documented path:

`M2-B strict parser → L2/interim and auxiliary aggregations → master_establishment.parquet → Stage 1B CORE6 Discovery matrix → P2-DV v2 Discovery representation`

| Lineage edge | Existing evidence | Classification |
|---|---|---|
| Strict parser source → aggregation functions | Current source imports/calls `strict_numeric_series()` in selected paths; M2-B report explains intended parser coverage. | **SOURCE-CODE EVIDENCE**; production execution **NOT VERIFIED**. |
| Aggregation functions → cached aggregate files | Stage 2 report lists the output families and run statistics, with a later L8/master patch note. No output hashes or parser identity. | **DOCUMENTED**; exact artifacts/run lineage **NOT VERIFIED**. |
| Aggregate files → canonical master | Stage 2 report identifies master assembly/output. Current driver source shows joins, but Phase E may reuse an existing master. No per-input/output checksummed lineage record. | **DOCUMENTED** / **SOURCE-CODE EVIDENCE**; exact historical input lineage **NOT VERIFIED**. |
| Master → Stage 1B CORE6 matrix | Stage 1B report and builder source describe master input, split manifest, CORE6 feature selection and output. The report gives truncated input/output hash prefixes; no source/run fingerprint. | **DOCUMENTED** / **SOURCE-CODE EVIDENCE**; exact production execution binding **NOT VERIFIED**. |
| CORE6 matrix → P2-DV v2 Discovery numerical representation | M2-D independently verified the exact CORE6 input checksum and bitwise numerical equality to P2-DV mixed values. | **INDEPENDENTLY VERIFIED** for this edge only. |
| Strict-parser validation → existing aggregate/master/CORE6 bytes | No run ID, parser identity, validation attestation, or complete artifact checksum chain links them. | **NOT VERIFIED**. |

The current P2-DV manifest names the CORE6 numerical input and records representation metadata, but it does not identify the M2-B parser, Stage 2 execution, intermediate outputs, or the master-generation lineage. The Stage 1B report's partial hash prefixes do not bridge those missing links. No existing Stage 2 output manifest or per-artifact provenance ledger was identified in the reviewed report inventory.

## 8. Historical Production-Lineage Classification

**M2-B strict numeric-validation production lineage: NOT VERIFIED.**

The evidence establishes that a strict parser is present in the current modified source and that a report records successful synthetic tests. It does not establish that the production Stage 2 run used this implementation, that cached L2/aggregate/master outputs passed through it, or that they were later revalidated. The cached-output control flow can bypass parser execution, and the run report does not provide enough stage-level cache or provenance information to resolve whether that happened historically. The documented post-run patch to L8 and master introduces an additional unidentified lineage transition.

`NOT VERIFIED` is not a finding that production tokens were malformed. It means the available evidence cannot demonstrate that production outputs were checked by M2-B.

## 9. Evidence Classification Register

| Material claim | Classification | Reason |
|---|---|---|
| `strict_numeric_series()` and `NumericTokenValidationError` exist in the current worktree. | **INDEPENDENTLY VERIFIED** (source inspection) | Current source contents were read; source is locally modified. |
| Current selected aggregation paths call the strict parser. | **SOURCE-CODE EVIDENCE** | Static imports/call sites; no execution performed. |
| M2-B synthetic suite recorded 18 passing tests. | **DOCUMENTED** | M2-B report; no M2-F test execution. |
| Stage 2 report records a dated run and Phase D `cached=False` for listed aggregators. | **DOCUMENTED** | Existing run report; no parser/source identity. |
| The L8 aggregate and master were patched in place after the reported run. | **DOCUMENTED** | Post-run amendment in Stage 2 report; patch provenance absent. |
| All production stages used M2-B validation. | **NOT VERIFIED** | No parser identity or production validation record; caches can bypass parsing. |
| Cached outputs were independently revalidated with M2-B. | **NOT VERIFIED** | No such validation step or attestation identified. |
| Exact aggregate/master/CORE6 outputs are bound to a specific Stage 2 execution and source revision. | **NOT VERIFIED** | No run ID, source digest, complete output checksum inventory, or input/output lineage manifest. |
| Raw source tokens and production Parquet contents. | **EXCLUDED BY AUTHORIZATION** | Not opened or read. |

## 10. Exact Missing Provenance Links

1. **Validator identity:** immutable parser version or digest for the exact implementation used in a production run.
2. **Execution identity:** unique Stage 2 run ID, command/configuration identity, Git revision, dirty state, and runtime dependency identity.
3. **Validation evidence:** recorded successful strict parsing of each relevant raw source field, with completion status and field-level diagnostics (without exposing tokens).
4. **Cache disposition:** per-stage record stating whether each L2, derived, aggregate, orphan, and master artifact was generated, reused, revalidated, or patched.
5. **Artifact binding:** input/output checksums for the source inputs, interim files, aggregate outputs, master, and CORE6 matrix, linked by the same execution record.
6. **Patch history:** provenance and validation record for the documented in-place L8/master patch.
7. **CORE6 downstream binding:** a complete Stage 1B record linking the master checksum and split-input identity to the current exact CORE6 matrix checksum and source revision.

These gaps cannot be filled by running validation now without creating new evidence rather than recovering historical evidence. Such work is outside this task and would require separate authorization.

## 11. Read-Only Commands and Methods

Commands/methods used from `D:\Unsupervised`:

- `git rev-parse HEAD`
- `git status --short`
- `Test-Path` / `Get-Item` for the M2-B/M2-C/M2-D/M2-E reports and target.
- `rg --files reports | rg '(aggregation|stage2|stage1b|numeric_token)'` to identify report paths; no data-artifact directory was enumerated.
- `Get-Content -Raw` for the Stage 2 aggregation report, M2-B report, and relevant Stage 1B/M2-C/M2-D/M2-E documentation.
- `Select-String` and `rg -n` for source/report references to parser calls, cache checks, output writing, and run metadata.
- `Get-Content` line-range inspection of the authorized source files, without execution.
- `git diff --unified=3 -- src/schememmatch/io_utils.py src/schememmatch/aggregation.py scripts/execute_aggregations.py tests/test_strict_numeric_tokens.py` to inspect current uncommitted source changes.
- `git log -1 --format=... -- <source path>` and `git status --short -- <path>` for revision/dirty-state evidence.
- `git diff --check` and a trailing-whitespace scan for the new report.

No unit tests or project scripts were run. One initial command used a path that did not exist for the safe-source inventory in the preceding M2-E work; the corrected path is recorded in M2-E. A later combined inspection output was truncated by the tool, so findings were corroborated with narrower targeted source and report searches. No prohibited data artifact was opened, and no command altered data or existing files.

## 12. Final Worktree Integrity Verification

Final HEAD remained `ff3c0fa455ef82cc821d4e6da31024228e65464b`. The five pre-existing tracked modifications remain present. Pre-existing untracked paths remain present. The only new path is this M2-F report. `git diff --check` passed and the report trailing-whitespace scan was clean. Nothing was staged or committed.

## 13. Overall M2-F Outcome

**M2-F outcome: NOT VERIFIED.**

Current source and synthetic tests support the implementation-level claim that selected paths now reject malformed numeric tokens. Existing production reports do not identify the strict parser implementation or establish a production execution/revalidation using it. The current runner can reuse cached L2, derived, aggregate, and master outputs without running the parser; the available run report does not fully identify cache status across stages, and records a later in-place L8/master patch without provenance. No defensible checksum/run/source chain connects strict validation to the cached outputs and the current CORE6 matrix.

No raw ASUSE data, canonical master, intermediate/final aggregate Parquet, CORE6 matrix contents, Validation/Holdout data or keys, combined split manifest, or sample artifact was accessed. No validation, aggregation, matrix build, model operation, worker, benchmark, or pilot was executed. Existing files and configuration were not modified; this report is the only file created.
