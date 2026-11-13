"""I/O helpers: dtype-controlled CSV reads, chunked streams, parquet writes.

Design goals:
- Preserve leading zeros in identifier columns (Rule 4): all composite-key
  columns are read as `string`.
- Never coerce missing values silently (Rules 2, 3).
- Support very large CSVs (L5/L6/L11 are hundreds of MB) via chunking.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pandas as pd

from .config import COMPOSITE_KEY, DEFAULT_CHUNK_SIZE, RAW_DIR


# ---------------------------------------------------------------------------
# Header probing
# ---------------------------------------------------------------------------

def read_header(csv_path: Path) -> list[str]:
    """Return just the column names of a CSV."""
    return pd.read_csv(csv_path, nrows=0).columns.tolist()


def default_dtype_map(columns: list[str]) -> dict[str, str]:
    """Build a dtype map that forces identifier columns to string.

    Non-identifier columns are left for pandas to infer (safer than guessing
    numeric types when the Feature Dictionary is still provisional).
    """
    dtypes: dict[str, str] = {}
    for col in columns:
        if col in COMPOSITE_KEY:
            dtypes[col] = "string"
    # Administrative codes that commonly carry leading zeros.
    for admin_col in ("sch", "sec", "nssreg", "dist", "strm", "sstrm",
                       "subrnd", "sro", "level"):
        if admin_col in columns:
            dtypes[admin_col] = "string"
    return dtypes


# ---------------------------------------------------------------------------
# Readers
# ---------------------------------------------------------------------------

def read_csv_safe(csv_path: Path, nrows: int | None = None,
                   usecols: list[str] | None = None) -> pd.DataFrame:
    """Read an ASUSE CSV with safe defaults (string IDs, no silent coercions).

    Prefers pyarrow's CSV engine when the whole file is being loaded — it is
    streaming and uses far less transient memory than pandas' C parser. Falls
    back to the C parser for `nrows` / `usecols` subsets that pyarrow handles
    less cleanly.
    """
    cols = read_header(csv_path)
    dtypes = default_dtype_map(cols)
    if nrows is None and usecols is None:
        try:
            import pyarrow as pa  # noqa: F401
            import pyarrow.csv as pcsv
            convert_options = pcsv.ConvertOptions(
                column_types={k: pa.string() for k in dtypes},
                null_values=[""],
                strings_can_be_null=True,
            )
            read_options = pcsv.ReadOptions(block_size=32 * 1024 * 1024)
            tbl = pcsv.read_csv(csv_path, read_options=read_options,
                                 convert_options=convert_options)
            return tbl.to_pandas(types_mapper=pd.ArrowDtype if False else None)
        except Exception:
            pass
    return pd.read_csv(
        csv_path,
        dtype=dtypes,
        usecols=usecols,
        nrows=nrows,
        na_values=[""],
        keep_default_na=True,
        low_memory=False,
    )


def iter_csv_chunks(csv_path: Path,
                    chunksize: int = DEFAULT_CHUNK_SIZE,
                    usecols: list[str] | None = None) -> Iterator[pd.DataFrame]:
    """Yield the CSV in chunks. Preserves identifier string dtypes."""
    cols = read_header(csv_path)
    dtypes = default_dtype_map(cols)
    for chunk in pd.read_csv(
        csv_path,
        dtype=dtypes,
        usecols=usecols,
        chunksize=chunksize,
        na_values=[""],
        keep_default_na=True,
        low_memory=False,
    ):
        yield chunk


def resolve_raw_path(table_stem: str) -> Path:
    """Return the absolute CSV path for a table stem like 'asuseL2'."""
    path = Path(RAW_DIR) / f"{table_stem}.csv"
    if not path.exists():
        raise FileNotFoundError(f"Raw CSV not found: {path}")
    return path


# ---------------------------------------------------------------------------
# Writers
# ---------------------------------------------------------------------------

def to_parquet(df: pd.DataFrame, path: Path) -> Path:
    """Write a DataFrame to Parquet, creating parent directories as needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False, engine="pyarrow", compression="zstd")
    return path
