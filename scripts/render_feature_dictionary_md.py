"""Render feature_dictionary_v0_1.md from the current CSV.

This is a pure renderer — it does NOT rebuild the CSV from the layout
workbook. It preserves any manual / propagation edits made to the CSV
(including Vol II verification-status flips).
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

CSV_PATH = Path(r'D:/Unsupervised/data/external/feature_dictionary_v0_1.csv')
MD_PATH = Path(r'D:/Unsupervised/data/external/feature_dictionary_v0_1.md')

HEADER = (
    "# SchemeMatch Feature Dictionary v0.1 (revised 2026-11-08)\n"
    "\n"
    "**Status:** draft; verification labels per row.\n"
    "\n"
    "**Verification legend:**\n"
    "- `VERIFIED` — variable's meaning, type and treatment confirmed by an official ASUSE 2025 source "
    "(Layout workbook, Field Instructions Vol I, or Vol II questionnaire) and/or an in-session audit "
    "that resolves the question.\n"
    "- `PROVISIONAL` — definition comes from the Layout workbook alone; semantics are reasonable but "
    "not cross-checked.\n"
    "- `UNRESOLVED` — meaning or treatment is open and requires a decision before the variable can be used.\n"
    "\n"
    "**Sources consulted:**\n"
    "- `txt2csv_asuse_2025/NSS_ASUSE_2025_Layout_mult_post.xlsx` (sheets: *Data Layout*, *layout*, *State Code*)\n"
    "- ASUSE 2025 Instructions to Field Staff, **Volume I** — user-supplied verification of ownership codes "
    "(b2i204) and duration-of-operation codes (b2i214)\n"
    "- ASUSE 2025 Volume II survey questionnaire (`ASUSE_2025_Vol_II.pdf`)\n"
    "- In-session audits: `reports/audit/b2i215_investigation.md`, `reports/audit/l6_orphan_diagnostic.md`, "
    "`reports/audit/l7_export_consistency.md`, `reports/audit/l11_l12_skip_logic.md`, "
    "`reports/audit/variable_semantic_verification.md`, `reports/audit/vol_ii_verification.md`, "
    "`reports/audit/remaining_tables_summary.md`\n"
    "\n"
    "**Rules in force:** composite identifiers (fsu, segno, sss, estno, plus admin fields) are preserved as "
    "strings and never enter the clustering feature set (Rule 5). `mlt` is weight only (Rule 7). Missing "
    "values are kept as NaN (Rules 2, 3). Sensitive attributes `b2i204` and `b2i207` are held out of the "
    "initial clustering feature matrix (Rule 6).\n"
)


def _cell(text: str) -> str:
    """Escape pipes and newlines so a cell renders in a Markdown table."""
    if text is None:
        return ''
    return text.replace('|', '\\|').replace('\n', ' ').strip()


def _group_key(row: dict) -> str:
    """Rows without a table (derived) are grouped under DERIVED, else by table."""
    return row['table'] or 'DERIVED'


def main() -> None:
    with CSV_PATH.open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))

    overall_status = Counter(r['verification_status'] for r in rows)
    overall_role = Counter(r['role'] for r in rows)
    total = len(rows)

    by_group: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_group[_group_key(r)].append(r)

    # Ensure DERIVED comes first, then tables alphabetically
    group_order = ['DERIVED'] + sorted(k for k in by_group if k != 'DERIVED')

    lines: list[str] = []
    lines.append(HEADER)
    lines.append('')
    lines.append('## Summary')
    lines.append('')
    lines.append(f'- Total rows: **{total}**')
    lines.append(f'- Verification status: {dict(overall_status)}')
    lines.append(f'- Role mix: {dict(overall_role)}')
    lines.append('')

    for group in group_order:
        grp_rows = by_group[group]
        role_mix = Counter(r['role'] for r in grp_rows)
        status_mix = Counter(r['verification_status'] for r in grp_rows)
        lines.append(f'## {group} ({len(grp_rows)} variables)')
        lines.append('')
        lines.append(f'Role mix: {dict(role_mix)}')
        lines.append('')
        lines.append(f'Verification mix: {dict(status_mix)}')
        lines.append('')
        lines.append(
            '| # | column | role | status | description | codes / mapping | '
            'treatment / sensitivity | source |'
        )
        lines.append('|---:|---|---|---|---|---|---|---|')
        for r in grp_rows:
            position = r.get('position', '').strip() or ''
            lines.append(
                f"| {position} | `{_cell(r['column'])}` | "
                f"{_cell(r['role'])} | {_cell(r['verification_status'])} | "
                f"{_cell(r['description'])} | "
                f"{_cell(r.get('verified_codes', ''))} | "
                f"{_cell(r.get('treatment_note', '') or r.get('sensitivity_reason', ''))} | "
                f"{_cell(r.get('source_reference', ''))} |"
            )
        lines.append('')

    # Append cross-table integration note (unchanged from the prior MD)
    lines.append('## Cross-table integration notes')
    lines.append('')
    lines.append(
        '- **L6 join strategy (VERIFIED):** inner join on `(fsu, segno, sss, estno)` as strings. '
        'This drops 32,806 zero-value skeleton rows corresponding to 16,403 non-surveyed sample '
        'units (L1 `svc = 3`). See `reports/audit/l6_orphan_diagnostic.md`.'
    )
    lines.append(
        '- **L7, L11, L12 coverage (VERIFIED):** none have orphan keys. L7 covers 15.6% of L2 '
        '(not export-specific; L7 is Block 6 "other receipts"). L11 covers 98.1% (fixed-asset '
        'holders), L12 covers 10.4% (borrowers / lenders only). Missing establishments are '
        'legitimate non-reporters; **do not impute zero** for them (Rules 2, 3).'
    )
    lines.append(
        '- **L1 (audit-only):** use only for frame diagnostics. Not a source of clustering features.'
    )
    lines.append(
        '- **L4 (Block 3 trading commodities), L5 (Block 4 other expenses), L8 (Block 12 '
        'inventories), L10 (Block 9 compensation to workers), L13 (Block 11.1 loans advanced), '
        'L14 (Block 7 GVA, pending data-level verification), L15 (Block 13 ICT), L16 (Block 16 '
        'remarks):** not yet in this dictionary; relevance classifications are in '
        '`reports/audit/remaining_tables_summary.md`.'
    )
    lines.append('')

    MD_PATH.write_text('\n'.join(lines), encoding='utf-8')
    print(f'Wrote {MD_PATH} ({len(lines)} lines, {total} rows)')


if __name__ == '__main__':
    main()
