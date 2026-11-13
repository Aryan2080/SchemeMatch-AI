# Remaining-table relevance assessment

**Revised 2026-11-08.** This supersedes the prior provisional summary. Each of the nine tables outside the originally scoped SchemeMatch seven (L2, L3, L6, L7, L9, L11, L12) is now classified into one of four categories, with Vol II / in-session evidence per table.

## Classification scheme

1. **Recommended for integration** — Vol II-verified semantics; carries establishment-level signal relevant to SchemeMatch; aggregable to one row per establishment key; adds features not already represented in the scoped seven.
2. **Potentially useful, subject to further verification** — plausible value but a Vol II / in-session confirmation is still needed before committing to feature creation.
3. **Administrative or audit-only** — use for frame diagnostics, join integrity, or data-quality checks only; not a source of clustering features.
4. **Not relevant to the current SchemeMatch objective** — carries no signal that materially improves clustering of establishment profiles.

Rules of engagement for every table below:

- Raw CSV is not modified (Rule 1).
- Missing-record ≠ zero. An establishment absent from an auxiliary table produces NaN on all features from that table after the left join (Rules 2, 3).
- Candidate features are proposed, not executed. Execution requires user approval.
- Sensitive attributes remain held out of the initial clustering feature matrix (Rule 6).

---

## Classification summary

| Table | Block | Rows | Unique keys | L2 coverage | Classification |
|---|---|---:|---:|---:|---|
| L1  | Block 1 (survey admin) | 729,054 | 729,054 | 100.0% + 16,403 orphan keys | **3 — Administrative / audit-only** |
| L4  | Block 3 (main commodities purchased, trading activity) | 2,894,175 | 691,558 | 97.04% | **2 — Potentially useful, subject to Vol II item-code sample** |
| L5  | Block 4 (other expenses) | 4,497,572 | 694,236 | 97.42% | **1 — Recommended for integration** |
| L8  | Block 12 (inventories) | 2,459,852 | 712,651 | 100.0% | **1 — Recommended for integration** |
| L10 | Block 9 (compensation to workers) | 683,196 | 196,650 | 27.59% | **1 — Recommended for integration** (HWE sub-population only) |
| L13 | Block 11.1 (loans advanced by establishment) | 49,596 | 24,130 | 3.39% | **4 — Not relevant for initial SchemeMatch clustering** (niche sub-population already captured in L12) |
| L14 | Block 7 / possibly Block 12 (needs data-level item-code sample) | 1,656,109 | 471,099 | 66.11% | **2 — Potentially useful, subject to verification** |
| L15 | Block 13 (ICT use) | 321,855 | 321,855 | 45.16% | **1 — Recommended for integration** |
| L16 | Block 16 (investigator remarks) | 2,124,575 | 708,223 | 99.37% + 46 orphan keys | **3 — Administrative / audit-only** (free text / meta — not feature material) |

---

## Per-table detail

### L1 — Classification 3 (administrative / audit-only)

- **Vol II source:** Block 1 — identification of sample FSU and survey outcome (Vol II page 2).
- **Content columns (from Layout):** `svc` (survey code), `stc` (status code), `b1i8` (reason for original sample not surveyed), `b1i9` (response code), `infcode` (informant code), `date`, `time`, plus admin keys.
- **Measurement units and permitted codes:** `svc` is a single-digit code (LSU-schedule: 1 inhabited, 2 uninhabited, 3 zero-case, 4-6 for substitutes, 7 casualty). ESU-schedule `svc` codes still need a Vol I pull for authoritative labelling, but the diagnostic co-occurrence has established `svc = 3` as the non-surveyed casualty marker in this file (G6 open question).
- **Economic characteristic?** No — this table describes **survey process** (whether and why an establishment was surveyed).
- **Applicability / skip logic:** `b1i8` is 96.5% missing because it is only populated when the original sample was not surveyed.
- **Coverage:** 100% of L2 keys present, plus 16,403 **orphan keys** (establishments in L1 but not L2) corresponding to `svc = 3` casualties — confirmed by the L6 orphan diagnostic.
- **Missingness interpretation:** NaN in `b1i8` means "the original sample WAS surveyed". NaN in `stc` (2.2%) is minor, probably clerical.
- **Potential usefulness:** critical for frame-integrity diagnostics (resolves the 32,806 orphan L6 rows); not clustering material.
- **Redundancy:** `svc` is unique to L1; not available elsewhere.
- **Aggregable to one row per establishment?** Already one row per key.
- **Initial feature eligibility:** none.

### L4 — Classification 2 (needs verification)

- **Likely Vol II block:** Block 3 — main commodities / main raw materials purchased for trading activity (NIC 45–47) — items 301 ff., 3-digit product code, and value in Rs.
- **Content columns:** `b3c2` (item no.), `b3c3` (3-digit product code; 48.8% missing for items without product dimension), `b3c4` (value Rs.).
- **Measurement units and permitted codes:** Rs. for `b3c4`; item codes in the 300-series (not yet sampled from the actual CSV in this session).
- **Economic characteristic?** Yes — inputs/purchases describe cost structure.
- **Applicability / skip logic:** applicable to establishments pursuing trading or input-intensive manufacturing (NIC 45–47 trading per Vol II page 28).
- **Coverage:** 691,558 / 712,651 = **97.04%** of L2.
- **Missingness interpretation:** NaN in `b3c3` is skip-logic for non-product items (follows the same pattern as L6 `b5c3`).
- **Potential usefulness:** complements L6 (receipts) with input-side counterpart; useful for input-cost profiling and value-added construction.
- **Redundancy:** overlaps with L5 (other expenses) — need to confirm which block owns which sub-set before adding both.
- **Aggregable to one row per establishment?** Yes, via Σ `b3c4` over Vol II-confirmed component items.
- **Initial feature eligibility:** candidate `purchases_total_rs`, `purchases_distinct_items_count`, `l4_record_present` — **blocked** until an in-session sample of actual item codes confirms which block L4 holds and establishes the component/subtotal split.

### L5 — Classification 1 (recommended)

- **Vol II source:** Block 4 — other expenses during the reference period (Vol II page ~27, items 511–549). Example confirmed items: 511 electricity charges, 512 fuel and lubricant, 513 raw materials consumed for own construction of building, 517 transport equipment, 518 ICT equipment, 521 tools and other fixed assets, 522 rental payable on fixed assets, 541 total communication expenses, 542 banking/commission/brokerage charges, 543 insurance charges. Series contains subtotal 549.
- **Content columns:** `b4c2` (item no.), `b4c3` (value in Rs.). No product-code column.
- **Measurement units:** Rs. for `b4c3`.
- **Economic characteristic?** Yes — operating-expense structure.
- **Applicability / skip logic:** virtually every establishment has at least one Block 4 entry (97.4% coverage).
- **Coverage:** 694,236 / 712,651 = **97.42%**.
- **Missingness interpretation:** zero missingness on content columns (all 4.5M rows carry a value). An establishment absent from L5 reported no Block 4 expenses — still treat as NaN after the join (Rule 3 by analogy — do not infer "zero expenses" from "no record").
- **Potential usefulness:** **high.** Operating-expense profile is a direct SchemeMatch signal — government schemes for marginalised entrepreneurs frequently reference specific expense classes (electricity, rent, communication).
- **Redundancy:** complements L4 (purchases) and L10 (compensation to workers); not duplicated elsewhere. Item 522 "rental payable on fixed assets" overlaps conceptually with L11 `b10c6` (rent on hired fixed assets) — worth a reconciliation check.
- **Aggregable to one row per establishment?** Yes.
- **Candidate features:**
  - `opex_total_rs` — Σ `b4c3` over components (exclude 549 subtotal).
  - `opex_electricity_rs` — item 511.
  - `opex_fuel_rs` — item 512.
  - `opex_communication_rs` — item 541.
  - `opex_banking_commission_rs` — item 542.
  - `opex_insurance_rs` — item 543.
  - `opex_rental_fixed_assets_rs` — item 522.
  - `opex_distinct_items_count`, `l5_record_present` (audit-only).

### L8 — Classification 1 (recommended)

Already resolved in this session as **Block 12 inventories** despite the Layout column-name quirk (`b7pt1b7pt2c*`). Full spec in `vol_ii_verification.md` §L8.

- **Content columns:** `b7pt1b7pt2c2` (item no.), `b7pt1b7pt2c3` (value Rs.).
- **Permitted item codes:** 1201 raw materials/components/packing; 1202 fuels/lubricants; 1203 spares/stores; **1204 subtotal (1201–1203)**; 1205 semi-finished/WIP; 1206 finished goods; 1207 goods for re-sale; **1209 grand total (1204+1205+1206+1207)**.
- **Coverage:** 100%.
- **Missingness:** zero in content columns. Establishments absent from L8 are rare; left-join NaN is preserved (Rule 3).
- **Potential usefulness:** inventory stock is a working-capital signal directly relevant to scheme eligibility.
- **Redundancy:** not covered elsewhere.
- **Aggregable:** yes — one row per establishment with 6 inventory-class features + total.
- **Candidate features:** `inventories_raw_materials_rs`, `inventories_fuel_rs`, `inventories_spares_rs`, `inventories_semi_finished_rs`, `inventories_finished_goods_rs`, `inventories_goods_for_resale_rs`, `inventories_total_rs` (prefer item 1209; fallback Σ over {1201,1202,1203,1205,1206,1207}), `l8_record_present`.

### L10 — Classification 1 (recommended, HWE sub-population)

- **Vol II source:** Block 9 — compensation to workers (Vol II page ~36). Items 801 ff. covering wages/salaries, HRA, transport allowance, bonus, PF/ESI contributions, pension, gratuity.
- **Content columns:** `b9c2` (item no.) but the Layout mapping file labels it `b8c3` and `b9c2` — need in-session item-code sampling to confirm the content column layout, but Vol II page [9] clearly defines wages/compensation line items.
- **Measurement units:** Rs. for the value column.
- **Economic characteristic?** Yes — labour-cost profile for establishments with hired workers.
- **Applicability / skip logic:** applicable only to establishments that pay compensation — i.e. HWEs and a subset of OAEs with hired labour. Hence the 27.6% coverage (matches the HWE share observed in L2 `b2i213`).
- **Coverage:** 196,650 / 712,651 = **27.59%**.
- **Missingness interpretation:** NaN on L10-derived features is **not** "zero compensation"; it is "has no hired workers" (OAE or HWE with family labour only). Do not impute zero (Rules 2, 3).
- **Potential usefulness:** labour-cost per worker is a direct economic profile dimension and often a scheme eligibility axis.
- **Redundancy:** complements L9 (headcounts) with the Rs. value counterpart. Not covered by any other table.
- **Aggregable:** yes.
- **Candidate features:** `compensation_total_rs`, `compensation_wages_salaries_rs`, `compensation_bonus_rs`, `compensation_pf_pension_rs`, `l10_record_present`. All **blocked** until a Vol II page pull confirms the exact item code inventory for Block 9.

### L13 — Classification 4 (not relevant)

- **Vol II source:** Block 11.1 — loans **advanced** by the establishment (items 1121 to Households, 1122 to Others, 1129 total). Columns labelled `b11pt1c2`, `b11pt1c3`.
- **Coverage:** 24,130 / 712,651 = **3.39%** — niche sub-population of establishments that act as lenders.
- **Potential usefulness:** very low for mainstream SchemeMatch clustering (99.6% of establishments have no entry here). Already partially represented in L12 under items 1121/1122/1129 — adding L13 would duplicate without adding establishments.
- **Classification rationale:** keep for completeness of the data model but **exclude from the clustering feature set**. If a specialised "lenders" sub-cluster is later needed, L13 can be loaded on demand.

### L14 — Classification 2 (needs data-level verification)

- **Layout naming:** columns `b12c2`, `b12c3` — suggesting Block 12 inventories.
- **Conflict:** L8 is already Block 12 per in-session data evidence. Two files cannot both own Block 12. Either (a) L14 holds **Block 7 (GVA calculation, items 751–769)** and the Layout column name is wrong, or (b) L14 duplicates some Block 12 content for alternative tabulations.
- **Coverage:** 66.1% — consistent with "market establishments only" (Block 7 GVA is computed for market establishments: `b2i209 ≠ 1` AND `b2i202b ≠ 70100`). This supports hypothesis (a).
- **Blocker:** need an in-session sample of actual item codes present in L14. Deferred to a follow-up pass.
- **If confirmed Block 7:** candidate features include `gva_rs` (item 769), `output_rs`, `intermediate_consumption_rs`, etc. These would be **very high-signal** for SchemeMatch.
- **Classification rationale:** cannot classify as "1 — recommended" until the block identity is confirmed; cannot dismiss as "4" because the signal potential is substantial.

### L15 — Classification 1 (recommended)

Already resolved in this session as **Block 13 ICT use**. Full spec in `vol_ii_verification.md` §L15.

- **Items (binary):** 1301 web presence, 1302 intranet, 1303 received Internet orders, 1304 placed Internet orders, 1305–1307 connection types (narrowband / fixed broadband / mobile broadband), 1308 LAN, 1309 extranet, 1311–1324 additional ICT indicators including recruitment via Internet (1321) and staff training (1322).
- **PROVISIONAL:** items 1325 and 1326 (5-character codes; Vol II text truncated).
- **Coverage:** 45.16%. Establishments absent from L15 are **not** "no ICT use" — they are "not asked" / "not applicable to this NIC subset". Left-join NaN preserved (Rule 3 by analogy).
- **Candidate features:** 9 binary ICT indicators listed in the stage-1 resumption report §4.8 plus `l15_record_present`.

### L16 — Classification 3 (administrative / audit-only)

- **Vol II source:** Block 16 — remarks by investigators (Vol II page ~39, item [16] "remarks by investigators (JSO/FI)").
- **Content columns:** `b14c2` (item no.), `b14c3` (free-text / coded remark) — zero missingness, 3 rows per key average.
- **Coverage:** 99.37% + 46 orphan keys.
- **Potential usefulness:** free-text content is not a clustering feature. Could support data-quality diagnostics (e.g., establishments with investigator remarks may have anomalies worth cross-checking), but not a signal source.
- **Classification rationale:** administrative. Keep for completeness.

---

## Links

- [asuseL1](remaining_tables/asuseL1.md)
- [asuseL4](remaining_tables/asuseL4.md)
- [asuseL5](remaining_tables/asuseL5.md)
- [asuseL8](remaining_tables/asuseL8.md)
- [asuseL10](remaining_tables/asuseL10.md)
- [asuseL13](remaining_tables/asuseL13.md)
- [asuseL14](remaining_tables/asuseL14.md)
- [asuseL15](remaining_tables/asuseL15.md)
- [asuseL16](remaining_tables/asuseL16.md)

Vol II page references and item-code evidence for the new classifications: `reports/audit/vol_ii_verification.md`.
