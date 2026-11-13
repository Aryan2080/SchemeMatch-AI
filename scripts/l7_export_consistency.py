"""L7 export-receipts vs. L2 b2i220 (exporter flag) consistency audit.

Writes: reports/audit/l7_export_consistency.md

Compares three populations:
A. L2 establishments with b2i220 = 1 (yes — exporter).
B. L2 establishments with an L7 record (any row with matching composite key).
C. Establishments appearing in L2 and L7 and b2i220 = 1.

Reports mismatches:
- Marked-as-exporter without an L7 record.
- Have an L7 record but NOT marked as exporter (b2i220 != 1).
- Explores possible explanations using b2i221 (export direct/indirect) and
  the L7 top item distribution.

No feature is created from the mismatch — this is purely diagnostic.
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


def main() -> None:
    config.ensure_directories()

    # Load L2 subset — just key + b2i220 + b2i221.
    l2 = read_csv_safe(resolve_raw_path("asuseL2"),
                       usecols=KEY + ["b2i220", "b2i221"])
    l2_keys = set(map(tuple, l2[KEY].astype("string").to_numpy()))

    # Determine which keys appear in L7.
    l7_keys: set[tuple] = set()
    l7_key_record_count: dict[tuple, int] = {}
    for chunk in iter_csv_chunks(resolve_raw_path("asuseL7"),
                                  chunksize=500_000, usecols=KEY):
        for tup in map(tuple, chunk[KEY].astype("string").to_numpy()):
            l7_keys.add(tup)
            l7_key_record_count[tup] = l7_key_record_count.get(tup, 0) + 1

    # Rows of L2 with/without L7 record.
    l2["l7_record_present"] = [
        tuple(k) in l7_keys
        for k in l2[KEY].astype("string").to_numpy()
    ]
    l2["is_exporter_l2"] = (l2["b2i220"] == 1)

    n_l2 = len(l2)
    n_exporter_flag = int(l2["is_exporter_l2"].sum())
    n_l7_present = int(l2["l7_record_present"].sum())
    n_both = int((l2["is_exporter_l2"] & l2["l7_record_present"]).sum())
    n_flag_no_l7 = int(
        (l2["is_exporter_l2"] & ~l2["l7_record_present"]).sum())
    n_l7_no_flag = int(
        (~l2["is_exporter_l2"] & l2["l7_record_present"]).sum())
    n_neither = int(
        (~l2["is_exporter_l2"] & ~l2["l7_record_present"]).sum())

    # Investigate the L7-present / b2i220 != 1 group — what's b2i220 for them?
    anomalous_a = l2[l2["is_exporter_l2"] & ~l2["l7_record_present"]]
    anomalous_b = l2[~l2["is_exporter_l2"] & l2["l7_record_present"]]
    b_b220 = anomalous_b["b2i220"].value_counts(dropna=False)
    a_b221 = anomalous_a["b2i221"].value_counts(dropna=False)

    # L7 columns (so we can describe what's there).
    l7_cols = read_header(resolve_raw_path("asuseL7"))

    out_md = config.AUDIT_DIR / "l7_export_consistency.md"
    with out_md.open("w", encoding="utf-8") as fh:
        fh.write("# L7 export-receipts vs. L2 exporter flag — consistency "
                 "audit\n\n")
        fh.write("- L2 variable **b2i220** = \"Whether the establishment "
                 "is an exporting unit\". Codes per Layout: 1 = yes, "
                 "2 = no.\n")
        fh.write("- L2 variable **b2i221** = \"If 220 = yes, whether "
                 "export is done directly/indirectly\" (skip-logic child "
                 "of b2i220).\n")
        fh.write("- L7 (table `asuseL7`) holds export-related receipts; "
                 "one establishment may have multiple L7 rows.\n")
        fh.write(f"- L7 columns: `{l7_cols}`.\n\n")

        fh.write("## Population counts\n\n")
        pop = pd.DataFrame({
            "population": [
                "L2 establishments (total)",
                "L2 b2i220 = 1 (marked exporter)",
                "L2 b2i220 = 2 (marked non-exporter)",
                "Establishments with ≥ 1 L7 record",
                "Marked exporter AND L7 record present",
                "Marked exporter AND no L7 record (mismatch A)",
                "L7 record present AND NOT marked exporter (mismatch B)",
                "Neither flagged nor present in L7",
            ],
            "count": [
                n_l2,
                n_exporter_flag,
                int((l2["b2i220"] == 2).sum()),
                n_l7_present,
                n_both,
                n_flag_no_l7,
                n_l7_no_flag,
                n_neither,
            ],
        })
        pop["pct_of_l2"] = (pop["count"] / n_l2 * 100).round(3)
        fh.write(pop.to_markdown(index=False))
        fh.write("\n\n")

        fh.write("## Mismatch A — marked exporter (b2i220 = 1) WITHOUT any "
                 "L7 record\n\n")
        fh.write(f"Rows: **{n_flag_no_l7:,}**. b2i221 (direct/indirect) "
                 f"distribution for these rows:\n\n")
        fh.write(pd.DataFrame({"b2i221": a_b221.index.astype(str),
                                "count": a_b221.values,
                                "pct": (a_b221.values /
                                         max(n_flag_no_l7, 1) * 100).round(3)
                                }).to_markdown(index=False))
        fh.write("\n\n")
        if n_flag_no_l7 > 0:
            fh.write("Sample of 10 such establishments:\n\n")
            fh.write(anomalous_a.head(10).to_markdown(index=False))
            fh.write("\n\n")
        fh.write("**Interpretation to verify from Vol II:** L7 may be "
                 "populated only when the establishment reported one or "
                 "more concrete export receipts in the reference period. "
                 "An establishment that identifies itself as an exporter "
                 "(b2i220 = 1) but had zero export receipts in the "
                 "period could legitimately appear with no L7 row.\n\n")

        fh.write("## Mismatch B — L7 record present but b2i220 ≠ 1\n\n")
        fh.write(f"Rows: **{n_l7_no_flag:,}**. b2i220 distribution for "
                 "these establishments:\n\n")
        fh.write(pd.DataFrame({"b2i220": b_b220.index.astype(str),
                                "count": b_b220.values,
                                "pct": (b_b220.values /
                                         max(n_l7_no_flag, 1) * 100).round(3)
                                }).to_markdown(index=False))
        fh.write("\n\n")
        if n_l7_no_flag > 0:
            fh.write("Sample of 10 such establishments:\n\n")
            fh.write(anomalous_b.head(10).to_markdown(index=False))
            fh.write("\n\n")
        fh.write("**Interpretation to verify from Vol II:** L7 may also "
                 "capture indirect export receipts (merchant-exporter "
                 "sales etc.) which an establishment might report without "
                 "claiming the b2i220 = 1 self-identification.\n\n")

        fh.write("## Decisions\n\n")
        fh.write("- The authoritative **`is_exporter`** indicator for "
                 "clustering is derived from **L2 b2i220**, not from L7 "
                 "record presence.\n")
        fh.write("- An additional **audit-only** indicator "
                 "**`l7_record_present`** is defined for coverage "
                 "diagnostics. It is NOT a clustering feature.\n")
        fh.write("- Mismatches above are preserved and flagged. They are "
                 "not reconciled by overwriting either source.\n")
        fh.write("- The exact L7 aggregation (sum of export receipts "
                 "etc.) is specified in "
                 "`reports/audit/auxiliary_aggregation_specification.md` "
                 "and requires Vol II verification before execution.\n")

    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()
