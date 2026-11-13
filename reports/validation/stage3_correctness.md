# Stage 3 — Aggregation Correctness

**Target artefact:** `data/processed/master_establishment.parquet`
**Supporting CSV:** `aggregation_reconciliation.csv`

## Summary

17 invariants checked against the official Vol II questionnaire text and the raw ASUSE CSVs:

| Verdict | Count |
|---|---:|
| PASS | 12 |
| PASS WITH LIMITATIONS | 1 |
| FAIL | 4 |

## PASS — verified against Vol II and raw data

| Invariant | Verification |
|---|---|
| L8 item 769 = 766 − 765 (market GVA) | **100% exact** on 708,177 reporters; max discrepancy 0 Rs |
| L8 item 779 = 774 − 773 (non-market NVA) | **100% exact** on 4,474 reporters; max discrepancy 0 Rs |
| L8 market/non-market partition (Vol II b2i209=1 OR b2i202b=70100) | 4,474 non-market reporters match the flag exactly; the 304,011 market establishments reporting item 771 do not have items 772-779 |
| L8 double-counting | zero duplicate (key, item) pairs across 2,459,852 raw rows |
| L9 item 789 = Σ(items 781..785) b8c9 | **100% exact** on 691,867 reporters (raw data has no item 786 — Vol II "786" is a typo) |
| L10 item 939 = item 909 + item 919 + item 929 | **100% exact** on 196,650 reporters |
| L11 item 1019 = Σ(items 1002..1012) b10c3 (owned MV) | **100% exact** on 698,188 of 698,825 reporters; the remaining 637 have NaN in 1019 itself |
| L12 item 1119 = Σ(items 1101..1113) b11c3 | **100% exact** on 74,236 of 74,241 reporters |
| L12 item 1120 is a code (1,2,3), excluded from monetary sums | Vol II p.35 confirms; contract test_07 holds |
| L15 nullable-boolean semantics | all 22 ICT columns strictly `{True, False, NA}`; no "unknown → False" coercion |
| L15 items 1325, 1326 excluded (D9) | not present as columns; test_11 holds |
| L5/L6/L7 component vs subtotal separation | all component sums exclude subtotals; audit columns `*_subtotal_crosscheck_rs` kept separate |

## PASS WITH LIMITATIONS

### L12 Block 11.1 (loans advanced) — source data is empty

Vol II defines items 1121, 1122 (components) and 1129 (= 1121+1122). Raw `asuseL12.csv` contains **zero rows** for any of these items (full-file scan). Master features `loans_advanced_total_rs`, `loans_advanced_from_1129`, `loans_advanced_from_components`, `loans_advanced_interest_total_rs` are therefore all-NaN (712,651 / 712,651).

**Not a code bug.** The aggregator correctly preserves NaN under Rule 7; it does not auto-zero-fill. The limitation is in the source dataset itself — Block 11.1 was either not collected or not released in ASUSE 2025 data. These features remain in the master schema as placeholders; Stage 4 should decide whether to drop them or document them as structurally-null.

## FAIL — material findings requiring correction

Per authorization: **not silently repaired**. Current Stage 2 outputs are preserved; recommendations below describe the fix for a future rebuild.

### FAIL-1. L8 item 771 — feature misnamed

**Vol II p.33 (verbatim):** item 771 is *"taxes on production (stamp duty, recurrent taxes on land, buildings or other structures, business or professional license fees, permits, entry tax, road tax, registration fee of vehicles, PUC certificate fees, etc.) @ if included in the receipt figures."*

**Current master:** `total_output_value_rs` (renamed from `output_non_market_rs` during the Stage 2 close-out on 2026-11-08).

**Issue:** the label `total_output_value_rs` is incorrect. Item 771 is **taxes on production**, not total output / value of services. The 308,485 reporters (all market establishments + no non-market) match the taxes-on-production applicability (an add-on at the end of Block 7.1 for market establishments that include this amount in their receipts).

**Values in the master are correct** (they are the raw b7pt1b7pt2c3 sums at item=771). Only the column label is wrong.

**Recommended correction:** rename `total_output_value_rs` → `taxes_on_production_market_rs` (or `block7_item_771_taxes_on_production_rs`). Update feature dictionary to cite Vol II p.33.

### FAIL-2. L11 component-set is wrong

**Vol II p.35 Block 10 items (verbatim list):**

| Item | Label |
|---|---|
| 1001 | land |
| 1012 | land improvement |
| 1002 | building |
| 1003 | plant and machinery |
| 1004 | transport equipment |
| 1005 | furniture & fixtures |
| 1006 | software and database |
| 1007 | information, computer and telecommunications equipment |
| 1008 | tools and other fixed assets |
| 1011 | capital work in progress |
| 1019 | **total (items 1002 to 1012)** |

**Current Stage 2 code** (`src/schememmatch/aggregation.py`):

```python
_L11_COMPONENTS = {1001, 1002, 1003, 1004, 1005, 1006, 1007}   # WRONG
_L11_SUBTOTAL = 1008                                            # WRONG — 1008 is a component
_L11_DEPRECIATION = {1011, 1012}                                # WRONG — 1011 is CWIP, 1012 is land improvement
_L11_GRAND_TOTAL = 1019                                         # correct
```

**Issues:**
1. The component set **excludes** items 1008, 1011, 1012 which ARE part of the 1019 grand-total formula (verified: 1019 = Σ(1002..1012) with 100% exact match).
2. The component set **includes** item 1001 (land) which is NOT in 1019 (adding land to the sum degrades the match from 100.00% to 39.76% — confirmed empirically).
3. Item 1008 is treated as a subtotal — but Vol II shows 1008 as a component ("tools and other fixed assets"). Block 10 has **no** subtotal item; only the grand total 1019.
4. Items 1011 and 1012 are treated as "depreciation" — but Vol II shows them as "capital work in progress" (1011) and "land improvement" (1012). **Block 10 has no depreciation item.**

**Impact on master features:**

- `fixed_assets_owned_market_value_rs` — headline prefers item 1019 (correct for 698,825 reporters); fallback `*_from_components` uses the wrong set on the 364 reporters without 1019.
- `fixed_assets_hired_market_value_rs` — ditto.
- `fixed_assets_net_additions_owned_rs` — sums `b10c5` over wrong items (components only, no grand-total item for c5). Affects ALL 699,189 reporters.
- `fixed_assets_rent_payable_hired_rs` — sums `b10c6` over wrong items. Affects ALL 699,189 reporters.
- `fixed_assets_distinct_categories` — `nunique` over wrong set. Affects all reporters.
- `fixed_assets_depreciation_rs` — **nonsense feature**: sums four value columns across items 1011 (CWIP) and 1012 (land improvement). Does not represent depreciation.

**Recommended correction:**

```python
_L11_COMPONENTS = {1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}
# Drop _L11_SUBTOTAL entirely (Block 10 has no subtotal)
# Drop _L11_DEPRECIATION entirely (Block 10 has no depreciation items)
_L11_GRAND_TOTAL = 1019
# (optionally) separately expose item 1001 as `fixed_assets_land_market_value_rs` (owned) /
#                                            `fixed_assets_land_rent_payable_rs` (hired),
# since item 1001 is outside the 1019 total but is still reported.
```

Replace `fixed_assets_depreciation_rs` with:
- `fixed_assets_capital_work_in_progress_rs` (item 1011, sum across the four value columns if desired)
- `fixed_assets_land_improvement_rs` (item 1012, same)

Or drop the feature entirely and expose the two underlying items as separate features.

## Market vs non-market reporting (L8)

Full-scan item-code distribution across 2,459,852 L8 rows:

| Code | Label (Vol II) | Rows | Market reporters | Non-market reporters |
|---|---|---:|---:|---:|
| 761-764 | Block 6 percentage lines | 14,574 | varies | varies |
| 765 | total input (intermediate consumption, market) | 708,177 | 708,177 | 0 |
| 766 | total output (market) | 708,177 | 708,177 | 0 |
| 769 | gross value added (market) | 708,177 | 708,177 | 0 |
| 771 | **taxes on production** (market only) | 304,011 | 304,011 | 0 |
| 772 | total emoluments (non-market, auto-pop from item 939) | 3,314 | 0 | 3,314 |
| 773 | total input (non-market) | 4,474 | 0 | 4,474 |
| 774 | total output (non-market) = 772 + 773 | 4,474 | 0 | 4,474 |
| 779 | net value added (non-market) = 774 − 773 | 4,474 | 0 | 4,474 |

The Vol II non-market flag (`b2i209 = 1 OR b2i202b = 70100`) partitions the 712,651 establishments into **708,177 market** (report 765/766/769 and optionally 771) and **4,474 non-market** (report 771 implicitly through 772 only when 772 is populated from L10 item 939; see below). The partition is clean; no establishment reports items from both sides.

## Overall verdict — **REQUIRES INVESTIGATION**

Twelve of seventeen invariants PASS. One is PASS WITH LIMITATIONS (empty source data for Block 11.1). Four are FAIL (all in L8/L11 feature naming and L11 component-set definition).

The Stage 2 master parquet is preserved as-is. The recommended L8 and L11 corrections should be applied in a Stage 2.1 rebuild before Stage 4 (feature engineering) can safely use these columns. Headline values of `fixed_assets_owned_market_value_rs` are correct for the 698,825 reporters with item 1019 present (preferred source), but the `_from_components`, `_hired_market_value_rs`, `_net_additions_owned_rs`, `_rent_payable_hired_rs`, `_distinct_categories`, and `_depreciation_rs` columns all require re-aggregation after the fix.
