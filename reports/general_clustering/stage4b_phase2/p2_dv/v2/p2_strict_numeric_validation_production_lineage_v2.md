# M2-F Strict Numeric-Validation Production Lineage Audit v2

## 1. Executive conclusion

**Final status: `M2-F OPEN — strict-validation production lineage not established`.**

The current worktree contains `strict_numeric_series()` and current aggregation code calls it on selected raw numeric and item-code fields when those aggregation functions execute. The M2-B report records 18 passing synthetic tests. These facts establish a current implementation and synthetic validation evidence; they do not establish that historical production outputs were generated or revalidated with that implementation.

The recorded production chain is dated 2026-11-08 through 2026-11-09. The committed source at current HEAD (`ff3c0fa455ef82cc821d4e6da31024228e65464b`, dated 2026-11-18) still has permissive `pd.to_numeric(..., errors="coerce")` calls in the aggregators and no strict validator. The M2-B changes are present as worktree modifications relative to that commit. No aggregation run ID, parser/source digest, validation attestation, or per-aggregate content hashes bind the existing cached intermediates to the M2-B implementation.

The aggregation driver uses `_skip_if_exists()` based only on path existence and nonzero size. Its cache paths bypass the parser and do not verify that cached artifacts were created or revalidated under M2-B. Existing reports document useful output and promotion hashes, but those hashes establish byte identity only for the named artifacts; they do not identify the parser or prove semantic validation.

The available records partially document the Stage 2.2 master-to-CORE6-to-P2-DV chain. That does not close the upstream numeric-token lineage gap. The previously identified Stage 1B full-master-loading discrepancy is kept separate and is not re-evaluated here.

## 2. Scope and authorization boundary

This was a static, read-only provenance investigation. I inspected source code, synthetic test source, existing reports, Git metadata, and the named promotion checksum JSON. I did not open any raw CSV, master or intermediate Parquet, CORE6 matrix, split-assignment artifact, Validation/Holdout artifact, or sample-position artifact. I did not calculate project gamma, run any project code, run a validator or aggregation, rebuild outputs, fit an estimator, or launch a worker/runner/benchmark/pilot.

The existing report `p2_strict_numeric_validation_production_lineage_v1.md` was not opened, changed, renamed, or overwritten. The new v2 target did not exist at the beginning of this audit.

## 3. M2-B validator implementation identity

### Current worktree implementation

In the current worktree, [io_utils.py](../../../../../../src/schememmatch/io_utils.py) defines:

- `NumericTokenValidationError` at lines 20-32, carrying the field name and malformed/non-finite counts.
- `strict_numeric_series()` at lines 35-67. It preserves actual nulls and exact empty strings as missing, rejects malformed nonempty tokens and booleans, checks parsed values for finiteness, and raises instead of allowing invalid components to be summed.
- `iter_csv_chunks()` at lines 138 onward, with global or selected-column token-preservation options so selected nonempty strings can reach the validator without broad NA inference erasing them first.

The validator still uses `pd.to_numeric(..., errors="coerce")` internally at line 53 as a classification step. It compares coercion results with the original missing mask and raises for malformed nonmissing values; this current helper is not itself a silent-coercion path.

### Current aggregation wiring

In the current worktree, `aggregation.py` imports `strict_numeric_series` at lines 38-43. Direct calls appear in `aggregate_l5()` (144-145), `aggregate_l6()` (200-201), `aggregate_l7()` (251-252), `aggregate_l8()` (342-345), `aggregate_l9()` (418-420), `aggregate_l10()` (508-509), `aggregate_l11()` (635-639), `aggregate_l12()` (747-749), `aggregate_l15()` (852), and `derive_l2_features()` (900-909).

The current `scripts/execute_aggregations.py` imports the helper at lines 62-67. If Phase A's L2 base is rebuilt, `phase_a_l2_to_parquet()` preserves and validates `b2i204`, `b2i220`, and `b2i215` before writing at lines 87-107. If Phase D invokes an aggregator, the current aggregator implementations call the helper before numeric grouping/summing. This is **source-code evidence of current rebuild behavior**, not evidence of historical execution.

### Committed-source comparison

`git show HEAD:src/schememmatch/aggregation.py` contains the older `pd.to_numeric(..., errors="coerce")` conversions at the corresponding aggregation locations and no `strict_numeric_series` calls. `git show HEAD:src/schememmatch/io_utils.py` contains no `strict_numeric_series` definition. `git show HEAD:scripts/execute_aggregations.py` does not import the validator or preserve the selected L2 tokens before coercion.

The current `io_utils.py`, `aggregation.py`, and `scripts/execute_aggregations.py` are modified tracked files. `tests/test_strict_numeric_tokens.py` and the M2-B report are untracked. `git log --follow` for those tracked source paths identifies the initial source commit `32ba039e46377976e59092a7f0764917dd87cb74` (2026-11-14); it does not record the current M2-B edits as a committed revision. Current HEAD is `ff3c0fa455ef82cc821d4e6da31024228e65464b` (2026-11-18, “Add bounded P2-BENCH process telemetry”).

**Classification:** the claim that committed HEAD contains M2-B is **CONTRADICTED** by the checked-in source. The claim that the current worktree has M2-B parser-to-aggregator calls is **PROVEN from current source**. Neither establishes which source bytes a historical process executed.

## 4. M2-B synthetic test evidence

The existing `tests/test_strict_numeric_tokens.py` imports `io_utils` and uses fabricated Series plus temporary CSV files. It covers valid numbers, blanks/nulls, malformed/whitespace/non-finite/boolean tokens, component-sum fail-closed behavior, and CSV token preservation. It does not invoke `execute_aggregations.main()`, `phase_a_l2_to_parquet()`, or production `aggregate_l*()` functions against real data.

The existing M2-B report `reports/general_clustering/stage4b_phase2/p2_bench/p2_strict_numeric_token_validation_v1.md` records 18 passing tests and says the project-data-backed aggregation contract suite was not run. That is historical report evidence; this M2-F audit did not run those tests. The M2-B report does not record an immutable source digest or committed revision for the implementation against which the synthetic test result was produced.

**Classification:** isolated validator correctness has synthetic evidence, but historical test execution is **PARTIALLY PROVEN** by the report and test source. Production-path execution with that exact implementation is **NOT PROVEN**.

## 5. Production parser and aggregation lineage

The documented Stage 2 run report, `reports/integration/stage2_aggregation_run.md`, records an aggregation run at **2026-11-08 22:37:33 local**. Its Phase D table marks L5, L6, L7, L8, L9, L10, L11, L12, and L15 as `cached=False`. It therefore documents that the report's initial run generated those Phase D aggregate outputs rather than reusing Phase D caches at that time.

The same report contains a post-run amendment dated 2026-11-08 stating that the L8 aggregate and master were patched in place after the run. The report does not supply before/after hashes for those patched outputs or bind the patch to a source revision/parser identity. It records no run ID, command/configuration digest, Git revision, dirty-worktree state, parser version, validation result, or immutable source bundle.

Stage 2.1 reports dated 2026-11-09 describe separate L8/L11 correction outputs under `data/stage2_1/` and state that the accepted Stage 2 interim artifacts were preserved. Stage 2.2 reports dated 2026-11-09 describe an L11-only extension and promotion of the Stage 2.2 master. These reports do not identify an M2-B parser revision, parser digest, strict-token validation result, or per-stage execution identity. Their documented correction and promotion checks do not attest to strict raw-token validation of the retained upstream aggregates.

The source files historically used for the 2026-11-08/09 runs are not identified by the reports. The fact that current HEAD has permissive conversions is relevant evidence, but HEAD was committed on 2026-11-18 and is not a historical run identity. Conversely, current worktree code cannot be projected backward onto the earlier runs.

**Classification:** historical production use of M2-B is **NOT PROVEN**. The current source is not an adequate substitute for a historical execution record.

## 6. `_skip_if_exists()` and cache behavior across Phases A-E

`_skip_if_exists()` at `scripts/execute_aggregations.py:79-80` returns true when a path exists and has nonzero size. It checks no manifest, checksum, parser identity, validation result, schema version, or input identity.

| Driver phase/output | Current behavior on cache hit | M2-B implication |
|---|---|---|
| A: `l2_base.parquet` (`phase_a_l2_to_parquet`, lines 87-107) | Returns before reading raw L2 tokens. | Bypasses the current token-preserving ingestion and strict validation of the three selected L2 code/year fields. |
| A: `l2_derived.parquet` (`phase_a_l2_derived`, lines 110-122) | Returns before calling `derive_l2_features()`. | Bypasses current derivation-time checks. On a miss, it reads `l2_base.parquet`; if that cache was created by older permissive ingestion, lexical tokens already collapsed to missing cannot be recovered by validating the Parquet values. |
| B: `l3_base.parquet` (`phase_b_l3`, lines 129-140) | Returns before `load_l3()`. | No M2-B strict numeric parser is used by `load_l3()` in current source; the cache still has no general provenance validation. |
| C: `l6_orphan_rows.parquet` (`phase_c_orphans`, lines 147-168) | Reads only Parquet metadata for the row count and returns. | This is an orphan-row preservation output, not the L6 feature aggregate. Its rebuild path copies orphan rows and does not call the strict numeric parser; cache reuse is not parser revalidation. |
| D: per-table aggregates (`phase_d_aggregates`, lines 188-220) | Reads Parquet metadata for row/column counts, sets `cached=True`, and continues without calling the aggregator. | Directly bypasses `aggregate_l*()` and all strict field parsing for that output. On a miss, current aggregator code calls the helper. |
| E: `master_establishment.parquet` (`phase_e_master`, lines 257 onward) | Loads and returns the existing master. | Does not rebuild from or validate the upstream aggregate files. The master inherits their historical validation status, which the cache path does not establish. |

The run report's `cached=False` values establish only the reported initial Phase D disposition. The report does not provide equivalent cache dispositions for every Phase A/B/C/E output. The subsequent in-place L8/master patch is a further change after the reported run. No record demonstrates that any existing cache was later revalidated using M2-B.

**Classification:** existence-only cache bypass in current source is **PROVEN**. Whether each historical cached artifact was subsequently revalidated with M2-B is **NOT PROVEN**.

## 7. Historical execution and artifact provenance

### What the existing records establish

- `stage2_aggregation_run.md` records the Stage 2 run date, row/column aggregates, Phase D cache flags, and a later L8/master in-place patch. It contains no input/output SHA values or source identity for the run.
- `stage2_1_correction_report.md` documents a separate correction rebuild on 2026-11-09 to `data/stage2_1/`, with Stage 2 artifacts preserved. It does not bind those outputs to M2-B.
- `stage2_2_correction_report.md` documents a 2026-11-09 L11 extension. `stage2_2_promotion_report.md` records SHA-256 values for the Stage 2.2 candidate/master promotion, including `6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4` for the promoted Stage 2.2 master. The matching `data/archive/stage2_2_promotion_hashes.json` records the same promotion values. This is artifact-promotion integrity evidence; it contains no parser/source identity or numeric-validation attestation.
- `scripts/experiments/general_clustering/build_numerical_matrices.py` declares `MASTER` at line 36 and `MASTER_SHA` at line 45, and checks the master hash at lines 162-164. `reports/general_clustering/stage1b_matrix_preparation_v1.md` documents the master hash prefix and CORE6 output. The M2-D report records a direct CORE6 Discovery matrix SHA-256 of `3b6279775b7962702add993e88fcb87587b1c03afdadcda32ba48156a518205b` and reports exact numerical/order agreement with P2-DV v2. These reports partially link the Stage 2.2 master, CORE6 matrix, and P2-DV representation by checksums and comparisons.

### What those records do not establish

The promotion hash chain starts at a master artifact, not at the individual Phase A/D input and aggregate outputs. No per-aggregate SHA-256 inventory or run manifest links L5/L6/etc. to the Stage 2.2 master. The CORE6 reports do not identify the parser/aggregator revision or an M2-B validation run that produced or revalidated those aggregates. The Stage 1B and M2-D evidence therefore cannot prove the numeric tokens were valid before aggregation.

This audit did not recompute hashes from any Parquet or raw input. It read only the existing promotion hash metadata and documentation, as authorized. A recorded SHA-256 binds bytes only when the bytes are independently checked against it; it does not prove semantic correctness or parser execution.

**Classification:** master promotion identity is **PARTIALLY PROVEN** by contemporaneous report/hash metadata. Master-to-CORE6-to-P2-DV artifact lineage is **PARTIALLY PROVEN** by source declarations and recorded checksum/alignment evidence. Strict numeric-validation provenance along those edges is **NOT PROVEN**.

## 8. Evidence classification register

| Claim | Classification | Evidence and limitation |
|---|---|---|
| The current worktree contains a strict numeric parser with fail-closed checks. | **PROVEN** | `io_utils.py:20-67`; source inspection only. |
| Current aggregator rebuild functions call the strict parser for selected numeric/code fields. | **PROVEN** | `aggregation.py` call sites listed in Section 3; static source evidence, not execution evidence. |
| M2-B synthetic tests passed. | **PARTIALLY PROVEN** | Test source is synthetic; the M2-B report records 18 passed. This audit did not rerun tests and the report does not bind results to an immutable source digest. |
| Current committed HEAD contains M2-B strict validation. | **CONTRADICTED** | `git show HEAD` shows older `pd.to_numeric(..., errors="coerce")` calls and no strict parser; M2-B changes are uncommitted worktree changes. |
| The 2026-11-08 Stage 2 run used the M2-B validator. | **NOT PROVEN** | Report has a date and Phase D cache flags, but no source revision, parser identity, run ID, source digest, or validation attestation. |
| Stage 2.1/2.2 outputs were revalidated with M2-B. | **NOT PROVEN** | Reports document targeted builds/tests and promotion, but no M2-B validator execution or parser identity. |
| Existing cached Phase A-E outputs are validated cache hits under M2-B. | **NOT PROVEN** | Current code's existence-only skip path does not validate their source, checksums, or parser lineage; no historical attestation found. |
| The Stage 2.2 master was promoted byte-identically from its candidate per recorded evidence. | **PARTIALLY PROVEN** | Promotion report and hash JSON record matching candidate/temp/canonical SHA-256 values; this audit did not rehash the Parquet bytes or authenticate the report. |
| The recorded CORE6 matrix and P2-DV v2 representation are downstream-aligned. | **PARTIALLY PROVEN** | M2-D records direct hash and exact alignment checks; those checks are prior audit evidence, not rerun here, and do not establish upstream strict parsing. |
| Stage 1B discrepancy is resolved by M2-F evidence. | **NOT PROVEN / separate scope** | This audit does not investigate or resolve the separate Stage 1B full-master-loading discrepancy. It remains a separate review item. |

## 9. Stage 1B discrepancy (separate finding)

The previously identified Stage 1B full-master-loading discrepancy is not part of the strict numeric-token lineage conclusion. It is not reassessed or repaired here. Establishing or failing to establish M2-B production validation does not resolve that separate Stage 1B issue.

## 10. Exact missing evidence required to close M2-F

1. A production run record identifying the exact `execute_aggregations.py`, `aggregation.py`, and `io_utils.py` source revision or immutable source digest used for the run, including dirty/untracked state.
2. A parser/policy identity and validation result bound to the exact L2, Phase D aggregate, and master output checksums.
3. Per-stage run IDs, input/output artifact hashes, cache dispositions, and explicit proof that a cache hit was either created under the same validator identity or revalidated against it.
4. A patch/repair record for the historical L8/master in-place patch that binds original and resulting hashes, procedure/source identity, and post-patch validation.
5. A lineage record linking the validated aggregate hashes through the promoted master hash to the exact CORE6 matrix and P2-DV representation hashes.

No historical rebuild, raw-token inspection, or revalidation was performed to manufacture these records.

## 11. Git history and worktree evidence

- Initial branch: `master`.
- Initial HEAD: `ff3c0fa455ef82cc821d4e6da31024228e65464b`, 2026-11-18 (`Add bounded P2-BENCH process telemetry`).
- Relevant source path history: `git log --follow` returned the initial source commit `32ba039e46377976e59092a7f0764917dd87cb74` (2026-11-14) for `io_utils.py`, `aggregation.py`, and `scripts/execute_aggregations.py`; no later committed M2-B change is recorded.
- At audit start, the three source files above were tracked modifications; `tests/test_strict_numeric_tokens.py` and the M2-B report were pre-existing untracked paths.
- The original v1 M2-F report was present but was not opened or changed.

The only new path from this audit is this v2 report. Existing tracked modifications and untracked files remain untouched. No files were staged or committed.

## 12. Read-only methods and verification

Commands/methods used:

- `git branch --show-current`, `git rev-parse HEAD`, `git status --short`, `git log --follow`, `git show HEAD:<source path>`, and `git diff HEAD --` for the three aggregation source files.
- `rg -n`/`rg -n -C` for parser calls, skip guards, phase control flow, report metadata, and lineage/hash declarations.
- `Get-Content` for source files, synthetic test source, M2-B report, Stage 2/2.1/2.2 reports, Stage 1B documentation, and M2-D evidence.
- `Get-Item`/`Test-Path` for report and checksum-metadata file metadata; the named promotion hash JSON was read as metadata only.

No test, project script, validator, aggregation, matrix builder, or pipeline command was run. No raw input, master, intermediate, CORE6 matrix, Validation/Holdout artifact, or sample-position artifact was opened. The existing v1 M2-F report was not opened.

## 13. Overall M2-F status and implications

**`M2-F OPEN — strict-validation production lineage not established`.**

Current source wiring is an improvement for future cache misses, and synthetic tests provide unit-level evidence. Existing production artifacts were created or corrected under historical executions that lack source/parser identity and per-stage cache-validation attestations. Because the current driver can accept nonempty cached artifacts without validation, the present source implementation cannot retroactively certify them. The strict numeric-validation lineage blocker remains open for P2-BENCH input provenance; this conclusion neither assesses overall P2-BENCH readiness nor authorizes P2-PILOT.

## 14. Final boundary confirmation

No raw ASUSE data, master or intermediate dataset contents, CORE6 matrix contents, Validation/Holdout data, combined split assignments, or sample-position artifact were accessed. No aggregation, validation, preprocessing, matrix-building, gamma calculation, estimator operation, worker, runner, benchmark, or pilot was executed. No source, test, configuration, existing report, dependency, or production artifact was changed. Only this new v2 report was created. Nothing was staged or committed.
