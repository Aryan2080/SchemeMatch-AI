"""Materialise the per-feature cleaning decision register.

Reads the master schema + Stage 2 lineage and writes a CSV where each row
is a proposed cleaning rule: source column, observed issue, treatment,
affected rows, effect on missingness.
"""
from __future__ import annotations
import csv, io, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

OUT = Path(r"D:/Unsupervised/reports/cleaning/stage_cleaning_decisions.csv")
OUT.parent.mkdir(parents=True, exist_ok=True)

rows = [
    # Structural NaN - preserved
    {"column": "b2i210", "observed_issue": "708,193 NaN by Vol II skip (asked only when b2i209==1)",
     "treatment": "preserve NaN; add derived parent applicability indicator b2i209_applicable",
     "affected_rows": 708193, "effect_on_missingness": "no change to b2i210 NaN; add new 0/1/NaN indicator"},
    {"column": "b2i228-b2i233", "observed_issue": "412,748 structural NaN + 3,021 applicable-but-unanswered",
     "treatment": "preserve NaN; add derived has_registration_type_response boolean",
     "affected_rows": 415769, "effect_on_missingness": "unchanged on b2i228-233; add new disambiguating indicator"},
    {"column": "b2i221", "observed_issue": "712,454 NaN (asked only when b2i220==1; 197 exporters)",
     "treatment": "preserve NaN; keep for specialist export analysis",
     "affected_rows": 712454, "effect_on_missingness": "unchanged"},
    {"column": "b2i225, b2i226", "observed_issue": "structural NaN for establishments with no problems reported",
     "treatment": "preserve NaN", "affected_rows": "varies", "effect_on_missingness": "unchanged"},
    # Invalid year treatment (already done in Stage 2.0)
    {"column": "b2i215", "observed_issue": "33 invalid (26 pre-1900 + 1 post-2025 + 6 zero) + 2,135 NaN",
     "treatment": "Stage 2.0 D3 decision already applied: derived tenure is NaN; b2i215_invalid_year_flag records reason",
     "affected_rows": 2168, "effect_on_missingness": "no change"},
    # NIC codes - clean
    {"column": "b2i202a", "observed_issue": "none - all 712,651 codes in official NIC-2008 2-digit range",
     "treatment": "no change", "affected_rows": 0, "effect_on_missingness": "n/a"},
    # Boolean fields
    {"column": "b2i201, 209, 213, 219, 220, 222, 223, 227",
     "observed_issue": "all values in {1, 2}; no stray codes",
     "treatment": "no change", "affected_rows": 0, "effect_on_missingness": "n/a"},
    # Operational numerics
    {"column": "b2i217", "observed_issue": "all 712,651 values in [1, 12]",
     "treatment": "no change", "affected_rows": 0, "effect_on_missingness": "n/a"},
    {"column": "b2i218", "observed_issue": "all 712,651 values in [0, 24]",
     "treatment": "no change", "affected_rows": 0, "effect_on_missingness": "n/a"},
    {"column": "b2i214", "observed_issue": "values in {1, 2, 3, 4} as expected",
     "treatment": "no change", "affected_rows": 0, "effect_on_missingness": "n/a"},
    # Monetary outliers - preserve per Rule 8
    {"column": "opex_total_rs", "observed_issue": "max = 305,617,581 Rs (p99.9 = 3M); heavy right tail",
     "treatment": "preserve per Rule 8; RobustScaler handles the tail downstream",
     "affected_rows": "all 694,236 reporters", "effect_on_missingness": "unchanged"},
    {"column": "receipts_component_sum_rs", "observed_issue": "max = 204,149,333,435 Rs (single row; worth domain review)",
     "treatment": "preserve per Rule 8; flag the single 204-billion-Rs row for domain review but do NOT clip",
     "affected_rows": 1, "effect_on_missingness": "unchanged"},
    {"column": "gross_value_added_market_rs", "observed_issue": "280 negative values (losses, median -1,797 Rs)",
     "treatment": "preserve per Rule 8; add derived has_negative_gva boolean flag",
     "affected_rows": 280, "effect_on_missingness": "unchanged; add new 0/1 flag"},
    {"column": "fixed_assets_net_additions_owned_rs", "observed_issue": "13 negative values (disposals, median -2,000 Rs)",
     "treatment": "preserve per Rule 8", "affected_rows": 13, "effect_on_missingness": "unchanged"},
    {"column": "fixed_assets_owned_market_value_rs", "observed_issue": "max = 9,808,949,690 Rs",
     "treatment": "preserve per Rule 8", "affected_rows": "all 699,189 reporters", "effect_on_missingness": "unchanged"},
    {"column": "employment_total_headcount", "observed_issue": "max = 2,111 (unusually large for unincorporated sector)",
     "treatment": "preserve; domain-review tag optional", "affected_rows": "all 712,651", "effect_on_missingness": "unchanged"},
    # Zero distributions
    {"column": "receipts_component_sum_rs", "observed_issue": "36,796 rows with value 0",
     "treatment": "preserve; log1p(0) = 0 downstream; add has_zero_receipts flag for cohort analysis",
     "affected_rows": 36796, "effect_on_missingness": "unchanged; add new 0/1 flag"},
    # Loss-makers
    {"column": "(derived) receipts_lt_opex", "observed_issue": "37,538 reporters (5.4%) have receipts < opex",
     "treatment": "add derived receipts_lt_opex boolean flag (consistent with negative GVA)",
     "affected_rows": 37538, "effect_on_missingness": "n/a (new feature)"},
    # 100% NaN columns -> drop from cleaned profile
    {"column": "loans_advanced_total_rs", "observed_issue": "100% NaN (Block 11.1 empty in raw source)",
     "treatment": "drop from cleaned Enterprise Profiles",
     "affected_rows": 712651, "effect_on_missingness": "column removed"},
    {"column": "loans_advanced_from_1129, loans_advanced_from_components, loans_advanced_interest_total_rs",
     "observed_issue": "100% NaN (same source gap)",
     "treatment": "drop from cleaned Enterprise Profiles",
     "affected_rows": 712651, "effect_on_missingness": "columns removed"},
    {"column": "pct_receipts_761..764", "observed_issue": "100% NaN in the Phase-2 extraction",
     "treatment": "drop from cleaned Enterprise Profiles (already dropped in v1); keep raw b7 pct_block7_* columns in master only",
     "affected_rows": 712651, "effect_on_missingness": "columns removed"},
    # Near-empty columns - keep but flag
    {"column": "pct_block7_763", "observed_issue": "99.99% NaN; only 91 reporters",
     "treatment": "keep in cleaned profile (specialist audit); do not include in general clustering matrix",
     "affected_rows": 712560, "effect_on_missingness": "unchanged"},
    {"column": "net_value_added_non_market_rs", "observed_issue": "99.37% NaN; 4,474 non-market reporters",
     "treatment": "keep in cleaned profile; specialist non-market analysis only",
     "affected_rows": 708177, "effect_on_missingness": "unchanged"},
    {"column": "fixed_assets_land_net_additions_rs", "observed_issue": "99.14% NaN; 6,140 reporters (LOW_COVERAGE_REVIEW)",
     "treatment": "keep in cleaned profile; specialist use only",
     "affected_rows": 706511, "effect_on_missingness": "unchanged"},
    # Parent-child skip clean
    {"column": "parent-child skip audits", "observed_issue": "0 not-applicable-but-present anomalies across all verified relations",
     "treatment": "no cleaning", "affected_rows": 0, "effect_on_missingness": "n/a"},
    # Financial invariants
    {"column": "GVA, NVA, 1019, 1119, 939, 789 invariants",
     "observed_issue": "100% exact match across all reporters; max discrepancy 0 Rs",
     "treatment": "no cleaning", "affected_rows": 0, "effect_on_missingness": "n/a"},
    # Sensitive attributes
    {"column": "b2i204, b2i205, b2i206, b2i207",
     "observed_issue": "sensitive attributes (gender, education, training, social group)",
     "treatment": "exclude from cleaned Enterprise Profiles (unchanged from v1); preserved only in canonical master for later fairness analysis",
     "affected_rows": 712651, "effect_on_missingness": "already excluded in v1"},
    # Rule 9: survey weight mlt
    {"column": "mlt", "observed_issue": "survey multiplier; NOT a clustering feature",
     "treatment": "keep in cleaned profile as metadata; exclude from any clustering matrix",
     "affected_rows": 712651, "effect_on_missingness": "n/a"},
]

with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows: w.writerow(r)

print(f"wrote {OUT}: {len(rows)} rows")

# Summary by action
from collections import Counter
cnt = Counter()
for r in rows:
    t = r["treatment"].split(";")[0].strip()
    if "preserve" in t.lower(): cnt["preserve"] += 1
    elif "drop" in t.lower(): cnt["drop"] += 1
    elif "add derived" in t.lower(): cnt["add derived"] += 1
    elif "no change" in t.lower() or "no cleaning" in t.lower(): cnt["no change"] += 1
    else: cnt["other"] += 1
for k, v in cnt.most_common():
    print(f"  {k}: {v}")
