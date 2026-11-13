# Stage 3 — Feature Completeness and Missingness

**Target artefact:** `data/processed/master_establishment.parquet` (712,651 × 199)
**Supporting CSVs:** `source_coverage_validation.csv`, `missingness_validation.csv`

## Raw → aggregate → master coverage (table-level)

| Table | Raw rows | Raw unique keys | Aggregate rows | Master coverage of L2 | Expected (Vol II / design) | Verdict |
|---|---:|---:|---:|---:|---|---|
| L5 (Block 4 opex) | 4,497,572 | 694,236 | 694,236 | 97.42% | multi-row expenses; not universal | PASS |
| L6 (Block 5 receipts) | 4,321,173 | 729,054 | 712,651 | 100.00% | universal post-orphan removal (16,403 orphan keys / 32,806 rows preserved separately) | PASS |
| L7 (Block 6 other receipts) | 215,193 | 111,442 | 111,442 | 15.64% | sparse by questionnaire design — rentals/interest/grants/donations | PASS |
| L8 (Block 7 GVA/NVA) | 2,459,852 | 712,651 | 712,651 | 100.00% | universal | PASS |
| L9 (Block 8 employment) | 1,678,499 | 712,651 | 712,651 | 100.00% | universal | PASS |
| L10 (Block 9 compensation) | 683,196 | 196,650 | 196,650 | 27.59% | only establishments with hired workers / contractual pay | PASS |
| L11 (Block 10 fixed assets) | 4,113,262 | 699,189 | 699,189 | 98.11% | near-universal; 13,462 keys with no fixed-asset reporting (Rule 7 → NaN, not zero) | PASS |
| L12 (Block 11 + 11.1 loans) | 193,922 | 74,241 | 74,241 | 10.42% | only establishments reporting loan/debt lines | PASS |
| L15 (Block 13 ICT) | 321,855 | 321,855 | 321,855 | 45.16% | voluntary / applicability-restricted | PASS |

**Reconciliation note (L6):** raw L6 holds 729,054 unique keys; 16,403 of them are orphans (no corresponding L2 record — L1 svc=3 non-surveyed casualties) carrying 32,806 rows. These are excluded from the aggregate (by design, Stage 2 authorization D-level requirement) and preserved verbatim at `data/interim/l6_orphan_rows.parquet`. The 712,651 aggregate rows exactly equal the L2 key set.

## Per-feature-family missingness on master

Full per-column breakdown in `missingness_validation.csv`. Headline rates and expected rationale:

### L2 base + derived (100% present where expected)

| Feature | Present | % missing | Rationale |
|---|---:|---:|---|
| `ownership_form` | 712,651 | 0.000% | derived from `b2i204` which is a required item |
| `is_exporter` | 712,651 | 0.000% | derived from `b2i220` which is required (True/False/NA tri-state) |
| `tenure_under_current_owner_at_location` | 710,483 | 0.304% | NaN where `b2i215` is missing / 2026 / pre-1900 (D3) |
| `b2i215_invalid_year_flag` | 712,651 | 0.000% | audit column; always set |

### L5 opex — table-coverage 97.4%, feature coverage reflects item-by-item applicability

| Feature | Present | % missing | Expected pattern |
|---|---:|---:|---|
| `opex_total_rs` | 694,236 | 2.58% | matches table coverage |
| `opex_electricity_rs` (item 511) | 553,678 | 22.31% | not every establishment reports electricity |
| `opex_fuel_rs` (item 512) | 322,215 | 54.79% | sparse by nature |
| `opex_rental_fixed_assets_rs` (item 522) | 160,373 | 77.50% | only rent-paying establishments |
| `opex_communication_rs` (item 541) | 599,024 | 15.94% | common |
| `opex_banking_commission_rs` (item 542) | 93,733 | 86.85% | rare line item |
| `opex_insurance_rs` (item 543) | 221,247 | 68.95% | partial |

### L6 receipts — 100% universal

| Feature | Present | Note |
|---|---:|---|
| `receipts_component_sum_rs` | 712,651 | universal |
| `receipts_distinct_items_count` | 712,651 | universal |

### L7 other receipts — table-coverage 15.6%, feature coverage further refined by item

| Feature | Present | % missing |
|---|---:|---:|
| `other_receipts_component_sum_rs` | 111,442 | 84.36% |
| `grants_donations_component_sum_rs` | subset of above | higher sparsity |
| `pct_receipts_761..764` | sparse | item-specific applicability |

### L8 GVA/NVA — see market vs non-market reporting

| Feature | Present | % missing | Population |
|---|---:|---:|---|
| `gross_value_added_market_rs` | 708,177 | 0.63% | market establishments |
| `output_market_rs` | 708,177 | 0.63% | market |
| `intermediate_consumption_market_rs` | 708,177 | 0.63% | market |
| `total_output_value_rs` (item 771) | 308,485 | 56.71% | reported by BOTH populations (304,011 market + 4,474 non-market) |
| `net_value_added_non_market_rs` | 4,474 | 99.37% | non-market only (matches Vol II flag) |
| `emoluments_non_market_rs` | 3,314 | 99.53% | non-market subset |
| `pct_block7_761..764` | 14,574 total rows across items | — | percentage lines; NOT monetary |

### L9 employment — 100% universal (one-per-key rollup from the headline subtotal)

| Feature | Present | Note |
|---|---:|---|
| `employment_total_headcount` | 712,651 | prefer item 789; fallback Σ 781-785 (contract verified) |
| `employment_working_owners`, `_formal_hired`, `_informal_hired`, `_unpaid_family`, `_other_workers` | varies by worker class | component-level |
| audit-only gender/time splits | varies | Rule 14 — held out of clustering candidates |

### L10 compensation — table-coverage 27.6% by applicability

| Feature | Present | Note |
|---|---:|---|
| `compensation_total_rs` | 196,650 | matches table coverage |
| `compensation_working_owner_cash_rs` / `_formal_hired_cash_rs` / `_informal_hired_cash_rs` | subset | item-by-item |

### L11 fixed assets — table-coverage 98.1%, Rule 7 guarantees NaN not zero

| Feature | Present | % missing | Note |
|---|---:|---:|---|
| `fixed_assets_owned_market_value_rs` | 699,189 | 1.89% | matches table coverage |
| `fixed_assets_hired_market_value_rs` | subset | — | hired-asset subpopulation |
| `fixed_assets_net_additions_owned_rs` | subset | — | flow; can be negative |
| `fixed_assets_rent_payable_hired_rs` | subset | — | flow |
| `fixed_assets_depreciation_rs` | PROVISIONAL audit | — | items 1011/1012 |

### L12 loans — table-coverage 10.4%; vast majority NaN (Rule 7)

| Feature | Present | % missing | Note |
|---|---:|---:|---|
| `outstanding_loan_total_rs` | 74,241 | 89.58% | aligns with table coverage |
| `outstanding_loan_interest_total_rs` | subset | — | component-based |
| `loans_advanced_total_rs` | sub-subset | — | item 1129 / Block 11.1 reporters |
| `loans_collateral_free_or_subsidized_any` | restricted to item-1120 reporters | — | code-based boolean |

### L15 ICT — 45.2% table coverage; 22 binary features kept as nullable boolean

Each ICT feature is nullable `boolean`: `True` (code 1), `False` (code 2), or `NA` for anything else or missing. Items 1325 and 1326 are excluded (D9).

## Missingness-introduced-during-integration check

Left-join from L2 base → each aggregate **cannot** fabricate a non-null value nor turn a real null into non-null. The only mechanism that introduces missingness is the natural absence of an aggregate row for a given L2 key (reflecting questionnaire skip logic and applicability).

For each L2 key not in aggregate `L<n>`, the master shows NaN on every column of that `L<n>` block. Verified columns:

- `l7_record_present` NaN (as `None`) for 601,209 keys → matches L7 table coverage 15.6%.
- `l12_record_present` NaN for 638,410 keys → matches L12 table coverage 10.4%.

**No feature is auto-imputed. No NaN is auto-zero-filled.** (Rule 6, Rule 7 — contract tests `test_09_master_has_nan_for_establishments_without_aux` confirm.)

## Zero / missing / not-applicable / not-recorded distinctions

The master preserves four distinct states where the raw survey makes them distinguishable:

| State | Representation |
|---|---|
| Reported as zero (e.g. `b4c3 = 0`) | the literal number `0.0` |
| Reported as missing or blank | `NaN` / `NA` |
| Not applicable per survey skip logic | `NaN` on the derived feature (presence indicator `l<n>_record_present` also missing) |
| Not recorded (field blank in raw) | `NaN` (same as "missing") |

Distinguishing "not applicable" from "not recorded" at the feature level requires joining against the raw CSV presence of the row — the `l<n>_record_present` columns in the master perform this role for the record-level case. For item-level applicability within a present record, a feature NaN alongside `l<n>_record_present=True` indicates "record present but this item not reported" (either not applicable or not answered).

## Verdict — **PASS**

Raw-to-aggregate-to-master coverage reconciles exactly for every one of the nine integrated auxiliary tables. Per-feature missingness follows the questionnaire applicability pattern expected from each item's role (component vs subtotal, mandatory vs applicability-restricted). No feature is silently zero-filled; no feature is silently imputed.
