"""Phase 2 validation + row-by-row feature register builder.

Produces:
  - reports/preprocessing/stage4_phase2_validation.md (verdict matrix)
  - reports/feature_selection/feature_register_final.csv (per-column final decision)
  - reports/preprocessing/matrix_schemas.csv (one row per (matrix, column))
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

KEY = ["fsu", "segno", "sss", "estno"]
L2_ROW_COUNT = 712_651
FS_DIR = Path(r"D:/Unsupervised/data/processed/feature_selection")
MASTER = Path(r"D:/Unsupervised/data/processed/master_establishment.parquet")
REPORTS = Path(r"D:/Unsupervised/reports/preprocessing")
REPORTS.mkdir(parents=True, exist_ok=True)
FS_REPORTS = Path(r"D:/Unsupervised/reports/feature_selection")
FS_REPORTS.mkdir(parents=True, exist_ok=True)

MATRICES = {
    "general":        FS_DIR / "candidate_matrix_general.parquet",
    "hwe_comp":       FS_DIR / "candidate_matrix_hwe_compensation.parquet",
    "ict_detailed":   FS_DIR / "candidate_matrix_ict_detailed.parquet",
    "loans":          FS_DIR / "candidate_matrix_loans.parquet",
    "non_market":     FS_DIR / "candidate_matrix_non_market.parquet",
}

# ---------------------------------------------------------------------------
# A. Schema CSV
# ---------------------------------------------------------------------------
schema_rows = []
for tag, p in MATRICES.items():
    schema = pq.read_schema(p)
    md = pq.read_metadata(p)
    print(f"{tag}: {md.num_rows:,} rows x {md.num_columns} cols")
    for n, t in zip(schema.names, schema.types):
        col = pq.read_table(p, columns=[n]).column(n)
        n_null = col.null_count
        schema_rows.append({
            "matrix": tag, "column": n, "arrow_dtype": str(t),
            "n_null": n_null, "pct_missing": round(100.0 * n_null / L2_ROW_COUNT, 4),
            "n_present": L2_ROW_COUNT - n_null,
        })
        del col
    gc.collect()

with (REPORTS / "matrix_schemas.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(schema_rows[0].keys()))
    w.writeheader()
    for r in schema_rows: w.writerow(r)
print(f"wrote {REPORTS/'matrix_schemas.csv'}")

# ---------------------------------------------------------------------------
# B. Integrity checks per matrix
# ---------------------------------------------------------------------------
checks = []
l2_keys_df = pq.read_table(r"D:/Unsupervised/data/interim/l2_base.parquet",
                            columns=KEY).to_pandas()
kl2 = set(zip(l2_keys_df["fsu"], l2_keys_df["segno"],
                l2_keys_df["sss"], l2_keys_df["estno"]))

for tag, p in MATRICES.items():
    tbl = pq.read_table(p, columns=KEY).to_pandas()
    km = set(zip(tbl["fsu"], tbl["segno"], tbl["sss"], tbl["estno"]))
    check = {
        "matrix": tag,
        "rows": pq.read_metadata(p).num_rows,
        "cols": pq.read_metadata(p).num_columns,
        "keys_equal_L2": km == kl2,
        "symmetric_diff": len(km ^ kl2),
        "dup_keys": int(tbl.duplicated(subset=KEY).sum()),
    }
    # key dtypes
    schema = pq.read_schema(p)
    check["keys_string_dtype"] = all(
        str(schema.field(k).type) == "string" for k in KEY)
    checks.append(check)
    del tbl; gc.collect()

for c in checks:
    print(c)

# ---------------------------------------------------------------------------
# C. Canonical SHA still unchanged
# ---------------------------------------------------------------------------
import hashlib
h = hashlib.sha256()
with MASTER.open("rb") as f:
    while chunk := f.read(8 * 1024 * 1024):
        h.update(chunk)
canonical_sha = h.hexdigest()
expected_sha = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"
assert canonical_sha == expected_sha, f"canonical mutated! {canonical_sha}"
print(f"canonical SHA unchanged: {canonical_sha}")

# ---------------------------------------------------------------------------
# D. Feature register (row-by-row)
# ---------------------------------------------------------------------------
inv = list(csv.DictReader(
    open(FS_REPORTS / "feature_inventory.csv", encoding="utf-8")))
by_col = {r["column"]: r for r in inv}

# Build register from each matrix's columns (include MATRIX source for each col)
register = []
# Map general-matrix columns to origins (hand-curated)
GEN_ORIGIN = {
    # transforms
    "opex_total_rs_log1p": ("opex_total_rs", "log1p", "monetary (Rs.)"),
    "receipts_component_sum_rs_log1p": ("receipts_component_sum_rs", "log1p", "monetary (Rs.)"),
    "gross_value_added_market_rs_signedlog": ("gross_value_added_market_rs",
                                                "signed_log1p",
                                                "monetary (Rs., may be negative)"),
    "employment_total_headcount_log1p": ("employment_total_headcount", "log1p", "count"),
    "fixed_assets_owned_market_value_rs_log1p": ("fixed_assets_owned_market_value_rs",
                                                   "log1p", "monetary (Rs.)"),
    "tenure_years_raw": ("tenure_under_current_owner_at_location",
                          "identity", "years"),
    "tenure_years_sqrt": ("tenure_under_current_owner_at_location",
                           "sqrt", "years^0.5"),
    "fixed_assets_hired_market_value_rs_log1p": ("fixed_assets_hired_market_value_rs",
                                                   "log1p", "monetary (Rs.)"),
    "fixed_assets_net_additions_owned_rs_signedlog": (
        "fixed_assets_net_additions_owned_rs", "signed_log1p",
        "monetary (Rs., may be negative)"),
    "count_other_activities_log1p": ("b2i208", "log1p", "count"),
    "months_operated_raw": ("b2i217", "identity", "months"),
    "hours_per_day_raw": ("b2i218", "identity", "hours"),
    "is_exporter": ("is_exporter", "boolean->Int8", "0/1"),
}

for tag, p in MATRICES.items():
    schema = pq.read_schema(p)
    for n in schema.names:
        if n in KEY:
            continue
        origin, transform, unit = "", "", ""
        if tag == "general":
            if n.startswith("ownership_"):
                origin, transform, unit = "ownership_form", "one_hot", "0/1"
            elif n.startswith("b2i") and "_" in n and n.split("_")[0].startswith("b2i"):
                origin = n.split("_")[0]
                transform = "one_hot"
                unit = "0/1"
            elif n.startswith("nic_section_"):
                origin, transform, unit = "b2i202a", "NIC_2008_section_map_then_one_hot", "0/1"
            elif n.startswith("activity_group_"):
                origin = "b2pt1i251..b2pt1i264 (14 flags)"
                transform = "multi_hot_group"
                unit = "0/1"
            elif n.startswith("activity_flag_"):
                orig_col = "b2pt1" + n.replace("activity_flag_", "")
                origin = orig_col
                transform = "yes1_no2->1_0"
                unit = "0/1"
            else:
                o = GEN_ORIGIN.get(n, ("", "", ""))
                origin, transform, unit = o
        elif tag == "hwe_comp":
            if n.endswith("_log1p"):
                origin = n.replace("_log1p", "")
                transform = "log1p"; unit = "monetary (Rs.)"
            elif n == "is_hired_worker_establishment":
                origin, transform, unit = "b2i213", "(b2i213==1)->Int8", "0/1"
        elif tag == "ict_detailed":
            origin, transform, unit = n, "boolean->Int8", "0/1"
        elif tag == "loans":
            if n.endswith("_log1p"):
                origin = n.replace("_log1p", "")
                transform = "log1p"; unit = "monetary (Rs.) or count"
            else:
                origin, transform, unit = n, "boolean->Int8", "0/1"
        elif tag == "non_market":
            if n == "is_non_market":
                origin = "b2i209=1 OR b2i202b=70100"
                transform = "composite boolean"; unit = "0/1"
            elif n.endswith("_log1p"):
                origin = n.replace("_log1p", ""); transform = "log1p"; unit = "monetary (Rs.)"
            elif n.endswith("_signedlog"):
                origin = n.replace("_signedlog", ""); transform = "signed_log1p"
                unit = "monetary (Rs., may be negative)"
        register.append({
            "matrix": tag,
            "column": n,
            "origin": origin,
            "transform": transform,
            "unit": unit,
        })

with (FS_REPORTS / "feature_register_final.csv").open("w", newline="",
                                                          encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(register[0].keys()))
    w.writeheader()
    for r in register: w.writerow(r)
print(f"wrote {FS_REPORTS/'feature_register_final.csv'}: {len(register)} rows")
