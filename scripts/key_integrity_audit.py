"""Cross-table composite-key integrity audit.

Verifies which auxiliary-table composite keys are present in / absent from
the L2 base table. Writes reports/audit/key_integrity.md.

Streams the relevant columns only — no table is loaded whole.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402
from schememmatch.io_utils import iter_csv_chunks, resolve_raw_path  # noqa: E402

KEY = list(config.COMPOSITE_KEY)


def load_keyset(stem: str) -> set[tuple]:
    path = resolve_raw_path(stem)
    seen: set[tuple] = set()
    for chunk in iter_csv_chunks(path, chunksize=500_000, usecols=KEY):
        for tup in map(tuple, chunk[KEY].astype("string").to_numpy()):
            seen.add(tup)
    return seen


def main() -> None:
    config.ensure_directories()
    l2_keys = load_keyset("asuseL2")
    rows = []
    for stem in config.TARGET_TABLES:
        if stem == "asuseL2":
            continue
        ks = load_keyset(stem)
        in_both = ks & l2_keys
        only_aux = ks - l2_keys
        missing_in_aux = l2_keys - ks
        rows.append({
            "table": stem,
            "n_unique_keys": len(ks),
            "keys_matching_L2": len(in_both),
            "keys_only_in_aux": len(only_aux),
            "L2_keys_absent_from_aux": len(missing_in_aux),
            "coverage_of_L2_pct": round(len(in_both) / len(l2_keys) * 100, 3),
        })
    df = pd.DataFrame(rows)
    out_md = config.AUDIT_DIR / "key_integrity.md"
    out_csv = config.AUDIT_DIR / "key_integrity.csv"
    df.to_csv(out_csv, index=False)
    with out_md.open("w", encoding="utf-8") as fh:
        fh.write("# Cross-table composite-key integrity vs. L2\n\n")
        fh.write("Composite key: `(fsu, segno, sss, estno)` as strings.\n\n")
        fh.write(df.to_markdown(index=False))
        fh.write("\n\n")
        fh.write("## Interpretation\n\n")
        orphan = df[df.keys_only_in_aux > 0]
        if len(orphan):
            fh.write("**Orphan keys detected** — rows in auxiliary tables whose "
                     "composite key is NOT present in L2:\n\n")
            for _, r in orphan.iterrows():
                fh.write(f"- `{r.table}` has {r.keys_only_in_aux:,} unique keys "
                         f"with no L2 match ({r.n_unique_keys:,} total)\n")
            fh.write("\nThis indicates that `(fsu, segno, sss, estno)` alone is "
                     "not globally unique across the ASUSE frame, or that the "
                     "auxiliary tables cover establishments beyond those in L2. "
                     "The join strategy must widen the key (candidate: add "
                     "`sch`, `sec`, `nssreg`, `dist`, `strm`, `sstrm`, "
                     "`subrnd`) or filter aux rows to L2-matching keys before "
                     "aggregation.\n")
        else:
            fh.write("All auxiliary-table composite keys are present in L2.\n")
    print("Wrote", out_md)


if __name__ == "__main__":
    main()
