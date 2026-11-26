# P2-DV v2 Discovery Data-Quality Audit v1

## 1. Executive Summary

The published Discovery mixed representation has **463,255 rows and 11 features**. Its file checksum matches the v2 manifest. The observed feature order and dtypes match the declared P2-REP contract: six `float64` numerical columns followed by five object/string categorical columns. The audit found **0 missing or infinite numeric values**, **0 invalid categorical values**, and **0 categories outside the checksum-verified Discovery mapping**. All five published categorical distributions matched independent recomputation exactly (counts exact; percentage tolerance `1e-10` percentage points).

The Discovery key sidecar contains 463,255 unique, non-empty string keys in the documented four-component U+001F format. Its ordered key sequence exactly matches the key sequence in the Discovery categorical extract. Each categorical feature also matched row-for-row between that extract and the mixed representation. Since the mixed representation has no key column and the approved numerical input matrix was not opened, exact numeric-row-to-key correspondence is **PARTIAL**, not independently demonstrated here. Membership of those keys in the authoritative Discovery split is also declared by the manifest but was not independently corroborated against the upstream split/matrix.

No numerical feature was constant or met the stated near-constant diagnostic. No numerical pair reached absolute Pearson or Spearman correlation `0.80`; the largest was OPEX/GVA (`r=0.7401` Pearson, `rho=0.7543` Spearman). Categorical associations were moderate in several pairs. These are diagnostic observations only; they do not recommend feature removal or category pooling.

**Overall audit status: PARTIAL.** The checksums and artifact-level schema/value/distribution checks passed. Upstream Discovery membership, exact numeric-to-key alignment, and whether the representation was produced after M2-B strict numeric-token validation remain unverified. This is a data-quality audit, not model/pilot authorization.

## 2. Scope and Safety Confirmation

Inspected only the v2 representation manifest, Discovery mixed/categorical/key artifacts, Discovery category mapping and Discovery distribution report, plus the builder/schema source needed to resolve paths and the representation contract. Calculations were limited to aggregate Discovery statistics and row-alignment comparisons. No individual establishment key or row was printed or placed in this report.

Validation and Holdout artifacts were not opened. No sample-position artifact was read, generated or reused. No gamma or estimator parameter was calculated. No model was fitted or predicted, and no runner or worker was launched.

## 3. Repository State Preservation

- HEAD at audit start: `ff3c0fa`.
- The audit report path did not exist at the start.
- The worktree already contained modifications to `scripts/execute_aggregations.py`, `src/schememmatch/aggregation.py`, `src/schememmatch/io_utils.py`, `src/schememmatch/process_telemetry.py`, and `tests/general_clustering/test_p2_bench_process_telemetry.py`, as well as numerous untracked user files and artifacts.
- No pre-existing file was modified, deleted, staged, committed, reset or cleaned. This report is the only file created by this task.

## 4. Artifact Inventory and Provenance

The manifest's output hash keys are relative to the v2 data/report output roots. The committed builder configuration declares those roots as `data/processed/general_clustering/stage4b_phase2/p2_dv/v2` and `reports/general_clustering/stage4b_phase2/p2_dv/v2`.

| Authorized Discovery artifact | Resolved path | Size (bytes) | Manifest SHA-256 match |
|---|---|---:|---|
| Mixed representation | `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_mixed_v2.parquet` | 6,191,992 | PASS |
| Categorical extract | `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_categorical_v2.parquet` | 1,339,875 | PASS |
| Key sidecar | `data/processed/general_clustering/stage4b_phase2/p2_dv/v2/discovery_keys_v2.parquet` | 1,025,731 | PASS |
| Category mapping | `reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_category_mapping_v2.json` | 1,723 | PASS |
| Categorical distributions | `reports/general_clustering/stage4b_phase2/p2_dv/v2/discovery_categorical_distributions_v2.csv` | 2,111 | PASS |

The manifest also names Validation artifacts, but none were opened or hashed during this Discovery-only audit.

## 5. Manifest and Checksum Verification

| Check | Expected / declared | Actual | Status |
|---|---|---|---|
| Manifest ID | `stage4b_p2_dv_representation_v2` | Same | PASS |
| Output version | `v2` | Same | PASS |
| Manifest status | `validated` | Same | PASS (manifest declaration) |
| Discovery row count | 463,255 | 463,255 mixed, categorical and keys | PASS |
| Mixed artifact SHA-256 | `91f8e743b26afed283e80bd1b3a5f36832596196c74e7806d77cedde1b768d03` | Same | PASS |
| Categorical artifact SHA-256 | `6dbe590c9857d26f6d5ef88e94c89b3720d622091c209e314946bfce08c4a65d` | Same | PASS |
| Key sidecar SHA-256 | `0bd166dbf40b58f5de5f215a0a06b82cbfd6cb067a0fde220e0612842c1de156` | Same | PASS |
| Mapping SHA-256 | `16151e6776a56af25421a0b3eac0a4ab2e8ab540142a82a6f6ee346090866668` | Same | PASS |
| Discovery distribution SHA-256 | `c04b143b57f5a5dd2f876818d6206c92cae2e25dd64564616c103254575c8219` | Same | PASS |
| Mapping fit split | `DISCOVERY` | `DISCOVERY` | PASS (mapping declaration) |
| Gamma/model fit | `false` | `false` | PASS (manifest declaration; no estimator was run in this audit) |

The manifest declares a Discovery CORE6 input with 463,255 rows and SHA-256 `3b6279775b7962702add993e88fcb87587b1c03afdadcda32ba48156a518205b`. That input matrix was not opened. Its row count and checksum are therefore verified only as manifest metadata, not independently recomputed in this audit.

## 6. Schema and Data-Type Validation

The actual mixed Parquet contains exactly 463,255 rows and the following exact 11-column order; no extra model feature or key column is present.

| Position | Feature | Actual dtype | Expected role | Result |
|---:|---|---|---|---|
| 0 | `receipts_component_sum_rs__scaled` | `float64` | numerical | PASS |
| 1 | `employment_total_headcount__scaled` | `float64` | numerical | PASS |
| 2 | `tenure_under_current_owner_at_location__scaled` | `float64` | numerical | PASS |
| 3 | `opex_total_rs__scaled` | `float64` | numerical | PASS |
| 4 | `gross_value_added_market_rs__scaled` | `float64` | numerical | PASS |
| 5 | `fixed_assets_owned_market_value_rs__scaled` | `float64` | numerical | PASS |
| 6 | `ownership_form` | `object` (string values) | nominal categorical | PASS |
| 7 | `nic_section` | `object` (string values) | nominal categorical | PASS |
| 8 | `b2i227` | `object` (string values) | nominal categorical | PASS |
| 9 | `b2i222` | `object` (string values) | nominal categorical | PASS |
| 10 | `b2i223` | `object` (string values) | nominal categorical | PASS |

Categorical positions are `[6, 7, 8, 9, 10]`, matching the manifest and committed representation contract. Numerical columns had **0 missing**, **0 positive/negative infinity**, and **0 other non-finite values** apiece. All categorical columns had **0 missing**, **0 non-string non-null**, **0 empty string**, and **0 whitespace-only** entries. No coercion or repair was performed.

## 7. Numerical Data Quality

Summary statistics are computed from the published scaled values. Standard deviation is sample standard deviation (`ddof=1`). Quantiles are empirical pandas quantiles. Zero prevalence refers to exact zero in the *scaled* representation; because the declared scaler is median/IQR RobustScaler, zero is the centered median value and should not be interpreted as a raw measurement of zero.

| Feature | Distinct | Min | Max | Mean | SD | Median | Q01 | Q05 | Q25 | Q75 | Q95 | Q99 | IQR | Zero count (prevalence) | Missing / non-finite |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| receipts | 65,205 | -4.185747 | 6.388107 | -0.119028 | 1.143803 | 0 | -4.185747 | -1.587732 | -0.497940 | 0.502060 | 1.261758 | 1.936781 | 1.000000 | 3,581 (0.7730%) | 0 / 0 |
| employment | 153 | 0 | 17.171005 | 0.615212 | 1.088864 | 0 | 0 | 0 | 0 | 1.000000 | 2.709511 | 5.128534 | 1.000000 | 295,621 (63.8139%) | 0 / 0 |
| tenure | 84 | -1.647877 | 4.972993 | 0.097049 | 0.802398 | 0 | -1.647877 | -1.025038 | -0.402199 | 0.597801 | 1.527991 | 2.291303 | 1.000000 | 32,125 (6.9346%) | 0 / 0 |
| operating expenses | 33,397 | -3.445625 | 5.871804 | -0.031537 | 0.794134 | 0 | -2.016531 | -1.393217 | -0.521130 | 0.478870 | 1.157079 | 1.947585 | 1.000000 | 109 (0.0235%) | 0 / 0 |
| market GVA | 69,700 | -18.237224 | 9.651439 | -0.006814 | 0.918756 | 0 | -2.080073 | -1.433007 | -0.529395 | 0.470604 | 1.430080 | 2.465399 | 1.000000 | 74 (0.0160%) | 0 / 0 |
| owned market assets | 76,722 | -6.011883 | 6.054007 | 0.007576 | 0.865519 | 0 | -2.356779 | -1.447538 | -0.479081 | 0.520920 | 1.429759 | 2.175101 | 1.000000 | 178 (0.0384%) | 0 / 0 |

The negative scaled values, including negative tenure values, are compatible with the manifest's declared nonlinear transformation followed by median/IQR centering; they are not evidence of negative raw tenure. The representation-level audit does not independently validate those transformations against raw source measurements.

## 8. Categorical Data Quality

The observed vocabulary matched the checksummed Discovery mapping exactly: ownership form 6/6 categories; NIC section 15/15; each binary field 2/2. Every category below 0.1% prevalence is shown below. All other observed categories and counts are listed for reproducibility.

| Feature | Category | Count | Prevalence |
|---|---|---:|---:|
| ownership_form | PROPRIETARY | 454,352 | 98.0782% |
| ownership_form | SOCIETY_TRUST_ASSOCIATION | 4,118 | 0.8889% |
| ownership_form | PARTNERSHIP_OTHER_HOUSEHOLDS | 2,905 | 0.6271% |
| ownership_form | PARTNERSHIP_SAME_HOUSEHOLD | 1,400 | 0.3022% |
| ownership_form | COOPERATIVE | 469 | 0.1012% |
| ownership_form | OTHER | 11 | 0.0024% |
| nic_section | G — Wholesale and retail trade; repair of motor vehicles | 118,953 | 25.6777% |
| nic_section | C — Manufacturing | 118,448 | 25.5686% |
| nic_section | H — Transportation and storage | 43,497 | 9.3894% |
| nic_section | S — Other service activities | 42,007 | 9.0678% |
| nic_section | I — Accommodation and food service activities | 41,260 | 8.9065% |
| nic_section | L — Real estate activities | 36,751 | 7.9332% |
| nic_section | P — Education | 18,868 | 4.0729% |
| nic_section | N — Administrative and support service activities | 17,417 | 3.7597% |
| nic_section | Q — Human health and social work activities | 11,430 | 2.4673% |
| nic_section | M — Professional, scientific and technical activities | 4,739 | 1.0230% |
| nic_section | J — Information and communication | 3,929 | 0.8481% |
| nic_section | R — Arts, entertainment and recreation | 3,852 | 0.8315% |
| nic_section | E — Water supply; sewerage, waste management & remediation | 2,061 | 0.4449% |
| nic_section | A — Agriculture, forestry and fishing | 26 | 0.0056% |
| nic_section | D — Electricity, gas, steam and air conditioning supply | 17 | 0.0037% |
| b2i227 | 2 — No | 273,819 | 59.1076% |
| b2i227 | 1 — Yes | 189,436 | 40.8924% |
| b2i222 | 2 — No | 428,229 | 92.4392% |
| b2i222 | 1 — Yes | 35,026 | 7.5608% |
| b2i223 | 2 — No | 242,744 | 52.3997% |
| b2i223 | 1 — Yes | 220,511 | 47.6003% |

The low-prevalence diagnostic threshold is `<0.1%`; it flags ownership `OTHER` and NIC sections A and D. The dominant-category diagnostic is `>=95%`; it flags `PROPRIETARY` (98.08%). The `2 — No` category for `b2i222` is also prevalent (92.44%) but is below this diagnostic threshold and is not flagged. No categorical feature is constant. These observed imbalances are descriptive and do not authorize pooling or recoding.

## 9. Key Uniqueness and Alignment

| Check | Actual result | Status |
|---|---:|---|
| Key sidecar columns | exactly `establishment_key` | PASS |
| Key dtype | `object`, every non-null value is a string | PASS |
| Key rows / non-null / non-empty | 463,255 / 0 null / 0 empty or whitespace | PASS |
| Unique keys | 463,255 | PASS |
| Duplicate entries / rows in duplicate groups | 0 / 0 | PASS |
| Four non-empty components separated by U+001F | 0 format violations | PASS |
| Key sidecar sequence vs categorical extract key sequence | exact equality | PASS |
| Each of five categorical columns: extract vs mixed, same row position | 0 mismatches per column | PASS |
| Direct numerical matrix row-to-key comparison | not performed; mixed artifact has no key and upstream numerical input was not opened | PARTIAL |

No key values or key-derived hashes are included in this report. The key and categorical checks establish the sidecar-to-categorical-extract ordering and the categorical-extract-to-mixed categorical ordering. They do not independently prove which key corresponds to each numerical row, nor do they independently establish that these keys are the authoritative Discovery membership list.

## 10. Constant and Near-Constant Features

Near-constant numeric diagnostic: a nonconstant feature is flagged if one exact stored value occurs in at least 99% of rows. This conservative threshold is a screening flag, not a universal statistical definition or a feature-removal rule. Zero-IQR is reported separately.

| Feature | Constant | Near-constant (>=99% one exact value) | IQR | Zero-IQR |
|---|---:|---:|---:|---:|
| receipts | No | No | 1.0000 | No |
| employment | No | No | 1.0000 | No |
| tenure | No | No | 1.0000 | No |
| operating expenses | No | No | 1.0000 | No |
| market GVA | No | No | 1.0000 | No |
| owned market assets | No | No | 1.0000 | No |

No categorical feature is constant. Categorical low-prevalence categories and dominant values are quantified in Section 8.

## 11. Distribution and Feature Redundancy

The published Discovery categorical distribution CSV has 27 rows, covering all categories observed in the five features. Independent recomputation from the mixed Parquet found **0 missing or unexpected category rows, 0 count mismatches, and 0 percentage mismatches** using tolerance `1e-10` percentage points. Each feature's published and recomputed count total was 463,255. The published percentages use the Discovery row count as denominator.

Numerical correlation threshold: absolute correlation `>=0.80` is flagged for review only; it is not an automatic removal rule.

| Pair | Pearson | Spearman |
|---|---:|---:|
| operating expenses × market GVA | 0.7401 | 0.7543 |
| receipts × market GVA | 0.4885 | 0.7284 |
| receipts × operating expenses | 0.4335 | 0.6759 |
| employment × market GVA | 0.6654 | 0.6037 |
| employment × operating expenses | 0.6052 | 0.5851 |

No pair among the six numerical features met `|r| >= 0.80` for either method. The maximum Pearson correlation was 0.7401 and the maximum Spearman correlation was 0.7543, both for operating expenses and market GVA. Matrices were computed over all 463,255 rows with no missing values.

Pearson matrix:

| | Receipts | Employment | Tenure | OPEX | GVA | Assets |
|---|---:|---:|---:|---:|---:|---:|
| Receipts | 1.0000 | 0.3694 | -0.0016 | 0.4335 | 0.4885 | 0.2109 |
| Employment | 0.3694 | 1.0000 | 0.0806 | 0.6052 | 0.6654 | 0.3631 |
| Tenure | -0.0016 | 0.0806 | 1.0000 | 0.0379 | 0.1117 | 0.0412 |
| OPEX | 0.4335 | 0.6052 | 0.0379 | 1.0000 | 0.7401 | 0.2383 |
| GVA | 0.4885 | 0.6654 | 0.1117 | 0.7401 | 1.0000 | 0.3605 |
| Assets | 0.2109 | 0.3631 | 0.0412 | 0.2383 | 0.3605 | 1.0000 |

Spearman matrix:

| | Receipts | Employment | Tenure | OPEX | GVA | Assets |
|---|---:|---:|---:|---:|---:|---:|
| Receipts | 1.0000 | 0.5459 | 0.0443 | 0.6759 | 0.7284 | 0.2142 |
| Employment | 0.5459 | 1.0000 | 0.0568 | 0.5851 | 0.6037 | 0.2475 |
| Tenure | 0.0443 | 0.0568 | 1.0000 | 0.0287 | 0.1035 | 0.0425 |
| OPEX | 0.6759 | 0.5851 | 0.0287 | 1.0000 | 0.7543 | 0.1530 |
| GVA | 0.7284 | 0.6037 | 0.1035 | 0.7543 | 1.0000 | 0.3031 |
| Assets | 0.2142 | 0.2475 | 0.0425 | 0.1530 | 0.3031 | 1.0000 |

For categorical pairs, bias-corrected Cramér's V was calculated from contingency counts:

| Pair | Cramér's V |
|---|---:|
| ownership_form × nic_section | 0.1381 |
| ownership_form × b2i227 | 0.1315 |
| ownership_form × b2i222 | 0.2478 |
| ownership_form × b2i223 | 0.0818 |
| nic_section × b2i227 | 0.4379 |
| nic_section × b2i222 | 0.4490 |
| nic_section × b2i223 | 0.2506 |
| b2i227 × b2i222 | 0.2551 |
| b2i227 × b2i223 | 0.3038 |
| b2i222 × b2i223 | 0.2975 |

These are descriptive associations, not evidence of redundancy by themselves.

For mixed numeric/categorical pairs, correlation ratio eta was computed as the square root of between-category sum of squares divided by total sum of squares:

| Categorical feature | Receipts | Employment | Tenure | OPEX | GVA | Assets |
|---|---:|---:|---:|---:|---:|---:|
| ownership_form | 0.0685 | 0.3556 | 0.0895 | 0.2105 | 0.2315 | 0.1731 |
| nic_section | 0.6968 | 0.3056 | 0.1034 | 0.4826 | 0.3169 | 0.3339 |
| b2i227 | 0.3082 | 0.3152 | 0.0267 | 0.4135 | 0.4591 | 0.2786 |
| b2i222 | 0.1677 | 0.4080 | 0.0008 | 0.3452 | 0.3635 | 0.2682 |
| b2i223 | 0.2416 | 0.2676 | 0.0422 | 0.3959 | 0.3703 | 0.2105 |

Eta is asymmetric in interpretation (categorical grouping of a numeric outcome), does not imply causation, and may reflect genuine sector/business-scale structure. Receipts, operating expenses, GVA, employment and assets can encode related scale dimensions; computer/internet-related indicators can also associate. No feature was removed, transformed or recoded.

## 12. Discovery Population Evidence

| Evidence | Result | Status |
|---|---|---|
| Manifest split declaration | `authorized_splits.DISCOVERY`, expected and declared actual 463,255 | PASS as metadata declaration |
| Mapping fit split | `DISCOVERY` | PASS as mapping declaration |
| Actual mixed/categorical/key row count | 463,255 each | PASS |
| Key uniqueness and format | all 463,255 unique and four-part U+001F format | PASS for artifact integrity |
| Membership against authoritative Discovery split/input keys | upstream matrix/split evidence not opened | NOT VERIFIABLE |
| Eligible-population definition | not specified in sufficient detail in the v2 manifest | PARTIAL |

The checksummed files and declarations are consistent with a Discovery representation. A self-contained artifact manifest plus a unique sidecar is not independent proof that the keys belong to the intended split. The manifest's source input matrix path, row count, and SHA-256 are declarations; this audit did not recalculate that input hash or compare its key sequence.

## 13. M2-B Strict Numeric Validation Lineage

The v2 manifest identifies parser implementation `p2_dv_strict_byte_csv_record_width_v1`, records strict header-derived CSV record-width validation, and declares exact numeric equality to approved numerical input columns during representation construction. It does not identify the M2-B strict numeric-token validator, its source revision, an upstream aggregation run ID, or an attested validation result for the raw numeric source tokens.

The current worktree has M2-B-related uncommitted changes in `io_utils.py`, `aggregation.py`, and `execute_aggregations.py`; those current files do not establish which code produced the already-published matrix or v2 representation. No upstream artifacts were rebuilt or opened for this audit. Therefore, whether the v2 representation was produced after M2-B and whether its lineage includes that validator are **NOT VERIFIABLE**. Finite values in the final matrix do not prove that every raw source token was valid; malformed components may have been lost earlier unless the upstream process is independently shown to have used strict parsing.

## 14. Findings and Severity

| ID | Severity | Finding | Status |
|---|---|---|---|
| DQ-01 | Low | Mixed schema, dtypes, finite numerics, categorical strings and frozen vocabulary all meet the declared representation contract. | PASS |
| DQ-02 | Low | Unique key sidecar matches categorical extract order, and categorical feature sequences match the mixed artifact. | PASS for categorical alignment; PARTIAL for numeric-to-key alignment |
| DQ-03 | Medium | Several categories are below 0.1% prevalence; ownership form is concentrated at 98.08%. | Observed distribution; review for interpretation, no automatic remediation |
| DQ-04 | Medium | Numeric features show moderate scale-related associations; no pair reaches the predeclared 0.80 diagnostic threshold. | PASS as diagnostic; feature design interpretation remains a project decision |
| DQ-05 | High | Discovery membership and exact numerical-row-to-key association are not independently corroborated because the upstream matrix/split evidence was not opened and the mixed artifact contains no keys. | PARTIAL / NOT VERIFIABLE |
| DQ-06 | High | The manifest does not establish that upstream numeric aggregates were produced with M2-B strict token validation. | NOT VERIFIABLE |
| DQ-07 | Low | Mapping and category strings are checksum-consistent and membership-valid; mapping metadata points to an upstream source manifest/code whose content was not part of this audit. | PARTIAL provenance |

## 15. Readiness Assessment

| Area | Status | Basis |
|---|---|---|
| Published mixed artifact checksum and schema | PASS | Actual checksum, rows, columns and dtypes checked |
| Numeric value completeness/finiteness | PASS | All six columns are float64; zero missing and non-finite values |
| Categorical type, non-empty and mapping membership | PASS | All five fields inspected; zero violations |
| Discovery distributions | PASS | Independent counts and percentages match published CSV |
| Sidecar uniqueness and categorical ordering | PASS | 463,255 unique keys; exact key/extract and categorical sequence checks |
| Exact numeric-row/key alignment | PARTIAL | No keys in mixed frame; upstream CORE6 input not opened |
| Authoritative Discovery membership | NOT VERIFIABLE | Manifest declares split; authoritative split/input key set not independently compared |
| M2-B raw-token validation lineage | NOT VERIFIABLE | No producing revision/run attestation in the v2 manifest |
| Overall Discovery representation data-quality readiness | **PARTIAL** | Artifact contents pass core checks, but population/numeric-key and upstream token-lineage evidence remain incomplete |
| Model/pilot authorization | **NOT AUTHORIZED** | This audit grants no fitting or execution permission |

## 16. Limitations

- The manifest was treated as an auditable declaration, not as independent proof of source population membership.
- The numerical CORE6 input matrix was not opened. Its manifest-declared checksum was not independently recomputed, and its key sequence was not compared to the sidecar.
- Raw ASUSE records and upstream aggregation outputs were not read. Consequently, this report cannot determine whether any malformed source token existed or was omitted in an earlier cached aggregation.
- Correlations and associations are unweighted descriptive measures of the published Discovery representation. They are not population-level survey estimates, causal tests, clustering diagnostics, or feature-selection decisions.
- The near-constant threshold is a declared diagnostic convention only.
- PyArrow full-frame pandas reads encountered memory-allocation failures on some attempts. The final Discovery categorical alignment/distribution/association checks used bounded single-threaded Parquet row-group batches. One mixed-only aggregate run completed successfully. The earlier failed attempts are recorded below; they do not count as passed checks.

## 17. Final Boundary Confirmation

Only the authorized Discovery v2 artifacts and related metadata were read. No Validation or Holdout data or keys were accessed. No sample-position artifact was read, generated or reused. No gamma or estimator parameter was calculated. No fitting, prediction, worker, benchmark, pilot execution, artifact rebuild, or publication occurred. No existing worktree content was changed, staged or committed; this report is the only file created by this audit. **P2-PILOT remains unauthorized.**

## Commands and Exit Codes

Commands were run from `D:\Unsupervised`. Inline Python audits were passed through PowerShell here-strings to the existing `.venv_kprototypes` interpreter; no script or intermediate artifact was written.

| Command / operation | Exit/result |
|---|---|
| `git rev-parse --short HEAD; git status --short; Test-Path -LiteralPath 'reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_discovery_data_quality_audit_v1.md'` | 0; HEAD `ff3c0fa`; report absent |
| `Get-Content -Raw reports/general_clustering/stage4b_phase2/p2_dv/v2/p2_dv_representation_manifest_v2.json` | 0 |
| Builder/schema path inspection with `rg` and `Get-ChildItem` on the two v2 output directories | 0 |
| `Get-FileHash -Algorithm SHA256` for Discovery mixed, categorical, key, mapping and distribution artifacts | 0; all matched manifest hashes |
| `Get-Content -Raw` for Discovery mapping and `mixed_representation.py` contract | 0 |
| Constrained Python `ParquetFile(...).metadata.num_rows` for Discovery mixed | 0; 463,255 rows |
| Constrained Python pandas mixed read for row/column/dtype metadata | 0; 463,255 × 11; expected dtypes |
| Constrained Python mixed aggregate summary, categorical counts, numeric descriptive statistics and Pearson/Spearman matrices | 0; results in Sections 6–11 |
| Constrained Python Discovery key-sidecar and categorical-extract key-sequence validation | 0; results in Section 9 |
| Escaped mapping-string inspection for replacement/mojibake characters | 0; no U+FFFD or `â`/`Ã` mojibake sequences in mapping vocabulary |
| Single-threaded `ParquetFile.read_row_group()` on Discovery categorical columns | 0; one row group, 463,255 × 5 |
| Single-threaded bounded-batch Python audit of mixed/categorical row alignment, vocabulary, Cramér's V, eta and distribution CSV | 0; 463,255 rows; exact distribution agreement |
| Initial pandas full-frame read in sandbox | 1; PyArrow `ArrowMemoryError` allocating a 64-byte buffer |
| Initial `iter_batches()` probe in sandbox | 1; PyArrow `ArrowMemoryError` allocating 65,536 bytes |
| One combined full-frame analysis attempt | 1; no diagnostic output; not counted as evidence |
| First mixed aggregate output serialization attempt | 1; JSON serializer rejected a NumPy boolean after computation; JSON-safe rerun completed with exit 0 |
| Initial elevated pandas read including both mixed and categorical frames | 1; PyArrow allocation failure; replaced by bounded row-group streaming |
| Initial categorical pandas read via dataset path | 1; PyArrow dataset initialization allocation failure; constrained row-group read succeeded |

No test suite or project-building script was run for this audit.
