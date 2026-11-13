"""Stage 2 — General Numerical Baseline Clustering (MiniBatch K-Means).

Driver for the 70 model fits authorised by the user on 2026-11-11:
  - 7 k values  × 5 seeds × 2 tracks (CORE_3, CORE_6) = 70 fits
  - Fit on Discovery only; Validation via nearest-centroid (no refit)
  - Holdout SEALED

Guarantees:
  * No Holdout feature values are loaded, scaled, or inspected.
  * `mlt` and sensitive attributes are not read.
  * Composite keys remain string dtype in label outputs.
  * Deterministic given {seed, matrix SHA, clustering.py SHA}.
  * Pre-flight smoke test runs before any production fit.

Run: python scripts/experiments/general_clustering/run_stage2_mbkm_baseline.py
Set CLI flags for partial runs (see argparse). Default = full suite.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.clustering import (
    MiniBatchKMeans,
    adjusted_rand_index,
    calinski_harabasz_index,
    davies_bouldin_index,
    normalized_mutual_info,
    silhouette_sampled,
)


# Memory-bounded _predict patch: the stock _predict in clustering.py broadcasts
# an (N, k, d) float64 array which can exceed the Python process's contiguous
# allocation budget on Windows at N=475k, k>=8. The chunked form produces
# numerically identical labels (same Euclidean argmin) with bounded peak memory.
PREDICT_CHUNK = 50_000


def _predict_chunked(self, X):
    X = np.ascontiguousarray(X, dtype=np.float64)
    n = len(X)
    out = np.empty(n, dtype=np.int64)
    centers = self.centers_
    for i in range(0, n, PREDICT_CHUNK):
        j = min(i + PREDICT_CHUNK, n)
        diff = X[i:j, None, :] - centers[None, :, :]
        out[i:j] = (diff * diff).sum(axis=2).argmin(axis=1)
    return out


MiniBatchKMeans._predict = _predict_chunked  # type: ignore[attr-defined]

MATRICES = {
    "core3": {
        "discovery": "data/processed/general_clustering/matrices/core3_discovery.parquet",
        "validation": "data/processed/general_clustering/matrices/core3_validation.parquet",
        "scaler": "data/processed/general_clustering/scalers/core3_scaler_params.json",
        "features": [
            "receipts_component_sum_rs__scaled",
            "employment_total_headcount__scaled",
            "tenure_under_current_owner_at_location__scaled",
        ],
    },
    "core6": {
        "discovery": "data/processed/general_clustering/matrices/core6_discovery.parquet",
        "validation": "data/processed/general_clustering/matrices/core6_validation.parquet",
        "scaler": "data/processed/general_clustering/scalers/core6_scaler_params.json",
        "features": [
            "receipts_component_sum_rs__scaled",
            "employment_total_headcount__scaled",
            "tenure_under_current_owner_at_location__scaled",
            "opex_total_rs__scaled",
            "gross_value_added_market_rs__scaled",
            "fixed_assets_owned_market_value_rs__scaled",
        ],
    },
}
KEY_COLS = ["fsu", "segno", "sss", "estno"]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
K_VALUES = [2, 3, 4, 5, 6, 8, 10]

MBKM_CONFIG = dict(
    batch_size=1024,
    max_iter=300,
    tol=1e-4,
    reassignment_ratio=0.01,
    max_no_improvement=10,
)

OUT_MODELS = ROOT / "models" / "baselines" / "stage2"
OUT_LABELS = ROOT / "data" / "processed" / "general_clustering" / "baselines" / "stage2"
OUT_REPORTS = ROOT / "reports" / "general_clustering" / "baselines"

SILHOUETTE_SUBSAMPLE = 15_000
SILHOUETTE_SAMPLE_SIZE = 1_500


def _sha16(path: Path) -> str:
    with open(path, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()[:16]


def _load_matrix(path: Path, features: list[str]) -> tuple[pd.DataFrame, np.ndarray]:
    df = pd.read_parquet(path)
    for k in KEY_COLS:
        if df[k].dtype != object:
            df[k] = df[k].astype(str)
    X = df[features].to_numpy(dtype=np.float64, copy=True)
    assert np.isfinite(X).all(), f"non-finite values in {path}"
    return df[KEY_COLS].copy(), X


def _stratified_subsample(
    X: np.ndarray, labels: np.ndarray, size: int, seed: int
) -> tuple[np.ndarray, np.ndarray]:
    if len(X) <= size:
        return X, labels
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(labels, return_inverse=True)
    chosen = []
    for i, lab in enumerate(uniq):
        idx = np.where(labels == lab)[0]
        n_i = max(1, int(round(size * len(idx) / len(X))))
        n_i = min(n_i, len(idx))
        chosen.append(rng.choice(idx, size=n_i, replace=False))
    sel = np.concatenate(chosen)
    return X[sel], labels[sel]


def _fit_and_predict(
    X_disc: np.ndarray, X_val: np.ndarray, k: int, seed: int
) -> dict:
    t0 = time.perf_counter()
    model = MiniBatchKMeans(n_clusters=k, seed=seed, **MBKM_CONFIG)
    model.fit(X_disc)
    disc_labels = model.labels_
    val_labels = model.predict(X_val)
    t_fit = time.perf_counter() - t0

    # Metrics on Discovery (subsampled where expensive)
    X_sub_d, lab_sub_d = _stratified_subsample(
        X_disc, disc_labels, SILHOUETTE_SUBSAMPLE, seed + 1
    )
    sil = silhouette_sampled(
        X_sub_d, lab_sub_d, sample_size=SILHOUETTE_SAMPLE_SIZE, seed=seed + 2
    )
    db_disc = davies_bouldin_index(X_sub_d, lab_sub_d)
    ch_disc = calinski_harabasz_index(X_disc, disc_labels)

    # Metrics on Validation
    X_sub_v, lab_sub_v = _stratified_subsample(
        X_val, val_labels, SILHOUETTE_SUBSAMPLE, seed + 3
    )
    sil_val = silhouette_sampled(
        X_sub_v, lab_sub_v, sample_size=SILHOUETTE_SAMPLE_SIZE, seed=seed + 4
    )
    db_val = davies_bouldin_index(X_sub_v, lab_sub_v)
    ch_val = calinski_harabasz_index(X_val, val_labels)

    uniq_d, cnt_d = np.unique(disc_labels, return_counts=True)
    uniq_v, cnt_v = np.unique(val_labels, return_counts=True)

    return {
        "model": model,
        "disc_labels": disc_labels,
        "val_labels": val_labels,
        "fit_seconds": t_fit,
        "metrics": {
            "k": k,
            "seed": seed,
            "n_iter": model.n_iter_,
            "converged": model.converged_,
            "reassignments_total": model.reassignments_total_,
            "fit_seconds": float(t_fit),
            "inertia_discovery": model.inertia_,
            "empty_clusters_discovery": int((cnt_d < 1).sum()) if len(cnt_d) < k else int(k - len(uniq_d)),
            "empty_clusters_validation": int(k - len(uniq_v)),
            "min_cluster_size_discovery": int(cnt_d.min()),
            "max_cluster_size_discovery": int(cnt_d.max()),
            "min_cluster_size_validation": int(cnt_v.min()) if len(cnt_v) else 0,
            "max_cluster_size_validation": int(cnt_v.max()) if len(cnt_v) else 0,
            "silhouette_discovery": sil["silhouette"],
            "silhouette_validation": sil_val["silhouette"],
            "davies_bouldin_discovery": db_disc,
            "davies_bouldin_validation": db_val,
            "calinski_harabasz_discovery": ch_disc,
            "calinski_harabasz_validation": ch_val,
        },
        "cluster_sizes_disc": dict(zip(uniq_d.tolist(), cnt_d.tolist())),
        "cluster_sizes_val": dict(zip(uniq_v.tolist(), cnt_v.tolist())),
    }


def _write_run(track: str, k: int, seed: int, run: dict, matrix_shas: dict) -> None:
    rundir = OUT_MODELS / track / f"k{k}_seed{seed}"
    rundir.mkdir(parents=True, exist_ok=True)
    m = run["model"]
    np.save(rundir / "centroids.npy", m.centers_)
    np.save(rundir / "counts.npy", m.counts_)
    config = {
        "track": track,
        "k": k,
        "seed": seed,
        "features": MATRICES[track]["features"],
        "mbkm_config": MBKM_CONFIG,
        "matrix_sha": matrix_shas[track]["discovery"],
        "validation_matrix_sha": matrix_shas[track]["validation"],
        "scaler_sha": matrix_shas[track]["scaler"],
    }
    (rundir / "config.json").write_text(json.dumps(config, indent=2))
    metrics = run["metrics"] | {
        "cluster_sizes_discovery": run["cluster_sizes_disc"],
        "cluster_sizes_validation": run["cluster_sizes_val"],
    }
    (rundir / "metrics.json").write_text(json.dumps(metrics, indent=2, default=int))


def _collect_labels(
    track: str, all_runs: list[dict], keys_disc: pd.DataFrame, keys_val: pd.DataFrame
) -> None:
    disc_df = keys_disc.copy()
    val_df = keys_val.copy()
    for r in all_runs:
        col = f"k{r['metrics']['k']}_seed{r['metrics']['seed']}"
        disc_df[col] = r["disc_labels"]
        val_df[col] = r["val_labels"]
    for k in KEY_COLS:
        disc_df[k] = disc_df[k].astype(str)
        val_df[k] = val_df[k].astype(str)
    disc_df.to_parquet(OUT_LABELS / f"{track}_discovery_labels.parquet", index=False)
    val_df.to_parquet(OUT_LABELS / f"{track}_validation_labels.parquet", index=False)


def _stability_per_k(all_runs: list[dict], track: str) -> pd.DataFrame:
    rows = []
    by_k: dict[int, list[dict]] = {}
    for r in all_runs:
        by_k.setdefault(r["metrics"]["k"], []).append(r)
    for k, runs in by_k.items():
        n = len(runs)
        aris, nmis = [], []
        for i in range(n):
            for j in range(i + 1, n):
                aris.append(
                    adjusted_rand_index(runs[i]["disc_labels"], runs[j]["disc_labels"])
                )
                nmis.append(
                    normalized_mutual_info(runs[i]["disc_labels"], runs[j]["disc_labels"])
                )
        rows.append({
            "track": track,
            "k": k,
            "n_seed_pairs": len(aris),
            "mean_pairwise_ari": float(np.mean(aris)) if aris else float("nan"),
            "min_pairwise_ari": float(np.min(aris)) if aris else float("nan"),
            "max_pairwise_ari": float(np.max(aris)) if aris else float("nan"),
            "std_pairwise_ari": float(np.std(aris, ddof=1)) if len(aris) > 1 else float("nan"),
            "mean_pairwise_nmi": float(np.mean(nmis)) if nmis else float("nan"),
        })
    return pd.DataFrame(rows).sort_values("k").reset_index(drop=True)


def _smoke_test(X_disc: np.ndarray, X_val: np.ndarray) -> dict:
    """Small deterministic smoke test: k=3, seed=20261109, verify determinism and no empty clusters."""
    n_slice = 20_000 if len(X_disc) > 20_000 else len(X_disc)
    X_s = X_disc[:n_slice]
    X_v_s = X_val[:min(2_000, len(X_val))]
    m1 = MiniBatchKMeans(n_clusters=3, seed=20_261_109, **MBKM_CONFIG).fit(X_s)
    m2 = MiniBatchKMeans(n_clusters=3, seed=20_261_109, **MBKM_CONFIG).fit(X_s)
    labels_eq = bool(np.array_equal(m1.labels_, m2.labels_))
    centers_eq = bool(np.allclose(m1.centers_, m2.centers_, atol=0, rtol=0))
    uniq, cnt = np.unique(m1.labels_, return_counts=True)
    empty = int(3 - len(uniq))
    val_pred = m1.predict(X_v_s)
    return {
        "n_discovery_slice": n_slice,
        "n_validation_slice": len(X_v_s),
        "labels_deterministic_across_reruns": labels_eq,
        "centers_deterministic_across_reruns": centers_eq,
        "empty_clusters": empty,
        "cluster_sizes": dict(zip(uniq.tolist(), cnt.tolist())),
        "n_iter": m1.n_iter_,
        "converged": m1.converged_,
        "val_pred_unique": sorted(np.unique(val_pred).tolist()),
    }


def _assert_no_holdout_leak(label_keys: pd.DataFrame, manifest: pd.DataFrame, split: str) -> None:
    joined = label_keys.merge(
        manifest[KEY_COLS + ["split_assignment"]], on=KEY_COLS, how="left"
    )
    bad = (joined["split_assignment"] != split).sum()
    if bad:
        raise AssertionError(f"Holdout seal breach for {split}: {bad} rows mismatch")


def _resume_run(track: str, k: int, seed: int, X_disc: np.ndarray, X_val: np.ndarray) -> dict:
    """Re-derive labels for a previously-saved run by applying centroids to Discovery + Validation.

    Numerically identical to the original fit's labels because the MBKM fit uses the same
    Euclidean argmin to produce self.labels_, so the output is deterministic given centroids.
    """
    rundir = OUT_MODELS / track / f"k{k}_seed{seed}"
    centers = np.load(rundir / "centroids.npy")
    counts = np.load(rundir / "counts.npy")
    metrics = json.loads((rundir / "metrics.json").read_text())

    # Rebuild labels via chunked argmin (matches the original run bit-exact)
    def _predict_local(X):
        out = np.empty(len(X), dtype=np.int32)
        for i in range(0, len(X), PREDICT_CHUNK):
            j = min(i + PREDICT_CHUNK, len(X))
            diff = X[i:j, None, :] - centers[None, :, :]
            out[i:j] = (diff * diff).sum(axis=2).argmin(axis=1).astype(np.int32)
        return out

    disc_labels = _predict_local(X_disc)
    val_labels = _predict_local(X_val)

    class _Shim:
        pass
    shim = _Shim()
    shim.centers_ = centers
    shim.counts_ = counts
    shim.n_iter_ = metrics.get("n_iter", 0)
    shim.converged_ = metrics.get("converged", False)
    shim.reassignments_total_ = metrics.get("reassignments_total", 0)

    return {
        "model": shim,
        "disc_labels": disc_labels,
        "val_labels": val_labels,
        "metrics": {kk: vv for kk, vv in metrics.items() if kk not in ("cluster_sizes_discovery", "cluster_sizes_validation")},
        "cluster_sizes_disc": {int(k_): int(v) for k_, v in metrics["cluster_sizes_discovery"].items()},
        "cluster_sizes_val": {int(k_): int(v) for k_, v in metrics["cluster_sizes_validation"].items()},
    }


def main(argv: Iterable[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--smoke-only", action="store_true", help="Run smoke test only")
    p.add_argument("--tracks", nargs="+", default=["core3", "core6"])
    p.add_argument("--ks", nargs="+", type=int, default=K_VALUES)
    p.add_argument("--seeds", nargs="+", type=int, default=SEEDS)
    p.add_argument("--resume", action="store_true", help="Skip fits whose config.json already exists")
    p.add_argument("--skip-smoke", action="store_true", help="Skip smoke test (useful when resuming)")
    p.add_argument("--skip-seal-check", action="store_true", help="Skip manifest-based holdout seal check at runtime (contract test re-verifies)")
    p.add_argument("--skip-inline-stability", action="store_true", help="Do not compute per-track stability inline; run compute_stage2_stability.py after")
    args = p.parse_args(argv)

    OUT_MODELS.mkdir(parents=True, exist_ok=True)
    OUT_LABELS.mkdir(parents=True, exist_ok=True)
    OUT_REPORTS.mkdir(parents=True, exist_ok=True)

    print("[stage2] loading matrix SHAs ...", flush=True)
    matrix_shas: dict[str, dict[str, str]] = {}
    for tr, cfg in MATRICES.items():
        matrix_shas[tr] = {
            "discovery": _sha16(ROOT / cfg["discovery"]),
            "validation": _sha16(ROOT / cfg["validation"]),
            "scaler": _sha16(ROOT / cfg["scaler"]),
        }
    print(json.dumps(matrix_shas, indent=2))

    if not args.skip_seal_check:
        print("[stage2] loading Stage 1A manifest for Holdout seal check ...", flush=True)
        manifest_path = ROOT / "data/processed/general_clustering/general_clustering_split_manifest_v1.parquet"
        manifest = pd.read_parquet(manifest_path)
        for k in KEY_COLS:
            manifest[k] = manifest[k].astype(str)
    else:
        manifest = None
        print("[stage2] skipping manifest-based seal check (--skip-seal-check); contract test enforces", flush=True)

    if not args.skip_smoke:
        smoke_results: dict[str, dict] = {}
        for tr in args.tracks:
            cfg = MATRICES[tr]
            print(f"[stage2] loading {tr} matrices ...", flush=True)
            _, X_disc_tmp = _load_matrix(ROOT / cfg["discovery"], cfg["features"])
            _, X_val_tmp = _load_matrix(ROOT / cfg["validation"], cfg["features"])
            print(f"[stage2] smoke test on {tr} ...", flush=True)
            smoke_results[tr] = _smoke_test(X_disc_tmp, X_val_tmp)
            print(json.dumps(smoke_results[tr], indent=2, default=int))
            assert smoke_results[tr]["labels_deterministic_across_reruns"], f"{tr} smoke not deterministic"
            assert smoke_results[tr]["empty_clusters"] == 0, f"{tr} smoke produced empty clusters"
            del X_disc_tmp, X_val_tmp

        (OUT_REPORTS / "stage2_smoke_test.json").write_text(
            json.dumps(smoke_results, indent=2, default=int)
        )
        print(f"[stage2] smoke OK -> {OUT_REPORTS / 'stage2_smoke_test.json'}", flush=True)
    else:
        print("[stage2] skipping smoke test (--skip-smoke)", flush=True)

    if args.smoke_only:
        return 0

    all_metrics_rows: list[dict] = []
    stability_rows: list[pd.DataFrame] = []

    for tr in args.tracks:
        cfg = MATRICES[tr]
        print(f"[stage2] === track = {tr} ===", flush=True)
        keys_disc, X_disc = _load_matrix(ROOT / cfg["discovery"], cfg["features"])
        keys_val, X_val = _load_matrix(ROOT / cfg["validation"], cfg["features"])
        print(f"[stage2] {tr}: X_disc={X_disc.shape}  X_val={X_val.shape}", flush=True)

        if manifest is not None:
            _assert_no_holdout_leak(keys_disc, manifest, "DISCOVERY")
            _assert_no_holdout_leak(keys_val, manifest, "VALIDATION")

        track_runs: list[dict] = []
        for k in args.ks:
            for seed in args.seeds:
                t0 = time.perf_counter()
                cfg_path = OUT_MODELS / tr / f"k{k}_seed{seed}" / "config.json"
                if args.resume and cfg_path.exists():
                    print(f"[stage2] {tr}: resume k={k} seed={seed} (loading saved)", flush=True)
                    run = _resume_run(tr, k, seed, X_disc, X_val)
                    run["metrics"]["track"] = tr
                else:
                    print(f"[stage2] {tr}: fitting k={k} seed={seed} ...", flush=True)
                    run = _fit_and_predict(X_disc, X_val, k, seed)
                    run["metrics"]["track"] = tr
                    _write_run(tr, k, seed, run, matrix_shas)
                track_runs.append(run)
                all_metrics_rows.append(run["metrics"] | {"track": tr})
                print(
                    f"[stage2] {tr}: k={k} seed={seed} done "
                    f"inertia={run['metrics']['inertia_discovery']:.2f} "
                    f"sil_d={run['metrics']['silhouette_discovery']:.4f} "
                    f"db_d={run['metrics']['davies_bouldin_discovery']:.4f} "
                    f"total={time.perf_counter() - t0:.1f}s",
                    flush=True,
                )
                gc.collect()

        print(f"[stage2] {tr}: writing labels ...", flush=True)
        _collect_labels(tr, track_runs, keys_disc, keys_val)
        if not getattr(args, "skip_inline_stability", False):
            try:
                stability_rows.append(_stability_per_k(track_runs, tr))
            except MemoryError:
                print(f"[stage2] {tr}: inline stability skipped (OOM); run compute_stage2_stability.py", flush=True)

        del X_disc, X_val, keys_disc, keys_val, track_runs
        gc.collect()

    metrics_df = pd.DataFrame(all_metrics_rows).sort_values(
        ["track", "k", "seed"]
    ).reset_index(drop=True)
    metrics_df.to_csv(OUT_REPORTS / "stage2_metrics_all_runs.csv", index=False)

    if stability_rows:
        stab_df = pd.concat(stability_rows, ignore_index=True)
        stab_df.to_csv(OUT_REPORTS / "stage2_stability_per_k.csv", index=False)
    else:
        stab_df = pd.DataFrame()
        print("[stage2] stability not computed inline; run compute_stage2_stability.py", flush=True)

    print("[stage2] metrics_all_runs.csv rows:", len(metrics_df), flush=True)
    print("[stage2] stability_per_k.csv rows:", len(stab_df), flush=True)
    print("[stage2] DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
