"""Quickly sample each auxiliary CSV to verify header, dtypes, and item-code
distributions. Writes one summary file per table into reports/audit/schema_samples/.

This does NOT modify the raw CSVs. It reads a bounded number of rows per file
to keep memory under control on the active system (C: is near-full; D: has ~22 GB).
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from schememmatch import config  # noqa: E402
from schememmatch.io_utils import (  # noqa: E402
    iter_csv_chunks,
    read_csv_safe,
    resolve_raw_path,
)

OUT = config.AUDIT_DIR / 'schema_samples'
OUT.mkdir(parents=True, exist_ok=True)

TABLES_TO_SAMPLE = [
    # (stem, approx_item_col, value_cols_hint, max_rows_scanned)
    ('asuseL3', None, None, 712_651),   # 1:1 with L2; small, read all
    ('asuseL5', 'b4c2', ['b4c3'], None),
    ('asuseL6', 'b5c2', ['b5c4'], None),
    ('asuseL7', 'b6c2', ['b6c3'], None),
    ('asuseL8', 'b7pt1b7pt2c2', ['b7pt1b7pt2c3'], None),
    ('asuseL9', 'b8c2', [f'b8c{i}' for i in range(3, 10)], None),
    ('asuseL10', None, None, None),      # columns unclear from layout; detect
    ('asuseL11', 'b10c2', ['b10c3', 'b10c4', 'b10c5', 'b10c6'], None),
    ('asuseL12', 'b11c2', ['b11c3', 'b11c4'], None),
    ('asuseL15', None, None, None),      # 1:1 with L2 (45% coverage); small
]


def _header(path: Path) -> list[str]:
    return pd.read_csv(path, nrows=0).columns.tolist()


def _item_code_distribution(path: Path, item_col: str,
                            chunksize: int = 500_000,
                            cap_rows: int | None = None) -> Counter:
    counter: Counter = Counter()
    scanned = 0
    for chunk in iter_csv_chunks(path, chunksize=chunksize):
        if item_col not in chunk.columns:
            raise KeyError(f'{item_col} not in {path.name} columns: {list(chunk.columns)[:5]}')
        s = pd.to_numeric(chunk[item_col], errors='coerce').dropna().astype(int)
        counter.update(s.tolist())
        scanned += len(chunk)
        if cap_rows and scanned >= cap_rows:
            break
    return counter


def _sample_rows(path: Path, n: int = 5) -> pd.DataFrame:
    return read_csv_safe(path, nrows=n)


def summarise(stem: str, item_col: str | None,
              value_cols_hint: list[str] | None,
              max_rows: int | None) -> None:
    path = resolve_raw_path(stem)
    header = _header(path)
    sample = _sample_rows(path, 5)
    out_path = OUT / f'{stem}_sample.md'
    lines: list[str] = [f'# {stem} — schema sample\n',
                        f'- Source: `{path}`',
                        f'- Header ({len(header)} cols): `{header}`',
                        '',
                        '## First 5 rows',
                        '',
                        sample.to_markdown(index=False),
                        '']
    if item_col:
        dist = _item_code_distribution(path, item_col, cap_rows=max_rows)
        dist_items = sorted(dist.items(), key=lambda kv: -kv[1])
        lines.append(f'## `{item_col}` distribution (all rows scanned)')
        lines.append('')
        lines.append(f'Distinct values: **{len(dist)}**; total rows: '
                     f'**{sum(dist.values()):,}**')
        lines.append('')
        lines.append('| item | count | pct |')
        lines.append('|---:|---:|---:|')
        total = sum(dist.values())
        for item, cnt in dist_items[:40]:
            pct = 100.0 * cnt / total if total else 0.0
            lines.append(f'| {item} | {cnt:,} | {pct:.3f} |')
        lines.append('')
    out_path.write_text('\n'.join(lines), encoding='utf-8')
    print(f'wrote {out_path}')


def main() -> None:
    for stem, item_col, _, cap in TABLES_TO_SAMPLE:
        try:
            summarise(stem, item_col, None, cap)
        except Exception as e:
            print(f'FAIL {stem}: {type(e).__name__}: {e}')


if __name__ == '__main__':
    main()
