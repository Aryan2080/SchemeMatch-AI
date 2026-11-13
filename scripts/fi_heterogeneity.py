"""FI (Financial Intermediation) heterogeneity assessment — read-only.

Compares SHG (23,137) vs NIC-K-only (2,760) on the 10 proposed FI features.
Evaluates loan-coverage complete-case impact on the FI cohort.

Writes CSVs under reports/preprocessing/specialist_cohorts/.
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
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch.nic_sections import nic_division_to_section

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT = ROOT / "reports/preprocessing/specialist_cohorts"
OUT.mkdir(parents=True, exist_ok=True)

# Proposed FI features (10) + stratification variables
FI_FEATURES_NUM = [
    "receipts_component_sum_rs",
    "tenure_under_current_owner_at_location",
    "outstanding_loan_total_rs",
    "outstanding_loan_interest_total_rs",
    "loans_source_count",
    "opex_total_rs",
    "fixed_assets_owned_market_value_rs",
]
FI_FEATURES_CAT = [
    "loans_collateral_free_or_subsidized_any",  # boolean
    "b2i211",                                     # banking arrangement
    "b2i220",                                     # exporter
]
NEED = (FI_FEATURES_NUM + FI_FEATURES_CAT + [
    "fsu", "segno", "sss", "estno", "mlt",
    "ownership_form", "b2i202a", "b2i202b", "b2i209"])

print("loading master cols ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
L2 = len(m)
assert L2 == 712_651

m["nic_section"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
is_shg = (m["ownership_form"] == "SHG")
is_nick = (m["nic_section"] == "K")
is_fi = is_nick            # Financial Intermediation cohort = all NIC-K
is_shg_in_fi = is_shg & is_fi
is_nickonly = is_nick & ~is_shg
mlt = pd.to_numeric(m["mlt"], errors="coerce").astype("Float64")

print(f"FI cohort size:         {int(is_fi.sum()):,}")
print(f"  SHG subcohort:        {int(is_shg_in_fi.sum()):,}")
print(f"  NIC-K-only subcohort: {int(is_nickonly.sum()):,}")
print(f"  SHG + NIC-K-only =    {int(is_shg_in_fi.sum()) + int(is_nickonly.sum()):,} (should equal FI cohort)")

# ---------------------------------------------------------------------------
# Numerical comparisons: SHG vs NIC-K-only on each FI feature
# ---------------------------------------------------------------------------
def _wmean(x, w): return float((x*w).sum()/w.sum()) if w.sum() else float("nan")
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
for col in FI_FEATURES_NUM:
    for cohort_name, mask in [("SHG", is_shg_in_fi), ("NIC-K-only", is_nickonly)]:
        v = pd.to_numeric(m.loc[mask, col], errors="coerce")
        w = mlt[mask]
        n_total = int(mask.sum())
        n_non_null = int(v.notna().sum())
        pct_cov = round(100.0 * n_non_null / n_total, 3) if n_total else 0.0
        a = v.dropna().to_numpy()
        wa = w.loc[v.dropna().index].to_numpy(dtype=float)
        if a.size > 0:
            mean_u = float(np.mean(a))
            med_u = float(np.median(a))
            mean_w = _wmean(a, wa)
            med_w = _wq(a, wa, 0.5)
            p25_w = _wq(a, wa, 0.25)
            p75_w = _wq(a, wa, 0.75)
            sd_w = _wsd(a, wa)
        else:
            mean_u = med_u = mean_w = med_w = p25_w = p75_w = sd_w = float("nan")
        num_rows.append({
            "feature": col, "cohort": cohort_name,
            "n_rows": n_total, "n_non_null": n_non_null, "pct_coverage": pct_cov,
            "mean_unweighted": round(mean_u, 3) if np.isfinite(mean_u) else "",
            "median_unweighted": round(med_u, 3) if np.isfinite(med_u) else "",
            "mean_weighted": round(mean_w, 3) if np.isfinite(mean_w) else "",
            "median_weighted": round(med_w, 3) if np.isfinite(med_w) else "",
            "p25_weighted": round(p25_w, 3) if np.isfinite(p25_w) else "",
            "p75_weighted": round(p75_w, 3) if np.isfinite(p75_w) else "",
            "sd_weighted": round(sd_w, 3) if np.isfinite(sd_w) else "",
        })

# Compute Cohen's d across cohorts per feature (weighted)
eff_rows = []
for col in FI_FEATURES_NUM:
    rows_col = [r for r in num_rows if r["feature"] == col]
    s = next(r for r in rows_col if r["cohort"] == "SHG")
    n = next(r for r in rows_col if r["cohort"] == "NIC-K-only")
    try:
        s_mu, n_mu = float(s["mean_weighted"]), float(n["mean_weighted"])
        s_sd, n_sd = float(s["sd_weighted"]), float(n["sd_weighted"])
        pooled = float(np.sqrt((s_sd**2 + n_sd**2)/2))
        d = (s_mu - n_mu)/pooled if pooled > 0 else float("nan")
    except (ValueError, TypeError):
        d = float("nan")
    verd = "MATERIAL" if np.isfinite(d) and abs(d) > 0.20 else ("minor" if np.isfinite(d) and abs(d) > 0.10 else "negligible")
    eff_rows.append({
        "feature": col, "cohen_d_weighted": round(d, 4) if np.isfinite(d) else "",
        "verdict": verd, "shg_median": s["median_weighted"], "nickonly_median": n["median_weighted"],
    })

with (OUT / "fi_heterogeneity_numerical.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(num_rows[0].keys()))
    w.writeheader()
    for r in num_rows: w.writerow(r)
with (OUT / "fi_heterogeneity_effect_size.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(eff_rows[0].keys()))
    w.writeheader()
    for r in eff_rows: w.writerow(r)
print(f"\nwrote {OUT/'fi_heterogeneity_numerical.csv'}: {len(num_rows)} rows")
print(f"wrote {OUT/'fi_heterogeneity_effect_size.csv'}: {len(eff_rows)} rows")

print("\n=== numerical FI features: SHG vs NIC-K-only ===")
print(f"{'feature':48s} {'cov SHG':>8s} {'cov Nko':>8s} {'med SHG (w)':>14s} {'med Nko (w)':>14s} {'cohen d':>8s}  verdict")
for e in eff_rows:
    s = next(r for r in num_rows if r["feature"] == e["feature"] and r["cohort"] == "SHG")
    n = next(r for r in num_rows if r["feature"] == e["feature"] and r["cohort"] == "NIC-K-only")
    print(f"  {e['feature']:46s} {s['pct_coverage']:>7.2f}% {n['pct_coverage']:>7.2f}% "
          f"{str(s['median_weighted']):>14s} {str(n['median_weighted']):>14s} "
          f"{str(e['cohen_d_weighted']):>8s}  {e['verdict']}")

# ---------------------------------------------------------------------------
# Categorical FI features: within-cohort shares
# ---------------------------------------------------------------------------
cat_rows = []
for col in FI_FEATURES_CAT:
    for cohort_name, mask in [("SHG", is_shg_in_fi), ("NIC-K-only", is_nickonly)]:
        v = m.loc[mask, col]
        w = mlt[mask]
        n_total = int(mask.sum())
        n_nn = int(v.notna().sum())
        shares_u = v.value_counts(normalize=True, dropna=False) * 100
        shares_w = {}
        twt = w.sum()
        if twt > 0:
            for cat, grp in v.groupby(v, dropna=False):
                shares_w[cat if not pd.isna(cat) else "NA"] = 100.0 * float(w.loc[grp.index].sum()) / float(twt)
        for cat in sorted(set(shares_u.index) | set(shares_w.keys()), key=lambda x: str(x)):
            cat_rows.append({
                "feature": col, "cohort": cohort_name, "category": cat,
                "n_cohort": n_total, "n_non_null": n_nn, "pct_coverage": round(100*n_nn/n_total, 3) if n_total else 0,
                "pct_within_cohort_unweighted": round(float(shares_u.get(cat, 0)), 3),
                "pct_within_cohort_weighted": round(float(shares_w.get(cat, 0)), 3),
            })
with (OUT / "fi_heterogeneity_categorical.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(cat_rows[0].keys()))
    w.writeheader()
    for r in cat_rows: w.writerow(r)
print(f"wrote {OUT/'fi_heterogeneity_categorical.csv'}: {len(cat_rows)} rows")

# ---------------------------------------------------------------------------
# Complete-case eligibility on the FI cohort across different feature subsets
# ---------------------------------------------------------------------------
all_fi = FI_FEATURES_NUM + FI_FEATURES_CAT
fi_df = m[is_fi].copy()
sub_scenarios = [
    ("full 10 FI features", all_fi),
    ("exclude loan features (receipts+tenure+banking+exporter+opex+fixed-owned)",
       ["receipts_component_sum_rs", "tenure_under_current_owner_at_location",
        "b2i211", "b2i220", "opex_total_rs", "fixed_assets_owned_market_value_rs"]),
    ("only receipts + tenure + banking + exporter",
       ["receipts_component_sum_rs", "tenure_under_current_owner_at_location",
        "b2i211", "b2i220"]),
    ("loan features only (outstanding + interest + source_count + cf)",
       ["outstanding_loan_total_rs", "outstanding_loan_interest_total_rs",
        "loans_source_count", "loans_collateral_free_or_subsidized_any"]),
]
elig_rows = []
for name, cols in sub_scenarios:
    for cohort_name, mask_in_fi in [("FI (all)", fi_df.index),
                                         ("SHG", fi_df[fi_df["ownership_form"] == "SHG"].index),
                                         ("NIC-K-only", fi_df[fi_df["ownership_form"] != "SHG"].index)]:
        sub = fi_df.loc[mask_in_fi]
        n = len(sub)
        complete = int(sub[cols].notna().all(axis=1).sum())
        pct = round(100.0 * complete / n, 3) if n else 0.0
        elig_rows.append({"scenario": name, "cohort": cohort_name,
                            "n_cohort": n, "complete_case": complete, "pct_complete": pct})
with (OUT / "fi_complete_case_scenarios.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(elig_rows[0].keys()))
    w.writeheader()
    for r in elig_rows: w.writerow(r)
print(f"\nwrote {OUT/'fi_complete_case_scenarios.csv'}: {len(elig_rows)} rows")
print("\n=== FI complete-case scenarios ===")
for r in elig_rows:
    print(f"  [{r['scenario'][:60]:60s}] {r['cohort']:12s} n={r['n_cohort']:>6,}  "
          f"complete={r['complete_case']:>6,}  ({r['pct_complete']}%)")
