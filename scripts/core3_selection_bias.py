"""CORE_3 selection-bias assessment — read-only.

CORE_3 = {receipts_component_sum_rs, employment_total_headcount,
          tenure_under_current_owner_at_location}

Mirrors the CORE_6 assessment: cohort counts, weighted coverage, categorical +
numerical comparisons, and a cross-comparison against the CORE_6 excluded set.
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
OUT = ROOT / "reports/preprocessing/core3_assessment"
OUT.mkdir(parents=True, exist_ok=True)
L2 = 712_651

CORE_3 = [
    "receipts_component_sum_rs",
    "employment_total_headcount",
    "tenure_under_current_owner_at_location",
]
CORE_6 = CORE_3 + [
    "opex_total_rs",
    "gross_value_added_market_rs",
    "fixed_assets_owned_market_value_rs",
]

CAT_VARS = {
    "ownership_form":                   {"kind": "nominal"},
    "b2i213_establishment_type":        {"kind": "binary"},
    "b2i216_nature_of_operation":       {"kind": "nominal"},
    "b2i201_mixed_activity":            {"kind": "binary"},
    "b2i219_audited_books":             {"kind": "binary"},
    "b2i220_is_exporter":               {"kind": "binary"},
    "b2i222_uses_computer":             {"kind": "binary"},
    "b2i223_uses_internet":             {"kind": "binary"},
    "b2i227_has_any_registration":      {"kind": "binary"},
    "is_non_market_establishment":      {"kind": "binary"},
    "nic_section_letter":               {"kind": "nominal"},
    "nssreg":                            {"kind": "nominal"},
    "sec":                               {"kind": "binary"},
}
NUM_VARS = {
    "b2i217_months_operated":            "integer 1-12",
    "b2i218_hours_per_day":              "integer 0-24",
    "b2i208_count_other_activities":     "integer 0-5",
}

NEED = CORE_6 + ["mlt", "fsu", "segno", "sss", "estno",
                   "b2i215", "b2i214",
                   "ownership_form", "b2i213", "b2i216", "b2i201", "b2i219",
                   "b2i220", "b2i222", "b2i223", "b2i227", "b2i209", "b2i202a",
                   "b2i202b", "b2i217", "b2i218", "b2i208", "nssreg", "sec"]
print("loading master columns ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == L2

m["is_non_market_establishment"] = ((m["b2i209"].astype("Int64") == 1)
                                      | (m["b2i202b"].astype("Int64") == 70100))
sys.path.insert(0, str(ROOT / "src"))
from schememmatch.nic_sections import nic_division_to_section
m["nic_section_letter"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
m = m.rename(columns={"b2i213": "b2i213_establishment_type",
                         "b2i216": "b2i216_nature_of_operation",
                         "b2i201": "b2i201_mixed_activity",
                         "b2i219": "b2i219_audited_books",
                         "b2i220": "b2i220_is_exporter",
                         "b2i222": "b2i222_uses_computer",
                         "b2i223": "b2i223_uses_internet",
                         "b2i227": "b2i227_has_any_registration",
                         "b2i217": "b2i217_months_operated",
                         "b2i218": "b2i218_hours_per_day",
                         "b2i208": "b2i208_count_other_activities"})

inc3 = m[CORE_3].notna().all(axis=1)
exc3 = ~inc3
inc6 = m[CORE_6].notna().all(axis=1)
exc6 = ~inc6

n_inc3 = int(inc3.sum()); n_exc3 = int(exc3.sum())
print(f"CORE_3 included={n_inc3:,}  excluded={n_exc3:,}  total={L2:,}")
assert n_inc3 + n_exc3 == L2

# Diagnostic: exclusion drivers (which of the 3 features is NaN)
drivers = {c: int(m[c].isna().sum()) for c in CORE_3}
# Verify: tenure NaN count vs b2i215 invalid+missing count
yr = pd.to_numeric(m["b2i215"], errors="coerce")
invalid_year = (yr.isna() | (yr < 1900) | (yr > 2025)).sum()
print(f"tenure NaN={drivers['tenure_under_current_owner_at_location']}  "
      f"invalid b2i215 cohort={invalid_year}  match={int(invalid_year) == drivers['tenure_under_current_owner_at_location']}")

with (OUT / "cohort_counts.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["cohort", "n_rows", "pct_of_L2"])
    w.writerow(["CORE_3 included", n_inc3, round(100*n_inc3/L2, 4)])
    w.writerow(["CORE_3 excluded", n_exc3, round(100*n_exc3/L2, 4)])
    w.writerow(["L2 total", L2, 100.0])
    for c, n in drivers.items():
        w.writerow([f"  (diagnostic) {c} null count", n, round(100*n/L2, 4)])
print(f"wrote {OUT/'cohort_counts.csv'}")

# ---------------------------------------------------------------------------
# Weighted coverage
# ---------------------------------------------------------------------------
mlt = pd.to_numeric(m["mlt"], errors="coerce").astype("Float64")
total = float(mlt.sum())
inc_w = float(mlt[inc3].sum())
exc_w = float(mlt[exc3].sum())
with (OUT / "weighted_coverage.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["measure", "value"])
    w.writerow(["sum(mlt) total", total])
    w.writerow(["sum(mlt) included", inc_w])
    w.writerow(["sum(mlt) excluded", exc_w])
    w.writerow(["included weighted share (%)", round(100*inc_w/total, 4)])
    w.writerow(["excluded weighted share (%)", round(100*exc_w/total, 4)])
print(f"wrote {OUT/'weighted_coverage.csv'}")
print(f"  included weighted share = {100*inc_w/total:.4f}%")
print(f"  excluded weighted share = {100*exc_w/total:.4f}%")

# ---------------------------------------------------------------------------
# Categorical / numerical comparisons
# ---------------------------------------------------------------------------
def _w_pct(series, weights):
    out = {}
    tw = weights.sum()
    if tw == 0: return out
    for c, grp in series.groupby(series, dropna=False):
        out[c if not pd.isna(c) else "NA"] = 100.0 * float(weights.loc[grp.index].sum()) / float(tw)
    return out

cat_rows = []
for col, meta in CAT_VARS.items():
    inc_vals = m.loc[inc3, col]; exc_vals = m.loc[exc3, col]
    inc_wt = mlt[inc3]; exc_wt = mlt[exc3]
    inc_pct_u = inc_vals.value_counts(normalize=True, dropna=False) * 100
    exc_pct_u = exc_vals.value_counts(normalize=True, dropna=False) * 100
    inc_pct_w = _w_pct(inc_vals, inc_wt)
    exc_pct_w = _w_pct(exc_vals, exc_wt)
    all_cats = sorted(set(inc_pct_u.index) | set(exc_pct_u.index) | set(inc_pct_w) | set(exc_pct_w),
                        key=lambda x: str(x))
    for cat in all_cats:
        pui = float(inc_pct_u.get(cat, 0)); pue = float(exc_pct_u.get(cat, 0))
        pwi = float(inc_pct_w.get(cat, 0)); pwe = float(exc_pct_w.get(cat, 0))
        cat_rows.append({"variable": col, "kind": meta["kind"], "category": cat,
                           "included_pct_unweighted": round(pui, 3),
                           "excluded_pct_unweighted": round(pue, 3),
                           "gap_pp_unweighted": round(pui - pue, 3),
                           "included_pct_weighted": round(pwi, 3),
                           "excluded_pct_weighted": round(pwe, 3),
                           "gap_pp_weighted": round(pwi - pwe, 3)})
with (OUT / "categorical_comparison.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(cat_rows[0].keys()))
    w.writeheader()
    for r in cat_rows: w.writerow(r)
print(f"wrote {OUT/'categorical_comparison.csv'}: {len(cat_rows)} rows")

def _wmean(x, w):
    return float((x*w).sum()/w.sum()) if w.sum() else float("nan")
def _wsd(x, w):
    if w.sum() == 0: return float("nan")
    mu = _wmean(x, w); return float(np.sqrt(((x-mu)**2*w).sum()/w.sum()))
def _wq(x, w, q):
    if len(x) == 0: return float("nan")
    i = np.argsort(x); x = x[i]; w = w[i]
    cw = np.cumsum(w); pos = q*cw[-1]
    idx = np.searchsorted(cw, pos)
    if idx >= len(x): idx = len(x)-1
    return float(x[idx])

num_rows = []
for col, descr in NUM_VARS.items():
    iv = pd.to_numeric(m.loc[inc3, col], errors="coerce")
    ev = pd.to_numeric(m.loc[exc3, col], errors="coerce")
    iw = mlt[inc3]; ew = mlt[exc3]
    i_arr = iv.dropna().to_numpy(); i_w = iw.loc[iv.dropna().index].to_numpy(dtype=float)
    e_arr = ev.dropna().to_numpy(); e_w = ew.loc[ev.dropna().index].to_numpy(dtype=float)
    i_mu_u = float(np.mean(i_arr)) if i_arr.size else float("nan")
    e_mu_u = float(np.mean(e_arr)) if e_arr.size else float("nan")
    i_med_u = float(np.median(i_arr)) if i_arr.size else float("nan")
    e_med_u = float(np.median(e_arr)) if e_arr.size else float("nan")
    i_mu_w = _wmean(i_arr, i_w); e_mu_w = _wmean(e_arr, e_w)
    i_med_w = _wq(i_arr, i_w, 0.5); e_med_w = _wq(e_arr, e_w, 0.5)
    i_sd_u = float(np.std(i_arr)) if i_arr.size else float("nan")
    e_sd_u = float(np.std(e_arr)) if e_arr.size else float("nan")
    pooled_u = float(np.sqrt((i_sd_u**2 + e_sd_u**2)/2))
    d_u = (i_mu_u - e_mu_u)/pooled_u if pooled_u > 0 else float("nan")
    i_sd_w = _wsd(i_arr, i_w); e_sd_w = _wsd(e_arr, e_w)
    pooled_w = float(np.sqrt((i_sd_w**2 + e_sd_w**2)/2))
    d_w = (i_mu_w - e_mu_w)/pooled_w if pooled_w > 0 else float("nan")
    num_rows.append({"variable": col, "description": descr,
                       "n_included": int(i_arr.size), "n_excluded": int(e_arr.size),
                       "included_mean_unweighted": round(i_mu_u, 4),
                       "excluded_mean_unweighted": round(e_mu_u, 4),
                       "included_median_unweighted": round(i_med_u, 4),
                       "excluded_median_unweighted": round(e_med_u, 4),
                       "cohen_d_unweighted": round(d_u, 4) if np.isfinite(d_u) else "",
                       "included_mean_weighted": round(i_mu_w, 4),
                       "excluded_mean_weighted": round(e_mu_w, 4),
                       "included_median_weighted": round(i_med_w, 4),
                       "excluded_median_weighted": round(e_med_w, 4),
                       "cohen_d_weighted": round(d_w, 4) if np.isfinite(d_w) else ""})
with (OUT / "numerical_comparison.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(num_rows[0].keys()))
    w.writeheader()
    for r in num_rows: w.writerow(r)
print(f"wrote {OUT/'numerical_comparison.csv'}: {len(num_rows)} rows")

# Per-variable verdict
MATCAT = 5.0; MATNUM = 0.20
verdict_rows = []
cat_by_var = {}
for r in cat_rows: cat_by_var.setdefault(r["variable"], []).append(abs(r["gap_pp_weighted"]))
for v, gs in cat_by_var.items():
    mx = max(gs)
    verd = "MATERIAL" if mx > MATCAT else ("minor" if mx > 1 else "negligible")
    verdict_rows.append({"variable": v, "kind": CAT_VARS[v]["kind"],
                          "max_abs_weighted_gap_pp": round(mx, 3),
                          "cohen_d_weighted": "", "verdict": verd})
for r in num_rows:
    cd = r.get("cohen_d_weighted", "")
    d = abs(float(cd)) if cd != "" else 0.0
    verd = "MATERIAL" if d > MATNUM else ("minor" if d > 0.1 else "negligible")
    verdict_rows.append({"variable": r["variable"], "kind": "numerical",
                          "max_abs_weighted_gap_pp": "",
                          "cohen_d_weighted": cd, "verdict": verd})
with (OUT / "per_variable_verdict.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(verdict_rows[0].keys()))
    w.writeheader()
    for r in verdict_rows: w.writerow(r)
print(f"wrote {OUT/'per_variable_verdict.csv'}: {len(verdict_rows)} rows")

print("\n=== verdict summary ===")
for r in sorted([x for x in verdict_rows if x['kind'] != 'numerical'],
                 key=lambda x: -float(x.get('max_abs_weighted_gap_pp', 0) or 0)):
    print(f"  {r['variable']:35s} max_gap={r['max_abs_weighted_gap_pp']:>6}pp  {r['verdict']}")
for r in [x for x in verdict_rows if x['kind'] == 'numerical']:
    print(f"  {r['variable']:35s} cohen_d={r['cohen_d_weighted']:>7}  {r['verdict']}")

# ---------------------------------------------------------------------------
# CORE_3 excluded vs CORE_6 excluded
# ---------------------------------------------------------------------------
# What fraction of CORE_6 excluded (45,131) is also CORE_3 excluded (2,168)?
core6_only = exc6 & inc3           # in CORE_6 excluded but CORE_3 included
core3_only = inc6 & exc3            # impossible since CORE_3 ⊂ CORE_6
both_exc = exc6 & exc3              # CORE_6 and CORE_3 both excluded
assert int(core3_only.sum()) == 0, "CORE_3 is subset of CORE_6 by definition"
print(f"\ncohort overlap:")
print(f"  CORE_6 excluded, CORE_3 included (recovered by relaxation): {int(core6_only.sum()):,}")
print(f"  CORE_6 excluded AND CORE_3 excluded (remain excluded):     {int(both_exc.sum()):,}")
print(f"  of 45,131 CORE_6 excluded: {int(core6_only.sum())/45131*100:.2f}% recovered by CORE_3")

# Compose composition of the newly-RECOVERED cohort (core6_excl & core3_incl)
rec_rows = []
recovered = m.loc[core6_only]
if len(recovered):
    # Ownership distribution of the recovered set
    for cat, cnt in recovered["ownership_form"].value_counts().items():
        rec_rows.append({"dimension": "ownership_form", "category": cat, "n_recovered": int(cnt),
                           "pct_of_recovered": round(100*cnt/len(recovered), 3)})
    for cat, cnt in recovered["nic_section_letter"].value_counts().items():
        rec_rows.append({"dimension": "nic_section_letter", "category": cat, "n_recovered": int(cnt),
                           "pct_of_recovered": round(100*cnt/len(recovered), 3)})
    for cat, cnt in recovered["is_non_market_establishment"].value_counts().items():
        rec_rows.append({"dimension": "is_non_market_establishment", "category": str(cat), "n_recovered": int(cnt),
                           "pct_of_recovered": round(100*cnt/len(recovered), 3)})
with (OUT / "recovery_from_CORE6_to_CORE3.csv").open("w", newline="",
                                                          encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rec_rows[0].keys()))
    w.writeheader()
    for r in rec_rows: w.writerow(r)
print(f"wrote {OUT/'recovery_from_CORE6_to_CORE3.csv'}: {len(rec_rows)} rows")
