"""Formal data-cleaning assessment — Phase 1 (read-only).

Reads the canonical Stage 2.2 master and computes:
  A. Missing-value classification (structural vs skip-logic vs unanswered)
  B. Invalid values (impossible years, out-of-range numerics, unknown codes,
     Boolean coding checks)
  C. Outlier census (top-10 extremes per key monetary feature + category context)
  D. Categorical consistency (parent-child skip rates, code vs label coverage)
  E. Financial/operational consistency (GVA/NVA invariants; zero distributions)

Writes read-only summaries to reports/cleaning/.
DOES NOT modify any dataset.
"""
from __future__ import annotations
import csv, gc, io, json, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT = ROOT / "reports/cleaning"
OUT.mkdir(parents=True, exist_ok=True)

KEY = ["fsu", "segno", "sss", "estno"]
L2 = 712_651


def _tbl(cols):
    return pq.read_table(MASTER, columns=cols).to_pandas()


# ---------------------------------------------------------------------------
# A. Missing-value classification
# ---------------------------------------------------------------------------
print("=" * 70)
print("A. Missing-value classification")
print("=" * 70)
schema = pq.read_schema(MASTER)
miss_rows = []
for name in schema.names:
    col = pq.read_table(MASTER, columns=[name]).column(name)
    n_null = col.null_count
    miss_rows.append({"column": name, "n_null": int(n_null),
                        "pct_null": round(100.0 * n_null / L2, 4)})
    del col
# Add structural classification (manual rules for well-known fields)
structural_rules = {
    "b2i210": "parent-child skip from b2i209 (asked only when b2i209==1)",
    "b2i228": "parent-child skip from b2i227",
    "b2i229": "parent-child skip from b2i227",
    "b2i230": "parent-child skip from b2i227",
    "b2i231": "parent-child skip from b2i227",
    "b2i232": "parent-child skip from b2i227",
    "b2i233": "parent-child skip from b2i227",
    "b2i221": "export method; conditional on b2i220==1",
    "b2i225": "problem code 1; skip if b2i224==2 (no problem)",
    "b2i226": "problem code 2; skip if b2i224==2 (no problem)",
    "b2i215_invalid_year_flag": "audit flag; never missing",
}
for r in miss_rows:
    r["reason"] = structural_rules.get(r["column"], "")
with (OUT / "A_missingness_classification.csv").open("w", newline="",
                                                          encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(miss_rows[0].keys()))
    w.writeheader()
    for r in miss_rows: w.writerow(r)
print(f"wrote {OUT/'A_missingness_classification.csv'}")

# Headline summary
non_zero_null = [r for r in miss_rows if r["n_null"] > 0]
print(f"columns with ≥1 NaN: {len(non_zero_null)} / {len(miss_rows)}")
# Top 10 most-missing
top = sorted(miss_rows, key=lambda r: -r["n_null"])[:10]
for r in top:
    print(f"  {r['column']:40s} null={r['n_null']:>8,}  ({r['pct_null']:>6}%)")


# ---------------------------------------------------------------------------
# B. Invalid-value investigation
# ---------------------------------------------------------------------------
print("\n" + "=" * 70)
print("B. Invalid-value investigation")
print("=" * 70)
invalid_rows = []

# b2i215 — year of initial operation. Valid range 1900-2025 (survey year).
m = _tbl(KEY + ["b2i215"])
yr = pd.to_numeric(m["b2i215"], errors="coerce")
rng = {
    "null": yr.isna().sum(),
    "zero": (yr == 0).sum(),
    "pre_1900": ((yr > 0) & (yr < 1900)).sum(),
    "1900_to_2025": ((yr >= 1900) & (yr <= 2025)).sum(),
    "post_2025": (yr > 2025).sum(),
}
for k, v in rng.items():
    invalid_rows.append({"column": "b2i215", "cohort": k, "n_rows": int(v)})
    print(f"  b2i215 {k:14s}: {int(v):>10,}")
del m; gc.collect()

# b2i217 — months operated (valid 1-12)
m = _tbl(KEY + ["b2i217"])
v = pd.to_numeric(m["b2i217"], errors="coerce")
invalid_rows += [
    {"column": "b2i217", "cohort": "null", "n_rows": int(v.isna().sum())},
    {"column": "b2i217", "cohort": "lt_1", "n_rows": int((v < 1).sum())},
    {"column": "b2i217", "cohort": "gt_12", "n_rows": int((v > 12).sum())},
    {"column": "b2i217", "cohort": "in_1_12", "n_rows": int(((v >= 1) & (v <= 12)).sum())},
]
print(f"  b2i217 (1-12 valid): {int(((v >= 1) & (v <= 12)).sum()):,} valid; "
       f"{int((v < 1).sum()):,} below 1; {int((v > 12).sum()):,} above 12")
del m; gc.collect()

# b2i218 — hours per day (valid 0-24)
m = _tbl(KEY + ["b2i218"])
v = pd.to_numeric(m["b2i218"], errors="coerce")
invalid_rows += [
    {"column": "b2i218", "cohort": "in_0_24", "n_rows": int(((v >= 0) & (v <= 24)).sum())},
    {"column": "b2i218", "cohort": "gt_24", "n_rows": int((v > 24).sum())},
    {"column": "b2i218", "cohort": "lt_0", "n_rows": int((v < 0).sum())},
]
print(f"  b2i218 (0-24 valid): {int(((v >= 0) & (v <= 24)).sum()):,} valid")
del m; gc.collect()

# b2i214 — years band (1-4 valid)
m = _tbl(KEY + ["b2i214"])
v = pd.to_numeric(m["b2i214"], errors="coerce")
dist = v.value_counts().to_dict()
invalid_rows += [{"column": "b2i214", "cohort": f"code={k}", "n_rows": int(c)}
                  for k, c in sorted(dist.items(), key=lambda x: str(x[0]))]
print(f"  b2i214 (band 1-4): distribution={dist}")
del m; gc.collect()

# Boolean codes should be 1 or 2
for col in ("b2i201", "b2i209", "b2i213", "b2i219",
             "b2i220", "b2i222", "b2i223", "b2i227"):
    v = pq.read_table(MASTER, columns=[col]).column(col).to_pandas()
    good = v.isin([1, 2]).sum()
    other = ((~v.isin([1, 2])) & v.notna()).sum()
    invalid_rows.append({"column": col, "cohort": "in_1_or_2", "n_rows": int(good)})
    invalid_rows.append({"column": col, "cohort": "other_valid_code",
                           "n_rows": int(other)})

# NIC 2-digit: check codes within official range
m = _tbl(KEY + ["b2i202a"])
nic = pd.to_numeric(m["b2i202a"], errors="coerce")
sys.path.insert(0, str(ROOT / "src"))
from schememmatch.nic_sections import NIC_DIVISION_TO_SECTION
valid_nic = set(NIC_DIVISION_TO_SECTION.keys())
in_range = nic.isin(valid_nic).sum()
out_range = ((~nic.isin(valid_nic)) & nic.notna()).sum()
null_nic = nic.isna().sum()
print(f"  b2i202a: in_NIC_2008_range={in_range:,}, out_of_range={out_range:,}, null={null_nic:,}")
invalid_rows.append({"column": "b2i202a", "cohort": "in_NIC_2008_range", "n_rows": int(in_range)})
invalid_rows.append({"column": "b2i202a", "cohort": "out_of_range", "n_rows": int(out_range)})
invalid_rows.append({"column": "b2i202a", "cohort": "null", "n_rows": int(null_nic)})
# Show codes outside the range
if out_range > 0:
    bad_codes = nic[~nic.isin(valid_nic) & nic.notna()].value_counts().head(10)
    print("    top 10 out-of-range NIC codes:", bad_codes.to_dict())
del m; gc.collect()

with (OUT / "B_invalid_values.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(invalid_rows[0].keys()))
    w.writeheader()
    for r in invalid_rows: w.writerow(r)
print(f"wrote {OUT/'B_invalid_values.csv'}")


# ---------------------------------------------------------------------------
# C. Outlier census (key monetary features)
# ---------------------------------------------------------------------------
print("\n" + "=" * 70)
print("C. Outlier census (top-10 per feature)")
print("=" * 70)
outl_rows = []
for col in ("opex_total_rs", "receipts_component_sum_rs",
             "gross_value_added_market_rs",
             "fixed_assets_owned_market_value_rs",
             "employment_total_headcount",
             "outstanding_loan_total_rs",
             "compensation_total_rs",
             "fixed_assets_hired_market_value_rs",
             "fixed_assets_net_additions_owned_rs"):
    t = pq.read_table(MASTER, columns=KEY + [col]).to_pandas()
    nn = t.dropna(subset=[col])
    if len(nn) == 0: continue
    q = nn[col].quantile([0.5, 0.9, 0.99, 0.999, 1.0])
    print(f"  {col}: median={q.iloc[0]:,.0f}  p90={q.iloc[1]:,.0f}  "
          f"p99={q.iloc[2]:,.0f}  p99.9={q.iloc[3]:,.0f}  max={q.iloc[4]:,.0f}")
    # Top 10 rows
    top = nn.nlargest(10, col)
    for i, r in top.iterrows():
        outl_rows.append({"feature": col, "fsu": r["fsu"], "segno": r["segno"],
                            "sss": r["sss"], "estno": r["estno"],
                            "value": float(r[col])})
    # Negative values
    neg_count = (nn[col] < 0).sum()
    if neg_count > 0:
        print(f"    {col} has {neg_count} negative values (median_neg={nn[nn[col] < 0][col].median():,.0f})")
    del t, nn; gc.collect()

with (OUT / "C_top10_outliers.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(outl_rows[0].keys()))
    w.writeheader()
    for r in outl_rows: w.writerow(r)
print(f"wrote {OUT/'C_top10_outliers.csv'}")


# ---------------------------------------------------------------------------
# D. Categorical consistency: parent-child skip verification
# ---------------------------------------------------------------------------
print("\n" + "=" * 70)
print("D. Categorical consistency (parent-child skip)")
print("=" * 70)
m = _tbl(KEY + ["b2i209", "b2i210", "b2i227",
                  "b2i228", "b2i229", "b2i230",
                  "b2i231", "b2i232", "b2i233",
                  "b2i220", "b2i221"])
cons_rows = []
# b2i209 -> b2i210
app = (m["b2i209"] == 1)
present = m["b2i210"].notna()
cons_rows.append({"relation": "b2i209==1 -> b2i210",
                    "applicable": int(app.sum()),
                    "applicable_and_present": int((app & present).sum()),
                    "applicable_and_missing": int((app & ~present).sum()),
                    "not_applicable_and_present_ANOMALY": int((~app & present).sum())})
# b2i227 -> b2i228-233
app227 = (m["b2i227"] == 1)
for c in ("b2i228", "b2i229", "b2i230", "b2i231", "b2i232", "b2i233"):
    pres = m[c].notna()
    cons_rows.append({"relation": f"b2i227==1 -> {c}",
                       "applicable": int(app227.sum()),
                       "applicable_and_present": int((app227 & pres).sum()),
                       "applicable_and_missing": int((app227 & ~pres).sum()),
                       "not_applicable_and_present_ANOMALY": int((~app227 & pres).sum())})
# b2i220 -> b2i221
app220 = (m["b2i220"] == 1)
pres221 = m["b2i221"].notna()
cons_rows.append({"relation": "b2i220==1 -> b2i221",
                    "applicable": int(app220.sum()),
                    "applicable_and_present": int((app220 & pres221).sum()),
                    "applicable_and_missing": int((app220 & ~pres221).sum()),
                    "not_applicable_and_present_ANOMALY": int((~app220 & pres221).sum())})
with (OUT / "D_categorical_parent_child_skip.csv").open("w", newline="",
                                                              encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(cons_rows[0].keys()))
    w.writeheader()
    for r in cons_rows: w.writerow(r)
for r in cons_rows: print(f"  {r}")
print(f"wrote {OUT/'D_categorical_parent_child_skip.csv'}")
del m; gc.collect()


# ---------------------------------------------------------------------------
# E. Financial / operational consistency
# ---------------------------------------------------------------------------
print("\n" + "=" * 70)
print("E. Financial / operational consistency")
print("=" * 70)
cons_e = []

# GVA invariant: 769 == 766 - 765
m = _tbl(KEY + ["gross_value_added_market_rs", "output_market_rs",
                  "intermediate_consumption_market_rs"])
nn = m.dropna(subset=["gross_value_added_market_rs"])
diff = nn["gross_value_added_market_rs"] - (nn["output_market_rs"] - nn["intermediate_consumption_market_rs"])
cons_e.append({"invariant": "769 = 766 - 765",
                 "n_checked": len(nn),
                 "n_exact": int((diff.abs() < 1).sum()),
                 "max_abs_diff": float(diff.abs().max())})
# Count negative GVAs
cons_e.append({"invariant": "GVA negatives (losses)",
                 "n_checked": len(nn),
                 "n_exact": int((nn["gross_value_added_market_rs"] < 0).sum()),
                 "max_abs_diff": float("nan")})
del m; gc.collect()

# NVA invariant: 779 == 774 - 773
m = _tbl(KEY + ["net_value_added_non_market_rs", "subtotal_non_market_rs",
                  "intermediate_consumption_non_market_rs"])
nn = m.dropna(subset=["net_value_added_non_market_rs"])
diff = nn["net_value_added_non_market_rs"] - (nn["subtotal_non_market_rs"] - nn["intermediate_consumption_non_market_rs"])
cons_e.append({"invariant": "779 = 774 - 773",
                 "n_checked": len(nn),
                 "n_exact": int((diff.abs() < 1).sum()),
                 "max_abs_diff": float(diff.abs().max())})
del m; gc.collect()

# Receipts vs opex: should receipts >= opex for a going concern?
m = _tbl(KEY + ["receipts_component_sum_rs", "opex_total_rs"])
nn = m.dropna(subset=["receipts_component_sum_rs", "opex_total_rs"])
receipts_lt_opex = (nn["receipts_component_sum_rs"] < nn["opex_total_rs"]).sum()
cons_e.append({"invariant": "receipts >= opex (going-concern heuristic)",
                 "n_checked": len(nn),
                 "n_exact": int((nn["receipts_component_sum_rs"] >= nn["opex_total_rs"]).sum()),
                 "max_abs_diff": float("nan")})
cons_e.append({"invariant": "receipts < opex (potential loss-makers)",
                 "n_checked": len(nn),
                 "n_exact": int(receipts_lt_opex),
                 "max_abs_diff": float("nan")})
del m; gc.collect()

# Zero distributions on receipts / opex
m = _tbl(KEY + ["receipts_component_sum_rs", "opex_total_rs",
                  "employment_total_headcount"])
cons_e += [
    {"invariant": "receipts == 0",
     "n_checked": int(m["receipts_component_sum_rs"].notna().sum()),
     "n_exact": int((m["receipts_component_sum_rs"] == 0).sum()),
     "max_abs_diff": float("nan")},
    {"invariant": "opex == 0",
     "n_checked": int(m["opex_total_rs"].notna().sum()),
     "n_exact": int((m["opex_total_rs"] == 0).sum()),
     "max_abs_diff": float("nan")},
    {"invariant": "employment_headcount == 0",
     "n_checked": int(m["employment_total_headcount"].notna().sum()),
     "n_exact": int((m["employment_total_headcount"] == 0).sum()),
     "max_abs_diff": float("nan")},
]
del m; gc.collect()

with (OUT / "E_financial_operational_consistency.csv").open("w", newline="",
                                                                 encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(cons_e[0].keys()))
    w.writeheader()
    for r in cons_e: w.writerow(r)
for r in cons_e: print(f"  {r}")
print(f"wrote {OUT/'E_financial_operational_consistency.csv'}")

print("\nDONE.")
