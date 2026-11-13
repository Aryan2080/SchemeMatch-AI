"""Build SchemeMatch Feature Dictionary v0.1 from official ASUSE docs.

Sources:
- ``txt2csv_asuse_2025/NSS_ASUSE_2025_Layout_mult_post.xlsx``
  - sheet ``layout`` — level + variable name + byte length (357 rows)
  - sheet ``Data Layout ASUSE 2025 `` — questionnaire item descriptions
- Column headers from each target CSV (the authoritative set of variable names
  as they actually appear in the data).

Outputs (written to ``data/external/``):
- ``feature_dictionary_v0_1.csv`` — one row per (table, variable)
- ``feature_dictionary_v0_1.md`` — human-readable summary
- ``variable_catalog.csv`` — all variables per table, even those without a
  layout match, so gaps are explicit.

The dictionary is **v0.1** — it is derived from official ASUSE documentation
only. Human review is required before it governs feature engineering.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402
from schememmatch.io_utils import read_header, resolve_raw_path  # noqa: E402


# ---------------------------------------------------------------------------
# Layout sheet parsing
# ---------------------------------------------------------------------------

LEVEL_RE = re.compile(r"asuse_2025_esu_l(\d+)")


def _level_to_stem(level_label: str) -> str | None:
    """Convert ``asuse_2025_esu_l02`` → ``asuseL2`` (stripping zero-pad)."""
    m = LEVEL_RE.search(str(level_label))
    if not m:
        return None
    return f"asuseL{int(m.group(1))}"


def parse_layout_sheet(xlsx_path: Path) -> pd.DataFrame:
    """Return DataFrame with columns: table, var_name, length."""
    raw = pd.read_excel(xlsx_path, sheet_name="layout", engine="openpyxl")
    raw.columns = [c.strip().lower() for c in raw.columns]
    raw = raw.rename(columns={"var_name": "var_name_doc"})
    raw["table"] = raw["level"].apply(_level_to_stem)
    out = raw.dropna(subset=["table", "var_name_doc"]).copy()
    out["var_name_doc"] = out["var_name_doc"].astype(str).str.strip()
    out["length"] = pd.to_numeric(out["length"], errors="coerce").astype("Int64")
    return out[["table", "var_name_doc", "length"]].reset_index(drop=True)


def parse_item_descriptions(xlsx_path: Path) -> pd.DataFrame:
    """Walk the ``Data Layout`` sheet and extract one row per questionnaire item.

    The sheet does NOT carry variable names inline — the ``Variable Name``
    column is blank. Instead we extract rows whose column 0 is a numeric
    srl. no., track the current level from ``File: asuse_2025_esu_lXX.txt``
    marker rows, and key by (table, srl_no). The caller then joins the result
    against the ``layout`` sheet on the same ordering within each level.
    """
    raw = pd.read_excel(xlsx_path, sheet_name="Data Layout ASUSE 2025 ",
                        header=None, engine="openpyxl")
    rows: list[dict] = []
    current_level: str | None = None
    for _, r in raw.iterrows():
        joined = " ".join(str(x) for x in r.values if pd.notna(x))
        m_level = re.search(r"asuse_2025_esu_l(\d+)", joined, flags=re.I)
        if m_level:
            current_level = f"asuseL{int(m_level.group(1))}"
            continue
        srl_cell = r.iloc[0] if len(r) > 0 else None
        if pd.isna(srl_cell):
            continue
        try:
            srl_no = int(float(srl_cell))
        except (TypeError, ValueError):
            continue
        desc = r.iloc[1] if len(r) > 1 else None
        block = r.iloc[2] if len(r) > 2 else None
        item = r.iloc[3] if len(r) > 3 else None
        col_ref = r.iloc[4] if len(r) > 4 else None
        length = r.iloc[5] if len(r) > 5 else None
        byte_from = r.iloc[6] if len(r) > 6 else None
        byte_to = r.iloc[8] if len(r) > 8 else None  # 'To' byte is col 8 (col 7 is ' -')
        remarks = r.iloc[10] if len(r) > 10 else None
        rows.append({
            "table_doc": current_level,
            "srl_no": srl_no,
            "description": None if pd.isna(desc) else str(desc).strip(),
            "block": None if pd.isna(block) else str(block).strip(),
            "item": None if pd.isna(item) else str(item).strip(),
            "col_ref": None if pd.isna(col_ref) else str(col_ref).strip(),
            "length_doc": None if pd.isna(length) else length,
            "byte_from": None if pd.isna(byte_from) else byte_from,
            "byte_to": None if pd.isna(byte_to) else byte_to,
            "remarks": None if pd.isna(remarks) else str(remarks).strip(),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Domain classification heuristics
# ---------------------------------------------------------------------------

IDENTIFIER_VARS = set(config.L2_IDENTIFIER_COLS) | {
    "fsu", "schedule", "sector", "nss_region", "district", "stratum",
    "sub_stratum", "sub_round", "sro", "segment_no", "sss", "estno",
    "level",
}

SENSITIVE_VARS = set(config.SENSITIVE_CANDIDATES)


def classify_role(table: str, var_name: str) -> str:
    v = var_name.lower()
    if v == config.WEIGHT_COL:
        return "weight"
    if v in {k.lower() for k in config.L2_IDENTIFIER_COLS}:
        return "identifier"
    if v in IDENTIFIER_VARS:
        return "identifier"
    if v in SENSITIVE_VARS:
        return "sensitive"
    return "candidate_feature"


def missingness_policy(table: str, var_name: str) -> str:
    """Return the missingness-handling policy per Rules 2 and 3."""
    t = table.lower()
    if t == "asusel12":
        return "preserve_as_nan (loans — Rule 2)"
    if t == "asusel11":
        return "preserve_as_nan (assets — Rule 3)"
    return "preserve_as_nan"


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build_dictionary() -> tuple[pd.DataFrame, pd.DataFrame]:
    layout = parse_layout_sheet(config.LAYOUT_XLSX)
    items = parse_item_descriptions(config.LAYOUT_XLSX)

    # Variables as they actually appear in the CSVs.
    actual_rows: list[dict] = []
    for stem in config.TARGET_TABLES:
        path = resolve_raw_path(stem)
        for pos, col in enumerate(read_header(path), start=1):
            actual_rows.append({"table": stem, "position": pos, "column": col})
    actual = pd.DataFrame(actual_rows)

    # Attach srl_no within each table from the `layout` sheet ordering.
    layout = layout.copy()
    layout["srl_no"] = layout.groupby("table").cumcount() + 1

    # Merge actual CSV columns with layout by (table, position == srl_no).
    merged = actual.merge(
        layout.rename(columns={"var_name_doc": "layout_var_name"}),
        left_on=["table", "position"],
        right_on=["table", "srl_no"],
        how="left",
    )

    # Attach item descriptions by (table, srl_no).
    merged = merged.merge(
        items.rename(columns={"table_doc": "table"}),
        on=["table", "srl_no"],
        how="left",
    )

    merged["role"] = [classify_role(t, c) for t, c in zip(merged["table"],
                                                           merged["column"])]
    merged["missingness_policy"] = [missingness_policy(t, c)
                                     for t, c in zip(merged["table"],
                                                      merged["column"])]
    merged["used_in_initial_clustering"] = merged["role"] == "candidate_feature"

    merged = merged[["table", "position", "column", "layout_var_name",
                     "role", "used_in_initial_clustering", "description",
                     "block", "item", "col_ref", "length", "length_doc",
                     "byte_from", "byte_to", "remarks",
                     "missingness_policy"]]

    # Catalog = raw list of all variables per table with best-available metadata.
    catalog = merged.copy()

    # Dictionary = the view we hand to downstream stages (one row per variable).
    return merged, catalog


def write_markdown(df: pd.DataFrame, out_path: Path) -> Path:
    lines: list[str] = []
    lines.append("# SchemeMatch Feature Dictionary v0.1\n\n")
    lines.append("**Status:** Draft, derived from the official ASUSE 2025 "
                 "layout workbook and the Vol II questionnaire. Human review "
                 "pending.\n\n")
    lines.append("**Sources:**\n")
    lines.append("- `txt2csv_asuse_2025/NSS_ASUSE_2025_Layout_mult_post.xlsx` "
                 "(sheets: *Data Layout ASUSE 2025*, *layout*)\n")
    lines.append("- Column headers of each target CSV (ground truth for "
                 "variable names)\n")
    lines.append("- `ASUSE_2025_Vol_II.pdf` (questionnaire — used for "
                 "context when verifying codes)\n\n")
    lines.append("## Roles\n\n")
    lines.append("- **identifier** — composite-key and administrative fields; "
                 "never features (Rule 5)\n")
    lines.append("- **weight** — the survey multiplier `mlt`; used for "
                 "weighted analyses only (Rule 7)\n")
    lines.append("- **sensitive** — social group / gender attributes; held "
                 "out of initial clustering feature set (Rule 6)\n")
    lines.append("- **candidate_feature** — all remaining variables; "
                 "subject to Stage 3 (feature engineering)\n\n")
    for table in sorted(df["table"].unique()):
        sub = df[df["table"] == table].sort_values("position")
        lines.append(f"## {table} ({len(sub)} variables)\n\n")
        role_counts = sub["role"].value_counts().to_dict()
        lines.append(f"Role mix: {role_counts}\n\n")
        lines.append("| # | column | role | description | block | item | length |\n")
        lines.append("|---:|---|---|---|---|---|---:|\n")
        for _, r in sub.iterrows():
            desc = (r.description or "").replace("|", "/")
            lines.append(f"| {r.position} | `{r.column}` | {r.role} | "
                         f"{desc} | {r.block or ''} | {r.item or ''} | "
                         f"{r.length or ''} |\n")
        lines.append("\n")
    out_path.write_text("".join(lines), encoding="utf-8")
    return out_path


def main() -> None:
    config.ensure_directories()
    merged, catalog = build_dictionary()

    csv_out = config.EXTERNAL_DIR / "feature_dictionary_v0_1.csv"
    md_out = config.EXTERNAL_DIR / "feature_dictionary_v0_1.md"
    cat_out = config.EXTERNAL_DIR / "variable_catalog.csv"

    merged.to_csv(csv_out, index=False)
    catalog.to_csv(cat_out, index=False)
    write_markdown(merged, md_out)

    missing_desc = merged["description"].isna().sum()
    total = len(merged)
    print(f"Feature Dictionary v0.1 written:")
    print(f"  {csv_out}  ({total} rows)")
    print(f"  {md_out}")
    print(f"  Rows with description: {total - missing_desc} / {total}")
    print(f"  Rows without description: {missing_desc}")


if __name__ == "__main__":
    main()
