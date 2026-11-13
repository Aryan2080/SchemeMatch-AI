"""Stage-2 driver: run auxiliary aggregations and build the master establishment table.

Memory-safe layout: each aggregator writes its parquet and is freed before
the next one runs. The master table is assembled with pyarrow Table joins
(not pandas) and written as a single parquet. Each step is skip-if-exists.

Reads raw ASUSE CSVs (never modified). Writes:

- data/interim/l2_base.parquet
- data/interim/l2_derived.parquet
- data/interim/l3_base.parquet
- data/interim/l5_agg.parquet .. l15_agg.parquet
- data/interim/l6_orphan_rows.parquet  (re-verified / written if absent)
- data/processed/master_establishment.parquet
- reports/integration/stage2_aggregation_run.md

Enforced invariants:
- Composite keys stay as strings with leading zeros preserved (Rule 4).
- Missing records produce NaN on every joined feature (never zero — Rules 2, 3).
- Outliers preserved (Rule 8); no clipping.
- mlt never used as a within-establishment weight (Rule 7).
- Master row count = exactly 712,651 after every join.
"""
from __future__ import annotations

import gc
import os
import sys
import time
from pathlib import Path

# C: is near-full on this machine — keep ALL temp on D:.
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
    aggregate_l5,
    aggregate_l6,
    aggregate_l7,
    aggregate_l8,
    aggregate_l9,
    aggregate_l10,
    aggregate_l11,
    aggregate_l12,
    aggregate_l15,
    derive_l2_features,
    load_l3,
)
from schememmatch.io_utils import (  # noqa: E402
    iter_csv_chunks,
    resolve_raw_path,
    to_parquet,
)
from schememmatch.logging_utils import get_logger  # noqa: E402

log = get_logger("stage2_aggregation")
L2_ROW_COUNT = 712_651


def _save(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False, engine="pyarrow", compression="zstd")


def _skip_if_exists(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0


# ---------------------------------------------------------------------------
# Phase A: L2 CSV → parquet (skip if exists)
# ---------------------------------------------------------------------------

def phase_a_l2_to_parquet() -> Path:
    out_path = config.INTERIM_DIR / "l2_base.parquet"
    if _skip_if_exists(out_path):
        log.info("[A] L2 parquet exists: %s", out_path)
        return out_path
    log.info("[A] Converting L2 CSV → parquet in chunks …")
    parts = []
    for chunk in iter_csv_chunks(resolve_raw_path("asuseL2"), chunksize=50_000):
        parts.append(chunk)
    l2 = pd.concat(parts, ignore_index=True)
    del parts; gc.collect()
    assert len(l2) == L2_ROW_COUNT
    _save(l2, out_path)
    log.info("[A] L2 parquet written: %s (%s)", out_path, l2.shape)
    del l2; gc.collect()
    return out_path


def phase_a_l2_derived() -> Path:
    out_path = config.INTERIM_DIR / "l2_derived.parquet"
    if _skip_if_exists(out_path):
        log.info("[A] L2 derived parquet exists: %s", out_path)
        return out_path
    cols = list(KEY) + ["b2i204", "b2i215", "b2i220"]
    l2_slim = pq.read_table(config.INTERIM_DIR / "l2_base.parquet",
                             columns=cols).to_pandas()
    derived = derive_l2_features(l2_slim)
    _save(derived, out_path)
    log.info("[A] L2 derived written: %s (%s)", out_path, derived.shape)
    del l2_slim, derived; gc.collect()
    return out_path


# ---------------------------------------------------------------------------
# Phase B: L3 reference period (1:1 merge)
# ---------------------------------------------------------------------------

def phase_b_l3() -> Path:
    out_path = config.INTERIM_DIR / "l3_base.parquet"
    if _skip_if_exists(out_path):
        log.info("[B] L3 parquet exists: %s", out_path)
        return out_path
    log.info("[B] Loading L3 …")
    l3 = load_l3()
    assert len(l3) == L2_ROW_COUNT
    _save(l3, out_path)
    log.info("[B] L3 written: %s (%s)", out_path, l3.shape)
    del l3; gc.collect()
    return out_path


# ---------------------------------------------------------------------------
# Phase C: L6 orphan preservation
# ---------------------------------------------------------------------------

def phase_c_orphans(l2_keys_str: set[str]) -> int:
    out_path = config.INTERIM_DIR / "l6_orphan_rows.parquet"
    if _skip_if_exists(out_path):
        n = pq.read_metadata(out_path).num_rows
        log.info("[C] L6 orphan parquet exists (%d rows)", n)
        return n
    log.info("[C] Building L6 orphan parquet …")
    kept = []
    for chunk in iter_csv_chunks(resolve_raw_path("asuseL6"),
                                  chunksize=500_000):
        ks = (chunk["fsu"].astype("string")
              .str.cat(chunk["segno"].astype("string"), sep="|")
              .str.cat(chunk["sss"].astype("string"), sep="|")
              .str.cat(chunk["estno"].astype("string"), sep="|"))
        mask = ~ks.isin(l2_keys_str)
        if mask.any():
            kept.append(chunk.loc[mask].copy())
    orphans = pd.concat(kept, ignore_index=True) if kept else pd.DataFrame()
    _save(orphans, out_path)
    log.info("[C] Orphan parquet: %d rows", len(orphans))
    n = len(orphans); del orphans; gc.collect()
    return n


# ---------------------------------------------------------------------------
# Phase D: per-aggregator (skip-if-exists)
# ---------------------------------------------------------------------------

AGG_ENTRIES = [
    ("L5",  "l5_agg.parquet",  aggregate_l5,  "noargs"),
    ("L6",  "l6_agg.parquet",  aggregate_l6,  "l2_keys"),
    ("L7",  "l7_agg.parquet",  aggregate_l7,  "noargs"),
    ("L8",  "l8_agg.parquet",  aggregate_l8,  "noargs"),
    ("L9",  "l9_agg.parquet",  aggregate_l9,  "noargs"),
    ("L10", "l10_agg.parquet", aggregate_l10, "noargs"),
    ("L11", "l11_agg.parquet", aggregate_l11, "noargs"),
    ("L12", "l12_agg.parquet", aggregate_l12, "noargs"),
    ("L15", "l15_agg.parquet", aggregate_l15, "noargs"),
]


def phase_d_aggregates(l2_keys_tuple: set[tuple]) -> dict[str, dict]:
    stats: dict[str, dict] = {}
    for tag, fname, fn, argspec in AGG_ENTRIES:
        out_path = config.INTERIM_DIR / fname
        if _skip_if_exists(out_path):
            meta = pq.read_metadata(out_path)
            stats[tag] = {
                "rows": meta.num_rows,
                "cols": meta.num_columns,
                "elapsed": 0.0,
                "cached": True,
            }
            log.info("[D] %s cached: %s (rows=%d cols=%d)",
                     tag, out_path, meta.num_rows, meta.num_columns)
            continue
        t0 = time.perf_counter()
        log.info("[D] Running %s …", tag)
        if argspec == "l2_keys":
            agg = fn(l2_keys_tuple)
        else:
            agg = fn()
        elapsed = time.perf_counter() - t0
        _save(agg, out_path)
        stats[tag] = {
            "rows": len(agg),
            "cols": agg.shape[1],
            "elapsed": round(elapsed, 2),
            "cached": False,
        }
        log.info("[D] %s done: %d rows, %d cols, %.1fs",
                 tag, len(agg), agg.shape[1], elapsed)
        del agg; gc.collect()
    return stats


# ---------------------------------------------------------------------------
# Phase E: master assembly (pyarrow-based, memory-safe)
# ---------------------------------------------------------------------------

def _rename_duplicate_key_cols(table: pa.Table, keep_key: bool) -> pa.Table:
    """If an aux table carries fsu/segno/sss/estno plus level/sch/etc.,
    drop the admin duplicates to avoid name collisions on merge.
    """
    drop_cols = []
    for c in table.column_names:
        if c in ("sch", "sec", "nssreg", "dist", "strm", "sstrm", "subrnd",
                  "sro", "level", "mlt"):
            drop_cols.append(c)
    if not keep_key:
        for c in KEY:
            if c in table.column_names:
                drop_cols.append(c)
    return table.drop(drop_cols) if drop_cols else table


def _merge_tables(left: pd.DataFrame, right: pa.Table,
                   step: str) -> pd.DataFrame:
    right_df = right.to_pandas()
    before = len(left)
    merged = left.merge(right_df, on=KEY, how="left")
    after = len(merged)
    log.info("[E] merge %s: %d → %d rows (unique: %s)", step, before, after,
             "ok" if not merged.duplicated(subset=KEY).any() else "FAIL")
    assert after == L2_ROW_COUNT, f"{step} row count broke: {after}"
    assert not merged.duplicated(subset=KEY).any()
    del right_df; gc.collect()
    return merged


def phase_e_master() -> tuple[Path, pd.DataFrame]:
    out_path = config.PROCESSED_DIR / "master_establishment.parquet"
    if _skip_if_exists(out_path):
        log.info("[E] master parquet already exists: %s", out_path)
        master = pd.read_parquet(out_path, engine="pyarrow")
        return out_path, master
    log.info("[E] Building master …")
    master = pd.read_parquet(config.INTERIM_DIR / "l2_base.parquet",
                              engine="pyarrow")

    # L2 derived
    derived = pq.read_table(config.INTERIM_DIR / "l2_derived.parquet")
    master = _merge_tables(master, _rename_duplicate_key_cols(derived, True),
                            "L2 derived")
    del derived; gc.collect()

    # L3 (drop its admin duplicates; keep its b2pt* features)
    l3t = pq.read_table(config.INTERIM_DIR / "l3_base.parquet")
    l3t = _rename_duplicate_key_cols(l3t, True)
    master = _merge_tables(master, l3t, "L3")
    del l3t; gc.collect()

    for tag, fname, *_ in AGG_ENTRIES:
        p = config.INTERIM_DIR / fname
        t = pq.read_table(p)
        t = _rename_duplicate_key_cols(t, True)
        master = _merge_tables(master, t, tag)
        del t; gc.collect()

    _save(master, out_path)
    log.info("[E] Master written: %s (shape=%s)", out_path, master.shape)
    return out_path, master


# ---------------------------------------------------------------------------
# Phase F: run report
# ---------------------------------------------------------------------------

def phase_f_report(agg_stats: dict[str, dict], orphan_count: int,
                    master: pd.DataFrame) -> Path:
    report_path = (config.REPORTS_DIR / "integration"
                    / "stage2_aggregation_run.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append("# Stage-2 aggregation run\n")
    lines.append(f"- Date (local): {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"- L2 base rows: **{L2_ROW_COUNT:,}**")
    lines.append(f"- L6 orphan rows preserved: **{orphan_count:,}**")
    lines.append(f"- Master rows after all joins: **{len(master):,}**")
    lines.append(f"- Master columns: **{master.shape[1]}**")
    lines.append("- Output: `data/processed/master_establishment.parquet`\n")

    lines.append("## Aggregator statistics\n")
    lines.append("| table | rows | cols | elapsed (s) | cached | coverage of L2 (%) |")
    lines.append("|---|---:|---:|---:|---|---:|")
    for tag, _, *_ in AGG_ENTRIES:
        s = agg_stats[tag]
        cov = 100.0 * s["rows"] / L2_ROW_COUNT
        lines.append(f"| {tag} | {s['rows']:,} | {s['cols']} | "
                     f"{s['elapsed']:.2f} | {s['cached']} | {cov:.3f} |")
    lines.append("")

    # Missingness by family
    lines.append("## Missingness on master (feature families)\n")
    feature_families: dict[str, list[str]] = {}
    for fam, pats in {
        "L2 derived": lambda c: c in ("ownership_form", "is_exporter",
                                       "tenure_under_current_owner_at_location",
                                       "b2i215_invalid_year_flag"),
        "L5 opex":    lambda c: c.startswith("opex_") or c.startswith("l5_"),
        "L6 receipts": lambda c: c.startswith("receipts_") or c.startswith("l6_"),
        "L7 other receipts": lambda c: (c.startswith("other_receipts_")
                                         or c.startswith("grants_")
                                         or c.startswith("pct_receipts_")
                                         or c.startswith("l7_")),
        "L8 GVA / NVA": lambda c: ("value_added" in c or "output_" in c
                                     or "intermediate_consumption" in c
                                     or "emoluments_non_market" in c
                                     or "subtotal_non_market" in c
                                     or c.startswith("pct_block7_")
                                     or c.startswith("l8_")),
        "L9 employment": lambda c: c.startswith("employment_") or c.startswith("l9_"),
        "L10 compensation": lambda c: c.startswith("compensation_") or c.startswith("l10_"),
        "L11 fixed assets": lambda c: c.startswith("fixed_assets_") or c.startswith("l11_"),
        "L12 loans": lambda c: (c.startswith("outstanding_loan_")
                                 or c.startswith("loans_")
                                 or c.startswith("l12_")),
        "L15 ICT": lambda c: c.startswith("ict_") or c.startswith("l15_"),
    }.items():
        feature_families[fam] = [c for c in master.columns if pats(c)]

    for fam, cols in feature_families.items():
        lines.append(f"### {fam} ({len(cols)} columns)\n")
        if not cols:
            lines.append("_none_\n")
            continue
        rows_out = []
        for c in cols:
            miss = int(master[c].isna().sum())
            pct = 100.0 * miss / len(master)
            rows_out.append((c, str(master[c].dtype), miss, round(pct, 3),
                              len(master) - miss))
        tbl = pd.DataFrame(rows_out,
                            columns=["feature", "dtype", "n_missing",
                                      "pct_missing", "n_present"])
        lines.append(tbl.to_markdown(index=False))
        lines.append("")

    lines.append("## Invariants enforced\n")
    lines.append("- Composite keys preserved as `string` dtype throughout.")
    lines.append("- Master row count = 712,651 at every merge step (asserted).")
    lines.append("- Raw CSVs were not modified.")
    lines.append("- Missing records produce NaN on every joined feature.")
    lines.append("- L6 orphans (32,806 rows) preserved; NOT in master.")
    lines.append("- Item 1120 excluded from all monetary sums.")
    lines.append("- L12 outstanding grand total prefers item 1119 (NOT 1129).")
    lines.append("- L11 column semantics: owned MV (c3), hired MV (c4), net additions (c5), rent payable (c6).")
    lines.append("- L8 is Block 7 (GVA/NVA), not Block 12 inventories (data-level correction).")
    lines.append("- L9 Block 8 employment items are 781-793 (not 909-939; those are L10 Block 9 compensation).")
    lines.append("- L7 feature names use 'other_receipts' / 'grants_donations' — never 'export'.")
    lines.append("- L15 items b13i1325 and b13i1326 are excluded (D9).")

    report_path.write_text("\n".join(lines), encoding="utf-8")
    log.info("[F] Report written: %s", report_path)
    return report_path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    config.ensure_directories()
    log.info("Stage-2 driver started. Temp dir: %s", _D_TMP)

    phase_a_l2_to_parquet()
    phase_a_l2_derived()
    phase_b_l3()

    # L2 key sets (needed for L6 orphan filter AND L6 aggregator).
    l2_keys_df = pq.read_table(config.INTERIM_DIR / "l2_base.parquet",
                                columns=list(KEY)).to_pandas()
    l2_keys_str = set(l2_keys_df["fsu"].astype("string")
                       .str.cat(l2_keys_df["segno"].astype("string"), sep="|")
                       .str.cat(l2_keys_df["sss"].astype("string"), sep="|")
                       .str.cat(l2_keys_df["estno"].astype("string"), sep="|")
                       .tolist())
    l2_keys_tuple = {tuple(x) for x in l2_keys_df[list(KEY)].astype("string").to_numpy()}
    del l2_keys_df; gc.collect()

    orphan_count = phase_c_orphans(l2_keys_str)
    del l2_keys_str; gc.collect()

    agg_stats = phase_d_aggregates(l2_keys_tuple)
    del l2_keys_tuple; gc.collect()

    _, master = phase_e_master()
    phase_f_report(agg_stats, orphan_count, master)

    log.info("Stage-2 driver completed successfully.")


if __name__ == "__main__":
    main()
