"""Stage-3 isolated reproducibility check (safety amendment §7).

Runs ONE aggregator (L12, the smallest) against raw CSVs, writes to an
ISOLATED location `data/validation/rebuild_candidate/`, and diffs the result
against the accepted Stage 2 output. **Never overwrites accepted outputs.**
"""
from __future__ import annotations
import sys
import io
from pathlib import Path
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)
sys.path.insert(0, r"D:/Unsupervised/src")
from schememmatch.aggregation import aggregate_l12, aggregate_l15

REBUILD = Path(r"D:/Unsupervised/data/validation/rebuild_candidate")
REBUILD.mkdir(exist_ok=True, parents=True)

ACCEPTED_DIR = Path(r"D:/Unsupervised/data/interim")

print("=" * 70)
print("Isolated rebuild: L12 (74,241 rows)")
print("=" * 70)
new_l12 = aggregate_l12()
new_l12_path = REBUILD / "l12_agg.parquet"
new_l12.to_parquet(new_l12_path, engine="pyarrow", compression="zstd", index=False)
print(f"wrote {new_l12_path}: shape={new_l12.shape}")

# Compare against accepted
acc = pd.read_parquet(ACCEPTED_DIR / "l12_agg.parquet", engine="pyarrow")
print(f"accepted shape: {acc.shape}")
# Column set equality
cols_new = set(new_l12.columns); cols_acc = set(acc.columns)
print(f"columns equal: {cols_new == cols_acc}")
if cols_new != cols_acc:
    print(f"  only in new: {cols_new - cols_acc}")
    print(f"  only in acc: {cols_acc - cols_new}")

# Key set equality
KEY = ["fsu", "segno", "sss", "estno"]
k_new = set(zip(new_l12["fsu"], new_l12["segno"], new_l12["sss"], new_l12["estno"]))
k_acc = set(zip(acc["fsu"], acc["segno"], acc["sss"], acc["estno"]))
print(f"key set equal: {k_new == k_acc} (|new|={len(k_new)}, |acc|={len(k_acc)}, symdiff={len(k_new ^ k_acc)})")

# Bit-exact value equality on common columns
mrg = new_l12.merge(acc, on=KEY, suffixes=("_new", "_acc"))
print(f"merged rows: {len(mrg):,}")
mismatches = []
for c in sorted(cols_new & cols_acc):
    if c in KEY:
        continue
    cn = f"{c}_new"; ca = f"{c}_acc"
    if cn not in mrg.columns or ca not in mrg.columns:
        continue
    # NaN-aware equality
    a = mrg[cn]; b = mrg[ca]
    eq = ((a.isna() & b.isna()) | (a == b))
    neq = (~eq).sum()
    if neq:
        mismatches.append((c, int(neq)))
print(f"columns with ANY value mismatch between isolated-rebuild and accepted: {len(mismatches)}")
for c, n in mismatches[:10]:
    print(f"  {c}: {n} rows differ")

# Clean up isolated outputs to keep D: free
new_l12_path.unlink()
print()
print(f"(cleaned up {new_l12_path})")

# Repeat for L15
print()
print("=" * 70)
print("Isolated rebuild: L15 (321,855 rows)")
print("=" * 70)
new_l15 = aggregate_l15()
new_l15_path = REBUILD / "l15_agg.parquet"
new_l15.to_parquet(new_l15_path, engine="pyarrow", compression="zstd", index=False)
print(f"wrote {new_l15_path}: shape={new_l15.shape}")
acc15 = pd.read_parquet(ACCEPTED_DIR / "l15_agg.parquet", engine="pyarrow")
print(f"accepted shape: {acc15.shape}")
cols_new = set(new_l15.columns); cols_acc = set(acc15.columns)
print(f"columns equal: {cols_new == cols_acc}")
k_new = set(zip(new_l15["fsu"], new_l15["segno"], new_l15["sss"], new_l15["estno"]))
k_acc = set(zip(acc15["fsu"], acc15["segno"], acc15["sss"], acc15["estno"]))
print(f"key set equal: {k_new == k_acc} (|new|={len(k_new)}, |acc|={len(k_acc)})")
mrg = new_l15.merge(acc15, on=KEY, suffixes=("_new", "_acc"))
mismatches = []
for c in sorted(cols_new & cols_acc):
    if c in KEY: continue
    cn = f"{c}_new"; ca = f"{c}_acc"
    if cn not in mrg.columns or ca not in mrg.columns:
        continue
    a = mrg[cn]; b = mrg[ca]
    eq = ((a.isna() & b.isna()) | (a == b))
    neq = (~eq).sum()
    if neq:
        mismatches.append((c, int(neq)))
print(f"columns with ANY value mismatch: {len(mismatches)}")
for c, n in mismatches[:10]:
    print(f"  {c}: {n} rows differ")
new_l15_path.unlink()
print(f"(cleaned up {new_l15_path})")
