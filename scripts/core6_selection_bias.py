"""CORE_6 selection-bias assessment — read-only.

Computes unweighted and `mlt`-weighted descriptive comparisons between the
included (complete-case on CORE_6) and excluded cohorts, over a set of
nearly-fully-observed comparison variables.

- CORE_6 features are taken verbatim from updated_preprocessing_design_v1.md §2.1.
- CORE_6 columns themselves are NOT used as comparison variables (authorization §7).
- No modification to any dataset.
- No imputation. No distance / clustering computation.

Outputs:
  - reports/preprocessing/selection_bias/cohort_counts.csv
  - reports/preprocessing/selection_bias/weighted_coverage.csv
  - reports/preprocessing/selection_bias/categorical_comparison.csv
  - reports/preprocessing/selection_bias/numerical_comparison.csv
  - reports/preprocessing/selection_bias/per_variable_verdict.csv
"""
from __future__ import annotations
import csv, io, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT = ROOT / "reports/preprocessing/selection_bias"
OUT.mkdir(parents=True, exist_ok=True)
L2 = 712_651

# CORE_6 raw columns (the pre-scaling versions; non-null here <=> scaled non-null)
CORE_6 = [
    "opex_total_rs",
    "receipts_component_sum_rs",
    "gross_value_added_market_rs",
    "employment_total_headcount",
    "fixed_assets_owned_market_value_rs",
    "tenure_under_current_owner_at_location",
]

# Comparison variables (fully or near-fully observed; NOT part of CORE_6).
# "kind": categorical | binary | numerical
# For categoricals we compare level-share distributions; for numericals, median
# + mean + IQR.
CAT_VARS = {
    "ownership_form":                   {"kind": "nominal",  "coverage_in_master": "100%"},
    "b2i213_establishment_type":        {"kind": "binary",   "coverage_in_master": "100%"},
    "b2i216_nature_of_operation":       {"kind": "nominal",  "coverage_in_master": "100%"},
    "b2i201_mixed_activity":            {"kind": "binary",   "coverage_in_master": "100%"},
    "b2i219_audited_books":             {"kind": "binary",   "coverage_in_master": "100%"},
    "b2i220_is_exporter":               {"kind": "binary",   "coverage_in_master": "100%"},
    "b2i222_uses_computer":             {"kind": "binary",   "coverage_in_master": "100%"},
    "b2i223_uses_internet":             {"kind": "binary",   "coverage_in_master": "100%"},
    "b2i227_has_any_registration":      {"kind": "binary",   "coverage_in_master": "100%"},
    "is_non_market_establishment":      {"kind": "binary",   "coverage_in_master": "100% (derived from b2i209, b2i202b)"},
    "nic_section_letter":               {"kind": "nominal",  "coverage_in_master": "100% (derived from b2i202a)"},
    "nssreg":                            {"kind": "nominal",  "coverage_in_master": "100% (NSS Region)"},
    "sec":                               {"kind": "binary",   "coverage_in_master": "100% (urban=2 / rural=1)"},
}
NUM_VARS = {
    "b2i217_months_operated":            "integer 1-12; 100% coverage",
    "b2i218_hours_per_day":              "integer 0-24; 100% coverage",
    "b2i208_count_other_activities":     "integer 0-5; 95% coverage",
}

# ---------------------------------------------------------------------------
# Load needed columns
# ---------------------------------------------------------------------------
NEED = (CORE_6 + ["mlt", "fsu", "segno", "sss", "estno",
                    "ownership_form", "b2i213", "b2i216",
                    "b2i201", "b2i219", "b2i220", "b2i222", "b2i223",
                    "b2i227", "b2i209", "b2i202a", "b2i202b",
                    "b2i217", "b2i218", "b2i208",
                    "nssreg", "sec"])
print("loading needed cols from canonical master ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == L2

# Derive comparison helpers
m["is_non_market_establishment"] = ((m["b2i209"].astype("Int64") == 1)
                                      | (m["b2i202b"].astype("Int64") == 70100))
# NIC section via the official crosswalk
sys.path.insert(0, str(ROOT / "src"))
from schememmatch.nic_sections import nic_division_to_section
m["nic_section_letter"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")

# Rename binary/categorical columns to the "pretty" names used in CAT_VARS
m = m.rename(columns={
    "b2i213": "b2i213_establishment_type",
    "b2i216": "b2i216_nature_of_operation",
    "b2i201": "b2i201_mixed_activity",
    "b2i219": "b2i219_audited_books",
    "b2i220": "b2i220_is_exporter",
    "b2i222": "b2i222_uses_computer",
    "b2i223": "b2i223_uses_internet",
    "b2i227": "b2i227_has_any_registration",
    "b2i217": "b2i217_months_operated",
    "b2i218": "b2i218_hours_per_day",
    "b2i208": "b2i208_count_other_activities",
})

# ---------------------------------------------------------------------------
# Build cohorts
# ---------------------------------------------------------------------------
included_mask = m[CORE_6].notna().all(axis=1)
excluded_mask = ~included_mask
n_inc = int(included_mask.sum())
n_exc = int(excluded_mask.sum())
assert n_inc + n_exc == L2, f"cohort sum {n_inc + n_exc}"
print(f"\ncohort counts:  included={n_inc:,}  excluded={n_exc:,}  total={L2:,}")

# ---------------------------------------------------------------------------
# Write cohort_counts.csv
# ---------------------------------------------------------------------------
with (OUT / "cohort_counts.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["cohort", "n_rows", "pct_of_L2"])
    w.writerow(["included (complete-case on CORE_6)", n_inc, round(100*n_inc/L2, 4)])
    w.writerow(["excluded (missing ≥1 CORE_6 column)", n_exc, round(100*n_exc/L2, 4)])
    w.writerow(["L2 total", L2, 100.0])
    # Per-CORE_6-column null count on master (shows WHICH feature drives exclusion)
    for c in CORE_6:
        w.writerow([f"  (diagnostic) {c} null count", int(m[c].isna().sum()), round(100*int(m[c].isna().sum())/L2, 4)])
print(f"wrote {OUT/'cohort_counts.csv'}")

# ---------------------------------------------------------------------------
# Weighted coverage (mlt)
# ---------------------------------------------------------------------------
mlt = pd.to_numeric(m["mlt"], errors="coerce").astype("Float64")
assert mlt.notna().all(), "mlt should be fully populated"
total_mlt = float(mlt.sum())
inc_mlt = float(mlt[included_mask].sum())
exc_mlt = float(mlt[excluded_mask].sum())
with (OUT / "weighted_coverage.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["measure", "value"])
    w.writerow(["sum(mlt) total", total_mlt])
    w.writerow(["sum(mlt) included", inc_mlt])
    w.writerow(["sum(mlt) excluded", exc_mlt])
    w.writerow(["included weighted share (%)", round(100*inc_mlt/total_mlt, 4)])
    w.writerow(["excluded weighted share (%)", round(100*exc_mlt/total_mlt, 4)])
print(f"wrote {OUT/'weighted_coverage.csv'}")
print(f"  included-weighted-share={100*inc_mlt/total_mlt:.3f}%")
print(f"  excluded-weighted-share={100*exc_mlt/total_mlt:.3f}%")

# ---------------------------------------------------------------------------
# Categorical / binary comparison
# ---------------------------------------------------------------------------
def _weighted_pct_by_cat(series: pd.Series, weights: pd.Series) -> dict:
    """Return {category: weighted_pct} of weight."""
    out = {}
    total_w = weights.sum()
    if total_w == 0: return out
    for cat, grp in series.groupby(series, dropna=False):
        w = weights.loc[grp.index].sum()
        out[cat if not pd.isna(cat) else "NA"] = 100.0 * float(w) / float(total_w)
    return out

cat_rows = []
for col, meta in CAT_VARS.items():
    inc_vals = m.loc[included_mask, col]
    exc_vals = m.loc[excluded_mask, col]
    inc_w = mlt[included_mask]
    exc_w = mlt[excluded_mask]
    # Unweighted
    inc_pct_u = inc_vals.value_counts(normalize=True, dropna=False) * 100
    exc_pct_u = exc_vals.value_counts(normalize=True, dropna=False) * 100
    # Weighted
    inc_pct_w = _weighted_pct_by_cat(inc_vals, inc_w)
    exc_pct_w = _weighted_pct_by_cat(exc_vals, exc_w)

    all_cats = sorted(set(inc_pct_u.index) | set(exc_pct_u.index)
                        | set(inc_pct_w.keys()) | set(exc_pct_w.keys()),
                       key=lambda x: str(x))
    max_gap_u = 0.0; max_gap_w = 0.0; levels = []
    for cat in all_cats:
        pu_i = float(inc_pct_u.get(cat, 0))
        pu_e = float(exc_pct_u.get(cat, 0))
        pw_i = float(inc_pct_w.get(cat, 0))
        pw_e = float(exc_pct_w.get(cat, 0))
        gap_u = pu_i - pu_e
        gap_w = pw_i - pw_e
        max_gap_u = max(max_gap_u, abs(gap_u))
        max_gap_w = max(max_gap_w, abs(gap_w))
        levels.append((cat, pu_i, pu_e, gap_u, pw_i, pw_e, gap_w))
    for (cat, pui, pue, gu, pwi, pwe, gw) in levels:
        cat_rows.append({
            "variable": col, "kind": meta["kind"], "category": cat,
            "included_pct_unweighted": round(pui, 3),
            "excluded_pct_unweighted": round(pue, 3),
            "gap_pp_unweighted": round(gu, 3),
            "included_pct_weighted": round(pwi, 3),
            "excluded_pct_weighted": round(pwe, 3),
            "gap_pp_weighted": round(gw, 3),
        })

with (OUT / "categorical_comparison.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(cat_rows[0].keys()))
    w.writeheader()
    for r in cat_rows: w.writerow(r)
print(f"wrote {OUT/'categorical_comparison.csv'}: {len(cat_rows)} rows")

# ---------------------------------------------------------------------------
# Numerical comparison
# ---------------------------------------------------------------------------
def _wquantile(x: np.ndarray, w: np.ndarray, q: float) -> float:
    """Weighted quantile; both arrays same length and finite."""
    if len(x) == 0: return float("nan")
    ix = np.argsort(x)
    x = x[ix]; w = w[ix]
    cw = np.cumsum(w)
    tot = cw[-1]
    pos = q * tot
    idx = np.searchsorted(cw, pos)
    if idx >= len(x): idx = len(x) - 1
    return float(x[idx])

def _wmean(x: np.ndarray, w: np.ndarray) -> float:
    if w.sum() == 0: return float("nan")
    return float((x * w).sum() / w.sum())

def _wsd(x: np.ndarray, w: np.ndarray) -> float:
    if w.sum() == 0: return float("nan")
    mu = _wmean(x, w)
    return float(np.sqrt(((x - mu) ** 2 * w).sum() / w.sum()))

num_rows = []
for col, descr in NUM_VARS.items():
    inc_v = pd.to_numeric(m.loc[included_mask, col], errors="coerce")
    exc_v = pd.to_numeric(m.loc[excluded_mask, col], errors="coerce")
    inc_w = mlt[included_mask]
    exc_w = mlt[excluded_mask]
    # Drop NaN (and corresponding weights)
    inc_arr = inc_v.dropna().to_numpy()
    inc_warr = inc_w.loc[inc_v.dropna().index].to_numpy(dtype=float)
    exc_arr = exc_v.dropna().to_numpy()
    exc_warr = exc_w.loc[exc_v.dropna().index].to_numpy(dtype=float)
    # Unweighted summaries
    inc_mean_u = float(np.mean(inc_arr)) if inc_arr.size else float("nan")
    exc_mean_u = float(np.mean(exc_arr)) if exc_arr.size else float("nan")
    inc_med_u = float(np.median(inc_arr)) if inc_arr.size else float("nan")
    exc_med_u = float(np.median(exc_arr)) if exc_arr.size else float("nan")
    # Weighted
    inc_mean_w = _wmean(inc_arr, inc_warr)
    exc_mean_w = _wmean(exc_arr, exc_warr)
    inc_med_w = _wquantile(inc_arr, inc_warr, 0.5)
    exc_med_w = _wquantile(exc_arr, exc_warr, 0.5)
    inc_sd_w = _wsd(inc_arr, inc_warr)
    exc_sd_w = _wsd(exc_arr, exc_warr)
    # Cohen's d (unweighted) using pooled SD
    inc_sd_u = float(np.std(inc_arr)) if inc_arr.size else float("nan")
    exc_sd_u = float(np.std(exc_arr)) if exc_arr.size else float("nan")
    pooled = float(np.sqrt(((inc_sd_u ** 2) + (exc_sd_u ** 2)) / 2))
    cohen_d_u = (inc_mean_u - exc_mean_u) / pooled if pooled > 0 else float("nan")
    # Weighted Cohen's d (pooled weighted SD)
    pooled_w = float(np.sqrt(((inc_sd_w ** 2) + (exc_sd_w ** 2)) / 2))
    cohen_d_w = (inc_mean_w - exc_mean_w) / pooled_w if pooled_w > 0 else float("nan")

    num_rows.append({
        "variable": col, "description": descr,
        "n_included": int(inc_arr.size),
        "n_excluded": int(exc_arr.size),
        "included_mean_unweighted": round(inc_mean_u, 4),
        "excluded_mean_unweighted": round(exc_mean_u, 4),
        "included_median_unweighted": round(inc_med_u, 4),
        "excluded_median_unweighted": round(exc_med_u, 4),
        "cohen_d_unweighted": round(cohen_d_u, 4) if np.isfinite(cohen_d_u) else "",
        "included_mean_weighted": round(inc_mean_w, 4),
        "excluded_mean_weighted": round(exc_mean_w, 4),
        "included_median_weighted": round(inc_med_w, 4),
        "excluded_median_weighted": round(exc_med_w, 4),
        "cohen_d_weighted": round(cohen_d_w, 4) if np.isfinite(cohen_d_w) else "",
    })

with (OUT / "numerical_comparison.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(num_rows[0].keys()))
    w.writeheader()
    for r in num_rows: w.writerow(r)
print(f"wrote {OUT/'numerical_comparison.csv'}: {len(num_rows)} rows")

# ---------------------------------------------------------------------------
# Per-variable verdict
# ---------------------------------------------------------------------------
MATERIAL_CAT_PP = 5.0    # percentage-point gap threshold on weighted share
MATERIAL_COHEN_D = 0.20  # small-effect threshold (Cohen 1988)
verdict_rows = []
# Category: use max abs gap across levels (weighted)
cat_by_var = {}
for r in cat_rows:
    cat_by_var.setdefault(r["variable"], []).append(abs(r["gap_pp_weighted"]))
for v, gaps in cat_by_var.items():
    mx = max(gaps)
    verd = "MATERIAL" if mx > MATERIAL_CAT_PP else ("minor" if mx > 1 else "negligible")
    verdict_rows.append({"variable": v, "kind": CAT_VARS[v]["kind"],
                           "max_abs_weighted_gap_pp": round(mx, 3),
                           "cohen_d_weighted": "",
                           "verdict": verd})
for r in num_rows:
    cd = r.get("cohen_d_weighted", "")
    d = abs(float(cd)) if cd != "" else 0.0
    verd = "MATERIAL" if d > MATERIAL_COHEN_D else ("minor" if d > 0.1 else "negligible")
    verdict_rows.append({"variable": r["variable"],
                           "kind": "numerical",
                           "max_abs_weighted_gap_pp": "",
                           "cohen_d_weighted": cd,
                           "verdict": verd})
with (OUT / "per_variable_verdict.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(verdict_rows[0].keys()))
    w.writeheader()
    for r in verdict_rows: w.writerow(r)
print(f"wrote {OUT/'per_variable_verdict.csv'}: {len(verdict_rows)} rows")

# Print top-of-concern (sorted by gap)
print("\n=== verdict summary (MATERIAL / minor / negligible) ===")
sorted_cats = sorted([r for r in verdict_rows if r["kind"] != "numerical"],
                     key=lambda r: -float(r.get("max_abs_weighted_gap_pp", 0) or 0))
for r in sorted_cats:
    print(f"  {r['variable']:35s} max_gap={r.get('max_abs_weighted_gap_pp', '-'):>6}pp  {r['verdict']}")
sorted_nums = sorted([r for r in verdict_rows if r["kind"] == "numerical"],
                     key=lambda r: -abs(float(r.get("cohen_d_weighted") or 0)))
for r in sorted_nums:
    print(f"  {r['variable']:35s} cohen_d={r.get('cohen_d_weighted', '-'):>7}  {r['verdict']}")
