"""L11 (fixed assets) and L12 (outstanding loans) — skip-logic & coverage.

Writes: reports/audit/l11_l12_skip_logic.md

Goals (per user guidance of 2026-11-07):
- Do NOT treat absence as zero fixed assets or zero loans.
- Do NOT create `has_fixed_assets` / `has_loan` features yet.
- DO define record-presence indicators (`l11_record_present`,
  `l12_record_present`) for coverage diagnostics only.
- Investigate which L2 variables (if any) gate L11/L12 participation.

Approach:
1. Build the L11 and L12 presence flags on the L2 establishment set.
2. For each candidate gating variable in L2, cross-tab against presence
   and compute coverage.
3. List the top L11/L12 item codes (`b10c*`, `b11c*`) to help Vol II lookup.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402
from schememmatch.io_utils import (  # noqa: E402
    iter_csv_chunks,
    read_csv_safe,
    read_header,
    resolve_raw_path,
)

KEY = list(config.COMPOSITE_KEY)


def keyset(stem: str) -> set[tuple]:
    seen: set[tuple] = set()
    for chunk in iter_csv_chunks(resolve_raw_path(stem),
                                  chunksize=500_000, usecols=KEY):
        for tup in map(tuple, chunk[KEY].astype("string").to_numpy()):
            seen.add(tup)
    return seen


def top_item_codes(stem: str, item_col: str) -> pd.DataFrame:
    counts: dict = {}
    total = 0
    for chunk in iter_csv_chunks(resolve_raw_path(stem),
                                  chunksize=500_000, usecols=[item_col]):
        total += len(chunk)
        for v, c in chunk[item_col].value_counts(dropna=False).items():
            counts[v] = counts.get(v, 0) + int(c)
    df = pd.DataFrame({"item": list(counts.keys()),
                       "count": list(counts.values())})
    df["pct"] = (df["count"] / total * 100).round(3)
    return df.sort_values("count", ascending=False).reset_index(drop=True)


def main() -> None:
    config.ensure_directories()

    # L2 subset — key + candidate gating variables.
    gates = ["b2i204", "b2i209", "b2i211", "b2i213", "b2i214",
             "b2i219", "b2i227"]
    l2 = read_csv_safe(resolve_raw_path("asuseL2"), usecols=KEY + gates)
    l2k = set(map(tuple, l2[KEY].astype("string").to_numpy()))

    print("Keying L11 …")
    l11k = keyset("asuseL11")
    print("Keying L12 …")
    l12k = keyset("asuseL12")

    l2["l11_record_present"] = [
        tuple(k) in l11k
        for k in l2[KEY].astype("string").to_numpy()
    ]
    l2["l12_record_present"] = [
        tuple(k) in l12k
        for k in l2[KEY].astype("string").to_numpy()
    ]

    # L11 / L12 item columns from header
    l11_cols = read_header(resolve_raw_path("asuseL11"))
    l12_cols = read_header(resolve_raw_path("asuseL12"))
    l11_item_col = next((c for c in l11_cols if c.startswith("b10")
                          or c.startswith("b11")
                          or c.endswith("c2")), None)
    l12_item_col = next((c for c in l12_cols if c.startswith("b11")
                          or c.startswith("b12")
                          or c.endswith("c2")), None)

    out_md = config.AUDIT_DIR / "l11_l12_skip_logic.md"
    with out_md.open("w", encoding="utf-8") as fh:
        fh.write("# L11 (fixed assets) and L12 (outstanding loans) — "
                 "skip-logic & coverage\n\n")
        fh.write("## Headline coverage\n\n")
        n_l2 = len(l2)
        fh.write(pd.DataFrame({
            "metric": ["L2 establishments",
                        "With ≥1 L11 record",
                        "With ≥1 L12 record"],
            "count": [n_l2, int(l2["l11_record_present"].sum()),
                       int(l2["l12_record_present"].sum())],
        }).assign(pct_of_l2=lambda d:
                     (d["count"] / n_l2 * 100).round(3))
          .to_markdown(index=False))
        fh.write("\n\n")

        fh.write("## L11 column inventory\n\n")
        fh.write(f"`{l11_cols}`\n\n")
        fh.write("## L12 column inventory\n\n")
        fh.write(f"`{l12_cols}`\n\n")

        fh.write("## L11 top item codes (full file)\n\n")
        if l11_item_col:
            freq11 = top_item_codes("asuseL11", l11_item_col)
            fh.write(f"Column scanned: `{l11_item_col}` ({len(freq11)} "
                     "distinct values)\n\n")
            fh.write(freq11.head(30).to_markdown(index=False))
            fh.write("\n\n")
            freq11.to_csv(
                config.EXTERNAL_DIR / "l11_item_frequencies.csv",
                index=False)
        else:
            fh.write("Could not detect an item column heuristically; "
                     "manual column mapping needed.\n\n")

        fh.write("## L12 top item codes (full file)\n\n")
        if l12_item_col:
            freq12 = top_item_codes("asuseL12", l12_item_col)
            fh.write(f"Column scanned: `{l12_item_col}` ({len(freq12)} "
                     "distinct values)\n\n")
            fh.write(freq12.head(30).to_markdown(index=False))
            fh.write("\n\n")
            freq12.to_csv(
                config.EXTERNAL_DIR / "l12_item_frequencies.csv",
                index=False)
        else:
            fh.write("Could not detect an item column heuristically; "
                     "manual column mapping needed.\n\n")

        fh.write("## Candidate L2 gating variables × L11/L12 presence\n\n")
        for gate in gates:
            fh.write(f"### `{gate}`\n\n")
            ct = pd.crosstab(l2[gate].astype(str),
                              [l2["l11_record_present"],
                                l2["l12_record_present"]],
                              dropna=False, margins=True,
                              margins_name="TOTAL")
            fh.write(ct.to_markdown())
            fh.write("\n\n")

        fh.write("## Decisions\n\n")
        fh.write("- Define **`l11_record_present`** and "
                 "**`l12_record_present`** as boolean audit-only "
                 "indicators. NOT clustering features.\n")
        fh.write("- Do **not** create `has_fixed_assets` or `has_loan` "
                 "until Vol II confirms the meaning of absence (true "
                 "zero vs. not asked vs. refused).\n")
        fh.write("- Do **not** impute 0 for missing asset or loan values "
                 "(Rules 2, 3).\n")
        fh.write("- The L11 / L12 item codes above are provided to "
                 "support Vol II lookup. No semantic claim is made "
                 "here.\n")

    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()
