# Domain-review record — extreme receipts observation

**Date (local):** 2026-11-09.
**Record flagged:** fsu=`89577`, segno=`9`, sss=`08`, estno=`001`.
**Audit flag added to cleaned profile:** `extreme_receipts_review_required = True` for this one row (all other 712,650 rows: False).
**Data unchanged.** The 204.1 billion Rs value is preserved as reported, in both the canonical master and the cleaned Enterprise Profiles v1.

## 1. The observation

| Field | Value |
|---|---:|
| `receipts_component_sum_rs` | **204,149,333,435 Rs (≈ ₹20,415 crore)** |
| `receipts_subtotal_crosscheck_rs` | 408,259,635,580 Rs |
| `opex_total_rs` | 2,793,989 Rs (≈ ₹28 lakh) |
| `output_market_rs` | 5,111,472,884 Rs (≈ ₹511 crore) |
| `intermediate_consumption_market_rs` | 2,631,722 Rs (≈ ₹26 lakh) |
| `gross_value_added_market_rs` (item 769) | 5,108,841,162 Rs (≈ ₹510 crore) |
| `employment_total_headcount` | 44 |
| `fixed_assets_owned_market_value_rs` | 10,586,097 Rs |
| `fixed_assets_hired_market_value_rs` | NaN |
| `compensation_total_rs` | 13,551,914 Rs |
| `outstanding_loan_total_rs` | 52,074,135 Rs |
| `b2i202a` (NIC 2-digit) | 47 (retail trade) |
| `b2i202b` (NIC 5-digit) | 47300 (retail sale of automotive fuel in specialised stores) |
| `b2i213` | 1 (hired-worker establishment) |
| `b2i220` (exporter) | 2 (no) |
| `ownership_form` | PARTNERSHIP_OTHER_HOUSEHOLDS |
| `mlt` (survey multiplier) | 188 |
| `l6_record_count` | 7 (raw receipts rows) |

## 2. Raw L6 trace (source-to-aggregate verification)

7 raw L6 rows for this composite key (columns: item, b5c3 (code or percent), b5c4 (value Rs)):

| item | b5c3 | b5c4 (value Rs) |
|---:|---|---:|
| 571 | 541 | **204,129,213,417** |
| 563 | NaN | 0 |
| 579 | NaN | 204,129,213,417 (subtotal of 571-578) |
| 581 | NaN | 8,851,263 |
| 582 | NaN | 10,060,009 |
| 583 | NaN | 1,208,746 |
| 589 | NaN | 204,130,422,163 (subtotal of 581-588) |

### Source-to-aggregate reconciliation

- Vol II L6 aggregation rule for `receipts_component_sum_rs`: sum of `b5c4` where `b5c2` is a component (item not ending in `9`).
- Recomputed component sum: 204,129,213,417 (item 571) + 0 (item 563) + 8,851,263 (581) + 10,060,009 (582) + 1,208,746 (583) = **204,149,333,435 Rs** ✓ matches the master.
- Recomputed subtotal sum (items ending in 9): 204,129,213,417 (579) + 204,130,422,163 (589) = **408,259,635,580 Rs** ✓ matches `receipts_subtotal_crosscheck_rs`.

**Verdict:** the aggregation math is bit-exact. The 204.1 billion Rs originates entirely from item **571** in the raw L6 survey response for this single establishment.

## 3. Internal-consistency inspection

### Receipts vs output

- `output_market_rs` (item 766) = ₹5.11 billion
- `receipts_component_sum_rs` = ₹204.1 billion
- Ratio: receipts / output ≈ **40×**

Vol II p.33 defines item 766 (total output) as a weighted combination of items across Blocks 5/6 with tax adjustments, not a simple sum of receipts. A 40× gap between raw-receipt-total and item-766 output is far outside the typical range (median ratio in the master ≈ 1.0 for market establishments). For context, the next largest establishment by receipts has a receipts/output ratio of ≈ 8×.

### GVA / IC

- GVA (item 769) = ₹5.11 billion (Output − IC, bit-exact).
- IC (item 765) = ₹26 lakh.
- **IC/receipts ratio ≈ 0.001% — unusually low** for an establishment with ₹204 billion receipts. A retail-fuel wholesaler would normally have IC in the same order of magnitude as receipts (fuel purchased for resale).

### Scale vs employment and fixed assets

- 44 workers generating ₹204 billion in receipts → ≈ ₹4.64 billion per worker.
- Fixed assets owned = ₹1.06 crore (a modest shop-scale asset base).
- Compensation total = ₹1.36 crore.
- Outstanding loans = ₹5.21 crore.

These operating metrics are consistent with a mid-sized retail-fuel partnership (₹1-10 crore scale), not a ₹20,415-crore turnover enterprise.

## 4. Possible explanations

Each is a hypothesis; none is confirmed without Vol-I imputation notes or an NSS field-log cross-check:

1. **Item 571 "pass-through" reporting:** the respondent may have entered the aggregated throughput of fuel moved through the pump (volumes × price) rather than the fuel-station's net retail receipts. Vol II item 571 (NIC 47300 retail sale) does ask for "value of goods sold", which in fuel retail can be stratospheric vs the margin earned.
2. **Unit/scale error:** possible paise-vs-rupees or lakh-vs-thousand entry error.
3. **Legitimate large establishment:** an unincorporated partnership managing high-volume fuel distribution with thin margins (< 0.1% GVA) could in principle generate these numbers.
4. **Data-entry / imputation defect:** the single-item 571 and its subtotal 579 match exactly — consistent with either a legitimate single-dominant-line entry or with automated carry-forward.

## 5. Decision

Per the Phase 2 authorization §C: **"Preserve all original monetary outliers. Do not delete, clip, winsorize or modify the observation without verified evidence of an error."**

- Value preserved exactly as in the canonical master.
- Cleaned profile carries this row untouched.
- A boolean `extreme_receipts_review_required` is added, set to `True` only for this row (1/712,651).
- No other establishment is touched.
- No value is changed.
- Stage 5 can inspect / exclude this row per experiment as needed.

### Downstream recommendations (for future work, not actions taken here)

- **Field reconciliation with NSS:** request the Vol-I imputation notes / supervisor log for fsu=89577. Confirms whether item 571 had a late correction.
- **If Stage 5 clustering shows a singleton cluster centred on this row,** the audit flag lets us mask it from the main run.
- **Sensitivity run:** repeat Stage 5 primary clustering with this row excluded; compare cluster membership stability.

## 6. Guardrails

- No modification to the canonical Stage 2.2 master (SHA unchanged).
- No modification to Enterprise Profiles v1 (SHA unchanged).
- The cleaned profile preserves this row with a flag.
- The 204.1 billion Rs value is preserved byte-for-byte in every output.
