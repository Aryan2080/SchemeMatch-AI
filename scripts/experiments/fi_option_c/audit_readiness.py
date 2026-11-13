"""FI Option C implementation-readiness audit.

Read-only. No new clustering. No full distance matrix.

Executes Parts A-E of the user's directive and writes CSVs under
reports/experiments/fi_option_c_audit/. Does NOT modify any accepted artefact.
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
from schememmatch.gower import FeatureSpec, fit_feature_specs, prepare_feature_arrays, family_w2_weights

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
EXP_C = ROOT / "data/processed/experiments/fi_option_c"
OUT = ROOT / "reports/experiments/fi_option_c_audit"
OUT.mkdir(parents=True, exist_ok=True)

SEED = 20_261_109
MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"


def _to_py(obj):
    """Recursively convert numpy types to Python native for JSON serialization."""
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


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    return h.hexdigest()

print(f"source SHA verified: {_sha256(MASTER)[:16]}... "
      f"({'OK' if _sha256(MASTER) == MASTER_SHA else 'MISMATCH'})")
assert _sha256(MASTER) == MASTER_SHA

# =============================================================================
# Shared: load the 20k sample from the deterministic recipe (do not regenerate)
# =============================================================================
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
m["nic_section"] = m["b2i202a"].astype("Int64").apply(lambda d: nic_division_to_section(d) if pd.notna(d) else "UNKNOWN")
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
assert len(sample) == 20_000
is_shg_arr = sample["is_shg"].to_numpy(dtype=bool)
print(f"sample: 20000  SHG={int(is_shg_arr.sum())}  NIC-K-only={int((~is_shg_arr).sum())}")

# =============================================================================
# PART A — W2 reconciliation
# =============================================================================
print("\n=== PART A — W2 reconciliation ===")

feature_data = {s: (sample[s].to_numpy() if OPTC_FEATURES[s][0] == "continuous"
                     else sample[s].astype(object).to_numpy())
                 for s in OPTC_FEATURES}
specs = [FeatureSpec(name=n, kind=k, family=f, pre_transform=pt)
         for n, (k, f, pt) in OPTC_FEATURES.items()]
fitted = fit_feature_specs(feature_data, specs)
weights_after = family_w2_weights(fitted, exclude_zero_variance=True)
weights_before_hypothetical = family_w2_weights(fitted, exclude_zero_variance=False)

# Family counts before and after
fam_counts_before = {}
fam_counts_after = {}
for s in fitted:
    fam_counts_before[s.family] = fam_counts_before.get(s.family, 0) + 1
    if not s.is_zero_variance_:
        fam_counts_after[s.family] = fam_counts_after.get(s.family, 0) + 1

total_before = float(sum(weights_before_hypothetical.values()))
total_after = float(sum(weights_after.values()))

reconciliation_rows = []
for s in fitted:
    reconciliation_rows.append({
        "feature": s.name,
        "family": s.family,
        "kind": s.kind,
        "active_or_excluded": "EXCLUDED" if s.is_zero_variance_ else "ACTIVE",
        "family_size_before_exclusion": fam_counts_before[s.family],
        "family_size_after_exclusion": fam_counts_after.get(s.family, 0),
        "weight_if_included_before": round(1.0 / np.sqrt(fam_counts_before[s.family]), 6),
        "weight_after_exclusion": round(weights_after.get(s.name, 0.0), 6),
        "exclusion_reason": s.exclusion_reason_ or "",
    })
with (OUT / "A_w2_reconciliation.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(reconciliation_rows[0].keys()))
    w.writeheader()
    for r in reconciliation_rows: w.writerow(r)
print(f"wrote {OUT / 'A_w2_reconciliation.csv'}")
print(f"  W2 total BEFORE zero-variance exclusion (all 10 features): {total_before:.4f} "
      f"(expected 6.1463 = √3 + 1 + √2 + 2)")
print(f"  W2 total AFTER exclusion (9 features; b2i220 removed): {total_after:.4f} "
      f"(expected 5.7321 = √3 + 1 + 1 + 2)")

# Consistency of weight application in gower.py (inspect code)
# Numerator: (diss * w_both).sum(axis=2) — weights multiply dissimilarities
# Denominator: w_both.sum(axis=2)        — same weights sum
# weighted_share: denom / total_w        — total_w is the SUM of the same weights
# These all use the SAME weight vector → consistent.
gower_consistency = {
    "numerator_uses_weights_vector": True,
    "denominator_uses_same_weights_vector": True,
    "weighted_share_denominator_matches_sum_of_weights_vector": True,
    "weights_exclude_zero_variance_features_from_both_numerator_and_denominator": True,
    "documented_in_gower_py_compute_gower_pairwise_lines": "213-280",
}
with (OUT / "A_gower_weight_consistency.json").open("w", encoding="utf-8") as f:
    json.dump(gower_consistency, f, indent=2)

w2_summary = {
    "features_total": 10,
    "features_excluded_zero_variance": [s.name for s in fitted if s.is_zero_variance_],
    "features_active": len([s for s in fitted if not s.is_zero_variance_]),
    "family_sizes_before_exclusion": fam_counts_before,
    "family_sizes_after_exclusion": fam_counts_after,
    "total_weight_before_exclusion": round(total_before, 6),
    "total_weight_after_exclusion": round(total_after, 6),
    "expected_before_exact": "√3 + 1 + √2 + 2 = 6.14626",
    "expected_after_exact": "√3 + 1 + 1 + 2 = 5.73205",
    "derivation_of_change": (
        "b2i220 excluded for zero variance (0 unique non-null categories on FI); "
        "structural family drops from 2 features to 1; remaining structural feature "
        "b2i211's per-feature weight recomputes from 1/√2 ≈ 0.7071 to 1/√1 = 1.0. "
        "Net change = -0.7071 (b2i220 drops) + (1.0 - 0.7071) (b2i211 upweighted) = "
        "-0.4142 = -(√2 - 1)."
    ),
    "resulting_change": round(total_before - total_after, 6),
    "matches_expected_change_sqrt2_minus_1": abs((total_before - total_after) - (np.sqrt(2) - 1)) < 1e-6,
}
with (OUT / "A_w2_summary.json").open("w", encoding="utf-8") as f:
    json.dump(_to_py(w2_summary), f, indent=2)
print(f"wrote {OUT / 'A_w2_summary.json'}")

# =============================================================================
# PART B — loans_source_count normalization audit
# =============================================================================
print("\n=== PART B — loans_source_count normalization audit ===")

lsc = pd.to_numeric(sample["loans_source_count"], errors="coerce")
lsc_nn = lsc.dropna().to_numpy().astype(int)
print(f"non-null count: {len(lsc_nn)} / 20000  pct = {100*len(lsc_nn)/20000:.2f}%")

distribution = pd.Series(lsc_nn).value_counts().sort_index()
dist_rows = []
for val, cnt in distribution.items():
    dist_rows.append({
        "value": int(val), "count": int(cnt),
        "pct_of_observed": round(100.0 * cnt / len(lsc_nn), 4),
        "pct_of_sample": round(100.0 * cnt / 20_000, 4),
    })
with (OUT / "B_loans_source_count_distribution.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(dist_rows[0].keys()))
    w.writeheader()
    for r in dist_rows: w.writerow(r)
print(f"wrote {OUT / 'B_loans_source_count_distribution.csv'}")
print("  Distribution of loans_source_count:")
for r in dist_rows:
    print(f"    value={r['value']:>2d}  count={r['count']:>6,}  "
          f"pct_observed={r['pct_of_observed']:>6.2f}%  pct_sample={r['pct_of_sample']:>6.2f}%")

summary_stats = {
    "n_nonnull": int(len(lsc_nn)),
    "n_null": int(lsc.isna().sum()),
    "min": int(lsc_nn.min()),
    "max": int(lsc_nn.max()),
    "range": int(lsc_nn.max() - lsc_nn.min()),
    "median": float(np.median(lsc_nn)),
    "mean": float(lsc_nn.mean()),
    "q25": float(np.percentile(lsc_nn, 25)),
    "q75": float(np.percentile(lsc_nn, 75)),
    "iqr": float(np.percentile(lsc_nn, 75) - np.percentile(lsc_nn, 25)),
    "std": float(lsc_nn.std()),
    "n_unique_values": int(np.unique(lsc_nn).size),
}
with (OUT / "B_loans_source_count_summary.json").open("w", encoding="utf-8") as f:
    json.dump(summary_stats, f, indent=2)
print("  Summary stats:", summary_stats)

# Three policies for the normalization range
range_A = float(lsc_nn.max() - lsc_nn.min())  # Policy A: full observed range
range_B = range_A * 0.5                         # Policy B: currently implemented (max-min)*0.5
# Policy C: 98th-percentile-trimmed range, suitable for a heavy-tailed concentrated count
p98 = float(np.percentile(lsc_nn, 98))
p02 = float(np.percentile(lsc_nn, 2))
range_C = max(p98 - p02, 1e-9)

# Deterministic pair sample (seeded, not full 200M)
n_pair_sample = 50_000
rng_pair = np.random.default_rng(SEED)
nn_idx = np.where(lsc.notna().to_numpy())[0]
if len(nn_idx) >= 2:
    pair_i = rng_pair.choice(nn_idx, size=n_pair_sample, replace=True)
    pair_j = rng_pair.choice(nn_idx, size=n_pair_sample, replace=True)
    # Drop i==j pairs
    diff_mask = pair_i != pair_j
    pair_i = pair_i[diff_mask]; pair_j = pair_j[diff_mask]
    v_i = lsc.iloc[pair_i].to_numpy().astype(float)
    v_j = lsc.iloc[pair_j].to_numpy().astype(float)
    raw_abs_diff = np.abs(v_i - v_j)
    policies = {}
    for name, rng_val in (("A_full_range", range_A), ("B_half_range", range_B), ("C_p02_p98_range", range_C)):
        d = np.minimum(raw_abs_diff / rng_val, 1.0)
        policies[name] = d
    # Rank correlation vs Policy A for each
    from scipy.stats import spearmanr
    spearman_B_vs_A = float(spearmanr(policies["B_half_range"], policies["A_full_range"]).statistic)
    spearman_C_vs_A = float(spearmanr(policies["C_p02_p98_range"], policies["A_full_range"]).statistic)
    # Pair-type classification
    pair_is_shg = is_shg_arr[pair_i] & is_shg_arr[pair_j]
    pair_is_nko = (~is_shg_arr[pair_i]) & (~is_shg_arr[pair_j])
    pair_mixed = is_shg_arr[pair_i] != is_shg_arr[pair_j]

    policy_rows = []
    for name in ("A_full_range", "B_half_range", "C_p02_p98_range"):
        d = policies[name]
        for pt_name, pt_mask in (("SHG-SHG", pair_is_shg),
                                    ("NKO-NKO", pair_is_nko),
                                    ("MIXED", pair_mixed),
                                    ("ALL", np.ones(len(d), dtype=bool))):
            if not pt_mask.any(): continue
            dp = d[pt_mask]
            policy_rows.append({
                "policy": name,
                "pair_type": pt_name,
                "n_pairs": int(pt_mask.sum()),
                "mean_dissimilarity": round(float(dp.mean()), 6),
                "median_dissimilarity": round(float(np.median(dp)), 6),
                "p95_dissimilarity": round(float(np.percentile(dp, 95)), 6),
                "pct_at_max_dissimilarity_1p0": round(100.0 * (dp >= 1.0 - 1e-9).sum() / len(dp), 4),
                "pct_zero_dissimilarity": round(100.0 * (dp < 1e-9).sum() / len(dp), 4),
            })
    with (OUT / "B_policy_comparison.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(policy_rows[0].keys()))
        w.writeheader()
        for r in policy_rows: w.writerow(r)
    print(f"wrote {OUT / 'B_policy_comparison.csv'}  ({len(policy_rows)} rows)")

    # Policies summary
    policies_summary = {
        "n_pairs_sampled": int(len(policies["A_full_range"])),
        "range_A_full_observed": range_A,
        "range_B_half_observed": range_B,
        "range_C_p02_p98": range_C,
        "spearman_B_vs_A": spearman_B_vs_A,
        "spearman_C_vs_A": spearman_C_vs_A,
        "policy_recommendation": (
            "Policy A (full observed range, max-min) is the most defensible for a "
            "Gower-semantics-consistent dissimilarity on a concentrated integer count. "
            "Policy B (current, max-min × 0.5) is NOT the standard Gower semantics and "
            "doubles the typical contribution of this feature. Policy C (p02-p98 "
            "trimmed) is a defensible alternative only if the extremes are considered "
            "noisy, which the data does NOT support here (value distribution is a "
            "discrete count with legitimate tail values; no evidence of data-entry noise)."
        ),
    }
    with (OUT / "B_policies_summary.json").open("w", encoding="utf-8") as f:
        json.dump(policies_summary, f, indent=2)
    print("  Policy rank correlations vs A:")
    print(f"    B_half_range rho={spearman_B_vs_A:.6f}")
    print(f"    C_p02_p98 rho={spearman_C_vs_A:.6f}")

# =============================================================================
# PART C — PAM singleton + unreachable investigation (recompute from saved labels only)
# =============================================================================
print("\n=== PART C — PAM singleton + unreachable investigation ===")
pam_labels = pq.read_table(EXP_C / "pam_labels_4k.parquet").to_pandas()
pam_metrics = pd.read_csv(EXP_C / "pam_4k_metrics.csv")

singleton_rows = []
for policy_val in (0.5, 0.6):
    for k in (3, 4):
        col = f"pam_p{'050' if policy_val == 0.5 else '060'}_k{k}"
        labs = pam_labels[col].to_numpy()
        unique, counts = np.unique(labs, return_counts=True)
        for u, c in zip(unique.tolist(), counts.tolist()):
            if u == -1:
                singleton_rows.append({
                    "policy": policy_val, "k": k, "cluster_id": int(u),
                    "cluster_type": "unreachable", "size": int(c)})
            elif c == 1:
                # Find the row and its medoid sample index
                i_sample_pos = int(np.where(labs == u)[0][0])
                singleton_rows.append({
                    "policy": policy_val, "k": k, "cluster_id": int(u),
                    "cluster_type": "SINGLETON", "size": int(c),
                    "sample_row_at_singleton": i_sample_pos,
                })
            else:
                singleton_rows.append({
                    "policy": policy_val, "k": k, "cluster_id": int(u),
                    "cluster_type": "non_singleton", "size": int(c)})
with (OUT / "C_pam_singleton_inventory.csv").open("w", newline="", encoding="utf-8") as f:
    all_keys = set()
    for r in singleton_rows: all_keys.update(r.keys())
    key_order = ["policy", "k", "cluster_id", "cluster_type", "size", "sample_row_at_singleton"]
    key_order = [k for k in key_order if k in all_keys]
    w = csv.DictWriter(f, fieldnames=key_order)
    w.writeheader()
    for r in singleton_rows: w.writerow({k: r.get(k, "") for k in key_order})
print(f"wrote {OUT / 'C_pam_singleton_inventory.csv'}  ({len(singleton_rows)} rows)")

# PAM implementation audit — code inspection summary
pam_audit = {
    "BUILD_phase_description": (
        "First medoid: argmin over points of (sum of finite row distances / "
        "count of finite neighbours). Subsequent medoids: greedy; each iteration "
        "picks the candidate minimizing score_val = n_unreach * 1e12 + sum_of_finite_min_distances. "
        "The 1e12 penalty forces BUILD to prioritize reducing the unreachable count."
    ),
    "SWAP_phase_description": (
        "For each medoid slot (mi) and each non-medoid candidate (h), try replacing "
        "medoid[mi] with h; accept the single best swap per round that (a) does NOT "
        "increase n_unreach, and (b) reduces total cost by more than 1e-12. Terminate "
        "when no improving swap exists in a full round."
    ),
    "inf_treatment": (
        "np.inf is preserved as a distance value throughout. _assign() labels any "
        "point whose closest-medoid distance is non-finite as -1. Cost is the sum "
        "of finite closest-medoid distances only — unreachable points contribute "
        "nothing to the cost."
    ),
    "empty_cluster_handling": (
        "No explicit empty-cluster handling. A medoid with no other points assigned "
        "produces a singleton cluster (size 1 = just the medoid itself). These are "
        "preserved as-is."
    ),
    "convergence": (
        "SWAP terminates when no swap in a full round improves cost. max_swap_rounds "
        "(default 100) is a hard upper bound."
    ),
    "deterministic_tie_breaking": (
        "Numpy argmin ties: first-occurrence wins. Seed determines batch of candidates "
        "examined; ties within the inner for-loop break by first-encountered."
    ),
    "singleton_origin_diagnosis": (
        "The singleton clusters at k=3 and k=4 arise because the finite-distance "
        "graph has many small components (isolated points or 2-3-point islands). "
        "BUILD's n_unreach penalty forces it to pick a medoid that reaches at least "
        "one previously-unreachable point. If an isolated point x has finite "
        "distance only to itself (D[x, x] = 0), then picking x as a medoid reduces "
        "n_unreach by exactly 1 — creating a singleton cluster {x}. This is NOT a "
        "PAM bug; it is a faithful consequence of the overlap-policy-induced "
        "infinite distances combined with the isolated-vertex graph structure."
    ),
    "silhouette_near_identical_across_k": (
        "Each extra medoid at k=3 and k=4 only covers 1-2 previously-unreachable "
        "points (singleton or near-singleton clusters). The dominant 3398+495 "
        "partition is unchanged across k=2, 3, 4. The silhouette computation "
        "samples points; since only ~1-2 rows change label, the mean silhouette "
        "barely moves."
    ),
    "metric_treatment": {
        "clustered_observations": "label >= 0 AND not a size-1 cluster",
        "noise_label_minus_1": "label == -1 (excluded from cost, Cramer V, and silhouette)",
        "singleton_clusters": "label >= 0 AND cluster size == 1 (included in n_clusters_nonempty but silhouette contribution is 0)",
        "subcohort_breakdowns": "computed on valid (label >= 0) rows only",
    },
    "reliability_assessment_for_future_sensitivity_work": (
        "RELIABLE FOR DIAGNOSTIC USE. The implementation faithfully honors the "
        "'do not replace inf with large finite' constraint and produces honest "
        "outputs with transparent singleton/unreachable behaviour. For a future "
        "HDBSCAN comparison, singletons and unreachable labels should be mapped "
        "to HDBSCAN noise (-1) to allow fair cross-algorithm comparison."
    ),
}
with (OUT / "C_pam_implementation_audit.json").open("w", encoding="utf-8") as f:
    json.dump(pam_audit, f, indent=2)
print(f"wrote {OUT / 'C_pam_implementation_audit.json'}")

# Count singletons per run from saved labels
print("  Singleton / unreachable counts by run (from saved labels):")
for policy_val in (0.5, 0.6):
    for k in (2, 3, 4):
        col = f"pam_p{'050' if policy_val == 0.5 else '060'}_k{k}"
        labs = pam_labels[col].to_numpy()
        unique, counts = np.unique(labs, return_counts=True)
        singletons = int(sum(1 for c in counts if c == 1))
        non_single = int(sum(1 for u, c in zip(unique, counts) if c > 1 and u != -1))
        unreachable = int(counts[unique == -1].sum() if (unique == -1).any() else 0)
        print(f"    policy={policy_val} k={k}: non-singleton={non_single}  singletons={singletons}  unreachable={unreachable}")

# =============================================================================
# PART D — 20,000-row connectivity audit (union-find, blockwise overlap only)
# =============================================================================
print("\n=== PART D — 20k connectivity audit (union-find; no distance matrix) ===")

# Build availability matrix for the ACTIVE features (9 after excluding b2i220)
specs_active_mask = np.array([not s.is_zero_variance_ for s in fitted])
active_specs = [s for s, m in zip(fitted, specs_active_mask) if m]
weights_active = np.array([weights_after[s.name] for s in active_specs], dtype=np.float32)
total_w = float(weights_active.sum())

# Prepare availability per row
feature_data_full = {s.name: (sample[s.name].to_numpy() if s.kind == "continuous"
                                else sample[s.name].astype(object).to_numpy())
                     for s in fitted}
_values, _avail = prepare_feature_arrays(feature_data_full, fitted)
avail_active = _avail[:, specs_active_mask]  # (20000, 9)
N = 20_000

# Union-find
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

connectivity_results = {}
try:
    import psutil
    _psutil = True
except Exception:
    _psutil = False

for policy_name, min_wshare in (("0.50", 0.50), ("0.60", 0.60)):
    print(f"  policy={policy_name}  computing blockwise overlap + union-find ...")
    uf = UF(N)
    t0 = time.time()
    n_edges = 0
    CHUNK = 1000
    for i0 in range(0, N, CHUNK):
        i1 = min(i0 + CHUNK, N)
        ai = avail_active[i0:i1][:, None, :]
        for j0 in range(i0, N, CHUNK):
            j1 = min(j0 + CHUNK, N)
            aj = avail_active[j0:j1][None, :, :]
            both = (ai.astype(np.int8) & aj.astype(np.int8))  # (A, B, F)
            cnt = both.sum(axis=2).astype(np.int16)
            w_both = both.astype(np.float32) * weights_active
            wshare = w_both.sum(axis=2) / total_w
            # Upper-triangle mask
            gi = np.arange(i0, i1)[:, None]
            gj = np.arange(j0, j1)[None, :]
            upper = gi < gj
            valid = (cnt >= 4) & (wshare >= min_wshare) & upper
            if valid.any():
                ii, jj = np.where(valid)
                ii_g = i0 + ii; jj_g = j0 + jj
                for a, b in zip(ii_g.tolist(), jj_g.tolist()):
                    uf.union(a, b)
                n_edges += int(valid.sum())
        if (i0 // CHUNK) % 5 == 0:
            print(f"    streamed {i0}/{N}  n_edges_so_far={n_edges:,}  elapsed={time.time()-t0:.1f}s")
    elapsed = time.time() - t0
    # Enumerate components
    roots = np.array([uf.find(i) for i in range(N)])
    unique_roots, root_counts = np.unique(roots, return_counts=True)
    n_components = len(unique_roots)
    largest = int(root_counts.max())
    # Second largest
    sorted_counts = np.sort(root_counts)[::-1]
    second = int(sorted_counts[1]) if len(sorted_counts) > 1 else 0
    isolated = int((root_counts == 1).sum())
    # Component-size distribution
    size_dist = pd.Series(root_counts).value_counts().sort_index(ascending=False)

    # Composition of largest + isolated by SHG/NKO
    largest_root = int(unique_roots[root_counts.argmax()])
    largest_mask = roots == largest_root
    largest_shg = int(is_shg_arr[largest_mask].sum())
    largest_nko = int((~is_shg_arr[largest_mask]).sum())
    iso_mask = np.isin(roots, unique_roots[root_counts == 1])
    iso_shg = int(is_shg_arr[iso_mask].sum())
    iso_nko = int((~is_shg_arr[iso_mask]).sum())

    # Memory audit
    if _psutil:
        rss_mb = psutil.Process().memory_info().rss / 1024 / 1024
    else:
        rss_mb = None

    connectivity_results[policy_name] = {
        "policy_min_weighted_share": min_wshare,
        "n_eligible_finite_edges": int(n_edges),
        "n_rejected_pairs": int(N * (N - 1) // 2 - n_edges),
        "pct_edges_eligible": round(100.0 * n_edges / (N * (N - 1) // 2), 4),
        "n_connected_components": int(n_components),
        "largest_component_size": largest,
        "largest_component_share": round(largest / N, 6),
        "second_largest_component_size": second,
        "n_isolated_vertices": isolated,
        "largest_component_composition": {"SHG": largest_shg, "NIC_K_only": largest_nko},
        "isolated_vertices_composition": {"SHG": iso_shg, "NIC_K_only": iso_nko},
        "meets_95pct_largest_criterion": bool(largest / N >= 0.95),
        "elapsed_seconds": round(elapsed, 2),
        "peak_rss_mb": round(rss_mb, 1) if rss_mb else "psutil_not_available",
    }
    # Per-size distribution (top 20)
    size_rows = [{"component_size": int(k), "n_components_of_this_size": int(v)}
                  for k, v in size_dist.items()][:30]
    with (OUT / f"D_connectivity_size_dist_p{policy_name.replace('.', '')}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(size_rows[0].keys()))
        w.writeheader()
        for r in size_rows: w.writerow(r)

    print(f"  policy={policy_name}:  components={n_components}  largest={largest} "
          f"({largest/N*100:.2f}%)  second={second}  isolated={isolated}  "
          f"edges={n_edges:,}  elapsed={elapsed:.1f}s")

with (OUT / "D_connectivity_summary.json").open("w", encoding="utf-8") as f:
    json.dump(_to_py(connectivity_results), f, indent=2)
print(f"wrote {OUT / 'D_connectivity_summary.json'}")

# =============================================================================
# PART E — HDBSCAN availability audit (no install, no fit)
# =============================================================================
print("\n=== PART E — HDBSCAN availability audit (read-only) ===")
e_rows = []
for pkg in ("hdbscan", "sklearn.cluster", "sklearn_extra.cluster", "pyclustering"):
    try:
        if pkg == "sklearn.cluster":
            from sklearn.cluster import HDBSCAN as _H
            e_rows.append({"package": pkg, "status": "AVAILABLE", "note": "sklearn.cluster.HDBSCAN present"})
        else:
            mod = __import__(pkg)
            v = getattr(mod, "__version__", "unknown")
            e_rows.append({"package": pkg, "status": "AVAILABLE", "note": f"version={v}"})
    except ImportError as e:
        e_rows.append({"package": pkg, "status": "NOT_AVAILABLE", "note": str(e)})

# Environment info
import platform
env_info = {
    "python_version": sys.version.split()[0],
    "python_executable": sys.executable,
    "platform": platform.platform(),
    "numpy": np.__version__,
    "pandas": pd.__version__,
    "pyarrow": pa.__version__,
    "venv_detected": "/.venv/" in sys.executable.replace("\\", "/"),
}
# pip metadata
try:
    import importlib.metadata as im
    installed = {d.metadata["Name"]: d.version for d in im.distributions()
                 if d.metadata and d.metadata["Name"]}
except Exception:
    installed = {}

with (OUT / "E_hdbscan_availability.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["package", "status", "note"])
    w.writeheader()
    for r in e_rows: w.writerow(r)
with (OUT / "E_environment_info.json").open("w", encoding="utf-8") as f:
    json.dump({"env": env_info, "relevant_installed_packages": {
        k: v for k, v in installed.items()
        if k.lower() in {"numpy", "pandas", "pyarrow", "scipy", "matplotlib",
                          "scikit-learn", "hdbscan", "sklearn-extra", "pyclustering",
                          "nbformat", "nbconvert", "jupyter", "ipykernel", "fastcluster"}
    }}, f, indent=2)
print(f"wrote {OUT / 'E_hdbscan_availability.csv'} and {OUT / 'E_environment_info.json'}")
for r in e_rows:
    print(f"  {r['package']}: {r['status']} — {r['note'][:80]}")

# Install route recommendation (not executed)
install_options = {
    "option_1_pypi_hdbscan_standalone": {
        "command": "pip install hdbscan",
        "description": "Standalone HDBSCAN package (McInnes et al.). Pure Python, requires Cython extensions.",
        "risk": "sandbox classifier previously DENIED pip install; re-attempt requires user approval",
    },
    "option_2_scikit_learn_builtin_hdbscan": {
        "command": "pip install \"scikit-learn>=1.3\"",
        "description": "scikit-learn 1.3+ ships a built-in HDBSCAN. Simpler dependency surface.",
        "risk": "same sandbox classifier denial applies; also installs scipy which is already present",
    },
    "option_3_local_wheel": {
        "command": "pip install --no-deps path/to/local/hdbscan.whl",
        "description": "Pre-downloaded wheel from an approved local path.",
        "risk": "requires user to provide a verified wheel",
    },
    "option_4_not_recommended_numpy_implementation": {
        "command": "n/a",
        "description": "Implement HDBSCAN from scratch in numpy.",
        "risk": "HIGH — HDBSCAN has many subtle algorithmic details (core-distance, mutual reachability, MST, condensed tree, stability); correctness hard to validate without reference.",
    },
}
with (OUT / "E_hdbscan_install_options.json").open("w", encoding="utf-8") as f:
    json.dump(install_options, f, indent=2)

# =============================================================================
# Final SHA re-check
# =============================================================================
print("\n=== Final SHA verification ===")
assert _sha256(MASTER) == MASTER_SHA, "canonical master SHA changed!"
print(f"  canonical master SHA unchanged: {MASTER_SHA[:16]}... ✓")

print("\nDONE — Option C readiness audit complete. No clustering fitted. No distance matrix built.")
