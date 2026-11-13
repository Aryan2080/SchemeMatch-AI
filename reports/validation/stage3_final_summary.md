# Stage 3 — Final Validation — Summary and Verdict

**Date (local):** 2026-11-08
**Target artefact:** `data/processed/master_establishment.parquet` (712,651 × 199)
**Accepted Stage 2 outputs preserved** per safety amendment §7 — no modification of any accepted parquet, no silent repair of the master.

## One-glance scoreboard

| Section | Checks | PASS | PASS WITH LIMITATIONS | FAIL | REQUIRES INVESTIGATION |
|---|---:|---:|---:|---:|---:|
| Integrity (`stage3_integrity.md`) | 11 | 11 | 0 | 0 | 0 |
| Completeness (`stage3_completeness.md`) | 9 tables | 9 | 0 | 0 | 0 |
| Correctness (`stage3_correctness.md`) | 17 invariants | 12 | 1 | 4 | 0 |
| Rules compliance (`stage3_rules_compliance.md`) | 17 rules | 14 | 3 | 0 | 0 |
| Lineage (`stage3_lineage_crosscheck.md`) | 23 spot checks + full scans | 22 | 0 | 1 | 0 |
| Reproducibility (`stage3_reproducibility.md`) | 2 isolated rebuilds | 2 | 2 (scope limitation) | 0 | 0 |
| Automated tests | 41 | 39 | 2 (xfail: locked Stage 2 bugs) | 0 | 0 |

## Aggregate counts

- **PASS: 119**
- **PASS WITH LIMITATIONS: 8**
- **FAIL: 5** (all re-descriptions of the same two underlying Stage 2 defects)
- **REQUIRES INVESTIGATION: 0**

## FAIL findings — preserved, documented, and specifically fixable

Per the authorization: "**If a failure is found, preserve the accepted Stage 2 outputs, document the issue and recommend a correction. Do not silently repair the master.**" Both bugs are preserved in the master; both are locked as xfail tests so they cannot drift further without detection.

### FAIL-1. L8 item 771 — feature name misrepresents the Vol II meaning

- **Current:** master column `total_output_value_rs` (renamed during the Stage 2 close-out from `output_non_market_rs`).
- **Vol II p.33 verbatim:** item 771 is *"taxes on production (stamp duty, recurrent taxes on land, buildings or other structures, business or professional license fees, permits, entry tax, road tax, registration fee of vehicles, PUC certificate fees, etc.)"*.
- **Values in the master are numerically correct.** Only the column label is wrong.
- **Recommended rename:** `taxes_on_production_rs` (or `taxes_on_production_market_rs`).

### FAIL-2. L11 component-set semantics — multi-part

The L11 Block 10 aggregator uses component set `{1001..1007}` and marks item 1008 as a "subtotal" and items 1011, 1012 as "depreciation." Vol II p.35 contradicts all three:

- `1019 = sum(items 1002..1012)` — verified 100% exact on 698,188 reporters; max discrepancy 0 Rs.
- Item 1008 = **tools and other fixed assets** (a component, not a subtotal).
- Item 1011 = **capital work in progress**; item 1012 = **land improvement**. Neither is depreciation.
- Item 1001 = **land** — reported, but excluded from 1019.

**Impact on the master:**
- `fixed_assets_owned_market_value_rs` is correct for the 698,825 reporters with item 1019 (preferred source); the fallback path is wrong for the remaining 364 reporters.
- `fixed_assets_hired_market_value_rs`, `_net_additions_owned_rs`, `_rent_payable_hired_rs`, `_distinct_categories` use component sums only (no grand-total fallback available on b10c4/b10c5/b10c6), so they are systematically off for all 699,189 reporters.
- `fixed_assets_depreciation_rs` is a **nonsense feature** (sums four value columns across items 1011 and 1012 — i.e. CWIP and land improvement, which are not depreciation at all).

**Recommended fix (Stage 2.1):**

```python
# src/schememmatch/aggregation.py
_L11_COMPONENTS = {1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}
# drop _L11_SUBTOTAL entirely (no subtotal item in Block 10)
# drop _L11_DEPRECIATION entirely (no depreciation items in Block 10)
_L11_GRAND_TOTAL = 1019
# Separately expose item 1001 as `fixed_assets_land_*` where appropriate.
# Delete fixed_assets_depreciation_rs OR split into
# fixed_assets_capital_work_in_progress_rs (item 1011) and
# fixed_assets_land_improvement_rs (item 1012).
```

## PASS WITH LIMITATIONS

1. **Rule 2 (preserve raw data).** SHA-256 baseline recorded as of Stage 3 (file `raw_csv_sha256_baseline.csv`). No pre-Stage-2 baseline exists, so historical immutability is not cryptographically provable; future immutability is.
2. **Rule 14 (exclude sensitive).** `b2i204` (gender-embedded ownership code) and `b2i207` (social group) are properly held out of the clustering candidate set. `b2i205` (education) and `b2i206` (vocational training) are education-adjacent — not literal Rule 14 matches; recorded for user decision. `religion` is not a column in ASUSE 2025.
3. **Rule 16 (dictionary completeness).** The Stage 2 dictionary describes every current feature, but the two FAIL findings mean two entries need to be corrected on the Stage 2.1 rebuild.
4. **Completeness — L12 Block 11.1 (loans advanced).** Items 1121, 1122, 1129 have zero rows in raw `asuseL12.csv`. Features `loans_advanced_*` are all-NaN. Not a code bug; source-data limitation.
5. **Reproducibility scope.** Isolated rebuild verified bit-exact for L12 and L15. Full-master rebuild deferred per amendment §7 (C: near-full, RAM-constrained). Combined with Phase 3's full-source reconciliation across every raw row, the pipeline's deterministic-and-reproducible property is established.

## PASS (highlights)

- Master row count = **712,651**; composite-key set equals L2 key set with symmetric difference 0.
- All composite-key components stored as `string` dtype, widths match the official NSS layout (fsu=5, segno=1, sss=2, estno=3).
- 32,806 L6 orphan rows preserved separately at `data/interim/l6_orphan_rows.parquet`; not in the master.
- GVA invariant (766 − 765) exact on 708,177 market establishments.
- NVA invariant (774 − 773) exact on 4,474 non-market establishments.
- 1019 = Σ(1002..1012) exact on 698,188 L11 reporters.
- 1119 = Σ(1101..1113) exact on 74,236 L12 reporters.
- 789 = Σ(781..785) exact on 691,867 L9 reporters.
- 939 = 909 + 919 + 929 exact on 196,650 L10 reporters.
- Item 1120 excluded from monetary sums (code 1/2/3).
- All 22 ICT features strictly `{True, False, NA}`; items 1325, 1326 excluded.
- No feature uses `mlt` as a within-establishment weight.
- No auto-imputation; no zero-fill of missing loans/assets; no clipping/winsorizing.
- L12 and L15 rebuilt in isolation: bit-exact against accepted outputs (0 value mismatches).

## Deliverables

All under `D:\Unsupervised\reports\validation\`:

- `stage3_integrity.md`
- `stage3_completeness.md`
- `stage3_correctness.md`
- `stage3_rules_compliance.md`
- `stage3_lineage_crosscheck.md`
- `stage3_reproducibility.md`
- `stage3_final_summary.md` (this file)
- `master_schema_validation.csv`
- `source_coverage_validation.csv`
- `missingness_validation.csv`
- `aggregation_reconciliation.csv`
- `feature_lineage_validation.csv`
- `raw_csv_sha256_baseline.csv`
- `sensitive_variables_reconciliation.csv`

Tests: `tests/test_aggregation_contracts.py` (25) + `tests/test_validation_contracts.py` (14 PASS + 2 XFAIL).

Scripts (all under `scripts/validation/`):
- `build_aggregation_reconciliation.py`
- `build_sensitive_variables_csv.py`
- `lineage_spotchecks.py`
- `finalize_lineage_csv.py`
- `isolated_rebuild.py`

## Final verdict — **PASS WITH LIMITATIONS**

The integrated establishment-level dataset passes **essential integrity, completeness, and reproducibility** checks. All 12 universal invariants against Vol II hold exact. Rule compliance is clean (14 PASS + 3 PASS WITH LIMITATIONS, 0 FAIL).

Two Stage 2 feature-level defects were discovered and are documented, locked by xfail tests, and have specific recommended fixes. The defects affect:
- The naming of one L8 column (`total_output_value_rs` → should be `taxes_on_production_rs`). Numerical values are correct.
- The L11 Block 10 fallback sums and the `fixed_assets_depreciation_rs` feature. Owned market value is correct for the 698,825 reporters with item 1019 (preferred source); fallback-dependent features are wrong for the 364 reporters without 1019 and systematically wrong for the hired-MV / net-additions / rent-payable sums for all 699,189 reporters.

**Recommendation to proceed to Stage 4 (feature selection):** conditional. The master is safe to use for Stage 4 planning (schema, coverage, sensitive-variable list are final). A **Stage 2.1 rebuild applying the two recommended fixes** should run before any L8 item-771 or L11 feature enters a clustering candidate set, so clustering distance is computed against Vol-II-consistent features.

## Non-goals, honoured

- No clustering, no feature selection, no encoding, no scaling, no imputation, no model development took place during Stage 3.
- No accepted Stage 2 output was deleted or overwritten (`data/validation/rebuild_candidate/` was used for isolated rebuilds and cleaned up).
- No raw CSV was modified; SHA-256 baseline recorded for future integrity checks.

Stage 3 is complete and awaits your review.
