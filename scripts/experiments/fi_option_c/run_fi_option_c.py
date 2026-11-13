"""FI Option C Gower + PAM sensitivity experiment.

Authorised 2026-11-09 for the Option C sensitivity experiment.

Read-only on all accepted artefacts. Writes under data/processed/experiments/fi_option_c/.

HDBSCAN dependency unavailability: hdbscan, sklearn.cluster.HDBSCAN,
sklearn_extra, pyclustering are ALL unavailable in this venv (confirmed by
import probes and the earlier pip install denial). Per user's Part D
directive, Part D (HDBSCAN on 20k) is STOPPED with an explicit dependency
blocker report. Part E PAM is implemented from scratch in numpy (the
separately-requested algorithm, not a substitution for HDBSCAN).
"""
from __future__ import annotations
import csv, hashlib, io, json, os, platform, sys, time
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
    family_w2_weights, compute_gower_pairwise, pairwise_overlap_diagnostics,
)
from schememmatch.pam import PAM
from schememmatch.clustering import (
    silhouette_sampled, adjusted_rand_index, normalized_mutual_info,
    cramers_v, majority_prediction_accuracy, balanced_accuracy,
    majority_class_baseline,
)

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
OPTB_LABELS = ROOT / "data/processed/experiments/fi_option_b/labels_all_runs.parquet"
OUT = ROOT / "data/processed/experiments/fi_option_c"
OUT.mkdir(parents=True, exist_ok=True)

SEED = 20_261_109
SAMPLE_N = 20_000
PAM_SUBSET_N = 4_000
PILOT_N = 4_000
MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"

# -----------------------------------------------------------------------------
# Refuse to overwrite existing artefacts
# -----------------------------------------------------------------------------
NON_PROFILE_OUTPUTS = [
    OUT / "run_config.json",
    OUT / "sample_membership.csv",
    OUT / "zero_variance_audit.csv",
    OUT / "w2_weights.json",
    OUT / "pilot_4k_diagnostics.json",
    OUT / "overlap_diagnostics_20k.csv",
    OUT / "pam_4k_metrics.csv",
    OUT / "pam_4k_subcohort.csv",
    OUT / "pam_labels_4k.parquet",
    OUT / "pam_optb_crosstab.csv",
    OUT / "hdbscan_dependency_blocker.md",
]
for p in NON_PROFILE_OUTPUTS:
    if p.exists():
        raise RuntimeError(f"REFUSING TO OVERWRITE: {p}")


# -----------------------------------------------------------------------------
# SHA verification
# -----------------------------------------------------------------------------
def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    return h.hexdigest()

master_sha = _sha256(MASTER)
if master_sha != MASTER_SHA:
    raise RuntimeError(f"master SHA mismatch: {master_sha}")
print(f"source SHA verified: {master_sha[:16]}... ✓")


# -----------------------------------------------------------------------------
# PART A — Load FI cohort of 25,897, draw 20,000-row stratified sample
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
NEED = KEY_COLS + list(OPTC_FEATURES.keys()) + [
    "mlt", "ownership_form", "b2i202a",
    "receipts_component_sum_rs", "tenure_under_current_owner_at_location",
]
NEED = list(dict.fromkeys(NEED))

print("loading master cols ...")
m = pq.read_table(MASTER, columns=NEED).to_pandas()
assert len(m) == 712_651

m["nic_section"] = m["b2i202a"].astype("Int64").apply(
    lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
is_fi = m["nic_section"] == "K"
fi = m[is_fi].copy().reset_index(drop=True)
for k in KEY_COLS:
    fi[k] = fi[k].astype("string")
fi["is_shg"] = (fi["ownership_form"] == "SHG").astype(bool)
fi["nic_division"] = pd.to_numeric(fi["b2i202a"], errors="coerce").astype("Int64")
# Deterministic ordering
fi = fi.sort_values(KEY_COLS, kind="stable").reset_index(drop=True)
assert len(fi) == 25_897
print(f"FI cohort: {len(fi):,}  (SHG={int(fi['is_shg'].sum()):,}  "
      f"NIC-K-only={int((~fi['is_shg']).sum()):,})")

# 20,000-row stratified sample: proportions from population
rng = np.random.default_rng(SEED)
shg_idx_all = fi.index[fi["is_shg"]].to_numpy()
nko_idx_all = fi.index[~fi["is_shg"]].to_numpy()
pop_total = len(fi)
pop_shg = len(shg_idx_all); pop_nko = len(nko_idx_all)
# Proportional-to-stratum sampling (closest integer, SHG rounded down, NKO gets the remainder)
n_shg_s = int(round(SAMPLE_N * pop_shg / pop_total))
n_nko_s = SAMPLE_N - n_shg_s
# But NKO stratum is only 2,760 — clamp if n_nko_s exceeds that
if n_nko_s > pop_nko:
    n_nko_s = pop_nko
    n_shg_s = SAMPLE_N - n_nko_s
print(f"stratified sample plan: SHG={n_shg_s}, NKO={n_nko_s}, total={n_shg_s + n_nko_s}")

shg_sample = rng.choice(shg_idx_all, size=n_shg_s, replace=False)
nko_sample = rng.choice(nko_idx_all, size=n_nko_s, replace=False)
sample_idx = np.concatenate([shg_sample, nko_sample])
sample_idx.sort()  # stable row order for reproducibility

sample = fi.loc[sample_idx].reset_index(drop=True)
assert len(sample) == SAMPLE_N
is_shg = sample["is_shg"].to_numpy(dtype=bool)
nic_div = sample["nic_division"].to_numpy(dtype=np.int64)
mlt = pd.to_numeric(sample["mlt"], errors="coerce").to_numpy(dtype=np.float64)
keys = sample[KEY_COLS].astype(str).reset_index(drop=True)

# Tenure-missing rows that landed in the sample (per user: keep them)
tenure_missing_mask = sample["tenure_under_current_owner_at_location"].isna()
n_tenure_missing_in_sample = int(tenure_missing_mask.sum())
n_tenure_missing_total = int(fi["tenure_under_current_owner_at_location"].isna().sum())
print(f"tenure-missing rows in population: {n_tenure_missing_total}")
print(f"tenure-missing rows in sample: {n_tenure_missing_in_sample} (NOT dropped)")

# Weighted coverage per stratum
w_pop_shg = float(pd.to_numeric(fi.loc[fi["is_shg"], "mlt"], errors="coerce").sum())
w_pop_nko = float(pd.to_numeric(fi.loc[~fi["is_shg"], "mlt"], errors="coerce").sum())
w_s_shg = float(mlt[is_shg].sum())
w_s_nko = float(mlt[~is_shg].sum())

sample_membership_rows = [
    {"stratum": "SHG",         "pop_count": pop_shg, "sample_count": int(n_shg_s),
     "sampling_fraction": round(n_shg_s / pop_shg, 6),
     "weighted_pop_sum_mlt": round(w_pop_shg, 2),
     "weighted_sample_sum_mlt": round(w_s_shg, 2),
     "weighted_coverage": round(w_s_shg / w_pop_shg, 6)},
    {"stratum": "NIC_K_only",  "pop_count": pop_nko, "sample_count": int(n_nko_s),
     "sampling_fraction": round(n_nko_s / pop_nko, 6),
     "weighted_pop_sum_mlt": round(w_pop_nko, 2),
     "weighted_sample_sum_mlt": round(w_s_nko, 2),
     "weighted_coverage": round(w_s_nko / w_pop_nko, 6)},
    {"stratum": "TOTAL",       "pop_count": pop_total, "sample_count": SAMPLE_N,
     "sampling_fraction": round(SAMPLE_N / pop_total, 6),
     "weighted_pop_sum_mlt": round(w_pop_shg + w_pop_nko, 2),
     "weighted_sample_sum_mlt": round(w_s_shg + w_s_nko, 2),
     "weighted_coverage": round((w_s_shg + w_s_nko) / (w_pop_shg + w_pop_nko), 6)},
]

# Membership CSV (all 20k sample rows)
member_df = keys.copy()
member_df["is_shg"] = is_shg
member_df["nic_division"] = nic_div
member_df["mlt"] = mlt
member_df["tenure_missing"] = tenure_missing_mask.to_numpy()
member_df["sample_row_index"] = np.arange(SAMPLE_N, dtype=np.int64)
member_df.to_csv(OUT / "sample_membership.csv", index=False)
print(f"wrote {OUT / 'sample_membership.csv'}")

# -----------------------------------------------------------------------------
# PART B — Feature + zero-variance audit, W2 weights
# -----------------------------------------------------------------------------
print("\n=== PART B — Zero-variance audit and W2 weight recomputation ===")
specs = [FeatureSpec(name=n, kind=k, family=f, pre_transform=pt)
         for n, (k, f, pt) in OPTC_FEATURES.items()]
feature_data_sample = {s.name: sample[s.name].to_numpy() if s.kind == "continuous"
                         else sample[s.name].astype(object).to_numpy()
                         for s in specs}
fitted = fit_feature_specs(feature_data_sample, specs)

zv_rows = []
for s in fitted:
    zv_rows.append({
        "feature": s.name, "kind": s.kind, "family": s.family,
        "pre_transform": s.pre_transform or "",
        "is_zero_variance": s.is_zero_variance_,
        "exclusion_reason": s.exclusion_reason_ or "",
        "range_iqr_1p5": s.range_ if s.kind == "continuous" else "",
    })
with (OUT / "zero_variance_audit.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(zv_rows[0].keys()))
    w.writeheader()
    for r in zv_rows: w.writerow(r)
print(f"wrote {OUT / 'zero_variance_audit.csv'}")
for r in zv_rows:
    marker = "[EXCLUDED]" if r["is_zero_variance"] else "[ACTIVE]"
    print(f"  {marker} {r['feature']:46s} family={r['family']}  "
          f"range={r['range_iqr_1p5']}  reason={r['exclusion_reason']}")

weights_dict = family_w2_weights(fitted, exclude_zero_variance=True)
total_w = sum(weights_dict.values())
active_specs = [s for s in fitted if not s.is_zero_variance_]
active_mask = np.array([not s.is_zero_variance_ for s in fitted])

w_json = {
    "total_weight": round(total_w, 6),
    "per_feature_weights": {k: round(v, 6) for k, v in weights_dict.items()},
    "family_sizes_after_exclusion": {},
    "excluded_features": [s.name for s in fitted if s.is_zero_variance_],
    "fit_cohort": "20,000-row FI stratified sample",
    "fit_cohort_size": SAMPLE_N,
}
for s in active_specs:
    w_json["family_sizes_after_exclusion"][s.family] = (
        w_json["family_sizes_after_exclusion"].get(s.family, 0) + 1
    )
with (OUT / "w2_weights.json").open("w", encoding="utf-8") as f:
    json.dump(w_json, f, indent=2)
print(f"W2 total (after zero-variance exclusion): {total_w:.4f}")
print(f"per-feature weights: {weights_dict}")

# -----------------------------------------------------------------------------
# PART C — 4,000-row pilot (stratified subset of the 20k sample)
# -----------------------------------------------------------------------------
print("\n=== PART C — 4,000-row pilot ===")
shg_s_idx = np.where(is_shg)[0]
nko_s_idx = np.where(~is_shg)[0]
rng_pilot = np.random.default_rng(SEED + 1)
# Preserve the same 89.34/10.66 stratification
n_shg_p = int(round(PILOT_N * len(shg_s_idx) / SAMPLE_N))
n_nko_p = PILOT_N - n_shg_p
if n_nko_p > len(nko_s_idx):
    n_nko_p = len(nko_s_idx)
    n_shg_p = PILOT_N - n_nko_p
shg_pilot = rng_pilot.choice(shg_s_idx, size=n_shg_p, replace=False)
nko_pilot = rng_pilot.choice(nko_s_idx, size=n_nko_p, replace=False)
pilot_idx = np.concatenate([shg_pilot, nko_pilot])
pilot_idx.sort()
print(f"pilot sample: {len(pilot_idx)}  (SHG={n_shg_p}  NKO={n_nko_p})")

# Build feature arrays on the pilot subset
feature_data_pilot = {s.name: feature_data_sample[s.name][pilot_idx] for s in fitted}
values_pilot, avail_pilot = prepare_feature_arrays(feature_data_pilot, fitted)
w_vec_active = np.array([weights_dict[s.name] for s in active_specs])
print(f"W2 per-feature weights (active order): "
      f"{dict(zip([s.name for s in active_specs], [round(float(w), 4) for w in w_vec_active]))}")

t0 = time.time()
D_pilot = compute_gower_pairwise(
    values_pilot, avail_pilot, fitted, w_vec_active, active_mask,
    min_feature_count=4, min_weighted_share=0.50, row_chunk=400,
)
pilot_build_sec = time.time() - t0
print(f"pilot 4k×4k distance matrix built in {pilot_build_sec:.1f}s")
print(f"pilot memory: {D_pilot.nbytes / 1024 / 1024:.1f} MB")

# Validations
assert D_pilot.shape == (PILOT_N, PILOT_N)
assert np.all(np.diag(D_pilot) == 0), "diagonal not zero"
assert np.allclose(D_pilot, D_pilot.T, atol=1e-6), "distance matrix not symmetric"
# Non-negativity
finite_entries = np.isfinite(D_pilot)
assert (D_pilot[finite_entries] >= 0).all(), "negative finite distance!"
# Normalised range: finite distances in [0, 1]
finite_max = float(D_pilot[finite_entries].max())
finite_min = float(D_pilot[finite_entries].min())
assert 0 <= finite_min <= finite_max <= 1.0 + 1e-6, \
    f"finite distance range [{finite_min}, {finite_max}] outside [0, 1]"

# Hand-calculated spot checks: pick 3 random SHG-SHG pairs, 3 NKO-NKO, 3 MIXED
hand_checks = []
pilot_is_shg = is_shg[pilot_idx]
rng_hand = np.random.default_rng(SEED + 2)
for pair_type_name, mask_fn in (
    ("SHG-SHG", lambda i, j: pilot_is_shg[i] and pilot_is_shg[j]),
    ("NKO-NKO", lambda i, j: not pilot_is_shg[i] and not pilot_is_shg[j]),
    ("MIXED",   lambda i, j: pilot_is_shg[i] != pilot_is_shg[j]),
):
    picked = 0
    attempts = 0
    while picked < 3 and attempts < 1000:
        i, j = rng_hand.integers(0, PILOT_N, size=2)
        if i == j or not mask_fn(i, j):
            attempts += 1
            continue
        d_matrix = float(D_pilot[i, j])
        # Hand compute
        vi = values_pilot[i, active_mask]
        vj = values_pilot[j, active_mask]
        ai = avail_pilot[i, active_mask]
        aj = avail_pilot[j, active_mask]
        both = ai & aj
        if both.sum() < 4:
            d_hand = float("inf")
        else:
            # Per-feature dissimilarity
            diss = []
            denom = []
            for fi, s in enumerate(active_specs):
                if not both[fi]: continue
                if s.kind == "continuous":
                    d = min(abs(vi[fi] - vj[fi]) / s.range_, 1.0)
                else:
                    d = 0.0 if vi[fi] == vj[fi] else 1.0
                diss.append(d * w_vec_active[fi])
                denom.append(w_vec_active[fi])
            wshare = sum(denom) / total_w
            d_hand = sum(diss) / sum(denom) if wshare >= 0.50 else float("inf")
        match = (np.isinf(d_matrix) and np.isinf(d_hand)) or abs(d_matrix - d_hand) < 1e-5
        hand_checks.append({"pair_type": pair_type_name, "i": int(i), "j": int(j),
                              "d_matrix": d_matrix, "d_hand": d_hand, "match": match})
        picked += 1
        attempts += 1

# Triangle inequality spot check (should hold on a valid metric)
# Note: Gower on a mixed feature set with per-pair renormalisation is NOT
# guaranteed to be a metric; so we SAMPLE and REPORT, not ASSERT.
rng_tri = np.random.default_rng(SEED + 3)
n_tri_samples = 1000
tri_violations = 0
for _ in range(n_tri_samples):
    i, j, k = rng_tri.integers(0, PILOT_N, size=3)
    dij, dik, djk = D_pilot[i, j], D_pilot[i, k], D_pilot[j, k]
    if not np.isfinite(dij + dik + djk):
        continue
    if dij > dik + djk + 1e-6:
        tri_violations += 1

# Connectivity on finite-distance graph
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, minimum_spanning_tree
finite_adj = np.where(np.isfinite(D_pilot) & (D_pilot < np.inf), D_pilot, 0.0)
# Use <= 1.0 cap to avoid 0 weight ambiguity: build a boolean "edge present"
has_edge = np.isfinite(D_pilot) & (D_pilot > 0)
# Sparsify
coo = csr_matrix(has_edge.astype(np.int8))
n_cc, cc_labels = connected_components(coo, directed=False, return_labels=True)
largest_cc_size = int(np.bincount(cc_labels).max())

# Overlap per pair type
iu, ju = np.triu_indices(PILOT_N, k=1)
overlap_count = (avail_pilot[iu][:, active_mask].astype(np.int8)
                   & avail_pilot[ju][:, active_mask].astype(np.int8)).sum(axis=1).astype(np.int16)
overlap_wshare = ((avail_pilot[iu][:, active_mask].astype(np.float32)
                     * avail_pilot[ju][:, active_mask].astype(np.float32))
                    * w_vec_active.astype(np.float32)).sum(axis=1) / total_w
pair_types = np.where(
    pilot_is_shg[iu] & pilot_is_shg[ju], "SHG-SHG",
    np.where(~pilot_is_shg[iu] & ~pilot_is_shg[ju], "NKO-NKO", "MIXED"))
overlap_summary = {}
for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
    mask = pair_types == pt
    overlap_summary[pt] = {
        "n_pairs": int(mask.sum()),
        "min_count": int(overlap_count[mask].min()) if mask.any() else 0,
        "mean_count": float(overlap_count[mask].mean()) if mask.any() else 0.0,
        "mean_wshare": float(overlap_wshare[mask].mean()) if mask.any() else 0.0,
        "pct_rejected_050": float(100.0 * ((overlap_count[mask] < 4) | (overlap_wshare[mask] < 0.50)).sum() / max(mask.sum(), 1)),
        "pct_rejected_060": float(100.0 * ((overlap_count[mask] < 4) | (overlap_wshare[mask] < 0.60)).sum() / max(mask.sum(), 1)),
    }

# Family-diversity on accepted pairs under 0.50 policy
family_matrix = np.zeros((len(active_specs), 4), dtype=np.int8)
fam_order = ["scale", "maturity", "structural", "credit"]
for fi, s in enumerate(active_specs):
    family_matrix[fi, fam_order.index(s.family)] = 1
fam_avail_pilot = (avail_pilot[:, active_mask].astype(np.int8) @ family_matrix >= 1).astype(np.int8)
both_have_fam = fam_avail_pilot[iu] & fam_avail_pilot[ju]
pair_family_ct = both_have_fam.sum(axis=1)

accepted_050 = (overlap_count >= 4) & (overlap_wshare >= 0.50)
fam_diversity_050 = {}
for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
    mask = (pair_types == pt) & accepted_050
    if not mask.any():
        fam_diversity_050[pt] = {"n_accepted": 0}
        continue
    v = pair_family_ct[mask]
    fam_diversity_050[pt] = {
        "n_accepted": int(mask.sum()),
        "mean_families_shared": float(v.mean()),
        "pct_all_4_families": float(100.0 * (v == 4).sum() / mask.sum()),
        "pct_ge_3_families":  float(100.0 * (v >= 3).sum() / mask.sum()),
        "pct_ge_2_families":  float(100.0 * (v >= 2).sum() / mask.sum()),
    }

def _to_py(obj):
    """Recursively convert numpy types to Python native for JSON."""
    if isinstance(obj, dict):
        return {k: _to_py(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_py(v) for v in obj]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj

pilot_json = {
    "pilot_size": PILOT_N,
    "stratification": {"SHG": n_shg_p, "NIC_K_only": n_nko_p},
    "distance_matrix": {
        "shape": list(D_pilot.shape),
        "dtype": str(D_pilot.dtype),
        "memory_mb": round(D_pilot.nbytes / 1024 / 1024, 2),
        "build_time_sec": round(pilot_build_sec, 2),
        "diagonal_all_zero": bool(np.all(np.diag(D_pilot) == 0)),
        "symmetric": bool(np.allclose(D_pilot, D_pilot.T, atol=1e-6)),
        "finite_range": [finite_min, finite_max],
        "non_negative_finite_distances": True,
        "pct_pairs_infinite": round(100.0 * (~np.isfinite(D_pilot)).sum() / D_pilot.size, 4),
    },
    "pairwise_overlap_by_type": overlap_summary,
    "family_diversity_accepted_at_050": fam_diversity_050,
    "connectivity_on_finite_distance_graph": {
        "n_connected_components": int(n_cc),
        "largest_component_size": largest_cc_size,
        "all_rows_connected": bool(largest_cc_size == PILOT_N),
    },
    "triangle_inequality": {
        "n_sampled_triples": n_tri_samples,
        "violations_strict": int(tri_violations),
        "note": "Gower on a mixed feature set with per-pair renormalisation is NOT a metric guaranteed to satisfy triangle inequality. Sample-based count reported for the record.",
    },
    "hand_calculated_distance_spot_checks": hand_checks,
}
pilot_json = _to_py(pilot_json)
with (OUT / "pilot_4k_diagnostics.json").open("w", encoding="utf-8") as f:
    json.dump(pilot_json, f, indent=2)
print(f"wrote {OUT / 'pilot_4k_diagnostics.json'}")

print("\nPilot summary:")
print(f"  pairs infinite: {pilot_json['distance_matrix']['pct_pairs_infinite']}%")
print(f"  connectivity: {n_cc} components, largest={largest_cc_size}")
print(f"  triangle-inequality violations: {tri_violations}/{n_tri_samples}")
print(f"  overlap by type:")
for pt, v in overlap_summary.items():
    print(f"    {pt}: mean_count={v['mean_count']:.2f}  mean_wshare={v['mean_wshare']:.4f}  "
          f"reject_050={v['pct_rejected_050']:.2f}%  reject_060={v['pct_rejected_060']:.2f}%")

# STOP conditions check
if n_cc > 1 and largest_cc_size < 0.95 * PILOT_N:
    print(f"ERROR: pilot distance matrix is disconnected ({n_cc} components; "
          f"largest = {largest_cc_size} < 0.95 × {PILOT_N})")
    print("Stopping Part C per user directive.")
    sys.exit(1)
if not all(h["match"] for h in hand_checks):
    print("ERROR: hand-calculated distance check failed")
    sys.exit(1)
print("pilot validation PASSED")


# -----------------------------------------------------------------------------
# PART D — HDBSCAN dependency blocker + 20k overlap diagnostics
# -----------------------------------------------------------------------------
print("\n=== PART D — HDBSCAN dependency blocker + 20k overlap diagnostics ===")
missing_deps = []
try: import hdbscan; missing_deps.append(("hdbscan", f"available: {hdbscan.__version__}"))
except ImportError as e: missing_deps.append(("hdbscan", f"NOT AVAILABLE: {e}"))
try: from sklearn.cluster import HDBSCAN; missing_deps.append(("sklearn.cluster.HDBSCAN", "available"))
except ImportError as e: missing_deps.append(("sklearn.cluster.HDBSCAN", f"NOT AVAILABLE: {e}"))

all_unavailable = all("NOT AVAILABLE" in status for _, status in missing_deps)
print("HDBSCAN dependency probe:")
for name, status in missing_deps: print(f"  {name}: {status}")
print(f"all HDBSCAN paths unavailable: {all_unavailable}")
if all_unavailable:
    with (OUT / "hdbscan_dependency_blocker.md").open("w", encoding="utf-8") as f:
        f.write("# HDBSCAN dependency blocker\n\n")
        f.write(f"**Date (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n\n")
        f.write("Per the user's PART D directive 2026-11-09:\n\n")
        f.write("> If HDBSCAN is unavailable, report the dependency blocker and stop that part rather than silently substituting another algorithm.\n\n")
        f.write("## Probe results\n\n")
        for name, status in missing_deps:
            f.write(f"- `{name}`: {status}\n")
        f.write("\n")
        f.write("## Action taken\n\n")
        f.write("- Part D (HDBSCAN on the 20,000-row Gower distance matrix) is **STOPPED**.\n")
        f.write("- No install was attempted (per CLAUDE.md rule \"Do not install additional packages without user approval\" and the sandbox-classifier denial already recorded in `reports/experiments/fi_option_b_clustering_results.md` §1).\n")
        f.write("- No algorithm was silently substituted.\n")
        f.write("- Part C (4,000-row pilot) ran to completion; its diagnostics are recorded in `pilot_4k_diagnostics.json`.\n")
        f.write("- Part E (PAM on 4,000-row subset) still runs because PAM is a separately-requested algorithm in the user's directive and is implementable in numpy.\n")
        f.write("\n## 20,000-row overlap diagnostics\n\n")
        f.write("The 20,000 × 20,000 Gower distance matrix is NOT constructed (no HDBSCAN to consume it; would use ~1.5 GB for no benefit). Instead, overlap-only diagnostics are computed in a streaming fashion and written to `overlap_diagnostics_20k.csv`.\n")

# Compute 20k overlap diagnostics in a streaming fashion (avoiding O(N²) memory)
print("computing 20k overlap diagnostics (streaming, no distance matrix) ...")
full_values, full_avail = prepare_feature_arrays(feature_data_sample, fitted)
full_avail_active = full_avail[:, active_mask]

# Use chunked upper-triangle iteration
overlap_rows = {"SHG-SHG": [0, 0, 0.0, 0.0, 0, 0],
                 "NKO-NKO": [0, 0, 0.0, 0.0, 0, 0],
                 "MIXED":   [0, 0, 0.0, 0.0, 0, 0]}
# [n_pairs, sum_count, sum_wshare, sum_sq_wshare, reject_count_050, reject_count_060]
is_shg_full = is_shg
CHUNK = 1000
t0 = time.time()
n_pairs_total = 0
for i0 in range(0, SAMPLE_N, CHUNK):
    i1 = min(i0 + CHUNK, SAMPLE_N)
    ai = full_avail_active[i0:i1][:, None, :]  # (chunk, 1, F)
    si = is_shg_full[i0:i1]
    for j0 in range(i0, SAMPLE_N, CHUNK):
        j1 = min(j0 + CHUNK, SAMPLE_N)
        aj = full_avail_active[j0:j1][None, :, :]  # (1, chunk, F)
        sj = is_shg_full[j0:j1]
        both = ai & aj  # (chunk, chunk, F) bool
        cnt = both.sum(axis=2).astype(np.int16)
        # Weighted overlap share
        w_both = both.astype(np.float32) * w_vec_active.astype(np.float32)
        denom = w_both.sum(axis=2)
        wshare = denom / float(total_w)
        # Pair-type mask
        si_b = si[:, None]
        sj_b = sj[None, :]
        pt_shg = si_b & sj_b
        pt_nko = (~si_b) & (~sj_b)
        pt_mix = si_b ^ sj_b
        # Upper-triangle mask (only pairs where global_i < global_j)
        gi = np.arange(i0, i1)[:, None]
        gj = np.arange(j0, j1)[None, :]
        upper = gi < gj
        # Accumulate
        for pt_name, pt_mask in (("SHG-SHG", pt_shg), ("NKO-NKO", pt_nko), ("MIXED", pt_mix)):
            m = pt_mask & upper
            if not m.any(): continue
            c_sel = cnt[m]
            w_sel = wshare[m]
            overlap_rows[pt_name][0] += int(m.sum())
            overlap_rows[pt_name][1] += int(c_sel.sum())
            overlap_rows[pt_name][2] += float(w_sel.sum())
            overlap_rows[pt_name][3] += float((w_sel * w_sel).sum())
            overlap_rows[pt_name][4] += int(((c_sel < 4) | (w_sel < 0.50)).sum())
            overlap_rows[pt_name][5] += int(((c_sel < 4) | (w_sel < 0.60)).sum())
            n_pairs_total += int(m.sum())
    if (i0 // CHUNK) % 5 == 0:
        print(f"  streamed overlap {i0}/{SAMPLE_N}  ({time.time() - t0:.1f}s elapsed)")

overlap_20k_rows = []
for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
    n_p, s_c, s_ws, s_ws2, rej_050, rej_060 = overlap_rows[pt]
    if n_p == 0: continue
    mean_c = s_c / n_p
    mean_ws = s_ws / n_p
    overlap_20k_rows.append({
        "pair_type": pt, "n_pairs": n_p,
        "mean_feature_count": round(mean_c, 4),
        "mean_weighted_share": round(mean_ws, 6),
        "pct_rejected_050": round(100.0 * rej_050 / n_p, 4),
        "pct_rejected_060": round(100.0 * rej_060 / n_p, 4),
    })
with (OUT / "overlap_diagnostics_20k.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(overlap_20k_rows[0].keys()))
    w.writeheader()
    for r in overlap_20k_rows: w.writerow(r)
print(f"wrote {OUT / 'overlap_diagnostics_20k.csv'}: {len(overlap_20k_rows)} rows "
      f"(total pairs: {n_pairs_total:,})")
for r in overlap_20k_rows:
    print(f"  {r['pair_type']:10s} n={r['n_pairs']:>12,}  "
          f"mean_count={r['mean_feature_count']}  mean_wshare={r['mean_weighted_share']}  "
          f"reject_050={r['pct_rejected_050']}%  reject_060={r['pct_rejected_060']}%")

# -----------------------------------------------------------------------------
# PART E — PAM on 4,000-row subset (the pilot subset; same for reproducibility)
# -----------------------------------------------------------------------------
print("\n=== PART E — PAM on 4,000-row subset ===")
# Use the same D_pilot matrix computed in Part C for the primary (0.50) policy
# Also compute a 0.60-policy distance matrix for sensitivity
print("computing 0.60-policy distance matrix for sensitivity ...")
t0 = time.time()
D_pilot_060 = compute_gower_pairwise(
    values_pilot, avail_pilot, fitted, w_vec_active, active_mask,
    min_feature_count=4, min_weighted_share=0.60, row_chunk=400,
)
print(f"0.60-policy matrix built in {time.time() - t0:.1f}s")

pilot_labels_all = {}
pam_metrics_rows = []
for policy, D_pol in (("0.50", D_pilot), ("0.60", D_pilot_060)):
    for k in (2, 3, 4):
        t0 = time.time()
        pam = PAM(k=k, seed=SEED).fit(D_pol)
        fit_sec = time.time() - t0
        unique, counts = np.unique(pam.labels_, return_counts=True)
        n_unreach = int(pam.n_unreachable_)
        # Metrics on labels (exclude -1 for silhouette if any)
        valid_mask = pam.labels_ >= 0
        if valid_mask.sum() > 10 and k >= 2:
            # Silhouette with precomputed distance (use valid rows and a stratified sample)
            # We hand-compute silhouette on a small sample using D_pol
            sampled = np.where(valid_mask)[0][:1000]  # cap for memory
            sil_vals = []
            for i in sampled:
                di = D_pol[i, valid_mask]
                labs = pam.labels_[valid_mask]
                # Excluding self
                self_idx = np.where(np.where(valid_mask)[0] == i)[0][0]
                di = np.delete(di, self_idx)
                labs = np.delete(labs, self_idx)
                li = pam.labels_[i]
                same = labs == li
                if same.sum() == 0:
                    sil_vals.append(0.0); continue
                a_i = di[same & np.isfinite(di)].mean() if (same & np.isfinite(di)).any() else np.inf
                b_i = np.inf
                for lab in np.unique(labs):
                    if lab == li: continue
                    other = labs == lab
                    if (other & np.isfinite(di)).any():
                        md = float(di[other & np.isfinite(di)].mean())
                        if md < b_i: b_i = md
                if np.isfinite(a_i) and np.isfinite(b_i):
                    sil_vals.append((b_i - a_i) / max(a_i, b_i))
                else:
                    sil_vals.append(0.0)
            sil_mean = float(np.mean(sil_vals)) if sil_vals else 0.0
        else:
            sil_mean = float("nan")
        pam_metrics_rows.append({
            "policy": policy, "k": k, "seed": SEED,
            "n_sample": PILOT_N,
            "n_unreachable_label_minus_1": n_unreach,
            "pct_unreachable": round(100.0 * n_unreach / PILOT_N, 4),
            "pam_cost": round(pam.cost_, 4),
            "n_swap_rounds": pam.n_swap_rounds_,
            "n_clusters_nonempty": int(len([u for u in unique if u != -1])),
            "min_cluster_size": int(counts[unique >= 0].min()) if (unique >= 0).any() else 0,
            "max_cluster_size": int(counts[unique >= 0].max()) if (unique >= 0).any() else 0,
            "silhouette_sampled": round(sil_mean, 6) if sil_mean == sil_mean else "",
            "medoid_sample_indices": ";".join(str(int(x)) for x in pam.medoid_indices_),
            "fit_time_sec": round(fit_sec, 2),
        })
        pilot_labels_all[(policy, k)] = pam.labels_
        print(f"  policy={policy} k={k}  cost={pam.cost_:.4f}  "
              f"unreachable={n_unreach}  sil={sil_mean:.4f}  "
              f"sizes={sorted(counts.tolist(), reverse=True)[:6]}  fit={fit_sec:.1f}s")

with (OUT / "pam_4k_metrics.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(pam_metrics_rows[0].keys()))
    w.writeheader()
    for r in pam_metrics_rows: w.writerow(r)
print(f"wrote {OUT / 'pam_4k_metrics.csv'}")

# -----------------------------------------------------------------------------
# PAM labels parquet (4000 rows × (4 keys + 6 label cols for 2 policies × 3 k))
# -----------------------------------------------------------------------------
pilot_keys = keys.iloc[pilot_idx].reset_index(drop=True)
label_df = pilot_keys.copy()
label_df["sample_row_index"] = pilot_idx
for (policy, k), labs in pilot_labels_all.items():
    label_df[f"pam_p{policy.replace('.', '')}_k{k}"] = labs.astype(np.int32)
pq.write_table(pa.Table.from_pandas(label_df, preserve_index=False),
                OUT / "pam_labels_4k.parquet", compression="snappy")
print(f"wrote {OUT / 'pam_labels_4k.parquet'}  rows={len(label_df)}")

# -----------------------------------------------------------------------------
# PART F — Subcohort evaluation for each PAM run
# -----------------------------------------------------------------------------
print("\n=== PART F — Subcohort evaluation ===")
sub_rows = []
pilot_is_shg_int = pilot_is_shg.astype(np.int64)
base = majority_class_baseline(pilot_is_shg_int)
for (policy, k), labs in pilot_labels_all.items():
    valid = labs >= 0
    if valid.sum() == 0: continue
    cv = cramers_v(labs[valid], pilot_is_shg_int[valid])
    acc = majority_prediction_accuracy(labs[valid], pilot_is_shg_int[valid])
    bacc = balanced_accuracy(labs[valid], pilot_is_shg_int[valid])
    for cohort_name, mask in (("FI_sample", valid),
                                ("SHG", valid & pilot_is_shg),
                                ("NIC_K_only", valid & ~pilot_is_shg)):
        n = int(mask.sum())
        l_sub = labs[mask]
        if n == 0: continue
        unique_sub, counts_sub = np.unique(l_sub, return_counts=True)
        sub_rows.append({
            "policy": policy, "k": k, "cohort": cohort_name,
            "n_in_cohort": n,
            "n_clusters_represented": int(len(unique_sub)),
            "min_cluster_size": int(counts_sub.min()),
            "max_cluster_size": int(counts_sub.max()),
            "cramers_v_cluster_x_is_shg": round(cv, 6) if cohort_name == "FI_sample" else "",
            "majority_class_baseline_is_shg": round(base, 6) if cohort_name == "FI_sample" else "",
            "majority_prediction_accuracy_is_shg": round(acc, 6) if cohort_name == "FI_sample" else "",
            "balanced_accuracy_is_shg": round(bacc, 6) if cohort_name == "FI_sample" else "",
        })
    # Also report MIXED-pair coverage noise
    unreach_ct = int((labs == -1).sum())
    sub_rows.append({
        "policy": policy, "k": k, "cohort": "unreachable_label_minus_1",
        "n_in_cohort": unreach_ct,
        "n_clusters_represented": 0,
        "min_cluster_size": 0,
        "max_cluster_size": 0,
        "cramers_v_cluster_x_is_shg": "",
        "majority_class_baseline_is_shg": "",
        "majority_prediction_accuracy_is_shg": "",
        "balanced_accuracy_is_shg": "",
    })

with (OUT / "pam_4k_subcohort.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(sub_rows[0].keys()))
    w.writeheader()
    for r in sub_rows: w.writerow(r)
print(f"wrote {OUT / 'pam_4k_subcohort.csv'}")

# -----------------------------------------------------------------------------
# PART G — Compare PAM labels with Option B k=3 saved labels
# -----------------------------------------------------------------------------
print("\n=== PART G — Comparison with Option B k=3 ===")
optb = pq.read_table(OPTB_LABELS).to_pandas()
for c in KEY_COLS: optb[c] = optb[c].astype(str)
for c in KEY_COLS: pilot_keys[c] = pilot_keys[c].astype(str)
pilot_keys_cast = pilot_keys.copy()
# Join to get OptB k3 labels for the pilot establishments
joined = pilot_keys_cast.merge(optb[KEY_COLS + ["label_k3_s20261109"]],
                                on=KEY_COLS, how="left")
assert len(joined) == PILOT_N
# How many pilot establishments are also in the OptB clustering (complete-case)
in_optb = joined["label_k3_s20261109"].notna()
print(f"pilot rows also in Option B clustering (complete-case): {int(in_optb.sum())} / {PILOT_N}")

cross_rows = []
for (policy, k), labs in pilot_labels_all.items():
    valid = (labs >= 0) & in_optb.to_numpy()
    if valid.sum() < 100:
        cross_rows.append({"policy": policy, "k": k, "n_shared": int(valid.sum()),
                             "ari_vs_optb_k3": "", "nmi_vs_optb_k3": ""})
        continue
    optb_labs = joined.loc[valid, "label_k3_s20261109"].astype(int).to_numpy()
    pam_labs = labs[valid]
    ari = adjusted_rand_index(pam_labs, optb_labs)
    nmi = normalized_mutual_info(pam_labs, optb_labs)
    # Also contingency table
    tab = pd.crosstab(pd.Series(pam_labs, name="pam"),
                       pd.Series(optb_labs, name="optb_k3"))
    cross_rows.append({
        "policy": policy, "k": k, "n_shared": int(valid.sum()),
        "ari_vs_optb_k3": round(ari, 6), "nmi_vs_optb_k3": round(nmi, 6),
        "contingency_shape": f"{tab.shape[0]}x{tab.shape[1]}",
    })
    # Save individual contingency
    tab.to_csv(OUT / f"pam_optb_crosstab_p{policy.replace('.', '')}_k{k}.csv")

# Main crosstab summary
with (OUT / "pam_optb_crosstab.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(cross_rows[0].keys()))
    w.writeheader()
    for r in cross_rows: w.writerow(r)
print(f"wrote {OUT / 'pam_optb_crosstab.csv'}")
for r in cross_rows:
    print(f"  policy={r['policy']} k={r['k']}  n_shared={r['n_shared']}  "
          f"ARI_vs_OptB={r['ari_vs_optb_k3']}  NMI={r['nmi_vs_optb_k3']}")

# -----------------------------------------------------------------------------
# Run config
# -----------------------------------------------------------------------------
run_config = {
    "experiment_name": "fi_option_c_sensitivity_v1",
    "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "authorized_scope": "FI Option C sensitivity experiment only",
    "random_seed": SEED,
    "source_canonical_master": {
        "path": str(MASTER.as_posix()), "sha256": master_sha,
    },
    "sample": {
        "n": SAMPLE_N,
        "strata": sample_membership_rows,
        "includes_tenure_missing_rows": True,
        "n_tenure_missing_in_sample": n_tenure_missing_in_sample,
    },
    "features": {
        "total_proposed": 10,
        "active_after_zero_variance_audit": len(active_specs),
        "excluded": w_json["excluded_features"],
        "w2_total_weight": round(total_w, 6),
    },
    "pairwise_overlap_policy": {
        "primary":     {"min_feature_count": 4, "min_weighted_share": 0.50},
        "sensitivity": {"min_feature_count": 4, "min_weighted_share": 0.60},
    },
    "pilot": {"n": PILOT_N, "stratification": {"SHG": n_shg_p, "NIC_K_only": n_nko_p}},
    "part_d_hdbscan": {"status": "BLOCKED", "reason": "hdbscan, sklearn.cluster.HDBSCAN, sklearn_extra, pyclustering ALL unavailable; install denied by sandbox classifier"},
    "part_e_pam": {"implementation": "numpy-only (src/schememmatch/pam.py)",
                     "k_values": [2, 3, 4],
                     "policies_evaluated": ["0.50", "0.60"]},
    "python_runtime": {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "pyarrow_version": pa.__version__,
    },
    "guardrails": {
        "no_option_b_regenerated": True,
        "no_other_stage_5_experiments": True,
        "no_population_assignments": True,
        "48_excluded_fi_rows_in_sampling_frame": True,
        "no_mlt_in_clustering_distance": True,
        "no_missingness_indicators_in_distance": True,
    },
}
with (OUT / "run_config.json").open("w", encoding="utf-8") as f:
    json.dump(run_config, f, indent=2)
print(f"wrote {OUT / 'run_config.json'}")

# -----------------------------------------------------------------------------
# Final SHA re-check
# -----------------------------------------------------------------------------
assert _sha256(MASTER) == MASTER_SHA, "canonical master changed!"
print("\nDONE — Option C sensitivity experiment complete.")
print("Part D HDBSCAN: BLOCKED (dependency unavailable) — no substitution.")
print("Canonical master SHA unchanged.")
