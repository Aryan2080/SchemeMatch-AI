"""Audit primitives used by notebooks/01_data_audit.ipynb.

Each function returns a plain pandas DataFrame so the notebook can both
display results inline and save them to ``reports/audit/``.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd

from .config import COMPOSITE_KEY, TARGET_TABLES, WEIGHT_COL
from .io_utils import iter_csv_chunks, read_header, resolve_raw_path


def file_summary_table(table_stems: Iterable[str] = tuple(TARGET_TABLES.keys())
                       ) -> pd.DataFrame:
    """Row count, column count, file size for each target table."""
    rows: list[dict] = []
    for stem in table_stems:
        path = resolve_raw_path(stem)
        n_rows = 0
        for chunk in iter_csv_chunks(path, chunksize=500_000):
            n_rows += len(chunk)
        cols = read_header(path)
        rows.append({
            "table": stem,
            "role": TARGET_TABLES.get(stem, ""),
            "file_size_mb": round(path.stat().st_size / 1e6, 2),
            "n_rows": n_rows,
            "n_cols": len(cols),
            "has_composite_key": all(k in cols for k in COMPOSITE_KEY),
            "has_weight": WEIGHT_COL in cols,
        })
    return pd.DataFrame(rows)


def composite_key_cardinality(df: pd.DataFrame) -> dict:
    """Report how many distinct establishment keys appear in a frame."""
    missing = [k for k in COMPOSITE_KEY if k not in df.columns]
    if missing:
        return {"error": f"Missing key columns: {missing}"}
    keyed = df[list(COMPOSITE_KEY)].astype("string")
    n_total = len(keyed)
    n_unique = len(keyed.drop_duplicates())
    return {
        "n_rows": int(n_total),
        "n_unique_keys": int(n_unique),
        "rows_per_key_avg": round(n_total / n_unique, 3) if n_unique else None,
        "one_to_one_with_establishment": n_total == n_unique,
    }


def composite_key_cardinality_streamed(table_stem: str) -> dict:
    """Same as :func:`composite_key_cardinality` but for a CSV, chunked.

    Avoids loading the whole file into memory.
    """
    path = resolve_raw_path(table_stem)
    seen: set[tuple] = set()
    n_total = 0
    for chunk in iter_csv_chunks(path, chunksize=500_000,
                                 usecols=list(COMPOSITE_KEY)):
        n_total += len(chunk)
        for tup in map(tuple, chunk[list(COMPOSITE_KEY)].astype("string").to_numpy()):
            seen.add(tup)
    n_unique = len(seen)
    return {
        "table": table_stem,
        "n_rows": n_total,
        "n_unique_keys": n_unique,
        "rows_per_key_avg": round(n_total / n_unique, 3) if n_unique else None,
        "one_to_one_with_establishment": n_total == n_unique,
    }


def save_report(df: pd.DataFrame, out_path: Path, title: str | None = None) -> Path:
    """Save a DataFrame as Markdown + CSV (two files, same stem)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path = out_path.with_suffix(".csv")
    md_path = out_path.with_suffix(".md")
    df.to_csv(csv_path, index=False)
    with md_path.open("w", encoding="utf-8") as fh:
        if title:
            fh.write(f"# {title}\n\n")
        fh.write(df.to_markdown(index=False))
        fh.write("\n")
    return md_path
