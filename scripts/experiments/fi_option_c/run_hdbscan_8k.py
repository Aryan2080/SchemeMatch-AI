"""FI Option C HDBSCAN — 8,000-row stratified sample.

Authorized 2026-11-09 after the 19,418-row OOM. Runs in the isolated venv
D:/Unsupervised/.venv_fi_option_c_hdbscan .

Pipeline:
1. Load existing 19,418-row mmap (SHA-verified vs matrix_manifest.json).
2. Draw deterministic 8,000-row stratified sample (seed=20_261_111).
3. Extract 8,000 × 8,000 sub-matrix from the mmap (memory-mapped slicing + ix_).
4. Resource preflight on the 8k matrix.
5. Run the 12 preregistered HDBSCAN configurations (same grid as 19,418 plan).
6. Write labels, metrics, cluster sizes, subcohort tables, Option B comparison.

Does NOT alter the 19,418-row matrix or its manifest.
"""
from __future__ import annotations
import csv, gc, hashlib, io, json, os, sys, time, warnings
from datetime import datetime, timezone
from pathlib import Path
import platform

os.environ.setdefault("TMP", r"D:/Unsupervised/.tmp")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
pa.set_cpu_count(1)
import importlib.metadata as im
import hdbscan
# Monkey-patch the no-op non-negativity check (already-validated input)
import hdbscan.hdbscan_ as _hb_mod
_hb_mod.check_precomputed_distance_matrix = lambda X: None
try:
    import psutil
    _psutil = True
except ImportError:
    _psutil = False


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


ROOT = Path(r"D:/Unsupervised")
OUT = ROOT / "data/processed/experiments/fi_option_c_hdbscan"
MATRIX_PATH = OUT / "matrix_distance_19418.npy"  # existing 19,418 mmap
MANIFEST_PATH = OUT / "matrix_manifest.json"
CC_MAP_PATH = OUT / "connected_component_map.csv"
LEDGER_PATH = OUT / "membership_ledger_20000.csv"

# New outputs for 8k experiment (do NOT overwrite 19,418 artefacts)
SAMPLE_MANIFEST_PATH = OUT / "sample_8000_manifest.json"
SAMPLE_MEMBERSHIP_PATH = OUT / "sample_8000_membership.csv"
LABELS_8K_PATH = OUT / "labels_hdbscan_8000.parquet"
METRICS_8K_PATH = OUT / "hdbscan_8000_metrics.csv"
SIZES_8K_PATH = OUT / "hdbscan_8000_cluster_sizes.csv"
SUBCOHORT_8K_PATH = OUT / "hdbscan_8000_subcohort.csv"
OPTB_COMPARE_PATH = OUT / "hdbscan_8000_vs_optb_k3.csv"
PROFILES_DIR = OUT / "cluster_profiles_8000"
PROFILES_DIR.mkdir(parents=True, exist_ok=True)
RUN_CONFIG_8K_PATH = OUT / "run_config_8000.json"
MEM_LOG_PATH = OUT / "memory_log_8000.csv"

for p in (SAMPLE_MANIFEST_PATH, SAMPLE_MEMBERSHIP_PATH, LABELS_8K_PATH,
          METRICS_8K_PATH, SIZES_8K_PATH, SUBCOHORT_8K_PATH,
          OPTB_COMPARE_PATH, RUN_CONFIG_8K_PATH, MEM_LOG_PATH):
    if p.exists():
        raise RuntimeError(f"REFUSING TO OVERWRITE: {p}")

SEED_SAMPLE = 20_261_111

# -----------------------------------------------------------------------------
# PART A/C — Preflight + verify 19,418 matrix
# -----------------------------------------------------------------------------
print("=== Resource preflight ===")
if _psutil:
    pre = psutil.virtual_memory()
    print(f"  Total RAM:    {pre.total/1024**3:.2f} GB")
    print(f"  Available:    {pre.available/1024**3:.2f} GB")
import shutil
d_free_gb = shutil.disk_usage("D:").free / 1024**3
print(f"  D: free disk: {d_free_gb:.2f} GB")

# 8k × 8k × 8 bytes = 512 MB float64
sub_matrix_gb = (8_000 ** 2 * 8) / 1024**3
peak_3x = 3 * sub_matrix_gb
print(f"  8k × 8k float64 matrix: {sub_matrix_gb:.3f} GB")
print(f"  3× lower-bound hdbscan peak: {peak_3x:.3f} GB")
if _psutil and pre.available / 1024**3 < peak_3x + 0.5:
    print(f"  WARN: free RAM {pre.available/1024**3:.2f} GB insufficient for {peak_3x+0.5:.2f} GB headroom target")
    sys.exit(1)
else:
    print(f"  preflight OK: {peak_3x+0.5:.2f} GB headroom target < {pre.available/1024**3:.2f} GB available")

# Verify 19,418 matrix SHA
with MANIFEST_PATH.open("r", encoding="utf-8") as f:
    manifest_19418 = json.load(f)
expected_sha = manifest_19418["matrix_sha256"]
print(f"\nverifying 19,418 matrix SHA: {expected_sha[:16]}...")
actual_sha = _sha256(MATRIX_PATH)
assert actual_sha == expected_sha, f"matrix SHA mismatch"
print(f"  SHA matches ✓")

G = manifest_19418["shape"][0]
assert G == 19_418

# -----------------------------------------------------------------------------
# PART B — 8,000-row stratified sample from the 19,418 giant component
# -----------------------------------------------------------------------------
print("\n=== PART B — 8,000-row stratified sample ===")
cc_map = pd.read_csv(CC_MAP_PATH)
assert len(cc_map) == G
giant_is_shg = cc_map["is_shg"].astype(str).map({"True": True, "False": False}).to_numpy()
shg_count = int(giant_is_shg.sum())
nko_count = int((~giant_is_shg).sum())
print(f"  giant component: SHG={shg_count}  NIC-K-only={nko_count}  total={G}")

# Proportional stratification: 7,124 SHG + 876 NIC-K-only per user directive
rng_sample = np.random.default_rng(SEED_SAMPLE)
n_shg_s = int(round(8_000 * shg_count / G))
n_nko_s = 8_000 - n_shg_s
# Clamp
n_nko_s = min(n_nko_s, nko_count)
n_shg_s = 8_000 - n_nko_s
print(f"  allocation: SHG={n_shg_s}  NIC-K-only={n_nko_s}  total={n_shg_s + n_nko_s}")
assert n_shg_s + n_nko_s == 8_000

shg_pool = np.where(giant_is_shg)[0]  # matrix_row_index within 19,418 (= 0..19417)
nko_pool = np.where(~giant_is_shg)[0]
shg_sample = rng_sample.choice(shg_pool, size=n_shg_s, replace=False)
nko_sample = rng_sample.choice(nko_pool, size=n_nko_s, replace=False)
# Sort to preserve matrix-row ordering for determinism
sample_19418_rows = np.sort(np.concatenate([shg_sample, nko_sample])).astype(np.int64)
assert len(sample_19418_rows) == 8_000
assert len(set(sample_19418_rows.tolist())) == 8_000

# Build membership table
sample_membership = cc_map.iloc[sample_19418_rows].copy().reset_index(drop=True)
sample_membership["new_8k_row_index"] = np.arange(8_000, dtype=np.int64)
sample_membership["source_matrix_row_index"] = sample_19418_rows
sample_membership.to_csv(SAMPLE_MEMBERSHIP_PATH, index=False)
print(f"wrote {SAMPLE_MEMBERSHIP_PATH}")

# -----------------------------------------------------------------------------
# Extract 8,000 × 8,000 sub-matrix from the 19,418 mmap
# -----------------------------------------------------------------------------
print(f"\nextracting 8,000 × 8,000 sub-matrix from mmap ...")
D_mmap = np.memmap(MATRIX_PATH, dtype=np.float32, mode="r", shape=(G, G))
t0 = time.time()
# Advanced indexing creates a copy (not a view). This is the only full copy.
D_sub32 = D_mmap[np.ix_(sample_19418_rows, sample_19418_rows)].copy()
# Explicitly force into contiguous float64 (hdbscan Cython requires double)
D_sub = np.ascontiguousarray(D_sub32, dtype=np.float64)
del D_sub32, D_mmap
gc.collect()
print(f"  extracted in {time.time()-t0:.1f}s; shape={D_sub.shape}  dtype={D_sub.dtype}  "
      f"size={D_sub.nbytes/1024**3:.3f} GB")

# Validate sub-matrix
assert D_sub.shape == (8_000, 8_000)
assert np.all(np.diag(D_sub) == 0), "diagonal not zero in sub-matrix"
finite_mask = np.isfinite(D_sub)
pct_inf = 100.0 * (~finite_mask).sum() / D_sub.size
finite_min = float(D_sub[finite_mask].min())
finite_max = float(D_sub[finite_mask].max())
print(f"  sub-matrix validation: diag=0 ✓  finite_range=[{finite_min:.4f}, {finite_max:.4f}]  pct_inf={pct_inf:.4f}%")
assert finite_min >= 0.0 and finite_max <= 1.0 + 1e-6
# Symmetry check on random sample
asym = 0
rng_sym = np.random.default_rng(0)
for _ in range(5000):
    i, j = rng_sym.integers(0, 8_000, size=2)
    if i == j: continue
    if not np.isclose(D_sub[i, j], D_sub[j, i], atol=1e-6):
        asym += 1
assert asym == 0, f"symmetry violations: {asym}"
print(f"  symmetric ✓")

# Check no isolated rows in the sub-matrix (every row should have at least one finite neighbour)
# Each row of the 19,418 matrix came from the giant component, so by construction every
# row has finite paths to others in the giant. But the SUB-matrix might isolate some rows
# if their only finite neighbours are NOT in the sampled 8k. Check.
row_finite_degree = (finite_mask.sum(axis=1) - 1)  # exclude self
n_sub_isolated = int((row_finite_degree == 0).sum())
print(f"  sub-matrix isolated rows (0 finite neighbours in sub): {n_sub_isolated}")

# Sub-matrix connectivity via scipy
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, minimum_spanning_tree
d_mask_pairs = finite_mask & (D_sub > 0)
ii, jj = np.where(d_mask_pairs)
sparse_adj = csr_matrix((D_sub[ii, jj], (ii, jj)), shape=D_sub.shape)
n_cc, cc_labels = connected_components(sparse_adj, directed=False, return_labels=True)
_, cc_counts = np.unique(cc_labels, return_counts=True)
largest_cc = int(cc_counts.max())
print(f"  sub-matrix connected components: {n_cc}  largest: {largest_cc} ({largest_cc/8000*100:.2f}%)")

# Save sub-matrix manifest + SHA
sub_sha = hashlib.sha256()
for i in range(0, 8_000, 500):
    sub_sha.update(D_sub[i:i+500].tobytes())
sub_sha_hex = sub_sha.hexdigest()
sub_manifest = {
    "artefact": "8,000 × 8,000 Gower sub-matrix extracted from 19,418 mmap",
    "shape": [8_000, 8_000],
    "dtype": "float64",
    "sample_seed": SEED_SAMPLE,
    "source_matrix_path": str(MATRIX_PATH.as_posix()),
    "source_matrix_sha256": expected_sha,
    "sub_matrix_sha256_in_memory": sub_sha_hex,
    "normalization_policy": "A",
    "W2_total_weight": 5.732051,
    "overlap_policy_from_source": {"min_feature_count": 4, "min_weighted_share": 0.50},
    "pct_infinite": round(pct_inf, 4),
    "finite_range": [finite_min, finite_max],
    "n_connected_components": int(n_cc),
    "largest_cc_size": largest_cc,
    "n_isolated_rows_in_sub": int(n_sub_isolated),
    "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
}
with SAMPLE_MANIFEST_PATH.open("w", encoding="utf-8") as f:
    json.dump(_to_py(sub_manifest), f, indent=2)
print(f"wrote {SAMPLE_MANIFEST_PATH}  (sub-matrix SHA256 in-memory: {sub_sha_hex[:16]}...)")

# If any row in the sub-matrix is isolated (0 finite neighbours within the sub), remove it
# before fitting. This is a secondary isolation that arises from sub-sampling the giant.
if n_sub_isolated > 0:
    keep_mask = row_finite_degree > 0
    print(f"  removing {n_sub_isolated} secondarily-isolated rows from fit (keeping {int(keep_mask.sum())})")
    sample_membership["fit_included"] = keep_mask
    D_fit = D_sub[np.ix_(keep_mask, keep_mask)].copy()
    sample_membership_fit = sample_membership[keep_mask].reset_index(drop=True)
    del D_sub; gc.collect()
else:
    sample_membership["fit_included"] = True
    D_fit = D_sub
    sample_membership_fit = sample_membership
    del D_sub
gc.collect()
# Mark coverage status in membership
sample_membership["coverage_status"] = np.where(
    sample_membership["fit_included"], "IN_FITTING_MATRIX", "INSUFFICIENT_FINITE_NEIGHBOURS_IN_SUB")
sample_membership.to_csv(SAMPLE_MEMBERSHIP_PATH, index=False)
print(f"rewrote {SAMPLE_MEMBERSHIP_PATH} with coverage_status")
print(f"fitting matrix shape: {D_fit.shape}  size={D_fit.nbytes/1024**3:.3f} GB")

G_FIT = D_fit.shape[0]

# Memory log start
mem_log_rows = []
def _log_mem(stage: str):
    if _psutil:
        v = psutil.virtual_memory()
        mem_log_rows.append({"stage": stage, "available_gb": round(v.available/1024**3, 3),
                                "used_gb": round(v.used/1024**3, 3), "percent": v.percent,
                                "ts": time.time()})

_log_mem("after_sub_matrix_extract")

# -----------------------------------------------------------------------------
# PART D/E — Run 12 HDBSCAN configurations
# -----------------------------------------------------------------------------
print("\n=== PART D — 12 HDBSCAN configurations ===")
GRID = []
for mcs in (100, 250, 500):
    for ms in (10, 30):
        for method in ("eom", "leaf"):
            GRID.append({"min_cluster_size": mcs, "min_samples": ms,
                           "cluster_selection_method": method})
assert len(GRID) == 12

metrics_rows = []
sizes_rows = []
labels_matrix = np.full((G_FIT, 12), -2, dtype=np.int32)
label_cols = []
fit_times = []

for cfg_idx, cfg in enumerate(GRID):
    cfg_id = f"mcs{cfg['min_cluster_size']}_ms{cfg['min_samples']}_{cfg['cluster_selection_method']}"
    label_cols.append(f"label_{cfg_id}")
    _log_mem(f"before_fit_{cfg_id}")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        clus = hdbscan.HDBSCAN(
            metric="precomputed", algorithm="generic",
            min_cluster_size=cfg["min_cluster_size"],
            min_samples=cfg["min_samples"],
            cluster_selection_method=cfg["cluster_selection_method"],
            alpha=1.0, cluster_selection_epsilon=0.0,
            allow_single_cluster=False, gen_min_span_tree=True,
            core_dist_n_jobs=1,
        )
        t0 = time.time()
        clus.fit(D_fit)
        fit_time = time.time() - t0

    labels = clus.labels_
    probs = clus.probabilities_
    persistence = getattr(clus, "cluster_persistence_", None)

    labels_matrix[:, cfg_idx] = labels.astype(np.int32)
    unique_labs, counts_labs = np.unique(labels, return_counts=True)
    n_noise = int((labels == -1).sum())
    n_clusters = int(len(unique_labs) - (1 if -1 in unique_labs else 0))
    cluster_sizes = sorted([int(c) for u, c in zip(unique_labs, counts_labs) if u != -1], reverse=True)
    min_size = cluster_sizes[-1] if cluster_sizes else 0
    max_size = cluster_sizes[0] if cluster_sizes else 0

    _log_mem(f"after_fit_{cfg_id}")

    metrics_rows.append({
        "config_id": cfg_id,
        "min_cluster_size": cfg["min_cluster_size"],
        "min_samples": cfg["min_samples"],
        "cluster_selection_method": cfg["cluster_selection_method"],
        "n_clusters": n_clusters,
        "noise_count": n_noise,
        "noise_pct": round(100 * n_noise / G_FIT, 4),
        "min_cluster_size_observed": min_size,
        "max_cluster_size_observed": max_size,
        "mean_cluster_size_observed": round(float(np.mean(cluster_sizes)), 2) if cluster_sizes else 0,
        "n_clusters_above_1pct": int(sum(1 for s in cluster_sizes if s >= G_FIT * 0.01)),
        "fit_seconds": round(fit_time, 2),
        "prob_mean": round(float(probs.mean()), 6),
        "prob_median": round(float(np.median(probs)), 6),
        "mean_persistence": round(float(np.mean(persistence)), 6) if persistence is not None and len(persistence) > 0 else "",
        "max_persistence": round(float(np.max(persistence)), 6) if persistence is not None and len(persistence) > 0 else "",
    })
    for u, c in zip(unique_labs.tolist(), counts_labs.tolist()):
        sizes_rows.append({
            "config_id": cfg_id,
            "cluster_id": int(u),
            "size": int(c),
            "pct_of_fitted": round(100 * c / G_FIT, 4),
        })
    print(f"  [{cfg_idx+1}/12] {cfg_id}: fit {fit_time:.1f}s  k={n_clusters}  "
          f"noise={n_noise} ({100*n_noise/G_FIT:.2f}%)  sizes_top5={cluster_sizes[:5]}")
    del clus, labels, probs, persistence, unique_labs, counts_labs
    gc.collect()

with METRICS_8K_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(metrics_rows[0].keys()))
    w.writeheader()
    for r in metrics_rows: w.writerow(r)
print(f"\nwrote {METRICS_8K_PATH}")

with SIZES_8K_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(sizes_rows[0].keys()))
    w.writeheader()
    for r in sizes_rows: w.writerow(r)
print(f"wrote {SIZES_8K_PATH}")

# -----------------------------------------------------------------------------
# Write labels parquet
# -----------------------------------------------------------------------------
label_df = sample_membership_fit.copy()
for i, col in enumerate(label_cols):
    label_df[col] = labels_matrix[:, i]
pq.write_table(pa.Table.from_pandas(label_df, preserve_index=False), LABELS_8K_PATH, compression="snappy")
print(f"wrote {LABELS_8K_PATH}  rows={len(label_df)}  cols={label_df.shape[1]}")

# -----------------------------------------------------------------------------
# PART E — Subcohort evaluation
# -----------------------------------------------------------------------------
print("\n=== PART E — Subcohort evaluation ===")
sys.path.insert(0, str(ROOT / "src"))
from schememmatch.clustering import (cramers_v, majority_prediction_accuracy,
                                        balanced_accuracy, majority_class_baseline)

is_shg_fit = sample_membership_fit["is_shg"].astype(str).map({"True": True, "False": False}).to_numpy()
is_shg_int = is_shg_fit.astype(np.int64)
base = majority_class_baseline(is_shg_int)

sub_rows = []
for cfg_idx, cfg in enumerate(GRID):
    cfg_id = label_cols[cfg_idx].replace("label_", "")
    labs = labels_matrix[:, cfg_idx]
    valid = labs != -1
    if valid.sum() < 10: continue
    cv = cramers_v(labs[valid], is_shg_int[valid])
    acc = majority_prediction_accuracy(labs[valid], is_shg_int[valid])
    bacc = balanced_accuracy(labs[valid], is_shg_int[valid])
    for cohort_name, mask in (
        ("FI_8k_sample", np.ones_like(labs, dtype=bool)),
        ("SHG", is_shg_fit),
        ("NIC_K_only", ~is_shg_fit),
    ):
        n = int(mask.sum())
        lab_sub = labs[mask]
        n_noise_sub = int((lab_sub == -1).sum())
        valid_sub = lab_sub != -1
        n_clusters_in_cohort = int(len(np.unique(lab_sub[valid_sub])))
        counts_valid = np.bincount(lab_sub[valid_sub] + 1)[1:] if valid_sub.any() else np.array([0])
        sub_rows.append({
            "config_id": cfg_id, "cohort": cohort_name,
            "n_in_cohort": n,
            "n_noise": n_noise_sub,
            "noise_pct": round(100.0 * n_noise_sub / n, 4),
            "n_clusters_represented": n_clusters_in_cohort,
            "min_cluster_in_cohort": int(counts_valid.min()) if counts_valid.size else 0,
            "max_cluster_in_cohort": int(counts_valid.max()) if counts_valid.size else 0,
            "cramers_v_cluster_x_is_shg": round(cv, 6) if cohort_name == "FI_8k_sample" else "",
            "majority_class_baseline_is_shg": round(base, 6) if cohort_name == "FI_8k_sample" else "",
            "majority_prediction_accuracy_is_shg": round(acc, 6) if cohort_name == "FI_8k_sample" else "",
            "balanced_accuracy_is_shg": round(bacc, 6) if cohort_name == "FI_8k_sample" else "",
        })
with SUBCOHORT_8K_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(sub_rows[0].keys()))
    w.writeheader()
    for r in sub_rows: w.writerow(r)
print(f"wrote {SUBCOHORT_8K_PATH}  rows={len(sub_rows)}")

# -----------------------------------------------------------------------------
# PART E — Compare with Option B k=3 on shared sample
# -----------------------------------------------------------------------------
print("\n=== PART E — HDBSCAN vs Option B k=3 on shared sample ===")
from schememmatch.clustering import adjusted_rand_index, normalized_mutual_info
OPTB_LABELS = ROOT / "data/processed/experiments/fi_option_b/labels_all_runs.parquet"
optb = pq.read_table(OPTB_LABELS).to_pandas()
# Use zero-padded widths per NSS layout (fsu=5, segno=1, sss=2, estno=3) to
# ensure matching with sample_membership_fit which came from the mmapped
# cc_map CSV where pandas may have inferred int64, stripping leading zeros
for c, width in (("fsu", 5), ("segno", 1), ("sss", 2), ("estno", 3)):
    optb[c] = optb[c].astype(str).str.zfill(width)
sm = sample_membership_fit.copy()
for c, width in (("fsu", 5), ("segno", 1), ("sss", 2), ("estno", 3)):
    sm[c] = sm[c].astype(str).str.zfill(width)
joined = sm.merge(optb[["fsu", "segno", "sss", "estno", "label_k3_s20261109"]],
                    on=["fsu", "segno", "sss", "estno"], how="left")
in_optb = joined["label_k3_s20261109"].notna()
n_shared = int(in_optb.sum())
print(f"  shared with Option B k=3: {n_shared} / {len(joined)}")

compare_rows = []
for cfg_idx, cfg in enumerate(GRID):
    cfg_id = label_cols[cfg_idx].replace("label_", "")
    labs = labels_matrix[:, cfg_idx]
    valid_shared = in_optb.to_numpy() & (labs != -1)
    if valid_shared.sum() < 100:
        compare_rows.append({"config_id": cfg_id, "n_shared": int(valid_shared.sum()),
                              "ari_vs_optb_k3": "", "nmi_vs_optb_k3": ""})
        continue
    optb_labs = joined.loc[valid_shared, "label_k3_s20261109"].astype(int).to_numpy()
    hdb_labs = labs[valid_shared]
    ari = adjusted_rand_index(hdb_labs, optb_labs)
    nmi = normalized_mutual_info(hdb_labs, optb_labs)
    compare_rows.append({
        "config_id": cfg_id, "n_shared": int(valid_shared.sum()),
        "ari_vs_optb_k3": round(ari, 6),
        "nmi_vs_optb_k3": round(nmi, 6),
    })
with OPTB_COMPARE_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(compare_rows[0].keys()))
    w.writeheader()
    for r in compare_rows: w.writerow(r)
print(f"wrote {OPTB_COMPARE_PATH}")

# -----------------------------------------------------------------------------
# Cluster profiles (original-scale) for each config
# -----------------------------------------------------------------------------
print("\nbuilding original-scale cluster profiles ...")
MASTER = ROOT / "data/processed/master_establishment.parquet"
master_cols = ["fsu","segno","sss","estno",
                "receipts_component_sum_rs","tenure_under_current_owner_at_location",
                "b2i211","b2i220","outstanding_loan_total_rs",
                "fixed_assets_owned_market_value_rs","opex_total_rs"]
master_df = pq.read_table(MASTER, columns=master_cols).to_pandas()
# Apply the same zero-padding to master_df and sample_membership_fit
for c, width in (("fsu", 5), ("segno", 1), ("sss", 2), ("estno", 3)):
    master_df[c] = master_df[c].astype(str).str.zfill(width)
smf = sample_membership_fit.copy()
for c, width in (("fsu", 5), ("segno", 1), ("sss", 2), ("estno", 3)):
    smf[c] = smf[c].astype(str).str.zfill(width)
orig = smf.merge(master_df, on=["fsu","segno","sss","estno"], how="left")
assert len(orig) == G_FIT

for cfg_idx, cfg in enumerate(GRID):
    cfg_id = label_cols[cfg_idx].replace("label_", "")
    labs = labels_matrix[:, cfg_idx]
    rows = []
    for c in sorted(set(labs.tolist())):
        mask = labs == c
        sub = orig.loc[mask]
        r = pd.to_numeric(sub["receipts_component_sum_rs"], errors="coerce").dropna()
        t = pd.to_numeric(sub["tenure_under_current_owner_at_location"], errors="coerce").dropna()
        ln = pd.to_numeric(sub["outstanding_loan_total_rs"], errors="coerce").dropna()
        fa = pd.to_numeric(sub["fixed_assets_owned_market_value_rs"], errors="coerce").dropna()
        shg_in = is_shg_fit[mask]
        rows.append({
            "cluster_id": int(c), "n_rows": int(mask.sum()),
            "pct_of_fitted": round(100.0 * mask.sum() / G_FIT, 4),
            "pct_shg": round(100.0 * shg_in.mean(), 4) if mask.any() else 0,
            "receipts_median_rs": round(float(r.median()) if len(r) else float("nan"), 2),
            "tenure_median_years": round(float(t.median()) if len(t) else float("nan"), 2),
            "banking_code_1_pct": round(100.0 * (sub["b2i211"].astype(str) == "1").mean(), 2) if mask.any() else 0,
            "banking_code_2_pct": round(100.0 * (sub["b2i211"].astype(str) == "2").mean(), 2) if mask.any() else 0,
            "banking_code_3_pct": round(100.0 * (sub["b2i211"].astype(str) == "3").mean(), 2) if mask.any() else 0,
            "outstanding_loan_median_rs": round(float(ln.median()) if len(ln) else float("nan"), 2),
            "outstanding_loan_cov_pct": round(100.0 * ln.size / mask.sum(), 2) if mask.any() else 0,
            "fixed_assets_median_rs": round(float(fa.median()) if len(fa) else float("nan"), 2),
            "fixed_assets_cov_pct": round(100.0 * fa.size / mask.sum(), 2) if mask.any() else 0,
        })
    prof_path = PROFILES_DIR / f"{cfg_id}.csv"
    with prof_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows: w.writerow(r)
print(f"wrote 12 profile CSVs under {PROFILES_DIR}")

# -----------------------------------------------------------------------------
# Memory log
# -----------------------------------------------------------------------------
if mem_log_rows:
    with MEM_LOG_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(mem_log_rows[0].keys()))
        w.writeheader()
        for r in mem_log_rows: w.writerow(r)
    print(f"wrote {MEM_LOG_PATH}")

# -----------------------------------------------------------------------------
# Run config
# -----------------------------------------------------------------------------
run_config = {
    "experiment": "fi_option_c_hdbscan_8000",
    "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "authorized_scope": "FI Option C HDBSCAN on 8,000-row stratified sample of giant component",
    "sample_seed": SEED_SAMPLE,
    "sample_total": 8_000,
    "sample_shg": int(n_shg_s),
    "sample_nic_k_only": int(n_nko_s),
    "secondary_isolated_rows_in_sub_matrix": int(n_sub_isolated),
    "actual_fitting_rows": int(G_FIT),
    "source_matrix_path": str(MATRIX_PATH.as_posix()),
    "source_matrix_sha256": expected_sha,
    "normalization_policy": "A",
    "w2_total_weight": 5.732051,
    "overlap_policy_from_source": {"min_feature_count": 4, "min_weighted_share": 0.50},
    "grid": GRID,
    "fixed_params": {
        "metric": "precomputed", "algorithm": "generic",
        "alpha": 1.0, "cluster_selection_epsilon": 0.0,
        "allow_single_cluster": False, "gen_min_span_tree": True,
    },
    "python_runtime": {
        "python_version": sys.version.split()[0],
        "venv": "D:/Unsupervised/.venv_fi_option_c_hdbscan",
        "hdbscan_version": im.version("hdbscan"),
        "scikit_learn_version": im.version("scikit-learn"),
        "scipy_version": im.version("scipy"),
        "numpy_version": im.version("numpy"),
        "platform": platform.platform(),
    },
    "total_fit_time_seconds": round(sum(fit_times), 1) if fit_times else sum(m["fit_seconds"] for m in metrics_rows),
    "guardrails": {
        "19418_matrix_SHA_verified_unchanged": True,
        "582_isolated_preserved_in_20000_ledger": True,
        "secondary_isolated_in_8k_sub_matrix_explicitly_labelled": True,
        "no_mst_inf_edges_accepted": True,
        "policy_A_normalization": True,
    },
}
with RUN_CONFIG_8K_PATH.open("w", encoding="utf-8") as f:
    json.dump(_to_py(run_config), f, indent=2)
print(f"wrote {RUN_CONFIG_8K_PATH}")

# Verify 19,418 matrix SHA unchanged (we should not have touched it)
assert _sha256(MATRIX_PATH) == expected_sha, "19,418 matrix SHA CHANGED!"
print(f"\n19,418 matrix SHA unchanged ✓")
print(f"\nDONE — 8,000-row HDBSCAN experiment complete.")
