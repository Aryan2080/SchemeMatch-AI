# SchemeMatch — Stage 1 Final Summary

**Date:** 2026-11-08
**Supersedes for summary purposes:** nothing — it complements `stage1_review_findings.md`, `stage1_resumption_consolidated_report.md`, and `reports/audit/vol_ii_verification.md`. Each remains the authoritative long-form document in its area.

This document is the single-page overview you asked for: what is verified, what remains provisional, which auxiliary tables are in, which are out, which features are on the proposed clustering input list, and which decisions you need to make before Stage 2 can start.

**No cleaning, no transformation, no execution of aggregation, no finalisation of the clustering feature matrix, no clustering has been done.** Raw CSVs remain untouched.

---

## 1. Verified source variables

### Reconciled dictionary counts (post Vol II propagation)

| scope | total | VERIFIED | PROVISIONAL | UNRESOLVED |
|---|---:|---:|---:|---:|
| Raw source variables | 185 | 185 | 0 | 0 |
| Derived features | 6 | 5 | 1 | 0 |
| **Dictionary total** | **191** | **190** | **1** | **0** |

By role (all 191 rows):

| role | total | VERIFIED | PROVISIONAL |
|---|---:|---:|---:|
| identifier | 91 | 91 | 0 |
| weight (`mlt` × 7 tables) | 7 | 7 | 0 |
| sensitive (b2i204, b2i207) | 2 | 2 | 0 |
| audit_only (3 record-presence indicators) | 3 | 3 | 0 |
| candidate_feature | 88 | 87 | 1 |
| **total** | **191** | **190** | **1** |

By table (all 191 rows):

| table | total | VERIFIED | PROVISIONAL |
|---|---:|---:|---:|
| asuseL2 | 60 | 60 | 0 |
| asuseL3 | 34 | 34 | 0 |
| asuseL6 | 17 | 17 | 0 |
| asuseL7 | 16 | 16 | 0 |
| asuseL9 | 22 | 22 | 0 |
| asuseL11 | 19 | 19 | 0 |
| asuseL12 | 17 | 17 | 0 |
| DERIVED | 6 | 5 | 1 |
| **total** | **191** | **190** | **1** |

### The single remaining PROVISIONAL dictionary row

`tenure_under_current_owner_at_location` — depends on open question **G1**. Flips to VERIFIED on user sign-off that routing the single `b2i215 = 2026` observation to NaN is acceptable.

---

## 2. Remaining provisional variables outside the dictionary

The L15 items `b13i1325`, `b13i1326` (5-character codes) remain PROVISIONAL at the Vol II level. They are **not currently in the dictionary** because L15 integration (decision D5) has not been approved yet. If D5 is approved, these two columns are added to the dictionary and would then account for 2 of 3 PROVISIONAL rows in the enlarged dictionary.

---

## 3. Recommended auxiliary tables (Classification 1)

| Table | Vol II block | L2 coverage | Role in integration |
|---|---|---:|---|
| L6 | Block 5 — receipts | — (joins through composite key) | Original seven — receipts aggregates |
| L7 | Block 6 — other receipts (not export-specific) | 15.6% | Original seven — other-receipts aggregates |
| L9 | Block 8 — employment | — | Original seven — headcount aggregates |
| L11 | Block 10 — fixed assets | 98.1% | Original seven — asset aggregates (with L11 column-meaning correction) |
| L12 | Block 11 + 11.1 — loans outstanding + advanced | 10.4% | Original seven — loan aggregates (with 1119/1129 correction) |
| **L5** | **Block 4 — other expenses** | **97.4%** | **New** — opex aggregates |
| **L8** | **Block 12 — inventories** | **100.0%** | **New** — inventory aggregates |
| **L10** | **Block 9 — compensation to workers** | **27.6%** (HWE sub-population) | **New** — labour-cost aggregates |
| **L15** | **Block 13 — ICT use** | **45.2%** | **New** — binary ICT indicators |

## 4. Potentially useful — pending further verification (Classification 2)

| Table | Vol II block | L2 coverage | Blocker |
|---|---|---:|---|
| L4 | Block 3 — main commodities purchased (trading activity) | 97.0% | Need in-session sample of actual item codes to confirm sub-set coverage |
| L14 | Block 7 — GVA calculation (likely) | 66.1% | Layout column name says `b12c*` but L8 already holds Block 12; in-session item-code sample required |

## 5. Excluded / audit-only tables (Classifications 3 & 4)

| Table | Vol II block | Classification | Reason |
|---|---|---|---|
| L1 | Block 1 — survey admin | 3 (audit-only) | Survey-process metadata; essential for frame diagnostics only |
| L13 | Block 11.1 — loans advanced | 4 (not relevant) | 3.4% coverage; already represented in L12 under items 1121/1122/1129 |
| L16 | Block 16 — investigator remarks | 3 (audit-only) | Free-text / coded remarks; not a signal source |

## 6. Proposed establishment-level feature families

Each family is a **design**; no aggregation has executed. Full per-feature specifications live in `reports/audit/auxiliary_aggregation_specification.md`.

### From L2 (base — 60 columns, 1 row per establishment)

- Categorical profile features (44 candidates): ownership type, premises/location, operation nature, hours/months operated, computer/internet use, registrations, services provided, export status, education level, NIC business-activity codes, additional registration/licence slots (5 collapse-to-multi-hot items).
- Sensitive variables (held out of initial clustering per Rule 6): `b2i204` (ownership — gender implicit), `b2i207` (social group).
- Derived (3): `ownership_form` (gender-neutral re-encoding of b2i204), `tenure_under_current_owner_at_location` (from b2i215 — PROVISIONAL pending G1), `is_exporter` (from b2i220).

### From L3 (reference period — 1 row per establishment, 20 candidate columns)

- 14 activity-pursued binary flags (`b2pt1i251`–`b2pt1i264`).
- Reference-period codes (`b2pt2i265`–`b2pt2i267`).
- Branch-establishment flags (`b2pt3c271`–`b2pt3i273`).

### From L6 (receipts, after aggregation)

`receipts_component_sum_rs`, `receipts_subtotal_crosscheck_rs` (audit), `receipts_manufacturing_rs`, `receipts_trading_rs`, `receipts_services_rs`, `receipts_other_rs`, `distinct_receipts_items_count`, `l6_record_count` (audit).

### From L7 (other receipts, after aggregation)

`other_receipts_component_sum_rs`, `grants_donations_rs`, `other_receipts_subtotal_crosscheck_rs` (audit), `receipts_pct_fields` (items 761–764 as separate columns), `l7_record_present` (audit).

### From L9 (employment, after aggregation)

`employment_total_headcount`, `employment_hired_workers`, `employment_working_owners`; fairness-only: `employment_male_count`, `employment_female_count`, `employment_transgender_count`; `l9_record_present` (audit).

### From L11 (fixed assets, after aggregation) — CORRECTED

`fixed_assets_owned_market_value_rs` (b10c3), `fixed_assets_hired_market_value_rs` (b10c4), `fixed_assets_net_additions_owned_rs` (b10c5, may be negative), `fixed_assets_rent_payable_hired_rs` (b10c6, flow not stock), `fixed_assets_distinct_categories`, `fixed_assets_depreciation_rs` (blocked, Vol II needed), `l11_record_present` (audit).

### From L12 (loans, after aggregation) — CORRECTED

`outstanding_loan_total_rs` (prefer item 1119, fallback Σ components 1101–1113; exclude 1119, 1120, 1121, 1122, 1129), `outstanding_loan_interest_total_rs` (b11c4), `loans_source_count` (nunique over components only), `loans_collateral_free_or_subsidized_any` (from item 1120 rows), `loans_advanced_total_rs` (prefer item 1129; low priority), `l12_record_present` (audit).

### From L5 (opex, pending approval)

`opex_total_rs`, `opex_electricity_rs` (511), `opex_fuel_rs` (512), `opex_communication_rs` (541), `opex_banking_commission_rs` (542), `opex_insurance_rs` (543), `opex_rental_fixed_assets_rs` (522), `opex_distinct_items_count`, `l5_record_present` (audit).

### From L8 (inventories, pending approval)

`inventories_raw_materials_rs` (1201), `inventories_fuel_rs` (1202), `inventories_spares_rs` (1203), `inventories_semi_finished_rs` (1205), `inventories_finished_goods_rs` (1206), `inventories_goods_for_resale_rs` (1207), `inventories_total_rs` (prefer 1209; fallback Σ over {1201,1202,1203,1205,1206,1207}), `l8_record_present` (audit).

### From L10 (compensation, pending approval)

`compensation_total_rs`, `compensation_wages_salaries_rs`, `compensation_bonus_rs`, `compensation_pf_pension_rs`, `l10_record_present` (audit). Item breakdown pending a Vol II page pull of Block 9 items ~801 ff.

### From L15 (ICT, pending approval)

9 binary ICT indicators: `ict_has_web_presence` (1301), `ict_has_intranet` (1302), `ict_received_orders_internet` (1303), `ict_placed_orders_internet` (1304), `ict_connection_narrowband` (1305), `ict_connection_fixed_broadband` (1306), `ict_connection_mobile_broadband` (1307), `ict_has_lan` (1308), `ict_has_extranet` (1309); `l15_record_present` (audit).

---

## 7. Unresolved semantic or aggregation issues

| # | Issue | Impact | Required resolution |
|---:|---|---|---|
| G1 | Single `b2i215 = 2026` row | tenure NaN; blocks derived-feature verification | **User confirmation** |
| G3→L14 | L14 block identity (Block 7 GVA vs Block 12 inventories) | 11 candidate GVA features in waiting | In-session item-code sample on L14 |
| G3→L4 | L4 Block 3 sub-set | 4 candidate purchase features in waiting | In-session item-code sample on L4 |
| L5 depreciation | L11 items 1011/1012 — depreciation semantics | `fixed_assets_depreciation_rs` blocked | Vol II deep pull on Block 10 items 1011/1012 |
| L10 item inventory | Block 9 item codes ~801 ff. | L10 feature breakdown blocked | Vol II page pull on Block 9 |
| L15 1325, 1326 | 5-char code items at tail of Block 13 | 2 PROVISIONAL columns in the enlarged dictionary | Fresh Vol II / Vol I pull |
| G4 | `b2i207` social-group code labels | Fairness audits blocked (not initial clustering) | Vol I page pull |
| G6 | L1 ESU `svc` code labels | Orphan explanation remains evidence-based | Vol I page pull |

None of G4, G6, or the L15 code items block Stage 2 start.

---

## 8. Decisions requiring your approval

| # | Decision | Default recommendation |
|---:|---|---|
| D1 | Accept the Vol II-corrected **L11** feature set (`*_owned_market_value_rs`, `*_hired_market_value_rs`, `*_net_additions_owned_rs`, `*_rent_payable_hired_rs`). | Accept. |
| D2 | Accept the **L12** correction: outstanding grand total = item 1119 (not 1129); add `outstanding_loan_interest_total_rs`, `loans_collateral_free_or_subsidized_any`, `loans_advanced_total_rs`. Item 1120 excluded from monetary sums. | Accept. |
| D3 | Route the single `b2i215 = 2026` row to NaN in `tenure_under_current_owner_at_location`. | Keep NaN. |
| D4 | Add **L5 (opex), L8 (inventories), L10 (compensation), L15 (ICT)** to the integrated establishment-level table. | Include all four. |
| D5 | Treat **L4 (purchases)** and **L14 (GVA)** as pending; defer their integration until an in-session item-code sample is run. | Defer. |
| D6 | Treat **L1, L13, L16** as audit-only / out of scope. | Accept. |
| D7 | **Execute the auxiliary aggregations** (L6, L7, L9, L11, L12 — plus the D4 additions) and proceed to Stage 2. | Execute after D1–D6 are approved. |
| D8 | Defer Vol I pulls for G4 (b2i207 codes) and G6 (L1 ESU `svc` codes) to non-blocking parallel work. | Defer. |
| D9 | Leave L15 items 1325, 1326 as PROVISIONAL and omit from the initial ICT feature block. | Omit. |

---

## 9. Validation of L11 / L12 correction propagation

Confirmed consistent across all artifacts:

| artifact | L11 correction applied | L12 correction applied |
|---|:---:|:---:|
| `data/external/feature_dictionary_v0_1.csv` (191 rows) | ✅ (b10c3/c4/c5/c6 rewritten, status VERIFIED) | ✅ (b11c2 codes updated; b11c3, b11c4 rewritten) |
| `data/external/feature_dictionary_v0_1.md` (re-rendered from CSV) | ✅ | ✅ |
| `reports/audit/variable_semantic_verification.md` | ✅ (prior "opening/closing/additions/disposals" rewritten) | ✅ (b11c4 moved from UNRESOLVED to VERIFIED; 1119 vs 1129 noted) |
| `reports/audit/auxiliary_aggregation_specification.md` | ✅ (prior session) | ✅ (prior session) |
| `reports/audit/vol_ii_verification.md` (renamed from the 2026-11-08 addendum) | ✅ | ✅ |

**No unit tests exist** in the project yet (`tests/` directory is empty at time of writing). If the user wants validation rules encoded, that becomes a Stage-2 subtask: create assertions such as "no aggregation sums item 1120 as a rupee value" and "no feature named `*_opening_*` or `*_closing_*` exists in the L11 output schema". These can be added to `src/schememmatch/aggregation.py` as pre-condition `assert` statements and to a new `tests/test_aggregation_contracts.py`. No code was written for these this session — out of scope per the stopping rules.

---

## 10. Stopping point

Nothing was executed in this session. Raw CSVs are untouched. Three files were newly created / renamed / regenerated and five were edited:

**New / renamed:**
- `reports/audit/vol_ii_verification.md` (renamed from `vol_ii_verification_pass_2026_11_08.md`; extended with the continuation pass)
- `reports/eda/stage1_final_summary.md` (this document)
- `scripts/propagate_vol_ii_verifications.py`
- `scripts/render_feature_dictionary_md.py`

**Edited:**
- `data/external/feature_dictionary_v0_1.csv` (46 status flips + 189 field updates)
- `data/external/feature_dictionary_v0_1.md` (regenerated from CSV)
- `reports/audit/variable_semantic_verification.md` (L11/L12 corrections + L8 / L15 sections)
- `reports/audit/remaining_tables_summary.md` (4-level classification for all 9 auxiliary tables)
- `reports/audit/auxiliary_aggregation_specification.md` (prior session — L11 rewrite, L12 1119 vs 1129 correction)

Awaiting your decisions on D1–D9 before any further movement.
