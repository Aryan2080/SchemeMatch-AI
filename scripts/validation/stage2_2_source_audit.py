"""Stage 2.2 source audit for the new feature `fixed_assets_land_net_additions_rs`.

Independent verification before the aggregator is built:
1. Confirm the L11 schema includes b10c2 (item) and b10c5 (value).
2. Count raw rows and non-null b10c5 values AT item 1001.
3. Check whether multiple rows per (composite-key, item=1001) exist
   (would require a sum-aggregation rule).
4. Verify the previously-reported 6,140-key coverage.
"""
from __future__ import annotations
import gc, io, os, sys
from pathlib import Path
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

KEY = ["fsu", "segno", "sss", "estno"]
RAW_L11 = Path(r"D:/Unsupervised/CSV_ASUSE2025/CSV_ASUSE2025/asuseL11.csv")

# 1. Header probe
hdr = pd.read_csv(RAW_L11, nrows=0).columns.tolist()
print("Raw L11 header columns:", hdr)
assert "b10c2" in hdr and "b10c5" in hdr, "expected columns b10c2 and b10c5 missing"
print()

# 2. Scan item 1001 occurrences and (key, item) multiplicity
item_1001_total_rows = 0
item_1001_with_value = 0
# (key, item=1001) multiplicity: expect each key appears at most once at item 1001
key_1001_counter: dict[tuple, int] = {}
# Collect values for the new feature
land_na = {}  # key -> sum b10c5 at item 1001 (or single value)

for chunk in pd.read_csv(RAW_L11, dtype=str, chunksize=400_000,
                          usecols=KEY + ["b10c2", "b10c5"]):
    chunk["item"] = pd.to_numeric(chunk["b10c2"], errors="coerce").astype("Int64")
    chunk["val"] = pd.to_numeric(chunk["b10c5"], errors="coerce")
    sub = chunk[chunk["item"] == 1001]
    item_1001_total_rows += len(sub)
    # key tuples
    keys = list(zip(sub["fsu"].astype(str), sub["segno"].astype(str),
                     sub["sss"].astype(str), sub["estno"].astype(str)))
    vals = sub["val"].to_list()
    for k, v in zip(keys, vals):
        key_1001_counter[k] = key_1001_counter.get(k, 0) + 1
        if pd.notna(v):
            item_1001_with_value += 1
            # Accumulate (summing — safe if multiple rows per key; identity if one row)
            land_na[k] = land_na.get(k, 0.0) + float(v)
    del chunk, sub; gc.collect()

print(f"Item-1001 raw rows (any b10c5, incl. NaN): {item_1001_total_rows:,}")
print(f"Item-1001 raw rows with non-null b10c5:    {item_1001_with_value:,}")
print(f"Distinct keys at item 1001:                 {len(key_1001_counter):,}")
print(f"Distinct keys with non-null b10c5:          {len(land_na):,}")
print()

# Multiplicity: how many keys have more than one row at item 1001?
multi_row_keys = {k: n for k, n in key_1001_counter.items() if n > 1}
print(f"Keys with MORE than one row at item 1001:   {len(multi_row_keys):,}")
if multi_row_keys:
    # Show a few examples
    sample = list(multi_row_keys.items())[:5]
    print("  examples (first 5):", sample)
print()

# 3. Cross-check with Stage 2.1 L11 aggregate's `l11_record_count` to confirm one row per key assumption
# at the aggregate level (presence of the key, not per-item).
l11 = pq.read_table(r"D:/Unsupervised/data/stage2_1/l11_agg.parquet",
                     columns=KEY).to_pandas()
print(f"Stage 2.1 L11 aggregate keys: {len(l11):,}")
print()

# 4. Save the per-key land-net-additions dict for the next step
out_path = Path(r"D:/Unsupervised/data/stage2_2/_raw_land_net_additions.parquet")
out_path.parent.mkdir(exist_ok=True, parents=True)
# Convert dict to arrow table
items = sorted(land_na.items())
keys_fsu = [k[0] for k, _ in items]
keys_seg = [k[1] for k, _ in items]
keys_sss = [k[2] for k, _ in items]
keys_est = [k[3] for k, _ in items]
vals = [v for _, v in items]
tbl = pa.table({
    "fsu": pa.array(keys_fsu, type=pa.string()),
    "segno": pa.array(keys_seg, type=pa.string()),
    "sss": pa.array(keys_sss, type=pa.string()),
    "estno": pa.array(keys_est, type=pa.string()),
    "fixed_assets_land_net_additions_rs": pa.array(vals, type=pa.float64()),
})
pq.write_table(tbl, out_path, compression="zstd")
print(f"wrote {out_path}: {tbl.num_rows} rows")
print()

print("DONE. If multi_row_keys == 0, one-row-per-key assumption holds and sum is identity.")
