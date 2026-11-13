"""Stage 2.1 targeted-correction rebuild.

- Regenerates L8 and L11 aggregates with the Vol II-corrected logic
  (L8 item 771 -> taxes_on_production_rs; L11 component set {1002..1012};
  depreciation feature removed; separate land features added).
- Reuses the already-accepted L5, L6, L7, L9, L10, L12, L15 aggregates.
- Rebuilds the integrated master into `data/stage2_1/`.
- DOES NOT touch any `data/interim/` or `data/processed/` artefact.
"""
from __future__ import annotations

import gc
import os
import sys
import time
from pathlib import Path

_D_TMP = Path(r"D:/Unsupervised/.tmp")
_D_TMP.mkdir(parents=True, exist_ok=True)
for v in ("TMP", "TEMP", "TMPDIR"):
    os.environ[v] = str(_D_TMP)
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("ARROW_DEFAULT_MEMORY_POOL", "system")

import pandas as pd  # noqa: E402
import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

pa.set_cpu_count(1)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402
from schememmatch.aggregation import (  # noqa: E402
    KEY,
    aggregate_l8,
    aggregate_l11,
)
from schememmatch.logging_utils import get_logger  # noqa: E402

log = get_logger("stage2_1_rebuild")
L2_ROW_COUNT = 712_651

OUT_DIR = Path(r"D:/Unsupervised/data/stage2_1")
OUT_DIR.mkdir(parents=True, exist_ok=True)

ACCEPTED = Path(r"D:/Unsupervised/data/interim")
MASTER_OUT = OUT_DIR / "master_establishment.parquet"


def _save(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, engine="pyarrow", compression="zstd", index=False)


def _merge_and_check(master: pd.DataFrame, agg: pd.DataFrame,
                      step: str) -> pd.DataFrame:
    before = len(master)
    merged = master.merge(agg, on=KEY, how="left")
    log.info("merge %s: %d -> %d rows (unique=%s)",
             step, before, len(merged),
             "ok" if not merged.duplicated(subset=KEY).any() else "FAIL")
    assert len(merged) == L2_ROW_COUNT, f"{step}: {len(merged)} rows"
    assert not merged.duplicated(subset=KEY).any()
    return merged


def _rename_duplicate_key_cols(table: pa.Table) -> pa.Table:
    drop_cols = []
    for c in table.column_names:
        if c in ("sch", "sec", "nssreg", "dist", "strm", "sstrm",
                  "subrnd", "sro", "level", "mlt"):
            drop_cols.append(c)
    return table.drop(drop_cols) if drop_cols else table


def main() -> None:
    log.info("Stage 2.1 rebuild started. Output dir: %s", OUT_DIR)

    # ------------------------------------------------------------------
    # L8 rebuild
    # ------------------------------------------------------------------
    l8_path = OUT_DIR / "l8_agg.parquet"
    if l8_path.exists():
        log.info("[A] L8 (Stage 2.1) exists: %s", l8_path)
    else:
        t0 = time.perf_counter()
        log.info("[A] Running corrected aggregate_l8 ...")
        l8_new = aggregate_l8()
        _save(l8_new, l8_path)
        log.info("[A] L8 (Stage 2.1): %s in %.1fs",
                 l8_new.shape, time.perf_counter() - t0)
        del l8_new; gc.collect()

    # ------------------------------------------------------------------
    # L11 rebuild
    # ------------------------------------------------------------------
    l11_path = OUT_DIR / "l11_agg.parquet"
    if l11_path.exists():
        log.info("[B] L11 (Stage 2.1) exists: %s", l11_path)
    else:
        t0 = time.perf_counter()
        log.info("[B] Running corrected aggregate_l11 ...")
        l11_new = aggregate_l11()
        _save(l11_new, l11_path)
        log.info("[B] L11 (Stage 2.1): %s in %.1fs",
                 l11_new.shape, time.perf_counter() - t0)
        del l11_new; gc.collect()

    # ------------------------------------------------------------------
    # Master rebuild (memory-safe):
    # 1. Pre-align every aggregate to L2 row order and write to stage2_1/aligned/
    #    One small parquet per aggregate, each with the same row-group boundaries.
    # 2. Combine row-group-at-a-time into the final master using ParquetWriter.
    # ------------------------------------------------------------------
    if MASTER_OUT.exists():
        log.info("[C] Master (Stage 2.1) already exists: %s", MASTER_OUT)
        return

    import numpy as np
    ALIGNED = OUT_DIR / "aligned"
    ALIGNED.mkdir(exist_ok=True)
    RG_SIZE = 50_000

    # Build key -> L2 row index once
    log.info("[C] Indexing L2 composite keys ...")
    l2_keys_tbl = pq.read_table(ACCEPTED / "l2_base.parquet", columns=KEY)
    l2_keys_list = list(zip(
        l2_keys_tbl.column("fsu").to_pylist(),
        l2_keys_tbl.column("segno").to_pylist(),
        l2_keys_tbl.column("sss").to_pylist(),
        l2_keys_tbl.column("estno").to_pylist(),
    ))
    del l2_keys_tbl; gc.collect()
    key_to_idx = {k: i for i, k in enumerate(l2_keys_list)}
    del l2_keys_list; gc.collect()
    log.info("[C] indexed %d keys", len(key_to_idx))

    # Track all column names to detect/avoid collisions
    seen_col_names: set[str] = set(KEY)
    seen_col_names |= set(pq.read_schema(ACCEPTED / "l2_base.parquet").names)

    def _align_agg(tag: str, agg_path: Path) -> Path:
        aligned_path = ALIGNED / f"{tag}.parquet"
        if aligned_path.exists():
            log.info("[C] %s already aligned", tag)
            # Still update seen_col_names
            for n in pq.read_schema(aligned_path).names:
                seen_col_names.add(n)
            return aligned_path
        log.info("[C] aligning %s to L2 row order ...", tag)
        tbl = pq.read_table(agg_path)
        tbl = _rename_duplicate_key_cols(tbl)
        agg_keys = list(zip(
            tbl.column("fsu").to_pylist(),
            tbl.column("segno").to_pylist(),
            tbl.column("sss").to_pylist(),
            tbl.column("estno").to_pylist(),
        ))
        positions = np.array([key_to_idx[k] for k in agg_keys], dtype=np.int64)
        del agg_keys; gc.collect()

        # Project each non-key column into a L2-sized list
        new_cols = {}
        for col_name in tbl.column_names:
            if col_name in KEY:
                continue
            out_name = col_name
            if out_name in seen_col_names:
                out_name = f"{tag}_{col_name}"
            seen_col_names.add(out_name)
            arr = tbl.column(col_name).to_pylist()
            full = [None] * L2_ROW_COUNT
            for p, v in zip(positions, arr):
                full[p] = v
            new_cols[out_name] = pa.array(full, type=tbl.column(col_name).type)
            del full, arr; gc.collect()
        del tbl, positions; gc.collect()

        aligned = pa.table(new_cols)
        pq.write_table(aligned, aligned_path, compression="zstd",
                        row_group_size=RG_SIZE)
        log.info("[C] wrote %s (%d rows, %d cols)",
                 aligned_path, aligned.num_rows, aligned.num_columns)
        del aligned, new_cols; gc.collect()
        return aligned_path

    aligned_paths: list[Path] = []
    for tag, src in [
        ("L2_derived", ACCEPTED / "l2_derived.parquet"),
        ("L3",         ACCEPTED / "l3_base.parquet"),
        ("L5",         ACCEPTED / "l5_agg.parquet"),
        ("L6",         ACCEPTED / "l6_agg.parquet"),
        ("L7",         ACCEPTED / "l7_agg.parquet"),
        ("L8",         OUT_DIR  / "l8_agg.parquet"),
        ("L9",         ACCEPTED / "l9_agg.parquet"),
        ("L10",        ACCEPTED / "l10_agg.parquet"),
        ("L11",        OUT_DIR  / "l11_agg.parquet"),
        ("L12",        ACCEPTED / "l12_agg.parquet"),
        ("L15",        ACCEPTED / "l15_agg.parquet"),
    ]:
        aligned_paths.append(_align_agg(tag, src))

    # Also need L2 base row-grouped identically
    log.info("[C] row-grouping L2 base ...")
    l2_rg_path = ALIGNED / "L2_base.parquet"
    if not l2_rg_path.exists():
        l2 = pq.read_table(ACCEPTED / "l2_base.parquet")
        pq.write_table(l2, l2_rg_path, compression="zstd",
                        row_group_size=RG_SIZE)
        del l2; gc.collect()

    # Combine row-group-at-a-time
    log.info("[C] combining into final master via row-group streaming ...")
    pf_l2 = pq.ParquetFile(l2_rg_path)
    pfs = [pq.ParquetFile(p) for p in aligned_paths]
    # Collect the combined schema
    combined_fields = list(pf_l2.schema_arrow)
    for pf in pfs:
        for f in pf.schema_arrow:
            combined_fields.append(f)
    combined_schema = pa.schema(combined_fields)

    writer = pq.ParquetWriter(MASTER_OUT, combined_schema, compression="zstd")
    n_rg = pf_l2.num_row_groups
    for rg_idx in range(n_rg):
        parts = [pf_l2.read_row_group(rg_idx)]
        for pf in pfs:
            parts.append(pf.read_row_group(rg_idx))
        # Combine columns from all parts into one Table
        combined_cols = []
        combined_names = []
        for part in parts:
            for n in part.column_names:
                combined_cols.append(part.column(n))
                combined_names.append(n)
        batch = pa.Table.from_arrays(combined_cols, names=combined_names)
        writer.write_table(batch)
        del parts, combined_cols, batch; gc.collect()
        log.info("[C] wrote row group %d/%d", rg_idx + 1, n_rg)
    writer.close()
    log.info("[C] Master (Stage 2.1) written: %s", MASTER_OUT)


if __name__ == "__main__":
    main()
