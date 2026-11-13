"""b2i215 investigation — revision 2.

Correction over v1:
- b2i214 and b2i215 are **independent** survey items. Do NOT infer that
  b2i215 is invalid merely because b2i214 = 4 (Not known).
- b2i215 = 2026 is invalid because the ASUSE 2025 survey period is
  1 Jan 2025 – 31 Dec 2025.
- Zero and pre-1900 values deserve per-row inspection — some long-running
  trusts/cooperatives/educational institutions may legitimately have
  very early founding years.

This script re-runs the investigation along four axes:
1. Cross-tab b2i214 × b2i215 validity (how many VALID b2i215 years occur
   under b2i214 = 4?).
2. Per-row inspection of the six zero-year records (+ ownership + est. type).
3. Per-row inspection of all 26 pre-1900 records (+ ownership + est. type).
4. The single 2026 record — explicitly flagged invalid (outside survey
   period).
5. Contradiction check: are there plausible-but-inconsistent combinations?
   E.g., b2i214 = 1 (less than 1 year) with b2i215 = 2010.

No data is modified. Representative rows are saved to the audit report.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402
from schememmatch.io_utils import read_csv_safe, resolve_raw_path  # noqa: E402


KEY = list(config.COMPOSITE_KEY)
SURVEY_YEAR = 2025
SURVEY_PERIOD = "1 Jan 2025 – 31 Dec 2025"


def classify(y) -> str:
    if pd.isna(y):
        return "NaN"
    yv = int(y)
    if yv == 0:
        return "0"
    if yv == 2026:
        return "2026 (invalid — outside survey period)"
    if yv < 1900:
        return "pre-1900"
    if yv > SURVEY_YEAR:
        return "future (>2025, excl. 2026)"
    return "plausible 1900-2025"


# Which b2i214 levels are "logically compatible" with a given year?
# b2i214 codes: 1 = <1y, 2 = 1-3y, 3 = >3y, 4 = not known.
def compat_check(code, year) -> str:
    if pd.isna(code) or pd.isna(year):
        return "unknown"
    try:
        code = int(code)
        year = int(year)
    except Exception:
        return "unknown"
    if year <= 0 or year < 1900 or year > SURVEY_YEAR:
        return "year invalid"
    age = SURVEY_YEAR - year
    if code == 1:  # less than 1 year
        return "consistent" if age < 1 else "contradiction"
    if code == 2:  # 1 to 3 years
        return "consistent" if 1 <= age <= 3 else "contradiction"
    if code == 3:  # more than 3 years
        return "consistent" if age > 3 else "contradiction"
    if code == 4:
        return "n/a (not known)"
    return "unknown code"


def main() -> None:
    config.ensure_directories()

    needed = KEY + ["b2i204", "b2i213", "b2i214", "b2i215"]
    df = read_csv_safe(resolve_raw_path("asuseL2"), usecols=needed)
    df["year_bucket"] = df["b2i215"].apply(classify)

    # Independent validity flags.
    df["b2i215_valid_year"] = df["b2i215"].apply(
        lambda y: pd.notna(y) and 1900 <= int(y) <= SURVEY_YEAR
    )

    # Compute age only for valid years; NaN otherwise. No max clamp.
    df["age_if_valid"] = df.apply(
        lambda r: SURVEY_YEAR - int(r["b2i215"])
        if r["b2i215_valid_year"] else pd.NA,
        axis=1,
    )
    df["consistency"] = [
        compat_check(c, y) for c, y in zip(df["b2i214"], df["b2i215"])
    ]

    out_md = config.AUDIT_DIR / "b2i215_investigation.md"
    with out_md.open("w", encoding="utf-8") as fh:
        fh.write("# b2i215 — Year of initial operation — investigation "
                 "(revision 2)\n\n")
        fh.write(f"Survey period: **{SURVEY_PERIOD}** (ASUSE 2025).\n\n")
        fh.write("b2i214 (number of years of operation) and b2i215 (year of "
                 "initial operation under current owner at present location) "
                 "are **independent** survey items. b2i214 = 4 is a "
                 "legitimate ordinal level (NOT_KNOWN); a valid b2i215 year "
                 "may coexist with it and the two must be evaluated "
                 "separately.\n\n")

        fh.write("## 1 · Value-bucket counts\n\n")
        bc = df["year_bucket"].value_counts()
        fh.write(pd.DataFrame({"bucket": bc.index,
                                "count": bc.values,
                                "pct": (bc.values / len(df) * 100).round(3)})
                 .to_markdown(index=False))
        fh.write("\n\n")

        fh.write("## 2 · Cross-tab — b2i214 × b2i215 year bucket\n\n")
        ct = pd.crosstab(df["b2i214"], df["year_bucket"], dropna=False,
                          margins=True, margins_name="TOTAL")
        fh.write(ct.to_markdown())
        fh.write("\n\n")
        fh.write("**Reading:** rows are b2i214 codes (1 = <1y, 2 = 1–3y, "
                 "3 = >3y, 4 = Not known). Columns are b2i215 buckets.\n\n")

        fh.write("## 3 · Valid b2i215 years WITHIN b2i214 = 4 "
                 "(Not known)\n\n")
        notknown = df[df["b2i214"] == 4]
        valid_notknown = notknown[notknown["b2i215_valid_year"]]
        fh.write(f"- Rows with b2i214 = 4 (Not known): **{len(notknown):,}**\n")
        fh.write(f"- Of these, rows with a VALID b2i215 year "
                 f"(1900 ≤ year ≤ {SURVEY_YEAR}): "
                 f"**{len(valid_notknown):,}** "
                 f"({len(valid_notknown) / max(len(notknown), 1) * 100:.2f}%)\n")
        fh.write(f"- Rows with b2i214 = 4 AND invalid/missing b2i215: "
                 f"**{len(notknown) - len(valid_notknown):,}**\n\n")
        fh.write("These valid-year rows retain a usable b2i215 even though "
                 "b2i214 is NOT_KNOWN. The derived "
                 "`tenure_under_current_owner_at_location` SHOULD use this "
                 "year; it does not depend on b2i214.\n\n")
        if len(valid_notknown):
            fh.write("Sample of 10 such rows:\n\n")
            fh.write(valid_notknown.head(10)[[*KEY, "b2i204", "b2i213",
                                               "b2i214", "b2i215",
                                               "age_if_valid"]]
                     .to_markdown(index=False))
            fh.write("\n\n")

        fh.write("## 4 · The 6 zero-year records (full listing)\n\n")
        zero = df[df["b2i215"] == 0]
        fh.write(f"All {len(zero)} zero-year rows:\n\n")
        fh.write(zero[[*KEY, "b2i204", "b2i213", "b2i214", "b2i215"]]
                 .to_markdown(index=False))
        fh.write("\n\n")
        fh.write("- All 6 co-occur with b2i214 = 4.\n")
        fh.write("- The ASUSE 2025 field instructions do not define 0 as a "
                 "valid year.\n")
        fh.write("- Hypothesis: these are legitimate 'not known' entries "
                 "where the enumerator entered 0 as a placeholder. "
                 "Classifying them as invalid for b2i215 is safe — the "
                 "respondent did not report a usable year. No row is "
                 "removed.\n\n")

        fh.write("## 5 · The 26 pre-1900 records (full listing)\n\n")
        pre = df[(df["b2i215"].notna()) & (df["b2i215"] > 0)
                  & (df["b2i215"] < 1900)].copy()
        pre = pre.sort_values("b2i215")
        fh.write(f"All {len(pre)} pre-1900 rows:\n\n")
        fh.write(pre[[*KEY, "b2i204", "b2i213", "b2i214", "b2i215"]]
                 .to_markdown(index=False))
        fh.write("\n\n")
        # Break down by plausible vs implausible
        plausible_pre1900 = pre[pre["b2i215"] >= 1700]
        implausible_pre1900 = pre[pre["b2i215"] < 1700]
        fh.write(f"- {len(plausible_pre1900)} values in [1700, 1899] — "
                 "potentially legitimate for long-running trusts, "
                 "cooperatives, societies, or educational institutions "
                 "(see Vol I guidance).\n")
        fh.write(f"- {len(implausible_pre1900)} values below 1700 — "
                 "likely data-entry errors (e.g., two-digit years like 20, "
                 "30, 35, that the enumerator intended as 2020 / 2030 / "
                 "but never completed).\n\n")

        fh.write("### Pre-1900 crossed with ownership_form & est. type\n\n")
        # Add ownership_form derivation on the fly
        own_map = {1: "PROPRIETARY", 2: "PROPRIETARY", 3: "PROPRIETARY",
                   4: "PARTNERSHIP_SAME_HOUSEHOLD",
                   5: "PARTNERSHIP_OTHER_HOUSEHOLDS",
                   6: "SHG", 7: "SOCIETY_TRUST_ASSOCIATION",
                   8: "COOPERATIVE", 9: "OTHER"}
        pre["ownership_form"] = pre["b2i204"].map(own_map)
        fh.write("Breakdown by ownership_form:\n\n")
        fh.write(pre["ownership_form"].value_counts(dropna=False)
                 .to_frame("count").to_markdown())
        fh.write("\n\n")
        fh.write("Breakdown by b2i213 (establishment type during reference "
                 "period):\n\n")
        fh.write(pre["b2i213"].value_counts(dropna=False)
                 .to_frame("count").to_markdown())
        fh.write("\n\n")

        fh.write("## 6 · The single 2026 record (full listing)\n\n")
        yr26 = df[df["b2i215"] == 2026]
        fh.write(yr26[[*KEY, "b2i204", "b2i213", "b2i214", "b2i215"]]
                 .to_markdown(index=False))
        fh.write("\n\n")
        fh.write("**Classification: INVALID.** The ASUSE 2025 survey period "
                 "is 1 Jan 2025 – 31 Dec 2025. A year of 2026 is outside "
                 "that window and cannot represent 'initial operation under "
                 "current owner at present location'.\n\n")

        fh.write("## 7 · Internal-consistency check (b2i214 × b2i215 year)\n\n")
        fh.write("Rule applied here:\n"
                 "- b2i214 = 1 (<1y) ⇒ age (2025 − b2i215) should be 0.\n"
                 "- b2i214 = 2 (1–3y) ⇒ age should be 1, 2, or 3.\n"
                 "- b2i214 = 3 (>3y) ⇒ age should be > 3.\n"
                 "- b2i214 = 4 (not known) ⇒ consistency is N/A.\n\n")
        cons = df["consistency"].value_counts(dropna=False)
        fh.write(pd.DataFrame({"consistency": cons.index.astype(str),
                                "count": cons.values,
                                "pct": (cons.values / len(df) * 100).round(3)})
                 .to_markdown(index=False))
        fh.write("\n\n")
        contradictions = df[df["consistency"] == "contradiction"]
        fh.write(f"- Contradictions: **{len(contradictions):,}** "
                 f"({len(contradictions) / len(df) * 100:.3f}%)\n\n")
        if len(contradictions):
            fh.write("Sample of 10 contradicting rows:\n\n")
            fh.write(contradictions.head(10)[
                [*KEY, "b2i204", "b2i213", "b2i214", "b2i215",
                 "age_if_valid"]
            ].to_markdown(index=False))
            fh.write("\n\n")

        fh.write("## 8 · Decisions (reflecting user guidance of "
                 "2026-11-07)\n\n")
        fh.write("- **b2i214**: ordinal categorical with explicit "
                 "NOT_KNOWN level for code 4. Code 4 is NOT numerically "
                 "higher than code 3.\n")
        fh.write("- **b2i215**: a year value is treated as VALID if "
                 "`1900 ≤ year ≤ 2025`. "
                 "`b2i215 = 2026` is INVALID (outside survey period). "
                 "`b2i215 = 0` is INVALID (not defined by Vol I). "
                 "`b2i215 < 1900` is suspicious — per-row inspection above "
                 "retains the record but flags it. "
                 "`b2i215` can be VALID even when b2i214 = 4; the two "
                 "items are independent.\n")
        fh.write("- **Derived feature** "
                 "`tenure_under_current_owner_at_location` = "
                 "`2025 - b2i215` **only when b2i215 is valid**. "
                 "NaN otherwise. **No max(0, …) clamp** — future-year "
                 "anomalies must stay visible as negatives or NaN, not "
                 "be hidden.\n")
        fh.write("- **No row is removed** from L2 at this stage.\n")
        fh.write("- **No value is replaced in-place** in raw data.\n")

    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()
