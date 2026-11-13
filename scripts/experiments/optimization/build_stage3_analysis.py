"""Stage 3 — Build stability CSVs, cluster profiles, figures, and comparison
against the Stage 2 baseline. Reads frozen Stage 3 artefacts only.

Writes:
  reports/optimization/stage3_pairwise_ari.csv
  reports/optimization/stage3_stability_per_algo_track.csv
  reports/optimization/stage3_cluster_profiles.csv
  reports/optimization/stage3_baseline_comparison.csv
  reports/figures/optimization/stage3_*.png
"""
from __future__ import annotations

import gc
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.clustering import adjusted_rand_index, normalized_mutual_info  # noqa: E402

MODELS = ROOT / "models" / "optimized"
LABELS_STAGE2 = ROOT / "data" / "processed" / "general_clustering" / "baselines" / "stage2"
REPORTS = ROOT / "reports" / "optimization"
FIGS = ROOT / "reports" / "figures" / "optimization"
FIGS.mkdir(parents=True, exist_ok=True)
MASTER = ROOT / "data" / "processed" / "master_establishment.parquet"

ALGOS = ["pso", "ga"]
TRACKS = ["core3", "core6"]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
LEADING = {"core3": 5, "core6": 4}
KEY_COLS = ["fsu", "segno", "sss", "estno"]

TRACK_ORIG_FEATURES = {
    "core3": [
        ("receipts_component_sum_rs", "log1p"),
        ("employment_total_headcount", "log1p"),
        ("tenure_under_current_owner_at_location", "sqrt_nonneg"),
    ],
    "core6": [
        ("receipts_component_sum_rs", "log1p"),
        ("employment_total_headcount", "log1p"),
        ("tenure_under_current_owner_at_location", "sqrt_nonneg"),
        ("opex_total_rs", "log1p"),
        ("gross_value_added_market_rs", "signed_log1p"),
        ("fixed_assets_owned_market_value_rs", "log1p"),
    ],
}


def _load_run(algo: str, track: str, seed: int) -> dict:
    d = MODELS / f"{algo}_{track}_seed{seed}"
    return {
        "config": json.loads((d / "config.json").read_text()),
        "disc_labels": pd.read_parquet(d / "disc_labels.parquet"),
        "val_labels": pd.read_parquet(d / "val_labels.parquet"),
    }


def compute_stability() -> tuple[pd.DataFrame, pd.DataFrame]:
    pair_rows: list[dict] = []
    agg_rows: list[dict] = []
    for algo in ALGOS:
        for tr in TRACKS:
            k = LEADING[tr]
            # Collect disc + val labels per seed, aligned on keys
            disc_labels_by_seed: dict[int, np.ndarray] = {}
            val_labels_by_seed: dict[int, np.ndarray] = {}
            keys_disc = None
            keys_val = None
            for seed in SEEDS:
                run = _load_run(algo, tr, seed)
                dl = run["disc_labels"]
                vl = run["val_labels"]
                if keys_disc is None:
                    keys_disc = dl[KEY_COLS].astype(str).reset_index(drop=True)
                    keys_val = vl[KEY_COLS].astype(str).reset_index(drop=True)
                # Ensure keys match
                assert dl[KEY_COLS].astype(str).equals(keys_disc), f"{algo}/{tr}/{seed}: disc keys mismatch"
                disc_labels_by_seed[seed] = dl["label"].to_numpy()
                val_labels_by_seed[seed] = vl["label"].to_numpy()

            for split, by in (("discovery", disc_labels_by_seed), ("validation", val_labels_by_seed)):
                aris, nmis = [], []
                for i in range(len(SEEDS)):
                    for j in range(i + 1, len(SEEDS)):
                        a = by[SEEDS[i]]
                        b = by[SEEDS[j]]
                        ari = adjusted_rand_index(a, b)
                        nmi = normalized_mutual_info(a, b)
                        aris.append(ari)
                        nmis.append(nmi)
                        pair_rows.append({
                            "algorithm": algo.upper(), "track": tr, "split": split, "k": k,
                            "seed_i": SEEDS[i], "seed_j": SEEDS[j],
                            "ari": ari, "nmi": nmi,
                        })
                agg_rows.append({
                    "algorithm": algo.upper(), "track": tr, "split": split, "k": k,
                    "n_pairs": len(aris),
                    "mean_ari": float(np.mean(aris)),
                    "median_ari": float(np.median(aris)),
                    "min_ari": float(np.min(aris)),
                    "max_ari": float(np.max(aris)),
                    "std_ari": float(np.std(aris, ddof=1)),
                    "mean_nmi": float(np.mean(nmis)),
                })
    return pd.DataFrame(pair_rows), pd.DataFrame(agg_rows)


def baseline_comparison() -> pd.DataFrame:
    # Stage 2 baseline metrics are in reports/general_clustering/baselines/stage2_metrics_all_runs.csv
    stage2 = pd.read_csv(ROOT / "reports/general_clustering/baselines/stage2_metrics_all_runs.csv")
    rows: list[dict] = []
    for algo in ALGOS:
        for tr in TRACKS:
            k = LEADING[tr]
            s2_sub = stage2[(stage2.track == tr) & (stage2.k == k)]
            s2_disc_mean = float(s2_sub["inertia_discovery"].mean())
            s2_val_sil_mean = float(s2_sub["silhouette_validation"].mean())
            s2_val_db_mean = float(s2_sub["davies_bouldin_validation"].mean())
            s2_val_ch_mean = float(s2_sub["calinski_harabasz_validation"].mean())
            # Stage 3 sums
            s3 = pd.DataFrame([_load_run(algo, tr, s)["config"] for s in SEEDS])
            rows.append({
                "algorithm": algo.upper(), "track": tr, "k": k,
                "s2_disc_inertia_mean": s2_disc_mean,
                "s2_disc_inertia_min": float(s2_sub["inertia_discovery"].min()),
                "s2_val_silhouette_mean": s2_val_sil_mean,
                "s2_val_db_mean": s2_val_db_mean,
                "s2_val_ch_mean": s2_val_ch_mean,
                "s3_disc_sse_mean": float(s3["refine_final_sse_full_disc"].mean()),
                "s3_disc_sse_min": float(s3["refine_final_sse_full_disc"].min()),
                "s3_val_sse_mean": float(s3["val_inertia"].mean()),
                "s3_val_silhouette_mean": float(s3["val_silhouette_sub15k_n1500"].mean()),
                "s3_val_db_mean": float(s3["val_davies_bouldin_sub15k"].mean()),
                "s3_val_ch_mean": float(s3["val_calinski_harabasz_full"].mean()),
                "disc_sse_improvement_vs_s2mean_pct": (s2_disc_mean - float(s3["refine_final_sse_full_disc"].mean())) / s2_disc_mean * 100,
                "disc_sse_improvement_vs_s2min_pct": (float(s2_sub["inertia_discovery"].min()) - float(s3["refine_final_sse_full_disc"].min())) / float(s2_sub["inertia_discovery"].min()) * 100,
                "val_sil_change": float(s3["val_silhouette_sub15k_n1500"].mean()) - s2_val_sil_mean,
                "val_db_change": float(s3["val_davies_bouldin_sub15k"].mean()) - s2_val_db_mean,
                "val_ch_change": float(s3["val_calinski_harabasz_full"].mean()) - s2_val_ch_mean,
            })
    return pd.DataFrame(rows)


def cluster_profiles() -> pd.DataFrame:
    """Original-unit profiles for every run's refined centroids."""
    rows: list[dict] = []
    for tr in TRACKS:
        feats = [f for f, _ in TRACK_ORIG_FEATURES[tr]]
        master = pd.read_parquet(MASTER, columns=KEY_COLS + feats)
        for kc in KEY_COLS:
            master[kc] = master[kc].astype(str)
        for algo in ALGOS:
            k = LEADING[tr]
            for seed in SEEDS:
                run = _load_run(algo, tr, seed)
                lbl = run["disc_labels"].copy()
                for kc in KEY_COLS:
                    lbl[kc] = lbl[kc].astype(str)
                merged = lbl.merge(master, on=KEY_COLS, how="left", validate="one_to_one")
                n_total = len(merged)
                for c in range(k):
                    m = merged["label"] == c
                    n_c = int(m.sum())
                    row = {
                        "algorithm": algo.upper(), "track": tr, "k": k, "seed": seed,
                        "cluster": c, "n": n_c,
                        "share": n_c / n_total if n_total else 0.0,
                    }
                    for f in feats:
                        vals = merged.loc[m, f].astype(float)
                        row[f + "_median"] = float(vals.median(skipna=True)) if n_c else float("nan")
                        row[f + "_p25"] = float(vals.quantile(0.25)) if n_c else float("nan")
                        row[f + "_p75"] = float(vals.quantile(0.75)) if n_c else float("nan")
                    rows.append(row)
        del master
        gc.collect()
    return pd.DataFrame(rows)


def make_figures(stab_agg: pd.DataFrame, baseline: pd.DataFrame) -> None:
    # Figure 1: stability per algo × track, disc + val
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True)
    labels = []
    disc_means = []
    val_means = []
    disc_err = []
    val_err = []
    for algo in ALGOS:
        for tr in TRACKS:
            labels.append(f"{algo.upper()}\n{tr} k={LEADING[tr]}")
            d = stab_agg[(stab_agg.algorithm == algo.upper()) & (stab_agg.track == tr) & (stab_agg.split == "discovery")].iloc[0]
            v = stab_agg[(stab_agg.algorithm == algo.upper()) & (stab_agg.track == tr) & (stab_agg.split == "validation")].iloc[0]
            disc_means.append(float(d.mean_ari)); val_means.append(float(v.mean_ari))
            disc_err.append([float(d.mean_ari - d.min_ari), float(d.max_ari - d.mean_ari)])
            val_err.append([float(v.mean_ari - v.min_ari), float(v.max_ari - v.mean_ari)])
    x = np.arange(len(labels))
    w = 0.4
    axes[0].bar(x - w/2, disc_means, w, color="#1f4e79", label="Discovery")
    axes[0].bar(x + w/2, val_means, w, color="#c0392b", label="Validation")
    axes[0].set_xticks(x); axes[0].set_xticklabels(labels, rotation=0, fontsize=8)
    axes[0].set_ylabel("Mean pairwise ARI (10 pairs)")
    axes[0].set_title("Stage 3 — stability")
    axes[0].axhline(0.5, ls=":", color="gray")
    axes[0].legend()
    axes[0].grid(True, axis="y", alpha=0.3)

    # Right panel: baseline vs Stage 3 Discovery SSE change
    s3_label, s3_imp = [], []
    for _, r in baseline.iterrows():
        s3_label.append(f"{r.algorithm}\n{r.track} k={int(r.k)}")
        s3_imp.append(float(r.disc_sse_improvement_vs_s2mean_pct))
    axes[1].bar(np.arange(len(s3_imp)), s3_imp, color=["#2ca02c" if v > 0 else "#c0392b" for v in s3_imp])
    axes[1].set_xticks(np.arange(len(s3_label)))
    axes[1].set_xticklabels(s3_label, rotation=0, fontsize=8)
    axes[1].set_ylabel("Disc SSE improvement vs Stage 2 mean (%)")
    axes[1].set_title("Stage 3 — Discovery SSE vs Stage 2 baseline")
    axes[1].axhline(0, color="black", lw=0.6)
    axes[1].grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGS / "stage3_stability_and_disc_improvement.png", dpi=150)
    plt.close(fig)

    # Figure 2: per-algo search history for CORE_3 (5 seeds overlaid)
    for tr in TRACKS:
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
        for ax, algo in zip(axes, ALGOS):
            for seed in SEEDS:
                h = pd.read_csv(MODELS / f"{algo}_{tr}_seed{seed}" / "search_history.csv")
                ax.plot(h["iteration"], h["best_so_far_sse"], label=f"seed {seed}", alpha=0.7)
            ax.set_title(f"{algo.upper()} — {tr} k={LEADING[tr]} search history (sample)")
            ax.set_xlabel("iteration")
            ax.set_ylabel("best-so-far SSE (sample)")
            ax.grid(True, alpha=0.3)
            ax.legend(loc="best", fontsize=7)
        fig.tight_layout()
        fig.savefig(FIGS / f"stage3_search_history_{tr}.png", dpi=150)
        plt.close(fig)

    # Figure 3: Validation objective comparison (box per algo × track)
    rows = []
    for algo in ALGOS:
        for tr in TRACKS:
            for seed in SEEDS:
                cfg = json.loads((MODELS / f"{algo}_{tr}_seed{seed}" / "config.json").read_text())
                rows.append({"algorithm": algo.upper(), "track": tr, "val_inertia": cfg["val_inertia"],
                             "val_sil": cfg["val_silhouette_sub15k_n1500"],
                             "val_db": cfg["val_davies_bouldin_sub15k"],
                             "val_ch": cfg["val_calinski_harabasz_full"],
                             "val_min_cluster": cfg["val_min_cluster_size"],
                             "disc_sse": cfg["refine_final_sse_full_disc"]})
    df = pd.DataFrame(rows)
    fig, axes = plt.subplots(1, 4, figsize=(15, 4.0), sharey=False)
    for ax, (metric, title) in zip(axes, [("val_sil", "Val silhouette"), ("val_db", "Val Davies-Bouldin"),
                                            ("val_ch", "Val Calinski-Harabasz"), ("val_min_cluster", "Val min cluster")]):
        data, lab = [], []
        for algo in ALGOS:
            for tr in TRACKS:
                data.append(df[(df.algorithm == algo.upper()) & (df.track == tr)][metric].to_numpy())
                lab.append(f"{algo.upper()}\n{tr}")
        ax.boxplot(data, tick_labels=lab)
        ax.set_title(title)
        ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGS / "stage3_validation_metric_boxes.png", dpi=150)
    plt.close(fig)


def main() -> int:
    print("[stage3-analysis] stability + pairwise", flush=True)
    pair_df, agg_df = compute_stability()
    pair_df.to_csv(REPORTS / "stage3_pairwise_ari.csv", index=False)
    agg_df.to_csv(REPORTS / "stage3_stability_per_algo_track.csv", index=False)

    print("[stage3-analysis] baseline comparison", flush=True)
    bc = baseline_comparison()
    bc.to_csv(REPORTS / "stage3_baseline_comparison.csv", index=False)

    print("[stage3-analysis] cluster profiles", flush=True)
    prof = cluster_profiles()
    prof.to_csv(REPORTS / "stage3_cluster_profiles.csv", index=False)

    print("[stage3-analysis] figures", flush=True)
    make_figures(agg_df, bc)

    print("[stage3-analysis] DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
