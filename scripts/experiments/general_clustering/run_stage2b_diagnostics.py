"""Stage 2B — Baseline Validation, Stability and Convergence Diagnostics.

Reads frozen Stage 2 artefacts ONLY. Does NOT refit any model, does not touch
Holdout feature data, and does not overwrite any Stage 2 output.

Produces, under reports/general_clustering/baselines/stage2b/:
  stage2b_run_inventory.csv
  stage2b_discovery_stability.csv
  stage2b_validation_stability.csv
  stage2b_pairwise_ari_details.csv
  stage2b_validation_metrics.csv
  stage2b_validation_cluster_profiles.csv
  stage2b_discovery_validation_profile_drift.csv
  stage2b_cluster_size_diagnostics.csv
  stage2b_convergence_diagnostics.csv
  stage2b_artifact_integrity.csv

All metrics are computed from the saved centroids, label parquets and
Stage 1B matrices. Expensive distance metrics use stratified samples with
documented sizes and fixed seeds.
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

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.clustering import (  # noqa: E402
    adjusted_rand_index,
    calinski_harabasz_index,
    davies_bouldin_index,
    normalized_mutual_info,
    silhouette_sampled,
)

KEY_COLS = ["fsu", "segno", "sss", "estno"]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
K_VALUES = [2, 3, 4, 5, 6, 8, 10]
TRACKS = ["core3", "core6"]
LEADING = {"core3": 5, "core6": 4}

MATRICES = {
    "core3": {
        "discovery": ROOT / "data/processed/general_clustering/matrices/core3_discovery.parquet",
        "validation": ROOT / "data/processed/general_clustering/matrices/core3_validation.parquet",
        "scaler": ROOT / "data/processed/general_clustering/scalers/core3_scaler_params.json",
        "features": [
            "receipts_component_sum_rs__scaled",
            "employment_total_headcount__scaled",
            "tenure_under_current_owner_at_location__scaled",
        ],
        "orig_features": [
            ("receipts_component_sum_rs", "log1p"),
            ("employment_total_headcount", "log1p"),
            ("tenure_under_current_owner_at_location", "sqrt_nonneg"),
        ],
    },
    "core6": {
        "discovery": ROOT / "data/processed/general_clustering/matrices/core6_discovery.parquet",
        "validation": ROOT / "data/processed/general_clustering/matrices/core6_validation.parquet",
        "scaler": ROOT / "data/processed/general_clustering/scalers/core6_scaler_params.json",
        "features": [
            "receipts_component_sum_rs__scaled",
            "employment_total_headcount__scaled",
            "tenure_under_current_owner_at_location__scaled",
            "opex_total_rs__scaled",
            "gross_value_added_market_rs__scaled",
            "fixed_assets_owned_market_value_rs__scaled",
        ],
        "orig_features": [
            ("receipts_component_sum_rs", "log1p"),
            ("employment_total_headcount", "log1p"),
            ("tenure_under_current_owner_at_location", "sqrt_nonneg"),
            ("opex_total_rs", "log1p"),
            ("gross_value_added_market_rs", "signed_log1p"),
            ("fixed_assets_owned_market_value_rs", "log1p"),
        ],
    },
}

OUT_DIR = ROOT / "reports" / "general_clustering" / "baselines" / "stage2b"
MODELS_DIR = ROOT / "models" / "baselines" / "stage2"
LABELS_DIR = ROOT / "data" / "processed" / "general_clustering" / "baselines" / "stage2"
MASTER = ROOT / "data" / "processed" / "master_establishment.parquet"
MANIFEST = ROOT / "data" / "processed" / "general_clustering" / "general_clustering_split_manifest_v1.parquet"
CONFIGS_1A = ROOT / "configs" / "splits" / "general_clustering_split_v1.json"

PREDICT_CHUNK = 20_000
SILHOUETTE_SUBSAMPLE = 15_000
SILHOUETTE_SAMPLE_SIZE = 1_500
PROFILE_SEED = 20_261_200  # deterministic subsample seed for validation metrics


def _sha16(path: Path) -> str:
    with open(path, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()[:16]


def _chunked_distances(X: np.ndarray, centers: np.ndarray) -> np.ndarray:
    """Return d2 matrix (n, k) in slices without the (n,k,d) tensor."""
    n, _ = X.shape
    k = centers.shape[0]
    d2 = np.empty((n, k), dtype=np.float64)
    c_sq = (centers * centers).sum(axis=1)
    for i in range(0, n, PREDICT_CHUNK):
        j = min(i + PREDICT_CHUNK, n)
        xb = X[i:j]
        x_sq = (xb * xb).sum(axis=1)
        cross = xb @ centers.T
        d2[i:j] = x_sq[:, None] - 2.0 * cross + c_sq[None, :]
        del x_sq, cross
    return d2


def _load_matrix(path: Path, features: list[str]) -> tuple[pd.DataFrame, np.ndarray]:
    df = pd.read_parquet(path)
    for kc in KEY_COLS:
        df[kc] = df[kc].astype(str)
    X = df[features].to_numpy(dtype=np.float64)
    return df[KEY_COLS].copy(), X


def _run_inventory() -> pd.DataFrame:
    rows = []
    for tr in TRACKS:
        for k in K_VALUES:
            for seed in SEEDS:
                p = MODELS_DIR / tr / f"k{k}_seed{seed}"
                centers_p = p / "centroids.npy"
                counts_p = p / "counts.npy"
                cfg_p = p / "config.json"
                mets_p = p / "metrics.json"
                has_all = all(x.exists() for x in (centers_p, counts_p, cfg_p, mets_p))
                if has_all:
                    cfg = json.loads(cfg_p.read_text())
                    mets = json.loads(mets_p.read_text())
                    centers = np.load(centers_p)
                    counts = np.load(counts_p)
                    rows.append({
                        "track": tr, "k": k, "seed": seed,
                        "run_id": f"{tr}_k{k}_seed{seed}",
                        "centroids_shape": tuple(centers.shape),
                        "centroids_sha": _sha16(centers_p),
                        "counts_sha": _sha16(counts_p),
                        "config_sha": _sha16(cfg_p),
                        "metrics_sha": _sha16(mets_p),
                        "matrix_sha_recorded": cfg.get("matrix_sha"),
                        "validation_matrix_sha_recorded": cfg.get("validation_matrix_sha"),
                        "scaler_sha_recorded": cfg.get("scaler_sha"),
                        "n_iter": mets.get("n_iter"),
                        "converged_flag": mets.get("converged"),
                        "reassignments_total": mets.get("reassignments_total", 0),
                        "inertia_discovery": mets.get("inertia_discovery"),
                        "n_clusters_observed_disc": sum(1 for v in mets.get("cluster_sizes_discovery", {}).values() if v > 0),
                        "n_clusters_observed_val": sum(1 for v in mets.get("cluster_sizes_validation", {}).values() if v > 0),
                        "artefacts_present": True,
                    })
                else:
                    rows.append({
                        "track": tr, "k": k, "seed": seed,
                        "run_id": f"{tr}_k{k}_seed{seed}",
                        "artefacts_present": False,
                    })
    return pd.DataFrame(rows)


def _pairwise_ari(df: pd.DataFrame, track: str, split: str) -> tuple[list[dict], list[dict]]:
    """Per-pair ARI + per-k-aggregated distribution, from a label-wide parquet."""
    detail_rows: list[dict] = []
    agg_rows: list[dict] = []
    for k in K_VALUES:
        cols = [f"k{k}_seed{s}" for s in SEEDS if f"k{k}_seed{s}" in df.columns]
        aris: list[float] = []
        nmis: list[float] = []
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                a = df[cols[i]].to_numpy()
                b = df[cols[j]].to_numpy()
                ari = adjusted_rand_index(a, b)
                nmi = normalized_mutual_info(a, b)
                aris.append(ari)
                nmis.append(nmi)
                seed_i = int(cols[i].split("_seed")[1])
                seed_j = int(cols[j].split("_seed")[1])
                detail_rows.append({
                    "track": track, "split": split, "k": k,
                    "seed_i": seed_i, "seed_j": seed_j,
                    "ari": ari, "nmi": nmi,
                })
                del a, b
        agg_rows.append({
            "track": track, "split": split, "k": k,
            "n_pairs": len(aris),
            "mean_ari": float(np.mean(aris)) if aris else float("nan"),
            "median_ari": float(np.median(aris)) if aris else float("nan"),
            "min_ari": float(np.min(aris)) if aris else float("nan"),
            "max_ari": float(np.max(aris)) if aris else float("nan"),
            "std_ari": float(np.std(aris, ddof=1)) if len(aris) > 1 else float("nan"),
            "mean_nmi": float(np.mean(nmis)) if nmis else float("nan"),
        })
    return detail_rows, agg_rows


def _stability_tables() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (discovery_stab, validation_stab, pairwise_details) dataframes."""
    all_detail: list[dict] = []
    disc_agg: list[dict] = []
    val_agg: list[dict] = []
    for tr in TRACKS:
        for split in ("discovery", "validation"):
            path = LABELS_DIR / f"{tr}_{split}_labels.parquet"
            print(f"[stab] {path.name}", flush=True)
            df = pd.read_parquet(path)
            d, a = _pairwise_ari(df, tr, split)
            all_detail.extend(d)
            if split == "discovery":
                disc_agg.extend(a)
            else:
                val_agg.extend(a)
            del df
            gc.collect()
    return (
        pd.DataFrame(disc_agg),
        pd.DataFrame(val_agg),
        pd.DataFrame(all_detail),
    )


def _validation_metrics_for_track(tr: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (validation_metrics_df, cluster_size_diagnostics_df) for a track."""
    cfg = MATRICES[tr]
    print(f"[val-metrics/{tr}] loading matrices", flush=True)
    keys_disc, X_disc = _load_matrix(cfg["discovery"], cfg["features"])
    keys_val, X_val = _load_matrix(cfg["validation"], cfg["features"])
    n_disc = len(X_disc)
    n_val = len(X_val)

    # Deterministic sub-sample for Validation silhouette (same keys across all runs of this track).
    rng = np.random.default_rng(PROFILE_SEED)
    sil_idx = rng.choice(n_val, size=min(SILHOUETTE_SUBSAMPLE, n_val), replace=False)
    sil_idx.sort()
    X_val_sil = X_val[sil_idx]

    val_rows: list[dict] = []
    size_rows: list[dict] = []
    for k in K_VALUES:
        for seed in SEEDS:
            rundir = MODELS_DIR / tr / f"k{k}_seed{seed}"
            centers = np.load(rundir / "centroids.npy")

            d2_val = _chunked_distances(X_val, centers)
            lab_val = d2_val.argmin(axis=1).astype(np.int32)
            # distances sorted along axis=1 to get nearest + second-nearest quickly
            # argpartition is memory-lite
            if d2_val.shape[1] >= 2:
                part = np.partition(d2_val, 1, axis=1)[:, :2]
                part.sort(axis=1)
                nearest_d2 = part[:, 0]
                second_d2 = part[:, 1]
            else:
                nearest_d2 = d2_val.ravel()
                second_d2 = np.full(n_val, np.inf)

            nearest_d = np.sqrt(np.maximum(nearest_d2, 0.0))
            second_d = np.sqrt(np.maximum(second_d2, 0.0))
            margin = second_d - nearest_d
            inertia_val = float(nearest_d2.sum())

            # DB on the fixed subsample (same keys across all runs of this track)
            lab_sub = lab_val[sil_idx]
            db_val = davies_bouldin_index(X_val_sil, lab_sub)
            try:
                sil_val = silhouette_sampled(X_val_sil, lab_sub, sample_size=SILHOUETTE_SAMPLE_SIZE, seed=PROFILE_SEED + seed)["silhouette"]
            except Exception:
                sil_val = float("nan")
            ch_val = calinski_harabasz_index(X_val, lab_val)

            uniq, cnt = np.unique(lab_val, return_counts=True)
            cnt_map = {int(l): int(c) for l, c in zip(uniq.tolist(), cnt.tolist())}
            for cluster in range(k):
                cnt_c = cnt_map.get(cluster, 0)
                size_rows.append({
                    "track": tr, "k": k, "seed": seed, "cluster": cluster,
                    "validation_n": cnt_c,
                    "validation_share": cnt_c / n_val if n_val else 0.0,
                    "below_0p5pct_floor": bool(cnt_c < 0.005 * n_val),
                })
            val_rows.append({
                "track": tr, "k": k, "seed": seed,
                "n_val": n_val,
                "val_mean_centroid_distance": float(nearest_d.mean()),
                "val_median_centroid_distance": float(np.median(nearest_d)),
                "val_std_centroid_distance": float(nearest_d.std(ddof=1)),
                "val_p25_centroid_distance": float(np.quantile(nearest_d, 0.25)),
                "val_p75_centroid_distance": float(np.quantile(nearest_d, 0.75)),
                "val_min_centroid_distance": float(nearest_d.min()),
                "val_max_centroid_distance": float(nearest_d.max()),
                "val_mean_second_nearest_distance": float(second_d.mean()),
                "val_mean_assignment_margin": float(margin.mean()),
                "val_median_assignment_margin": float(np.median(margin)),
                "val_frac_margin_below_0p1": float((margin < 0.1).mean()),
                "val_inertia": inertia_val,
                "val_mean_sse_per_obs": inertia_val / n_val,
                "val_davies_bouldin_sub15k": db_val,
                "val_calinski_harabasz_full": ch_val,
                "val_silhouette_sub15k_n1500": sil_val,
                "val_min_cluster_size": int(cnt.min()),
                "val_max_cluster_size": int(cnt.max()),
                "val_n_nonempty_clusters": int((cnt > 0).sum()),
                "val_sample_seed_subsample": PROFILE_SEED,
                "val_sample_subsample_size": int(len(sil_idx)),
            })
            del d2_val, lab_val, part
            gc.collect()
    del X_disc, X_val, X_val_sil
    gc.collect()
    return pd.DataFrame(val_rows), pd.DataFrame(size_rows)


def _convergence_classification(inv_df: pd.DataFrame) -> pd.DataFrame:
    """Derive the actual termination reason from n_iter + converged flag.

    Rules (from inspecting src/schememmatch/clustering.py):
      - `max_iter` default = 300 and config.json records it.
      - `shift < tol` sets `converged_ = True` and breaks → CONVERGED_BY_TOLERANCE.
      - Else if `no_improve >= max_no_improvement`, breaks WITHOUT setting
        `converged_` → STOPPED_BY_PATIENCE.
      - Else loop exits after `max_iter` iterations → STOPPED_BY_MAX_ITER.
    """
    rows = []
    for _, r in inv_df.iterrows():
        if not r["artefacts_present"]:
            rows.append({
                "track": r["track"], "k": r["k"], "seed": r["seed"],
                "termination_reason": "FAILED_OR_INTERRUPTED",
                "n_iter": None, "max_iter_config": None,
                "converged_flag": None, "reassignments_total": None,
            })
            continue
        cfg_path = MODELS_DIR / r["track"] / f"k{int(r['k'])}_seed{int(r['seed'])}" / "config.json"
        cfg = json.loads(cfg_path.read_text())
        max_iter = int(cfg["mbkm_config"]["max_iter"])
        n_iter = int(r["n_iter"])
        conv = bool(r["converged_flag"])
        if conv:
            reason = "CONVERGED_BY_TOLERANCE"
        elif n_iter >= max_iter:
            reason = "STOPPED_BY_MAX_ITER"
        else:
            reason = "STOPPED_BY_PATIENCE"
        rows.append({
            "track": r["track"], "k": int(r["k"]), "seed": int(r["seed"]),
            "termination_reason": reason,
            "n_iter": n_iter,
            "max_iter_config": max_iter,
            "max_no_improvement_config": int(cfg["mbkm_config"]["max_no_improvement"]),
            "tol_config": float(cfg["mbkm_config"]["tol"]),
            "converged_flag": conv,
            "reassignments_total": int(r["reassignments_total"]) if r["reassignments_total"] is not None else 0,
        })
    return pd.DataFrame(rows)


def _profile_drift(tr: str, k: int) -> list[dict]:
    """Discovery vs Validation cluster-profile drift for the leading k, every seed.

    Produces one row per (seed, cluster, feature) with:
      share_disc, share_val, feat_median_disc, feat_median_val, abs_diff,
      rel_diff (where mathematically meaningful), standardised_diff.
    Uses the centroid assignments as cluster IDs (same centroids drive both splits).
    Original-unit features come from the canonical master; transformed-scale medians
    use the scaled matrix.
    """
    cfg = MATRICES[tr]
    print(f"[drift/{tr} k={k}] loading labels + matrices", flush=True)
    disc_lbl = pd.read_parquet(LABELS_DIR / f"{tr}_discovery_labels.parquet")
    val_lbl = pd.read_parquet(LABELS_DIR / f"{tr}_validation_labels.parquet")
    for kc in KEY_COLS:
        disc_lbl[kc] = disc_lbl[kc].astype(str)
        val_lbl[kc] = val_lbl[kc].astype(str)

    disc_mat = pd.read_parquet(cfg["discovery"])
    val_mat = pd.read_parquet(cfg["validation"])
    for kc in KEY_COLS:
        disc_mat[kc] = disc_mat[kc].astype(str)
        val_mat[kc] = val_mat[kc].astype(str)
    scaled_feats = cfg["features"]

    # Pull original-unit features once from master, restricted to needed keys
    orig_feat_names = [f for f, _ in cfg["orig_features"]]
    master_cols = KEY_COLS + orig_feat_names
    print(f"[drift/{tr} k={k}] loading master subset", flush=True)
    master = pd.read_parquet(MASTER, columns=master_cols)
    for kc in KEY_COLS:
        master[kc] = master[kc].astype(str)
    disc_feats_orig = disc_lbl[KEY_COLS].merge(master, on=KEY_COLS, how="left", validate="one_to_one")
    val_feats_orig = val_lbl[KEY_COLS].merge(master, on=KEY_COLS, how="left", validate="one_to_one")
    disc_feats_scaled = disc_lbl[KEY_COLS].merge(disc_mat, on=KEY_COLS, how="left", validate="one_to_one")
    val_feats_scaled = val_lbl[KEY_COLS].merge(val_mat, on=KEY_COLS, how="left", validate="one_to_one")

    drift_rows: list[dict] = []
    for seed in SEEDS:
        col = f"k{k}_seed{seed}"
        d_lab = disc_lbl[col].to_numpy()
        v_lab = val_lbl[col].to_numpy()
        n_d = len(d_lab)
        n_v = len(v_lab)

        for c in range(k):
            d_mask = d_lab == c
            v_mask = v_lab == c
            n_dc = int(d_mask.sum())
            n_vc = int(v_mask.sum())
            share_d = n_dc / n_d if n_d else 0.0
            share_v = n_vc / n_v if n_v else 0.0

            for f_orig, trans in cfg["orig_features"]:
                d_vals = disc_feats_orig.loc[d_mask, f_orig].astype(float)
                v_vals = val_feats_orig.loc[v_mask, f_orig].astype(float)
                d_med = float(d_vals.median(skipna=True)) if n_dc else float("nan")
                v_med = float(v_vals.median(skipna=True)) if n_vc else float("nan")
                d_p25 = float(d_vals.quantile(0.25)) if n_dc else float("nan")
                v_p25 = float(v_vals.quantile(0.25)) if n_vc else float("nan")
                d_p75 = float(d_vals.quantile(0.75)) if n_dc else float("nan")
                v_p75 = float(v_vals.quantile(0.75)) if n_vc else float("nan")
                abs_diff = v_med - d_med
                denom = max(abs(d_med), 1e-9)
                rel_diff = abs_diff / denom if np.isfinite(d_med) and d_med != 0 else float("nan")
                # SMD using Discovery pooled scale from the SCALED representation
                sf = scaled_feats[orig_feat_names.index(f_orig)]
                d_sc = disc_feats_scaled.loc[d_mask, sf].astype(float)
                v_sc = val_feats_scaled.loc[v_mask, sf].astype(float)
                d_sc_mean = float(d_sc.mean()) if n_dc else float("nan")
                v_sc_mean = float(v_sc.mean()) if n_vc else float("nan")
                d_sc_std = float(d_sc.std(ddof=1)) if n_dc > 1 else float("nan")
                smd = (v_sc_mean - d_sc_mean) / d_sc_std if d_sc_std and np.isfinite(d_sc_std) else float("nan")
                drift_rows.append({
                    "track": tr, "k": k, "seed": seed, "cluster": c,
                    "feature_original": f_orig, "transform": trans,
                    "n_disc": n_dc, "n_val": n_vc,
                    "share_disc": share_d, "share_val": share_v,
                    "share_abs_diff": share_v - share_d,
                    "median_disc_orig": d_med, "median_val_orig": v_med,
                    "p25_disc_orig": d_p25, "p75_disc_orig": d_p75,
                    "p25_val_orig": v_p25, "p75_val_orig": v_p75,
                    "abs_diff_orig": abs_diff,
                    "rel_diff_orig": rel_diff,
                    "mean_disc_scaled": d_sc_mean, "mean_val_scaled": v_sc_mean,
                    "std_disc_scaled": d_sc_std,
                    "smd_val_minus_disc_scaled": smd,
                })
    del disc_lbl, val_lbl, disc_mat, val_mat, master
    del disc_feats_orig, val_feats_orig, disc_feats_scaled, val_feats_scaled
    gc.collect()
    return drift_rows


def _cluster_size_diag(inv_df: pd.DataFrame, val_size_df: pd.DataFrame) -> pd.DataFrame:
    """Combine Discovery + Validation cluster sizes with floor checks."""
    rows: list[dict] = []
    for _, r in inv_df.iterrows():
        if not r["artefacts_present"]:
            continue
        mets = json.loads((MODELS_DIR / r["track"] / f"k{int(r['k'])}_seed{int(r['seed'])}" / "metrics.json").read_text())
        disc_sizes = mets["cluster_sizes_discovery"]
        n_disc = 475_971 if r["track"] == "core3" else 463_255
        for cluster, cnt in disc_sizes.items():
            c = int(cluster); cnt = int(cnt)
            rows.append({
                "track": r["track"], "k": int(r["k"]), "seed": int(r["seed"]),
                "cluster": c,
                "discovery_n": cnt,
                "discovery_share": cnt / n_disc,
                "disc_below_0p5pct_floor": bool(cnt < 0.005 * n_disc),
            })
    disc_df = pd.DataFrame(rows)
    merged = disc_df.merge(val_size_df, on=["track", "k", "seed", "cluster"], how="outer")
    merged["share_delta_val_minus_disc"] = merged["validation_share"] - merged["discovery_share"]
    return merged.sort_values(["track", "k", "seed", "cluster"]).reset_index(drop=True)


def _artifact_integrity() -> pd.DataFrame:
    rows = []
    canon = [
        ("data/processed/master_establishment.parquet", "6730bb63a11807a0"),
        ("data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet", "069d9935a4e5ccc4"),
        ("data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet", "f4ca86f64b938c46"),
        ("data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet", "4872aaa22d90d44c"),
        ("data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet", "2622ffb2d89893eb"),
    ]
    for p, expected in canon:
        obs = _sha16(ROOT / p)
        rows.append({"path": p, "role": "canonical_baseline", "expected_sha": expected, "observed_sha": obs, "match": obs == expected})

    def add(p: Path, role: str) -> None:
        rows.append({"path": str(p.relative_to(ROOT)).replace("\\", "/"),
                     "role": role,
                     "expected_sha": None,
                     "observed_sha": _sha16(p),
                     "match": None})

    add(CONFIGS_1A, "stage1a_split_config")
    add(MANIFEST, "stage1a_split_manifest")
    for tr in TRACKS:
        add(MATRICES[tr]["discovery"], f"stage1b_matrix_{tr}_discovery")
        add(MATRICES[tr]["validation"], f"stage1b_matrix_{tr}_validation")
        add(MATRICES[tr]["scaler"], f"stage1b_scaler_{tr}")
        for split in ("discovery", "validation"):
            add(LABELS_DIR / f"{tr}_{split}_labels.parquet", f"stage2_labels_{tr}_{split}")

    return pd.DataFrame(rows)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    print("[1/8] run inventory", flush=True)
    inv = _run_inventory()
    inv.to_csv(OUT_DIR / "stage2b_run_inventory.csv", index=False)

    print("[2/8] convergence classification", flush=True)
    conv = _convergence_classification(inv)
    conv.to_csv(OUT_DIR / "stage2b_convergence_diagnostics.csv", index=False)

    print("[3/8] stability (Discovery + Validation)", flush=True)
    disc_stab, val_stab, pair_detail = _stability_tables()
    disc_stab.to_csv(OUT_DIR / "stage2b_discovery_stability.csv", index=False)
    val_stab.to_csv(OUT_DIR / "stage2b_validation_stability.csv", index=False)
    pair_detail.to_csv(OUT_DIR / "stage2b_pairwise_ari_details.csv", index=False)

    print("[4/8] Validation diagnostics (70 runs, chunked)", flush=True)
    all_val_metrics: list[pd.DataFrame] = []
    all_val_sizes: list[pd.DataFrame] = []
    for tr in TRACKS:
        v, s = _validation_metrics_for_track(tr)
        all_val_metrics.append(v)
        all_val_sizes.append(s)
    val_metrics = pd.concat(all_val_metrics, ignore_index=True)
    val_sizes = pd.concat(all_val_sizes, ignore_index=True)
    val_metrics.to_csv(OUT_DIR / "stage2b_validation_metrics.csv", index=False)

    print("[5/8] profile drift for leading configs", flush=True)
    drift_rows: list[dict] = []
    for tr, k in LEADING.items():
        drift_rows.extend(_profile_drift(tr, k))
    drift_df = pd.DataFrame(drift_rows)
    drift_df.to_csv(OUT_DIR / "stage2b_discovery_validation_profile_drift.csv", index=False)

    print("[6/8] cluster size diagnostics", flush=True)
    size_full = _cluster_size_diag(inv, val_sizes)
    size_full.to_csv(OUT_DIR / "stage2b_cluster_size_diagnostics.csv", index=False)

    print("[7/8] validation cluster profiles (leading k, best seed)", flush=True)
    # For CORE_3 k=5 and CORE_6 k=4 best seed per k from Stage 2 selection.
    best_seed_path = ROOT / "reports" / "general_clustering" / "baselines" / "stage2_best_seed_per_k.json"
    best = json.loads(best_seed_path.read_text())
    prof_rows: list[dict] = []
    for tr, k in LEADING.items():
        cfg = MATRICES[tr]
        best_seed = int(best[tr][str(k)]) if str(k) in best[tr] else int(best[tr][k])
        val_lbl_full = pd.read_parquet(LABELS_DIR / f"{tr}_validation_labels.parquet")
        val_mat = pd.read_parquet(cfg["validation"])
        for kc in KEY_COLS:
            val_lbl_full[kc] = val_lbl_full[kc].astype(str)
            val_mat[kc] = val_mat[kc].astype(str)
        orig_feats = [f for f, _ in cfg["orig_features"]]
        master = pd.read_parquet(MASTER, columns=KEY_COLS + orig_feats)
        for kc in KEY_COLS:
            master[kc] = master[kc].astype(str)
        merged = val_lbl_full[KEY_COLS + [f"k{k}_seed{best_seed}"]].merge(master, on=KEY_COLS, how="left", validate="one_to_one")
        lab = merged[f"k{k}_seed{best_seed}"].to_numpy()
        for c in range(k):
            m = lab == c
            n_c = int(m.sum())
            row = {"track": tr, "k": k, "best_seed": best_seed, "cluster": c, "n": n_c, "share": n_c / len(lab) if len(lab) else 0.0}
            for f_orig in orig_feats:
                vals = merged.loc[m, f_orig].astype(float)
                row[f"{f_orig}_median"] = float(vals.median(skipna=True)) if n_c else float("nan")
                row[f"{f_orig}_p25"] = float(vals.quantile(0.25)) if n_c else float("nan")
                row[f"{f_orig}_p75"] = float(vals.quantile(0.75)) if n_c else float("nan")
            prof_rows.append(row)
        del val_lbl_full, val_mat, master, merged
        gc.collect()
    pd.DataFrame(prof_rows).to_csv(OUT_DIR / "stage2b_validation_cluster_profiles.csv", index=False)

    print("[8/8] artefact integrity", flush=True)
    integ = _artifact_integrity()
    integ.to_csv(OUT_DIR / "stage2b_artifact_integrity.csv", index=False)

    print(f"[stage2b] DONE in {time.perf_counter() - t0:.1f}s; outputs under {OUT_DIR}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
