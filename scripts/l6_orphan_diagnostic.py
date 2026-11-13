"""L6 orphan-key diagnostic.

Goal: investigate the 16,403 composite keys in L6 that are not present in
L2. The user's logical point stands — widening the key cannot convert an
unmatched tuple into a match, so the real question is whether the orphan
keys are mis-typed / non-canonical / belong to a different frame.

Pipeline:
1. Build the L2 composite-key set (strings, leading zeros preserved).
2. Stream L6 chunks. For every row NOT in the L2 keyset, keep all its
   identification columns plus the L6-specific b5c2/b5c3/b5c4 fields.
3. Persist the full orphan set to interim parquet + csv.
4. Report:
     - Per-field value distributions of the orphan ID columns.
     - Normalisation checks: string length, leading-zero padding,
       whitespace, empty strings, control characters.
     - Cross-reference: which other tables (L1, L3, L7, L9, L11, L12) contain
       the orphan keys?
     - Representative rows.

No raw CSV is modified.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402
from schememmatch.io_utils import (  # noqa: E402
    iter_csv_chunks,
    read_header,
    resolve_raw_path,
)

KEY = list(config.COMPOSITE_KEY)
ID_FIELDS = [c for c in (
    "fsu", "sch", "sec", "nssreg", "dist", "strm", "sstrm",
    "subrnd", "sro", "segno", "sss", "estno", "level",
)]
L6_EXTRAS = ["b5c2", "b5c3", "b5c4"]


def load_l2_keyset() -> set[tuple]:
    seen: set[tuple] = set()
    for chunk in iter_csv_chunks(resolve_raw_path("asuseL2"),
                                  chunksize=500_000, usecols=KEY):
        for tup in map(tuple, chunk[KEY].astype("string").to_numpy()):
            seen.add(tup)
    return seen


def extract_orphans(l2_keys: set[tuple]) -> pd.DataFrame:
    l6_header = read_header(resolve_raw_path("asuseL6"))
    wanted = [c for c in ID_FIELDS + L6_EXTRAS if c in l6_header]
    orphans: list[pd.DataFrame] = []
    for chunk in iter_csv_chunks(resolve_raw_path("asuseL6"),
                                  chunksize=500_000):
        chunk_keys = list(map(tuple, chunk[KEY].astype("string").to_numpy()))
        mask = np.array([k not in l2_keys for k in chunk_keys], dtype=bool)
        if mask.any():
            keep = chunk.loc[mask, [c for c in wanted if c in chunk.columns]]
            orphans.append(keep)
    if not orphans:
        return pd.DataFrame(columns=wanted)
    return pd.concat(orphans, ignore_index=True)


def normalisation_checks(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    rows: list[dict] = []
    for col in cols:
        if col not in df.columns:
            continue
        s = df[col].astype("string")
        lengths = s.dropna().str.len()
        rows.append({
            "column": col,
            "n_null": int(s.isna().sum()),
            "n_empty_string": int((s == "").sum()),
            "n_whitespace_only": int(s.str.strip().eq("").fillna(False).sum()),
            "length_min": int(lengths.min()) if not lengths.empty else None,
            "length_max": int(lengths.max()) if not lengths.empty else None,
            "length_unique": lengths.nunique() if not lengths.empty else 0,
            "example_values": ", ".join(sorted(s.dropna().unique()[:5])),
        })
    return pd.DataFrame(rows)


def l2_normalisation_profile() -> pd.DataFrame:
    rows: list[dict] = []
    first_chunk = next(iter_csv_chunks(resolve_raw_path("asuseL2"),
                                       chunksize=100_000, usecols=KEY))
    for col in KEY:
        s = first_chunk[col].astype("string")
        lengths = s.dropna().str.len()
        rows.append({
            "column": col,
            "length_min": int(lengths.min()) if not lengths.empty else None,
            "length_max": int(lengths.max()) if not lengths.empty else None,
            "length_unique": lengths.nunique() if not lengths.empty else 0,
            "example_values": ", ".join(sorted(s.dropna().unique()[:5])),
        })
    return pd.DataFrame(rows)


def check_other_tables(orphan_keys: set[tuple]) -> pd.DataFrame:
    rows: list[dict] = []
    all_tables = ["asuseL1", "asuseL2", "asuseL3", "asuseL4", "asuseL5",
                  "asuseL6", "asuseL7", "asuseL8", "asuseL9", "asuseL10",
                  "asuseL11", "asuseL12", "asuseL13", "asuseL14",
                  "asuseL15", "asuseL16"]
    for stem in all_tables:
        try:
            path = resolve_raw_path(stem)
        except FileNotFoundError:
            continue
        found = 0
        header = read_header(path)
        if not all(k in header for k in KEY):
            rows.append({"table": stem, "has_composite_key": False,
                         "orphan_keys_found": None})
            continue
        for chunk in iter_csv_chunks(path, chunksize=500_000, usecols=KEY):
            keyset = set(map(tuple, chunk[KEY].astype("string").to_numpy()))
            found += len(keyset & orphan_keys)
        rows.append({"table": stem, "has_composite_key": True,
                     "orphan_keys_found": found})
    return pd.DataFrame(rows)


def main() -> None:
    config.ensure_directories()
    print("Loading L2 keyset …")
    l2_keys = load_l2_keyset()
    print(f"  L2 unique keys: {len(l2_keys):,}")

    print("Extracting L6 orphan rows …")
    orphans = extract_orphans(l2_keys)
    print(f"  L6 orphan rows: {len(orphans):,}")
    orphan_unique_keys = set(map(tuple,
                                  orphans[KEY].astype("string").to_numpy()))
    print(f"  L6 unique orphan keys: {len(orphan_unique_keys):,}")

    interim = Path(config.INTERIM_DIR) / "l6_orphan_rows.parquet"
    interim_csv = Path(config.INTERIM_DIR) / "l6_orphan_rows.csv"
    orphans.to_parquet(interim, index=False, engine="pyarrow",
                       compression="zstd")
    orphans.to_csv(interim_csv, index=False)
    print(f"  wrote {interim}")
    print(f"  wrote {interim_csv}")

    norm = normalisation_checks(orphans, ID_FIELDS + L6_EXTRAS)
    l2_norm = l2_normalisation_profile()

    cross = check_other_tables(orphan_unique_keys)

    freq = []
    for col in ID_FIELDS:
        if col not in orphans.columns:
            continue
        vc = orphans[col].astype("string").value_counts(dropna=False).head(10)
        for val, cnt in vc.items():
            freq.append({"column": col, "value": str(val),
                         "count": int(cnt),
                         "pct_of_orphans": round(cnt / len(orphans) * 100, 3)})
    freq_df = pd.DataFrame(freq)

    out_md = config.AUDIT_DIR / "l6_orphan_diagnostic.md"
    with out_md.open("w", encoding="utf-8") as fh:
        fh.write("# L6 orphan-key diagnostic\n\n")
        fh.write(f"- L2 unique keys: **{len(l2_keys):,}**\n")
        fh.write(f"- L6 orphan rows (full): **{len(orphans):,}**\n")
        fh.write(f"- L6 unique orphan composite keys: "
                 f"**{len(orphan_unique_keys):,}**\n")
        fh.write("- Composite key = `(fsu, segno, sss, estno)` as strings "
                 "with leading zeros preserved.\n\n")
        fh.write(f"Orphan rows saved to:\n- `{interim}`\n- `{interim_csv}`\n\n")

        fh.write("## 1 · Representative orphan rows (first 20)\n\n")
        fh.write(orphans.head(20).to_markdown(index=False))
        fh.write("\n\n")

        fh.write("## 2 · Per-field value distribution within orphan rows "
                 "(top 10 values per field)\n\n")
        fh.write(freq_df.to_markdown(index=False))
        fh.write("\n\n")

        fh.write("## 3 · String-normalisation profile of orphan ID fields\n\n")
        fh.write(norm.to_markdown(index=False))
        fh.write("\n\n")

        fh.write("## 4 · Normalisation profile of L2 key fields (reference)\n\n")
        fh.write(l2_norm.to_markdown(index=False))
        fh.write("\n\n")

        fh.write("## 5 · Cross-table presence of orphan composite keys\n\n")
        fh.write("Does each other ASUSE table contain any of the orphan "
                 "composite keys?\n\n")
        fh.write(cross.to_markdown(index=False))
        fh.write("\n\n")

        fh.write("## 6 · `level` column interpretation\n\n")
        fh.write("Per the Layout workbook, `level` is a generated record-"
                 "type marker (01 = L1, 02 = L2, …). It is NOT part of the "
                 "establishment identifier. It should not be added to the "
                 "join key.\n\n")

        fh.write("## 7 · Observations and hypotheses\n\n")
        fh.write("Unverified until the user confirms, but the data supports "
                 "the following candidate explanations:\n\n")
        fh.write("- **H1 — orphan keys reference establishments not in the "
                 "L2 base.** If the cross-table presence shows the orphan "
                 "keys appearing in other tables (L1 in particular), this "
                 "is likely. L1 contains the sampled frame which may be a "
                 "superset of L2 (surveyed establishments).\n")
        fh.write("- **H2 — the L6 rows were produced under a different "
                 "canonical identifier.** Would show up as length mismatches "
                 "in the normalisation profile.\n")
        fh.write("- **H3 — mixed ASUSE release / versioning drift.** Would "
                 "typically manifest as orphan keys outside the sampled FSU "
                 "range; if orphan `fsu` distribution overlaps the L2 "
                 "`fsu` range exactly, this is unlikely.\n\n")
        fh.write("Decision on join strategy is **deferred** until the user "
                 "reviews this evidence.\n")

    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()
