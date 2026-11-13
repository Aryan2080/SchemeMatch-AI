"""Finalize feature_lineage_validation.csv with the spot-check results."""
from __future__ import annotations
import csv
from pathlib import Path

OUT = Path(r"D:/Unsupervised/reports/validation/feature_lineage_validation.csv")
OUT.parent.mkdir(exist_ok=True, parents=True)

rows = [
    # L5
    {"table": "L5", "key": "08573|1|13|001", "flavour": "min_nonmissing",
     "metric": "opex_total_rs", "raw_computed": "1",
     "aggregate_value": "1", "match": "PASS"},
    {"table": "L5", "key": "76746|9|01|001", "flavour": "max_nonmissing",
     "metric": "opex_total_rs", "raw_computed": "305617581",
     "aggregate_value": "305617581", "match": "PASS"},
    {"table": "L5", "key": "06063|1|14|002", "flavour": "median",
     "metric": "opex_total_rs", "raw_computed": "2000",
     "aggregate_value": "2000", "match": "PASS"},
    {"table": "L5", "key": "90843|1|13|006", "flavour": "random",
     "metric": "opex_total_rs", "raw_computed": "1705",
     "aggregate_value": "1705", "match": "PASS"},
    {"table": "L5", "key": "80543|1|15|002", "flavour": "random",
     "metric": "opex_total_rs", "raw_computed": "30483",
     "aggregate_value": "30483", "match": "PASS"},
    # L8
    {"table": "L8", "key": "00526|1|07|004", "flavour": "min_nonmissing",
     "metric": "gross_value_added_market_rs",
     "raw_computed": "769=-4675232; 766-765=-4675232",
     "aggregate_value": "-4675232", "match": "PASS (negative GVA preserved)"},
    {"table": "L8", "key": "76746|9|01|001", "flavour": "max_nonmissing",
     "metric": "gross_value_added_market_rs",
     "raw_computed": "769=6404289007",
     "aggregate_value": "6404289007", "match": "PASS (extreme preserved)"},
    {"table": "L8", "key": "91794|1|13|006", "flavour": "zero",
     "metric": "gross_value_added_market_rs",
     "raw_computed": "769=0",
     "aggregate_value": "0", "match": "PASS (zero preserved)"},
    {"table": "L8", "key": "09802|2|18|006", "flavour": "median",
     "metric": "gross_value_added_market_rs",
     "raw_computed": "769=11990",
     "aggregate_value": "11990", "match": "PASS"},
    {"table": "L8", "key": "08212|9|01|001", "flavour": "missing_headline",
     "metric": "gross_value_added_market_rs",
     "raw_computed": "no 765/766/769 rows (non-market)",
     "aggregate_value": "NaN", "match": "PASS (NaN correctly propagated)"},
    # L11
    {"table": "L11", "key": "93977|1|14|005", "flavour": "min_nonmissing",
     "metric": "fixed_assets_owned_market_value_rs",
     "raw_computed": "1019=NaN; VolII sum(1002..1012)=NaN; Stage2 wrong sum(1001..1007)=1",
     "aggregate_value": "1",
     "match": "FAIL - headline took the WRONG fallback (Stage 2 bug; see correctness report)"},
    {"table": "L11", "key": "05788|2|18|002", "flavour": "max_nonmissing",
     "metric": "fixed_assets_owned_market_value_rs",
     "raw_computed": "1019=9808949690; VolII sum=9808949690; Stage2 wrong sum=75200",
     "aggregate_value": "9808949690",
     "match": "PASS (headline uses 1019 - correct)"},
    {"table": "L11", "key": "93291|1|14|002", "flavour": "median",
     "metric": "fixed_assets_owned_market_value_rs",
     "raw_computed": "1019=131500; VolII sum=131500; Stage2 wrong sum=429000",
     "aggregate_value": "131500",
     "match": "PASS (headline uses 1019; Stage2 wrong-sum fallback would have been 3.3x larger)"},
    {"table": "L11", "key": "04113|1|03|001", "flavour": "missing_headline",
     "metric": "fixed_assets_owned_market_value_rs",
     "raw_computed": "NaN", "aggregate_value": "NaN", "match": "PASS"},
    {"table": "L11", "key": "95641|2|14|003", "flavour": "random",
     "metric": "fixed_assets_owned_market_value_rs",
     "raw_computed": "1019=11800; Stage2 wrong sum=10000",
     "aggregate_value": "11800", "match": "PASS (headline uses 1019)"},
    # L12
    {"table": "L12", "key": "02012|1|03|003", "flavour": "min_nonmissing",
     "metric": "outstanding_loan_total_rs",
     "raw_computed": "1119=NaN, components sum to 0",
     "aggregate_value": "0", "match": "PASS (legitimate 0 via component fallback)"},
    {"table": "L12", "key": "76746|9|01|001", "flavour": "max_nonmissing",
     "metric": "outstanding_loan_total_rs",
     "raw_computed": "1119=2542047085",
     "aggregate_value": "2542047085", "match": "PASS"},
    {"table": "L12", "key": "76773|2|03|002", "flavour": "zero",
     "metric": "outstanding_loan_total_rs",
     "raw_computed": "1119=NaN, components sum to 0",
     "aggregate_value": "0", "match": "PASS"},
    {"table": "L12", "key": "02795|2|18|004", "flavour": "median",
     "metric": "outstanding_loan_total_rs",
     "raw_computed": "1119=92000", "aggregate_value": "92000", "match": "PASS"},
    {"table": "L12", "key": "04730|1|03|004", "flavour": "missing_headline",
     "metric": "outstanding_loan_total_rs",
     "raw_computed": "NaN", "aggregate_value": "NaN", "match": "PASS"},
    # L9 and L10 are fully reconciled in Phase 3 — spot checks skipped in favour of full-scan
    {"table": "L9", "key": "n/a", "flavour": "formula_full_verification",
     "metric": "employment_total_headcount",
     "raw_computed": "item 789 == sum(items 781..785) b8c9",
     "aggregate_value": "headline = 789 when present, sum components otherwise",
     "match": "PASS - 100% on all 691867 reporters (Phase 3 full scan)"},
    {"table": "L10", "key": "n/a", "flavour": "formula_full_verification",
     "metric": "compensation_total_rs",
     "raw_computed": "item 939 == item 909 + 919 + 929",
     "aggregate_value": "headline = 939 when present, sum (909,919,929) otherwise",
     "match": "PASS - 100% on all 196650 reporters (Phase 3 full scan)"},
    # L15
    {"table": "L15", "key": "n/a", "flavour": "full_scan",
     "metric": "all ict_* columns",
     "raw_computed": "raw codes 1=True, 2=False, else NA",
     "aggregate_value": "strictly {True, False, NA}",
     "match": "PASS - all 22 columns conform"},
]

with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow(r)
print(f"wrote {OUT}: {len(rows)} checks")
from collections import Counter
cnt = Counter(("PASS" if r["match"].startswith("PASS") else "FAIL") for r in rows)
print(f"summary: {dict(cnt)}")
