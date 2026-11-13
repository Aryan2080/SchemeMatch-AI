"""Regenerate reports/eda/l2_findings.md from already-computed CSVs.

The L2 EDA notebook produced l2_missingness.csv, l2_unique_values.csv,
l2_numeric_describe.csv and l2_dtypes.csv. We read those small files and
re-write the findings markdown with corrected text — no need to reload the
712k-row L2 CSV.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402

EDA = config.EDA_DIR

miss = pd.read_csv(EDA / "l2_missingness.csv")
uniq = pd.read_csv(EDA / "l2_unique_values.csv")
desc = pd.read_csv(EDA / "l2_numeric_describe.csv")
dtypes = pd.read_csv(EDA / "l2_dtypes.csv")

n_rows_l2 = int(dtypes["n_non_null"].max())  # all rows have fsu populated
n_cols = len(dtypes)
constant = uniq[uniq["n_unique"] <= 1]

lines: list[str] = []
lines.append("# L2 EDA — Findings & interpretation\n\n")
lines.append(f"- Rows: **{n_rows_l2:,}**, Columns: **{n_cols}**\n")
lines.append("- Memory footprint (in-memory): **~818 MB** (with safe string dtypes for identifiers)\n")
lines.append("- Column groups (from the EDA notebook): numerical=5, categorical=41, "
             "identifier=13, weight=1\n")

lines.append("\n## Integrity\n")
lines.append("- Full-row duplicates: **0**\n")
lines.append("- Composite-key duplicates on `(fsu, segno, sss, estno)`: **0**\n")
lines.append("- L2 is 1 row per establishment, confirmed.\n")
lines.append("- **Cross-table anomaly (see `reports/audit/key_integrity.md`):** "
             "the L6 receipts table contains 729,054 unique composite keys — "
             "16,403 **more** than L2 has establishments. Widening the key with "
             "`sch` and `sec` does not change this. Join strategy and this "
             "orphan-key population must be re-examined before auxiliary-table "
             "aggregation.\n")

lines.append("\n## Missingness\n")
n_miss_cols = int((miss["pct_missing"] > 0).sum())
lines.append(f"- Columns with any missing values: **{n_miss_cols} / {n_cols}**\n")
lines.append("- Missingness is overwhelmingly **structural** (questionnaire "
             "skip-logic). Examples: `b2i221` (export route) 99.97% missing "
             "because only exporters answer; `b2i210` (NPISH flag) 99.37% missing "
             "because it is asked only when `b2i209 = 1`.\n\n")
lines.append("Top 10 missing columns:\n\n")
lines.append("| column | % missing | n_missing |\n|---|---:|---:|\n")
for _, row in miss.head(10).iterrows():
    lines.append(f"| `{row.column}` | {row.pct_missing:.2f} | "
                 f"{int(row.n_missing):,} |\n")
lines.append("\n**Rule 2 / Rule 3 reminder:** these NaNs must be preserved as-is. "
             "They encode *question not applicable*, not zero.\n")

lines.append("\n## Constant / near-constant columns\n")
if len(constant):
    for _, row in constant.iterrows():
        lines.append(f"- `{row.column}` (n_unique={int(row.n_unique)}) — "
                     "administrative; safe to drop in cleaning.\n")
else:
    lines.append("- None detected.\n")

lines.append("\n## Numerical candidates — sanity\n")
lines.append("L2 carries only 5 numerical candidate variables; 4 of them are "
             "NIC code numbers (`b2i202a/b` and `b2i203a/b`), which are "
             "**categorical identifiers** disguised as integers and will be "
             "re-typed to `category` dtype in cleaning.\n\n")
if "column" not in desc.columns:
    desc = desc.rename(columns={desc.columns[0]: "column"})
lines.append("| column | min | median | max | skew | n_missing |\n"
             "|---|---:|---:|---:|---:|---:|\n")
for _, row in desc.iterrows():
    lines.append(f"| `{row.column}` | {row['min']} | {row['50%']} | "
                 f"{row['max']} | {row['skew']:.2f} | "
                 f"{int(row['n_missing'])} |\n")
lines.append("\n`b2i215` (year of initial operation) has impossible values: "
             "min=0 and heavy negative skew (−90.8). 2,135 rows are NaN and "
             "additional zero-year rows exist. This column needs an explicit "
             "cleaning rule (set 0 → NaN; flag any year before 1900 or after "
             "the survey year as suspect).\n")

lines.append("\n## Feature-type observation\n")
lines.append("- Numerical signal in L2 is almost absent. Continuous clustering "
             "features must come from the auxiliary tables (L6 receipts, L9 "
             "employment headcounts, L11 fixed-asset values, L12 "
             "outstanding-loan values).\n")
lines.append("- L2 contributes **categorical profile features**: ownership "
             "type, premises/location, operation nature, hours/months operated, "
             "computer/internet use, registrations, services provided, export "
             "status, education level, and the NIC business-activity codes.\n")

lines.append("\n## Flags for the next stage\n")
lines.append(f"- Identifier columns held out of feature engineering per Rule 5: "
             f"{list(config.L2_IDENTIFIER_COLS)}\n")
lines.append(f"- Sensitive attributes held out of the initial clustering "
             f"feature set per Rule 6: {list(config.SENSITIVE_CANDIDATES)}\n")
lines.append("  - `b2i207` = *social group of owner / major partner* "
             "(questionnaire item 207).\n")
lines.append("  - `b2i204` = *type of ownership* — standard NSS ownership "
             "codes split proprietary establishments into male-run and "
             "female-run categories, so this column encodes gender implicitly. "
             "Treated as sensitive pending Vol II code verification; if the "
             "codes allow it, a gender-free re-encoding (proprietary vs. "
             "partnership vs. SHG vs. coop vs. other) may be introduced as a "
             "sanitised feature.\n")
lines.append("- `mlt` retained as weight only (Rule 7).\n")
lines.append("- `b2i215` (year of initial operation) requires a cleaning rule "
             "for zero-year values.\n")
lines.append("- Only 5 numerical candidates in L2 — most are categorical codes "
             "disguised as integers (NIC codes). Continuous features must come "
             "from auxiliary tables (L6/L9/L11/L12).\n")
lines.append("- 25 of 60 columns carry missingness; most of it is structural "
             "(skip-logic). Cleaning must preserve NaNs and introduce explicit "
             "'not applicable' indicator features where downstream models need "
             "them, rather than silent fills.\n")
lines.append("- Constant columns (`sch`, `level`) are administrative and will "
             "be dropped in cleaning.\n")
lines.append("- Follow-up required: Vol II code verification for `b2i204` "
             "ownership codes, and a dedicated cross-table key-integrity audit "
             "before auxiliary-table EDA.\n")

(EDA / "l2_findings.md").write_text("".join(lines), encoding="utf-8")
print("Wrote", EDA / "l2_findings.md")
