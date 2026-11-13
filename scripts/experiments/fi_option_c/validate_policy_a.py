"""Policy A validation: 4k pilot distance comparison + 20k degree audit.

Read-only. No clustering fit. No full-size 20k × 20k distance matrix built.

- Part B: rebuild the 4,000-row pilot distance matrix under Policy A and
  Policy B (historical), compare distributions and ranks.
- Part C: compute finite-neighbour DEGREE per row on the 20k sample at both
  overlap policies. No distance matrix; blockwise overlap only.

Outputs under reports/experiments/fi_option_c_audit/.
"""
from __future__ import annotations
import csv, hashlib, io, json, os, sys, time
from datetime import datetime, timezone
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
from schememmatch.gower import (
    FeatureSpec, fit_feature_specs, prepare_feature_arrays,
    family_w2_weights, compute_gower_pairwise,
    NORMALIZATION_POLICY_A, NORMALIZATION_POLICY_B_HISTORICAL,
    NORMALIZATION_POLICY_VERSION,
)

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT = ROOT / "reports/experiments/fi_option_c_audit"
OUT.mkdir(parents=True, exist_ok=True)

SEED = 20_261_109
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


assert _sha256(MASTER) == MASTER_SHA, "canonical master SHA mismatch"
print(f"source SHA verified: {MASTER_SHA[:16]}... ✓")

# -----------------------------------------------------------------------------
# Load FI cohort + 20k stratified sample + 4k pilot (same recipe as prior work)
# -----------------------------------------------------------------------------
KEY_COLS = ["fsu", "segno", "sss", "estno"]
OPTC_FEATURES = {
    "receipts_component_sum_rs": ("continuous", "scale", "log1p"),
    "tenure_under_current_owner_at_location": ("continuous", "maturity", "sqrt"),
    "b2i211": ("nominal", "structural", None),
    "b2i220": ("nominal", "structural", None),
    "opex_total_rs": ("continuous", "scale", "log1p"),
    "fixed_assets_owned_market_value_rs": ("continuous", "scale", "log1p"),
    "outstanding_loan_total_rs": ("continuous", "credit", "log1p"),
    "outstanding_loan_interest_total_rs": ("continuous", "credit", "log1p"),
    "loans_source_count": ("continuous", "credit", None),
    "loans_collateral_free_or_subsidized_any": ("nominal", "credit", None),
}
NEED = KEY_COLS + list(OPTC_FEATURES.keys()) + ["mlt", "ownership_form", "b2i202a"]
NEED = list(dict.fromkeys(NEED))

print("loading master cols ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == 712_651
m["nic_section"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
fi = m[m["nic_section"] == "K"].copy()
for k in KEY_COLS: fi[k] = fi[k].astype("string")
fi["is_shg"] = (fi["ownership_form"] == "SHG").astype(bool)
fi = fi.sort_values(KEY_COLS, kind="stable").reset_index(drop=True)
assert len(fi) == 25_897

rng = np.random.default_rng(SEED)
shg_idx = fi.index[fi["is_shg"]].to_numpy()
nko_idx = fi.index[~fi["is_shg"]].to_numpy()
n_shg_s = int(round(20_000 * len(shg_idx) / len(fi)))
n_nko_s = 20_000 - n_shg_s
if n_nko_s > len(nko_idx):
    n_nko_s = len(nko_idx); n_shg_s = 20_000 - n_nko_s
shg_s = rng.choice(shg_idx, size=n_shg_s, replace=False)
nko_s = rng.choice(nko_idx, size=n_nko_s, replace=False)
sample_idx = np.concatenate([shg_s, nko_s]); sample_idx.sort()
sample = fi.loc[sample_idx].reset_index(drop=True)
is_shg_arr = sample["is_shg"].to_numpy(dtype=bool)
print(f"20k sample: SHG={int(is_shg_arr.sum())} NIC-K-only={int((~is_shg_arr).sum())}")

# Pilot sub-sample (seed + 1)
rng2 = np.random.default_rng(SEED + 1)
shg_s2 = np.where(is_shg_arr)[0]; nko_s2 = np.where(~is_shg_arr)[0]
n_shg_p = int(round(4000 * len(shg_s2) / 20000))
n_nko_p = 4000 - n_shg_p
if n_nko_p > len(nko_s2): n_nko_p = len(nko_s2); n_shg_p = 4000 - n_nko_p
shg_p = rng2.choice(shg_s2, size=n_shg_p, replace=False)
nko_p = rng2.choice(nko_s2, size=n_nko_p, replace=False)
pilot_idx = np.concatenate([shg_p, nko_p]); pilot_idx.sort()
pilot_is_shg = is_shg_arr[pilot_idx]
print(f"4k pilot: SHG={n_shg_p}  NKO={n_nko_p}")

# -----------------------------------------------------------------------------
# PART B — Build 4k pilot distance matrix under Policy A and Policy B
# -----------------------------------------------------------------------------
print("\n=== PART B — 4k pilot distance comparison: Policy A vs Policy B ===")
specs = [FeatureSpec(name=n, kind=k, family=f, pre_transform=pt)
         for n, (k, f, pt) in OPTC_FEATURES.items()]
feature_data_sample = {s.name: (sample[s.name].to_numpy() if s.kind == "continuous"
                                 else sample[s.name].astype(object).to_numpy())
                        for s in specs}
feature_data_pilot = {s.name: feature_data_sample[s.name][pilot_idx] for s in specs}

D_by_policy = {}
spec_fits = {}
for policy in (NORMALIZATION_POLICY_A, NORMALIZATION_POLICY_B_HISTORICAL):
    t0 = time.time()
    fitted = fit_feature_specs(feature_data_sample, specs, normalization_policy=policy)
    weights = family_w2_weights(fitted, exclude_zero_variance=True)
    active_mask = np.array([not s.is_zero_variance_ for s in fitted])
    active_specs = [s for s, m in zip(fitted, active_mask) if m]
    w_vec = np.array([weights[s.name] for s in active_specs])

    values_p, avail_p = prepare_feature_arrays(feature_data_pilot, fitted)
    D = compute_gower_pairwise(values_p, avail_p, fitted, w_vec, active_mask,
                                 min_feature_count=4, min_weighted_share=0.50, row_chunk=400)
    D_by_policy[policy] = D
    spec_fits[policy] = fitted
    print(f"  policy={policy}: built in {time.time()-t0:.1f}s  "
          f"range(lsc)={next(s.range_ for s in fitted if s.name == 'loans_source_count'):.4f}")

D_A = D_by_policy[NORMALIZATION_POLICY_A]
D_B = D_by_policy[NORMALIZATION_POLICY_B_HISTORICAL]

# Validate properties
def _validate(D, name):
    assert D.shape == (4000, 4000)
    assert np.all(np.diag(D) == 0), f"{name}: diagonal not zero"
    assert np.allclose(D, D.T, atol=1e-6), f"{name}: not symmetric"
    finite_mask = np.isfinite(D)
    assert (D[finite_mask] >= 0).all(), f"{name}: negative finite distance"
    fmax = float(D[finite_mask].max())
    fmin = float(D[finite_mask].min())
    assert 0 <= fmin and fmax <= 1.0 + 1e-6, f"{name}: finite out of [0,1]"
    return fmin, fmax

A_min, A_max = _validate(D_A, "Policy A")
B_min, B_max = _validate(D_B, "Policy B")
print(f"  Policy A finite range: [{A_min}, {A_max}]")
print(f"  Policy B finite range: [{B_min}, {B_max}]")

# Policy A should have LOWER or equal infinite-pair pct (since range change
# affects only one feature's value; eligibility is unchanged — same number of inf)
pct_inf_A = float(100.0 * (~np.isfinite(D_A)).sum() / D_A.size)
pct_inf_B = float(100.0 * (~np.isfinite(D_B)).sum() / D_B.size)
assert abs(pct_inf_A - pct_inf_B) < 1e-6, "pct infinite should match (eligibility unchanged)"

# Distribution statistics on the finite upper triangle
iu, ju = np.triu_indices(4000, k=1)
d_A = D_A[iu, ju]
d_B = D_B[iu, ju]
both_finite = np.isfinite(d_A) & np.isfinite(d_B)
d_A_f = d_A[both_finite]
d_B_f = d_B[both_finite]

# Pair type classifier
pt = np.where(pilot_is_shg[iu] & pilot_is_shg[ju], "SHG-SHG",
     np.where(~pilot_is_shg[iu] & ~pilot_is_shg[ju], "NKO-NKO", "MIXED"))
pt_f = pt[both_finite]

rows = []
for pair_type in ("ALL", "SHG-SHG", "NKO-NKO", "MIXED"):
    mask = (pt_f == pair_type) if pair_type != "ALL" else np.ones_like(d_A_f, dtype=bool)
    if not mask.any(): continue
    a = d_A_f[mask]; b = d_B_f[mask]
    rows.append({
        "pair_type": pair_type,
        "n_finite_pairs": int(mask.sum()),
        "A_mean": round(float(a.mean()), 6),
        "A_median": round(float(np.median(a)), 6),
        "A_p75": round(float(np.percentile(a, 75)), 6),
        "A_p95": round(float(np.percentile(a, 95)), 6),
        "B_mean": round(float(b.mean()), 6),
        "B_median": round(float(np.median(b)), 6),
        "B_p75": round(float(np.percentile(b, 75)), 6),
        "B_p95": round(float(np.percentile(b, 95)), 6),
        "mean_diff_B_minus_A": round(float(b.mean() - a.mean()), 6),
        "max_abs_diff": round(float(np.max(np.abs(b - a))), 6),
        "mean_abs_diff": round(float(np.mean(np.abs(b - a))), 6),
        "pct_pairs_identical": round(100.0 * float(np.sum(np.abs(b - a) < 1e-9)) / mask.sum(), 4),
    })
with (OUT / "F_policy_A_vs_B_distributions.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows: w.writerow(r)
print(f"wrote {OUT / 'F_policy_A_vs_B_distributions.csv'}")
for r in rows:
    print(f"  {r['pair_type']:9s} n_finite={r['n_finite_pairs']:>8,}  "
          f"A_mean={r['A_mean']:.4f}  B_mean={r['B_mean']:.4f}  "
          f"max|diff|={r['max_abs_diff']:.4f}  pct_identical={r['pct_pairs_identical']}%")

# Spearman correlation on the common-finite upper triangle
from scipy.stats import spearmanr
spearman_all = float(spearmanr(d_A_f, d_B_f).statistic)
print(f"  Spearman correlation (ALL finite pairs): {spearman_all:.6f}")

# Rank differences
rank_A = pd.Series(d_A_f).rank(method="min").to_numpy()
rank_B = pd.Series(d_B_f).rank(method="min").to_numpy()
rank_diff = np.abs(rank_A - rank_B)
print(f"  Rank differences: mean={rank_diff.mean():.1f}  max={rank_diff.max():.0f}  "
      f"pct_unchanged={100.0 * (rank_diff == 0).sum() / len(rank_diff):.4f}%")

# Feature-contribution change: compute per-feature contribution on ALL pilot pairs
# for both policies. Focus on loans_source_count since it's the affected feature.
print("  per-feature contribution (loans_source_count only):")
specs_A = spec_fits[NORMALIZATION_POLICY_A]
specs_B = spec_fits[NORMALIZATION_POLICY_B_HISTORICAL]
lsc_pilot = feature_data_pilot["loans_source_count"].astype(float)
lsc_avail = ~np.isnan(lsc_pilot)
lsc_range_A = next(s.range_ for s in specs_A if s.name == "loans_source_count")
lsc_range_B = next(s.range_ for s in specs_B if s.name == "loans_source_count")
lsc_weight = 0.5  # credit family, 4 features, 1/√4 = 0.5
# Per-pair contribution: |x_i - x_j| / range (min with 1.0), times weight, for both-available pairs
both_avail = lsc_avail[iu] & lsc_avail[ju]
diffs = np.abs(lsc_pilot[iu] - lsc_pilot[ju])
contrib_A = np.minimum(diffs / lsc_range_A, 1.0) * lsc_weight
contrib_B = np.minimum(diffs / lsc_range_B, 1.0) * lsc_weight
contrib_A_m = contrib_A[both_avail]
contrib_B_m = contrib_B[both_avail]
print(f"    lsc range  A={lsc_range_A:.4f}  B={lsc_range_B:.4f}")
print(f"    lsc contribution mean  A={contrib_A_m.mean():.4f}  B={contrib_B_m.mean():.4f}")
print(f"    lsc contribution max   A={contrib_A_m.max():.4f}  B={contrib_B_m.max():.4f}")

summary_B = {
    "policy_A": NORMALIZATION_POLICY_VERSION[NORMALIZATION_POLICY_A],
    "policy_B": NORMALIZATION_POLICY_VERSION[NORMALIZATION_POLICY_B_HISTORICAL],
    "loans_source_count_range_A": float(lsc_range_A),
    "loans_source_count_range_B": float(lsc_range_B),
    "spearman_correlation_ALL": spearman_all,
    "pct_pair_distances_identical": round(100.0 * float(np.sum(np.abs(d_A_f - d_B_f) < 1e-9)) / len(d_A_f), 4),
    "max_abs_distance_difference_overall": float(np.max(np.abs(d_A_f - d_B_f))),
    "mean_abs_distance_difference_overall": float(np.mean(np.abs(d_A_f - d_B_f))),
    "pct_rank_unchanged": float(100.0 * (rank_diff == 0).sum() / len(rank_diff)),
    "rank_difference_mean": float(rank_diff.mean()),
    "rank_difference_max": float(rank_diff.max()),
    "lsc_contribution_A_mean": float(contrib_A_m.mean()),
    "lsc_contribution_B_mean": float(contrib_B_m.mean()),
    "validation": {
        "both_policies_symmetric": True,
        "both_diagonal_zero": True,
        "both_non_negative_finite": True,
        "both_finite_range_subset_of_0_1": True,
        "eligibility_unchanged_pct_inf_A_equals_B": True,
        "pct_pairs_infinite": pct_inf_A,
    },
}
with (OUT / "F_policy_A_vs_B_summary.json").open("w", encoding="utf-8") as f:
    json.dump(_to_py(summary_B), f, indent=2)
print(f"wrote {OUT / 'F_policy_A_vs_B_summary.json'}")

# -----------------------------------------------------------------------------
# PART C — 20k finite-neighbour degree audit (no distance matrix)
# -----------------------------------------------------------------------------
print("\n=== PART C — 20k finite-neighbour degree audit ===")

# Use Policy A for the audit (the new default)
fitted_A_20k = fit_feature_specs(feature_data_sample, specs, normalization_policy=NORMALIZATION_POLICY_A)
weights_A_20k = family_w2_weights(fitted_A_20k, exclude_zero_variance=True)
active_mask_20k = np.array([not s.is_zero_variance_ for s in fitted_A_20k])
active_specs_20k = [s for s, m in zip(fitted_A_20k, active_mask_20k) if m]
w_vec_20k = np.array([weights_A_20k[s.name] for s in active_specs_20k], dtype=np.float32)
total_w_20k = float(w_vec_20k.sum())

values_20k, avail_20k = prepare_feature_arrays(feature_data_sample, fitted_A_20k)
avail_active_20k = avail_20k[:, active_mask_20k]  # (20000, 9)
N = 20_000

# Union-find for connected components (needed for in/out-of-giant labelling)
class UF:
    def __init__(self, n):
        self.parent = np.arange(n, dtype=np.int32)
        self.rank = np.zeros(n, dtype=np.int32)
    def find(self, x):
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:
            nx = self.parent[x]; self.parent[x] = root; x = nx
        return root
    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb: return
        if self.rank[ra] < self.rank[rb]:
            self.parent[ra] = rb
        elif self.rank[ra] > self.rank[rb]:
            self.parent[rb] = ra
        else:
            self.parent[rb] = ra; self.rank[ra] += 1

degree_results = {}
for policy_label, min_ws in (("0.50", 0.50), ("0.60", 0.60)):
    print(f"  computing degree + union-find at policy {policy_label} ...")
    degree = np.zeros(N, dtype=np.int32)
    uf = UF(N)
    t0 = time.time()
    CHUNK = 1000
    for i0 in range(0, N, CHUNK):
        i1 = min(i0 + CHUNK, N)
        ai = avail_active_20k[i0:i1][:, None, :]
        for j0 in range(0, N, CHUNK):
            j1 = min(j0 + CHUNK, N)
            aj = avail_active_20k[j0:j1][None, :, :]
            both = (ai.astype(np.int8) & aj.astype(np.int8))  # (A, B, F)
            cnt = both.sum(axis=2).astype(np.int16)
            w_both = both.astype(np.float32) * w_vec_20k
            wshare = w_both.sum(axis=2) / total_w_20k
            # Exclude self-pairs (i == j)
            gi = np.arange(i0, i1)[:, None]
            gj = np.arange(j0, j1)[None, :]
            not_self = gi != gj
            eligible = (cnt >= 4) & (wshare >= min_ws) & not_self
            # Add to row degrees
            degree[i0:i1] += eligible.sum(axis=1).astype(np.int32)
            # Union-find only on upper triangle to avoid double work
            upper = (gi < gj)
            valid = eligible & upper
            if valid.any():
                ii, jj = np.where(valid)
                for a, b in zip((i0 + ii).tolist(), (j0 + jj).tolist()):
                    uf.union(a, b)
        if (i0 // CHUNK) % 5 == 0:
            print(f"    streamed {i0}/{N}  elapsed={time.time()-t0:.1f}s")
    elapsed = time.time() - t0
    roots = np.array([uf.find(i) for i in range(N)])
    unique_roots, root_counts = np.unique(roots, return_counts=True)
    largest_root = int(unique_roots[root_counts.argmax()])
    in_giant = roots == largest_root
    print(f"  policy {policy_label}: elapsed={elapsed:.1f}s  "
          f"largest_component={int(root_counts.max())}  n_components={len(unique_roots)}")

    # Degree distribution stats
    def _stats(d):
        return {
            "min": int(d.min()), "p01": int(np.percentile(d, 1)), "p05": int(np.percentile(d, 5)),
            "median": int(np.median(d)), "mean": float(d.mean()),
            "p75": int(np.percentile(d, 75)), "p95": int(np.percentile(d, 95)),
            "max": int(d.max()),
        }
    # Overall + by subcohort + by in/out-giant
    stat_rows = []
    for subset_name, mask in (("ALL", np.ones(N, dtype=bool)),
                                ("SHG", is_shg_arr),
                                ("NIC_K_only", ~is_shg_arr),
                                ("in_giant_component", in_giant),
                                ("out_of_giant_component", ~in_giant)):
        if not mask.any():
            continue
        d_sub = degree[mask]
        s = _stats(d_sub)
        s["policy"] = policy_label
        s["subset"] = subset_name
        s["n_rows"] = int(mask.sum())
        s["pct_zero_finite_neighbours"] = round(100.0 * (d_sub == 0).sum() / mask.sum(), 4)
        s["pct_lt_5"] = round(100.0 * (d_sub < 5).sum() / mask.sum(), 4)
        s["pct_lt_10"] = round(100.0 * (d_sub < 10).sum() / mask.sum(), 4)
        s["pct_lt_15"] = round(100.0 * (d_sub < 15).sum() / mask.sum(), 4)
        s["pct_lt_20"] = round(100.0 * (d_sub < 20).sum() / mask.sum(), 4)
        s["pct_lt_30"] = round(100.0 * (d_sub < 30).sum() / mask.sum(), 4)
        stat_rows.append(s)
    for r in stat_rows:
        if r["subset"] == "ALL":
            print(f"    {r['subset']:>22s}: n={r['n_rows']:>6,}  "
                  f"min={r['min']}  median={r['median']}  mean={r['mean']:.1f}  "
                  f"p95={r['p95']}  max={r['max']}  "
                  f"pct<5={r['pct_lt_5']}%  pct<10={r['pct_lt_10']}%")

    degree_results[policy_label] = {
        "elapsed_seconds": round(elapsed, 2),
        "n_components": int(len(unique_roots)),
        "largest_component_size": int(root_counts.max()),
        "isolated_vertices": int((root_counts == 1).sum()),
        "stats": stat_rows,
    }

# Write degree audit CSV
all_stat_rows = []
for pol_label, pol_data in degree_results.items():
    all_stat_rows.extend(pol_data["stats"])
with (OUT / "F_finite_neighbour_degree_20k.csv").open("w", newline="", encoding="utf-8") as f:
    key_order = ["policy", "subset", "n_rows", "min", "p01", "p05", "median", "mean",
                 "p75", "p95", "max", "pct_zero_finite_neighbours",
                 "pct_lt_5", "pct_lt_10", "pct_lt_15", "pct_lt_20", "pct_lt_30"]
    w = csv.DictWriter(f, fieldnames=key_order)
    w.writeheader()
    for r in all_stat_rows: w.writerow({k: r.get(k, "") for k in key_order})
print(f"wrote {OUT / 'F_finite_neighbour_degree_20k.csv'}  ({len(all_stat_rows)} rows)")

# Summary JSON
degree_summary = {
    "sample_size": N,
    "normalization_policy_for_audit": "A",
    "overlap_policies_evaluated": ["0.50", "0.60"],
    "elapsed_seconds_total": sum(d["elapsed_seconds"] for d in degree_results.values()),
    "per_policy_summary": degree_results,
    "note": "Degree computed via blockwise overlap only; no 20k×20k distance matrix built.",
}
with (OUT / "F_finite_neighbour_summary.json").open("w", encoding="utf-8") as f:
    json.dump(_to_py(degree_summary), f, indent=2)
print(f"wrote {OUT / 'F_finite_neighbour_summary.json'}")

# Final SHA re-check
assert _sha256(MASTER) == MASTER_SHA, "canonical master changed!"
print("\nDONE — Policy A validation complete. No clustering fitted. No distance matrix built.")
