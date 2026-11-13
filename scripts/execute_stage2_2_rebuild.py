"""Stage 2.2 — add `fixed_assets_land_net_additions_rs` to the Stage 2.1 master.

- Preserves Stage 2.1 outputs unchanged.
- Writes new artefacts under `data/stage2_2/`:
    - l11_agg.parquet (Stage 2.1 L11 + the new column)
    - master_establishment.parquet (Stage 2.1 master + the new column)
- Appends via memory-safe pyarrow column projection (no pandas round-trip of the full master).
"""
from __future__ import annotations
import gc
import io
import os
import sys
from pathlib import Path

_D_TMP = Path(r"D:/Unsupervised/.tmp")
_D_TMP.mkdir(exist_ok=True, parents=True)
for v in ("TMP", "TEMP", "TMPDIR"):
    os.environ[v] = str(_D_TMP)
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch.logging_utils import get_logger  # noqa: E402

log = get_logger("stage2_2_rebuild")
KEY = ["fsu", "segno", "sss", "estno"]
L2_ROW_COUNT = 712_651

OUT_DIR = Path(r"D:/Unsupervised/data/stage2_2")
OUT_DIR.mkdir(exist_ok=True, parents=True)
ACCEPTED_S21 = Path(r"D:/Unsupervised/data/stage2_1")
RAW_LAND = OUT_DIR / "_raw_land_net_additions.parquet"


def _build_l2_aligned_column(raw_path: Path, col_name: str) -> pa.Array:
    """Project a (key -> value) raw table into L2 row order and return a pyarrow Array."""
    # Build key -> L2 idx
    log.info("  indexing L2 keys ...")
    l2 = pq.read_table(r"D:/Unsupervised/data/interim/l2_base.parquet", columns=KEY)
    keys = list(zip(l2.column("fsu").to_pylist(),
                      l2.column("segno").to_pylist(),
                      l2.column("sss").to_pylist(),
                      l2.column("estno").to_pylist()))
    del l2; gc.collect()
    key_to_idx = {k: i for i, k in enumerate(keys)}
    del keys; gc.collect()
    assert len(key_to_idx) == L2_ROW_COUNT

    tbl = pq.read_table(raw_path)
    rkeys = list(zip(tbl.column("fsu").to_pylist(),
                       tbl.column("segno").to_pylist(),
                       tbl.column("sss").to_pylist(),
                       tbl.column("estno").to_pylist()))
    vals = tbl.column(col_name).to_pylist()
    log.info("  raw rows to project: %d", len(rkeys))

    full = [None] * L2_ROW_COUNT
    unknown = 0
    for k, v in zip(rkeys, vals):
        idx = key_to_idx.get(k)
        if idx is None:
            unknown += 1
            continue
        full[idx] = v
    log.info("  rows unknown to L2 key set: %d (should be 0)", unknown)
    assert unknown == 0, "raw land rows reference keys not in L2"
    del key_to_idx, rkeys, vals; gc.collect()

    return pa.array(full, type=pa.float64())


def main() -> None:
    log.info("Stage 2.2 rebuild started. Output dir: %s", OUT_DIR)

    # 1. Build the L2-aligned new column once
    new_col_name = "fixed_assets_land_net_additions_rs"
    log.info("[A] projecting %s to L2 row order ...", new_col_name)
    new_col_array = _build_l2_aligned_column(RAW_LAND, new_col_name)
    n_nonnull = L2_ROW_COUNT - new_col_array.null_count
    log.info("[A] new column: %d non-null (%d NaN)", n_nonnull, new_col_array.null_count)
    assert n_nonnull == 6_140, f"expected 6,140 non-null, got {n_nonnull}"

    # 2. Updated L11 aggregate (Stage 2.1 + new column)
    l11_out = OUT_DIR / "l11_agg.parquet"
    if l11_out.exists():
        log.info("[B] L11 (Stage 2.2) exists: %s", l11_out)
    else:
        log.info("[B] building Stage 2.2 L11 aggregate ...")
        src = pq.read_table(ACCEPTED_S21 / "l11_agg.parquet")
        # New column must be aligned to THIS aggregate's row order, not L2 order.
        # Build a per-key mapping of new-col values then project onto l11_agg row order.
        new_lookup = {}
        raw = pq.read_table(RAW_LAND)
        for k_t in zip(raw.column("fsu").to_pylist(),
                         raw.column("segno").to_pylist(),
                         raw.column("sss").to_pylist(),
                         raw.column("estno").to_pylist()):
            new_lookup[k_t] = None  # placeholder
        vals_iter = raw.column(new_col_name).to_pylist()
        for k_t, v in zip(zip(raw.column("fsu").to_pylist(),
                                raw.column("segno").to_pylist(),
                                raw.column("sss").to_pylist(),
                                raw.column("estno").to_pylist()),
                            vals_iter):
            new_lookup[k_t] = v
        agg_keys = list(zip(src.column("fsu").to_pylist(),
                              src.column("segno").to_pylist(),
                              src.column("sss").to_pylist(),
                              src.column("estno").to_pylist()))
        proj = [new_lookup.get(k) for k in agg_keys]
        src = src.append_column(new_col_name, pa.array(proj, type=pa.float64()))
        pq.write_table(src, l11_out, compression="zstd")
        log.info("[B] wrote %s (%d rows, %d cols)", l11_out, src.num_rows, src.num_columns)
        del src, raw, new_lookup, vals_iter, agg_keys, proj; gc.collect()

    # 3. Build Stage 2.2 master = Stage 2.1 master + new column
    master_out = OUT_DIR / "master_establishment.parquet"
    if master_out.exists():
        log.info("[C] Master (Stage 2.2) exists: %s", master_out)
        return

    log.info("[C] appending %s to Stage 2.1 master via row-group streaming ...", new_col_name)
    src_path = ACCEPTED_S21 / "master_establishment.parquet"
    src = pq.ParquetFile(src_path)
    # Schema: existing + new column
    new_schema = pa.schema(list(src.schema_arrow) + [pa.field(new_col_name, pa.float64())])

    writer = pq.ParquetWriter(master_out, new_schema, compression="zstd")
    row_cursor = 0
    for rg_idx in range(src.num_row_groups):
        tbl_rg = src.read_row_group(rg_idx)
        rg_rows = tbl_rg.num_rows
        slice_arr = new_col_array.slice(row_cursor, rg_rows)
        tbl_rg = tbl_rg.append_column(new_col_name, slice_arr)
        writer.write_table(tbl_rg)
        row_cursor += rg_rows
        log.info("[C] wrote row group %d/%d (cumulative rows: %d)",
                 rg_idx + 1, src.num_row_groups, row_cursor)
        del tbl_rg; gc.collect()
    writer.close()
    assert row_cursor == L2_ROW_COUNT, f"cursor ended at {row_cursor}"
    log.info("[C] Master (Stage 2.2) written: %s", master_out)


if __name__ == "__main__":
    main()
