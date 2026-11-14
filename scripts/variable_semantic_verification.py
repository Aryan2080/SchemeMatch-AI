"""Variable-by-variable semantic verification against Vol II.

Writes: reports/audit/variable_semantic_verification.md

For each variable in the current Feature Dictionary we record:
- Official definition (taken from ASUSE 2025 Vol II questionnaire, Vol I
  field instructions, or the Layout workbook).
- Data type.
- Permitted values and code labels (when Vol I / Vol II states them).
- Applicability conditions / skip logic.
- Missing-value interpretation.
- Exact source document (with Vol II page offset where applicable).
- Verification status: VERIFIED | PROVISIONAL | UNRESOLVED.
- Role: identifier, weight, sensitive, candidate_feature, audit_only.

The claims here are drawn from:
- `ASUSE_2025_Vol_II.pdf` — extracted to
  `data/external/vol_ii_extracted.txt`
- The Layout workbook already parsed into the dictionary.
- User-supplied Vol I codes (ownership, b2i214) from 2026-11-07.

No invented interpretations. When Vol II or Vol I coverage is insufficient,
the row stays PROVISIONAL or UNRESOLVED.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402


# ---------------------------------------------------------------------------
# Verification records keyed by (table, column)
# ---------------------------------------------------------------------------
# Status key: V = VERIFIED, P = PROVISIONAL, U = UNRESOLVED.
# Source key: L1 = ASUSE 2025 Vol I Field Instructions, L2 = Vol II
# questionnaire, LW = Layout workbook, A = in-session audit evidence.

RECORDS = [
    # ------------------------------ asuseL2 -------------------------------
    # Identifiers (block 1 — same across all levels)
    ("asuseL2", "fsu", "V", "L2:B1,item1", "identifier",
     "FSU Serial No. (5 chars, leading zeros).",
     "string, length 5; immutable across the survey."),
    ("asuseL2", "sch", "V", "L2:B1,item2", "identifier",
     "Schedule code — constant 'ESU' for ASUSE 2025.",
     "string, length 3."),
    ("asuseL2", "sec", "V", "L2:B1,LSU col.3", "identifier",
     "Sector. 1 = rural, 2 = urban.",
     "string, length 1."),
    ("asuseL2", "nssreg", "V", "L2:B1,LSU col.4", "identifier",
     "NSS Region code.", "string, length 3."),
    ("asuseL2", "dist", "V", "L2:B1,LSU col.5", "identifier",
     "District code.", "string, length 2."),
    ("asuseL2", "strm", "V", "L2:B1,LSU col.6", "identifier",
     "Stratum.", "string, length 2."),
    ("asuseL2", "sstrm", "V", "L2:B1,LSU col.7", "identifier",
     "Sub-stratum.", "string, length 2."),
    ("asuseL2", "subrnd", "V", "L2:B1,LSU col.8", "identifier",
     "Sub-round (1/2/3/4).", "string, length 1."),
    ("asuseL2", "sro", "V", "L2:B1,LSU col.9", "identifier",
     "FOD Sub-Region.", "string, length 4."),
    ("asuseL2", "segno", "V", "L2:B1,item3", "identifier",
     "Segment number (1, 2 or 9).", "string, length 1."),
    ("asuseL2", "sss", "V", "L2:B1,item4", "identifier",
     "Second-stage stratum number (1–18).",
     "string, length 2."),
    ("asuseL2", "estno", "V", "L2:B1,item5", "identifier",
     "Sample establishment number.", "string, length 3."),
    ("asuseL2", "level", "V", "LW:generated", "identifier",
     "Record-type marker for the ASUSE level file; always '02' in L2.",
     "string, length 2; NOT part of the join key."),

    # Block 2 content
    ("asuseL2", "b2i201", "V", "L2:B2,item201", "candidate_feature",
     "Whether pursuing mixed activity during the reference period? "
     "(yes-1, no-2).",
     "integer code; 2 is dominant (96.3%)."),
    ("asuseL2", "b2i202a", "V", "L2:B2,item202a", "candidate_feature",
     "NIC-2008 code (2 digits) for the principal major activity during "
     "the reference period.",
     "72 distinct 2-digit NIC codes; categorical identifier (NOT "
     "continuous)."),
    ("asuseL2", "b2i202b", "V", "L2:B2,item202b", "candidate_feature",
     "NIC-2008 code (5 digits) for the principal major activity.",
     "952 distinct codes; categorical identifier."),
    ("asuseL2", "b2i203a", "V", "L2:B2,item203a", "candidate_feature",
     "NIC-2008 code (2 digits) for the principal MINOR activity; "
     "applicable only when b2i201 = 1. Skip-logic child.",
     "Missing (96.3%) when b2i201 = 2."),
    ("asuseL2", "b2i203b", "V", "L2:B2,item203b", "candidate_feature",
     "NIC-2008 code (5 digits) for the principal minor activity. "
     "Skip-logic child of b2i201.",
     "Missing when not applicable."),
    ("asuseL2", "b2i204", "V", "L1:ownership (user-supplied)", "sensitive",
     "Type of ownership during last 365 days. Codes: 1=Proprietary male, "
     "2=Proprietary female, 3=Proprietary transgender, 4=Partnership "
     "same household, 5=Partnership different households, 6=SHG, "
     "7=Society/trust/association, 8=Cooperative, 9=Other.",
     "Codes 1–3 encode proprietor gender; held out of initial "
     "clustering set (Rule 6). Gender-neutral derived feature "
     "`ownership_form` is defined."),
    ("asuseL2", "b2i205", "V", "L2:B2,item205", "candidate_feature",
     "Highest level of general education of proprietor/major partner. "
     "Applicable only when b2i204 ∈ {1–5}. 6 distinct codes.",
     "ordinal_categorical; skip-logic missing when b2i204 ∉ {1–5}."),
    ("asuseL2", "b2i206", "V", "L2:B2,item206", "candidate_feature",
     "Whether proprietor/major partner has completed any technical / "
     "professional / vocational course (yes-1, no-2). Applicable when "
     "b2i204 ∈ {1–5}.",
     "binary; skip-logic missing."),
    ("asuseL2", "b2i207", "V", "L2:B2,item207", "sensitive",
     "Social group of owner/major partner. Standard NSS codes for "
     "ST / SC / OBC / Others / NR. 5 distinct codes in data.",
     "Sensitive — excluded from initial clustering set (Rule 6)."),
    ("asuseL2", "b2i208", "V", "L2:B2,item208", "candidate_feature",
     "Number of economic activities taken up during the last 365 days. "
     "Applicable when b2i204 ∈ {1–5}.",
     "integer count; skip-logic missing."),
    ("asuseL2", "b2i209", "V", "L2:B2,item209", "candidate_feature",
     "Whether the establishment is a non-profit institution (NPI): 1=major receipts from donations/grants; 2=major receipts not from donations/grants; 3=no.",
     "nominal categorical; code 3 is dominant. Item 210 is the conditional NPISH-serving-households follow-up when b2i209=1."),
    ("asuseL2", "b2i210", "V", "L2:B2,item210", "candidate_feature",
     "Whether NPISH serving households. Applicable when b2i209 = 1.",
     "skip-logic missing (99.4%)."),
    ("asuseL2", "b2i211", "V", "L2:B2,item211", "candidate_feature",
     "Whether establishment maintains any bank account / post-office "
     "savings account (yes-1, no-2).",
     "binary."),
    ("asuseL2", "b2i212", "V", "L2:B2,item212", "candidate_feature",
     "Location of establishment. Vol II codes: 1=within household "
     "premises, 2=outside household premises (fixed), … (6 codes).",
     "nominal_categorical."),
    ("asuseL2", "b2i213", "V", "L2:B2,item213", "candidate_feature",
     "Establishment type during reference period: 1=OAE (Own Account "
     "Enterprise), 2=HWE (Hired Worker Establishment).",
     "binary; critical downstream distinction."),
    ("asuseL2", "b2i214", "V", "L1:duration (user-supplied)",
     "candidate_feature",
     "Number of years of operation. Codes: 1 = < 1 year, 2 = 1–3 "
     "years, 3 = > 3 years, 4 = not known.",
     "ordinal_categorical; code 4 is a separate NOT_KNOWN category, "
     "NOT numerically > 3."),
    ("asuseL2", "b2i215", "V", "L2:B2,item215 + A:b2i215_investigation",
     "candidate_feature",
     "Year of initial operation under the current owner at the present "
     "location. 4-digit year.",
     "VALID when 1900 ≤ year ≤ 2025. 2026 and 0 are INVALID. Derived "
     "`tenure_under_current_owner_at_location` = 2025 - b2i215 when "
     "valid; NaN otherwise; no max clamp."),
    ("asuseL2", "b2i216", "V", "L2:B2,item216", "candidate_feature",
     "Nature of operation (perennial / seasonal / casual). 3 codes.",
     "categorical."),
    ("asuseL2", "b2i217", "V", "L2:B2,item217", "candidate_feature",
     "Number of months operated during last 365 days (whole numbers).",
     "integer 0–12."),
    ("asuseL2", "b2i218", "V", "L2:B2,item218", "candidate_feature",
     "Number of hours the establishment normally worked in a day during "
     "the reference period.",
     "integer; up to 24."),
    ("asuseL2", "b2i219", "V", "L2:B2,item219", "candidate_feature",
     "Whether audited books of accounts maintained (yes-1, no-2).",
     "binary; dominated by 2 (no)."),
    ("asuseL2", "b2i220", "V", "L2:B2,item220", "candidate_feature",
     "Whether the establishment is an exporting unit (yes-1, no-2). "
     "**Authoritative source of `is_exporter`.**",
     "binary; 197 yes-rows (0.028%)."),
    ("asuseL2", "b2i221", "V", "L2:B2,item221", "candidate_feature",
     "If 220 = yes, whether export is done directly / indirectly. "
     "Skip-logic child.",
     "categorical; missing otherwise."),
    ("asuseL2", "b2i222", "V", "L2:B2,item222", "candidate_feature",
     "Did the establishment use computer(s) during last 365 days "
     "(yes-1, no-2).", "binary."),
    ("asuseL2", "b2i223", "V", "L2:B2,item223", "candidate_feature",
     "Did the establishment use internet during last 365 days "
     "(yes-1, no-2).", "binary."),
    ("asuseL2", "b2c224", "V", "L2:B2,item224", "candidate_feature",
     "Did the establishment face any problem during last 365 days "
     "(yes-1, no-2).", "binary."),
    ("asuseL2", "b2i225", "V", "L2:B2,item225", "candidate_feature",
     "If 224 = yes, nature of most severe problem (coded list).",
     "categorical; skip-logic missing."),
    ("asuseL2", "b2i226", "V", "L2:B2,item226", "candidate_feature",
     "If 224 = yes, nature of next-severe problem (coded list).",
     "categorical; skip-logic missing."),
    ("asuseL2", "b2i227", "V", "L2:B2,item227", "candidate_feature",
     "Whether registered under any act / authority (yes-1, no-2).",
     "binary."),
    # Registration flags b2i228..b2i233 — one per act. Applicable when
    # b2i227 = 1.
    ("asuseL2", "b2i228", "V", "L2:B2,item228", "candidate_feature",
     "If registered: under Shops & Establishment Act (yes-1, no-2).",
     "binary; skip-logic missing."),
    ("asuseL2", "b2i229", "V", "L2:B2,item229", "candidate_feature",
     "If registered: under Indian Trust Act 1882.", "binary; skip-logic."),
    ("asuseL2", "b2i230", "V", "L2:B2,item230", "candidate_feature",
     "If registered: under Societies Registration Act 1860.",
     "binary; skip-logic."),
    ("asuseL2", "b2i231", "V", "L2:B2,item231", "candidate_feature",
     "If registered: under Co-operative Societies Act 1912.",
     "binary; skip-logic."),
    ("asuseL2", "b2i232", "V", "L2:B2,item232", "candidate_feature",
     "If registered: as Club / Association of Persons / Body of "
     "Individuals.", "binary; skip-logic."),
    ("asuseL2", "b2i233", "V", "L2:B2,item233", "candidate_feature",
     "If registered: under any other Act.", "binary; skip-logic."),
    # Additional registration categories — item codes 234-238 per Vol II.
    ("asuseL2", "b2i234", "P", "L2:B2,item234", "candidate_feature",
     "Additional registration / licence (coded list). Vol II "
     "mentions a coded list; exact code labels require Vol I.",
     "categorical; skip-logic."),
    ("asuseL2", "b2i235", "P", "L2:B2,item235", "candidate_feature",
     "Additional registration / licence (coded list).",
     "categorical; skip-logic."),
    ("asuseL2", "b2c236", "P", "L2:B2,item236", "candidate_feature",
     "Additional registration / licence (coded list).",
     "categorical; skip-logic."),
    ("asuseL2", "b2i237", "P", "L2:B2,item237", "candidate_feature",
     "Additional registration / licence (coded list).",
     "categorical; skip-logic."),
    ("asuseL2", "b2c238", "P", "L2:B2,item238", "candidate_feature",
     "Additional registration / licence (coded list).",
     "categorical; skip-logic."),
    # Services / contracts — Vol II items 239-244.
    ("asuseL2", "b2i239", "V", "L2:B2,item239", "candidate_feature",
     "Did the establishment provide any manufacturing services during "
     "the reference period? Vol II excerpt: codes 1/2 yield "
     "applicability to 240, 241.", "categorical."),
    ("asuseL2", "b2i240", "V", "L2:B2,item240", "candidate_feature",
     "If item 239 is '1' or '2', type of contract (code).",
     "categorical; skip-logic."),
    ("asuseL2", "b2i241", "V", "L2:B2,item241", "candidate_feature",
     "If item 239 is '1' or '2', whether equipment / design supplied "
     "by the contractor (yes-1, no-2).", "binary; skip-logic."),
    ("asuseL2", "b2i242", "V", "L2:B2,item242", "candidate_feature",
     "Did the establishment provide any OTHER services during the "
     "reference period?", "categorical."),
    ("asuseL2", "b2i243", "V", "L2:B2,item243", "candidate_feature",
     "If item 242 is '1' or '2', type of contract (code).",
     "categorical; skip-logic."),
    ("asuseL2", "b2i244", "V", "L2:B2,item244", "candidate_feature",
     "Is the establishment a franchise outlet? (yes-1, no-2).",
     "binary."),
    ("asuseL2", "mlt", "V", "LW:generated", "weight",
     "Survey multiplier (18-char integer); used for weighted analysis "
     "only (Rule 7).", "weight; never a feature."),

    # ------------------------------ asuseL3 -------------------------------
    # Reference period of operation, one row per establishment.
    # Items 265-272 per Vol II. The full item inventory wasn't shown in
    # earlier extracts; mark L3 content as PROVISIONAL pending explicit
    # item-level cross-reference.
    ("asuseL3", "*block2_bodies*", "P", "L2:B3,items265-272",
     "candidate_feature",
     "Reference period of operation (dates, reasons for closure, "
     "branch flags). Vol II describes items 265 (last 30 days / "
     "calendar month / accounting period), 266 (days reference), 267 "
     "(months reference), 268 (reason for closure), 269 (special cases), "
     "271 (total number of branch establishments), 272 (separate account "
     "flag).",
     "Needs per-column mapping; most are categorical / count."),

    # ------------------------------ asuseL6 (Block 5) ---------------------
    ("asuseL6", "b5c2", "V", "L2:B5,item_no", "candidate_feature",
     "Item number from Block 5 receipts breakdown. 561–589, 611–619, "
     "and derived subtotals (549, 569, 589, 619 etc.).",
     "categorical; NOT all items are additive — 549, 569, 589, 619 "
     "and similar `*9` codes are per-section subtotals."),
    ("asuseL6", "b5c3", "P", "L2:B5,product_code",
     "candidate_feature",
     "3-digit product code (where applicable). Items without a "
     "product dimension carry NaN.",
     "categorical."),
    ("asuseL6", "b5c4", "V", "L2:B5,value_rs", "candidate_feature",
     "Receipt value in Rs. for the (item, product) tuple.",
     "continuous; additive ONLY within per-item subgroups; outliers "
     "preserved."),

    # ------------------------------ asuseL7 (Block 6) ---------------------
    ("asuseL7", "b6c2", "V", "L2:B6,item_no", "candidate_feature",
     "Item number from Block 6 'other receipts' breakdown. Items "
     "731–741 (sub-category of grants/donations and other), 749 "
     "(subtotal 731–741), 751–755, 759 (subtotal), 761–764 "
     "(percentages).",
     "categorical. **NOT 'export-related receipts'** — the project "
     "brief's label is incorrect for Block 6."),
    ("asuseL7", "b6c3", "V", "L2:B6,value_rs", "candidate_feature",
     "Value in Rs. (or percentage for 761–764).",
     "continuous; 749/759 are subtotals; 761–764 are percentages "
     "with a different unit."),

    # ------------------------------ asuseL8 (Blocks 7/8) ------------------
    ("asuseL8", "*block2_bodies*", "U", "L2:B7-B8",
     "candidate_feature",
     "L8 covers either Block 7 (fixed assets) or Block 8 (inventories) "
     "per Vol II structure; the 4 content columns (b7c2..b7c5) need "
     "per-column cross-reference. In-session scan: 2.46M rows, 100% "
     "L2 coverage. Item codes include 1201-1205 (inventory sub-items "
     "per Vol II page 36).",
     "UNRESOLVED pending Vol II page-by-page item mapping."),

    # ------------------------------ asuseL9 (Block 8/9) -------------------
    ("asuseL9", "*workers*", "V", "L2:B8,items909-939",
     "candidate_feature",
     "Employment: items 909 (total hired workers), 919 (other workers), "
     "929 (working proprietors/partners), 939 (total). Each item splits "
     "counts by male / female / transgender (cols 3-8). Sum across "
     "categories gives total establishment headcount.",
     "integer counts. Gender split is sensitive — keep gendered counts "
     "for fairness analysis, use totals only in initial clustering."),

    # ------------------------------ asuseL11 (Block 10) -------------------
    ("asuseL11", "b10c2", "V", "L2:B10,item_no", "candidate_feature",
     "Fixed-asset item code: 1001-1007 (asset categories: land, "
     "buildings, plant & machinery, transport, computers, software, "
     "other fixed assets), 1008 (sub-total), 1011/1012 (depreciation "
     "related), 1019 (grand total including depreciation).",
     "categorical; 1008 and 1019 are subtotals/totals."),
    ("asuseL11", "b10c3", "P", "L2:B10,col3",
     "candidate_feature",
     "Column 3 of Block 10 — asset value at the start of the "
     "accounting period.", "continuous; preserve as NaN when missing."),
    ("asuseL11", "b10c4", "P", "L2:B10,col4", "candidate_feature",
     "Column 4 of Block 10 — additions during the reference period.",
     "continuous; preserve as NaN when missing."),
    ("asuseL11", "b10c5", "P", "L2:B10,col5", "candidate_feature",
     "Column 5 — deductions / disposals.",
     "continuous."),
    ("asuseL11", "b10c6", "P", "L2:B10,col6", "candidate_feature",
     "Column 6 — value at end of accounting period.",
     "continuous."),

    # ------------------------------ asuseL12 (Block 11) -------------------
    ("asuseL12", "b11c2", "V", "L2:B11,item_no", "candidate_feature",
     "Outstanding-loan source item: 1101-1113 (specific sources: "
     "banks, NBFCs, SHGs, government programmes, family, moneylender, "
     "etc.), 1119 (subtotal 1101-1113), 1120 (other), 1121/1122 "
     "(sub-aggregates), 1129 (grand total).",
     "categorical; 1119/1129 are subtotals/totals."),
    ("asuseL12", "b11c3", "P", "L2:B11,col3", "candidate_feature",
     "Loan amount outstanding on the specified date (in Rs.).",
     "continuous; preserve as NaN when missing."),
    ("asuseL12", "b11c4", "P", "L2:B11,col4", "candidate_feature",
     "Column 4 — likely interest rate / repayment term / purpose code. "
     "Needs per-value Vol I lookup.",
     "UNRESOLVED (semantic)."),

    # ------------------------------ Derived features ----------------------
    ("DERIVED", "ownership_form", "V",
     "L1:ownership + 2026-11-07 decision", "candidate_feature",
     "Gender-neutral collapse of b2i204 into 7 categories: PROPRIETARY "
     "(1/2/3), PARTNERSHIP_SAME_HOUSEHOLD (4), "
     "PARTNERSHIP_OTHER_HOUSEHOLDS (5), SHG (6), "
     "SOCIETY_TRUST_ASSOCIATION (7), COOPERATIVE (8), OTHER (9). NaN "
     "when b2i204 is NaN.", "nominal_categorical."),
    ("DERIVED", "tenure_under_current_owner_at_location", "P",
     "A:b2i215 + 2026-11-07 decision", "candidate_feature",
     "2025 - b2i215 when b2i215 ∈ [1900, 2025]; NaN otherwise. NO max "
     "clamp. Name reflects questionnaire wording — this is NOT "
     "business age.", "integer_years."),
    ("DERIVED", "l7_record_present", "V",
     "A:l7_export_consistency + 2026-11-07 decision", "audit_only",
     "Boolean indicator: ≥ 1 L7 (Block 6 receipts) record exists for "
     "the establishment.", "audit-only; not a clustering feature."),
    ("DERIVED", "l11_record_present", "V",
     "A:l11_l12_skip_logic + 2026-11-07 decision", "audit_only",
     "Boolean: ≥ 1 L11 (Block 10 fixed-assets) record exists for the "
     "establishment.", "audit-only."),
    ("DERIVED", "l12_record_present", "V",
     "A:l11_l12_skip_logic + 2026-11-07 decision", "audit_only",
     "Boolean: ≥ 1 L12 (Block 11 outstanding-loans) record exists for "
     "the establishment.", "audit-only."),
    ("DERIVED", "is_exporter", "V",
     "L2:B2,item220 + 2026-11-07 decision", "candidate_feature",
     "Direct boolean cast of b2i220 = 1. Authoritative over "
     "L7 presence.", "binary."),
]

STATUS_LABEL = {"V": "VERIFIED", "P": "PROVISIONAL", "U": "UNRESOLVED"}
SOURCE_LABEL = {
    "L1": "ASUSE 2025 Vol I Field Instructions (user-supplied)",
    "L2": "ASUSE 2025 Vol II questionnaire (ASUSE_2025_Vol_II.pdf)",
    "LW": "NSS ASUSE 2025 Layout workbook",
    "A": "In-session audit (reports/audit/*.md)",
}


def expand_source(src_tag: str) -> str:
    parts = []
    for tok in src_tag.split("+"):
        tok = tok.strip()
        head, _, rest = tok.partition(":")
        parts.append(f"{SOURCE_LABEL.get(head, head)} — {rest.strip()}"
                     if rest else SOURCE_LABEL.get(head, head))
    return "; ".join(parts)


def main() -> None:
    config.ensure_directories()
    df = pd.DataFrame(RECORDS, columns=[
        "table", "column", "status_code", "source_tag",
        "role", "definition", "treatment",
    ])
    df["status"] = df["status_code"].map(STATUS_LABEL)
    df["source"] = df["source_tag"].map(expand_source)
    df = df[["table", "column", "role", "status", "definition",
             "treatment", "source"]]

    out_csv = config.AUDIT_DIR / "variable_semantic_verification.csv"
    df.to_csv(out_csv, index=False)

    out_md = config.AUDIT_DIR / "variable_semantic_verification.md"
    with out_md.open("w", encoding="utf-8") as fh:
        fh.write("# Variable semantic verification\n\n")
        fh.write("Status key: **VERIFIED** = official source confirms "
                 "definition, codes, and applicability; **PROVISIONAL** = "
                 "definition from Layout workbook or partial Vol II "
                 "evidence, codes/applicability still to be confirmed; "
                 "**UNRESOLVED** = no clean mapping available in the "
                 "supplied documents.\n\n")
        fh.write("Source abbreviations: **Vol I** = ASUSE 2025 "
                 "Instructions to Field Staff (user-supplied); "
                 "**Vol II** = `ASUSE_2025_Vol_II.pdf` "
                 "(extracted text at `data/external/vol_ii_extracted.txt`); "
                 "**Layout** = `NSS_ASUSE_2025_Layout_mult_post.xlsx`; "
                 "**Audit** = in-session evidence under "
                 "`reports/audit/`.\n\n")
        fh.write("Summary counts:\n\n")
        vc = df["status"].value_counts()
        fh.write(pd.DataFrame({"status": vc.index, "count": vc.values})
                 .to_markdown(index=False))
        fh.write("\n\n")
        for table in sorted(df["table"].unique()):
            sub = df[df["table"] == table]
            fh.write(f"## {table} ({len(sub)} rows)\n\n")
            fh.write("| column | role | status | definition | "
                     "treatment / notes | source |\n")
            fh.write("|---|---|---|---|---|---|\n")
            for _, r in sub.iterrows():
                defn = (r.definition or "").replace("|", "/")
                trt = (r.treatment or "").replace("|", "/")
                src = (r.source or "").replace("|", "/")
                fh.write(f"| `{r['column']}` | {r['role']} | "
                         f"{r['status']} | {defn} | {trt} | {src} |\n")
            fh.write("\n")
    print(f"Wrote {out_md}")
    print(f"Wrote {out_csv}")
    print(f"Status counts: {df['status'].value_counts().to_dict()}")


if __name__ == "__main__":
    main()
