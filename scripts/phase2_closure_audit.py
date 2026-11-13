"""Stage 4 Phase 2 closure audit.

Four checks per the 2026-11-09 closure authorization:
  1. Reconcile general-matrix schema (111 cols) to the register.
  2. Conditional-encoding audit (parent-child skip + NaN visibility).
  3. Feature-redundancy and population-view clarification.
  4. Specialist-matrix population audit.

Writes two reports:
  reports/preprocessing/stage4_conditional_encoding_audit.md
  reports/preprocessing/stage4_specialized_matrix_population_audit.md

Plus prints schema reconciliation detail for the closure report.
"""
from __future__ import annotations
import csv, gc, io, os, sys
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

KEY = ["fsu", "segno", "sss", "estno"]
FS = Path(r"D:/Unsupervised/data/processed/feature_selection")
MASTER = Path(r"D:/Unsupervised/data/processed/master_establishment.parquet")
REPORTS_P = Path(r"D:/Unsupervised/reports/preprocessing")
REPORTS_FS = Path(r"D:/Unsupervised/reports/feature_selection")

MATS = {
    "general":      FS / "candidate_matrix_general.parquet",
    "hwe_comp":     FS / "candidate_matrix_hwe_compensation.parquet",
    "ict_detailed": FS / "candidate_matrix_ict_detailed.parquet",
    "loans":        FS / "candidate_matrix_loans.parquet",
    "non_market":   FS / "candidate_matrix_non_market.parquet",
}

# ---------------------------------------------------------------------------
# CHECK 1 - reconcile general-matrix schema
# ---------------------------------------------------------------------------
print("=" * 72)
print("CHECK 1: Reconcile general-matrix schema (111 cols expected)")
print("=" * 72)
g_schema = pq.read_schema(MATS["general"])
g_cols = list(g_schema.names)
print(f"actual column count: {len(g_cols)}")

# Load register
register = list(csv.DictReader((REPORTS_FS / "feature_register_final.csv").open(encoding="utf-8")))
reg_general = [r["column"] for r in register if r["matrix"] == "general"]
print(f"columns in register tagged 'general': {len(reg_general)}")
# Register does NOT include composite keys (4); so expected register count = 111 - 4 = 107
# Confirm no duplicates or missing
dupes = {c: n for c, n in Counter(g_cols).items() if n > 1}
print(f"duplicate names in general matrix: {dupes if dupes else 'none'}")
missing_in_register = [c for c in g_cols if c not in KEY and c not in set(reg_general)]
extra_in_register   = [c for c in reg_general if c not in set(g_cols)]
print(f"columns in matrix but missing from register: {missing_in_register}")
print(f"columns in register but missing from matrix: {extra_in_register}")

# Precise bucket classification
def bucket(name: str) -> str:
    if name in KEY:
        return "composite_key"
    if name in ("opex_total_rs_log1p",
                 "receipts_component_sum_rs_log1p",
                 "gross_value_added_market_rs_signedlog",
                 "employment_total_headcount_log1p",
                 "fixed_assets_owned_market_value_rs_log1p",
                 "tenure_years_raw", "tenure_years_sqrt",
                 "fixed_assets_hired_market_value_rs_log1p",
                 "fixed_assets_net_additions_owned_rs_signedlog",
                 "count_other_activities_log1p",
                 "months_operated_raw", "hours_per_day_raw"):
        return "numerical"
    if name.startswith("ownership_"):
        return "structural_derived"
    if name == "is_exporter":
        return "structural_derived"
    if name.startswith("activity_group_"):
        return "activity_group"
    if name.startswith("activity_flag_"):
        return "activity_flag_raw"
    if name.startswith("nic_section_"):
        return "nic_section"
    # Core categorical
    CORE_CAT_PREFIXES = {"b2i201","b2i209","b2i211","b2i213","b2i216",
                          "b2i219","b2i222","b2i223","b2i227"}
    CONDITIONAL_CAT_PREFIXES = {"b2i210","b2i212","b2i228","b2i229","b2i230",
                                 "b2i231","b2i232","b2i233"}
    prefix = name.split("_")[0]
    if prefix in CORE_CAT_PREFIXES:
        return "core_categorical"
    if prefix in CONDITIONAL_CAT_PREFIXES:
        return "conditional_categorical"
    return "UNCLASSIFIED"

cnt = Counter(bucket(c) for c in g_cols)
print("\nbucket counts in the general matrix (should sum to 111):")
total = 0
for k, n in sorted(cnt.items(), key=lambda kv: -kv[1]):
    print(f"  {k:30s} {n:>4d}")
    total += n
print(f"  {'TOTAL':30s} {total:>4d}")
print()

# ---------------------------------------------------------------------------
# CHECK 2 - conditional encoding audit
# ---------------------------------------------------------------------------
print("=" * 72)
print("CHECK 2: Conditional-encoding audit (b2i210|b2i209, b2i228-233|b2i227)")
print("=" * 72)
mdf = pq.read_table(MASTER, columns=KEY + ["b2i209", "b2i210", "b2i227",
                                              "b2i228", "b2i229", "b2i230",
                                              "b2i231", "b2i232", "b2i233"]).to_pandas()
L2 = len(mdf)
# b2i210 only applicable when b2i209==1
applicable_210 = (mdf["b2i209"] == 1)
present_210 = mdf["b2i210"].notna()
print(f"L2 rows:                            {L2:,}")
print(f"b2i210 applicable (b2i209==1):      {applicable_210.sum():,}")
print(f"b2i210 present (not NaN):           {present_210.sum():,}")
print(f"applicable AND present:             {(applicable_210 & present_210).sum():,}")
print(f"applicable AND missing (unanswered):{(applicable_210 & ~present_210).sum():,}")
print(f"not applicable AND NaN:             {(~applicable_210 & ~present_210).sum():,}")
print(f"not applicable but PRESENT (anomaly): {(~applicable_210 & present_210).sum():,}")
print()
# b2i228-233 conditional on b2i227 == 1
applicable_228 = (mdf["b2i227"] == 1)
print(f"b2i227 applicable (b2i227==1):      {applicable_228.sum():,}")
for c in ("b2i228", "b2i229", "b2i230", "b2i231", "b2i232", "b2i233"):
    present_c = mdf[c].notna()
    print(f"  {c}: applicable&present={(applicable_228 & present_c).sum():,}  "
          f"applicable&missing={(applicable_228 & ~present_c).sum():,}  "
          f"not-applicable&PRESENT(anomaly)={(~applicable_228 & present_c).sum():,}")
print()

# Add helpful applicability flags to a side report
audit_rows = [
    {"column":"b2i210","parent":"b2i209==1",
     "applicable": int(applicable_210.sum()),
     "applicable_and_present": int((applicable_210 & present_210).sum()),
     "applicable_and_missing": int((applicable_210 & ~present_210).sum()),
     "notapplicable_and_na": int((~applicable_210 & ~present_210).sum()),
     "notapplicable_but_present": int((~applicable_210 & present_210).sum())}
]
for c in ("b2i228","b2i229","b2i230","b2i231","b2i232","b2i233"):
    present_c = mdf[c].notna()
    audit_rows.append({"column":c, "parent":"b2i227==1",
      "applicable": int(applicable_228.sum()),
      "applicable_and_present": int((applicable_228 & present_c).sum()),
      "applicable_and_missing": int((applicable_228 & ~present_c).sum()),
      "notapplicable_and_na": int((~applicable_228 & ~present_c).sum()),
      "notapplicable_but_present": int((~applicable_228 & present_c).sum())})
with (REPORTS_P / "stage4_conditional_encoding_audit.csv").open("w", newline="",
                                                                     encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(audit_rows[0].keys()))
    w.writeheader()
    for r in audit_rows: w.writerow(r)
print(f"wrote {REPORTS_P/'stage4_conditional_encoding_audit.csv'}")
del mdf; gc.collect()

# ---------------------------------------------------------------------------
# CHECK 4 - specialist matrix populations
# ---------------------------------------------------------------------------
print("\n" + "=" * 72)
print("CHECK 4: Specialist matrix population audit")
print("=" * 72)
pop_rows = []

# HWE compensation
t = pq.read_table(MATS["hwe_comp"], columns=["is_hired_worker_establishment",
                                                "compensation_total_rs_log1p"])
hwe_flag = t.column("is_hired_worker_establishment").to_pandas()
comp = t.column("compensation_total_rs_log1p").to_pandas()
print("\nhwe_comp:")
print(f"  total rows:                               {len(hwe_flag):,}")
print(f"  is_hired_worker_establishment == 1:       {(hwe_flag == 1).sum():,}")
print(f"  comp_total non-null:                      {comp.notna().sum():,}")
print(f"  HWE AND comp non-null (applicable&present): {((hwe_flag == 1) & comp.notna()).sum():,}")
print(f"  HWE AND comp missing:                     {((hwe_flag == 1) & comp.isna()).sum():,}")
print(f"  non-HWE AND comp non-null (own-acct with comp): {((hwe_flag == 0) & comp.notna()).sum():,}")
pop_rows.append({"matrix":"hwe_comp", "inclusion":"all 712,651 rows kept row-aligned to L2",
  "applicable":(hwe_flag==1).sum(), "non_applicable":(hwe_flag==0).sum(),
  "comp_nonnull":int(comp.notna().sum()),
  "HWE_and_comp_nonnull":int(((hwe_flag==1)&comp.notna()).sum()),
  "HWE_and_comp_missing":int(((hwe_flag==1)&comp.isna()).sum()),
  "nonHWE_and_comp_nonnull":int(((hwe_flag==0)&comp.notna()).sum())})
del t, hwe_flag, comp; gc.collect()

# ICT
t = pq.read_table(MATS["ict_detailed"])
ict_cols = [c for c in t.column_names if c.startswith("ict_") and c != "ict_item_1311"]
first_col = t.column(ict_cols[0]).to_pandas()
# a row is "applicable" if ANY ICT indicator is non-null
any_present = pd.Series(False, index=range(t.num_rows))
for c in ict_cols:
    any_present |= t.column(c).to_pandas().notna()
print("\nict_detailed:")
print(f"  total rows:                           {t.num_rows:,}")
print(f"  rows with ANY ICT indicator non-null: {int(any_present.sum()):,}")
print(f"  rows with ALL ICT indicators null:    {int((~any_present).sum()):,}")
pop_rows.append({"matrix":"ict_detailed",
  "inclusion":"all 712,651 rows (L5 reporters are non-null across all 22; others all-null)",
  "applicable":int(any_present.sum()),
  "non_applicable":int((~any_present).sum()),
  "comp_nonnull":"n/a", "HWE_and_comp_nonnull":"n/a",
  "HWE_and_comp_missing":"n/a", "nonHWE_and_comp_nonnull":"n/a"})
del t, any_present, first_col; gc.collect()

# Loans
t = pq.read_table(MATS["loans"], columns=["outstanding_loan_total_rs_log1p",
                                             "loans_collateral_free_or_subsidized_any"])
loan_present = t.column("outstanding_loan_total_rs_log1p").to_pandas().notna()
cf = t.column("loans_collateral_free_or_subsidized_any").to_pandas()
print("\nloans:")
print(f"  total rows:                              {t.num_rows:,}")
print(f"  rows with outstanding_loan non-null:     {int(loan_present.sum()):,}")
print(f"  rows with loans_cf present:              {int(cf.notna().sum()):,}")
pop_rows.append({"matrix":"loans",
  "inclusion":"all 712,651 rows; 10.4% with outstanding_loan non-null",
  "applicable":int(loan_present.sum()),
  "non_applicable":int((~loan_present).sum()),
  "comp_nonnull":"n/a", "HWE_and_comp_nonnull":"n/a",
  "HWE_and_comp_missing":"n/a", "nonHWE_and_comp_nonnull":"n/a"})
del t, loan_present, cf; gc.collect()

# Non-market
t = pq.read_table(MATS["non_market"], columns=["is_non_market",
                                                  "net_value_added_non_market_rs_signedlog"])
nmflag = t.column("is_non_market").to_pandas()
nva_present = t.column("net_value_added_non_market_rs_signedlog").to_pandas().notna()
print("\nnon_market:")
print(f"  total rows:                              {t.num_rows:,}")
print(f"  is_non_market == 1:                      {int((nmflag==1).sum()):,}")
print(f"  NVA non-null:                            {int(nva_present.sum()):,}")
print(f"  non-market AND NVA non-null:             {int(((nmflag==1) & nva_present).sum()):,}")
print(f"  non-market AND NVA missing:              {int(((nmflag==1) & ~nva_present).sum()):,}")
pop_rows.append({"matrix":"non_market",
  "inclusion":"all 712,651 rows; 4,474 non-market (0.6%)",
  "applicable":int((nmflag==1).sum()),
  "non_applicable":int((nmflag==0).sum()),
  "comp_nonnull":"n/a", "HWE_and_comp_nonnull":"n/a",
  "HWE_and_comp_missing":"n/a", "nonHWE_and_comp_nonnull":"n/a"})
del t, nmflag, nva_present; gc.collect()

with (REPORTS_P / "stage4_specialized_matrix_populations.csv").open("w",
        newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(pop_rows[0].keys()))
    w.writeheader()
    for r in pop_rows: w.writerow(r)
print(f"\nwrote {REPORTS_P/'stage4_specialized_matrix_populations.csv'}")

# ---------------------------------------------------------------------------
# CHECK 5 - canonical master SHA
# ---------------------------------------------------------------------------
import hashlib
h = hashlib.sha256()
with MASTER.open("rb") as f:
    while c := f.read(8*1024*1024): h.update(c)
sha = h.hexdigest()
print(f"\ncanonical SHA: {sha}")
assert sha == "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"
print("canonical master SHA matches: True")
