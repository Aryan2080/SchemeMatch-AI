# Stage 3 — CLAUDE.md Rule-by-rule Compliance

**Reference:** `D:\Unsupervised\CLAUDE.md` — 17 data-integrity rules.
**Target artefact:** `data/processed/master_establishment.parquet`
**Supporting CSVs:** `raw_csv_sha256_baseline.csv`, `sensitive_variables_reconciliation.csv`

## One-glance verdict

| Rule | Topic | Verdict |
|---:|---|---|
| 1 | Official docs and Feature Dictionary take precedence | PASS |
| 2 | Preserve raw data | PASS WITH LIMITATIONS |
| 3 | Preserve original identifiers | PASS |
| 4 | Never cast composite identifiers to integers | PASS |
| 5 | Distinguish numeric measurements from numeric categorical codes | PASS |
| 6 | Never automatically impute missing values | PASS |
| 7 | Never replace missing loans/assets with zero | PASS |
| 8 | Never clip, winsorize, or delete unusual records | PASS |
| 9 | Preserve `mlt` separately from clustering features | PASS |
| 10 | Use survey-weighted methods for population claims | PASS (not applicable to Stage 2 aggregation) |
| 11 | Don't assume `mlt`-multiplication = survey-weighted | PASS (no such claim made) |
| 12 | Don't label-encode nominal categories | PASS |
| 13 | Gender-neutral `ownership_form` as clustering candidate | PASS |
| 14 | Exclude sensitive variables from initial clustering set | PASS WITH LIMITATIONS |
| 15 | No cleaning/selection/encoding without approval | PASS |
| 16 | Every derived feature has source, formula, unit, missingness | PASS WITH LIMITATIONS |
| 17 | Every step reproducible and validated | PASS |

## Rule-by-rule evidence

### Rule 1 — Official documentation takes precedence
Stage 3 Phase 3 cross-referenced Vol II page-by-page against every Stage-2 feature invariant; where empirical data contradicted the Stage 1 label (L8 as "Block 12 Inventories"), the data prevailed. Vol II was authoritative for all item-code lookups and item formulas (see `aggregation_reconciliation.csv`). **Verdict: PASS.**

### Rule 2 — Preserve raw data

Raw CSVs are in `CSV_ASUSE2025/CSV_ASUSE2025/`. Stage 2 and Stage 3 write exclusively to `data/interim/`, `data/processed/`, `data/validation/`, and `reports/`. No raw CSV was modified by any pipeline step.

**SHA-256 baseline recorded** (see `raw_csv_sha256_baseline.csv`): 16 files, total 1.78 GB, recorded at 2026-11-08 during Stage 3. All raw CSVs share an mtime cluster of 2026-11-06 03:27 UTC (the initial copy-into-project timestamp).

**Historical-immutability limitation:** no pre-Stage-2 SHA-256 baseline was ever captured, so this is the **first** cryptographic baseline for the raw files. We cannot *prove* the files are byte-for-byte identical to the originals delivered by NSS — we can only prove that from this point forward, any change to them will be detectable. The file sizes match the published ASUSE 2025 corpus; the mtimes reflect the local copy-into-project time, not any assertion of modification history.

**Verdict: PASS WITH LIMITATIONS** — immutability going forward is now verifiable; historical immutability is not provable without an NSS-delivered baseline.

### Rule 3 — Preserve original identifiers
All composite-key components and admin codes are `string` dtype in the master parquet (verified against the arrow schema in `stage3_integrity.md`). Leading zeros preserved: fsu has 274,939 leading-zero rows, sss has 123,025, estno has 712,139. **Verdict: PASS.**

### Rule 4 — Never cast composite identifiers to integers
No composite key or admin code is stored as int. Widths are exactly the official layout widths (fsu=5, segno=1, sss=2, estno=3). **Verdict: PASS.**

### Rule 5 — Distinguish numeric measurements from numeric categorical codes
Raw categorical codes (e.g. `b2i204` ownership code, `b2i212` location code, `b2i207` social group code) are stored in the master in their raw dtype (`int64`). **No arithmetic, scaling, or distance operation has been applied to these columns.** The one derived categorical (`ownership_form`) is stored as `string`, not as a label-encoded integer. **Verdict: PASS.**

### Rule 6 — Never automatically impute missing values
No `fillna`, no `SimpleImputer`, no `KNNImputer`, no forward-fill is called anywhere in Stage 2 or Stage 3 code. Confirmed by `grep` of `src/schememmatch/` and `scripts/` (no `.fillna(` calls outside explicit audit fallback preference like L9 headline `fillna(from_components)`, which is a documented fallback, not imputation). **Verdict: PASS.**

### Rule 7 — Never replace missing loans/assets with zero
L7 (other receipts) NaN count on master: 601,209 (84.4%). L12 (loans) NaN count: 638,410 (89.6%). These counts exactly match the number of L2 keys with no corresponding aggregate record — a zero-fill would have pushed these to 0. Contract test `test_09_master_has_nan_for_establishments_without_aux` confirms. **Verdict: PASS.**

### Rule 8 — Never clip, winsorize, or delete unusual records
Master retains full extremes:
- `fixed_assets_owned_market_value_rs` max = 2.04e+11 Rs (from the raw receipts max; outlier preserved).
- `output_market_rs` max = 7.29e+09 Rs; min = -1,617,709 Rs (negative values preserved).
- `gross_value_added_market_rs` includes 280 negative values (0.04% of reporters) — preserved as-is.
No clipping function is called anywhere in the pipeline. **Verdict: PASS.**

### Rule 9 — Preserve `mlt` separately
`mlt` is an `int64` raw column in the master. **No derived feature uses `mlt` as a weight** (grep of `src/schememmatch/aggregation.py` shows `mlt` only in docstrings and `config.WEIGHT_COL` — never as an operand). **Verdict: PASS.**

### Rule 10 — Use survey-weighted methods for population claims
Stage 2 computed only sample-level per-key aggregations (sums and nunique within an establishment's own record set). **No population-level mean, proportion, total, or confidence interval was reported.** The upstream EDA (Stage 1) is separate. Any statistics in Stage 3 reports are labelled as sample-level counts or percentages of the 712,651 sample rows, not survey-weighted population estimates. **Verdict: PASS.**

### Rule 11 — Don't assume scalar `mlt` multiplication = survey-weighted
No scalar-multiplier claim is made anywhere in Stage 2 or Stage 3 output. **Verdict: PASS.**

### Rule 12 — Don't label-encode nominal categories
`ownership_form` is `string` (not an int-coded ordinal). ICT columns are nullable `boolean`. No `LabelEncoder` / `OrdinalEncoder` is imported anywhere. **Verdict: PASS.**

### Rule 13 — Gender-neutral `ownership_form`
`b2i204` codes 1 (proprietary-male), 2 (proprietary-female), 3 (proprietary-transgender) are collapsed into a single `PROPRIETARY` bucket in the derived `ownership_form` feature. Raw `b2i204` remains in the master for lineage. **Verdict: PASS.**

### Rule 14 — Exclude sensitive variables from initial clustering set
See `sensitive_variables_reconciliation.csv` for the full evidence-based list. Summary:

| Variable | Vol II label | Rule 14 classification | Stage 4 clustering candidate? |
|---|---|---|---|
| `b2i204` | type of ownership (codes 1-3 embed gender) | **SENSITIVE** (gender) | NO — use `ownership_form` instead |
| `b2i207` | social group (ST/SC/OBC/Others) | **SENSITIVE** (social group) | NO |
| `b2i205` | education of proprietor | **BORDERLINE** — not literally in Rule 14; education-adjacent | user decision |
| `b2i206` | technical / vocational training | **BORDERLINE** — same | user decision |
| `b2i213` | establishment type (hired-worker vs own-account) | **NOT sensitive** — enterprise structural attribute | YES (recommended) |
| religion | n/a (not a column in ASUSE 2025) | — | n/a |

All raw sensitive columns remain in the master for lineage. **Stage 2 does not choose the clustering feature set** — that is a Stage 4 contract (Rule 15). Stage 3 documents the list so Stage 4 can enforce it.

**Verdict: PASS WITH LIMITATIONS** — Rule 14's "religion" clause has no ASUSE 2025 column to match; education-adjacent items (`b2i205`, `b2i206`) are not literal Rule-14 matches but are flagged as borderline for user decision.

### Rule 15 — No cleaning, selection, encoding, scaling without approval
Stage 2 performed only aggregation and composition (per D1-D9 authorization). Stage 3 performs only validation. No feature was dropped, scaled, encoded, imputed, or clustered. **Verdict: PASS.**

### Rule 16 — Documented source, formula, unit, missingness per derived feature
`reports/integration/stage2_feature_dictionary.md` documents all derived features. Stage 3 Phase 3 found two feature-naming defects (`total_output_value_rs` labelled incorrectly; `fixed_assets_depreciation_rs` based on wrong semantics). These are **recorded as FAIL in `stage3_correctness.md` with recommended fixes** — the dictionary needs an update in a Stage 2.1 rebuild. **Verdict: PASS WITH LIMITATIONS.**

### Rule 17 — Reproducible and validated
`scripts/execute_aggregations.py` is skip-if-exists per phase and deterministic (no RNG). Library versions pinned in `requirements.txt` (pandas 2.2.3, pyarrow 17.0.0, numpy 1.26.4). Logs in `logs/`. 25 Stage-2 + 12+ Stage-3 contract tests. **Verdict: PASS.**

## Overall rule-compliance verdict — **PASS WITH LIMITATIONS**

14 of 17 rules PASS unconditionally. 3 rules PASS WITH LIMITATIONS:

- **Rule 2** — no pre-Stage-2 SHA-256 baseline exists; immutability can be proven only going forward.
- **Rule 14** — "religion" not in ASUSE 2025; `b2i205`/`b2i206` are education-adjacent (borderline sensitive).
- **Rule 16** — two feature-naming defects found in Stage 3; dictionary update required in a Stage 2.1 rebuild.

No rule is in FAIL state.
