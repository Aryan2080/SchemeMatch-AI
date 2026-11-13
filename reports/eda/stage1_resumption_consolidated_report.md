# Stage-1 resumption — consolidated report

**Date:** 2026-11-08
**Scope:** resumption of SchemeMatch data-prep after Claude Code skills governance was approved. The project checkpoint is preserved; this pass extends it without regenerating prior deliverables.

**Context of this session (post skills-governance approval):**

- Auto-invocable skills: `exploratory-data-analysis`, `data-visualization`, `anomaly-detection` (flagging-only). None were invoked on raw data this session.
- Manual-only skills: not invoked.
- No cleaning, imputation, encoding, scaling, selection, or clustering was performed. No row removed, no raw CSV modified.

---

## 1. Previously completed work (confirmed, preserved)

All documents listed below exist and were read end-to-end at the start of this session. Their findings are accepted and not regenerated.

| Area | Deliverable | Status |
|---|---|---|
| Project rules | `CLAUDE.md` (17 permanent rules) | kept |
| Skill governance | `reports/audit/claude_skills_installation.md`, `reports/audit/claude_skills_usage_policy.md` | kept |
| File inventory | `reports/audit/file_summary.md`, per-file `asuseL*_columns.csv` | kept |
| Keys & integrity | `reports/audit/key_integrity.md`, `reports/audit/composite_key_cardinality.md` | kept |
| Column inventory | `reports/audit/column_inventory.md` (+ `.csv`) | kept |
| L2 EDA | `reports/eda/l2_findings.md`, dtypes, missingness, numeric/categorical summaries, unique values | kept |
| L6 orphan investigation | `reports/audit/l6_orphan_diagnostic.md` — resolved: 16,403 orphan keys all map to L1 `svc = 3` (non-surveyed casualties); 32,806 skeleton zero-value rows; inner-join strategy VERIFIED | kept |
| L11 / L12 skip-logic | `reports/audit/l11_l12_skip_logic.md` — coverage, candidate gating variables, item-code frequencies | kept |
| b2i215 investigation | `reports/audit/b2i215_investigation.md` — full value-bucket counts, b2i214 × b2i215 cross-tab, the 6 zero-year rows, the 26 pre-1900 rows, the single 2026 row, consistency check | kept |
| L7 vs b2i220 | `reports/audit/l7_export_consistency.md` — authoritative `is_exporter` from L2 only; L7 is Block 6 "other receipts", not export-specific; mismatches preserved | kept |
| Variable semantics | `reports/audit/variable_semantic_verification.md` + `.csv` — 82 rows (67 VERIFIED, 14 PROVISIONAL, 1 UNRESOLVED) | kept, with corrections added by §3 |
| Feature Dictionary v0.1 | `data/external/feature_dictionary_v0_1.md` + `.csv` — 191 rows, derived features `ownership_form`, `tenure_under_current_owner_at_location`, `is_exporter`, `l7_record_present`, `l11_record_present`, `l12_record_present` | kept, deltas in §3 to be propagated |
| Aggregation specs | `reports/audit/auxiliary_aggregation_specification.md` — per-table, per-feature DESIGN document. Execution deferred. | **updated this session** (§4 corrections) |
| Remaining tables | `reports/audit/remaining_tables_summary.md` + 9 per-table files | kept |
| Stage-1 review | `reports/eda/stage1_review_findings.md` — items A through G | kept |

### G1–G8 completion matrix (from the prior review)

| # | Item | Status at start of session | Status at end of session |
|---:|---|---|---|
| G1 | `b2i215 = 2026` single row | Routed to NaN; pending user confirmation | **Unchanged.** Still needs user confirmation. |
| G2 | Vol II page-pulls for the remaining PROVISIONAL items | scheduled | **Completed** this session for L2 items 234–238, L3 items 251–273, L6 b5c3, L9 b8c2–c9, L11 b10c3–c6, L12 b11c3–c4 (§3). |
| G3 | L8 variable-level semantics | UNRESOLVED | **Resolved** as Block 12 inventories (§3). |
| G4 | `b2i207` social-group code labels | Vol I lookup needed | **Unchanged.** Not critical for initial clustering (b2i207 is sensitive, Rule 6, excluded from features). |
| G5 | `b2i214` optional continuous mapping | Deferred | Still deferred; not needed for initial clustering. |
| G6 | L1 `svc = 3` label | Confirmed by co-occurrence, not Vol I text | **Unchanged.** Vol II text available at `data/external/vol_ii_extracted.txt` shows LSU `svc` codes (1–7) but the ESU `svc` codes require a Vol I lookup that we do not yet have. |
| G7 | Aggregation spec execution | Specified only; awaiting approval | **Unchanged** (no execution). Spec was **corrected** in two places this session (§4). |
| G8 | L7 label correction | README / brief carried the wrong label | **Fixed.** `README.md` line 39 updated to "Other receipts (Block 6)". |

---

## 2. Newly completed work (this session)

### 2.1 Project state audit

Performed a full read of CLAUDE.md, the stage-1 review, L2 findings, L6 diagnostic, Feature Dictionary v0.1, L7 consistency, b2i215 investigation, aggregation specification, variable semantic verification, remaining-tables summary, and the L8 / L15 per-table profiles. Produced the G1–G8 completion matrix above.

### 2.2 Vol II verification pass

Grepped `data/external/vol_ii_extracted.txt` for every outstanding PROVISIONAL column group. Wrote `reports/audit/vol_ii_verification_pass_2026_11_08.md` with per-item line references into Vol II. Key findings:

- **L2 items 234–238** (additional registration/licence) — closed code list `{01, 03, 07, 09, 11, 13, 98, 99}`; 5-slot repeater.
- **L3 items 251–264, 265–267, 271–273** — binary pursued-activity flags, reference-period code and children, branch flags; all VERIFIED.
- **L6 `b5c3`** — 3-digit product code; NaN by design for non-product items.
- **L9 `b8c2`–`b8c9`** — item (909/919/929/939) × male/female/transgender × full-time/part-time + total.
- **L11 `b10c3`–`b10c6`** — Vol II [10] column header read directly; see §4 for the correction to the aggregation spec.
- **L12 `b11c3`, `b11c4`** — amount outstanding, interest payable. `b11c4` moves from UNRESOLVED to VERIFIED.
- **L8** — Block 12 inventories; items 1201, 1202, 1203, 1204 subtotal, 1205, 1206, 1207, 1209 grand total.
- **L15** — Block 13 ICT indicators; items 1301 web presence, 1302 intranet, 1303 orders received via Internet, 1304 placed via Internet, 1305–1307 connection types, 1308 LAN, 1309 extranet, 1311–1326 additional (1325, 1326 remain PROVISIONAL as Vol II text was cut off).

**Column-level PROVISIONAL count:**

| | Before | After |
|---|---:|---:|
| PROVISIONAL | 47 | 2 (`b13i1325`, `b13i1326`) |
| UNRESOLVED | 1 table (L8) | 0 |

### 2.3 L7 README correction (G8)

`README.md` line 39 updated. Old: `asuseL7.csv | Export receipts | 215,193`. New: `asuseL7.csv | Other receipts (Block 6) — not export-specific; see reports/audit/l7_export_consistency.md | 215,193`.

### 2.4 Aggregation spec corrections

Two substantive corrections to `reports/audit/auxiliary_aggregation_specification.md` driven by Vol II text (§4 of this document). No feature engineering code was written; no aggregation was executed.

---

## 3. Outstanding questions

| # | Item | Impact | Required action |
|---:|---|---|---|
| Q1 | The single `b2i215 = 2026` row | Downstream `tenure_under_current_owner_at_location` sends it to NaN under current rules. | User confirmation that routing to NaN is acceptable. No alternative interpretation has surfaced. |
| Q2 | L15 items `b13i1325`, `b13i1326` | 5-character codes; Vol II text extraction cut off before these item definitions. | A fresh Vol II PDF re-extraction, or a Vol I page pull for Block 13 items 1325–1326. |
| Q3 | `b2i207` social-group code labels (G4) | Not required for initial clustering (sensitive, Rule 6), but required for post-hoc fairness audits. | Vol I page pull. Non-blocking. |
| Q4 | L1 ESU `svc = 3` label (G6) | Orphan explanation is evidence-based but not documentation-grade. | Vol I confirmation. Non-blocking: current treatment (inner-join drops) is not changed by resolving this. |
| Q5 | Fixed-asset depreciation items 1011 / 1012 | Blocked in the aggregation spec. | Vol II page re-check (prior extraction was shallow on these two line items). Non-blocking for primary features. |
| Q6 | L8 (inventories) and L15 (ICT) inclusion in the integrated establishment table | New candidate tables with Vol II-verified semantics. | **Decision needed** — see §5. |
| Q7 | Aggregation spec execution approval (G7) | Blocks Stage-2 start. | **Decision needed** — see §5. |

---

## 4. Proposed aggregation logic (consolidated)

The full specifications remain in `reports/audit/auxiliary_aggregation_specification.md`. Below is the consolidated summary with the two corrections applied this session.

### 4.1 Contract (unchanged)

- Each aggregator returns exactly one row per establishment key.
- Left-joined onto L2 (which stays at 712,651 rows).
- Missing-record ≠ zero; left join yields NaN on all feature columns.
- `mlt` is a weight, not a within-establishment aggregator.
- Outliers preserved; no winsorization, clipping, or imputation.
- Subtotal and grand-total line items are **not summed with their components**.

### 4.2 L6 (Block 5 — receipts)

Features (unchanged from the prior spec): `receipts_component_sum_rs`, `receipts_subtotal_crosscheck_rs`, `receipts_manufacturing_rs`, `receipts_trading_rs`, `receipts_services_rs`, `receipts_other_rs`, `distinct_receipts_items_count`, `l6_record_count` (audit).

Vol II confirms the Block 5 structure (series `55x`/`58x`/`61x`/…/`66x`/`69x`/`71x`/`72x`/`73x`, with `*9` codes = sub-totals). Exact component membership per sub-block (manufacturing / trading / services / other) remains to be enumerated in a short Vol II pass before execution.

### 4.3 L7 (Block 6 — other receipts)

Features (unchanged): `other_receipts_component_sum_rs`, `grants_donations_rs`, `other_receipts_subtotal_crosscheck_rs`, `receipts_pct_fields` (items 761–764 as separate columns, not summed), `l7_record_present` (audit).

`is_exporter` is derived from L2 `b2i220`, not from L7.

### 4.4 L9 (Block 8 — employment)

Features (unchanged): `employment_total_headcount` (prefer item 939 total, fallback to 909 + 919 + 929), `employment_hired_workers` (909), `employment_working_owners` (929), `employment_male_count`, `employment_female_count`, `employment_transgender_count` (fairness/audit — not clustering), `l9_record_present` (audit).

Column semantics now VERIFIED per Vol II (§3).

### 4.5 L11 (Block 10 — fixed assets) — **CORRECTED**

Vol II confirms the L11 column meanings. Prior names `fixed_assets_opening_total_rs` and `fixed_assets_closing_total_rs` are **withdrawn**. Corrected feature list:

| feature | source | definition |
|---|---|---|
| `fixed_assets_owned_market_value_rs` | `b10c3` | prefer item 1019 (grand total of owned). Fallback: Σ over components 1001–1007. |
| `fixed_assets_hired_market_value_rs` | `b10c4` | same selection logic, applied to hired-assets column. |
| `fixed_assets_net_additions_owned_rs` | `b10c5` | Σ over components 1001–1007; may be negative. |
| `fixed_assets_rent_payable_hired_rs` | `b10c6` | Σ over components 1001–1007. This is a FLOW (rent), not a stock — do NOT add to columns c3 / c4. |
| `fixed_assets_distinct_categories` | `b10c2` | nunique over components. |
| `fixed_assets_depreciation_rs` | `b10c*` items 1011 / 1012 | **Blocked** pending Vol II. |
| `l11_record_present` | — | audit-only. |

### 4.6 L12 (Block 11 — outstanding loans, and Block 11.1 — loans advanced) — **CORRECTED**

Vol II confirms two separate blocks share the L12 CSV. Corrected feature list:

| feature | source | definition |
|---|---|---|
| `outstanding_loan_total_rs` | `b11c3` | prefer **item 1119** (subtotal 1101–1113). Fallback: Σ over components 1101–1113. Exclude 1119, 1120, 1121, 1122, 1129. |
| `outstanding_loan_interest_total_rs` | `b11c4` | Σ over components 1101–1113. |
| `loans_source_count` | `b11c2` | nunique over components 1101–1113 only. Item 1120 excluded (it's a code, not a source). |
| `loans_collateral_free_or_subsidized_any` | `b11c2 = 1120` | per-establishment `any(b11c3 ∈ {1, 2})` on rows with item 1120. |
| `loans_advanced_total_rs` | `b11c3` | prefer **item 1129** (Block 11.1 total). Fallback: Σ over items 1121, 1122. Low priority; niche applicability. |
| `l12_record_present` | — | audit-only. |

**Key correction:** the prior spec used item 1129 as the preferred "outstanding grand total". Vol II shows 1129 belongs to Block 11.1 (loans **advanced** by the establishment). The outstanding grand total is **1119**.

### 4.7 L8 (Block 12 — inventories) — **NEW, pending user approval**

Candidate features (not in the main aggregation spec yet):

| feature | source | definition |
|---|---|---|
| `inventories_raw_materials_rs` | `b7pt1b7pt2c3` where item = 1201 | per-item value |
| `inventories_fuel_rs` | … item 1202 | per-item value |
| `inventories_spares_rs` | … item 1203 | per-item value |
| `inventories_semi_finished_rs` | … item 1205 | per-item value |
| `inventories_finished_goods_rs` | … item 1206 | per-item value |
| `inventories_goods_for_resale_rs` | … item 1207 | per-item value |
| `inventories_total_rs` | prefer item 1209; fallback Σ over {1201, 1202, 1203, 1205, 1206, 1207} | exclude subtotal 1204 and grand-total 1209 from fallback |
| `l8_record_present` | — | audit-only |

### 4.8 L15 (Block 13 — ICT use) — **NEW, pending user approval**

Candidate features (binary, one-row-per-establishment-when-present, 45.2% L2 coverage):

| feature | source | definition |
|---|---|---|
| `ict_has_web_presence` | `b13i1301` | == 1 |
| `ict_has_intranet` | `b13i1302` | == 1 |
| `ict_received_orders_internet` | `b13i1303` | == 1 |
| `ict_placed_orders_internet` | `b13i1304` | == 1 |
| `ict_connection_narrowband` | `b13i1305` | == 1 |
| `ict_connection_fixed_broadband` | `b13i1306` | == 1 |
| `ict_connection_mobile_broadband` | `b13i1307` | == 1 |
| `ict_has_lan` | `b13i1308` | == 1 |
| `ict_has_extranet` | `b13i1309` | == 1 |
| `l15_record_present` | — | audit-only |

Items 1311–1324 are binary indicators whose Vol II definitions were extracted (`reports/audit/vol_ii_verification_pass_2026_11_08.md` has the raw text). Items `b13i1325`, `b13i1326` remain PROVISIONAL.

**Coverage caveat:** 54.8% of L2 establishments have no L15 record. Left-joining produces structural NaN on the ICT features for the majority. This matches L7 / L11 / L12's treatment (NaN preserved, no zero substitution).

### 4.9 Integration contract

After all aggregations (unchanged):

```
master = L2  # 712,651 rows, index = (fsu, segno, sss, estno)
for agg in [L6, L7, L9, L11, L12, (optional) L8, (optional) L15]:
    assert agg.set_index(KEY).index.is_unique
    master = master.merge(agg, on=KEY, how='left')
assert master.shape[0] == 712_651
```

Record-presence indicators are the ONLY place where NaN becomes False after the left join.

---

## 5. Decisions requiring your approval

Nothing below is executed. Each item needs an explicit yes/no (or revised instruction) before Stage-2 work resumes.

| # | Decision | Default we would take |
|---:|---|---|
| D1 | Accept Vol II-corrected L11 feature set (`*_owned_market_value_rs`, `*_hired_market_value_rs`, `*_net_additions_owned_rs`, `*_rent_payable_hired_rs`) in place of the previous `opening / closing / additions / disposals` naming. | Accept (Vol II is authoritative; the old names were a misreading). |
| D2 | Accept the L12 correction: outstanding grand total = item **1119** (not 1129); add `outstanding_loan_interest_total_rs`, `loans_collateral_free_or_subsidized_any`, and the separate low-priority `loans_advanced_total_rs`. | Accept (Vol II confirms). |
| D3 | Route the single `b2i215 = 2026` row to NaN in `tenure_under_current_owner_at_location`. | Keep NaN (no alternative interpretation). |
| D4 | Add **L8 (inventories, Block 12)** as a 7-feature aggregator to the integrated establishment table. | Include. |
| D5 | Add **L15 (ICT, Block 13)** as a 9-feature aggregator with 45.2% coverage (structural NaN on the other 54.8%). | Include; most ICT features are high-signal for scheme targeting. |
| D6 | **Execute the auxiliary aggregations** (L6, L7, L9, L11, L12 — and D4/D5 if approved) and proceed to Stage 2: cleaning, then feature engineering, then integration, then validation. | Execute only after you sign off on D1–D5. |
| D7 | Defer `b2i207` social-group code lookup (G4) and L1 ESU `svc` code labels (G6) to a non-blocking parallel task. | Defer. Neither blocks Stage 2. |
| D8 | Leave L15 items `b13i1325`, `b13i1326` as PROVISIONAL and omit them from the initial ICT feature block until Vol II / Vol I lookup. | Omit for now. |

---

## 6. Stopping point

Per the resumption instructions, no auxiliary aggregation was executed, no cleaning was done, no feature selection / encoding / scaling was performed, no clustering was started. All deliverables listed in §1 are preserved. Three files were modified this session:

- `README.md` — one-line L7 label fix.
- `reports/audit/auxiliary_aggregation_specification.md` — L11 feature rewrite, L12 feature rewrite with 1119 vs. 1129 correction.

Two files were added:

- `reports/audit/vol_ii_verification_pass_2026_11_08.md` — the Vol II addendum.
- `reports/eda/stage1_resumption_consolidated_report.md` — this document.

Awaiting your decisions on D1–D8 before any further movement.
