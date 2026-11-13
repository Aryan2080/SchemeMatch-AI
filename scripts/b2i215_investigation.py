"""b2i215 (year of initial operation) validation.

Scope:
- Value counts of b2i215 at the L2 level.
- Flag 0, 2026, out-of-range and NaN values.
- Cross-tab b2i214 (duration-of-operation code 1..4) vs b2i215 buckets.
- Save representative rows per suspicious value.

No raw CSV is modified. The investigation reads only the columns it needs.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch import config  # noqa: E402
from schememmatch.io_utils import read_csv_safe, resolve_raw_path  # noqa: E402

KEY = list(config.COMPOSITE_KEY)
NEEDED = KEY + ["b2i214", "b2i215"]
SURVEY_YEAR = 2025
PLAUSIBLE_MIN = 1900
PLAUSIBLE_MAX = SURVEY_YEAR  # survey conducted during 2025


def classify_year(y) -> str:
    if pd.isna(y):
        return "NaN"
    yv = int(y)
    if yv == 0:
        return "0 (invalid)"
    if yv == 2026:
        return "2026 (post-survey)"
    if yv < PLAUSIBLE_MIN:
        return f"pre-{PLAUSIBLE_MIN}"
    if yv > PLAUSIBLE_MAX and yv != 2026:
        return f"{PLAUSIBLE_MIN}-{PLAUSIBLE_MAX} overflow"
    return "plausible"


def main() -> None:
    config.ensure_directories()
    df = read_csv_safe(resolve_raw_path("asuseL2"), usecols=NEEDED)
    df["year_bucket"] = df["b2i215"].apply(classify_year)

    out_md = config.AUDIT_DIR / "b2i215_investigation.md"
    with out_md.open("w", encoding="utf-8") as fh:
        fh.write("# b2i215 — Year of initial operation (under current owner "
                 "at present location) — validation\n\n")
        fh.write("## Value frequencies (top 25)\n\n")
        vc = df["b2i215"].value_counts(dropna=False).head(25)
        fh.write(pd.DataFrame({"year": vc.index.astype(str),
                               "count": vc.values,
                               "pct": (vc.values / len(df) * 100).round(3)})
                 .to_markdown(index=False))
        fh.write("\n\n")

        fh.write("## Bucketed classification\n\n")
        bc = df["year_bucket"].value_counts()
        fh.write(pd.DataFrame({"bucket": bc.index,
                               "count": bc.values,
                               "pct": (bc.values / len(df) * 100).round(3)})
                 .to_markdown(index=False))
        fh.write("\n\n")

        fh.write("## Suspicious rows — representative samples\n\n")
        for bucket in ["0 (invalid)", "2026 (post-survey)", "NaN",
                       f"pre-{PLAUSIBLE_MIN}",
                       f"{PLAUSIBLE_MIN}-{PLAUSIBLE_MAX} overflow"]:
            sub = df[df["year_bucket"] == bucket]
            if sub.empty:
                fh.write(f"### {bucket} — none\n\n")
                continue
            fh.write(f"### {bucket} — {len(sub):,} rows (sample up to 10)\n\n")
            fh.write(sub.head(10).to_markdown(index=False))
            fh.write("\n\n")

        fh.write("## Cross-tab: b2i214 (duration-of-operation code) × b2i215 "
                 "bucket\n\n")
        fh.write("Field instructions: b2i214 codes are 1 = <1 yr, 2 = 1–3 yr, "
                 "3 = >3 yr, 4 = Not known. b2i215 is a 4-digit year; "
                 "'1 = <1 yr' should correspond to b2i215 ≈ 2025.\n\n")
        ct = pd.crosstab(df["b2i214"], df["year_bucket"], dropna=False,
                          margins=True, margins_name="TOTAL")
        fh.write(ct.to_markdown())
        fh.write("\n\n")

        fh.write("## Diagnostic check — do zero-year rows cluster at b2i214 = "
                 "4 (Not known)?\n\n")
        zero = df[df["b2i215"] == 0]
        if len(zero):
            d = zero["b2i214"].value_counts(dropna=False)
            fh.write(pd.DataFrame({"b2i214": d.index.astype(str),
                                    "count": d.values,
                                    "pct_within_zero":
                                       (d.values / len(zero) * 100).round(2)})
                     .to_markdown(index=False))
            fh.write("\n\n")
        else:
            fh.write("No rows with b2i215 == 0.\n\n")

        fh.write("## Diagnostic check — do 2026 rows cluster at b2i214 = 1 "
                 "(<1 yr)?\n\n")
        yr26 = df[df["b2i215"] == 2026]
        if len(yr26):
            d = yr26["b2i214"].value_counts(dropna=False)
            fh.write(pd.DataFrame({"b2i214": d.index.astype(str),
                                    "count": d.values,
                                    "pct_within_2026":
                                        (d.values / len(yr26) * 100).round(2)})
                     .to_markdown(index=False))
            fh.write("\n\n")

        fh.write("## Treatment recommendations (NOT applied — awaiting "
                 "review)\n\n")
        fh.write("- **b2i214**: re-type as ordered categorical with explicit "
                 "`NOT_KNOWN` level for code 4. Do NOT map to a continuous "
                 "duration.\n")
        fh.write("- **b2i215 == 0**: inspect whether these rows have b2i214 "
                 "in {1, 2, 3} (which would make 0 unambiguously invalid) or "
                 "cluster at b2i214 = 4 (which would suggest a legitimate "
                 "'not known' entry mis-coded as 0). See cross-tab above.\n")
        fh.write("- **b2i215 == 2026**: likely represents establishments that "
                 "started in 2026 (early-year fieldwork contamination) OR "
                 "survey-period boundary cases. Do not silently drop. "
                 "Represent as either the reference year 2025 or keep as-is "
                 "with a flag — decision deferred.\n")
        fh.write("- **tenure_under_current_owner_at_location (derived)**: "
                 "proposed formula `max(SURVEY_YEAR - b2i215, 0)` with "
                 "`SURVEY_YEAR = 2025`, BUT only when the value passes "
                 "validation. Rows failing validation produce NaN, not "
                 "zero. Name reflects the questionnaire wording: it is NOT "
                 "general business age.\n")

    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()
