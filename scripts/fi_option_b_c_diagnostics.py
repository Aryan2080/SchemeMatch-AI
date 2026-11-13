"""Option B / Option C diagnostics for the FI specialist cohort — read-only.

Option B: 4-feature minimal set — receipts, tenure, banking, exporter.
Option C: NaN-tolerant Gower on all 10 FI features (sensitivity).

Writes to reports/preprocessing/specialist_cohorts/:
- fi_option_b_coverage_per_group.csv  — per-cohort coverage & complete-case
- fi_option_b_feature_distribution.csv — per-cohort weighted distribution
- fi_option_c_pairwise_overlap_sim.csv — simulated pairwise valid-feature counts
- fi_option_c_pairwise_overlap_summary.csv — min / mean / median overlap by pair type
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

SEED = 20_261_109

OPT_B = [
    "receipts_component_sum_rs",
    "tenure_under_current_owner_at_location",
    "b2i211",
    "b2i220",
]
OPT_C = OPT_B + [
    "outstanding_loan_total_rs",
    "outstanding_loan_interest_total_rs",
    "loans_source_count",
    "loans_collateral_free_or_subsidized_any",
    "opex_total_rs",
    "fixed_assets_owned_market_value_rs",
]

NEED = OPT_C + ["mlt", "ownership_form", "b2i202a"]

print("loading master cols ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == 712_651

m["nic_section"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
is_shg = m["ownership_form"] == "SHG"
is_fi = m["nic_section"] == "K"
is_shg_fi = is_shg & is_fi
is_nkonly = is_fi & ~is_shg
mlt = pd.to_numeric(m["mlt"], errors="coerce").astype("Float64")

print(f"FI = {int(is_fi.sum()):,}  (SHG = {int(is_shg_fi.sum()):,}  NIC-K-only = {int(is_nkonly.sum()):,})")

# ---------------------------------------------------------------------------
# Option B per-group coverage, counts, percentages, weighted
# ---------------------------------------------------------------------------
rows = []
for col in OPT_B:
    for cohort, mask in [("FI (all)", is_fi), ("SHG", is_shg_fi), ("NIC-K-only", is_nkonly)]:
        n_rows = int(mask.sum())
        v = m.loc[mask, col]
        nn = int(v.notna().sum())
        w = mlt[mask]
        tw = float(w.sum())
        wnn = float(w.loc[v.dropna().index].sum())
        rows.append({
            "feature": col, "cohort": cohort,
            "n_rows": n_rows, "n_non_null": nn,
            "pct_coverage_unweighted": round(100.0 * nn / n_rows, 4) if n_rows else 0.0,
            "pct_coverage_weighted":   round(100.0 * wnn / tw, 4) if tw else 0.0,
            "sum_mlt": round(tw, 1),
            "sum_mlt_nonnull": round(wnn, 1),
        })

with (OUT / "fi_option_b_coverage_per_group.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows: w.writerow(r)
print(f"wrote {OUT/'fi_option_b_coverage_per_group.csv'}: {len(rows)} rows")

# ---------------------------------------------------------------------------
# Option B complete-case per-group (all 4 features non-null)
# ---------------------------------------------------------------------------
fi = m[is_fi].copy()
mask_cc = fi[OPT_B].notna().all(axis=1)
complete_rows = []
for cohort, submask_in_fi in [("FI (all)", np.ones(len(fi), dtype=bool)),
                              ("SHG", (fi["ownership_form"] == "SHG").to_numpy()),
                              ("NIC-K-only", (fi["ownership_form"] != "SHG").to_numpy())]:
    n = int(submask_in_fi.sum())
    cc = int((mask_cc & submask_in_fi).sum())
    pct_u = round(100.0 * cc / n, 4) if n else 0.0
    w = pd.to_numeric(fi.loc[submask_in_fi, "mlt"], errors="coerce")
    w_cc = pd.to_numeric(fi.loc[mask_cc & submask_in_fi, "mlt"], errors="coerce")
    tw = float(w.sum()); twcc = float(w_cc.sum())
    pct_w = round(100.0 * twcc / tw, 4) if tw else 0.0
    complete_rows.append({
        "scenario": "Option B all 4 features non-null", "cohort": cohort,
        "n_cohort": n, "complete_case": cc,
        "pct_unweighted": pct_u, "pct_weighted": pct_w,
    })
with (OUT / "fi_option_b_complete_case_per_group.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(complete_rows[0].keys()))
    w.writeheader()
    for r in complete_rows: w.writerow(r)
print(f"wrote {OUT/'fi_option_b_complete_case_per_group.csv'}: {len(complete_rows)} rows")
print("\n=== Option B complete-case per group ===")
for r in complete_rows:
    print(f"  {r['cohort']:12s} n={r['n_cohort']:>6,} complete={r['complete_case']:>6,} "
          f"({r['pct_unweighted']}% u / {r['pct_weighted']}% w)")

# ---------------------------------------------------------------------------
# Option B categorical distribution within cohorts (b2i211, b2i220)
# ---------------------------------------------------------------------------
dist_rows = []
for col in ("b2i211", "b2i220"):
    for cohort, mask in [("SHG", is_shg_fi), ("NIC-K-only", is_nkonly)]:
        v = m.loc[mask, col]
        w = mlt[mask]
        tw = float(w.sum())
        for cat in sorted(v.dropna().unique(), key=lambda x: str(x)):
            idx = v[v == cat].index
            n = int((v == cat).sum())
            twn = float(w.loc[idx].sum())
            dist_rows.append({
                "feature": col, "cohort": cohort, "category": str(cat),
                "n_rows": n,
                "pct_within_cohort_unweighted": round(100.0 * n / int(mask.sum()), 4),
                "pct_within_cohort_weighted":   round(100.0 * twn / tw, 4) if tw else 0.0,
            })
with (OUT / "fi_option_b_feature_distribution.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(dist_rows[0].keys()))
    w.writeheader()
    for r in dist_rows: w.writerow(r)
print(f"wrote {OUT/'fi_option_b_feature_distribution.csv'}: {len(dist_rows)} rows")

# ---------------------------------------------------------------------------
# Option C pairwise-overlap simulation
# For each pair of establishments (i, j), the "valid-feature overlap" in Gower
# is the count of features where BOTH have non-null values.
# Draw a stratified sample, compute the overlap matrix, summarise by pair-type.
# ---------------------------------------------------------------------------
print("\nOption C pairwise-overlap simulation ...")
rng = np.random.default_rng(SEED)
fi_df = m[is_fi].reset_index(drop=True)
# Stratified sample: 2000 SHG + 2000 NIC-K-only (if available)
shg_idx = fi_df.index[fi_df["ownership_form"] == "SHG"].to_numpy()
nko_idx = fi_df.index[fi_df["ownership_form"] != "SHG"].to_numpy()
n_shg_s = min(2000, len(shg_idx))
n_nko_s = min(2000, len(nko_idx))
shg_s = rng.choice(shg_idx, size=n_shg_s, replace=False)
nko_s = rng.choice(nko_idx, size=n_nko_s, replace=False)
sample = np.concatenate([shg_s, nko_s])
group = np.array(["SHG"] * len(shg_s) + ["NKO"] * len(nko_s))
print(f"  sample: {len(sample)}  (SHG={len(shg_s)}, NIC-K-only={len(nko_s)})")

# Build an availability bitmap (rows x features) for OPT_C features
avail = fi_df.loc[sample, OPT_C].notna().to_numpy(dtype=np.int8)  # (N, 10)
# Pairwise overlap counts = avail @ avail.T
print("  computing pairwise overlap ...")
overlap = avail.astype(np.int16) @ avail.astype(np.int16).T  # (N, N) int16
print(f"  overlap matrix shape: {overlap.shape}  dtype={overlap.dtype}  "
      f"size={overlap.nbytes/1024/1024:.1f} MB")

# Summarise by pair type
N = len(sample)
# Mask of each pair-type on the i<j upper triangle
iu, ju = np.triu_indices(N, k=1)
pair_type = np.where(
    (group[iu] == "SHG") & (group[ju] == "SHG"), "SHG-SHG",
    np.where((group[iu] == "NKO") & (group[ju] == "NKO"), "NKO-NKO", "MIXED"))
ov = overlap[iu, ju]

summary = []
for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
    mask = pair_type == pt
    v = ov[mask]
    summary.append({
        "pair_type": pt, "n_pairs": int(mask.sum()),
        "min_overlap": int(v.min()) if v.size else 0,
        "p01_overlap": float(np.percentile(v, 1)) if v.size else 0.0,
        "p05_overlap": float(np.percentile(v, 5)) if v.size else 0.0,
        "median_overlap": float(np.median(v)) if v.size else 0.0,
        "mean_overlap": float(np.mean(v)) if v.size else 0.0,
        "max_overlap": int(v.max()) if v.size else 0,
        "pct_pairs_overlap_lt_3": float(100.0 * (v < 3).sum() / mask.sum()) if mask.sum() else 0.0,
        "pct_pairs_overlap_lt_4": float(100.0 * (v < 4).sum() / mask.sum()) if mask.sum() else 0.0,
    })
with (OUT / "fi_option_c_pairwise_overlap_summary.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
    w.writeheader()
    for r in summary: w.writerow(r)
print(f"wrote {OUT/'fi_option_c_pairwise_overlap_summary.csv'}: {len(summary)} rows")

# Also emit a small per-sample feature-count histogram
hist = []
per_row_count = avail.sum(axis=1)
for g in ("SHG", "NKO"):
    gm = group == g
    counts = per_row_count[gm]
    for k in range(len(OPT_C) + 1):
        hist.append({
            "cohort": "SHG" if g == "SHG" else "NIC-K-only",
            "available_features_per_row": k,
            "n_rows_in_sample_with_this_count": int((counts == k).sum()),
            "pct_rows_in_sample": round(100.0 * (counts == k).sum() / max(gm.sum(), 1), 4),
        })
with (OUT / "fi_option_c_per_row_feature_count_hist.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(hist[0].keys()))
    w.writeheader()
    for r in hist: w.writerow(r)
print(f"wrote {OUT/'fi_option_c_per_row_feature_count_hist.csv'}: {len(hist)} rows")

print("\n=== Option C pairwise-overlap summary (upper triangle of {N}x{N} sample) ===".replace("{N}", str(N)))
for r in summary:
    print(f"  {r['pair_type']:9s} n_pairs={r['n_pairs']:>8,}  "
          f"min={r['min_overlap']}  p01={r['p01_overlap']}  p05={r['p05_overlap']}  "
          f"med={r['median_overlap']}  mean={r['mean_overlap']:.2f}  max={r['max_overlap']}  "
          f"<3: {r['pct_pairs_overlap_lt_3']:.2f}%  <4: {r['pct_pairs_overlap_lt_4']:.2f}%")
