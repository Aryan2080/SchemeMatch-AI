"""Stage 2.1 L11 final reconciliation.

For each of the four monetary measures, independently verify:
- Source column.
- Component item codes actually present in raw.
- Whether item 1019 has a value on that column (potential grand-total path).
- Applicable population (non-missing count in the Stage 2.1 master).
- Source-level reconciliation (raw sum vs master value per key, where possible).
- Discrepancy count.
- Item 1001 behaviour on each value column.
"""
from __future__ import annotations
import gc
import os
import sys
import io
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("TEMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

KEY = ["fsu", "segno", "sss", "estno"]
RAW_L11 = Path(r"D:/Unsupervised/CSV_ASUSE2025/CSV_ASUSE2025/asuseL11.csv")
MASTER_S21 = Path(r"D:/Unsupervised/data/stage2_1/master_establishment.parquet")
VOLII_COMPONENTS = {1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}
LAND = 1001
GRAND = 1019

# ---------------------------------------------------------------------------
# 1. Raw scan: for each value column, which items populate it, and how often?
# ---------------------------------------------------------------------------
print("STEP 1: Raw-column item-code population (streamed over all L11 rows)")
print("=" * 72)

# per_item_count[value_col][item_code] = count of rows with non-null in that col at that item
per_item_count: dict[str, dict[int, int]] = {c: {} for c in ("b10c3", "b10c4", "b10c5", "b10c6")}
# Per-key partial sums (component set per Vol II)
agg_sum: dict[str, dict[tuple, float]] = {c: {} for c in ("b10c3", "b10c4", "b10c5", "b10c6")}
# Per-key item 1001 value per column
land_val: dict[str, dict[tuple, float]] = {c: {} for c in ("b10c3", "b10c4", "b10c5", "b10c6")}
# Per-key item 1019 value per column (checking if 1019 ever has values on c4/c5/c6)
grand_val: dict[str, dict[tuple, float]] = {c: {} for c in ("b10c3", "b10c4", "b10c5", "b10c6")}

for chunk in pd.read_csv(RAW_L11, dtype=str, chunksize=400_000,
                          usecols=KEY + ["b10c2", "b10c3", "b10c4", "b10c5", "b10c6"]):
    chunk["item"] = pd.to_numeric(chunk["b10c2"], errors="coerce").astype("Int64")
    for c in ("b10c3", "b10c4", "b10c5", "b10c6"):
        chunk[c + "_num"] = pd.to_numeric(chunk[c], errors="coerce")

    # Build composite key once
    keys_iter = list(zip(chunk["fsu"].astype(str),
                           chunk["segno"].astype(str),
                           chunk["sss"].astype(str),
                           chunk["estno"].astype(str)))
    items = chunk["item"].to_list()

    for c in ("b10c3", "b10c4", "b10c5", "b10c6"):
        vals = chunk[c + "_num"].to_list()
        for k, it, v in zip(keys_iter, items, vals):
            if pd.isna(it):
                continue
            it_i = int(it)
            if pd.notna(v):
                per_item_count[c][it_i] = per_item_count[c].get(it_i, 0) + 1
            # Component partial sum (Vol II: items 1002..1012)
            if it_i in VOLII_COMPONENTS and pd.notna(v):
                agg_sum[c][k] = agg_sum[c].get(k, 0.0) + float(v)
            if it_i == LAND and pd.notna(v):
                land_val[c][k] = float(v)
            if it_i == GRAND and pd.notna(v):
                grand_val[c][k] = float(v)
    del chunk, keys_iter, items; gc.collect()

print("Item-code x non-null-row-count per value column:")
print(f"  {'item':>6} | {'b10c3 (owned)':>14} | {'b10c4 (hired)':>14} | "
       f"{'b10c5 (addl)':>13} | {'b10c6 (rent)':>14}")
all_items = sorted(set().union(*(set(d.keys()) for d in per_item_count.values())))
for it in all_items:
    print(f"  {it:>6} | {per_item_count['b10c3'].get(it,0):>14,} | "
           f"{per_item_count['b10c4'].get(it,0):>14,} | "
           f"{per_item_count['b10c5'].get(it,0):>13,} | "
           f"{per_item_count['b10c6'].get(it,0):>14,}")
print()

# ---------------------------------------------------------------------------
# 2. Does item 1019 carry values on c4/c5/c6? (potential grand-total path)
# ---------------------------------------------------------------------------
print("STEP 2: Item 1019 populations per value column")
print("=" * 72)
for c in ("b10c3", "b10c4", "b10c5", "b10c6"):
    n_1019 = len(grand_val[c])
    print(f"  {c}: item 1019 non-null on {n_1019:,} keys")
print()

# ---------------------------------------------------------------------------
# 3. Reconcile each master feature against raw partial sums
# ---------------------------------------------------------------------------
print("STEP 3: Master-vs-raw reconciliation per feature")
print("=" * 72)
master_cols = ["fixed_assets_owned_market_value_rs",
                "fixed_assets_hired_market_value_rs",
                "fixed_assets_net_additions_owned_rs",
                "fixed_assets_rent_payable_hired_rs",
                "fixed_assets_land_owned_market_value_rs",
                "fixed_assets_land_hired_market_value_rs",
                "fixed_assets_land_rent_payable_rs"]
# NB: no "fixed_assets_land_net_additions_rs" — we're going to confirm the
# authorization-mandated investigation of item 1001 b10c5 explicitly.
master = pq.read_table(MASTER_S21, columns=KEY + master_cols).to_pandas()
master["_k"] = list(zip(master["fsu"], master["segno"], master["sss"], master["estno"]))

# Feature spec: (feature name, source value col, agg fn against raw)
def _owned_mv(k):
    # prefer item 1019 b10c3, fallback Σ(1002..1012) b10c3
    if k in grand_val["b10c3"]:
        return grand_val["b10c3"][k]
    return agg_sum["b10c3"].get(k)

def _hired_mv(k): return agg_sum["b10c4"].get(k)
def _net_add(k): return agg_sum["b10c5"].get(k)
def _rent(k):    return agg_sum["b10c6"].get(k)

def _land_owned(k): return land_val["b10c3"].get(k)
def _land_hired(k): return land_val["b10c4"].get(k)
def _land_rent(k):  return land_val["b10c6"].get(k)
def _land_additions(k): return land_val["b10c5"].get(k)  # the investigation

specs = [
    ("fixed_assets_owned_market_value_rs",   _owned_mv),
    ("fixed_assets_hired_market_value_rs",   _hired_mv),
    ("fixed_assets_net_additions_owned_rs",  _net_add),
    ("fixed_assets_rent_payable_hired_rs",   _rent),
    ("fixed_assets_land_owned_market_value_rs", _land_owned),
    ("fixed_assets_land_hired_market_value_rs", _land_hired),
    ("fixed_assets_land_rent_payable_rs",      _land_rent),
]
for col, fn in specs:
    series = master[col].to_list()
    keys = master["_k"].to_list()
    n_total = len(series)
    n_master_null = sum(1 for v in series if pd.isna(v))
    n_master_val = n_total - n_master_null
    mismatches = 0
    checked = 0
    for k, master_v in zip(keys, series):
        raw_v = fn(k)
        if pd.isna(master_v) and raw_v is None:
            continue
        if pd.notna(master_v) and raw_v is not None:
            checked += 1
            if abs(master_v - raw_v) >= 1:
                mismatches += 1
        else:
            # Only one side is present
            mismatches += 1
    print(f"  {col}")
    print(f"      master: {n_master_val:,} non-null ({n_master_null:,} NaN)")
    print(f"      checked against raw: {checked:,}")
    print(f"      mismatches: {mismatches}")
print()

# ---------------------------------------------------------------------------
# 4. Investigation: does item 1001 (land) have net additions on b10c5?
# ---------------------------------------------------------------------------
print("STEP 4: Item 1001 (land) behaviour on each value column")
print("=" * 72)
for c in ("b10c3", "b10c4", "b10c5", "b10c6"):
    n_land = len(land_val[c])
    print(f"  land (item 1001) on {c}: {n_land:,} non-null keys")
print()
# Additional detail for b10c5
n_land_c5 = len(land_val["b10c5"])
print(f"Item 1001 b10c5 (net additions on LAND): {n_land_c5:,} keys with a non-null value")
if n_land_c5:
    # Show distribution hints
    vals = list(land_val["b10c5"].values())
    import statistics
    try:
        pos = sum(1 for v in vals if v > 0)
        neg = sum(1 for v in vals if v < 0)
        zero = sum(1 for v in vals if v == 0)
        print(f"  distribution: positive={pos:,}, zero={zero:,}, negative={neg:,}")
        print(f"  min={min(vals):.0f}, max={max(vals):.0f}, median={statistics.median(vals):.0f}")
    except Exception as e:
        print(f"  (stats error: {e})")

# Confirm the master has NO fixed_assets_land_net_additions_rs feature
schema = pq.read_schema(MASTER_S21)
print()
print(f"Stage 2.1 master has 'fixed_assets_land_net_additions_rs': "
       f"{'YES' if 'fixed_assets_land_net_additions_rs' in schema.names else 'NO'}")
print(f"Stage 2.1 master has 'fixed_assets_depreciation_rs':       "
       f"{'YES' if 'fixed_assets_depreciation_rs' in schema.names else 'NO'}")

print()
print("DONE.")
