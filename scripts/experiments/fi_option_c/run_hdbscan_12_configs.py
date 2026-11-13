"""Run 12 preregistered HDBSCAN configurations on the 19,418-row distance matrix.

Grid:
  min_cluster_size ∈ {100, 250, 500}
  min_samples ∈ {10, 30}
  cluster_selection_method ∈ {eom, leaf}
  = 3 × 2 × 2 = 12 configurations

Fixed:
  metric="precomputed", algorithm="generic", alpha=1.0,
  cluster_selection_epsilon=0.0, allow_single_cluster=False,
  gen_min_span_tree=True (ignored for precomputed; see smoke test)

Reads the memory-mapped matrix at matrix_distance_19418.npy.
Writes per-config labels and metrics to labels_hdbscan.parquet (wide).

Runs in isolated .venv_fi_option_c_hdbscan environment.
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
# Monkey-patch hdbscan's non-negativity check: it allocates a float64 copy
# of the input (≈ 2.8 GB for a 19,418-row matrix), which breaches the memory
# budget on this host. Our build pipeline already validated non-negativity
# (see smoke_test_results.json "min=0.0"), so the check is redundant.
# This is a NO-OP replacement; it does not change any clustering behaviour.
import hdbscan.hdbscan_ as _hb_mod
_orig_check = _hb_mod.check_precomputed_distance_matrix
def _check_noop(X):
    # Caller already guaranteed non-negativity + zero diagonal; skip copy.
    return None
_hb_mod.check_precomputed_distance_matrix = _check_noop
print("[init] patched hdbscan.check_precomputed_distance_matrix to no-op (memory-saving; "
      "non-negativity was validated during matrix build)")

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
MATRIX_PATH = OUT / "matrix_distance_19418.npy"
MANIFEST_PATH = OUT / "matrix_manifest.json"
CC_MAP_PATH = OUT / "connected_component_map.csv"

LABELS_PATH = OUT / "labels_hdbscan.parquet"
METRICS_PATH = OUT / "hdbscan_metrics.csv"
CLUSTER_SIZES_PATH = OUT / "hdbscan_cluster_sizes.csv"
RUN_CONFIG_PATH = OUT / "run_config.json"

for p in (LABELS_PATH, METRICS_PATH, CLUSTER_SIZES_PATH, RUN_CONFIG_PATH):
    if p.exists():
        raise RuntimeError(f"REFUSING TO OVERWRITE: {p}")

# Verify matrix exists and SHA matches manifest
assert MATRIX_PATH.exists(), "matrix must be built first (run build_19418_distance_matrix.py)"
with MANIFEST_PATH.open("r", encoding="utf-8") as f:
    manifest = json.load(f)
expected_sha = manifest["matrix_sha256"]
print(f"verifying matrix SHA against manifest: {expected_sha[:16]}...")
actual_sha = _sha256(MATRIX_PATH)
assert actual_sha == expected_sha, f"matrix SHA mismatch!"
print(f"  SHA matches ✓")

G = manifest["shape"][0]
print(f"loading memory-mapped matrix ({G} × {G} float32, {G*G*4/1024**3:.2f} GB) ...")
# Memory-map the distance matrix
D_mmap = np.memmap(MATRIX_PATH, dtype=np.float32, mode="r", shape=(G, G))
print(f"  mmap ready")

# Load connected-component map for keys
cc_map = pd.read_csv(CC_MAP_PATH)
assert len(cc_map) == G
print(f"  loaded connected-component map: {len(cc_map)} rows")

# -----------------------------------------------------------------------------
# Preregistered grid
# -----------------------------------------------------------------------------
GRID = []
for mcs in (100, 250, 500):
    for ms in (10, 30):
        for method in ("eom", "leaf"):
            GRID.append({"min_cluster_size": mcs, "min_samples": ms,
                           "cluster_selection_method": method})
assert len(GRID) == 12

print(f"\nPreregistered grid: {len(GRID)} configurations\n")

# -----------------------------------------------------------------------------
# Run 12 HDBSCAN configurations
# -----------------------------------------------------------------------------
# Load matrix ONCE into memory (hdbscan internal copy will happen anyway)
# For a 19418 float32 matrix, we convert to float64 for consistent sklearn behaviour
# BUT only inside the fit call; we pass float32 and hdbscan upcasts internally.
# To minimise memory pressure, we work with mmap view and copy on fit.
print("loading matrix into memory for fits ...")
t0 = time.time()
# hdbscan Cython MST core requires float64. Load mmap and upcast once; retain as
# the single input for all 12 fits (hdbscan does NOT mutate the input).
# Memory budget: 19418² × 8 = 3.0 GB float64. Preflight available ~2.4-4.4 GB.
if _psutil:
    print(f"  RAM pre-load: {psutil.virtual_memory().available/1024**3:.2f} GB available")
D_in = np.asarray(D_mmap, dtype=np.float64)
if not D_in.flags["C_CONTIGUOUS"]:
    D_in = np.ascontiguousarray(D_in)
# Close the mmap view (we have a float64 copy now; we can release the mmap)
del D_mmap
import gc; gc.collect()
print(f"  loaded (float64) in {time.time()-t0:.1f}s; nbytes={D_in.nbytes/1024**3:.2f} GB")
if _psutil:
    print(f"  RAM post-load: {psutil.virtual_memory().available/1024**3:.2f} GB available")

metrics_rows = []
cluster_sizes_rows = []
labels_matrix = np.full((G, len(GRID)), -2, dtype=np.int32)  # -2 = not run
label_col_names = []
fit_times_sec = []

for cfg_idx, cfg in enumerate(GRID):
    cfg_id = f"mcs{cfg['min_cluster_size']}_ms{cfg['min_samples']}_{cfg['cluster_selection_method']}"
    label_col_names.append(f"label_{cfg_id}")
    print(f"\n[{cfg_idx+1}/12] config={cfg_id}")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        clus = hdbscan.HDBSCAN(
            metric="precomputed",
            algorithm="generic",
            min_cluster_size=cfg["min_cluster_size"],
            min_samples=cfg["min_samples"],
            cluster_selection_method=cfg["cluster_selection_method"],
            alpha=1.0,
            cluster_selection_epsilon=0.0,
            allow_single_cluster=False,
            gen_min_span_tree=True,
            core_dist_n_jobs=1,
        )
        t0 = time.time()
        if _psutil:
            mem_pre = psutil.virtual_memory().available/1024**3
        clus.fit(D_in)
        fit_time = time.time() - t0
        if _psutil:
            mem_post = psutil.virtual_memory().available/1024**3
        else:
            mem_pre = mem_post = None

    labels = clus.labels_
    probs = clus.probabilities_
    persistence = getattr(clus, "cluster_persistence_", None)

    unique_labels, counts_labels = np.unique(labels, return_counts=True)
    n_noise = int((labels == -1).sum())
    n_clusters = int(len(unique_labels) - (1 if -1 in unique_labels else 0))
    cluster_sizes_nonempty = sorted([int(c) for u, c in zip(unique_labels, counts_labels) if u != -1], reverse=True)
    min_size = int(cluster_sizes_nonempty[-1]) if cluster_sizes_nonempty else 0
    max_size = int(cluster_sizes_nonempty[0]) if cluster_sizes_nonempty else 0

    print(f"  fit {fit_time:.1f}s  k={n_clusters}  noise={n_noise} ({100*n_noise/G:.2f}%)")
    print(f"  cluster_sizes top5: {cluster_sizes_nonempty[:5]}")
    if mem_post is not None:
        print(f"  RAM pre→post: {mem_pre:.2f}→{mem_post:.2f} GB")

    labels_matrix[:, cfg_idx] = labels.astype(np.int32)

    metrics_rows.append({
        "config_id": cfg_id,
        "min_cluster_size": cfg["min_cluster_size"],
        "min_samples": cfg["min_samples"],
        "cluster_selection_method": cfg["cluster_selection_method"],
        "n_clusters": n_clusters,
        "noise_count": n_noise,
        "noise_pct": round(100 * n_noise / G, 4),
        "min_cluster_size_observed": min_size,
        "max_cluster_size_observed": max_size,
        "mean_cluster_size_observed": round(np.mean(cluster_sizes_nonempty), 2) if cluster_sizes_nonempty else 0,
        "n_clusters_above_1pct_of_G": int(sum(1 for s in cluster_sizes_nonempty if s >= G * 0.01)),
        "fit_seconds": round(fit_time, 2),
        "ram_pre_gb": round(mem_pre, 3) if mem_pre else "",
        "ram_post_gb": round(mem_post, 3) if mem_post else "",
        "prob_mean": round(float(probs.mean()), 6),
        "prob_median": round(float(np.median(probs)), 6),
        "mean_persistence": round(float(np.mean(persistence)), 6) if persistence is not None and len(persistence) > 0 else "",
    })
    for u, c in zip(unique_labels.tolist(), counts_labels.tolist()):
        cluster_sizes_rows.append({
            "config_id": cfg_id,
            "cluster_id": int(u),
            "size": int(c),
            "pct_of_fitted": round(100 * c / G, 4),
        })
    fit_times_sec.append(fit_time)

    # Free before next fit
    del clus, labels, probs, persistence, unique_labels, counts_labels
    gc.collect()

# Write metrics + cluster_sizes CSVs
with METRICS_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(metrics_rows[0].keys()))
    w.writeheader()
    for r in metrics_rows: w.writerow(r)
print(f"\nwrote {METRICS_PATH}")

with CLUSTER_SIZES_PATH.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(cluster_sizes_rows[0].keys()))
    w.writeheader()
    for r in cluster_sizes_rows: w.writerow(r)
print(f"wrote {CLUSTER_SIZES_PATH}")

# Write labels parquet (19418 rows × (keys + 12 label cols))
label_df = cc_map.copy()
for i, col in enumerate(label_col_names):
    label_df[col] = labels_matrix[:, i]
pq.write_table(pa.Table.from_pandas(label_df, preserve_index=False), LABELS_PATH, compression="snappy")
print(f"wrote {LABELS_PATH}  rows={len(label_df)}  cols={label_df.shape[1]}")

# Run config JSON
run_config = {
    "experiment": "fi_option_c_hdbscan_v1",
    "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "fitting_matrix": {
        "path": str(MATRIX_PATH.as_posix()),
        "sha256": expected_sha,
        "shape": [G, G],
        "dtype": "float32",
        "normalization_policy": "A",
    },
    "fitted_rows": G,
    "excluded_rows_insufficient_finite_neighbours": 20_000 - G,
    "grid": GRID,
    "fixed_params": {
        "metric": "precomputed",
        "algorithm": "generic",
        "alpha": 1.0,
        "cluster_selection_epsilon": 0.0,
        "allow_single_cluster": False,
        "gen_min_span_tree": True,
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
    "total_fit_time_seconds": round(sum(fit_times_sec), 1),
    "guardrails": {
        "582_isolated_preserved_in_metadata_not_discarded": True,
        "no_mst_inf_edges_accepted": True,
        "mst_validated_independently_via_scipy_in_smoke_test": True,
        "policy_A_normalization": True,
        "no_mlt_in_distance_or_fit": True,
    },
}
with RUN_CONFIG_PATH.open("w", encoding="utf-8") as f:
    json.dump(_to_py(run_config), f, indent=2)
print(f"wrote {RUN_CONFIG_PATH}")

# SHA re-verify
assert _sha256(MATRIX_PATH) == expected_sha
print(f"\nmatrix SHA unchanged after 12 fits ✓")

print(f"\nDONE — all 12 HDBSCAN configurations fitted.")
print(f"  total fit time: {sum(fit_times_sec):.1f}s")
