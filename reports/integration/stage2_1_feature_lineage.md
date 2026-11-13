# Stage 2.1 — Feature Lineage (Corrected L8 + L11)

This document covers every feature whose lineage changed in Stage 2.1. All other features carry their Stage 2 dictionary entry unchanged — see `stage2_feature_dictionary.md` for the untouched majority.

Composite establishment key: `fsu + segno + sss + estno` (string dtype; widths fsu=5, segno=1, sss=2, estno=3 per NSS 2025 layout).

---

## L8 — Block 7 GVA/NVA (item 771 rename only)

### `taxes_on_production_rs`

- **Source table / file:** `asuseL8.csv`
- **Source item:** Vol II Block 7.1 **item 771**
- **Source column:** `b7pt1b7pt2c3`
- **Vol II definition (p.33, verbatim):** *"taxes on production (stamp duty, recurrent taxes on land, buildings or other structures, business or professional license fees, permits, entry tax, road tax, registration fee of vehicles, PUC certificate fees, etc.) @ if included in the receipt figures."*
- **Aggregation formula:** `Σ b7pt1b7pt2c3` where `b7pt1b7pt2c2 == 771`, grouped by composite key.
- **Unit:** Rs. (Indian rupees, whole numbers)
- **Component set:** singleton `{771}`
- **Missingness policy:** NaN when the establishment does not report item 771. **Never auto-zero-filled** (Rule 7/Rule 6). Of 712,651 establishments, 304,011 report item 771 (all market-type) and 408,640 do not.
- **Fallback behaviour:** none — this is a single-item sum.
- **Applicable establishment population:** market establishments that include taxes on production in their receipt figures. Not reported by non-market establishments.
- **Value preservation guarantee:** values are bit-identical to the Stage 2 `total_output_value_rs` column (712,651 / 712,651 rows match, including NaN pattern).

**Stage 2 column `total_output_value_rs` is removed from the Stage 2.1 master.** The label was inaccurate ("total output / value of services" was the pre-rename interpretation; Vol II defines 771 as taxes on production).

---

## L11 — Block 10 fixed assets (component set + new land features; depreciation removed)

### Shared properties

- **Source table / file:** `asuseL11.csv`
- **Source columns (Vol II p.35 header, verified empirically):**
  - `b10c2` = item no.
  - `b10c3` = market value of **owned** assets at last date (Rs.)
  - `b10c4` = market value of **hired** assets at last date (Rs.)
  - `b10c5` = net additions to owned assets during last 365 days (Rs., may be negative)
  - `b10c6` = rent / rental payable on hired assets for the reference period (Rs.)
- **Item code vocabulary (Vol II p.35):**
  - 1001 = land *(not in the 1019 total)*
  - 1002 = building
  - 1003 = plant and machinery
  - 1004 = transport equipment
  - 1005 = furniture & fixtures
  - 1006 = software and database
  - 1007 = information, computer and telecommunications equipment
  - 1008 = tools and other fixed assets
  - 1011 = capital work in progress
  - 1012 = land improvement
  - 1019 = **total (items 1002 to 1012)**
- **Component set for all b10c3..b10c6 sums:** `{1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}` (Vol II `1019` scope — land excluded).

### `fixed_assets_owned_market_value_rs`

- **Formula:** prefer `Σ b10c3` where `b10c2 == 1019`; fallback `Σ b10c3` where `b10c2 ∈ {1002..1012}`.
- **Unit:** Rs.
- **Missing:** NaN when the establishment has neither item 1019 nor any 1002..1012 component on b10c3.
- **Applicability:** any establishment that owns fixed assets (698,825 reporters with 1019 preferred; 364 more via fallback; total 699,189).
- **Audit columns:** `fixed_assets_owned_market_value_rs_from_1019`, `fixed_assets_owned_market_value_rs_from_components`.
- **Reconciliation:** 1019 vs Σ(1002..1012) verified exact on all 698,188 rows where both are non-null.

### `fixed_assets_hired_market_value_rs`

- **Formula:** `Σ b10c4` where `b10c2 ∈ {1002..1012}`. No grand-total item is defined for b10c4 in Block 10.
- **Unit:** Rs.
- **Missing:** NaN when the establishment has no component reporting on b10c4.
- **Applicability:** any establishment that hires fixed assets.

### `fixed_assets_net_additions_owned_rs`

- **Formula:** `Σ b10c5` where `b10c2 ∈ {1002..1012}`. Values may be negative (e.g., sales of assets exceed acquisitions).
- **Unit:** Rs.
- **Missing:** NaN when the establishment has no component reporting on b10c5.
- **Applicability:** establishments reporting net flow of owned fixed assets over the last 365 days.

### `fixed_assets_rent_payable_hired_rs`

- **Formula:** `Σ b10c6` where `b10c2 ∈ {1002..1012}`. Flow value for the reference period.
- **Unit:** Rs.
- **Missing:** NaN when the establishment has no component on b10c6.
- **Applicability:** establishments paying rent on hired fixed assets.

### `fixed_assets_land_owned_market_value_rs`

- **Formula:** `b10c3` where `b10c2 == 1001`.
- **Unit:** Rs.
- **Missing:** NaN when the establishment does not report item 1001 on b10c3.
- **Applicability:** 547,620 establishments report item 1001 (land) in the raw data; land values flow here as a separate feature, in line with Vol II's exclusion of land from item 1019.

### `fixed_assets_land_hired_market_value_rs`

- **Formula:** `b10c4` where `b10c2 == 1001`.
- **Unit:** Rs.
- **Missing:** NaN when item 1001 is not reported on b10c4.

### `fixed_assets_land_rent_payable_rs`

- **Formula:** `b10c6` where `b10c2 == 1001`.
- **Unit:** Rs.
- **Missing:** NaN when item 1001 is not reported on b10c6.

### `fixed_assets_distinct_categories`

- **Formula:** `nunique(b10c2)` across items `{1001} ∪ {1002..1012}` — count of distinct asset-category rows the establishment reported.
- **Unit:** count.

### `l11_record_present`, `l11_record_count`

Record-presence indicator and count — unchanged from Stage 2.

### Removed in Stage 2.1

- `fixed_assets_depreciation_rs` — semantically invalid in Stage 2. Items 1011 and 1012 are "capital work in progress" and "land improvement" respectively, neither of which is depreciation. **No replacement is introduced** per the authorization's instruction ("Do not invent a replacement merely to preserve the old column count").

Items 1011 and 1012 remain in the component total `fixed_assets_owned_market_value_rs` (and the hired/net-additions/rent-payable sums) because Vol II explicitly lists them inside the 1019 range.

---

## Stage 2.2 addendum — `fixed_assets_land_net_additions_rs`

A fourth land feature was added in Stage 2.2 to the master at `data/stage2_2/master_establishment.parquet`. It is NOT in the Stage 2.1 master (preserved unchanged).

- **Source table / file:** `asuseL11.csv`
- **Source column:** `b10c5` (net additions to owned assets during last 365 days, Vol II p.35)
- **Source item:** 1001 (land)
- **Aggregation formula:** `b10c5` where `b10c2 == 1001` per composite key. One row per establishment at item 1001 (empirically verified); summation is identity.
- **Unit:** Rs.
- **Applicable population:** 6,140 establishments (0.86% of L2); all observed values non-negative.
- **Missingness policy:** NaN when item 1001 is not reported on b10c5. Never auto-zero-filled (Rule 7).
- **Feature Dictionary classification:** VERIFIED (subject to source verification); eligibility LOW_COVERAGE_REVIEW; **not** automatically included in the initial clustering candidate set. Stage 4 to independently evaluate analytical value.
- **Double-counting status:** disjoint from the component-sum `fixed_assets_net_additions_owned_rs` (which uses items 1002..1012; land at 1001 is specifically excluded from that sum).

Full Stage 2.2 report: `stage2_2_correction_report.md`.

## Features that did **not** change

All L2-derived, L3, L5, L6, L7, L9, L10, L12, L15 features retain the Stage 2 dictionary entry without modification. See:

- `reports/integration/stage2_feature_dictionary.md`
- `reports/validation/aggregation_reconciliation.csv`

The Stage 3 PASS invariants (769 = 766−765 market GVA; 779 = 774−773 non-market NVA; 789 = Σ(781..785) employment; 939 = 909+919+929 compensation; 1119 = Σ(1101..1113) outstanding loans; item 1120 excluded from monetary sums; L15 nullable-boolean semantics; items 1325/1326 excluded) are unchanged and continue to hold on the Stage 2.1 master.
