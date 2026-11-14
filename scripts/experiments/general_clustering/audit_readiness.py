"""Stage 0 — General Clustering Readiness audit.

Read-only. No matrix generation. No model fitting.

Reads:
- data/processed/master_establishment.parquet (canonical L2)
- data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet (87-col candidate)
- data/processed/final_outputs/feature_manifest_v1.csv

Writes 8 CSVs under reports/general_clustering/readiness/:
- core3_feature_manifest.csv
- core6_feature_manifest.csv
- core3_core6_cohort_reconciliation.csv
- feature_missingness_summary.csv
- feature_distribution_summary.csv
- feature_exclusion_audit.csv
- mixed_data_feature_candidates.csv
- population_scope_reconciliation.csv
"""
from __future__ import annotations
import csv, hashlib, io, json, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from schememmatch.nic_sections import nic_division_to_section

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
CANDIDATE = ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet"
FEATURE_MANIFEST = ROOT / "data/processed/final_outputs/feature_manifest_v1.csv"
CLEANED = ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet"
PROFILES = ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet"
OUT = ROOT / "reports/general_clustering/readiness"
OUT.mkdir(parents=True, exist_ok=True)

MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    return h.hexdigest()


def _to_py(obj):
    if isinstance(obj, dict): return {k: _to_py(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [_to_py(v) for v in obj]
    if isinstance(obj, np.bool_): return bool(obj)
    if isinstance(obj, np.integer): return int(obj)
    if isinstance(obj, np.floating): return float(obj)
    if isinstance(obj, np.ndarray): return obj.tolist()
    return obj


assert _sha256(MASTER) == MASTER_SHA, f"canonical master SHA mismatch"
print(f"canonical master SHA verified ({MASTER_SHA[:16]}...)")

# -----------------------------------------------------------------------------
# CORE_3 and CORE_6 feature identities (verbatim from approved assessment docs)
# -----------------------------------------------------------------------------
CORE_3 = [
    "receipts_component_sum_rs",
    "employment_total_headcount",
    "tenure_under_current_owner_at_location",
]
CORE_6_ADDED = [
    "opex_total_rs",
    "gross_value_added_market_rs",
    "fixed_assets_owned_market_value_rs",
]
CORE_6 = CORE_3 + CORE_6_ADDED
assert len(CORE_6) == 6

# -----------------------------------------------------------------------------
# Load master slice: CORE_6 columns + minimal metadata
# -----------------------------------------------------------------------------
NEED = (["fsu", "segno", "sss", "estno", "mlt",
         "ownership_form", "b2i202a", "b2i209"]
        + CORE_6)
print(f"\nloading master slice ({len(NEED)} cols) ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == 712_651

m["nic_section"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
m["is_shg"] = (m["ownership_form"] == "SHG").astype(bool)
# Non-market indicator: per Vol II, market GVA (gross_value_added_market_rs) is
# defined only for market establishments; it is NaN by construction for the
# non-market cohort. This is the canonical proxy and gives 4,474 non-market rows.
m["is_non_market"] = m["gross_value_added_market_rs"].isna()

# -----------------------------------------------------------------------------
# PART 3 — CORE_3 FEATURE MANIFEST
# -----------------------------------------------------------------------------
print("\n=== CORE_3 feature manifest ===")
core3_rows = []
for i, feat in enumerate(CORE_3, start=1):
    x = pd.to_numeric(m[feat], errors="coerce")
    nn = x.dropna()
    row = {
        "position": i,
        "feature": feat,
        "business_meaning": {
            "receipts_component_sum_rs": "Total market receipts (Rs); row-sum of L6 items 781-785",
            "employment_total_headcount": "Total workers employed at the establishment (count)",
            "tenure_under_current_owner_at_location": "Years under current owner at present location (derived; NEVER enterprise age)",
        }[feat],
        "survey_source": {
            "receipts_component_sum_rs": "L6 Block 5 (b5c4) summed across items 781-785",
            "employment_total_headcount": "L9 Block 8, b8c9 at item 789 with fallback Σ 781-785",
            "tenure_under_current_owner_at_location": "Derived from L2 b2i215 (year of initial operation under current owner at present location); formula 2025 - b2i215 where 1900 ≤ b2i215 ≤ 2025",
        }[feat],
        "dtype": str(m[feat].dtype),
        "n_total": int(len(m)),
        "n_non_null": int(nn.size),
        "n_null": int(x.isna().sum()),
        "pct_non_null": round(100.0 * nn.size / len(m), 4),
        "min": round(float(nn.min()), 4) if nn.size else "",
        "q25": round(float(nn.quantile(0.25)), 4) if nn.size else "",
        "median": round(float(nn.median()), 4) if nn.size else "",
        "q75": round(float(nn.quantile(0.75)), 4) if nn.size else "",
        "max": round(float(nn.max()), 4) if nn.size else "",
        "iqr": round(float(nn.quantile(0.75) - nn.quantile(0.25)), 4) if nn.size else "",
        "n_negative": int((nn < 0).sum()) if nn.size else 0,
        "n_zero": int((nn == 0).sum()) if nn.size else 0,
        "approved_transformation": {
            "receipts_component_sum_rs": "log1p",
            "employment_total_headcount": "log1p",
            "tenure_under_current_owner_at_location": "sqrt_nonneg",
        }[feat],
        "scaling": "RobustScaler (median / IQR) — to be fit on Stage 1 discovery set only",
        "feature_selection_rationale": (
            "Universally applicable scale/maturity measure. "
            "Per Rule 7 absolute: no imputation of NaN; complete-case is the inclusion criterion."
        ),
    }
    core3_rows.append(row)
    print(f"  {feat}: non-null={row['n_non_null']:,}  ({row['pct_non_null']}%)  median={row['median']}  IQR={row['iqr']}")

with (OUT / "core3_feature_manifest.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(core3_rows[0].keys()))
    w.writeheader()
    for r in core3_rows: w.writerow(r)
print(f"wrote {OUT / 'core3_feature_manifest.csv'}")

# -----------------------------------------------------------------------------
# PART 4 — CORE_6 FEATURE MANIFEST
# -----------------------------------------------------------------------------
print("\n=== CORE_6 feature manifest ===")
core6_rows = []
# Position: 1-3 are CORE_3 features, 4-6 are additions
feature_positions = {f: i+1 for i, f in enumerate(CORE_6)}
for feat in CORE_6:
    x = pd.to_numeric(m[feat], errors="coerce")
    nn = x.dropna()
    row = {
        "position": feature_positions[feat],
        "feature": feat,
        "business_meaning": {
            "receipts_component_sum_rs": "Total market receipts (Rs) — in CORE_3",
            "employment_total_headcount": "Total workers headcount — in CORE_3",
            "tenure_under_current_owner_at_location": "Years under current owner at present location (derived; NEVER enterprise age) — in CORE_3",
            "opex_total_rs": "Total operating expenses (Rs) from L5 block",
            "gross_value_added_market_rs": "Market GVA (Rs); 766 − 765 from L8 (Block 7). NaN for non-market establishments by Vol II definition.",
            "fixed_assets_owned_market_value_rs": "Owned fixed-asset market value (Rs) from L10 Block 10.1",
        }[feat],
        "survey_source": {
            "receipts_component_sum_rs": "L6 Block 5 (b5c4) summed items 781-785",
            "employment_total_headcount": "L9 Block 8, b8c9 at item 789",
            "tenure_under_current_owner_at_location": "L2 b2i215 derived",
            "opex_total_rs": "L5 opex block",
            "gross_value_added_market_rs": "L8 Block 7, item 769 (= 766 − 765) — defined only on market establishments",
            "fixed_assets_owned_market_value_rs": "L10 Block 10.1",
        }[feat],
        "dtype": str(m[feat].dtype),
        "n_total": int(len(m)),
        "n_non_null": int(nn.size),
        "n_null": int(x.isna().sum()),
        "pct_non_null": round(100.0 * nn.size / len(m), 4),
        "min": round(float(nn.min()), 4) if nn.size else "",
        "q25": round(float(nn.quantile(0.25)), 4) if nn.size else "",
        "median": round(float(nn.median()), 4) if nn.size else "",
        "q75": round(float(nn.quantile(0.75)), 4) if nn.size else "",
        "max": round(float(nn.max()), 4) if nn.size else "",
        "iqr": round(float(nn.quantile(0.75) - nn.quantile(0.25)), 4) if nn.size else "",
        "n_negative": int((nn < 0).sum()) if nn.size else 0,
        "n_zero": int((nn == 0).sum()) if nn.size else 0,
        "approved_transformation": {
            "receipts_component_sum_rs": "log1p",
            "employment_total_headcount": "log1p",
            "tenure_under_current_owner_at_location": "sqrt_nonneg",
            "opex_total_rs": "log1p",
            "gross_value_added_market_rs": "signed_log1p (legitimate negatives possible)",
            "fixed_assets_owned_market_value_rs": "log1p",
        }[feat],
        "scaling": "RobustScaler (median / IQR) — to be fit on Stage 1 discovery set only",
        "feature_selection_rationale": (
            "Six-feature extended profile. gross_value_added_market_rs is NaN on all non-market by Vol II; "
            "opex / fixed-assets have concentrated NaN on SHGs + finance. Hence 45,131 excluded."
        ),
    }
    core6_rows.append(row)
    print(f"  {feat}: non-null={row['n_non_null']:,}  ({row['pct_non_null']}%)  median={row['median']}")

with (OUT / "core6_feature_manifest.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(core6_rows[0].keys()))
    w.writeheader()
    for r in core6_rows: w.writerow(r)
print(f"wrote {OUT / 'core6_feature_manifest.csv'}")

# -----------------------------------------------------------------------------
# PART 4 — COHORT RECONCILIATION (core3 vs core6, nesting, exclusions)
# -----------------------------------------------------------------------------
print("\n=== CORE_3 / CORE_6 cohort reconciliation ===")
core3_mask = m[CORE_3].notna().all(axis=1)
core6_mask = m[CORE_6].notna().all(axis=1)
n_core3 = int(core3_mask.sum())
n_core6 = int(core6_mask.sum())
n_core3_only = int((core3_mask & ~core6_mask).sum())
n_both = int((core3_mask & core6_mask).sum())
n_neither = int((~core3_mask & ~core6_mask).sum())
n_core6_only_not_core3 = int((core6_mask & ~core3_mask).sum())  # must be 0 if nested
weighted_core3 = float(pd.to_numeric(m.loc[core3_mask, "mlt"], errors="coerce").sum())
weighted_core6 = float(pd.to_numeric(m.loc[core6_mask, "mlt"], errors="coerce").sum())
weighted_total = float(pd.to_numeric(m["mlt"], errors="coerce").sum())

print(f"  CORE_3 included: {n_core3:,}  ({100*n_core3/len(m):.4f}%)")
print(f"  CORE_6 included: {n_core6:,}  ({100*n_core6/len(m):.4f}%)")
print(f"  CORE_3-only: {n_core3_only:,}")
print(f"  Both CORE_3 AND CORE_6: {n_both:,}")
print(f"  Neither: {n_neither:,}")
print(f"  CORE_6 WITHOUT CORE_3 (nesting violation if >0): {n_core6_only_not_core3}")
print(f"  Weighted coverage CORE_3: {100*weighted_core3/weighted_total:.4f}%")
print(f"  Weighted coverage CORE_6: {100*weighted_core6/weighted_total:.4f}%")

# Expected counts verification
assert n_core3 == 689_744, f"CORE_3 expected 689,744, got {n_core3}"
assert n_core6 == 667_520, f"CORE_6 expected 667,520, got {n_core6}"
assert n_core6_only_not_core3 == 0, "CORE_6 ⊂ CORE_3 violated!"
print(f"  ✓ All expected cohort counts verified")

reconciliation_rows = [
    {"category": "CORE_3 included (complete-case)", "n_rows": n_core3,
       "pct_unweighted": round(100*n_core3/len(m), 4),
       "pct_weighted": round(100*weighted_core3/weighted_total, 4),
       "expected_from_docs": 689_744, "matches_expected": n_core3 == 689_744},
    {"category": "CORE_3 excluded (any CORE_3 feature NaN)",
       "n_rows": int(len(m)) - n_core3,
       "pct_unweighted": round(100*(len(m) - n_core3)/len(m), 4),
       "pct_weighted": round(100*(weighted_total - weighted_core3)/weighted_total, 4),
       "expected_from_docs": 22_907, "matches_expected": (len(m) - n_core3) == 22_907},
    {"category": "CORE_6 included (complete-case)", "n_rows": n_core6,
       "pct_unweighted": round(100*n_core6/len(m), 4),
       "pct_weighted": round(100*weighted_core6/weighted_total, 4),
       "expected_from_docs": 667_520, "matches_expected": n_core6 == 667_520},
    {"category": "CORE_6 excluded", "n_rows": int(len(m)) - n_core6,
       "pct_unweighted": round(100*(len(m) - n_core6)/len(m), 4),
       "pct_weighted": round(100*(weighted_total - weighted_core6)/weighted_total, 4),
       "expected_from_docs": 45_131, "matches_expected": (len(m) - n_core6) == 45_131},
    {"category": "CORE_3-only (in CORE_3 but not CORE_6)",
       "n_rows": n_core3_only, "pct_unweighted": round(100*n_core3_only/len(m), 4),
       "pct_weighted": "", "expected_from_docs": 689_744 - 667_520, "matches_expected": n_core3_only == (689_744 - 667_520)},
    {"category": "Nesting: rows in CORE_6 but not CORE_3",
       "n_rows": n_core6_only_not_core3, "pct_unweighted": 0.0,
       "pct_weighted": "", "expected_from_docs": 0, "matches_expected": n_core6_only_not_core3 == 0},
    {"category": "L2 total", "n_rows": int(len(m)),
       "pct_unweighted": 100.0, "pct_weighted": 100.0,
       "expected_from_docs": 712_651, "matches_expected": len(m) == 712_651},
]
with (OUT / "core3_core6_cohort_reconciliation.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(reconciliation_rows[0].keys()))
    w.writeheader()
    for r in reconciliation_rows: w.writerow(r)
print(f"wrote {OUT / 'core3_core6_cohort_reconciliation.csv'}")

# -----------------------------------------------------------------------------
# FEATURE MISSINGNESS SUMMARY (all CORE_6 features + key auxiliaries)
# -----------------------------------------------------------------------------
print("\n=== Feature missingness summary ===")
miss_rows = []
for feat in CORE_6:
    x = pd.to_numeric(m[feat], errors="coerce")
    nn = x.notna()
    miss_rows.append({
        "feature": feat, "role": "CORE_6",
        "n_total": int(len(m)), "n_null": int((~nn).sum()),
        "pct_null": round(100*(~nn).sum()/len(m), 4),
        "pct_null_shg_only": round(100*(~nn & m["is_shg"]).sum() / max((m["is_shg"]).sum(), 1), 4),
        "pct_null_non_market_only": round(100*(~nn & m["is_non_market"]).sum() / max((m["is_non_market"]).sum(), 1), 4),
        "pct_null_nic_K_only": round(100*(~nn & (m["nic_section"] == "K")).sum() / max((m["nic_section"] == "K").sum(), 1), 4),
    })
with (OUT / "feature_missingness_summary.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(miss_rows[0].keys()))
    w.writeheader()
    for r in miss_rows: w.writerow(r)
print(f"wrote {OUT / 'feature_missingness_summary.csv'}")
for r in miss_rows:
    print(f"  {r['feature']}: {r['pct_null']}% null overall  (SHG={r['pct_null_shg_only']}%  non-mkt={r['pct_null_non_market_only']}%  NIC-K={r['pct_null_nic_K_only']}%)")

# -----------------------------------------------------------------------------
# FEATURE DISTRIBUTION SUMMARY (includes skew assessment)
# -----------------------------------------------------------------------------
print("\n=== Feature distribution summary ===")
dist_rows = []
for feat in CORE_6:
    x = pd.to_numeric(m[feat], errors="coerce").dropna().to_numpy()
    if x.size == 0: continue
    mean = float(np.mean(x))
    median = float(np.median(x))
    std = float(np.std(x))
    # sample-level skewness (Fisher–Pearson, population formula)
    if std > 0:
        skew = float(np.mean(((x - mean) / std) ** 3))
    else:
        skew = 0.0
    log_x = np.log1p(np.where(x < 0, 0, x))
    log_std = float(np.std(log_x))
    log_skew = float(np.mean(((log_x - log_x.mean()) / log_std) ** 3)) if log_std > 0 else 0.0
    dist_rows.append({
        "feature": feat,
        "n_non_null": int(x.size),
        "mean": round(mean, 2), "median": round(median, 2), "std": round(std, 2),
        "min": round(float(x.min()), 2), "max": round(float(x.max()), 2),
        "p95": round(float(np.percentile(x, 95)), 2),
        "p99": round(float(np.percentile(x, 99)), 2),
        "max_over_p99_ratio": round(float(x.max() / max(np.percentile(x, 99), 1)), 2),
        "skew_raw": round(skew, 4),
        "skew_log1p": round(log_skew, 4),
        "n_negative": int((x < 0).sum()),
        "n_zero": int((x == 0).sum()),
        "recommended_transform": {
            "receipts_component_sum_rs": "log1p (right-skewed, non-negative)",
            "employment_total_headcount": "log1p (right-skewed count, non-negative)",
            "tenure_under_current_owner_at_location": "sqrt_nonneg (mild right-skew, non-negative)",
            "opex_total_rs": "log1p (right-skewed, non-negative)",
            "gross_value_added_market_rs": "signed_log1p (can be negative — market GVA)",
            "fixed_assets_owned_market_value_rs": "log1p (right-skewed, non-negative)",
        }[feat],
    })
with (OUT / "feature_distribution_summary.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(dist_rows[0].keys()))
    w.writeheader()
    for r in dist_rows: w.writerow(r)
print(f"wrote {OUT / 'feature_distribution_summary.csv'}")

# -----------------------------------------------------------------------------
# FEATURE EXCLUSION AUDIT (what MUST NOT enter the clustering distance)
# -----------------------------------------------------------------------------
print("\n=== Feature exclusion audit ===")
exclusion_rows = [
    {"category": "Composite identifier", "features": "fsu, segno, sss, estno",
       "rule": "Rule 3-4: string dtype, never in clustering distance",
       "disposition": "EXCLUDED from CORE_3/CORE_6 features; retained in metadata only"},
    {"category": "Survey multiplier", "features": "mlt",
       "rule": "Rule 9/11: mlt is a weight, not a feature",
       "disposition": "EXCLUDED; retained for post-clustering descriptive profiling only"},
    {"category": "Sensitive attributes", "features": "b2i204 (gender), b2i207 (social group)",
       "rule": "Rules 13-14: never in clustering features; fairness audits post-hoc",
       "disposition": "EXCLUDED from CORE_3/CORE_6; retained in master for fairness auditing"},
    {"category": "Held-out contextual", "features": "b2i205, b2i206",
       "rule": "Project exclusion list for initial clustering",
       "disposition": "EXCLUDED from CORE_3/CORE_6"},
    {"category": "Cleaning diagnostic flags",
       "features": ("has_registration_type_response, b2i215_year_validity, "
                     "receipts_below_operating_expenses, reported_zero_receipts, "
                     "has_negative_market_gva, extreme_receipts_review_required"),
       "rule": "Diagnostic metadata; not representative business variables",
       "disposition": "EXCLUDED from clustering features; retained in Cleaned Profiles v1 for audit"},
    {"category": "Administrative identifiers",
       "features": "sch, sec, nssreg, dist, strm, sstrm, subrnd, sro",
       "rule": "Rule 4 string admin codes; never in clustering distance",
       "disposition": "EXCLUDED"},
    {"category": "Record-presence indicators",
       "features": "l5_record_present, l6_record_present, l8_record_present, l9_record_present, l10_record_present, l11_record_present, l15_record_present",
       "rule": "Diagnostic flags; redundant to the underlying NaN pattern",
       "disposition": "EXCLUDED from clustering distance"},
    {"category": "Duplicate / redundant activity representations",
       "features": "NIC code b2i202a, NIC description b2i202b, nic_division (derived)",
       "rule": "Avoid double-counting industry in CORE_3/CORE_6; nic_section one-hot is a derived view only",
       "disposition": "NOT in CORE_3/CORE_6 (CORE representations are numerical only)"},
    {"category": "Unapproved specialist-only variables",
       "features": "outstanding_loan_total_rs, outstanding_loan_interest_total_rs, loans_source_count, loans_collateral_free_or_subsidized_any, compensation_total_rs, l15 ICT indicators",
       "rule": "Approved for specialist cohorts (FI, HWE, ICT, Loans) only; NOT in general CORE_3/CORE_6",
       "disposition": "EXCLUDED from CORE_3/CORE_6; used in specialist matrices"},
    {"category": "Categorical values incorrectly used as numerical",
       "features": "ownership_form (numeric codes), b2i211 (banking), b2i220 (exporter), is_shg, nic_division integer, b2i209",
       "rule": "Rule 12: no label-encoding of nominal categoricals; one-hot only when used",
       "disposition": "NOT in numerical CORE_3/CORE_6; available for mixed-data representation as proper nominal categoricals"},
]
with (OUT / "feature_exclusion_audit.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(exclusion_rows[0].keys()))
    w.writeheader()
    for r in exclusion_rows: w.writerow(r)
print(f"wrote {OUT / 'feature_exclusion_audit.csv'}  ({len(exclusion_rows)} categories)")

# -----------------------------------------------------------------------------
# MIXED-DATA FEATURE CANDIDATES (for K-Prototypes / Gower)
# -----------------------------------------------------------------------------
print("\n=== Mixed-data feature candidates ===")
mixed_rows = [
    # Continuous (numerical) features — same as CORE_6
    *[{"candidate_feature": f, "kind": "continuous", "pre_transform": t,
         "rationale": "CORE_6 continuous feature; used as-is in mixed-data representation",
         "notes": "Cover: see feature_missingness_summary.csv"}
      for f, t in [
          ("receipts_component_sum_rs", "log1p"),
          ("employment_total_headcount", "log1p"),
          ("tenure_under_current_owner_at_location", "sqrt_nonneg"),
          ("opex_total_rs", "log1p"),
          ("gross_value_added_market_rs", "signed_log1p"),
          ("fixed_assets_owned_market_value_rs", "log1p"),
      ]],
    # Nominal categorical features (use ORIGINAL columns, NOT one-hot derivatives)
    {"candidate_feature": "ownership_form", "kind": "nominal",
       "pre_transform": "none (nominal 7-level derived feature)",
       "rationale": "Gender-neutral ownership form derived from b2i204.",
       "notes": "7 defined levels; b2i204 codes 1/2/3 collapse to PROPRIETARY. Do NOT concatenate with ownership_form one-hot derivatives; one representation only."},
    {"candidate_feature": "nic_section (derived from b2i202a)", "kind": "nominal",
       "pre_transform": "none (21-level NIC-2008 section A-U)",
       "rationale": "Industry classification; 21 nominal levels",
       "notes": "Use nic_section crosswalk, NOT the full 2-digit nic_division (88 levels; too granular for K-Prototypes)."},
    {"candidate_feature": "b2i209", "kind": "nominal",
       "pre_transform": "none (3 questionnaire categories; NPI status and income source)",
       "rationale": "Non-profit institution status: code 1 donations/grants; code 2 other sources; code 3 not an NPI.",
       "notes": "Keep nominal. Not a market/non-market/NPISH code; item 210 is conditional on code 1. Population scope is defined independently."},
    {"candidate_feature": "b2i227", "kind": "nominal",
       "pre_transform": "none (binary registration: any / none)",
       "rationale": "Registration status",
       "notes": "Binary code; keep nominal"},
    {"candidate_feature": "b2i222", "kind": "nominal",
       "pre_transform": "none (binary: uses computer)",
       "rationale": "ICT indicator",
       "notes": "Binary; could also be grouped under specialist ICT cohort"},
    {"candidate_feature": "b2i223", "kind": "nominal",
       "pre_transform": "none (binary: uses internet)",
       "rationale": "ICT indicator",
       "notes": ""},
    # Explicit exclusions from mixed candidates
    {"candidate_feature": "(b2i211 banking)", "kind": "nominal — EXCLUDED",
       "pre_transform": "n/a",
       "rationale": "Specialist FI feature; not general",
       "notes": "Used in FI Option B only"},
    {"candidate_feature": "(b2i220 exporter)", "kind": "nominal — EXCLUDED",
       "pre_transform": "n/a",
       "rationale": "Zero-variance on FI cohort; low signal on general population",
       "notes": "Open — Stage 1 may re-evaluate"},
    {"candidate_feature": "(nic_division 88-level)", "kind": "nominal — EXCLUDED",
       "pre_transform": "n/a",
       "rationale": "Too granular; use nic_section instead",
       "notes": "88 levels would overwhelm K-Prototypes mode statistic"},
]
with (OUT / "mixed_data_feature_candidates.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(mixed_rows[0].keys()))
    w.writeheader()
    for r in mixed_rows: w.writerow(r)
print(f"wrote {OUT / 'mixed_data_feature_candidates.csv'}  ({len(mixed_rows)} rows)")

# -----------------------------------------------------------------------------
# POPULATION SCOPE RECONCILIATION (hybrid architecture)
# -----------------------------------------------------------------------------
print("\n=== Population scope reconciliation ===")
is_fi = m["nic_section"] == "K"
is_nm = m["is_non_market"]
# Scope assignment (priority): FI > NON_MARKET > GENERAL_CORE3 > OUT_OF_CLUSTER_SCOPE
scope_fi = is_fi
scope_nm = is_nm & ~is_fi
scope_general = core3_mask & ~is_fi & ~is_nm
scope_out = ~is_fi & ~is_nm & ~core3_mask
assert (scope_fi | scope_nm | scope_general | scope_out).sum() == len(m)
assert (scope_fi & scope_nm).sum() == 0  # mutually exclusive by priority
# Partition check: sum == L2 total
assert scope_fi.sum() + scope_nm.sum() + scope_general.sum() + scope_out.sum() == len(m)

scope_rows = [
    {"population_scope": "FINANCIAL_INTERMEDIATION_SPECIALIST",
       "assignment_rule": "nic_section == K",
       "n_rows": int(scope_fi.sum()),
       "pct_of_L2": round(100*scope_fi.sum()/len(m), 4),
       "weighted_sum_mlt": round(float(pd.to_numeric(m.loc[scope_fi, "mlt"], errors="coerce").sum()), 2)},
    {"population_scope": "NON_MARKET_SPECIALIST",
       "assignment_rule": "is_non_market AND NOT FI",
       "n_rows": int(scope_nm.sum()),
       "pct_of_L2": round(100*scope_nm.sum()/len(m), 4),
       "weighted_sum_mlt": round(float(pd.to_numeric(m.loc[scope_nm, "mlt"], errors="coerce").sum()), 2)},
    {"population_scope": "GENERAL_CORE3",
       "assignment_rule": "CORE_3 complete-case AND NOT FI AND NOT non-market",
       "n_rows": int(scope_general.sum()),
       "pct_of_L2": round(100*scope_general.sum()/len(m), 4),
       "weighted_sum_mlt": round(float(pd.to_numeric(m.loc[scope_general, "mlt"], errors="coerce").sum()), 2)},
    {"population_scope": "OUT_OF_CLUSTER_SCOPE",
       "assignment_rule": "Residual: not FI, not non-market, not CORE_3 complete-case",
       "n_rows": int(scope_out.sum()),
       "pct_of_L2": round(100*scope_out.sum()/len(m), 4),
       "weighted_sum_mlt": round(float(pd.to_numeric(m.loc[scope_out, "mlt"], errors="coerce").sum()), 2)},
    {"population_scope": "TOTAL (partition check)",
       "assignment_rule": "sum of 4 scopes",
       "n_rows": int(scope_fi.sum() + scope_nm.sum() + scope_general.sum() + scope_out.sum()),
       "pct_of_L2": 100.0,
       "weighted_sum_mlt": round(float(pd.to_numeric(m["mlt"], errors="coerce").sum()), 2)},
]
with (OUT / "population_scope_reconciliation.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(scope_rows[0].keys()))
    w.writeheader()
    for r in scope_rows: w.writerow(r)
print(f"wrote {OUT / 'population_scope_reconciliation.csv'}")
for r in scope_rows:
    print(f"  {r['population_scope']:40s} n={r['n_rows']:>7,}  ({r['pct_of_L2']}%)")

# -----------------------------------------------------------------------------
# SHA re-verification
# -----------------------------------------------------------------------------
assert _sha256(MASTER) == MASTER_SHA, "canonical master changed!"
print(f"\ncanonical master SHA unchanged: {MASTER_SHA[:16]}... ✓")
print("\nDONE — Stage 0 readiness audit complete. No matrix generated. No model fitted.")
