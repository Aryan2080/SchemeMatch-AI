"""Stage 4A - Feature inventory builder.

For each of the 200 columns in the Stage 2.2 canonical master, produce:
  - name, arrow dtype, source_layer, source_item, unit, role, missing%,
    n_unique (sampled), eligibility, recommended treatment.

Writes `reports/feature_selection/feature_inventory.csv`.

Classification is driven by (1) column naming conventions established by the
aggregation modules and (2) explicit lookup tables for raw L2/L3 variables.
It is NOT derived from pandas dtype guessing alone (per authorization S4A).
"""
from __future__ import annotations
import csv
import gc
import io
import os
import sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

MASTER = Path(r"D:/Unsupervised/data/processed/master_establishment.parquet")
OUT = Path(r"D:/Unsupervised/reports/feature_selection/feature_inventory.csv")
OUT.parent.mkdir(exist_ok=True, parents=True)
L2_ROW_COUNT = 712_651

# ---------------------------------------------------------------------------
# Lookup tables — definitive per Vol II / Stage 2.* lineage documentation
# ---------------------------------------------------------------------------
COMPOSITE_KEY = {"fsu", "segno", "sss", "estno"}
ADMIN_CODES = {"sch", "sec", "nssreg", "dist", "strm", "sstrm",
                "subrnd", "sro", "level"}
SURVEY_WEIGHT = {"mlt"}

# L2 raw items with special semantic treatment (verified in Stage 3)
L2_SENSITIVE = {
    "b2i204": ("sensitive - gender embedded (ownership codes 1-3)", "nominal_sensitive"),
    "b2i207": ("sensitive - social group (ST/SC/OBC/Others)", "nominal_sensitive"),
    "b2i205": ("borderline - education of proprietor", "ordinal_sensitive_borderline"),
    "b2i206": ("borderline - technical/vocational training yes/no", "binary_sensitive_borderline"),
}

L2_CATEGORICAL_CODES = {
    # Nominal codes (NIC, ownership, location, structural)
    "b2i201":  ("mixed-activity flag (1/2)",               "binary_categorical"),
    "b2i202a": ("NIC 2-digit major activity code",          "nominal_categorical"),
    "b2i202b": ("NIC 5-digit major activity code",          "nominal_high_cardinality"),
    "b2i203a": ("NIC 2-digit principal minor activity",     "nominal_categorical"),
    "b2i203b": ("NIC 5-digit principal minor activity",     "nominal_high_cardinality"),
    "b2i204":  ("ownership code (gender embedded)",         "nominal_sensitive"),
    "b2i205":  ("education of proprietor (1-6)",            "ordinal_sensitive_borderline"),
    "b2i206":  ("technical/vocational training (1/2)",      "binary_sensitive_borderline"),
    "b2i207":  ("social group (1-4, 9)",                    "nominal_sensitive"),
    "b2i208":  ("count of other economic activities",       "numeric_discrete"),
    "b2i209":  ("non-profit institution (1-3)",             "nominal_categorical"),
    "b2i210":  ("NPISH flag (1/2)",                         "binary_categorical"),
    "b2i211":  ("account type (1/2/3)",                     "nominal_categorical"),
    "b2i212":  ("location of establishment (1-6)",          "nominal_categorical"),
    "b2i213":  ("establishment type (hired-worker=1/own-account=2)", "binary_categorical"),
    "b2i214":  ("years of operation (1-4)",                 "ordinal_categorical"),
    "b2i215":  ("year of initial operation (calendar year)","numeric_discrete"),
    "b2i216":  ("nature of operation (1/2/3)",              "nominal_categorical"),
    "b2i217":  ("months operated last 365 days",            "numeric_discrete"),
    "b2i218":  ("hours operated per day",                   "numeric_discrete"),
    "b2i219":  ("audited books maintained (1/2)",           "binary_categorical"),
    "b2i220":  ("exporting unit (1/2)",                     "binary_categorical"),
    "b2i221":  ("export method (1/2)",                      "nominal_categorical"),
    "b2i222":  ("internet use flag for ICT (1/2)",          "binary_categorical"),
    "b2i223":  ("web presence flag (1/2)",                  "binary_categorical"),
    "b2c224":  ("state/UT code",                            "nominal_categorical"),
    "b2i225":  ("problem faced code 1",                     "nominal_categorical"),
    "b2i226":  ("problem faced code 2",                     "nominal_categorical"),
    "b2i227":  ("perception of future prospects",           "ordinal_categorical"),
    "b2i228":  ("government scheme assistance (1/2)",       "binary_categorical"),
    "b2i229":  ("MSME registration status",                 "nominal_categorical"),
    "b2i230":  ("registration under GST (1/2)",             "binary_categorical"),
    "b2i231":  ("contract employment code",                 "nominal_categorical"),
    "b2i232":  ("source-of-labour code",                    "nominal_categorical"),
    "b2i233":  ("workforce training code",                  "nominal_categorical"),
    "b2i234":  ("registration/license 1",                   "nominal_categorical"),
    "b2i235":  ("registration/license 2",                   "nominal_categorical"),
    "b2c236":  ("registration/license 3",                   "nominal_categorical"),
    "b2i237":  ("registration/license 4",                   "nominal_categorical"),
    "b2c238":  ("registration/license 5",                   "nominal_categorical"),
    "b2i239":  ("major-receipts type code",                 "nominal_categorical"),
    "b2i240":  ("type-of-contract 1",                       "nominal_categorical"),
    "b2i241":  ("type-of-contract 2",                       "nominal_categorical"),
    "b2i242":  ("unit of measure / value flag",             "nominal_categorical"),
    "b2i243":  ("item code for quantity reporting",         "nominal_categorical"),
    "b2i244":  ("working-condition code",                   "nominal_categorical"),
}

# L2 part 2.1/2.2/2.3 activity flags — Vol II Block 2.1 (p.20)
L2_ACTIVITY_FLAGS = {
    "b2pt1i251": ("activity 251 flag (mfg/non-captive power)", "binary_categorical"),
    "b2pt1i252": ("activity 252 flag (trading)",               "binary_categorical"),
    "b2pt1i253": ("activity 253 flag (transport/travel)",      "binary_categorical"),
    "b2pt1i254": ("activity 254 flag (warehousing)",           "binary_categorical"),
    "b2pt1i255": ("activity 255 flag (postal/courier)",        "binary_categorical"),
    "b2pt1i256": ("activity 256 flag (accommodation/food)",    "binary_categorical"),
    "b2pt1i257": ("activity 257 flag (ICT activities)",        "binary_categorical"),
    "b2pt1i258": ("activity 258 flag (financial)",             "binary_categorical"),
    "b2pt1i259": ("activity 259 flag (real estate)",           "binary_categorical"),
    "b2pt1i260": ("activity 260 flag (prof services)",         "binary_categorical"),
    "b2pt1i261": ("activity 261 flag (education)",             "binary_categorical"),
    "b2pt1i262": ("activity 262 flag (health/social)",         "binary_categorical"),
    "b2pt1i263": ("activity 263 flag (personal services)",     "binary_categorical"),
    "b2pt1i264": ("activity 264 flag (other activities)",      "binary_categorical"),
    "b2pt2i265": ("part 2.2 code 265",                         "nominal_categorical"),
    "b2pt2i266": ("part 2.2 code 266",                         "nominal_categorical"),
    "b2pt2i267": ("part 2.2 code 267",                         "nominal_categorical"),
    "b2pt3c271": ("part 2.3 code 271",                         "nominal_categorical"),
    "b2pt3c272": ("part 2.3 code 272",                         "nominal_categorical"),
    "b2pt3i273": ("part 2.3 code 273",                         "nominal_categorical"),
}

# L3 reference-period (Vol II Block 2.1 continued; also activity reference periods)
L3_FEATURES_HINT = "L3 reference-period or secondary-block features; see Stage 2 dictionary"

# Classification by column-name prefix for derived aggregate features
NUMERIC_PREFIXES = (
    "opex_", "receipts_", "other_receipts_", "grants_", "pct_receipts_",
    "pct_block7_", "output_", "intermediate_consumption_",
    "gross_value_added_", "net_value_added_", "total_output_",
    "taxes_on_production", "emoluments_", "subtotal_non_market_",
    "employment_", "compensation_", "fixed_assets_", "outstanding_loan_",
    "loans_advanced_", "loans_source_count", "tenure_",
)
AUDIT_SUFFIXES = (
    "_from_1019", "_from_components", "_from_789", "_from_939",
    "_from_1129", "_crosscheck_rs", "_record_count",
    "_distinct_items_count", "_distinct_categories",
    "employment_total_from_", "compensation_total_from_",
)
RECORD_PRESENCE_PREFIXES = ("l5_record", "l6_record", "l7_record", "l8_record",
                              "l9_record", "l10_record", "l11_record",
                              "l12_record", "l15_record")

# ICT nullable booleans (L15)
ICT_PREFIX = "ict_"


def _classify(name: str) -> tuple[str, str, str, str, str]:
    """Return (source_layer, source_item, unit, role, eligibility).

    role ∈ {
      "composite_key", "admin_code", "survey_weight",
      "derived_binary", "derived_ordinal",
      "numeric_continuous_rs", "numeric_discrete",
      "nominal_categorical", "ordinal_categorical",
      "binary_categorical", "nominal_sensitive",
      "ordinal_sensitive_borderline", "binary_sensitive_borderline",
      "nominal_high_cardinality",
      "audit_only", "record_presence",
    }
    """
    if name in COMPOSITE_KEY:
        return ("identifier", "composite_key", "n/a", "composite_key", "EXCLUDE")
    if name in ADMIN_CODES:
        return ("survey_design", name, "code", "admin_code", "EXCLUDE")
    if name in SURVEY_WEIGHT:
        return ("survey_design", "mlt", "weight", "survey_weight", "EXCLUDE")

    # L2 derived (Stage 2.0 introduced these)
    if name == "ownership_form":
        return ("L2_derived", "derived from b2i204", "category",
                "derived_ordinal", "INCLUDE")
    if name == "is_exporter":
        return ("L2_derived", "derived from b2i220", "boolean",
                "derived_binary", "INCLUDE")
    if name == "tenure_under_current_owner_at_location":
        return ("L2_derived", "derived from b2i215 (SURVEY_YEAR - year)",
                "years", "numeric_continuous", "INCLUDE_WITH_TRANSFORMATION")
    if name == "b2i215_invalid_year_flag":
        return ("L2_derived", "audit flag for tenure", "category",
                "audit_only", "EXCLUDE")

    # L2 raw known items (sensitive + categorical)
    if name in L2_CATEGORICAL_CODES:
        desc, role = L2_CATEGORICAL_CODES[name]
        elig = ("EXCLUDE" if role in ("nominal_sensitive",
                                         "ordinal_sensitive_borderline",
                                         "binary_sensitive_borderline")
                else "REVIEW")
        return ("L2_base", name, "code", role, elig)
    if name in L2_ACTIVITY_FLAGS:
        desc, role = L2_ACTIVITY_FLAGS[name]
        return ("L2_base", name, "code", role, "REVIEW")

    # Pure numeric L2 (b2pt* value cols, etc.)  — fallback if not in dict
    if name.startswith("b2"):
        return ("L2_base", name, "unknown", "numeric_or_categorical_unverified",
                "REVIEW")

    # Record-presence
    if any(name.startswith(p) for p in RECORD_PRESENCE_PREFIXES):
        return ("audit", name, "boolean", "record_presence", "EXCLUDE")

    # Audit-only (_from_*, _crosscheck, _record_count, _distinct_*)
    if any(name.endswith(s) for s in AUDIT_SUFFIXES) or "_crosscheck_" in name \
            or name.endswith("_distinct_items_count") \
            or name.endswith("_distinct_categories"):
        return ("audit", name, "same as parent", "audit_only", "EXCLUDE")
    if name.startswith("employment_total_from_") \
            or name.startswith("compensation_total_from_") \
            or name.startswith("fixed_assets_owned_market_value_rs_from_") \
            or name.startswith("fixed_assets_hired_market_value_rs_from_") \
            or name.startswith("outstanding_loan_total_from_") \
            or name.startswith("loans_advanced_from_"):
        return ("audit", name, "Rs", "audit_only", "EXCLUDE")

    # ICT (L15) nullable boolean
    if name.startswith(ICT_PREFIX):
        return ("L15_agg", name, "boolean", "derived_binary", "INCLUDE")

    # L8 GVA/NVA
    if name in ("gross_value_added_market_rs", "net_value_added_non_market_rs"):
        return ("L8_agg", name, "Rs", "numeric_continuous_rs", "INCLUDE_WITH_TRANSFORMATION")
    if name in ("output_market_rs", "intermediate_consumption_market_rs",
                 "emoluments_non_market_rs",
                 "intermediate_consumption_non_market_rs",
                 "subtotal_non_market_rs", "total_output_value_rs",
                 "taxes_on_production_rs"):
        return ("L8_agg", name, "Rs", "numeric_continuous_rs", "REVIEW")
    if name.startswith("pct_block7_"):
        return ("L8_agg", name, "percent", "numeric_continuous", "REVIEW")

    # L5 opex
    if name.startswith("opex_"):
        return ("L5_agg", name, "Rs", "numeric_continuous_rs",
                "INCLUDE_WITH_TRANSFORMATION")

    # L6 receipts
    if name == "receipts_component_sum_rs":
        return ("L6_agg", name, "Rs", "numeric_continuous_rs",
                "INCLUDE_WITH_TRANSFORMATION")

    # L7 other receipts
    if name == "other_receipts_component_sum_rs" or \
       name == "grants_donations_component_sum_rs":
        return ("L7_agg", name, "Rs", "numeric_continuous_rs",
                "INCLUDE_WITH_TRANSFORMATION")
    if name.startswith("pct_receipts_"):
        return ("L7_agg", name, "percent", "numeric_continuous", "REVIEW")

    # L9 employment
    if name == "employment_total_headcount":
        return ("L9_agg", name, "count", "numeric_discrete",
                "INCLUDE_WITH_TRANSFORMATION")
    if name.startswith("employment_") and not name.endswith("_count"):
        return ("L9_agg", name, "count", "numeric_discrete", "REVIEW")
    if name.startswith("employment_") and name.endswith("_count"):
        return ("L9_agg", name, "count", "numeric_discrete", "REVIEW")

    # L10 compensation
    if name == "compensation_total_rs":
        return ("L10_agg", name, "Rs", "numeric_continuous_rs",
                "INCLUDE_WITH_TRANSFORMATION")
    if name.startswith("compensation_"):
        return ("L10_agg", name, "Rs", "numeric_continuous_rs", "REVIEW")

    # L11 fixed assets (Stage 2.2)
    if name == "fixed_assets_owned_market_value_rs":
        return ("L11_agg", name, "Rs", "numeric_continuous_rs",
                "INCLUDE_WITH_TRANSFORMATION")
    if name == "fixed_assets_hired_market_value_rs":
        return ("L11_agg", name, "Rs", "numeric_continuous_rs",
                "INCLUDE_WITH_TRANSFORMATION")
    if name == "fixed_assets_net_additions_owned_rs":
        return ("L11_agg", name, "Rs (signed)", "numeric_continuous_rs_signed",
                "INCLUDE_WITH_TRANSFORMATION")
    if name == "fixed_assets_rent_payable_hired_rs":
        return ("L11_agg", name, "Rs", "numeric_continuous_rs",
                "INCLUDE_WITH_TRANSFORMATION")
    if name == "fixed_assets_land_net_additions_rs":
        return ("L11_agg", name, "Rs", "numeric_continuous_rs",
                "REVIEW")  # LOW_COVERAGE_REVIEW per Stage 2.2 classification
    if name.startswith("fixed_assets_land_"):
        return ("L11_agg", name, "Rs", "numeric_continuous_rs", "REVIEW")

    # L12 loans
    if name == "outstanding_loan_total_rs":
        return ("L12_agg", name, "Rs", "numeric_continuous_rs",
                "INCLUDE_WITH_TRANSFORMATION")
    if name == "outstanding_loan_interest_total_rs":
        return ("L12_agg", name, "Rs", "numeric_continuous_rs", "REVIEW")
    if name == "loans_source_count":
        return ("L12_agg", name, "count", "numeric_discrete", "REVIEW")
    if name == "loans_collateral_free_or_subsidized_any":
        return ("L12_agg", name, "boolean", "derived_binary", "REVIEW")
    if name.startswith("loans_advanced_"):
        return ("L12_agg", name, "Rs", "numeric_continuous_rs",
                "EXCLUDE")  # all-null due to source-data gap

    # L3 base (reference-period and secondary block features)
    if name.startswith("b2pt"):
        return ("L3_base", name, "varies", "nominal_or_numeric_unverified",
                "REVIEW")

    return ("unknown", name, "unknown", "unknown", "REVIEW")


# ---------------------------------------------------------------------------
# Compute stats per column (streaming, column-at-a-time)
# ---------------------------------------------------------------------------
schema = pq.read_schema(MASTER)
rows: list[dict] = []
for i, col_name in enumerate(schema.names, 1):
    if i % 20 == 0 or i == len(schema.names):
        print(f"  [{i}/{len(schema.names)}] {col_name}")
    source_layer, source_item, unit, role, elig = _classify(col_name)
    t = pq.read_table(MASTER, columns=[col_name])
    col = t.column(col_name)
    arrow_dtype = str(col.type)
    n_null = col.null_count
    pct_missing = round(100.0 * n_null / L2_ROW_COUNT, 4)

    # unique count — sampled to save memory for high-cardinality numeric cols
    # For categoricals/bools, compute exactly
    if arrow_dtype in ("bool", "string") or role.startswith(("nominal", "binary",
                                                               "ordinal",
                                                               "derived_binary",
                                                               "derived_ordinal",
                                                               "record_presence")):
        try:
            n_unique = len(col.unique().to_pylist())
        except Exception:
            n_unique = -1
    else:
        # For numeric, sample 50k rows
        try:
            n_sample = min(50_000, col.length() - n_null)
            if n_sample > 0:
                nonnull = col.drop_null()
                import random
                random.seed(42)
                idxs = sorted(random.sample(range(nonnull.length()), n_sample))
                sample = nonnull.take(idxs)
                n_unique = len(set(sample.to_pylist()))
            else:
                n_unique = 0
        except Exception:
            n_unique = -1
    del t, col; gc.collect()

    treatment = {
        "EXCLUDE": "exclude from clustering candidate matrix",
        "INCLUDE": "include as-is",
        "INCLUDE_WITH_TRANSFORMATION": (
            "include after transformation (log1p for Rs non-negative; "
            "signed log for net additions; scale after group-wise fit)"),
        "REVIEW": "requires user decision on inclusion",
    }[elig]

    rows.append({
        "column":        col_name,
        "arrow_dtype":   arrow_dtype,
        "source_layer":  source_layer,
        "source_item":   source_item,
        "unit":          unit,
        "role":          role,
        "n_missing":     n_null,
        "pct_missing":   pct_missing,
        "n_present":     L2_ROW_COUNT - n_null,
        "n_unique_approx": n_unique,
        "eligibility":   elig,
        "recommended_treatment": treatment,
    })

# Write CSV
with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow(r)
print(f"\nwrote {OUT}: {len(rows)} rows")

# Quick summary
from collections import Counter
print("\nEligibility distribution:")
for elig, n in Counter(r["eligibility"] for r in rows).most_common():
    print(f"  {elig}: {n}")
print("\nRole distribution:")
for role, n in Counter(r["role"] for r in rows).most_common():
    print(f"  {role}: {n}")
