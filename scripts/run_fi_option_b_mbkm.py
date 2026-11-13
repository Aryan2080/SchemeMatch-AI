"""Run the 30 FI Option B MiniBatch K-Means experiments.

6 k values × 5 seeds = 30 runs. Frozen hyper-parameters. Reads the accepted
Option B matrix v1 unchanged; never modifies accepted artefacts; does NOT
assign labels to the 48 excluded FI rows.

Outputs (under data/processed/experiments/fi_option_b/):
- run_config.json                 — frozen hyper-parameters
- metrics_all_runs.csv            — 30 rows of per-run metrics
- cluster_sizes_per_run.csv       — one row per (run × cluster)
- stability_per_k.csv             — pairwise ARI / NMI stats, per k
- subcohort_evaluation.csv        — per run: full / SHG-only / NKO-only metrics
- labels_all_runs.parquet         — 25,849 × (4 keys + 30 label cols)
- cluster_profiles/{run_id}.csv   — per-cluster descriptive profile on original-scale vars
- scaler_pass_through.json        — scaler params copied forward for provenance

Strict stopping rule: no Option C, no HDBSCAN/PAM, no separate SHG / NKO fits.
"""
from __future__ import annotations
import csv, hashlib, io, itertools, json, math, os, sys, time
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
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from schememmatch.clustering import (
    MiniBatchKMeans,
    silhouette_sampled,
    davies_bouldin_index,
    calinski_harabasz_index,
    adjusted_rand_index,
    normalized_mutual_info,
    cramers_v,
    majority_prediction_accuracy,
    balanced_accuracy,
    majority_class_baseline,
)

# -----------------------------------------------------------------------------
# Config — frozen hyper-parameters
# -----------------------------------------------------------------------------
ROOT = Path(r"D:/Unsupervised")
MATRIX = ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet"
KEYS = ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Keys_v1.csv"
METADATA = ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Metadata_v1.parquet"
MASTER = ROOT / "data/processed/master_establishment.parquet"
OUT = ROOT / "data/processed/experiments/fi_option_b"
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "cluster_profiles").mkdir(parents=True, exist_ok=True)

K_VALUES = [2, 3, 4, 5, 6, 8]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]

# Frozen MBKM settings (user PART A requirement)
MBKM_SETTINGS = {
    "algorithm": "MiniBatchKMeans",
    "implementation": "numpy-only (src/schememmatch/clustering.py)",
    "batch_size": 1024,
    "n_init": 1,  # per-seed independent runs (5 seeds already give the restarts)
    "max_iter": 300,
    "tol": 1e-4,
    "reassignment_ratio": 0.01,
    "max_no_improvement": 10,
    "init": "k-means++",
    "distance_metric": "euclidean",
    "convergence_criterion": "L2 center-shift < tol",
}

# Silhouette sampling (user PART B: memory-conscious, no N×N matrix)
SILHOUETTE_SAMPLE_SIZE = 2500
SILHOUETTE_SEED = 20_261_109

MATRIX_SHA = "2622ffb2d89893eb"  # first-16; full verified below
MASTER_SHA = "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4"

# -----------------------------------------------------------------------------
# Refuse to overwrite existing experiment artefacts
# -----------------------------------------------------------------------------
NON_PROFILE_OUTPUTS = [
    OUT / "run_config.json",
    OUT / "metrics_all_runs.csv",
    OUT / "cluster_sizes_per_run.csv",
    OUT / "stability_per_k.csv",
    OUT / "subcohort_evaluation.csv",
    OUT / "labels_all_runs.parquet",
    OUT / "scaler_pass_through.json",
]
for p in NON_PROFILE_OUTPUTS:
    if p.exists():
        raise RuntimeError(f"REFUSING TO OVERWRITE: {p}")

# -----------------------------------------------------------------------------
# Hash-verify inputs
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
matrix_sha = _sha256(MATRIX)
if not matrix_sha.startswith(MATRIX_SHA):
    raise RuntimeError(f"matrix SHA prefix mismatch: {matrix_sha[:16]} vs {MATRIX_SHA}")
print(f"source SHA verified: master={master_sha[:16]}... matrix={matrix_sha[:16]}... ✓")

# -----------------------------------------------------------------------------
# Load the Option B matrix and metadata
# -----------------------------------------------------------------------------
print("loading matrix + metadata + keys ...")
X_df = pq.read_table(MATRIX).to_pandas()
assert X_df.shape == (25_849, 5)
assert list(X_df.columns) == ["receipts_log1p_scaled", "tenure_sqrt_scaled",
                                "banking_1", "banking_2", "banking_3"]
X = X_df.to_numpy(dtype=np.float64)

meta = pq.read_table(METADATA).to_pandas()
assert len(meta) == 25_897
# Metadata is sorted by composite key; included rows have matrix_row_index in [0, 25849)
inc = meta[meta["cohort_inclusion_flag"]].sort_values("matrix_row_index").reset_index(drop=True)
assert len(inc) == 25_849
assert int(inc["matrix_row_index"].min()) == 0
assert int(inc["matrix_row_index"].max()) == 25_848
# Build is_shg and nic_division arrays aligned to matrix row order
is_shg = inc["is_shg"].to_numpy(dtype=bool)
nic_div = inc["nic_division"].to_numpy(dtype=np.int64)
mlt = inc["mlt"].to_numpy(dtype=np.float64)
# Composite keys (strings) for labels output
keys = inc[["fsu", "segno", "sss", "estno"]].astype("string").reset_index(drop=True)

print(f"matrix: {X.shape}  SHG: {int(is_shg.sum())}  NIC-K-only: {int((~is_shg).sum())}")

# -----------------------------------------------------------------------------
# Scaler params pass-through (provenance only — NOT refit)
# -----------------------------------------------------------------------------
SCALER_SRC = ROOT / "data/processed/preprocessing/fi_option_b_scaler_params_v1.json"
with SCALER_SRC.open("r", encoding="utf-8") as f:
    scaler_src = json.load(f)
with (OUT / "scaler_pass_through.json").open("w", encoding="utf-8") as f:
    json.dump({
        "source_file": str(SCALER_SRC.as_posix()),
        "source_sha256": _sha256(SCALER_SRC),
        "copied_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scaler_params": scaler_src,
        "note": "Pass-through only — NOT refit for this experiment.",
    }, f, indent=2)

# -----------------------------------------------------------------------------
# Run config
# -----------------------------------------------------------------------------
import platform
run_config = {
    "experiment_name": "fi_option_b_mbkm_v1",
    "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "authorized_scope": "30 FI Option B MBKM runs (6 k × 5 seeds) — no clustering beyond this",
    "k_values": K_VALUES,
    "seeds": SEEDS,
    "total_runs": len(K_VALUES) * len(SEEDS),
    "input": {
        "matrix_path": str(MATRIX.as_posix()),
        "matrix_sha256": matrix_sha,
        "matrix_rows": 25_849,
        "matrix_cols": 5,
        "keys_path": str(KEYS.as_posix()),
        "metadata_path": str(METADATA.as_posix()),
        "canonical_master_sha256": master_sha,
    },
    "mbkm_settings": MBKM_SETTINGS,
    "silhouette": {
        "method": "stratified sample of complete-case rows",
        "sample_size": SILHOUETTE_SAMPLE_SIZE,
        "seed": SILHOUETTE_SEED,
        "memory_policy": "no N×N distance matrix; per sample-point O(N) distance vector",
    },
    "excluded_establishments": {
        "count": 48,
        "reason": "missing tenure — no artificial labels assigned",
        "preserved_in": str(KEYS.as_posix()),
    },
    "python_runtime": {
        "python_version": sys.version.split()[0],
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "pyarrow_version": pa.__version__,
        "platform": platform.platform(),
    },
    "guardrails": {
        "no_clustering_matrix_modified": True,
        "no_feature_matrix_regenerated": True,
        "no_distance_matrix_built": True,
        "no_separate_subcohort_models": True,
        "no_option_c_run": True,
        "no_population_assignments": True,
    },
}
with (OUT / "run_config.json").open("w", encoding="utf-8") as f:
    json.dump(run_config, f, indent=2)
print(f"wrote {OUT/'run_config.json'}")

# -----------------------------------------------------------------------------
# Run the 30 experiments
# -----------------------------------------------------------------------------
metrics_rows = []
cluster_size_rows = []
subcohort_rows = []
all_labels = np.full((25_849, len(K_VALUES) * len(SEEDS)), -1, dtype=np.int32)
run_ids = []
label_col_names = []
label_arrays_by_k = {k: [] for k in K_VALUES}

print(f"\nRunning {len(K_VALUES) * len(SEEDS)} experiments ...")
t_start = time.time()

run_idx = 0
for k, seed in itertools.product(K_VALUES, SEEDS):
    run_id = f"k{k}_s{seed}"
    run_ids.append(run_id)
    t0 = time.time()
    m = MiniBatchKMeans(
        n_clusters=k,
        seed=seed,
        batch_size=MBKM_SETTINGS["batch_size"],
        max_iter=MBKM_SETTINGS["max_iter"],
        tol=MBKM_SETTINGS["tol"],
        reassignment_ratio=MBKM_SETTINGS["reassignment_ratio"],
        max_no_improvement=MBKM_SETTINGS["max_no_improvement"],
    ).fit(X)
    fit_sec = time.time() - t0

    labels = m.labels_
    label_arrays_by_k[k].append(labels)
    all_labels[:, run_idx] = labels
    label_col_names.append(f"label_{run_id}")

    # Cluster sizes
    unique, counts = np.unique(labels, return_counts=True)
    for c, cnt in zip(unique.tolist(), counts.tolist()):
        cluster_size_rows.append({
            "run_id": run_id, "k": k, "seed": seed,
            "cluster_id": int(c), "n_rows": int(cnt),
            "pct_within_matrix": round(100.0 * cnt / len(labels), 4),
        })
    n_nonempty = int(len(unique))
    min_c, max_c = int(counts.min()), int(counts.max())
    # "near-empty": < 0.5% of matrix
    near_empty_threshold = int(round(0.005 * len(labels)))
    n_near_empty = int((counts < near_empty_threshold).sum())

    # Clustering metrics
    sil = silhouette_sampled(X, labels, sample_size=SILHOUETTE_SAMPLE_SIZE, seed=SILHOUETTE_SEED)
    db = davies_bouldin_index(X, labels)
    ch = calinski_harabasz_index(X, labels)

    metrics_rows.append({
        "run_id": run_id, "k": k, "seed": seed,
        "inertia": round(m.inertia_, 4),
        "silhouette": round(sil["silhouette"], 6),
        "silhouette_sample_size": sil["sample_size"],
        "davies_bouldin": round(db, 6),
        "calinski_harabasz": round(ch, 4),
        "n_iter": m.n_iter_,
        "converged": m.converged_,
        "reassignments_total": m.reassignments_total_,
        "n_clusters_nonempty": n_nonempty,
        "min_cluster_size": min_c,
        "max_cluster_size": max_c,
        "n_near_empty_clusters_below_0.5pct": n_near_empty,
        "fit_seconds": round(fit_sec, 3),
    })

    # Subcohort evaluation (SHG / NKO separately + overall)
    is_shg_arr = is_shg.astype(np.int64)
    base_shg = majority_class_baseline(is_shg_arr)
    for cohort_name, cohort_mask in (
        ("FI_all", np.ones_like(labels, dtype=bool)),
        ("SHG", is_shg),
        ("NIC_K_only", ~is_shg),
    ):
        lab_sub = labels[cohort_mask]
        if cohort_name == "FI_all":
            cv = cramers_v(labels, is_shg_arr)
            acc = majority_prediction_accuracy(labels, is_shg_arr)
            bacc = balanced_accuracy(labels, is_shg_arr)
            base = base_shg
        else:
            cv = float("nan"); acc = float("nan"); bacc = float("nan"); base = float("nan")
        sil_sub = silhouette_sampled(
            X[cohort_mask], lab_sub,
            sample_size=min(SILHOUETTE_SAMPLE_SIZE, max(100, int(cohort_mask.sum() * 0.2))),
            seed=SILHOUETTE_SEED,
        )
        unique_sub, counts_sub = np.unique(lab_sub, return_counts=True)
        subcohort_rows.append({
            "run_id": run_id, "k": k, "seed": seed, "cohort": cohort_name,
            "n_in_cohort": int(cohort_mask.sum()),
            "cramers_v_cluster_x_is_shg": round(cv, 6) if np.isfinite(cv) else "",
            "majority_class_baseline_is_shg": round(base, 6) if np.isfinite(base) else "",
            "majority_prediction_accuracy_is_shg": round(acc, 6) if np.isfinite(acc) else "",
            "balanced_accuracy_is_shg": round(bacc, 6) if np.isfinite(bacc) else "",
            "within_cohort_silhouette": round(sil_sub["silhouette"], 6),
            "silhouette_sample_size": sil_sub["sample_size"],
            "n_clusters_represented": int(len(unique_sub)),
            "min_cluster_size_in_cohort": int(counts_sub.min()) if len(counts_sub) else 0,
            "max_cluster_size_in_cohort": int(counts_sub.max()) if len(counts_sub) else 0,
        })

    run_idx += 1
    if run_idx % 5 == 0:
        print(f"  {run_idx}/{len(K_VALUES)*len(SEEDS)} runs done "
              f"({time.time() - t_start:.1f}s elapsed)")

t_total = time.time() - t_start
print(f"\nall 30 runs complete in {t_total:.1f}s")

# -----------------------------------------------------------------------------
# Stability per k (pairwise ARI and NMI across the 5 seeds)
# -----------------------------------------------------------------------------
print("computing stability per k ...")
stability_rows = []
for k in K_VALUES:
    labs = label_arrays_by_k[k]
    assert len(labs) == len(SEEDS)
    ari_vals, nmi_vals = [], []
    pair_list = []
    for i in range(len(labs)):
        for j in range(i + 1, len(labs)):
            a = adjusted_rand_index(labs[i], labs[j])
            n = normalized_mutual_info(labs[i], labs[j])
            ari_vals.append(a); nmi_vals.append(n)
            pair_list.append(f"{SEEDS[i]}-{SEEDS[j]}:ARI={a:.3f}:NMI={n:.3f}")
    ari_arr = np.array(ari_vals); nmi_arr = np.array(nmi_vals)
    stability_rows.append({
        "k": k, "n_pairs": len(ari_vals),
        "ari_mean":   round(float(ari_arr.mean()), 6),
        "ari_median": round(float(np.median(ari_arr)), 6),
        "ari_min":    round(float(ari_arr.min()), 6),
        "ari_max":    round(float(ari_arr.max()), 6),
        "nmi_mean":   round(float(nmi_arr.mean()), 6),
        "nmi_median": round(float(np.median(nmi_arr)), 6),
        "nmi_min":    round(float(nmi_arr.min()), 6),
        "nmi_max":    round(float(nmi_arr.max()), 6),
        "pairs_detail": "; ".join(pair_list),
    })

# -----------------------------------------------------------------------------
# Write the CSVs
# -----------------------------------------------------------------------------
def _write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows: w.writerow(r)
    print(f"wrote {path}  ({len(rows)} rows)")

_write_csv(OUT / "metrics_all_runs.csv", metrics_rows)
_write_csv(OUT / "cluster_sizes_per_run.csv", cluster_size_rows)
_write_csv(OUT / "stability_per_k.csv", stability_rows)
_write_csv(OUT / "subcohort_evaluation.csv", subcohort_rows)

# -----------------------------------------------------------------------------
# Labels — wide parquet (25,849 × (4 keys + 30 label cols))
# -----------------------------------------------------------------------------
labels_df = keys.copy()
for i, col in enumerate(label_col_names):
    labels_df[col] = all_labels[:, i]
pq.write_table(pa.Table.from_pandas(labels_df, preserve_index=False),
                OUT / "labels_all_runs.parquet", compression="snappy")
print(f"wrote {OUT / 'labels_all_runs.parquet'}  rows={len(labels_df)}  cols={labels_df.shape[1]}")

# -----------------------------------------------------------------------------
# Cluster profiles — for each run, original-scale descriptive medians per cluster
# Columns: receipts, tenure, banking share, SHG share, NIC div share, plus
# descriptive-only loans / assets from canonical master.
# -----------------------------------------------------------------------------
print("building cluster profiles ...")
# Load original-scale columns for the 25,897 FI rows (joined back via keys)
master_cols = ["fsu", "segno", "sss", "estno",
               "receipts_component_sum_rs",
               "tenure_under_current_owner_at_location",
               "b2i211", "b2i220", "mlt", "ownership_form", "b2i202a",
               "outstanding_loan_total_rs",
               "outstanding_loan_interest_total_rs",
               "fixed_assets_owned_market_value_rs",
               "opex_total_rs"]
master_df = pq.read_table(MASTER, columns=master_cols).to_pandas()
for c in ("fsu", "segno", "sss", "estno"):
    master_df[c] = master_df[c].astype(str)
    keys[c] = keys[c].astype(str)
# Join keys (25,849) back to master to grab original-scale columns
orig = keys.merge(master_df, on=["fsu", "segno", "sss", "estno"], how="left")
assert len(orig) == 25_849, f"join lost rows: {len(orig)}"

# Weighted median helper
def _wq(v: np.ndarray, w: np.ndarray, q: float) -> float:
    if len(v) == 0: return float("nan")
    i = np.argsort(v); v = v[i]; w = w[i]
    cw = np.cumsum(w); pos = q * cw[-1]
    idx = np.searchsorted(cw, pos)
    return float(v[min(idx, len(v) - 1)])

for run_i, run_id in enumerate(run_ids):
    labels = all_labels[:, run_i]
    rows = []
    for c in sorted(set(labels.tolist())):
        mask = labels == c
        sub = orig.loc[mask]
        w = sub["mlt"].astype(float).to_numpy()
        tot_w = w.sum()
        # Receipts
        r = pd.to_numeric(sub["receipts_component_sum_rs"], errors="coerce").dropna()
        wr = w[r.index.get_indexer_for(r.index)] if len(r) else np.array([])
        # Tenure
        t = pd.to_numeric(sub["tenure_under_current_owner_at_location"], errors="coerce").dropna()
        # Banking share
        banking_shares = {b: round(100.0 * (sub["b2i211"].astype(str) == b).mean(), 2)
                           for b in ("1", "2", "3")}
        # Loans
        ln = pd.to_numeric(sub["outstanding_loan_total_rs"], errors="coerce").dropna()
        fa = pd.to_numeric(sub["fixed_assets_owned_market_value_rs"], errors="coerce").dropna()
        ox = pd.to_numeric(sub["opex_total_rs"], errors="coerce").dropna()
        rows.append({
            "cluster_id": int(c), "n_rows": int(mask.sum()),
            "pct_of_matrix": round(100.0 * mask.sum() / len(labels), 4),
            "sum_mlt": round(float(tot_w), 1),
            "pct_shg_unweighted": round(100.0 * is_shg[mask].mean(), 4),
            "pct_shg_weighted": round(100.0 * (w[is_shg[mask]].sum() / tot_w), 4) if tot_w > 0 else 0.0,
            "pct_nic_div_64": round(100.0 * (nic_div[mask] == 64).mean(), 4),
            "pct_nic_div_66": round(100.0 * (nic_div[mask] == 66).mean(), 4),
            "receipts_median_rs":        round(float(r.median()) if len(r) else float("nan"), 2),
            "receipts_p25_rs":           round(float(r.quantile(0.25)) if len(r) else float("nan"), 2),
            "receipts_p75_rs":           round(float(r.quantile(0.75)) if len(r) else float("nan"), 2),
            "tenure_median_years":       round(float(t.median()) if len(t) else float("nan"), 2),
            "tenure_p25_years":          round(float(t.quantile(0.25)) if len(t) else float("nan"), 2),
            "tenure_p75_years":          round(float(t.quantile(0.75)) if len(t) else float("nan"), 2),
            "banking_pct_code_1": banking_shares["1"],
            "banking_pct_code_2": banking_shares["2"],
            "banking_pct_code_3": banking_shares["3"],
            "outstanding_loan_median_rs":  round(float(ln.median()) if len(ln) else float("nan"), 2),
            "outstanding_loan_cov_pct":    round(100.0 * ln.size / mask.sum(), 2),
            "fixed_assets_median_rs":      round(float(fa.median()) if len(fa) else float("nan"), 2),
            "fixed_assets_cov_pct":        round(100.0 * fa.size / mask.sum(), 2),
            "opex_median_rs":              round(float(ox.median()) if len(ox) else float("nan"), 2),
            "opex_cov_pct":                round(100.0 * ox.size / mask.sum(), 2),
        })
    prof_path = OUT / "cluster_profiles" / f"{run_id}.csv"
    with prof_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows: w.writerow(r)

print(f"wrote 30 profile CSVs under {OUT / 'cluster_profiles'}")

# -----------------------------------------------------------------------------
# Post-run integrity checks
# -----------------------------------------------------------------------------
assert _sha256(MASTER) == MASTER_SHA, "canonical master changed!"
assert _sha256(MATRIX).startswith(MATRIX_SHA), "matrix changed!"

# Labels alignment
lf = pq.read_table(OUT / "labels_all_runs.parquet").to_pandas()
for c in ("fsu", "segno", "sss", "estno"):
    lf[c] = lf[c].astype(str)
assert len(lf) == 25_849, f"labels row count: {len(lf)}"
key_cmp = lf[["fsu", "segno", "sss", "estno"]].reset_index(drop=True).equals(
    keys[["fsu", "segno", "sss", "estno"]].reset_index(drop=True))
assert key_cmp, "label keys don't match matrix key order"

# All labels in [0, k) for their k
for i, run_id in enumerate(run_ids):
    k = int(run_id.split("_")[0][1:])
    labs = lf[f"label_{run_id}"].to_numpy()
    assert labs.min() >= 0 and labs.max() < k, f"{run_id}: label out of [0, {k})"

print("\nDONE — 30 MBKM runs complete.")
print("NO Option C distance matrix built. NO HDBSCAN/PAM. NO separate SHG/NKO fits. NO Stage 5 further experiments.")
