"""Stage 2B — Figure suite.

Reads frozen CSVs from reports/general_clustering/baselines/stage2b/ and
produces reports/figures/general_clustering/stage2b/stage2b_*.png.
Matplotlib only; no seaborn.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
CSV = ROOT / "reports" / "general_clustering" / "baselines" / "stage2b"
FIG = ROOT / "reports" / "figures" / "general_clustering" / "stage2b"
FIG.mkdir(parents=True, exist_ok=True)

TRACKS = ["core3", "core6"]
K_VALUES = [2, 3, 4, 5, 6, 8, 10]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
LEADING = {"core3": 5, "core6": 4}
PALETTE = {"core3": "#1f4e79", "core6": "#c0392b"}


def _save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=150)
    plt.close(fig)


def disc_vs_val_stability() -> None:
    ds = pd.read_csv(CSV / "stage2b_discovery_stability.csv")
    vs = pd.read_csv(CSV / "stage2b_validation_stability.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, tr in zip(axes, TRACKS):
        d = ds[ds.track == tr].sort_values("k")
        v = vs[vs.track == tr].sort_values("k")
        ax.plot(d.k, d.mean_ari, "o-", color="#1f4e79", label="Discovery")
        ax.plot(v.k, v.mean_ari, "s--", color="#c0392b", label="Validation")
        ax.axhline(0.5, ls=":", color="gray", label="Project floor 0.50")
        ax.set_title(f"{tr.upper()}: pairwise ARI across 5 seeds")
        ax.set_xlabel("k")
        ax.set_xticks(K_VALUES)
        ax.set_ylim(-0.1, 1.0)
        ax.grid(True, alpha=0.3)
        ax.legend(loc="lower right", fontsize=8)
    axes[0].set_ylabel("Mean pairwise ARI")
    _save(fig, "stage2b_discovery_vs_validation_stability.png")


def ari_distribution() -> None:
    pd_detail = pd.read_csv(CSV / "stage2b_pairwise_ari_details.csv")
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), sharey=True)
    for i, split in enumerate(["discovery", "validation"]):
        for j, tr in enumerate(TRACKS):
            ax = axes[i, j]
            sub = pd_detail[(pd_detail.track == tr) & (pd_detail.split == split)]
            parts = []
            labels_ = []
            for k in K_VALUES:
                sub_k = sub[sub.k == k]["ari"].to_numpy()
                parts.append(sub_k)
                labels_.append(str(k))
            ax.boxplot(parts, labels=labels_, showmeans=True)
            ax.axhline(0.5, ls=":", color="gray")
            ax.set_title(f"{tr.upper()} / {split}: ARI distribution by k")
            ax.set_xlabel("k")
            ax.set_ylabel("Pairwise ARI")
            ax.grid(True, axis="y", alpha=0.3)
            ax.set_ylim(-0.1, 1.0)
    _save(fig, "stage2b_pairwise_ari_boxplots.png")


def cluster_size_compare() -> None:
    cs = pd.read_csv(CSV / "stage2b_cluster_size_diagnostics.csv")
    for tr, k in LEADING.items():
        sub = cs[(cs.track == tr) & (cs.k == k)].sort_values(["seed", "cluster"])
        fig, ax = plt.subplots(figsize=(8, 4.5))
        x = np.arange(len(sub))
        width = 0.4
        ax.bar(x - width/2, sub["discovery_share"] * 100, width, color="#1f4e79", label="Discovery %")
        ax.bar(x + width/2, sub["validation_share"] * 100, width, color="#c0392b", label="Validation %")
        ticks = [f"s{str(s)[-1]}·c{c}" for s, c in zip(sub["seed"], sub["cluster"])]
        ax.set_xticks(x)
        ax.set_xticklabels(ticks, rotation=90, fontsize=8)
        ax.set_ylabel("Cluster share (%)")
        ax.set_title(f"{tr.upper()} k={k}: cluster shares Discovery vs Validation (5 seeds × k clusters)")
        ax.legend(loc="upper right")
        ax.grid(True, axis="y", alpha=0.3)
        _save(fig, f"stage2b_{tr}_k{k}_cluster_shares_disc_val.png")


def centroid_distance_distribution() -> None:
    vm = pd.read_csv(CSV / "stage2b_validation_metrics.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=False)
    for ax, tr in zip(axes, TRACKS):
        sub = vm[vm.track == tr]
        parts = [sub[sub.k == k]["val_mean_centroid_distance"].to_numpy() for k in K_VALUES]
        ax.boxplot(parts, labels=[str(k) for k in K_VALUES])
        ax.set_title(f"{tr.upper()}: mean Validation centroid distance by k")
        ax.set_xlabel("k")
        ax.set_ylabel("Mean distance to assigned centroid (scaled units)")
        ax.grid(True, axis="y", alpha=0.3)
    _save(fig, "stage2b_validation_centroid_distance.png")


def margin_distribution() -> None:
    vm = pd.read_csv(CSV / "stage2b_validation_metrics.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=False)
    for ax, tr in zip(axes, TRACKS):
        sub = vm[vm.track == tr]
        parts = [sub[sub.k == k]["val_mean_assignment_margin"].to_numpy() for k in K_VALUES]
        ax.boxplot(parts, labels=[str(k) for k in K_VALUES])
        ax.set_title(f"{tr.upper()}: assignment margin (2nd − 1st) by k")
        ax.set_xlabel("k")
        ax.set_ylabel("Mean margin (scaled units)")
        ax.grid(True, axis="y", alpha=0.3)
    _save(fig, "stage2b_validation_assignment_margin.png")


def profile_drift_fig() -> None:
    d = pd.read_csv(CSV / "stage2b_discovery_validation_profile_drift.csv")
    for tr, k in LEADING.items():
        sub = d[(d.track == tr) & (d.k == k)]
        feats = sorted(sub["feature_original"].unique())
        fig, ax = plt.subplots(figsize=(max(7, len(feats) * 1.1), 4.5))
        x = np.arange(len(feats))
        seeds = sorted(sub["seed"].unique())
        width = 0.8 / len(seeds)
        for i, seed in enumerate(seeds):
            vals = []
            for f in feats:
                s = sub[(sub.seed == seed) & (sub.feature_original == f)]
                vals.append(float(s["smd_val_minus_disc_scaled"].abs().max()))
            ax.bar(x + i * width - 0.4 + width / 2, vals, width, label=f"seed {seed}")
        ax.set_xticks(x)
        ax.set_xticklabels([f.replace("_rs", "") for f in feats], rotation=30, ha="right")
        ax.set_ylabel("max |SMD| (Val − Disc, scaled) across k clusters")
        ax.set_title(f"{tr.upper()} k={k}: profile drift by feature × seed (lower is better; 0.1 = small)")
        ax.axhline(0.1, color="gray", ls=":", label="SMD 0.10 reference")
        ax.legend(loc="best", fontsize=7)
        ax.grid(True, axis="y", alpha=0.3)
        _save(fig, f"stage2b_{tr}_k{k}_profile_drift.png")


def convergence_summary() -> None:
    conv = pd.read_csv(CSV / "stage2b_convergence_diagnostics.csv")
    counts = conv.groupby(["track", "termination_reason"]).size().unstack(fill_value=0)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    x = np.arange(len(counts.index))
    bottom = np.zeros(len(counts.index))
    for col in counts.columns:
        ax.bar([str(i) for i in counts.index], counts[col], bottom=bottom, label=col)
        bottom = bottom + counts[col].values
    ax.set_title("Stage 2 termination reasons (70 runs)")
    ax.set_ylabel("Runs")
    ax.legend(loc="best", fontsize=8)
    ax.grid(True, axis="y", alpha=0.3)
    _save(fig, "stage2b_convergence_reasons.png")
    # Also plot iterations histogram
    fig2, axes2 = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for ax, tr in zip(axes2, TRACKS):
        sub = conv[conv.track == tr]["n_iter"].to_numpy()
        ax.hist(sub, bins=20, color=PALETTE[tr], edgecolor="black")
        ax.set_title(f"{tr.upper()}: n_iter at termination (patience={int(conv.iloc[0].get('max_no_improvement_config', 10))}, max_iter={int(conv.iloc[0].get('max_iter_config', 300))})")
        ax.set_xlabel("iterations")
        ax.grid(True, axis="y", alpha=0.3)
    _save(fig2, "stage2b_iterations_histogram.png")


def main() -> int:
    disc_vs_val_stability()
    ari_distribution()
    cluster_size_compare()
    centroid_distance_distribution()
    margin_distribution()
    profile_drift_fig()
    convergence_summary()
    print("[stage2b-figs] DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
