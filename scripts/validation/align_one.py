"""Align a single aggregate parquet to L2 row order, written to stage2_1/aligned/.

Usage:
    align_one.py <tag> <path-to-agg-parquet>

Runs in its own fresh Python process so dict-based projection doesn't fight
cumulative memory pressure with the main driver.
"""
from __future__ import annotations
import gc
import os
import sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("TEMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

pa.set_cpu_count(1)
KEY = ["fsu", "segno", "sss", "estno"]
L2_ROW_COUNT = 712_651
ACCEPTED = Path(r"D:/Unsupervised/data/interim")
ALIGNED = Path(r"D:/Unsupervised/data/stage2_1/aligned")
ALIGNED.mkdir(exist_ok=True, parents=True)


def _rename_duplicate_key_cols(table: pa.Table) -> pa.Table:
    drop_cols = []
    for c in table.column_names:
        if c in ("sch", "sec", "nssreg", "dist", "strm", "sstrm",
                  "subrnd", "sro", "level", "mlt"):
            drop_cols.append(c)
    return table.drop(drop_cols) if drop_cols else table


def main(tag: str, agg_path: Path) -> None:
    out_path = ALIGNED / f"{tag}.parquet"
    if out_path.exists():
        print(f"{tag} already aligned", flush=True)
        return

    # Load L2 base keys and build row-index dict
    l2 = pq.read_table(ACCEPTED / "l2_base.parquet", columns=KEY)
    keys = list(zip(
        l2.column("fsu").to_pylist(),
        l2.column("segno").to_pylist(),
        l2.column("sss").to_pylist(),
        l2.column("estno").to_pylist(),
    ))
    del l2; gc.collect()
    key_to_idx = {k: i for i, k in enumerate(keys)}
    del keys; gc.collect()
    print(f"indexed {len(key_to_idx)} L2 keys", flush=True)

    # Read the aggregate and project each column into L2 order in-place.
    # Use pyarrow ChunkedArray.combine_chunks + to_numpy for memory-friendly transfer.
    tbl = pq.read_table(agg_path)
    tbl = _rename_duplicate_key_cols(tbl)

    # Build the position array in chunks
    fsu = tbl.column("fsu")
    segno = tbl.column("segno")
    sss = tbl.column("sss")
    estno = tbl.column("estno")
    n = tbl.num_rows
    positions = np.empty(n, dtype=np.int64)
    batch = 50_000
    i = 0
    while i < n:
        j = min(i + batch, n)
        for k in range(i, j):
            positions[k] = key_to_idx[(fsu[k].as_py(), segno[k].as_py(),
                                          sss[k].as_py(), estno[k].as_py())]
        i = j
    print(f"positions built for {n} aggregate rows", flush=True)
    del fsu, segno, sss, estno; gc.collect()

    # Only need to free key_to_idx now
    key_to_idx.clear()
    del key_to_idx; gc.collect()

    # Project each non-key column
    seen_l2 = set(pq.read_schema(ACCEPTED / "l2_base.parquet").names)
    new_cols = {}
    for col_name in tbl.column_names:
        if col_name in KEY:
            continue
        out_name = f"{tag}_{col_name}" if col_name in seen_l2 else col_name
        # Project using numpy fancy indexing where possible
        col_values = tbl.column(col_name).to_pylist()
        full = [None] * L2_ROW_COUNT
        for p, v in zip(positions, col_values):
            full[p] = v
        new_cols[out_name] = pa.array(full, type=tbl.column(col_name).type)
        del full, col_values; gc.collect()
        print(f"  projected {out_name}", flush=True)
    del tbl, positions; gc.collect()

    aligned = pa.table(new_cols)
    pq.write_table(aligned, out_path, compression="zstd", row_group_size=50_000)
    print(f"wrote {out_path} ({aligned.num_rows} rows x {aligned.num_columns} cols)",
          flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: align_one.py <tag> <path-to-agg-parquet>")
    main(sys.argv[1], Path(sys.argv[2]))
