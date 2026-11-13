"""Stage 4B - Feature quality assessment.

Produces three CSV artefacts under reports/feature_selection/:
  - numerical_quality.csv  (per numeric feature: quantiles, skew, zeros, negatives, outliers)
  - categorical_quality.csv (per categorical/binary feature: cardinality, top-10 value counts)
  - correlation_matrix.csv  (Spearman and Pearson for the shortlisted monetary features)

Streams column-at-a-time with pyarrow to keep memory bounded.
"""
from __future__ import annotations
import csv
import gc
import io
import os
import sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

MASTER = Path(r"D:/Unsupervised/data/processed/master_establishment.parquet")
OUT_DIR = Path(r"D:/Unsupervised/reports/feature_selection")
OUT_DIR.mkdir(exist_ok=True, parents=True)
NUM_CSV = OUT_DIR / "numerical_quality.csv"
CAT_CSV = OUT_DIR / "categorical_quality.csv"
CORR_CSV = OUT_DIR / "correlation_matrix.csv"
L2_ROW_COUNT = 712_651

# Pull inventory to know each column's role
import csv as _csv
with (OUT_DIR / "feature_inventory.csv").open(encoding="utf-8") as f:
    inventory = list(_csv.DictReader(f))
role_by_col = {r["column"]: r["role"] for r in inventory}

NUMERIC_ROLES = {
    "numeric_continuous_rs", "numeric_continuous_rs_signed",
    "numeric_continuous", "numeric_discrete",
}
CATEGORICAL_ROLES = {
    "nominal_categorical", "ordinal_categorical", "binary_categorical",
    "nominal_sensitive", "ordinal_sensitive_borderline",
    "binary_sensitive_borderline", "nominal_high_cardinality",
    "derived_binary", "derived_ordinal", "record_presence",
    "nominal_or_numeric_unverified",
}

numeric_cols = [c for c, r in role_by_col.items() if r in NUMERIC_ROLES]
categorical_cols = [c for c, r in role_by_col.items() if r in CATEGORICAL_ROLES]
print(f"numeric columns:      {len(numeric_cols)}")
print(f"categorical columns:  {len(categorical_cols)}")

# ---------------------------------------------------------------------------
# A. Numerical quality
# ---------------------------------------------------------------------------
num_rows: list[dict] = []
for i, col_name in enumerate(numeric_cols, 1):
    t = pq.read_table(MASTER, columns=[col_name])
    arr = t.column(col_name)
    n = arr.length(); n_null = arr.null_count
    nn = arr.drop_null()
    # Pull to numpy for stats
    try:
        a = nn.to_numpy(zero_copy_only=False)
    except Exception:
        del t, arr, nn; gc.collect()
        num_rows.append({"column": col_name, "error": "to_numpy failed"})
        continue
    if a.size == 0:
        stats = {
            "n_present": 0, "n_zero": 0, "n_negative": 0,
            "min": None, "p01": None, "p05": None, "p25": None,
            "median": None, "p75": None, "p95": None, "p99": None,
            "max": None, "mean": None, "std": None, "skew": None,
            "iqr": None, "outlier_hi_fence": None, "n_outliers_hi": None,
        }
    else:
        q01, q05, q25, med, q75, q95, q99 = np.percentile(
            a, [1, 5, 25, 50, 75, 95, 99])
        iqr = q75 - q25
        hi_fence = q75 + 1.5 * iqr
        n_outliers_hi = int((a > hi_fence).sum())
        m = a.mean()
        sd = a.std()
        skew = float(np.nan)
        if sd > 0:
            # Fisher-Pearson skewness, sample size n
            skew = float(((a - m) ** 3).mean() / (sd ** 3))
        stats = {
            "n_present": int(a.size),
            "n_zero":    int((a == 0).sum()),
            "n_negative":int((a < 0).sum()),
            "min":       float(a.min()),
            "p01":       float(q01),
            "p05":       float(q05),
            "p25":       float(q25),
            "median":    float(med),
            "p75":       float(q75),
            "p95":       float(q95),
            "p99":       float(q99),
            "max":       float(a.max()),
            "mean":      float(m),
            "std":       float(sd),
            "skew":      round(skew, 4) if np.isfinite(skew) else None,
            "iqr":       float(iqr),
            "outlier_hi_fence": float(hi_fence),
            "n_outliers_hi": n_outliers_hi,
        }
    row = {"column": col_name,
            "arrow_dtype": str(arr.type),
            "role": role_by_col[col_name],
            "n_null": n_null,
            "pct_missing": round(100.0 * n_null / L2_ROW_COUNT, 4),
            **stats}
    num_rows.append(row)
    del t, arr, nn, a; gc.collect()
    if i % 10 == 0 or i == len(numeric_cols):
        print(f"  numeric  [{i}/{len(numeric_cols)}] {col_name}")

with NUM_CSV.open("w", newline="", encoding="utf-8") as f:
    fieldnames = list(num_rows[0].keys()) if num_rows else []
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    for r in num_rows: w.writerow(r)
print(f"wrote {NUM_CSV}: {len(num_rows)} rows")

# ---------------------------------------------------------------------------
# B. Categorical quality
# ---------------------------------------------------------------------------
cat_rows: list[dict] = []
for i, col_name in enumerate(categorical_cols, 1):
    t = pq.read_table(MASTER, columns=[col_name])
    arr = t.column(col_name)
    arrow_dtype = str(arr.type)
    n_null = arr.null_count
    # Count value frequencies
    try:
        vcs = pc.value_counts(arr)
        values = vcs.field("values").to_pylist()
        counts = vcs.field("counts").to_pylist()
        pairs = sorted(zip(values, counts), key=lambda p: (p[1] is None, -p[1] if p[1] else 0))
        n_unique = len([v for v in values if v is not None])
        top10 = pairs[:10]
    except Exception as e:
        n_unique = -1
        top10 = []
    top10_str = "; ".join(f"{v}:{c}" for v, c in top10)
    # Rare categories: < 1% of present rows
    present = L2_ROW_COUNT - n_null
    threshold = max(1, int(0.01 * present))
    rare_count = sum(1 for v, c in zip(values, counts)
                      if v is not None and c < threshold) if n_unique > 0 else 0

    cat_rows.append({
        "column":       col_name,
        "arrow_dtype":  arrow_dtype,
        "role":         role_by_col[col_name],
        "n_null":       n_null,
        "pct_missing":  round(100.0 * n_null / L2_ROW_COUNT, 4),
        "n_unique":     n_unique,
        "rare_cats_below_1pct": rare_count,
        "top10_values_and_counts": top10_str,
    })
    del t, arr; gc.collect()
    if i % 10 == 0 or i == len(categorical_cols):
        print(f"  categorical [{i}/{len(categorical_cols)}] {col_name}")

with CAT_CSV.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(cat_rows[0].keys()))
    w.writeheader()
    for r in cat_rows: w.writerow(r)
print(f"wrote {CAT_CSV}: {len(cat_rows)} rows")

# ---------------------------------------------------------------------------
# C. Correlation matrix for shortlisted monetary features (candidate for
# clustering). Use Spearman to handle skew; Pearson as secondary.
# ---------------------------------------------------------------------------
SHORTLIST = [
    "opex_total_rs",
    "receipts_component_sum_rs",
    "other_receipts_component_sum_rs",
    "gross_value_added_market_rs",
    "net_value_added_non_market_rs",
    "employment_total_headcount",
    "compensation_total_rs",
    "fixed_assets_owned_market_value_rs",
    "fixed_assets_hired_market_value_rs",
    "fixed_assets_net_additions_owned_rs",
    "fixed_assets_rent_payable_hired_rs",
    "outstanding_loan_total_rs",
    "tenure_under_current_owner_at_location",
]
SHORTLIST = [c for c in SHORTLIST if c in role_by_col]
print(f"\ncorrelation matrix on {len(SHORTLIST)} shortlisted features ...")
# Load only these columns at once (small)
tbl = pq.read_table(MASTER, columns=SHORTLIST).to_pandas()
# Spearman + Pearson
corr_s = tbl.corr(method="spearman", numeric_only=True).round(3)
corr_p = tbl.corr(method="pearson",  numeric_only=True).round(3)
with CORR_CSV.open("w", newline="", encoding="utf-8") as f:
    f.write("# Spearman rank correlation\n")
    corr_s.to_csv(f)
    f.write("\n# Pearson correlation (for reference; affected by skew)\n")
    corr_p.to_csv(f)
print(f"wrote {CORR_CSV}")
