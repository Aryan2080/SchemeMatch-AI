"""Stage 2 — Cluster profiles (original-scale) and figure suite.

Run AFTER run_stage2_mbkm_baseline.py completes. Reads the saved labels and
produces: per-k original-scale cluster profiles, Discovery-vs-Validation
consistency, elbow / silhouette / DB / CH plots, stability bar charts, and
cluster size / profile plots for selected k values.

Matplotlib only (no seaborn). No sklearn.
"""
from __future__ import annotations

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

from schememmatch.clustering import adjusted_rand_index  # noqa: E402

KEY_COLS = ["fsu", "segno", "sss", "estno"]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
K_VALUES = [2, 3, 4, 5, 6, 8, 10]
PROFILE_KS = [3, 4, 5]  # k values for which we produce detailed cluster profiles

CORE3_ORIG_FEATURES = [
    ("receipts_component_sum_rs", "log1p"),
    ("employment_total_headcount", "log1p"),
    ("tenure_under_current_owner_at_location", "sqrt_nonneg"),
]
CORE6_ORIG_FEATURES = CORE3_ORIG_FEATURES + [
    ("opex_total_rs", "log1p"),
    ("gross_value_added_market_rs", "signed_log1p"),
    ("fixed_assets_owned_market_value_rs", "log1p"),
]

LABELS_DIR = ROOT / "data" / "processed" / "general_clustering" / "baselines" / "stage2"
MODELS_DIR = ROOT / "models" / "baselines" / "stage2"
REPORTS_DIR = ROOT / "reports" / "general_clustering" / "baselines"
FIGS_DIR = ROOT / "reports" / "figures" / "stage2"
MASTER = ROOT / "data" / "processed" / "master_establishment.parquet"


def _best_seed_per_k(metrics_df: pd.DataFrame, track: str) -> dict[int, int]:
    """Lowest-inertia seed per k on Discovery."""
    sub = metrics_df[metrics_df.track == track]
    best: dict[int, int] = {}
    for k in K_VALUES:
        rows = sub[sub.k == k]
        if rows.empty:
            continue
        idx = rows["inertia_discovery"].astype(float).idxmin()
        best[k] = int(rows.loc[idx, "seed"])
    return best


def _load_master_features(track: str, keys_df: pd.DataFrame) -> pd.DataFrame:
    """Join label keys back to master establishment table for original-scale features.

    Streams only the required columns; does not touch Holdout rows."""
    feats = [f for f, _ in (CORE6_ORIG_FEATURES if track == "core6" else CORE3_ORIG_FEATURES)]
    cols = KEY_COLS + feats + ["mlt"]
    master = pd.read_parquet(MASTER, columns=cols)
    for k in KEY_COLS:
        master[k] = master[k].astype(str)
        keys_df[k] = keys_df[k].astype(str)
    merged = keys_df.merge(master, on=KEY_COLS, how="left", validate="one_to_one")
    return merged


def _profile_table(df_with_feats: pd.DataFrame, labels: np.ndarray, feats: list[str]) -> pd.DataFrame:
    rows = []
    uniq = np.unique(labels)
    n = len(labels)
    for c in uniq:
        m = labels == c
        n_c = int(m.sum())
        row = {"cluster": int(c), "n": n_c, "share": n_c / n}
        for f in feats:
            vals = df_with_feats.loc[m, f].astype(float)
            row[f + "_median"] = float(vals.median(skipna=True))
            row[f + "_p25"] = float(vals.quantile(0.25))
            row[f + "_p75"] = float(vals.quantile(0.75))
            row[f + "_nan_rate"] = float(vals.isna().mean())
        rows.append(row)
    return pd.DataFrame(rows).sort_values("cluster").reset_index(drop=True)


def _dv_consistency(disc_labels: pd.DataFrame, val_labels: pd.DataFrame) -> pd.DataFrame:
    """Compare Discovery vs Validation cluster distributions per run (chi-square-ish ratio)."""
    rows = []
    cols = [c for c in disc_labels.columns if c.startswith("k")]
    for c in cols:
        k = int(c.split("_")[0][1:])
        seed = int(c.split("_seed")[1])
        d = disc_labels[c].value_counts(normalize=True).sort_index()
        v = val_labels[c].value_counts(normalize=True).sort_index()
        d, v = d.align(v, fill_value=0.0)
        tvd = float(0.5 * np.abs(d.values - v.values).sum())
        rows.append({"k": k, "seed": seed, "total_variation_distance_disc_val": tvd})
    return pd.DataFrame(rows).sort_values(["k", "seed"]).reset_index(drop=True)


def _plot_metric_vs_k(metrics_df: pd.DataFrame, track: str, col: str, ylabel: str, out: Path):
    sub = metrics_df[metrics_df.track == track].copy()
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    mean = sub.groupby("k")[col].mean()
    std = sub.groupby("k")[col].std(ddof=1)
    ax.errorbar(mean.index, mean.values, yerr=std.values, fmt="o-", capsize=3, color="#1f4e79")
    for s in SEEDS:
        s_sub = sub[sub.seed == s].sort_values("k")
        ax.scatter(s_sub.k, s_sub[col], alpha=0.35, s=14, color="#8aa6c2")
    ax.set_xlabel("k")
    ax.set_ylabel(ylabel)
    ax.set_title(f"{track.upper()}: {ylabel} vs k (5 seeds)")
    ax.set_xticks(K_VALUES)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def _plot_stability(stability_df: pd.DataFrame, track: str, out: Path):
    sub = stability_df[stability_df.track == track].sort_values("k")
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    ax.errorbar(
        sub.k,
        sub.mean_pairwise_ari,
        yerr=[sub.mean_pairwise_ari - sub.min_pairwise_ari, sub.max_pairwise_ari - sub.mean_pairwise_ari],
        fmt="o-",
        capsize=3,
        color="#1f4e79",
        label="Mean (min-max)",
    )
    ax.axhline(0.5, color="gray", ls="--", alpha=0.6, label="Weak stability 0.50")
    ax.axhline(0.7, color="green", ls="--", alpha=0.6, label="Strong stability 0.70")
    ax.set_xlabel("k")
    ax.set_ylabel("Pairwise ARI across 5 seeds")
    ax.set_title(f"{track.upper()} MBKM stability vs k")
    ax.set_xticks(K_VALUES)
    ax.set_ylim(0, 1.05)
    ax.legend(loc="best")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def _plot_cluster_sizes(sizes: dict, track: str, k: int, seed: int, out: Path):
    labels = list(sizes.keys())
    counts = list(sizes.values())
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    ax.bar([str(x) for x in labels], counts, color="#1f4e79")
    for i, c in enumerate(counts):
        ax.text(i, c, f"{c:,}", ha="center", va="bottom", fontsize=9)
    ax.set_xlabel("Cluster")
    ax.set_ylabel("Discovery n")
    ax.set_title(f"{track.upper()} k={k} seed={seed}: cluster sizes (Discovery)")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def _plot_profile(profile_df: pd.DataFrame, feats: list[str], track: str, k: int, out: Path):
    fig, ax = plt.subplots(figsize=(max(7.0, len(feats) * 1.1), 4.2))
    x = np.arange(len(feats))
    width = 0.8 / len(profile_df)
    palette = ["#1f4e79", "#e67e22", "#2ca02c", "#9b59b6", "#17becf", "#c0392b", "#f1c40f", "#7f7f7f"]
    for i, (_, r) in enumerate(profile_df.iterrows()):
        vals = [float(r[f + "_median"]) for f in feats]
        ax.bar(x + i * width - 0.4 + width / 2, vals, width, label=f"C{int(r.cluster)} (n={int(r.n):,})", color=palette[i % len(palette)])
    ax.set_xticks(x)
    ax.set_xticklabels([f.replace("_rs", "").replace("_", " ") for f in feats], rotation=30, ha="right")
    ax.set_ylabel("Median (original units)")
    ax.set_title(f"{track.upper()} k={k}: cluster medians (Discovery, best seed)")
    ax.legend(loc="best", fontsize=8)
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def _plot_dv_consistency(dv_core3: pd.DataFrame, dv_core6: pd.DataFrame, out: Path):
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2), sharey=True)
    for ax, df, ttl in zip(axes, [dv_core3, dv_core6], ["CORE_3", "CORE_6"]):
        for seed in SEEDS:
            sub = df[df.seed == seed].sort_values("k")
            ax.plot(sub.k, sub.total_variation_distance_disc_val, "o-", alpha=0.55, label=f"seed {seed}")
        ax.set_xlabel("k")
        ax.set_title(f"{ttl}: TVD(Discovery, Validation) by k")
        ax.set_xticks(K_VALUES)
        ax.grid(True, alpha=0.3)
    axes[0].set_ylabel("Total variation distance (0=identical shares)")
    axes[1].legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def main() -> int:
    FIGS_DIR.mkdir(parents=True, exist_ok=True)
    metrics = pd.read_csv(REPORTS_DIR / "stage2_metrics_all_runs.csv")
    stability = pd.read_csv(REPORTS_DIR / "stage2_stability_per_k.csv")

    best_seeds = {t: _best_seed_per_k(metrics, t) for t in ["core3", "core6"]}
    Path(REPORTS_DIR / "stage2_best_seed_per_k.json").write_text(
        json.dumps(best_seeds, indent=2)
    )

    print("[profiles] building cluster profiles ...", flush=True)
    for track in ["core3", "core6"]:
        feats = [f for f, _ in (CORE6_ORIG_FEATURES if track == "core6" else CORE3_ORIG_FEATURES)]
        disc_labels = pd.read_parquet(LABELS_DIR / f"{track}_discovery_labels.parquet")
        val_labels = pd.read_parquet(LABELS_DIR / f"{track}_validation_labels.parquet")

        dv_df = _dv_consistency(disc_labels, val_labels)
        dv_df.to_csv(REPORTS_DIR / f"stage2_disc_val_consistency_{track}.csv", index=False)

        disc_master = _load_master_features(track, disc_labels[KEY_COLS].copy())

        for k in PROFILE_KS:
            seed = best_seeds[track].get(k)
            if seed is None:
                continue
            col = f"k{k}_seed{seed}"
            labs = disc_labels[col].to_numpy()
            prof = _profile_table(disc_master, labs, feats)
            prof.insert(0, "track", track)
            prof.insert(1, "k", k)
            prof.insert(2, "seed_best", seed)
            prof.to_csv(
                REPORTS_DIR / f"stage2_cluster_profiles_{track}_k{k}.csv", index=False
            )
            # Sizes figure uses saved metrics
            with open(MODELS_DIR / track / f"k{k}_seed{seed}" / "metrics.json") as h:
                m = json.load(h)
            _plot_cluster_sizes(
                m["cluster_sizes_discovery"], track, k, seed,
                FIGS_DIR / f"stage2_{track}_cluster_sizes_k{k}.png",
            )
            _plot_profile(
                prof, feats, track, k,
                FIGS_DIR / f"stage2_{track}_profile_medians_k{k}.png",
            )

    print("[figures] metric curves ...", flush=True)
    for track in ["core3", "core6"]:
        _plot_metric_vs_k(metrics, track, "inertia_discovery", "Inertia (Discovery)",
                          FIGS_DIR / f"stage2_{track}_inertia_vs_k.png")
        _plot_metric_vs_k(metrics, track, "silhouette_discovery", "Silhouette (Discovery)",
                          FIGS_DIR / f"stage2_{track}_silhouette_vs_k.png")
        _plot_metric_vs_k(metrics, track, "davies_bouldin_discovery", "Davies-Bouldin (Discovery, lower=better)",
                          FIGS_DIR / f"stage2_{track}_db_vs_k.png")
        _plot_metric_vs_k(metrics, track, "calinski_harabasz_discovery", "Calinski-Harabasz (Discovery, higher=better)",
                          FIGS_DIR / f"stage2_{track}_ch_vs_k.png")
        _plot_stability(stability, track, FIGS_DIR / f"stage2_{track}_stability_vs_k.png")

    dv3 = pd.read_csv(REPORTS_DIR / "stage2_disc_val_consistency_core3.csv")
    dv6 = pd.read_csv(REPORTS_DIR / "stage2_disc_val_consistency_core6.csv")
    _plot_dv_consistency(dv3, dv6, FIGS_DIR / "stage2_disc_val_consistency.png")

    print("[profiles+figures] DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
