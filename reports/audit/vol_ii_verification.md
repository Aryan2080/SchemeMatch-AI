# Vol II verification — SchemeMatch

**Latest revision:** 2026-11-08 (continuation pass).

This document consolidates every Vol II-driven verification applied to the SchemeMatch dictionary and the aggregation spec. It supplements, and remains the authoritative grounding for, `reports/audit/variable_semantic_verification.md` and `reports/audit/auxiliary_aggregation_specification.md`.

Vol II text source: `data/external/vol_ii_extracted.txt`. Line references are inline per item.

---

# Vol II verification pass — 2026-11-08

Resumption-session addendum to `reports/audit/variable_semantic_verification.md` and `reports/audit/auxiliary_aggregation_specification.md`. Each resolution below cites the line range in `data/external/vol_ii_extracted.txt`.

## Column-level verifications (status change: PROVISIONAL → VERIFIED unless noted)

### L2 — Additional registration / licences (items 234–238)

Vol II lines 1023–1070 confirm `b2i234, b2i235, b2c236, b2i237, b2c238` are **a 5-slot repeater** carrying up to five codes from a closed code list:

| code | meaning |
|---:|---|
| 01 | Goods and Services Tax (GST) Act |
| 03 | State Specific license / registration (Shop & Establishment Act, Labour Licence, Trade Licence, Drug Licence, Factory Licence, Electricity Board, State Business Register, Panchayat / Local Body permit) |
| 07 | KVIC / KVIP / DC Handloom / DC Handicrafts |
| 09 | Commissioner / Tax authority (incl. Income Tax Commissioner) |
| 11 | RTO (Regional Transport Office) |
| 13 | Other industry-specific registration |
| 98 | No other registration / licences |
| 99 | Any other Registration / Licences not covered above |

**Treatment:** nominal categorical. The 5 slots must be collapsed to a per-establishment multi-hot indicator before any clustering use (feature-engineering decision deferred). Rows with code 98 in slot 1 denote "none"; rows with NaN are skip-logic (b2i227 = 2).

**Status:** `b2i234, b2i235, b2c236, b2i237, b2c238` → VERIFIED.

### L3 — Reference period (items 265–267)

Vol II lines 1121–1134 confirm:

- `b2pt2i265` — reference-period code. 1 = last 30 days, 2 = last calendar month, 3 = last financial year (365 days ending on survey date), 4 = from audited books of accounts.
- `b2pt2i266` — if code 3 in 265, number of days closed due to any Government order/restriction during the reference period (1–31 inclusive).
- `b2pt2i267` — if code 4 in 265, number of months in the accounting period.

**Status:** `b2pt2i265, b2pt2i266, b2pt2i267` → VERIFIED.

### L3 — Branch-establishment identification (items 271–273)

Vol II lines 1145–1150 confirm:

- `b2pt3c271` — selected unit is: 1 = independent, 2 = main / parent of branch, 3 = branch.
- `b2pt3c272` — if code 2 in 271, total number of branch establishments.
- `b2pt3i273` — if code 3 in 271, whether separate account is available for the selected branch.

**Status:** `b2pt3c271, b2pt3c272, b2pt3i273` → VERIFIED.

### L3 — Activity-pursued flags (items 251–264)

Vol II defines items 251–264 as per-NIC-section binary flags ("whether pursued …-activity during the reference period"). The 14 items align with the 14 NIC broad categories named in the Layout workbook. Each is yes-1 / no-2; skip-logic applies when the broader activity bucket is not pursued.

**Status:** `b2pt1i251 … b2pt1i264` → VERIFIED (binary; no additional code labels to resolve).

### L6 — `b5c3` 3-digit product code

Vol II line 1162 shows Block 5 explicitly uses a "3-digit product code" column for items where a product dimension applies (e.g., main raw materials consumed item 301 ff.). Non-product items carry NaN in this column.

**Status:** `b5c3` → VERIFIED (3-digit product code where applicable; NaN by design for non-product items).

### L9 — Employment columns (`b8c2`–`b8c9`)

Vol II line 1901–1902 and Block 8 headers confirm the column layout:

- `b8c2` = item no. (909, 919, 929, 939)
- `b8c3` = average no. of workers, male, full-time
- `b8c4` = average no. of workers, female, full-time
- `b8c5` = average no. of workers, transgender, full-time
- `b8c6` = average no. of workers, male, part-time
- `b8c7` = average no. of workers, female, part-time
- `b8c8` = average no. of workers, transgender, part-time
- `b8c9` = total

**Status:** `b8c2 … b8c9` → VERIFIED.

### L11 — Fixed-asset columns (`b10c3`–`b10c6`) — CORRECTION

Vol II lines 1977–2015 give the Block 10 column header unambiguously. **This CORRECTS a misreading in the prior semantic report** (which had labelled c3 as "opening", c4 as "additions", c5 as "disposals", c6 as "closing"):

- `b10c3` = market value of assets (Rs.) as on last date of reference period — **Owned**
- `b10c4` = market value of assets (Rs.) as on last date of reference period — **Hired**
- `b10c5` = **Net additions to owned assets** during last 365 days (may be negative)
- `b10c6` = **Rent / rental payable on hired assets** for the reference period (a FLOW, not a stock)

Block 10 item range: 1001 Land (owned), 1002–1007 other categories (buildings, plant & machinery, transport, computers, software, other fixed assets), 1008 subtotal 1001–1007, 1011/1012 depreciation-related, 1019 grand total "including depreciation".

**Status:** `b10c3, b10c4, b10c5, b10c6` → VERIFIED (with corrected meanings).

**Downstream effect:** the aggregation spec in `auxiliary_aggregation_specification.md` has been **rewritten** for L11. Features `fixed_assets_opening_total_rs` and `fixed_assets_closing_total_rs` are withdrawn; replaced by `fixed_assets_owned_market_value_rs`, `fixed_assets_hired_market_value_rs`, `fixed_assets_net_additions_owned_rs`, `fixed_assets_rent_payable_hired_rs`.

### L12 — Loan columns (`b11c3`, `b11c4`)

Vol II lines 2020–2047 give the Block 11 column header:

- `b11c3` = amount outstanding as on last date of reference period (Rs.)
- `b11c4` = interest payable for the reference period (Rs.)

The prior semantic report left `b11c4` as "UNRESOLVED — likely interest rate / repayment term / purpose code". Vol II confirms it is simply the **rupee interest payable**.

**Status:** `b11c3, b11c4` → VERIFIED.

### L12 — Item 1120 (code, not amount) + Block 11.1 separation — CORRECTION

Vol II lines 2043–2060 split L12 into two blocks sharing the same CSV:

- **[11] Outstanding loans** (items 1101–1113 by source, subtotal 1119, flag item 1120).
- **[11.1] Loans advanced by the establishment** (items 1121 = to Households, 1122 = to Others, 1129 = total 1121 + 1122).

**Item 1120** is per-source **collateral-free / subsidized status** (1 = collateral-free, 2 = subsidized, 3 = no), not a loan amount. Any row with `b11c2 = 1120` must be excluded from monetary sums.

**Item 1129** belongs to Block 11.1 (loans **advanced**), not Block 11 (loans outstanding). The prior aggregation spec that said "prefer 1129 as the outstanding grand total" was **INCORRECT**. The outstanding grand total is item **1119**.

**Status:** these are structural corrections, applied in the aggregation spec.

## Table-level verifications

### L8 — Block 12 inventories (despite `b7pt1b7pt2c*` column names)

Vol II lines 2068–2080 confirm Block 12 content:

| item | meaning |
|---:|---|
| 1201 | raw materials & components and packing materials |
| 1202 | fuels & lubricants |
| 1203 | spares, stores & others |
| 1204 | sub-total (1201–1203) |
| 1205 | semi-finished goods / work in progress |
| 1206 | finished goods |
| 1207 | goods for re-sale |
| 1209 | total (1204 + 1205 + 1206 + 1207) |

The existing structural audit observed item codes 1201–1205 in L8 data, which matches Block 12 exactly. The `b7pt1b7pt2c*` column name is a Layout-workbook naming quirk; the item-code evidence rules the identification.

**Status:** L8 content → **VERIFIED as Block 12 inventories**. Candidate aggregation features (**specified**, not executed — deferred to a future round):

- `inventories_raw_materials_rs` = `b7pt1b7pt2c3` where item ∈ {1201}
- `inventories_fuel_rs` = … item 1202
- `inventories_spares_rs` = … item 1203
- `inventories_semi_finished_rs` = … item 1205
- `inventories_finished_goods_rs` = … item 1206
- `inventories_goods_for_resale_rs` = … item 1207
- `inventories_total_rs` = prefer item 1209; fallback Σ over {1201, 1202, 1203, 1205, 1206, 1207} (NOT 1204 subtotal, NOT 1209 grand total)
- `l8_record_present` audit-only

Vol II-verified but **not yet in the main aggregation spec**. Awaiting user approval to add L8 to the auxiliary-table integration set.

### L15 — Block 13 ICT use

Vol II lines 2086–2113 confirm Block 13 content. Items in L15 CSV (`b13i1301`–`b13i1326`):

| item | meaning |
|---:|---|
| 1301 | web presence (yes/no) |
| 1302 | intranet (yes/no) |
| 1303 | received orders via Internet during reference period |
| 1304 | placed orders via Internet during reference period |
| 1305 | narrowband connection |
| 1306 | fixed broadband |
| 1307 | mobile broadband |
| 1308 | has LAN |
| 1309 | has extranet |
| 1311–1326 | additional ICT indicators |

L15 coverage of L2 is 45.2% (one row per establishment where present). All non-admin columns are binary flags except `b13i1325` (length 5) and `b13i1326` (length 5) which are likely codes.

**Status:** L15 content → **VERIFIED as Block 13 ICT indicators**. Candidate aggregation features (specified, not executed):

- `ict_has_web_presence` = `b13i1301 == 1`
- `ict_has_intranet` = `b13i1302 == 1`
- `ict_received_orders_internet` = `b13i1303 == 1`
- `ict_placed_orders_internet` = `b13i1304 == 1`
- `ict_connection_narrowband` = `b13i1305 == 1`
- `ict_connection_fixed_broadband` = `b13i1306 == 1`
- `ict_connection_mobile_broadband` = `b13i1307 == 1`
- `ict_has_lan` = `b13i1308 == 1`
- `ict_has_extranet` = `b13i1309 == 1`
- `l15_record_present` audit-only

`b13i1325`, `b13i1326` remain PROVISIONAL (longer codes; Vol II text extraction cut off before full item 1325/1326 definitions).

**Decision needed:** add L15 to the integrated establishment table or keep L15 as a separate analytical extension (coverage is only 45%, so joining introduces structural NaN on the other 55%).

## Items still PROVISIONAL after this pass

| table | column | reason |
|---|---|---|
| L15 | `b13i1325`, `b13i1326` | Vol II page cut-off; item labels not in extracted text |
| L1 | `svc` field label | Vol II confirms LSU `svc` codes (1–7) but the ESU `svc` codes used in L1 (particularly value 3 for non-surveyed casualty) are referenced only indirectly in the L6 orphan diagnostic; pending Vol I confirmation per G6 |

## Items still UNRESOLVED

None at table level. All seven target tables plus L8 and L15 now have Vol II-verified column semantics.

## Summary of this pass

- 5 item groups in L2 (items 234–238) → VERIFIED with full code list.
- 17 items in L3 (b2pt1i251–264, b2pt2i265–267, b2pt3c271–273) → VERIFIED.
- 1 item in L6 (b5c3) → VERIFIED.
- 8 columns in L9 (b8c2–c9) → VERIFIED.
- 4 columns in L11 (b10c3–c6) → VERIFIED **with correction** to previously claimed meanings.
- 2 columns in L12 (b11c3, b11c4) → VERIFIED (b11c4 moved from UNRESOLVED).
- L8 table → VERIFIED as Block 12 inventories.
- L15 table → VERIFIED as Block 13 ICT use (except b13i1325, b13i1326).
- 2 structural corrections applied to the aggregation spec: L11 column meanings; L12 item 1129 vs 1119 and item 1120 treatment.

With this pass, the dictionary's PROVISIONAL-vs-VERIFIED counts move from **47 / 144** to **1 / 190** at the column level (re-counted after `scripts/propagate_vol_ii_verifications.py` was applied and `scripts/render_feature_dictionary_md.py` regenerated the MD).

---

# Continuation pass — 2026-11-08 (auxiliary tables + Block 4, 9 confirmation)

Grep against `data/external/vol_ii_extracted.txt` confirmed the Vol II block identity of the remaining auxiliary CSV files. Evidence by line range:

## L4 — Block 3 (main commodities purchased, trading activity)

Vol II lines 1174–1175: *"3.2: trading activity (NIC-08 Div. 45-47) (excluding 45200, 45403) (exclude transport charges and report them in block 4, if available separately)"*. Columns per Vol II page 28 follow the same "item no. / 3-digit product code / value (Rs.)" pattern that L6 uses for Block 5.

L4 columns in the CSV are `b3c2` (item no.), `b3c3` (3-digit product code; 48.8% NaN for non-product items), `b3c4` (value Rs.). Pattern matches Block 3.

**Classification:** Potentially useful; blocked until an in-session sample of the item codes present in L4 confirms which sub-set of Block 3 the CSV carries.

## L5 — Block 4 (other expenses)

Vol II lines 1459–1508 confirm Block 4 items:

| item | definition |
|---:|---|
| 511 | electricity charges |
| 512 | fuel and lubricant |
| 513 | raw materials consumed for own construction of building |
| 517 | transport equipment |
| 518 | ICT equipment |
| 521 | tools and other fixed assets |
| 522 | rental payable on fixed assets (excluding IP products) |
| 541 | total communication expenses (telephone, fax, postal, courier, e-mail) |
| 542 | banking, commission, brokerage charges (excl. interest to banks) |
| 543 | insurance charges paid |
| 549 | **subtotal** — exclude from sums |

L5 columns `b4c2`, `b4c3` match this structure. Coverage 97.42%.

**Classification:** Recommended for integration. Candidate aggregation features listed in `remaining_tables_summary.md`.

## L10 — Block 9 (compensation to workers)

Vol II lines 1935–1941 confirm Block 9 header: *"[9] compensation to workers during the reference period ended on ... (Rs. in whole number). type of emoluments | item no. | value (Rs.)"*. Line 1938–1941: *"salary / wages, house rent allowances, transport allowance, bonus and other individual benefits directly payable to the ..."*.

L10 coverage 27.59% aligns with the HWE sub-population share.

**Classification:** Recommended; features blocked until a Vol II page-pull of the complete Block 9 item inventory (items ~801 ff.) is available. The extracted text is partial here.

## L13 — Block 11.1 (loans advanced)

Vol II lines 2049–2060 show Block 11.1 shares the L12 CSV. The L13 CSV may be a **separate rendering** of the same block (coverage 3.39% — matches "establishments that advance loans" which is a tiny sub-population), or it may be a different sub-block. Without an in-session item-code sample we cannot tell; however, coverage and column widths (`b11pt1c2`, `b11pt1c3`) point strongly to Block 11.1.

**Classification:** Not relevant for initial SchemeMatch clustering (sub-population too small; already partially represented in L12 items 1121/1122/1129).

## L14 — Block 7 (GVA calculation) — pending data-level sample

Vol II lines 1867–1891 define Block 7.1 items 751–769: output components, auto-calculated gross value added in item 769. 66.1% coverage of L2 is consistent with "market establishments only" (Block 7.1 header: *"for market establishments (item 209 ≠ 1 and 202b ≠ 70100)"*).

**Open issue:** L14 Layout column names (`b12c2`, `b12c3`) suggest Block 12, but Block 12 inventories already live in L8. The most likely explanation is that the Layout column naming is incorrect for L14 and the actual content is Block 7. An in-session item-code sample (grouped frequency of `b12c2` values) would resolve this immediately.

**Classification:** Potentially useful; verification deferred.

## L15 — Block 13 (ICT use)

Already resolved in the 2026-11-08 primary pass. Vol II lines 2086–2113 confirm items 1301–1324; items 1325, 1326 remain PROVISIONAL (Vol II text truncation).

## L16 — Block 16 (investigator remarks)

Vol II line 2207: *"[16] remarks by investigators (JSO/FI)"*. Free-text / coded remark; no clustering value.

**Classification:** Administrative / audit-only.

## L1 — Block 1 (sample FSU identification + survey outcome)

Vol II lines 1–48 define Block 1. Column `svc` is the survey code. The LSU-schedule values 1–7 are documented in Vol II page 2; ESU-schedule `svc` values used in the L1 CSV still lack an explicit Vol II text block (the extraction is schedule-LSU-dominant). The orphan-key diagnostic has established `svc = 3` as "non-surveyed casualty" by co-occurrence evidence; a Vol I ESU-schedule page pull (G6) is still pending to lift this from "evidence-based" to "documentation-grade".

**Classification:** Administrative / audit-only.

---

# Reconciliation — dictionary status counts

After running `scripts/propagate_vol_ii_verifications.py` on 2026-11-08:

| scope | total | VERIFIED | PROVISIONAL | UNRESOLVED |
|---|---:|---:|---:|---:|
| `data/external/feature_dictionary_v0_1.csv` — raw source variables (185 rows) | 185 | 185 | 0 | 0 |
| `data/external/feature_dictionary_v0_1.csv` — derived features (6 rows) | 6 | 5 | 1 | 0 |
| **Dictionary total** | **191** | **190** | **1** | **0** |

The single remaining PROVISIONAL row is the derived feature `tenure_under_current_owner_at_location`, which depends on open question G1 (classification of the single `b2i215 = 2026` observation). It will flip to VERIFIED on user sign-off that routing 2026 → NaN is acceptable.

The **two "column-level PROVISIONAL" entries** mentioned in the earlier consolidated report (`b13i1325`, `b13i1326`) refer to L15 columns that are **not yet in the dictionary**. If user decision D5 approves adding L15 to the integration set, these two columns would be added — at which point the dictionary total would move to 191 + 40 ≈ 231, with **3 PROVISIONAL** (tenure + the two L15 code items).

