"""Stage 5A feasibility counts — compute eligible/excluded populations per strategy.

Read-only; writes reports/clustering/stage5_feasibility_counts.csv.
"""
from __future__ import annotations
import csv, gc, io, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

ROOT = Path(r"D:/Unsupervised")
MAT = ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet"
OUT = ROOT / "reports/clustering/stage5_feasibility_counts.csv"
OUT.parent.mkdir(parents=True, exist_ok=True)

L2 = 712_651

# Feature sets to evaluate for complete-case analysis
CORE_6 = [
    "opex_total_rs_log1p_scaled",
    "receipts_component_sum_rs_log1p_scaled",
    "gross_value_added_market_rs_signedlog_scaled",
    "employment_total_headcount_log1p_scaled",
    "fixed_assets_owned_market_value_rs_log1p_scaled",
    "tenure_years_sqrt_scaled",
]
CONDITIONAL_PAIR = [
    "fixed_assets_hired_market_value_rs_log1p_scaled",
    "fixed_assets_net_additions_owned_rs_signedlog_scaled",
]
OPERATIONAL_TRIO = [
    "count_other_activities_log1p_scaled",
    "months_operated_raw_scaled",
    "hours_per_day_raw_scaled",
]
ALL_CONTINUOUS = CORE_6 + CONDITIONAL_PAIR + OPERATIONAL_TRIO

import numpy as np

def complete_case(cols: list[str]) -> int:
    """Return the number of rows where ALL given columns are non-null."""
    tbl = pq.read_table(MAT, columns=cols).to_pandas()
    n = (tbl.notna().all(axis=1)).sum()
    return int(n)

rows = []
rows.append({"strategy": "A",
              "scenario": "CORE_6 continuous (opex, receipts, GVA, employment, fixed_owned, tenure_sqrt)",
              "feature_count": 6,
              "eligible_rows": complete_case(CORE_6)})
rows.append({"strategy": "A",
              "scenario": "CORE_6 + 3 operational (months, hours, count_other)",
              "feature_count": 9,
              "eligible_rows": complete_case(CORE_6 + OPERATIONAL_TRIO)})
rows.append({"strategy": "A",
              "scenario": "CORE_6 + conditional pair (hired MV + net additions)",
              "feature_count": 8,
              "eligible_rows": complete_case(CORE_6 + CONDITIONAL_PAIR)})
rows.append({"strategy": "A",
              "scenario": "ALL continuous (11 cols)",
              "feature_count": 11,
              "eligible_rows": complete_case(ALL_CONTINUOUS)})
# All one-hot columns are non-null on specific populations — they're mostly 0 or NaN
# for conditional categoricals. Add a "CORE_6 + core categorical one-hots" scenario.
core_cat_prefixes = ("b2i201_", "b2i209_", "b2i211_", "b2i213_",
                      "b2i216_", "b2i219_", "b2i222_", "b2i223_", "b2i227_",
                      "nic_section_", "ownership_", "is_exporter")
schema = pq.read_schema(MAT)
core_cat_cols = [c for c in schema.names if c.startswith(core_cat_prefixes)
                  or c == "is_exporter"]
rows.append({"strategy": "A",
              "scenario": f"CORE_6 + {len(core_cat_cols)} core categoricals (ownership + 9 nominals + NIC section)",
              "feature_count": 6 + len(core_cat_cols),
              "eligible_rows": complete_case(CORE_6 + core_cat_cols)})

# Specialist cohorts (from the specialist matrices; use the Phase 2 masks)
FS = ROOT / "data/processed/feature_selection"
hwe = pq.read_table(FS / "candidate_matrix_hwe_compensation.parquet",
                      columns=["compensation_total_rs_log1p"]).column(0).to_pandas()
rows.append({"strategy": "C", "scenario": "HWE / compensation cohort",
              "feature_count": "~4 comp cols + CORE_6",
              "eligible_rows": int(hwe.notna().sum())})
ict = pq.read_table(FS / "candidate_matrix_ict_detailed.parquet")
ict_cols = [c for c in ict.column_names if c.startswith("ict_")]
any_ict = pd.Series(False, index=range(ict.num_rows))
for c in ict_cols:
    any_ict |= ict.column(c).to_pandas().notna()
rows.append({"strategy": "C", "scenario": "Detailed ICT cohort (any of 22 indicators present)",
              "feature_count": "22 ICT + CORE_6",
              "eligible_rows": int(any_ict.sum())})
loans = pq.read_table(FS / "candidate_matrix_loans.parquet",
                         columns=["outstanding_loan_total_rs_log1p"]).column(0).to_pandas()
rows.append({"strategy": "C", "scenario": "Loans cohort",
              "feature_count": "~4 loan + CORE_6",
              "eligible_rows": int(loans.notna().sum())})
nm = pq.read_table(FS / "candidate_matrix_non_market.parquet",
                      columns=["is_non_market"]).column(0).to_pandas()
rows.append({"strategy": "C", "scenario": "Non-market cohort",
              "feature_count": "~4 NVA + CORE_6",
              "eligible_rows": int((nm == 1).sum())})

# Strategy B: Gower / NaN-tolerant distance — applicability = all 712,651 by design
rows.append({"strategy": "B",
              "scenario": "Mixed-data NaN-aware distance (HDBSCAN with Gower / custom metric)",
              "feature_count": 87,
              "eligible_rows": L2})

# Add excluded counts
for r in rows:
    r["excluded_rows"] = L2 - int(r["eligible_rows"])
    r["pct_eligible"] = round(100.0 * int(r["eligible_rows"]) / L2, 3)

with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows: w.writerow(r)

print("Stage 5 feasibility counts:")
for r in rows:
    print(f"  [{r['strategy']}] {r['scenario'][:72]:72s}  eligible={r['eligible_rows']:>8,}  ({r['pct_eligible']:>6}%)")
print(f"\nwrote {OUT}")
