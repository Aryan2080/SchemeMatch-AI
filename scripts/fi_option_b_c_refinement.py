"""Option B feature-contribution audit + Option C weighted-overlap diagnostics.

Read-only. Does NOT build the Option B matrix or the Option C distance matrix.
Operates on a reproducible stratified pair sample to estimate per-conceptual-feature
contributions to squared Euclidean distance (Option B) and weighted-overlap shares
(Option C). All outputs land under reports/preprocessing/specialist_cohorts/.

Reproducibility: random seed 20261109, documented stratified sample of
2,000 SHG + 2,000 NIC-K-only = 4,000 rows; upper-triangle pair count = 7,998,000.
"""
from __future__ import annotations
import csv, io, json, os, sys
from pathlib import Path

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


class _RobustScaler:
    """Minimal RobustScaler: center = median, scale = IQR (q75 - q25); numpy only."""

    def __init__(self):
        self.center_ = None
        self.scale_ = None

    def fit(self, x: np.ndarray) -> "_RobustScaler":
        x = np.asarray(x, dtype=float).ravel()
        self.center_ = np.array([np.median(x)])
        q25, q75 = np.percentile(x, [25, 75])
        s = q75 - q25
        self.scale_ = np.array([s if s > 0 else 1.0])
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=float)
        return (x - self.center_[0]) / self.scale_[0]


RobustScaler = _RobustScaler

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch.nic_sections import nic_division_to_section

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT = ROOT / "reports/preprocessing/specialist_cohorts"
OUT.mkdir(parents=True, exist_ok=True)

SEED = 20_261_109
N_PER_SUBCOHORT = 2_000

OPT_B_NUM = ["receipts_component_sum_rs", "tenure_under_current_owner_at_location"]
OPT_B_CAT_BANKING = "b2i211"  # 3 levels
OPT_B_CAT_EXPORTER = "b2i220"  # 2 levels

OPT_C_NUM_EXTRA = [
    "opex_total_rs", "fixed_assets_owned_market_value_rs",
    "outstanding_loan_total_rs", "outstanding_loan_interest_total_rs",
    "loans_source_count",
]
OPT_C_CAT_EXTRA = ["loans_collateral_free_or_subsidized_any"]

NEED = (OPT_B_NUM + [OPT_B_CAT_BANKING, OPT_B_CAT_EXPORTER] +
        OPT_C_NUM_EXTRA + OPT_C_CAT_EXTRA +
        ["mlt", "ownership_form", "b2i202a"])

print("loading master cols ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == 712_651

m["nic_section"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
is_shg = m["ownership_form"] == "SHG"
is_fi = m["nic_section"] == "K"
is_shg_fi = is_shg & is_fi
is_nkonly = is_fi & ~is_shg

fi_df = m[is_fi].reset_index(drop=True)
print(f"FI cohort rows: {len(fi_df):,}  (SHG={int(is_shg_fi.sum()):,}  NIC-K-only={int(is_nkonly.sum()):,})")

# ---------------------------------------------------------------------------
# Draw reproducible stratified pair sample
# ---------------------------------------------------------------------------
rng = np.random.default_rng(SEED)
shg_idx = fi_df.index[fi_df["ownership_form"] == "SHG"].to_numpy()
nko_idx = fi_df.index[fi_df["ownership_form"] != "SHG"].to_numpy()
n_shg_s = min(N_PER_SUBCOHORT, len(shg_idx))
n_nko_s = min(N_PER_SUBCOHORT, len(nko_idx))
shg_s = rng.choice(shg_idx, size=n_shg_s, replace=False)
nko_s = rng.choice(nko_idx, size=n_nko_s, replace=False)
sample_idx = np.concatenate([shg_s, nko_s])
group = np.array(["SHG"] * len(shg_s) + ["NKO"] * len(nko_s))
N = len(sample_idx)
print(f"sample: {N}  (SHG={n_shg_s}  NIC-K-only={n_nko_s})")

sample = fi_df.loc[sample_idx].reset_index(drop=True)

# ---------------------------------------------------------------------------
# PART A — Option B conceptual feature-contribution audit
# ---------------------------------------------------------------------------
print("\n=== PART A — Option B conceptual feature-contribution ===")

# Only pairs where BOTH rows have all 4 Option B features non-null
opt_b_feats = OPT_B_NUM + [OPT_B_CAT_BANKING, OPT_B_CAT_EXPORTER]
opt_b_cc_mask = sample[opt_b_feats].notna().all(axis=1).to_numpy()
print(f"Option B complete-case rows in sample: {opt_b_cc_mask.sum()}/{N}")

# Transforms: log1p(receipts), sqrt(tenure); fit RobustScaler on complete-case FI (NOT just the sample)
print("fitting RobustScaler on full FI complete-case cohort (read-only, in-memory only) ...")
fi_cc_mask = fi_df[opt_b_feats].notna().all(axis=1)
receipts_cc = np.log1p(pd.to_numeric(fi_df.loc[fi_cc_mask, "receipts_component_sum_rs"], errors="coerce").to_numpy(dtype=float))
tenure_cc = np.sqrt(pd.to_numeric(fi_df.loc[fi_cc_mask, "tenure_under_current_owner_at_location"], errors="coerce").to_numpy(dtype=float))
scaler_receipts = RobustScaler().fit(receipts_cc.reshape(-1, 1))
scaler_tenure = RobustScaler().fit(tenure_cc.reshape(-1, 1))
print(f"  RobustScaler(receipts): center={scaler_receipts.center_[0]:.6f} scale={scaler_receipts.scale_[0]:.6f}")
print(f"  RobustScaler(tenure):  center={scaler_tenure.center_[0]:.6f} scale={scaler_tenure.scale_[0]:.6f}")

# Save scaler params for the record (NOT written into any approved output)
scaler_params = {
    "random_seed": SEED,
    "fit_cohort": "FI complete-case on the 4 Option B features",
    "fit_cohort_size": int(fi_cc_mask.sum()),
    "receipts_transform": "log1p then RobustScaler",
    "tenure_transform": "sqrt then RobustScaler",
    "receipts_center": float(scaler_receipts.center_[0]),
    "receipts_scale":  float(scaler_receipts.scale_[0]),
    "tenure_center":   float(scaler_tenure.center_[0]),
    "tenure_scale":    float(scaler_tenure.scale_[0]),
}
with (OUT / "fi_option_b_scaler_params_provisional.json").open("w", encoding="utf-8") as f:
    json.dump(scaler_params, f, indent=2)
print(f"wrote {OUT/'fi_option_b_scaler_params_provisional.json'}")

# Apply transforms to sample (complete-case rows only)
cc = sample[opt_b_cc_mask].copy()
cc_group = group[opt_b_cc_mask]
print(f"  complete-case sample: {len(cc)}  (SHG={(cc_group=='SHG').sum()}  NKO={(cc_group=='NKO').sum()})")

r_log = np.log1p(pd.to_numeric(cc["receipts_component_sum_rs"], errors="coerce").to_numpy(dtype=float))
r_scaled = scaler_receipts.transform(r_log.reshape(-1, 1)).ravel()
t_sqrt = np.sqrt(pd.to_numeric(cc["tenure_under_current_owner_at_location"], errors="coerce").to_numpy(dtype=float))
t_scaled = scaler_tenure.transform(t_sqrt.reshape(-1, 1)).ravel()
banking_code = cc[OPT_B_CAT_BANKING].astype(str).to_numpy()
exporter_code = cc[OPT_B_CAT_EXPORTER].astype(str).to_numpy()
exporter_bin = (exporter_code == "1").astype(np.int8)  # 1 = is_exporter

# Compute per-pair squared contributions (upper triangle)
Nc = len(cc)
iu, ju = np.triu_indices(Nc, k=1)
print(f"  pairs: {len(iu):,}")

# receipts: (r_i - r_j)^2 after RobustScaler
d_r = (r_scaled[iu] - r_scaled[ju]) ** 2
# tenure: (t_i - t_j)^2 after RobustScaler
d_t = (t_scaled[iu] - t_scaled[ju]) ** 2
# banking (one-hot 3 cols): 0 if same code, 2 if different (one 1->0 flip, one 0->1 flip)
d_b = (banking_code[iu] != banking_code[ju]).astype(np.int8) * 2
# exporter binary: (e_i - e_j)^2 in {0, 1}
d_e = (exporter_bin[iu] - exporter_bin[ju]) ** 2

total = d_r + d_t + d_b + d_e
# Avoid div-by-zero where total == 0 (identical pairs)
nz = total > 0

pair_type = np.where(
    (cc_group[iu] == "SHG") & (cc_group[ju] == "SHG"), "SHG-SHG",
    np.where((cc_group[iu] == "NKO") & (cc_group[ju] == "NKO"), "NKO-NKO", "MIXED"))

rows = []
for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
    ptm = pair_type == pt
    n = int(ptm.sum())
    if n == 0:
        continue
    for feat, v in (("receipts", d_r), ("tenure", d_t), ("banking", d_b), ("exporter", d_e)):
        vv = v[ptm]
        tot = total[ptm]
        tot_nz = tot > 0
        share = np.where(tot_nz, vv / np.where(tot_nz, tot, 1), 0.0)
        rows.append({
            "pair_type": pt, "n_pairs": n, "conceptual_feature": feat,
            "mean_squared_contribution": float(vv.mean()),
            "median_squared_contribution": float(np.median(vv)),
            "p95_squared_contribution": float(np.percentile(vv, 95)),
            "mean_share_of_total_distance": float(share[tot_nz].mean()) if tot_nz.any() else 0.0,
            "median_share_of_total_distance": float(np.median(share[tot_nz])) if tot_nz.any() else 0.0,
        })

with (OUT / "fi_option_b_feature_contribution.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows: w.writerow(r)
print(f"wrote {OUT/'fi_option_b_feature_contribution.csv'}: {len(rows)} rows")

print("\n  Mean squared contribution by pair type (Option B, 4 conceptual features):")
print(f"  {'pair_type':10s} {'feature':10s} {'mean':>10s} {'median':>10s} {'p95':>10s} {'mean_share':>12s}")
for r in rows:
    print(f"  {r['pair_type']:10s} {r['conceptual_feature']:10s} "
          f"{r['mean_squared_contribution']:>10.4f} "
          f"{r['median_squared_contribution']:>10.4f} "
          f"{r['p95_squared_contribution']:>10.4f} "
          f"{r['mean_share_of_total_distance']:>12.4f}")

# Dominance summary: which feature wins per pair type
print("\n  Dominance summary (feature with largest mean contribution per pair type):")
for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
    sub = [r for r in rows if r["pair_type"] == pt]
    if not sub: continue
    top = max(sub, key=lambda r: r["mean_squared_contribution"])
    print(f"  {pt:10s} -> {top['conceptual_feature']} (mean={top['mean_squared_contribution']:.4f})")

# Exporter rarity: how often does exporter == 1 occur in FI cohort?
exp_shg_rate = (fi_df.loc[fi_df["ownership_form"] == "SHG", "b2i220"].astype(str) == "1").mean()
exp_nko_rate = (fi_df.loc[fi_df["ownership_form"] != "SHG", "b2i220"].astype(str) == "1").mean()
print(f"\n  Exporter=='1' rate: SHG={exp_shg_rate:.6f}  NIC-K-only={exp_nko_rate:.6f}")

# ---------------------------------------------------------------------------
# PART B — Option C weighted-overlap diagnostics
# ---------------------------------------------------------------------------
print("\n=== PART B — Option C weighted-overlap ===")

OPT_C_FEATS = OPT_B_NUM + [OPT_B_CAT_BANKING, OPT_B_CAT_EXPORTER] + OPT_C_NUM_EXTRA + OPT_C_CAT_EXTRA
# Family weights (W2 = 1/sqrt(k) per family) — must match design doc §B.5
# scale (receipts, opex, fixed-assets) k=3 -> 1/sqrt(3)
# maturity (tenure) k=1 -> 1.0
# structural (b2i211, b2i220) k=2 -> 1/sqrt(2)
# credit (4 loans features) k=4 -> 0.5
import math
W = {
    "receipts_component_sum_rs": 1/math.sqrt(3),
    "opex_total_rs": 1/math.sqrt(3),
    "fixed_assets_owned_market_value_rs": 1/math.sqrt(3),
    "tenure_under_current_owner_at_location": 1.0,
    "b2i211": 1/math.sqrt(2),
    "b2i220": 1/math.sqrt(2),
    "outstanding_loan_total_rs": 0.5,
    "outstanding_loan_interest_total_rs": 0.5,
    "loans_source_count": 0.5,
    "loans_collateral_free_or_subsidized_any": 0.5,
}
assert set(W.keys()) == set(OPT_C_FEATS)
total_W = sum(W.values())
print(f"total W2 weight sum: {total_W:.4f}")

# Availability matrix (sample x 10)
avail = sample[OPT_C_FEATS].notna().to_numpy(dtype=np.float32)  # (N, 10)
# per-row available weight
w_vec = np.array([W[f] for f in OPT_C_FEATS], dtype=np.float32)
w_row = avail @ w_vec  # (N,)

# Pairwise overlap count (reused from before) and weighted overlap
iu2, ju2 = np.triu_indices(N, k=1)
overlap_count = (avail[iu2] * avail[ju2]).sum(axis=1).astype(np.int16)
overlap_weight = ((avail[iu2] * avail[ju2]) * w_vec).sum(axis=1).astype(np.float32)
weighted_share = overlap_weight / total_W

pair_type_c = np.where(
    (group[iu2] == "SHG") & (group[ju2] == "SHG"), "SHG-SHG",
    np.where((group[iu2] == "NKO") & (group[ju2] == "NKO"), "NKO-NKO", "MIXED"))

rows_c = []
for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
    ptm = pair_type_c == pt
    n = int(ptm.sum())
    ow = overlap_weight[ptm]
    ws = weighted_share[ptm]
    rows_c.append({
        "pair_type": pt, "n_pairs": n,
        "min_overlap_weight": float(ow.min()),
        "p01_overlap_weight": float(np.percentile(ow, 1)),
        "p05_overlap_weight": float(np.percentile(ow, 5)),
        "median_overlap_weight": float(np.median(ow)),
        "mean_overlap_weight": float(ow.mean()),
        "max_overlap_weight": float(ow.max()),
        "mean_weighted_share": float(ws.mean()),
        "median_weighted_share": float(np.median(ws)),
        "pct_pairs_weighted_share_lt_050": float(100.0 * (ws < 0.50).sum() / n),
        "pct_pairs_weighted_share_lt_060": float(100.0 * (ws < 0.60).sum() / n),
        "pct_pairs_weighted_share_lt_070": float(100.0 * (ws < 0.70).sum() / n),
    })

with (OUT / "fi_option_c_weighted_overlap_summary.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows_c[0].keys()))
    w.writeheader()
    for r in rows_c: w.writerow(r)
print(f"wrote {OUT/'fi_option_c_weighted_overlap_summary.csv'}: {len(rows_c)} rows")

print("\n  Pairwise weighted-share distribution by pair type (total W2 weight = {:.4f}):".format(total_W))
for r in rows_c:
    print(f"  {r['pair_type']:10s} n={r['n_pairs']:>8,}  mean_share={r['mean_weighted_share']:.4f}  "
          f"med={r['median_weighted_share']:.4f}  <0.50: {r['pct_pairs_weighted_share_lt_050']:.2f}%  "
          f"<0.60: {r['pct_pairs_weighted_share_lt_060']:.2f}%  <0.70: {r['pct_pairs_weighted_share_lt_070']:.2f}%")

# ---------------------------------------------------------------------------
# PART B.2 — Rejection rates at combined thresholds (count AND weighted share)
# ---------------------------------------------------------------------------
rej_rows = []
for min_count in (3, 4, 5, 6):
    for min_wshare in (0.0, 0.50, 0.60, 0.70):
        for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
            ptm = pair_type_c == pt
            n = int(ptm.sum())
            accept = (overlap_count[ptm] >= min_count) & (weighted_share[ptm] >= min_wshare)
            rej_rows.append({
                "pair_type": pt, "min_feature_count": min_count,
                "min_weighted_share": min_wshare,
                "n_pairs": n,
                "n_accepted": int(accept.sum()),
                "pct_accepted": round(100.0 * accept.sum() / n, 4) if n else 0.0,
                "pct_rejected": round(100.0 * (n - accept.sum()) / n, 4) if n else 0.0,
            })
with (OUT / "fi_option_c_threshold_rejection.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rej_rows[0].keys()))
    w.writeheader()
    for r in rej_rows: w.writerow(r)
print(f"wrote {OUT/'fi_option_c_threshold_rejection.csv'}: {len(rej_rows)} rows")

print("\n  Rejection rates at alternative thresholds (combined count AND weighted-share):")
for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
    print(f"  {pt}:")
    for r in [x for x in rej_rows if x["pair_type"] == pt]:
        print(f"    min_count>={r['min_feature_count']}  min_wshare>={r['min_weighted_share']:.2f}: "
              f"accepted={r['pct_accepted']:.2f}%  rejected={r['pct_rejected']:.2f}%")

# ---------------------------------------------------------------------------
# PART B.3 — Family-diversity check on accepted pairs
# For each pair that passes (count >= 4 AND wshare >= 0.60), count families represented.
# Families: scale (3 feats), maturity (1), structural (2), credit (4).
# ---------------------------------------------------------------------------
FAMILY = {
    "receipts_component_sum_rs": "scale",
    "opex_total_rs": "scale",
    "fixed_assets_owned_market_value_rs": "scale",
    "tenure_under_current_owner_at_location": "maturity",
    "b2i211": "structural",
    "b2i220": "structural",
    "outstanding_loan_total_rs": "credit",
    "outstanding_loan_interest_total_rs": "credit",
    "loans_source_count": "credit",
    "loans_collateral_free_or_subsidized_any": "credit",
}
fam_names = ["scale", "maturity", "structural", "credit"]
family_matrix = np.zeros((len(OPT_C_FEATS), 4), dtype=np.int8)
for fi_i, feat in enumerate(OPT_C_FEATS):
    family_matrix[fi_i, fam_names.index(FAMILY[feat])] = 1

# availability -> family availability per row (N, 4)
fam_avail = (avail @ family_matrix >= 1).astype(np.int8)
# per pair: both-have family mask
both_have_fam_i = fam_avail[iu2]
both_have_fam_j = fam_avail[ju2]
pair_family_ct = (both_have_fam_i * both_have_fam_j).sum(axis=1)  # count of families with both have at least one feature

# accepted pairs under default B policy
accept_default = (overlap_count >= 4) & (weighted_share >= 0.60)
fam_rows = []
for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
    ptm = pair_type_c == pt
    acc = ptm & accept_default
    n = int(acc.sum())
    if n == 0:
        fam_rows.append({"pair_type": pt, "n_pairs_accepted": 0,
                           "mean_families_shared": 0.0,
                           "pct_pairs_with_4_families": 0.0,
                           "pct_pairs_with_ge3_families": 0.0,
                           "pct_pairs_with_ge2_families": 0.0})
        continue
    v = pair_family_ct[acc]
    fam_rows.append({
        "pair_type": pt, "n_pairs_accepted": n,
        "mean_families_shared": float(v.mean()),
        "pct_pairs_with_4_families": float(100.0 * (v == 4).sum() / n),
        "pct_pairs_with_ge3_families": float(100.0 * (v >= 3).sum() / n),
        "pct_pairs_with_ge2_families": float(100.0 * (v >= 2).sum() / n),
    })
with (OUT / "fi_option_c_family_diversity.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(fam_rows[0].keys()))
    w.writeheader()
    for r in fam_rows: w.writerow(r)
print(f"wrote {OUT/'fi_option_c_family_diversity.csv'}: {len(fam_rows)} rows")
print("\n  Family-diversity on accepted pairs (count>=4 AND wshare>=0.60):")
for r in fam_rows:
    print(f"  {r['pair_type']:10s} n={r['n_pairs_accepted']:>8,} "
          f"mean_families_shared={r['mean_families_shared']:.3f}  "
          f"all 4: {r['pct_pairs_with_4_families']:.2f}%  "
          f">=3: {r['pct_pairs_with_ge3_families']:.2f}%  "
          f">=2: {r['pct_pairs_with_ge2_families']:.2f}%")

print("\nDONE — no matrix generated, no distance matrix constructed, no clustering fitted.")
