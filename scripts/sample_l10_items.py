"""Full-file item-code distribution for L10 (compensation).
Columns reported by audit are `b9c2` (item) and `b8c3` (value).
"""
from __future__ import annotations
import sys
from collections import Counter
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from schememmatch import config  # noqa: E402
from schememmatch.io_utils import iter_csv_chunks, resolve_raw_path  # noqa: E402

path = resolve_raw_path('asuseL10')
counter: Counter = Counter()
for chunk in iter_csv_chunks(path, chunksize=200_000):
    s = pd.to_numeric(chunk['b9c2'], errors='coerce').dropna().astype(int)
    counter.update(s.tolist())

out = config.AUDIT_DIR / 'schema_samples' / 'asuseL10_items.md'
total = sum(counter.values())
lines = [f'# asuseL10 `b9c2` distribution\n',
         f'- total rows: {total:,}',
         f'- distinct items: {len(counter)}',
         '',
         '| item | count | pct |',
         '|---:|---:|---:|']
for item, cnt in sorted(counter.items()):
    lines.append(f'| {item} | {cnt:,} | {100*cnt/total:.3f} |')
out.write_text('\n'.join(lines), encoding='utf-8')
print(f'wrote {out}')
