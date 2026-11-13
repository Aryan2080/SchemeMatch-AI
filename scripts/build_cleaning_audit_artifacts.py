"""Produce the Phase 2 audit CSVs:
  - cleaned_profile_schema.csv
  - dropped_columns_register.csv
  - derived_flags_validation.csv
"""
from __future__ import annotations
import csv, io, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import pandas as pd
import pyarrow.parquet as pq

OUT = Path(r"D:/Unsupervised/reports/cleaning")
CLEANED = Path(r"D:/Unsupervised/data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet")
V1 = Path(r"D:/Unsupervised/data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet")
MASTER = Path(r"D:/Unsupervised/data/processed/master_establishment.parquet")

# --- cleaned_profile_schema.csv ---
sc = pq.read_schema(CLEANED)
rows = []
for n, t in zip(sc.names, sc.types):
    col = pq.read_table(CLEANED, columns=[n]).column(n)
    rows.append({
        "column": n,
        "arrow_dtype": str(t),
        "n_present": col.length() - col.null_count,
        "n_null": col.null_count,
        "role": ("derived_flag" if n in (
            "has_registration_type_response", "b2i215_year_validity",
            "receipts_below_operating_expenses", "reported_zero_receipts",
            "has_negative_market_gva", "extreme_receipts_review_required")
                 else "inherited_from_v1"),
    })
with (OUT / "cleaned_profile_schema.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows: w.writerow(r)
print(f"wrote {OUT/'cleaned_profile_schema.csv'}: {len(rows)} rows")

# --- dropped_columns_register.csv ---
# Reconcile the 8 named columns across master + v1 + cleaned
master_cols = set(pq.read_schema(MASTER).names)
v1_cols = set(pq.read_schema(V1).names)
cleaned_cols = set(sc.names)
CANDIDATES = [
    ("loans_advanced_total_rs",        "Block 11.1 empty in raw source"),
    ("loans_advanced_from_1129",       "Block 11.1 empty in raw source"),
    ("loans_advanced_from_components", "Block 11.1 empty in raw source"),
    ("loans_advanced_interest_total_rs","Block 11.1 empty in raw source"),
    ("pct_receipts_761",               "100% NaN in the Phase 2 extraction"),
    ("pct_receipts_762",               "100% NaN in the Phase 2 extraction"),
    ("pct_receipts_763",               "100% NaN in the Phase 2 extraction"),
    ("pct_receipts_764",               "100% NaN in the Phase 2 extraction"),
]
drop_rows = []
for c, reason in CANDIDATES:
    drop_rows.append({
        "column_in_authorization":       c,
        "actually_in_master":            c in master_cols,
        "in_profiles_v1":                c in v1_cols,
        "in_cleaned_profile":            c in cleaned_cols,
        "net_action":                    ("excluded from cleaned profile via v1 inheritance"
                                            if c in master_cols and c not in v1_cols
                                            else "unknown name - not in master or v1"),
        "reason":                        reason,
    })
# Append reconciliation notes
drop_rows.append({
    "column_in_authorization":       "loans_advanced_from_1129_rs",
    "actually_in_master":            "FALSE (authorization used `_rs` suffix; actual master column is `loans_advanced_from_1129`)",
    "in_profiles_v1":                False,
    "in_cleaned_profile":            False,
    "net_action":                    "name discrepancy - actual column is `loans_advanced_from_1129` without `_rs` suffix",
    "reason":                        "spelling difference between authorization and the aggregation module",
})
drop_rows.append({
    "column_in_authorization":       "loans_advanced_from_components_rs",
    "actually_in_master":            "FALSE (authorization used `_rs` suffix; actual master column is `loans_advanced_from_components`)",
    "in_profiles_v1":                False,
    "in_cleaned_profile":            False,
    "net_action":                    "name discrepancy - actual column is `loans_advanced_from_components` without `_rs` suffix",
    "reason":                        "spelling difference",
})
with (OUT / "dropped_columns_register.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(drop_rows[0].keys()))
    w.writeheader()
    for r in drop_rows: w.writerow(r)
print(f"wrote {OUT/'dropped_columns_register.csv'}: {len(drop_rows)} rows")

# --- derived_flags_validation.csv ---
cleaned = pq.read_table(CLEANED, columns=[
    "has_registration_type_response", "b2i215_year_validity",
    "receipts_below_operating_expenses", "reported_zero_receipts",
    "has_negative_market_gva", "extreme_receipts_review_required",
]).to_pandas()
val_rows = []
for col in ("has_registration_type_response",):
    v = cleaned[col].astype("boolean")
    val_rows.append({"flag": col, "True": int((v == True).sum()),
                       "False": int((v == False).sum()), "NA": int(v.isna().sum()),
                       "notes": "per the Phase 1 §D check"})
for col in ("receipts_below_operating_expenses", "reported_zero_receipts",
             "has_negative_market_gva"):
    v = cleaned[col].astype("boolean")
    val_rows.append({"flag": col, "True": int((v == True).sum()),
                       "False": int((v == False).sum()), "NA": int(v.isna().sum()),
                       "notes": "nullable boolean — NA where source value NaN or inapplicable"})
# b2i215_year_validity (categorical)
yv = cleaned["b2i215_year_validity"]
val_rows.append({"flag": "b2i215_year_validity",
                   "True": f"VALID={(yv=='VALID').sum()}",
                   "False": f"INVALID={(yv=='INVALID').sum()}",
                   "NA":    f"MISSING={(yv=='MISSING').sum()}",
                   "notes": "3-category status (not boolean)"})
err = cleaned["extreme_receipts_review_required"].astype("boolean")
val_rows.append({"flag": "extreme_receipts_review_required",
                   "True": int((err==True).sum()),
                   "False": int((err==False).sum()),
                   "NA": int(err.isna().sum()),
                   "notes": "surgical flag for 1 establishment (fsu=89577, segno=9, sss=08, estno=001)"})
with (OUT / "derived_flags_validation.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(val_rows[0].keys()))
    w.writeheader()
    for r in val_rows: w.writerow(r)
print(f"wrote {OUT/'derived_flags_validation.csv'}: {len(val_rows)} rows")
