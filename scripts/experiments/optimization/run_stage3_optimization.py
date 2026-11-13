"""Stage 3 — PSO / GA centroid optimisation driver.

Scope: 2 algorithms × 2 representations × 5 seeds = 20 replications.
For each (algorithm, track, seed):
  1. Build a deterministic 15,000-row Discovery sub-sample (same keys for
     PSO and GA sharing the same track+seed).
  2. Run the search algorithm against the chunked SSE objective.
  3. Save the raw search centroids.
  4. Refine on FULL Discovery via MiniBatch K-Means with supplied-centroid init.
  5. Apply refined centroids to Validation via frozen nearest-centroid.
  6. Compute metrics on Discovery (full) and Validation; record provenance.

Nothing in this script touches Holdout feature data; Holdout keys are not loaded.
Baseline Stage 2 models are not modified.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from optimization.objective import (  # noqa: E402
    assign_labels,
    assignment_distances,
    compute_sse,
)
from optimization.pso import PSOConfig, run_pso  # noqa: E402
from optimization.ga import GAConfig, run_ga  # noqa: E402
from optimization.refinement import RefinementConfig, refine_from_centroids  # noqa: E402
from schememmatch.clustering import (  # noqa: E402
    adjusted_rand_index,
    calinski_harabasz_index,
    davies_bouldin_index,
    silhouette_sampled,
)

CONFIG = json.loads((ROOT / "configs/optimization/stage3_config_v1.json").read_text())
KEY_COLS = ["fsu", "segno", "sss", "estno"]
TRACKS = {
    "core3": {
        "k": 5,
        "d": 3,
        "features": [
            "receipts_component_sum_rs__scaled",
            "employment_total_headcount__scaled",
            "tenure_under_current_owner_at_location__scaled",
        ],
        "discovery": ROOT / "data/processed/general_clustering/matrices/core3_discovery.parquet",
        "validation": ROOT / "data/processed/general_clustering/matrices/core3_validation.parquet",
        "scaler": ROOT / "data/processed/general_clustering/scalers/core3_scaler_params.json",
    },
    "core6": {
        "k": 4,
        "d": 6,
        "features": [
            "receipts_component_sum_rs__scaled",
            "employment_total_headcount__scaled",
            "tenure_under_current_owner_at_location__scaled",
            "opex_total_rs__scaled",
            "gross_value_added_market_rs__scaled",
            "fixed_assets_owned_market_value_rs__scaled",
        ],
        "discovery": ROOT / "data/processed/general_clustering/matrices/core6_discovery.parquet",
        "validation": ROOT / "data/processed/general_clustering/matrices/core6_validation.parquet",
        "scaler": ROOT / "data/processed/general_clustering/scalers/core6_scaler_params.json",
    },
}
MODELS_OUT = ROOT / "models" / "optimized"
LABELS_OUT = ROOT / "data" / "processed" / "general_clustering" / "optimized"
REPORTS_OUT = ROOT / "reports" / "optimization"
LABELS_OUT.mkdir(parents=True, exist_ok=True)
MODELS_OUT.mkdir(parents=True, exist_ok=True)
REPORTS_OUT.mkdir(parents=True, exist_ok=True)


def _sha16(path: Path) -> str:
    with open(path, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()[:16]


def _load_matrix(path: Path, features: list[str]) -> tuple[pd.DataFrame, np.ndarray]:
    df = pd.read_parquet(path)
    for kc in KEY_COLS:
        df[kc] = df[kc].astype(str)
    X = df[features].to_numpy(dtype=np.float64)
    return df[KEY_COLS].copy(), X


def _stratified_sample_indices(
    X: np.ndarray, size: int, seed: int, n_strata: int = 10
) -> np.ndarray:
    """Deterministic, size-exact stratified sample by binning the row-wise L2 norm."""
    rng = np.random.default_rng(seed)
    if len(X) <= size:
        return np.arange(len(X))
    norms = np.linalg.norm(X, axis=1)
    # Rank-based strata so quantile boundaries are exact
    order = np.argsort(norms, kind="stable")
    stratum_size_ideal = len(X) / n_strata
    sampled = []
    remaining = size
    for i in range(n_strata):
        start = int(round(i * stratum_size_ideal))
        end = int(round((i + 1) * stratum_size_ideal))
        stratum = order[start:end]
        target = int(round(size * len(stratum) / len(X)))
        target = max(1, min(target, len(stratum), remaining))
        if i == n_strata - 1:
            target = min(remaining, len(stratum))
        chosen = rng.choice(stratum, size=target, replace=False)
        sampled.append(chosen)
        remaining -= target
    sel = np.sort(np.concatenate(sampled))
    # In case of rounding, pad/trim to exact size
    if len(sel) < size:
        extra = rng.choice(np.setdiff1d(np.arange(len(X)), sel, assume_unique=True),
                           size=size - len(sel), replace=False)
        sel = np.sort(np.concatenate([sel, extra]))
    elif len(sel) > size:
        keep = rng.choice(len(sel), size=size, replace=False)
        sel = np.sort(sel[keep])
    return sel


def _validation_metrics(
    X_val: np.ndarray, centroids: np.ndarray, seed: int,
) -> dict:
    cfg = CONFIG["validation_eval"]
    nearest, second, labels = assignment_distances(X_val, centroids)
    margin = second - nearest
    inertia = float((nearest * nearest).sum())
    n = len(X_val)
    rng = np.random.default_rng(cfg["silhouette_seed"])
    sub_size = min(int(cfg["silhouette_subsample"]), n)
    sub_idx = np.sort(rng.choice(n, size=sub_size, replace=False))
    X_sub = X_val[sub_idx]
    lab_sub = labels[sub_idx]
    try:
        sil = silhouette_sampled(X_sub, lab_sub, sample_size=int(cfg["silhouette_sample_size"]),
                                 seed=cfg["silhouette_seed"] + seed)["silhouette"]
    except Exception:
        sil = float("nan")
    db = davies_bouldin_index(X_sub, lab_sub)
    ch = calinski_harabasz_index(X_val, labels)
    uniq, cnt = np.unique(labels, return_counts=True)
    return {
        "val_n": int(n),
        "val_inertia": inertia,
        "val_mean_sse_per_obs": inertia / n,
        "val_mean_centroid_distance": float(nearest.mean()),
        "val_median_centroid_distance": float(np.median(nearest)),
        "val_mean_assignment_margin": float(margin.mean()),
        "val_frac_margin_below_0p1": float((margin < 0.1).mean()),
        "val_silhouette_sub15k_n1500": float(sil),
        "val_davies_bouldin_sub15k": float(db),
        "val_calinski_harabasz_full": float(ch),
        "val_min_cluster_size": int(cnt.min()),
        "val_max_cluster_size": int(cnt.max()),
        "val_n_nonempty_clusters": int((cnt > 0).sum()),
        "val_cluster_sizes": {int(l): int(c) for l, c in zip(uniq.tolist(), cnt.tolist())},
    }


def run_one(algo: str, track: str, seed: int, matrix_shas: dict) -> dict:
    tr_cfg = TRACKS[track]
    print(f"[run] algo={algo} track={track} seed={seed}", flush=True)
    keys_disc, X_disc = _load_matrix(tr_cfg["discovery"], tr_cfg["features"])
    keys_val, X_val = _load_matrix(tr_cfg["validation"], tr_cfg["features"])
    sample_size = int(CONFIG["tracks"][track]["sample_size_discovery_search"])
    sample_seed = int(CONFIG["tracks"][track]["sample_seed"])
    sub_idx = _stratified_sample_indices(X_disc, size=sample_size, seed=sample_seed + seed)
    X_search = X_disc[sub_idx]
    sample_keys = keys_disc.iloc[sub_idx].reset_index(drop=True)
    sample_keys_sha = hashlib.sha256(
        pd.util.hash_pandas_object(sample_keys, index=False).values.tobytes()
    ).hexdigest()[:16]

    t_search = time.perf_counter()
    if algo == "PSO":
        pso_cfg = PSOConfig(k=tr_cfg["k"], d=tr_cfg["d"], **{k: v for k, v in CONFIG["pso"].items()})
        search = run_pso(X_search, pso_cfg, seed=seed)
    elif algo == "GA":
        ga_cfg = GAConfig(k=tr_cfg["k"], d=tr_cfg["d"], **{k: v for k, v in CONFIG["ga"].items()})
        search = run_ga(X_search, ga_cfg, seed=seed)
    else:
        raise ValueError(algo)
    search_seconds = time.perf_counter() - t_search

    # Refinement on FULL Discovery
    t_refine = time.perf_counter()
    refine_cfg = RefinementConfig(**CONFIG["refinement"])
    refined = refine_from_centroids(X_disc, search.best_centroids, seed=seed + 1_000, cfg=refine_cfg)
    refine_seconds = time.perf_counter() - t_refine

    # Full-Discovery metrics
    uniq_d, cnt_d = np.unique(refined.labels, return_counts=True)
    disc_cluster_sizes = {int(l): int(c) for l, c in zip(uniq_d.tolist(), cnt_d.tolist())}

    val_metrics = _validation_metrics(X_val, refined.centroids, seed=seed)
    val_labels = assign_labels(X_val, refined.centroids)

    # Persist artefacts
    run_id = f"{algo.lower()}_{track}_seed{seed}"
    rundir = MODELS_OUT / run_id
    rundir.mkdir(parents=True, exist_ok=True)
    np.save(rundir / "search_centroids.npy", search.best_centroids)
    np.save(rundir / "refined_centroids.npy", refined.centroids)
    np.save(rundir / "refined_counts.npy", refined.counts)
    np.save(rundir / "sample_indices.npy", sub_idx)
    pd.DataFrame({
        "iteration": list(range(len(search.history))),
        "best_so_far_sse": search.history,
    }).to_csv(rundir / "search_history.csv", index=False)

    config_record = {
        "run_id": run_id,
        "algorithm": algo,
        "track": track,
        "seed": seed,
        "search_sample_size": int(sample_size),
        "search_sample_seed_offset": int(sample_seed),
        "sample_keys_sha": sample_keys_sha,
        "matrix_sha_discovery": matrix_shas[track]["discovery"],
        "matrix_sha_validation": matrix_shas[track]["validation"],
        "scaler_sha": matrix_shas[track]["scaler"],
        "features": tr_cfg["features"],
        "k": tr_cfg["k"],
        "d": tr_cfg["d"],
        "search_config": search.config.as_dict(),
        "refinement_config": refine_cfg.__dict__,
        "search_termination_reason": search.termination_reason,
        "search_n_evaluations": int(search.n_evaluations),
        "search_final_iteration": int(getattr(search, "final_iteration", getattr(search, "final_generation", 0))),
        "search_initial_sse": float(search.initial_sse),
        "search_best_sse": float(search.best_sse),
        "search_seconds": float(search_seconds),
        "refine_termination_reason": refined.termination_reason,
        "refine_n_iter": int(refined.n_iter),
        "refine_initial_sse_full_disc": float(refined.initial_sse),
        "refine_final_sse_full_disc": float(refined.final_sse),
        "refine_reassignments_total": int(refined.reassignments_total),
        "refine_seconds": float(refine_seconds),
        "disc_cluster_sizes": disc_cluster_sizes,
        "disc_min_cluster_size": int(cnt_d.min()),
        "disc_max_cluster_size": int(cnt_d.max()),
        "disc_n_nonempty_clusters": int((cnt_d > 0).sum()),
        **val_metrics,
    }
    (rundir / "config.json").write_text(json.dumps(config_record, indent=2, default=int))

    # Persist labels per run (will be concatenated later)
    pd.DataFrame({
        **{k: keys_disc[k].values for k in KEY_COLS},
        "label": refined.labels,
    }).to_parquet(rundir / "disc_labels.parquet", index=False)
    pd.DataFrame({
        **{k: keys_val[k].values for k in KEY_COLS},
        "label": val_labels,
    }).to_parquet(rundir / "val_labels.parquet", index=False)

    del X_disc, X_val, keys_disc, keys_val, X_search
    gc.collect()

    return config_record


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--resume", action="store_true")
    p.add_argument("--algorithms", nargs="+", default=["PSO", "GA"])
    p.add_argument("--tracks", nargs="+", default=["core3", "core6"])
    p.add_argument("--seeds", nargs="+", type=int, default=CONFIG["seeds"])
    args = p.parse_args(argv)

    matrix_shas = {
        tr: {
            "discovery": _sha16(TRACKS[tr]["discovery"]),
            "validation": _sha16(TRACKS[tr]["validation"]),
            "scaler": _sha16(TRACKS[tr]["scaler"]),
        }
        for tr in TRACKS
    }
    (REPORTS_OUT / "stage3_matrix_shas.json").write_text(json.dumps(matrix_shas, indent=2))

    records: list[dict] = []
    for algo in args.algorithms:
        for track in args.tracks:
            for seed in args.seeds:
                run_id = f"{algo.lower()}_{track}_seed{seed}"
                cfg_path = MODELS_OUT / run_id / "config.json"
                if args.resume and cfg_path.exists():
                    print(f"[resume] skipping {run_id} (config exists)", flush=True)
                    records.append(json.loads(cfg_path.read_text()))
                    continue
                records.append(run_one(algo, track, seed, matrix_shas))

    df = pd.DataFrame(records)
    df.to_csv(REPORTS_OUT / "stage3_run_summary.csv", index=False)
    print(f"[stage3] wrote {REPORTS_OUT / 'stage3_run_summary.csv'} with {len(df)} rows", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
