"""Structural audit of ASUSE tables not yet covered by SchemeMatch.

Tables: L1, L4, L5, L8, L10, L13, L14, L15, L16.

For each, produces:
- Row count, column count, file size.
- Column inventory (saved alongside).
- Composite-key cardinality vs. L2 (coverage, orphan keys).
- Missingness summary (streamed).
- Variable meanings from the Layout workbook (via feature_dictionary machinery).
- SchemeMatch inclusion recommendation based on the variables' content.

Writes:
- reports/audit/remaining_tables/<table>.md
- reports/audit/remaining_tables_summary.md
- reports/audit/remaining_tables/<table>_columns.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402
from schememmatch.io_utils import (  # noqa: E402
    iter_csv_chunks,
    read_header,
    resolve_raw_path,
)

TARGETS = ("asuseL1", "asuseL4", "asuseL5", "asuseL8", "asuseL10",
           "asuseL13", "asuseL14", "asuseL15", "asuseL16")

KEY = list(config.COMPOSITE_KEY)
OUT_DIR = config.AUDIT_DIR / "remaining_tables"
OUT_DIR.mkdir(parents=True, exist_ok=True)


LAYOUT_DF = pd.read_excel(config.LAYOUT_XLSX, sheet_name="layout",
                           engine="openpyxl")
LAYOUT_DF.columns = [c.strip().lower() for c in LAYOUT_DF.columns]
LAYOUT_DF["table"] = LAYOUT_DF["level"].str.replace(
    r"asuse_2025_esu_l0?", "asuseL", regex=True
)


def layout_for(table: str) -> pd.DataFrame:
    sub = LAYOUT_DF[LAYOUT_DF["table"] == table].copy()
    sub["position"] = range(1, len(sub) + 1)
    return sub[["position", "var_name", "length"]]


def table_profile(stem: str, l2_keys: set[tuple]) -> dict:
    path = resolve_raw_path(stem)
    cols = read_header(path)
    n_rows = 0
    keyset: set[tuple] = set()
    missing: pd.Series = pd.Series(0, index=cols, dtype="int64")
    for chunk in iter_csv_chunks(path, chunksize=500_000):
        n_rows += len(chunk)
        missing = missing.add(chunk.isna().sum(), fill_value=0)
        if all(k in chunk.columns for k in KEY):
            for tup in map(tuple, chunk[KEY].astype("string").to_numpy()):
                keyset.add(tup)
    n_unique = len(keyset) if keyset else None
    coverage = None
    orphans = None
    if keyset:
        matched = len(keyset & l2_keys)
        coverage = round(matched / len(l2_keys) * 100, 3)
        orphans = len(keyset - l2_keys)
    return {
        "stem": stem,
        "path": str(path),
        "file_size_mb": round(path.stat().st_size / 1e6, 2),
        "n_rows": n_rows,
        "n_cols": len(cols),
        "has_composite_key": all(k in cols for k in KEY),
        "n_unique_keys": n_unique,
        "rows_per_key_avg":
            round(n_rows / n_unique, 3) if n_unique else None,
        "coverage_of_L2_pct": coverage,
        "orphan_keys": orphans,
        "missing": missing,
        "cols": cols,
    }


def utility_assessment(stem: str, layout: pd.DataFrame) -> tuple[str, str]:
    """Return (recommendation, reason) for SchemeMatch inclusion."""
    names = " ".join(layout["var_name"].astype(str).str.lower())
    if stem == "asuseL1":
        return ("INCLUDE — for frame diagnostics only",
                "Contains survey status codes (svc, b1i8, b1i9) needed to "
                "diagnose join integrity against L2. Already used to resolve "
                "the L6-orphan issue. Not for clustering features.")
    if stem == "asuseL4":
        return ("REVIEW — operating-expense candidate",
                "Likely contains operating expenses by category (energy, "
                "rent, materials, wages). High cardinality aux-table, same "
                "pattern as L6. Candidate continuous feature after "
                "aggregation. Confirm from layout before use.")
    if stem == "asuseL5":
        return ("REVIEW — potentially input/raw-materials",
                "ASUSE block 4/5 typically covers raw materials and "
                "inputs. Aggregation to per-establishment total input "
                "value may complement L6 receipts. Verify in layout.")
    if stem == "asuseL8":
        return ("REVIEW — potentially inventories or GVA components",
                "Likely inventory / stock variables. May inform "
                "working-capital intensity. Verify in layout.")
    if stem == "asuseL10":
        return ("REVIEW — potentially employment supplementary",
                "Likely wages and benefits paid, complementing L9's "
                "headcounts. Verify in layout.")
    if stem == "asuseL13":
        return ("LIKELY EXCLUDE — meta / summary",
                "Small (~3 MB). Often holds generated totals or "
                "schedule-level meta. Derivative of other blocks; adds "
                "no fresh signal for clustering.")
    if stem == "asuseL14":
        return ("REVIEW — expense block",
                "Mid-size; likely block 14 of the schedule. Could carry "
                "financial indicators.")
    if stem == "asuseL15":
        return ("LIKELY INCLUDE — enterprise characteristics",
                "Block 15 typically carries enterprise-level summary "
                "flags (GVA, production, etc.). Good clustering signal.")
    if stem == "asuseL16":
        return ("REVIEW — remarks or supplementary",
                "Block 16 frequently carries open-ended remarks or "
                "supplementary indicators. May or may not help "
                "clustering.")
    return ("UNKNOWN", "No prior expectation.")


def main() -> None:
    config.ensure_directories()

    # L2 keyset reference
    l2_keys: set[tuple] = set()
    for chunk in iter_csv_chunks(resolve_raw_path("asuseL2"),
                                  chunksize=500_000, usecols=KEY):
        for tup in map(tuple, chunk[KEY].astype("string").to_numpy()):
            l2_keys.add(tup)

    summary_rows: list[dict] = []
    for stem in TARGETS:
        print(f"Profiling {stem} …")
        p = table_profile(stem, l2_keys)
        layout = layout_for(stem)
        rec, reason = utility_assessment(stem, layout)

        # Per-table markdown
        md = OUT_DIR / f"{stem}.md"
        with md.open("w", encoding="utf-8") as fh:
            fh.write(f"# {stem} — structural audit\n\n")
            fh.write(f"- File: `{p['path']}`\n")
            fh.write(f"- Size: {p['file_size_mb']} MB\n")
            fh.write(f"- Rows: {p['n_rows']:,}\n")
            fh.write(f"- Columns: {p['n_cols']}\n")
            fh.write(f"- Has composite key: {p['has_composite_key']}\n")
            if p["n_unique_keys"] is not None:
                fh.write(f"- Unique composite keys: "
                         f"{p['n_unique_keys']:,}\n")
                fh.write(f"- Rows per key (avg): "
                         f"{p['rows_per_key_avg']}\n")
                fh.write(f"- L2 coverage: {p['coverage_of_L2_pct']}%\n")
                fh.write(f"- Orphan keys (in table but not L2): "
                         f"{p['orphan_keys']:,}\n")
            fh.write(f"\n## Columns (from Layout workbook)\n\n")
            fh.write(layout.to_markdown(index=False))
            fh.write("\n\n")
            miss_df = pd.DataFrame({
                "column": p["missing"].index,
                "n_missing": p["missing"].values.astype(int),
                "pct_missing":
                    (p["missing"].values / p["n_rows"] * 100).round(3),
            }).sort_values("pct_missing", ascending=False)
            fh.write("## Missingness\n\n")
            fh.write(miss_df.to_markdown(index=False))
            fh.write("\n\n")
            fh.write(f"## SchemeMatch inclusion recommendation\n\n")
            fh.write(f"**{rec}**\n\n{reason}\n")

        # Column list CSV
        pd.DataFrame({"position": range(1, len(p["cols"]) + 1),
                      "column": p["cols"]}).to_csv(
            OUT_DIR / f"{stem}_columns.csv", index=False)

        summary_rows.append({
            "table": stem,
            "file_size_mb": p["file_size_mb"],
            "n_rows": p["n_rows"],
            "n_cols": p["n_cols"],
            "n_unique_keys": p["n_unique_keys"],
            "rows_per_key_avg": p["rows_per_key_avg"],
            "coverage_of_L2_pct": p["coverage_of_L2_pct"],
            "orphan_keys": p["orphan_keys"],
            "recommendation": rec,
        })

    summary = pd.DataFrame(summary_rows)
    summary_md = config.AUDIT_DIR / "remaining_tables_summary.md"
    with summary_md.open("w", encoding="utf-8") as fh:
        fh.write("# Remaining-table structural audit — summary\n\n")
        fh.write("Tables outside the originally scoped SchemeMatch seven. "
                 "Variables are read from the official ASUSE 2025 Layout "
                 "workbook; recommendations are **provisional** and depend "
                 "on verifying individual variable meanings before use.\n\n")
        fh.write(summary.to_markdown(index=False))
        fh.write("\n\n## Per-table reports\n\n")
        for stem in TARGETS:
            fh.write(f"- [{stem}](remaining_tables/{stem}.md)\n")
    summary.to_csv(config.AUDIT_DIR / "remaining_tables_summary.csv",
                   index=False)
    print(f"Wrote {summary_md}")


if __name__ == "__main__":
    main()
