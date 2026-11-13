# Stage-2 Feature Dictionary

**Scope:** Every feature derived or aggregated during Stage 2 (Dataset Integration).
Per CLAUDE.md Rule 16, each feature carries a documented source, formula, unit, and missingness policy.

Raw L2 columns (b2i201 … b2pt3i273) and the L3 reference-period block (b2pt1i251 … b2pt3i273) are left as-is from the raw CSV and are not re-described here; see `txt2csv_asuse_2025/NSS_ASUSE_2025_Layout_mult_post.xlsx` for their definitions. This dictionary documents the **derived and aggregated features** added by Stage 2.

Composite establishment key: `fsu` (5 chars) + `segno` + `sss` (2 chars) + `estno` (3 chars) — always stored as `string` dtype; leading zeros preserved (Rule 4).

Row count of the master table: **712,651** (= L2 row count; every merge is a left join that must preserve this count).

Legend:
- **Source:** input file and item codes.
- **Formula:** aggregation rule.
- **Unit:** `Rs.` (rupees), `count`, `boolean`, `years`, `category`.
- **Missing:** situations that leave the feature `NaN`/`NA`; auto-imputation is explicitly forbidden (Rule 6).
- **Decision:** reference to the Stage 1 decision log (D1-D9, G1-G8).

---

## L2-derived features (3 + 1 audit flag)

### `ownership_form`
- **Source:** `asuseL2.csv` item `b2i204` (ownership code).
- **Formula:** map `{1,2,3}→PROPRIETARY; 4→PARTNERSHIP_SAME_HOUSEHOLD; 5→PARTNERSHIP_OTHER_HOUSEHOLDS; 6→SHG; 7→SOCIETY_TRUST_ASSOCIATION; 8→COOPERATIVE; 9→OTHER` (Vol II p.20). Gender/social-group codes 1/2/3 collapsed into one PROPRIETARY bucket per Rule 13.
- **Unit:** category (string).
- **Missing:** b2i204 outside the official code set → `pd.NA`.
- **Decision:** Rule 13 (gender-neutral), D3.

### `is_exporter`
- **Source:** `asuseL2.csv` item `b2i220`.
- **Formula:** 1 → `True`; 2 → `False`; other / NaN → `pd.NA`.
- **Unit:** boolean.
- **Missing:** item not in {1,2}.
- **Decision:** G8 — is_exporter is the only export signal; L7 is NOT export-receipts.

### `tenure_under_current_owner_at_location`
- **Source:** `asuseL2.csv` item `b2i215` (year ownership started).
- **Formula:** `2025 - b2i215` if `1900 ≤ b2i215 ≤ 2025`, else `pd.NA`. SURVEY_YEAR = 2025.
- **Unit:** years (Float64).
- **Missing:** `b2i215` NaN, zero, pre-1900, or post-2025 (e.g. the 2026 anomaly).
- **Decision:** D3 — year 2026 is treated as `pd.NA`.

### `b2i215_invalid_year_flag`
- **Source:** derived audit column.
- **Formula:** one of `{"valid","nan_raw","zero","pre_1900","post_2025","other_invalid"}` explaining why tenure was set `NaN`.
- **Unit:** category (string).
- **Missing:** never missing (every row has a label).
- **Decision:** D3 — keeps raw observation diagnosable.

---

## L5 — Block 4 operating expenses (10 features)

Vol II Block 4 (p.27); Decision D4. Subtotal item **549 excluded** from monetary sums (prevents double counting).

| Feature | Source | Formula | Unit | Missing when |
|---|---|---|---|---|
| `opex_total_rs` | `asuseL5.csv` `b4c3` | Σ `b4c3` over items ≠ 549 (components) per key | Rs. | no L5 record |
| `opex_electricity_rs` | item 511 | Σ `b4c3` where `b4c2=511` | Rs. | item 511 absent for the key |
| `opex_fuel_rs` | item 512 | Σ `b4c3` where `b4c2=512` | Rs. | item 512 absent |
| `opex_rental_fixed_assets_rs` | item 522 | Σ `b4c3` where `b4c2=522` | Rs. | item 522 absent |
| `opex_communication_rs` | item 541 | Σ `b4c3` where `b4c2=541` | Rs. | item 541 absent |
| `opex_banking_commission_rs` | item 542 | Σ `b4c3` where `b4c2=542` | Rs. | item 542 absent |
| `opex_insurance_rs` | item 543 | Σ `b4c3` where `b4c2=543` | Rs. | item 543 absent |
| `opex_subtotal_crosscheck_rs` | item 549 | Σ `b4c3` where `b4c2=549` | Rs. | audit only; use `opex_total_rs` as the headline |
| `opex_distinct_items_count` | item 549 excluded | `nunique(b4c2)` over components | count | no L5 record |
| `l5_record_present` / `l5_record_count` | record presence | True if ≥1 L5 record; count of rows | boolean / count | — |

Coverage of L2: **97.4%** (694,236 / 712,651). `NaN` not replaced with zero.

---

## L6 — Block 5 receipts (5 features)

Vol II Block 5 (p.28). Subtotal detection: items ending in `9` (519, 529, 539, 549, 559, 569, 579). **L6 has 32,806 orphan rows** (L1 svc=3 non-surveyed casualties); orphans dropped here by inner-join on the L2 keyset and preserved separately at `data/interim/l6_orphan_rows.parquet`.

| Feature | Source | Formula | Unit | Missing when |
|---|---|---|---|---|
| `receipts_component_sum_rs` | `asuseL6.csv` `b5c4` | Σ `b5c4` over rows where `b5c2 % 10 ≠ 9` | Rs. | no L6 record for key |
| `receipts_subtotal_crosscheck_rs` | `b5c4` | Σ `b5c4` over rows where `b5c2 % 10 == 9` | Rs. | audit only |
| `receipts_distinct_items_count` | `b5c2` | `nunique(b5c2)` over components | count | no L6 record |
| `l6_record_present` / `l6_record_count` | presence | — | boolean / count | — |

Coverage of L2: **100%** (712,651 / 712,651).

---

## L7 — Block 6 "other receipts" (8 features — NOT exports)

Vol II Block 6 (p.29). Decision **G8:** these are rentals, interest, grants, donations, commissions — **NOT export-specific**. Component items {731..738, 741, 751..755}; subtotal items {749, 759}; "percentage of total receipts" items {761..764} kept separately as audit.

| Feature | Source | Formula | Unit | Missing when |
|---|---|---|---|---|
| `other_receipts_component_sum_rs` | `asuseL7.csv` `b6c3` | Σ `b6c3` over components | Rs. | no L7 record |
| `grants_donations_component_sum_rs` | `b6c3` | Σ `b6c3` over items {731..738, 741} only | Rs. | no L7 record in grants/donations block |
| `other_receipts_subtotal_crosscheck_rs` | `b6c3` | Σ over items {749, 759} | Rs. | audit only |
| `pct_receipts_761` … `pct_receipts_764` | `b6c3` at item 76x | per-item percentage value (do NOT sum with rupees) | % | item absent |
| `l7_record_present` / `l7_record_count` | presence | — | boolean / count | — |

Coverage of L2: **15.6%** (111,442). Enterprises without these receipts carry `NaN` on all rupee features.

---

## L8 — Block 7 GVA / NVA (12 features, data-corrected and user-approved)

Vol II Block 7.1 (market establishments) and 7.2 (non-market). **Scope correction** (acknowledged in your 2026-11-08 message closing Stage 2): L8 was mislabelled as Block 12 Inventories in the Stage 1 summary and in the Stage 2 authorization; the actual column name is `b7pt1b7pt2c2` and the item codes are empirically 761-779 only — zero rows in the Block 12 range (1200-1299). Confirmed across the full 2,459,852-row L8 scan.

**Full-scan item distribution** (2026-11-08):

| Code | Role | Rows | Interpretation |
|---|---|---:|---|
| 761-764 | Block 6 percentage-of-receipts lines | 14,574 | audit only; `pct_block7_*` |
| 765 | Intermediate consumption (market) | 708,177 | one per market establishment |
| 766 | Output (market) | 708,177 | one per market establishment |
| 769 | GVA (market) | 708,177 | one per market establishment; **769 ≡ 766 − 765 exactly for 100% of reporters** |
| 771 | Total output value | 304,011 (market) + 4,474 (non-market) | reported by **BOTH** populations; NOT exclusive to non-market |
| 772 | Emoluments | 3,314 | non-market only |
| 773 | Intermediate consumption (non-market) | 4,474 | non-market only |
| 774 | Subtotal (non-market) | 4,474 | non-market only |
| 779 | NVA (non-market) | 4,474 | non-market only; **779 ≡ 774 − 773 exactly for 100% of reporters** |

Vol II non-market flag = `b2i209 = 1 OR b2i202b = 70100` — perfectly identifies the 4,474 establishments that report the full NVA group (items 772-779).

| Feature | Source | Formula | Unit | Missing when |
|---|---|---|---|---|
| `intermediate_consumption_market_rs` | `asuseL8.csv` `b7pt1b7pt2c3` at item 765 | Σ `b7pt1b7pt2c3` where item=765 | Rs. | not a market establishment |
| `output_market_rs` | item 766 | Σ at item=766 | Rs. | not a market establishment |
| `gross_value_added_market_rs` | item 769 | Σ at item=769 (= 766 − 765 by survey logic, verified exact on all 708,177 reporters) | Rs. | not a market establishment |
| `total_output_value_rs` | item 771 | Σ at item=771 | Rs. | item 771 absent (reported by 308,485 establishments — **both market and non-market**; renamed from the earlier misleading `output_non_market_rs`) |
| `emoluments_non_market_rs` | item 772 | Σ at item=772 | Rs. | not in the 4,474 non-market subset |
| `intermediate_consumption_non_market_rs` | item 773 | Σ at item=773 | Rs. | not non-market |
| `subtotal_non_market_rs` | item 774 | Σ at item=774 | Rs. | not non-market |
| `net_value_added_non_market_rs` | item 779 | Σ at item=779 (= 774 − 773 exactly, verified on all 4,474 reporters) | Rs. | not non-market |
| `pct_block7_761` … `pct_block7_764` | `b7pt1b7pt2c3` at items 761..764 | per-item value | % | item not present |
| `l8_record_present` / `l8_record_count` | presence | — | boolean / count | — |

**Double-counting check:** every (composite-key, item-code) pair is unique across the raw L8 CSV (0 duplicates among 2,459,852 rows). No within-key component/subtotal double-counting is possible.

Coverage of L2: **100%** (712,651).

---

## L9 — Block 8 employment headcount (18 features, corrected)

Vol II Block 8 (p.33). Items 781-793 (not 909/919/929/939 — those codes belong to L10 Block 9 compensation). Subtotal item **789** preferred for the headline; fallback is Σ over components 781-785.

| Feature | Source | Formula | Unit | Missing when |
|---|---|---|---|---|
| `employment_total_headcount` | `asuseL9.csv` `b8c9` | Σ at item=789; fallback Σ over 781-785 | count | no L9 record |
| `employment_total_from_789` | `b8c9` at 789 | audit column | count | item 789 absent |
| `employment_total_from_components` | Σ over 781-785 `b8c9` | audit column | count | all components absent |
| `employment_working_owners` | item 781 `b8c9` | Σ | count | item 781 absent |
| `employment_formal_hired` | item 782 `b8c9` | Σ | count | item 782 absent |
| `employment_informal_hired` | item 783 `b8c9` | Σ | count | — |
| `employment_unpaid_family` | item 784 `b8c9` | Σ | count | — |
| `employment_other_workers` | item 785 `b8c9` | Σ | count | — |
| `employment_voluntary` | item 791 `b8c9` | Σ | count | — |
| `employment_contractor_based` | item 792 `b8c9` | Σ | count | — |
| `employment_shg_members` | item 793 `b8c9` | Σ | count | — |
| `employment_male_count` | `b8c3`+`b8c6` over 781-785 | Σ FT-M + PT-M | count | — |
| `employment_female_count` | `b8c4`+`b8c7` | Σ FT-F + PT-F | count | — |
| `employment_transgender_count` | `b8c5`+`b8c8` | Σ FT-TG + PT-TG | count | — |
| `employment_full_time_count` | `b8c3`+`b8c4`+`b8c5` | Σ over 781-785 | count | — |
| `employment_part_time_count` | `b8c6`+`b8c7`+`b8c8` | Σ over 781-785 | count | — |
| `l9_record_present` / `l9_record_count` | presence | — | boolean / count | — |

**Audit-only:** gender and transgender splits are flagged for fairness post-hoc (Rule 14) — not used as clustering features.

Coverage of L2: **100%** (712,651).

---

## L10 — Block 9 compensation to workers (12 features)

Vol II Block 9 (p.36). Items 901-939. Grand-total item **939** preferred; fallback Σ over {909, 919, 929} or (for finer detail) components.

| Feature | Source | Formula | Unit | Missing when |
|---|---|---|---|---|
| `compensation_total_rs` | `asuseL10.csv` `b8c3` at 939 | prefer 939; fallback Σ {909, 919, 929} | Rs. | no L10 record |
| `compensation_total_from_939` | `b8c3` at 939 | audit | Rs. | — |
| `compensation_total_from_components` | Σ over {909, 919, 929} | audit | Rs. | — |
| `compensation_cash_kind_rs` | item 909 (= Σ 901..903) | Σ | Rs. | — |
| `compensation_social_security_rs` | item 919 (= Σ 911..912) | Σ | Rs. | — |
| `compensation_welfare_rs` | item 929 | Σ | Rs. | — |
| `compensation_working_owner_cash_rs` | item 901 | Σ | Rs. | — |
| `compensation_formal_hired_cash_rs` | item 902 | Σ | Rs. | — |
| `compensation_informal_hired_cash_rs` | item 903 | Σ | Rs. | — |
| `compensation_distinct_items_count` | | `nunique(b9c2)` over components | count | — |
| `l10_record_present` / `l10_record_count` | | — | boolean / count | — |

Coverage of L2: **27.6%** (196,650). Enterprises without compensation reporting → `NaN` (Rule 6).

---

## L11 — Block 10 fixed assets (10 features, corrected)

Vol II Block 10 column header (CORRECTED semantics, D1):
- `b10c3` = market value of **OWNED** assets at last date (stock, Rs.).
- `b10c4` = market value of **HIRED** assets at last date (stock, Rs.).
- `b10c5` = **net additions to owned assets** during last 365 days (flow, can be negative).
- `b10c6` = **rent / rental payable on hired assets** for the reference period (flow).

Items: **1001-1007** components; **1008** subtotal; **1011/1012** depreciation (provisional); **1019** grand total.

| Feature | Source | Formula | Unit | Missing when |
|---|---|---|---|---|
| `fixed_assets_owned_market_value_rs` | `b10c3` | prefer item 1019; fallback Σ over 1001-1007 | Rs. | no L11 record |
| `fixed_assets_owned_market_value_rs_from_1019` | `b10c3` at 1019 | audit | Rs. | — |
| `fixed_assets_owned_market_value_rs_from_components` | Σ over 1001-1007 | audit | Rs. | — |
| `fixed_assets_hired_market_value_rs` | `b10c4` | prefer 1019; fallback Σ over 1001-1007 | Rs. | — |
| `fixed_assets_hired_market_value_rs_from_1019` | `b10c4` at 1019 | audit | Rs. | — |
| `fixed_assets_hired_market_value_rs_from_components` | Σ `b10c4` over 1001-1007 | audit | Rs. | — |
| `fixed_assets_net_additions_owned_rs` | `b10c5` | Σ over 1001-1007 (components only; can be negative) | Rs. | no L11 record |
| `fixed_assets_rent_payable_hired_rs` | `b10c6` | Σ over 1001-1007 | Rs. | no L11 record |
| `fixed_assets_distinct_categories` | `b10c2` | `nunique` over components | count | — |
| `fixed_assets_depreciation_rs` | items 1011+1012 | Σ across all four value columns within depreciation items (PROVISIONAL — audit only) | Rs. | no depreciation row |
| `l11_record_present` / `l11_record_count` | presence | — | boolean / count | — |

Coverage of L2: **98.1%** (699,189). **Missing never replaced with zero (Rule 7).**

---

## L12 — Block 11 + 11.1 loans (12 features, corrected)

Vol II Block 11 outstanding (sources 1101-1113; subtotal **1119**); **item 1120** is a code {1,2,3}, NOT a rupee value; Block 11.1 advanced (1121-1122; subtotal **1129**). Decision D2: outstanding grand total prefers **1119**, NOT 1129.

| Feature | Source | Formula | Unit | Missing when |
|---|---|---|---|---|
| `outstanding_loan_total_rs` | `asuseL12.csv` `b11c3` at 1119 | prefer 1119; fallback Σ `b11c3` over 1101-1113 | Rs. | no L12 record |
| `outstanding_loan_total_from_1119` | `b11c3` at 1119 | audit | Rs. | item 1119 absent |
| `outstanding_loan_total_from_components` | Σ `b11c3` 1101-1113 | audit | Rs. | all components absent |
| `outstanding_loan_interest_total_rs` | `b11c4` 1101-1113 | Σ | Rs. | — |
| `loans_source_count` | 1101-1113 only (1120 excluded) | `nunique(b11c2)` over components | count | — |
| `loans_collateral_free_or_subsidized_any` | item 1120 `b11c3` | `True` if any row has `b11c3 ∈ {1,2}` | boolean | item 1120 absent |
| `loans_advanced_total_rs` | `b11c3` at 1129 | prefer 1129; fallback Σ `b11c3` over 1121-1122 | Rs. | no advanced record |
| `loans_advanced_from_1129` | `b11c3` at 1129 | audit | Rs. | — |
| `loans_advanced_from_components` | Σ over 1121-1122 | audit | Rs. | — |
| `loans_advanced_interest_total_rs` | `b11c4` 1121-1122 | Σ | Rs. | — |
| `l12_record_present` / `l12_record_count` | presence | — | boolean / count | — |

**Item 1120 is explicitly excluded from all monetary sums** (its `b11c3` is a code, not rupees). Coverage of L2: **10.4%** (74,241). **`NaN` never zero-filled (Rule 7).**

---

## L15 — Block 13 ICT usage (22 binary features)

Vol II Block 13 (ICT). One row per establishment already. Items **1325** and **1326** are excluded (decision **D9**, PROVISIONAL — pending documentation).

Encoding: raw ∈ `{1}` → `True`; raw ∈ `{2}` → `False`; else → `pd.NA`.

| Feature | Source item | Meaning |
|---|---|---|
| `ict_has_web_presence` | `b13i1301` | Enterprise has a web presence |
| `ict_has_intranet` | `b13i1302` | Intranet in use |
| `ict_received_orders_internet` | `b13i1303` | Received orders via internet |
| `ict_placed_orders_internet` | `b13i1304` | Placed orders via internet |
| `ict_connection_narrowband` | `b13i1305` | Narrowband internet connection |
| `ict_connection_fixed_broadband` | `b13i1306` | Fixed broadband |
| `ict_connection_mobile_broadband` | `b13i1307` | Mobile broadband |
| `ict_has_lan` | `b13i1308` | LAN |
| `ict_has_extranet` | `b13i1309` | Extranet |
| `ict_item_1311`..`ict_item_1319` | `b13i1311`..`b13i1319` | Items without finalised verbatim label (kept for later naming) |
| `ict_recruitment_via_internet` | `b13i1321` | Recruitment via internet |
| `ict_staff_training` | `b13i1322` | ICT staff training activities |
| `ict_item_1323`, `ict_item_1324` | `b13i1323`, `b13i1324` | Items without finalised verbatim label |
| `l15_record_present` | presence | True if a row exists |

Coverage of L2: **45.2%** (321,855). **Items 1325 and 1326 are excluded.**

---

## Blocked / deferred (NOT in the master, by decision)

- **L4** (Block 3 purchases) — D5: structure under review; to be revisited after a dictionary pass on the Block 3 column names.
- **L14** — D5: likely a Block 7 duplicate or Block 12 inventories; blocked until semantics are confirmed with Vol II.
- **L1 / L13 / L16** — D6: audit-only tables; not integrated as features.
- **L15 items 1325, 1326** — D9: excluded until verbatim labels are confirmed.

Each deferred table has an audit column-set review pending before it can be added to a future master revision.

---

## Invariants enforced in Stage 2

1. Composite establishment keys preserved as `string` with original lengths (Rule 4).
2. Raw CSVs untouched (Rule 2).
3. No automatic imputation; no zero-fill on L11/L12 (Rules 6, 7).
4. No clipping or winsorisation (Rule 8).
5. `mlt` (survey multiplier) treated as metadata, never as a within-establishment weight (Rule 7).
6. L2 row count = **712,651** preserved across every merge.
7. L6 orphan rows (32,806) preserved separately; **not** in the master.
8. Item 1120 excluded from all monetary sums.
9. L12 outstanding headline prefers item 1119 (not 1129).
10. L11 column semantics corrected to owned MV / hired MV / net additions / rent payable.
11. L8 corrected to Block 7 (GVA/NVA), not Block 12 inventories.
12. L9 items 781-793 (Block 8 employment), not 901-939 (those are L10 Block 9 compensation).
13. L7 features never named "export" — is_exporter derives only from L2 `b2i220` (G8).
14. L15 items 1325 and 1326 excluded (D9).
15. Gender, transgender, social-group, religion columns are held out of initial clustering features (Rules 13, 14).

Validation: 25 contract tests in `tests/test_aggregation_contracts.py` all pass.
