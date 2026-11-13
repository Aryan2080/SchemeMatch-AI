"""Feature Dictionary v0.1 — revised with verification labels.

Revisions over the first build:
- Every row now carries ``verification_status`` ∈
  {VERIFIED, PROVISIONAL, UNRESOLVED}.
- Verified codes for b2i204 (ownership) from ASUSE 2025 Instructions to
  Field Staff, Volume I.
- Verified ordinal interpretation of b2i214.
- Validation notes for b2i215.
- New rows for the derived features ``ownership_form`` and
  ``tenure_under_current_owner_at_location``.
- L6 join note reflecting the resolved orphan-key diagnostic.
- Source reference per row (layout workbook, Vol I instructions, Vol II
  questionnaire, or in-session audit).

The base metadata still comes from the ASUSE 2025 Layout workbook. The
revisions overlay verified semantics on top of that base.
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
# Verified / provisional overrides keyed by (table, column)
# ---------------------------------------------------------------------------

#: Per-variable overrides that encode verified semantics on top of the
#: base layout-workbook record. Keys are (table, column). Any field omitted
#: falls through to the base value.
OVERRIDES: dict[tuple[str, str], dict] = {
    # --- Ownership (b2i204) ------------------------------------------------
    ("asuseL2", "b2i204"): {
        "role": "sensitive",
        "used_in_initial_clustering": False,
        "verification_status": "VERIFIED",
        "verified_codes": (
            "1 = Proprietary, male owner; "
            "2 = Proprietary, female owner; "
            "3 = Proprietary, transgender owner; "
            "4 = Partnership between members of the same household; "
            "5 = Partnership between members of different households; "
            "6 = Self-Help Group (SHG); "
            "7 = Society/trust/club/association/body of individuals/"
            "membership organisation; "
            "8 = Cooperative; "
            "9 = Other"
        ),
        "sensitivity_reason": (
            "Codes 1–3 encode proprietor gender; excluded from the initial "
            "clustering feature matrix per Rule 6. A gender-neutral "
            "re-encoding is exposed as the derived feature "
            "`ownership_form` (see below)."
        ),
        "source_reference":
            "ASUSE 2025 Instructions to Field Staff, Volume I "
            "(user-supplied verification)",
    },
    # --- Social group (b2i207) --------------------------------------------
    ("asuseL2", "b2i207"): {
        "role": "sensitive",
        "used_in_initial_clustering": False,
        "verification_status": "VERIFIED",
        "sensitivity_reason":
            "Social group of owner/major partner; excluded per Rule 6.",
        "source_reference": "ASUSE 2025 Layout workbook, item 207",
    },
    # --- b2i214 — duration of operation (ordinal) -------------------------
    ("asuseL2", "b2i214"): {
        "verification_status": "VERIFIED",
        "verified_codes": (
            "1 = less than 1 year; "
            "2 = 1 to 3 years; "
            "3 = more than 3 years; "
            "4 = not known"
        ),
        "data_type": "ordinal_categorical",
        "treatment_note":
            "Retain code 4 as an explicit NOT_KNOWN level — do NOT treat as "
            "missing or coerce to a number. Any downstream continuous "
            "mapping (e.g. to midpoint years) must be opt-in, documented, "
            "and NaN-safe.",
        "source_reference":
            "ASUSE 2025 Field Instructions Volume I (user-supplied)",
    },
    # --- b2i215 — year of initial operation -------------------------------
    ("asuseL2", "b2i215"): {
        "verification_status": "VERIFIED",
        "data_type": "year_int4",
        "treatment_note":
            "4-digit year of initial operation under the current owner at "
            "the present location. b2i214 and b2i215 are INDEPENDENT items "
            "— do NOT invalidate b2i215 merely because b2i214 = 4. The "
            "ASUSE 2025 survey period is 1 Jan 2025 – 31 Dec 2025, so "
            "b2i215 = 2026 is INVALID (outside the window) and b2i215 = 0 "
            "is INVALID (Vol I does not define 0 as a valid year). "
            "b2i215 < 1900 is suspicious: 20 clearly data-entry errors "
            "(1-digit / 2-digit entries) and 6 plausibly legitimate "
            "historic years (1080, 1850-1885) for long-running "
            "trusts/societies — see "
            "reports/audit/b2i215_investigation.md. Within b2i214 = 4, "
            "1,136 rows DO carry a valid b2i215 year and must be "
            "preserved. No row is removed; no value is replaced in raw "
            "data.",
        "source_reference":
            "ASUSE 2025 Field Instructions Volume I + "
            "reports/audit/b2i215_investigation.md",
    },
}

# ---------------------------------------------------------------------------
# Derived features (no raw column)
# ---------------------------------------------------------------------------

DERIVED_FEATURES: list[dict] = [
    {
        "table": "DERIVED",
        "column": "ownership_form",
        "role": "candidate_feature",
        "used_in_initial_clustering": True,
        "verification_status": "VERIFIED",
        "data_type": "nominal_categorical",
        "description":
            "Gender-neutral re-encoding of b2i204 (type of ownership).",
        "mapping":
            "b2i204 ∈ {1, 2, 3} → PROPRIETARY; "
            "b2i204 = 4 → PARTNERSHIP_SAME_HOUSEHOLD; "
            "b2i204 = 5 → PARTNERSHIP_OTHER_HOUSEHOLDS; "
            "b2i204 = 6 → SHG; "
            "b2i204 = 7 → SOCIETY_TRUST_ASSOCIATION; "
            "b2i204 = 8 → COOPERATIVE; "
            "b2i204 = 9 → OTHER",
        "sensitivity_reason":
            "Collapses the male/female/transgender proprietor split in "
            "b2i204 into a single PROPRIETARY bucket so gender is not "
            "leaked into the initial clustering feature set (Rule 6).",
        "source_reference":
            "ASUSE 2025 Field Instructions Volume I + SchemeMatch "
            "feature-engineering decision 2026-11-07",
        "missingness_policy":
            "If b2i204 is NaN, ownership_form is NaN; no silent fill.",
    },
    {
        "table": "DERIVED",
        "column": "tenure_under_current_owner_at_location",
        "role": "candidate_feature",
        "used_in_initial_clustering": True,
        "verification_status": "PROVISIONAL",
        "data_type": "integer_years",
        "description":
            "Years the current owner has operated at the current location. "
            "Derived from b2i215, NOT a general business age.",
        "mapping":
            "If b2i215 is valid (1900 ≤ b2i215 ≤ 2025) → 2025 - b2i215. "
            "Else → NaN. NO max(0, …) clamp; future-year anomalies stay "
            "visible. b2i214 and b2i215 are independent — a valid b2i215 "
            "is used even when b2i214 = 4. b2i215 = 2026 → NaN (outside "
            "ASUSE 2025 survey period 1 Jan – 31 Dec 2025).",
        "source_reference":
            "ASUSE 2025 Field Instructions Volume I + reports/audit/"
            "b2i215_investigation.md + SchemeMatch 2026-11-07 decision",
        "missingness_policy":
            "Never coerce to zero when the source year is invalid; the "
            "'<1 year' case is distinct from 'unknown'.",
    },
    {
        "table": "DERIVED",
        "column": "is_exporter",
        "role": "candidate_feature",
        "used_in_initial_clustering": True,
        "verification_status": "VERIFIED",
        "data_type": "binary",
        "description":
            "Boolean indicator of whether the establishment self-identifies "
            "as an exporting unit (b2i220 = 1). Authoritative; the "
            "indicator is NOT derived from L7 record presence (see "
            "reports/audit/l7_export_consistency.md).",
        "mapping": "is_exporter = (b2i220 == 1)",
        "source_reference":
            "ASUSE 2025 Vol II, Block 2 item 220 + 2026-11-07 decision",
        "missingness_policy": "False when b2i220 is NaN.",
    },
    {
        "table": "DERIVED",
        "column": "l7_record_present",
        "role": "audit_only",
        "used_in_initial_clustering": False,
        "verification_status": "VERIFIED",
        "data_type": "binary",
        "description":
            "Audit-only indicator: at least one L7 (Block 6 other-receipts) "
            "row exists for the establishment. NOT a clustering feature.",
        "mapping": "l7_record_present = (count_of_l7_rows_for_key > 0)",
        "source_reference":
            "reports/audit/l7_export_consistency.md + 2026-11-07 decision",
    },
    {
        "table": "DERIVED",
        "column": "l11_record_present",
        "role": "audit_only",
        "used_in_initial_clustering": False,
        "verification_status": "VERIFIED",
        "data_type": "binary",
        "description":
            "Audit-only indicator: at least one L11 (Block 10 fixed-assets) "
            "row exists for the establishment. NOT a clustering feature. "
            "Absence does NOT mean 'no fixed assets' (Rule 3).",
        "mapping": "l11_record_present = (count_of_l11_rows_for_key > 0)",
        "source_reference":
            "reports/audit/l11_l12_skip_logic.md + 2026-11-07 decision",
    },
    {
        "table": "DERIVED",
        "column": "l12_record_present",
        "role": "audit_only",
        "used_in_initial_clustering": False,
        "verification_status": "VERIFIED",
        "data_type": "binary",
        "description":
            "Audit-only indicator: at least one L12 (Block 11 "
            "outstanding-loans) row exists for the establishment. NOT a "
            "clustering feature. Absence does NOT mean 'no loan' "
            "(Rule 2).",
        "mapping": "l12_record_present = (count_of_l12_rows_for_key > 0)",
        "source_reference":
            "reports/audit/l11_l12_skip_logic.md + 2026-11-07 decision",
    },
]


# ---------------------------------------------------------------------------
# Base builder (verbatim subset of the original)
# ---------------------------------------------------------------------------

LEVEL_RE = re.compile(r"asuse_2025_esu_l(\d+)")


def _level_to_stem(level_label: str) -> str | None:
    m = LEVEL_RE.search(str(level_label))
    return f"asuseL{int(m.group(1))}" if m else None


def parse_layout_sheet() -> pd.DataFrame:
    raw = pd.read_excel(config.LAYOUT_XLSX, sheet_name="layout",
                        engine="openpyxl")
    raw.columns = [c.strip().lower() for c in raw.columns]
    raw["table"] = raw["level"].apply(_level_to_stem)
    out = raw.dropna(subset=["table", "var_name"]).copy()
    out["var_name_doc"] = out["var_name"].astype(str).str.strip()
    out["length"] = pd.to_numeric(out["length"], errors="coerce").astype(
        "Int64")
    out = out[["table", "var_name_doc", "length"]].reset_index(drop=True)
    out["srl_no"] = out.groupby("table").cumcount() + 1
    return out


def parse_item_descriptions() -> pd.DataFrame:
    raw = pd.read_excel(config.LAYOUT_XLSX,
                        sheet_name="Data Layout ASUSE 2025 ",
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
        rows.append({
            "table": current_level,
            "srl_no": srl_no,
            "description": None if pd.isna(r.iloc[1]) else str(r.iloc[1]).strip(),
            "block": None if pd.isna(r.iloc[2]) else str(r.iloc[2]).strip(),
            "item": None if pd.isna(r.iloc[3]) else str(r.iloc[3]).strip(),
            "col_ref": None if pd.isna(r.iloc[4]) else str(r.iloc[4]).strip(),
            "length_doc": None if pd.isna(r.iloc[5]) else r.iloc[5],
            "byte_from": None if pd.isna(r.iloc[6]) else r.iloc[6],
            "byte_to": None if pd.isna(r.iloc[8]) else r.iloc[8],
            "remarks": None if pd.isna(r.iloc[10]) else str(r.iloc[10]).strip(),
        })
    return pd.DataFrame(rows)


IDENTIFIER_VARS = set(config.L2_IDENTIFIER_COLS)
SENSITIVE_VARS = set(config.SENSITIVE_CANDIDATES)


def default_role(table: str, col: str) -> str:
    cl = col.lower()
    if cl == config.WEIGHT_COL:
        return "weight"
    if col in IDENTIFIER_VARS or cl in {k.lower() for k in IDENTIFIER_VARS}:
        return "identifier"
    if col in SENSITIVE_VARS:
        return "sensitive"
    return "candidate_feature"


def default_verification(role: str, col: str, table: str) -> str:
    if role == "identifier":
        return "VERIFIED"
    if role == "weight":
        return "VERIFIED"
    # Block-2 items 201-244 are now described from Vol II; call VERIFIED
    # except the 5 "additional registration" items 234-238 which Vol II
    # only labels generically.
    if table == "asuseL2" and col.startswith(("b2i", "b2c")):
        if col[3:6] in {"234", "235", "236", "237", "238"}:
            return "PROVISIONAL"
        return "VERIFIED"
    return "PROVISIONAL"


def default_source(table: str, col: str) -> str:
    return "ASUSE 2025 Layout workbook"


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build() -> pd.DataFrame:
    layout = parse_layout_sheet()
    items = parse_item_descriptions()

    actual: list[dict] = []
    for stem in config.TARGET_TABLES:
        for pos, col in enumerate(read_header(resolve_raw_path(stem)), start=1):
            actual.append({"table": stem, "position": pos, "column": col})
    actual_df = pd.DataFrame(actual)

    merged = actual_df.merge(
        layout.rename(columns={"var_name_doc": "layout_var_name"}),
        left_on=["table", "position"], right_on=["table", "srl_no"],
        how="left",
    )
    merged = merged.merge(items, on=["table", "srl_no"], how="left")

    out_rows: list[dict] = []
    for _, r in merged.iterrows():
        role = default_role(r["table"], r["column"])
        ver = default_verification(role, r["column"], r["table"])
        row = {
            "table": r["table"],
            "position": int(r["position"]),
            "column": r["column"],
            "layout_var_name": r.get("layout_var_name"),
            "role": role,
            "used_in_initial_clustering": role == "candidate_feature",
            "verification_status": ver,
            "data_type": None,
            "description": r.get("description"),
            "verified_codes": None,
            "treatment_note": None,
            "sensitivity_reason": None,
            "block": r.get("block"),
            "item": r.get("item"),
            "col_ref": r.get("col_ref"),
            "length": int(r["length"]) if pd.notna(r.get("length")) else None,
            "byte_from": r.get("byte_from"),
            "byte_to": r.get("byte_to"),
            "remarks": r.get("remarks"),
            "missingness_policy": (
                "preserve_as_nan (loans — Rule 2)"
                if r["table"] == "asuseL12"
                else "preserve_as_nan (assets — Rule 3)"
                if r["table"] == "asuseL11"
                else "preserve_as_nan"
            ),
            "mapping": None,
            "open_questions": None,
            "source_reference": default_source(r["table"], r["column"]),
        }
        key = (r["table"], r["column"])
        if key in OVERRIDES:
            for k, v in OVERRIDES[key].items():
                row[k] = v
                if k == "role":
                    row["used_in_initial_clustering"] = v == "candidate_feature"
        out_rows.append(row)

    base = pd.DataFrame(out_rows)

    # Derived features
    derived = pd.DataFrame(DERIVED_FEATURES)
    for col in base.columns:
        if col not in derived.columns:
            derived[col] = None
    derived["position"] = range(len(base) + 1, len(base) + 1 + len(derived))
    derived["missingness_policy"] = derived["missingness_policy"].fillna(
        "preserve_as_nan")

    out = pd.concat([base, derived[base.columns]], ignore_index=True)
    return out


def write_markdown(df: pd.DataFrame, out_path: Path) -> Path:
    lines: list[str] = []
    lines.append("# SchemeMatch Feature Dictionary v0.1 "
                 "(revised 2026-11-07)\n\n")
    lines.append("**Status:** draft; verification labels per row.\n\n")
    lines.append("**Verification legend:**\n")
    lines.append("- `VERIFIED` — the variable's meaning, type and treatment "
                 "come from an official ASUSE 2025 source (Layout workbook, "
                 "Field Instructions Vol I, or Vol II questionnaire) and/or "
                 "an in-session audit that resolves the question.\n")
    lines.append("- `PROVISIONAL` — definition comes from the Layout "
                 "workbook alone; semantics are reasonable but not "
                 "cross-checked against Vol I / Vol II.\n")
    lines.append("- `UNRESOLVED` — meaning or treatment is open and "
                 "requires a decision before the variable can be used.\n\n")
    lines.append("**Sources consulted:**\n")
    lines.append("- `txt2csv_asuse_2025/NSS_ASUSE_2025_Layout_mult_post.xlsx`"
                 " (sheets: *Data Layout*, *layout*, *State Code*)\n")
    lines.append("- ASUSE 2025 Instructions to Field Staff, **Volume I** — "
                 "user-supplied verification of ownership codes (b2i204) "
                 "and duration-of-operation codes (b2i214)\n")
    lines.append("- ASUSE 2025 Volume II survey questionnaire "
                 "(`ASUSE_2025_Vol_II.pdf`)\n")
    lines.append("- In-session audits: "
                 "`reports/audit/b2i215_investigation.md`, "
                 "`reports/audit/l6_orphan_diagnostic.md`, "
                 "`reports/audit/remaining_tables_summary.md`\n\n")
    lines.append("**Rules in force:** composite identifiers (fsu, segno, "
                 "sss, estno, plus admin fields) are preserved as strings "
                 "and never enter the clustering feature set (Rule 5). "
                 "`mlt` is weight only (Rule 7). Missing values are kept "
                 "as NaN (Rules 2, 3). Sensitive attributes `b2i204` and "
                 "`b2i207` are held out of the initial clustering feature "
                 "matrix (Rule 6).\n\n")

    for table in sorted(df["table"].unique()):
        sub = df[df["table"] == table].sort_values("position")
        lines.append(f"## {table} ({len(sub)} variables)\n\n")
        role_counts = sub["role"].value_counts().to_dict()
        ver_counts = sub["verification_status"].value_counts().to_dict()
        lines.append(f"Role mix: {role_counts}\n\n")
        lines.append(f"Verification mix: {ver_counts}\n\n")
        lines.append("| # | column | role | status | description | "
                     "codes / mapping | treatment / sensitivity | "
                     "source |\n")
        lines.append("|---:|---|---|---|---|---|---|---|\n")
        for _, r in sub.iterrows():
            desc = (r.get("description") or "").replace("|", "/")
            codes = r.get("verified_codes") or r.get("mapping") or ""
            codes = codes.replace("|", "/") if isinstance(codes, str) else ""
            treat = (
                r.get("treatment_note") or r.get("sensitivity_reason")
                or r.get("open_questions") or ""
            )
            treat = treat.replace("|", "/") if isinstance(treat, str) else ""
            src = r.get("source_reference") or ""
            src = src.replace("|", "/") if isinstance(src, str) else ""
            lines.append(
                f"| {int(r['position'])} | `{r['column']}` | "
                f"{r['role']} | {r['verification_status']} | "
                f"{desc} | {codes} | {treat} | {src} |\n"
            )
        lines.append("\n")

    lines.append("## Cross-table integration notes\n\n")
    lines.append("- **L6 join strategy (VERIFIED):** inner join on "
                 "`(fsu, segno, sss, estno)` as strings. This drops 32,806 "
                 "zero-value skeleton rows corresponding to 16,403 "
                 "non-surveyed sample units (L1 `svc = 3`). See "
                 "`reports/audit/l6_orphan_diagnostic.md`.\n")
    lines.append("- **L7, L11, L12 coverage (VERIFIED):** none have orphan "
                 "keys. L7 covers 15.6% of L2 (exporters only), L11 covers "
                 "98.1% (fixed-asset holders), L12 covers 10.4% "
                 "(borrowers only). Missing establishments are legitimate "
                 "non-reporters; **do not impute zero** for them (Rules 2, "
                 "3).\n")
    lines.append("- **L1 (UNRESOLVED for features):** use only for frame "
                 "diagnostics. Not a source of clustering features.\n")
    lines.append("- **L4, L5, L8, L10, L14, L15, L16 (UNRESOLVED):** "
                 "per-column semantics not yet verified. See "
                 "`reports/audit/remaining_tables_summary.md` for the "
                 "provisional recommendations.\n")

    out_path.write_text("".join(lines), encoding="utf-8")
    return out_path


def main() -> None:
    config.ensure_directories()
    df = build()
    csv_out = config.EXTERNAL_DIR / "feature_dictionary_v0_1.csv"
    md_out = config.EXTERNAL_DIR / "feature_dictionary_v0_1.md"
    df.to_csv(csv_out, index=False)
    write_markdown(df, md_out)
    print(f"Feature Dictionary v0.1 (revised) written:")
    print(f"  {csv_out}  ({len(df)} rows)")
    print(f"  {md_out}")
    vc = df["verification_status"].value_counts().to_dict()
    print(f"  Verification mix: {vc}")


if __name__ == "__main__":
    main()
