"""Check whether Vol II `1019 = sum(items 1002..1012)` holds on b10c4/c5/c6
as well as on b10c3. If yes, current component-sum implementation is
equivalent to a 1019-preferred implementation on those columns.
"""
from __future__ import annotations
import gc, io, os, sys
from pathlib import Path
import pandas as pd
import numpy as np

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

KEY = ["fsu", "segno", "sss", "estno"]
RAW_L11 = Path(r"D:/Unsupervised/CSV_ASUSE2025/CSV_ASUSE2025/asuseL11.csv")
VOLII_COMPONENTS = {1002, 1003, 1004, 1005, 1006, 1007, 1008, 1011, 1012}
GRAND = 1019

# Per-column per-key: component sum and item-1019 value
agg_sum = {c: {} for c in ("b10c3", "b10c4", "b10c5", "b10c6")}
grand_val = {c: {} for c in ("b10c3", "b10c4", "b10c5", "b10c6")}

for chunk in pd.read_csv(RAW_L11, dtype=str, chunksize=300_000,
                          usecols=KEY + ["b10c2", "b10c3", "b10c4", "b10c5", "b10c6"]):
    chunk["item"] = pd.to_numeric(chunk["b10c2"], errors="coerce").astype("Int64")
    for c in ("b10c3", "b10c4", "b10c5", "b10c6"):
        chunk[c + "_num"] = pd.to_numeric(chunk[c], errors="coerce")
    keys = list(zip(chunk["fsu"].astype(str), chunk["segno"].astype(str),
                     chunk["sss"].astype(str), chunk["estno"].astype(str)))
    items = chunk["item"].to_list()
    for c in ("b10c3", "b10c4", "b10c5", "b10c6"):
        vals = chunk[c + "_num"].to_list()
        for k, it, v in zip(keys, items, vals):
            if pd.isna(it) or pd.isna(v):
                continue
            it_i = int(it)
            if it_i in VOLII_COMPONENTS:
                agg_sum[c][k] = agg_sum[c].get(k, 0.0) + float(v)
            if it_i == GRAND:
                grand_val[c][k] = float(v)
    del chunk, keys, items; gc.collect()

print("Vol II formula check: for each value column, does item 1019 == sum(items 1002..1012)?")
print("=" * 78)
for c in ("b10c3", "b10c4", "b10c5", "b10c6"):
    both_keys = set(grand_val[c].keys()) & set(agg_sum[c].keys())
    only_1019 = set(grand_val[c].keys()) - set(agg_sum[c].keys())
    only_comp = set(agg_sum[c].keys()) - set(grand_val[c].keys())
    mismatches = 0
    diffs = []
    for k in both_keys:
        d = abs(grand_val[c][k] - agg_sum[c][k])
        if d >= 1:
            mismatches += 1
            diffs.append(d)
    print(f"\n  {c}:")
    print(f"    keys with item 1019 non-null:          {len(grand_val[c]):,}")
    print(f"    keys with any component non-null:      {len(agg_sum[c]):,}")
    print(f"    keys with BOTH (checked for equality): {len(both_keys):,}")
    print(f"    mismatches (|1019 - sum| >= 1 Rs):     {mismatches}")
    if diffs:
        print(f"    max absolute discrepancy: {max(diffs):,.0f} Rs")
    print(f"    keys with 1019 only (no components):   {len(only_1019):,}")
    print(f"    keys with components only (no 1019):   {len(only_comp):,}")
