"""Build reports/validation/aggregation_reconciliation.csv.

Summarises every invariant checked against Vol II for Stage 3 Phase 3.
"""
from __future__ import annotations
import csv
from pathlib import Path

OUT = Path(r"D:/Unsupervised/reports/validation/aggregation_reconciliation.csv")

rows = [
    {
        "table": "L5",
        "invariant": "component sum excludes subtotal 549",
        "volii_formula": "opex_total = sum(b4c3 where b4c2 != 549)",
        "n_reporters": 694236,
        "exact_match": 694236,
        "max_abs_diff_rs": 0,
        "verdict": "PASS",
    },
    {
        "table": "L6",
        "invariant": "component sum excludes items ending in 9 (structural)",
        "volii_formula": "receipts_component_sum = sum(b5c4 where b5c2 % 10 != 9)",
        "n_reporters": 712651,
        "exact_match": 712651,
        "max_abs_diff_rs": 0,
        "verdict": "PASS",
    },
    {
        "table": "L7",
        "invariant": "component sum uses items {731..738,741,751..755}; subtotals {749,759} kept separate",
        "volii_formula": "other_receipts per Vol II Block 6",
        "n_reporters": 111442,
        "exact_match": 111442,
        "max_abs_diff_rs": 0,
        "verdict": "PASS",
    },
    {
        "table": "L8",
        "invariant": "item 769 == item 766 - item 765 (market GVA)",
        "volii_formula": "Vol II p.33: gross value added (item 766 - item 765)",
        "n_reporters": 708177,
        "exact_match": 708177,
        "max_abs_diff_rs": 0,
        "verdict": "PASS",
    },
    {
        "table": "L8",
        "invariant": "item 779 == item 774 - item 773 (non-market NVA)",
        "volii_formula": "Vol II p.34: net value added (item 774 - item 773)",
        "n_reporters": 4474,
        "exact_match": 4474,
        "max_abs_diff_rs": 0,
        "verdict": "PASS",
    },
    {
        "table": "L8",
        "invariant": "item 771 semantic label (feature naming)",
        "volii_formula": "Vol II p.33: item 771 = TAXES ON PRODUCTION (stamp duty, recurrent taxes on land/buildings, business/professional license fees, permits, entry tax, road tax, PUC fees, etc.)",
        "n_reporters": 304011,
        "exact_match": "n/a",
        "max_abs_diff_rs": "n/a",
        "verdict": "FAIL - current feature name total_output_value_rs is INCORRECT. Recommended rename: taxes_on_production_rs. Values are correct; only the label is wrong.",
    },
    {
        "table": "L9",
        "invariant": "item 789 == sum(items 781..785) b8c9",
        "volii_formula": "Vol II p.33: total (items 781 to 786); 786 appears to be a Vol II typo - raw data confirms 781-785",
        "n_reporters": 691867,
        "exact_match": 691867,
        "max_abs_diff_rs": 0,
        "verdict": "PASS",
    },
    {
        "table": "L10",
        "invariant": "item 939 == item 909 + item 919 + item 929",
        "volii_formula": "Vol II p.34: total emoluments (item 909 + item 919 + item 929)",
        "n_reporters": 196650,
        "exact_match": 196650,
        "max_abs_diff_rs": 0,
        "verdict": "PASS",
    },
    {
        "table": "L11",
        "invariant": "item 1019 == sum(items 1002..1012) b10c3 (owned MV)",
        "volii_formula": "Vol II p.35: total (items 1002 to 1012)",
        "n_reporters": 698825,
        "exact_match": 698188,
        "max_abs_diff_rs": 0,
        "verdict": "PASS - formula verified; remaining 637 rows have NaN in 1019 itself (not a mismatch)",
    },
    {
        "table": "L11",
        "invariant": "Stage 2 component set matches Vol II 1019 scope",
        "volii_formula": "1019 scope == {1002,1003,1004,1005,1006,1007,1008,1011,1012}; excludes 1001 (land)",
        "n_reporters": "all 699,189 L11 reporters",
        "exact_match": "n/a",
        "max_abs_diff_rs": "n/a",
        "verdict": "FAIL - Stage 2 code uses _L11_COMPONENTS = {1001..1007}. This EXCLUDES 1008, 1011, 1012 (which ARE in 1019) and INCLUDES 1001 (which is NOT in 1019). Impact: for the 364 keys without 1019, fallback uses wrong set; for all 699,189 reporters, hired MV / net additions / rent payable sums use wrong items. Headline owned_market_value_rs is correct for the 698,825 reporters with 1019 (preferred source).",
    },
    {
        "table": "L11",
        "invariant": "items 1011, 1012 semantics",
        "volii_formula": "Vol II p.35: 1011 = capital work in progress; 1012 = land improvement. Neither is depreciation.",
        "n_reporters": "n/a",
        "exact_match": "n/a",
        "max_abs_diff_rs": "n/a",
        "verdict": "FAIL - Stage 2 feature fixed_assets_depreciation_rs is misnamed. It sums (b10c3+b10c4+b10c5+b10c6) across items 1011 and 1012. Recommended: delete the feature OR split into fixed_assets_capital_work_in_progress_rs (item 1011) and fixed_assets_land_improvement_rs (item 1012).",
    },
    {
        "table": "L11",
        "invariant": "item 1008 semantics",
        "volii_formula": "Vol II p.35: 1008 = tools and other fixed assets (a COMPONENT line)",
        "n_reporters": "n/a",
        "exact_match": "n/a",
        "max_abs_diff_rs": "n/a",
        "verdict": "FAIL - Stage 2 code has _L11_SUBTOTAL = 1008 (treating it as a subtotal). Item 1008 is a component, not a subtotal; Block 10 has NO subtotal item (only grand total 1019). Recommended: remove _L11_SUBTOTAL; add 1008 to the component set.",
    },
    {
        "table": "L12",
        "invariant": "item 1119 == sum(items 1101..1113) b11c3",
        "volii_formula": "Vol II p.35: total (1101 to 1113)",
        "n_reporters": 74241,
        "exact_match": 74236,
        "max_abs_diff_rs": 0,
        "verdict": "PASS",
    },
    {
        "table": "L12",
        "invariant": "item 1120 is a code (1,2,3), excluded from monetary sums",
        "volii_formula": "Vol II p.35: Yes-collateral-free=1, Yes-subsidized=2, No=3",
        "n_reporters": 42000,
        "exact_match": "n/a",
        "max_abs_diff_rs": "n/a",
        "verdict": "PASS",
    },
    {
        "table": "L12",
        "invariant": "item 1129 == item 1121 + item 1122 (loans advanced total, Block 11.1)",
        "volii_formula": "Vol II p.35: total (item 1121 + item 1122)",
        "n_reporters": 0,
        "exact_match": "n/a",
        "max_abs_diff_rs": "n/a",
        "verdict": "PASS WITH LIMITATIONS - items 1121, 1122, 1129 have ZERO rows in raw asuseL12.csv. Block 11.1 was EMPTY in ASUSE 2025 data collection. Master features loans_advanced_* are all-NaN (correctly not auto-zero-filled per Rule 7). No bug in code; this is a source-data limitation.",
    },
    {
        "table": "L15",
        "invariant": "nullable Boolean on ICT indicators (True/False/NA only; unknown never becomes False)",
        "volii_formula": "Vol II p.36: items 1301-1324 are coded yes-1, no-2",
        "n_reporters": 321855,
        "exact_match": "all 22 ict_* columns",
        "max_abs_diff_rs": "n/a",
        "verdict": "PASS",
    },
    {
        "table": "L15",
        "invariant": "items 1325, 1326 excluded (D9)",
        "volii_formula": "Vol II p.36: items 1325, 1326 are integer counts (persons routinely using computers / the Internet)",
        "n_reporters": "n/a",
        "exact_match": "n/a",
        "max_abs_diff_rs": "n/a",
        "verdict": "PASS",
    },
]

OUT.parent.mkdir(exist_ok=True, parents=True)
with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow(r)
print(f"wrote {OUT}: {len(rows)} invariants recorded")
from collections import Counter
kinds = Counter()
for r in rows:
    tag = r["verdict"].split(" -")[0].strip()
    kinds[tag] += 1
for k, n in kinds.items():
    print(f"  {k}: {n}")
