"""Stage 4A — Finalist refit on full Discovery + Validation evaluation.

For each TPE finalist (3 per track):
  * Refit MBKM on the FULL Discovery with the finalist's tuned parameters,
    using each of the five established seeds (20,261,109..113).
  * Assign Validation labels via frozen nearest-centroid.
  * Compute Validation internal metrics on a deterministic 15k subsample
    (silhouette / DB) and full Validation (CH, SSE, distances).
  * Compute pairwise ARI/NMI stability across the 5 seeds (Disc + Val).
  * Persist per-run centroids, counts, labels, metrics.

Runs in the main project venv (no Optuna dependency here).
"""
from __future__ import annotations

import gc
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.clustering import (  # noqa: E402
    MiniBatchKMeans,
    adjusted_rand_index,
    calinski_harabasz_index,
    davies_bouldin_index,
    normalized_mutual_info,
    silhouette_sampled,
)
from optimization.objective import assign_labels, assignment_distances, compute_sse  # noqa: E402

CFG = json.loads((ROOT / "configs/optimization/tpe/stage4a_tpe_config_v1.json").read_text())
FINALISTS = pd.read_csv(ROOT / "reports/optimization/tpe/stage4a_finalists.csv")

KEY_COLS = ["fsu", "segno", "sss", "estno"]
TRACKS = {
    "core3": {
        "discovery": ROOT / "data/processed/general_clustering/matrices/core3_discovery.parquet",
        "validation": ROOT / "data/processed/general_clustering/matrices/core3_validation.parquet",
        "features": [
            "receipts_component_sum_rs__scaled",
            "employment_total_headcount__scaled",
            "tenure_under_current_owner_at_location__scaled",
        ],
        "k": 5,
    },
    "core6": {
        "discovery": ROOT / "data/processed/general_clustering/matrices/core6_discovery.parquet",
        "validation": ROOT / "data/processed/general_clustering/matrices/core6_validation.parquet",
        "features": [
            "receipts_component_sum_rs__scaled",
            "employment_total_headcount__scaled",
            "tenure_under_current_owner_at_location__scaled",
            "opex_total_rs__scaled",
            "gross_value_added_market_rs__scaled",
            "fixed_assets_owned_market_value_rs__scaled",
        ],
        "k": 4,
    },
}

OUT_MODELS = ROOT / "models" / "optimized" / "tpe"
OUT_REPORTS = ROOT / "reports" / "optimization" / "tpe"

# Memory-conscious chunked predict patch (same reasoning as Stage 2)
def _predict_chunked(self, X):
    PREDICT_CHUNK = 20_000
    X = np.ascontiguousarray(X, dtype=np.float64)
    n = len(X)
    out = np.empty(n, dtype=np.int64)
    centers = self.centers_
    c_sq = (centers * centers).sum(axis=1)
    for i in range(0, n, PREDICT_CHUNK):
        j = min(i + PREDICT_CHUNK, n)
        xb = X[i:j]
        x_sq = (xb * xb).sum(axis=1)
        cross = xb @ centers.T
        d2 = x_sq[:, None] - 2.0 * cross + c_sq[None, :]
        out[i:j] = d2.argmin(axis=1)
    return out


MiniBatchKMeans._predict = _predict_chunked  # type: ignore[attr-defined]


def _sha16(p: Path) -> str:
    with open(p, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()[:16]


def _load_matrix(path: Path, features: list[str]) -> tuple[pd.DataFrame, np.ndarray]:
    df = pd.read_parquet(path)
    for kc in KEY_COLS:
        df[kc] = df[kc].astype(str)
    return df[KEY_COLS].copy(), df[features].to_numpy(dtype=np.float64)


def _val_metrics(X_val: np.ndarray, centers: np.ndarray, seed: int) -> dict:
    cfg = CFG["validation_eval"]
    nearest, second, labels = assignment_distances(X_val, centers)
    margin = second - nearest
    inertia = float((nearest * nearest).sum())
    n = len(X_val)
    rng = np.random.default_rng(cfg["silhouette_seed"])
    sub = np.sort(rng.choice(n, size=min(int(cfg["silhouette_subsample"]), n), replace=False))
    X_sub = X_val[sub]; lab_sub = labels[sub]
    try:
        sil = silhouette_sampled(X_sub, lab_sub, sample_size=int(cfg["silhouette_sample_size"]), seed=cfg["silhouette_seed"] + seed)["silhouette"]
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
        "val_labels": labels,
    }


def refit_finalist(track: str, finalist_row: pd.Series, seed: int, X_disc: np.ndarray, X_val: np.ndarray,
                   keys_disc: pd.DataFrame, keys_val: pd.DataFrame) -> dict:
    k = int(TRACKS[track]["k"])
    t0 = time.perf_counter()
    model = MiniBatchKMeans(
        n_clusters=k,
        seed=seed,
        batch_size=int(finalist_row["batch_size"]),
        max_iter=int(finalist_row["max_iter"]),
        tol=float(finalist_row["tol"]),
        reassignment_ratio=float(finalist_row["reassignment_ratio"]),
        max_no_improvement=int(finalist_row["max_no_improvement"]),
    ).fit(X_disc)
    fit_s = time.perf_counter() - t0

    disc_labels = model.labels_
    disc_inertia = float(model.inertia_)
    uniq_d, cnt_d = np.unique(disc_labels, return_counts=True)
    disc_sizes = {int(l): int(c) for l, c in zip(uniq_d.tolist(), cnt_d.tolist())}

    val = _val_metrics(X_val, model.centers_, seed)
    val_labels = val.pop("val_labels")

    run_id = f"tpe_{track}_trial{int(finalist_row['trial_number'])}_seed{seed}"
    rundir = OUT_MODELS / run_id
    rundir.mkdir(parents=True, exist_ok=True)
    np.save(rundir / "centroids.npy", model.centers_)
    np.save(rundir / "counts.npy", model.counts_)
    pd.DataFrame({**{c: keys_disc[c].values for c in KEY_COLS}, "label": disc_labels}).to_parquet(rundir / "disc_labels.parquet", index=False)
    pd.DataFrame({**{c: keys_val[c].values for c in KEY_COLS}, "label": val_labels}).to_parquet(rundir / "val_labels.parquet", index=False)

    record = {
        "run_id": run_id,
        "track": track,
        "trial_number": int(finalist_row["trial_number"]),
        "finalist_rank": None,  # filled by caller
        "seed": int(seed),
        "k": k,
        "params": {
            "batch_size": int(finalist_row["batch_size"]),
            "max_iter": int(finalist_row["max_iter"]),
            "tol": float(finalist_row["tol"]),
            "reassignment_ratio": float(finalist_row["reassignment_ratio"]),
            "max_no_improvement": int(finalist_row["max_no_improvement"]),
        },
        "fit_seconds": fit_s,
        "n_iter": int(model.n_iter_),
        "converged_by_tol": bool(model.converged_),
        "reassignments_total": int(model.reassignments_total_),
        "disc_inertia_full": disc_inertia,
        "disc_min_cluster_size": int(cnt_d.min()),
        "disc_max_cluster_size": int(cnt_d.max()),
        "disc_cluster_sizes": disc_sizes,
        **val,
        "matrix_sha_discovery": _sha16(TRACKS[track]["discovery"]),
        "matrix_sha_validation": _sha16(TRACKS[track]["validation"]),
    }
    (rundir / "config.json").write_text(json.dumps(record, indent=2, default=int))
    return record


def _pairwise_stability_per_finalist(records: list[dict]) -> list[dict]:
    """ARI/NMI across 5 seeds within each (track, trial) pair."""
    rows = []
    by = {}
    for r in records:
        key = (r["track"], r["trial_number"])
        by.setdefault(key, []).append(r)
    for (tr, trial), group in by.items():
        if len(group) < 2:
            continue
        # Load disc and val labels per seed
        disc_labs = []
        val_labs = []
        for g in sorted(group, key=lambda x: x["seed"]):
            rundir = OUT_MODELS / g["run_id"]
            disc_labs.append(pd.read_parquet(rundir / "disc_labels.parquet")["label"].to_numpy())
            val_labs.append(pd.read_parquet(rundir / "val_labels.parquet")["label"].to_numpy())
        for split, labs in (("discovery", disc_labs), ("validation", val_labs)):
            aris, nmis = [], []
            for i in range(len(labs)):
                for j in range(i + 1, len(labs)):
                    aris.append(adjusted_rand_index(labs[i], labs[j]))
                    nmis.append(normalized_mutual_info(labs[i], labs[j]))
            rows.append({
                "track": tr, "trial_number": trial, "split": split,
                "n_pairs": len(aris),
                "mean_ari": float(np.mean(aris)) if aris else float("nan"),
                "median_ari": float(np.median(aris)) if aris else float("nan"),
                "min_ari": float(np.min(aris)) if aris else float("nan"),
                "max_ari": float(np.max(aris)) if aris else float("nan"),
                "std_ari": float(np.std(aris, ddof=1)) if len(aris) > 1 else float("nan"),
                "mean_nmi": float(np.mean(nmis)) if nmis else float("nan"),
            })
    return rows


def main() -> int:
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()

    OUT_MODELS.mkdir(parents=True, exist_ok=True)
    OUT_REPORTS.mkdir(parents=True, exist_ok=True)
    seeds = CFG["finalist_seeds"]
    records: list[dict] = []
    for tr in ["core3", "core6"]:
        cfg = TRACKS[tr]
        finalists = FINALISTS[FINALISTS.track == tr].reset_index(drop=True)
        # Figure out which runs are already present
        needed = []
        for idx, row in finalists.iterrows():
            rank = int(idx) + 1
            for seed in seeds:
                run_id = f"tpe_{tr}_trial{int(row['trial_number'])}_seed{seed}"
                if args.resume and (OUT_MODELS / run_id / "config.json").exists():
                    rec = json.loads((OUT_MODELS / run_id / "config.json").read_text())
                    rec["finalist_rank"] = rank
                    records.append(rec)
                    print(f"[refit/{tr}] resume: skip {run_id}", flush=True)
                    continue
                needed.append((idx, row, rank, seed))
        if not needed:
            continue
        keys_disc, X_disc = _load_matrix(cfg["discovery"], cfg["features"])
        keys_val, X_val = _load_matrix(cfg["validation"], cfg["features"])
        print(f"[refit/{tr}] X_disc={X_disc.shape} X_val={X_val.shape}; {len(needed)} refits to run", flush=True)
        for _, row, rank, seed in needed:
            print(f"[refit] {tr} trial={int(row['trial_number'])} rank={rank} seed={seed}", flush=True)
            r = refit_finalist(tr, row, seed, X_disc, X_val, keys_disc, keys_val)
            r["finalist_rank"] = rank
            records.append(r)
            gc.collect()
        del X_disc, X_val, keys_disc, keys_val
        gc.collect()

    # Strip val_cluster_sizes dict for dataframe compatibility
    df_rows = []
    for r in records:
        rr = {k: v for k, v in r.items() if k not in ("params", "disc_cluster_sizes", "val_cluster_sizes")}
        rr.update({f"param_{k}": v for k, v in r["params"].items()})
        df_rows.append(rr)
    pd.DataFrame(df_rows).to_csv(OUT_REPORTS / "stage4a_finalist_runs.csv", index=False)

    stab_rows = _pairwise_stability_per_finalist(records)
    pd.DataFrame(stab_rows).to_csv(OUT_REPORTS / "stage4a_finalist_stability.csv", index=False)

    print(f"[refit] DONE — {len(records)} runs written to {OUT_MODELS.relative_to(ROOT)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
