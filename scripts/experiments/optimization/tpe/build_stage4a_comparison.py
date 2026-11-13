"""Stage 4A — Build 4-way comparison (Stage 2 / PSO / GA / TPE) + GA search-vs-refinement decomposition.

Reads frozen artefacts from Stage 2, Stage 3, and the finalist refit CSVs.
Writes:
  reports/optimization/tpe/stage4a_four_way_comparison.csv
  reports/optimization/tpe/stage4a_ga_contribution.csv
  reports/figures/optimization/tpe/stage4a_*.png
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

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "src"))

from optimization.objective import compute_sse  # noqa: E402

REPORTS = ROOT / "reports" / "optimization" / "tpe"
FIG = ROOT / "reports" / "figures" / "optimization" / "tpe"
FIG.mkdir(parents=True, exist_ok=True)

LEADING = {"core3": 5, "core6": 4}
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
TRACKS = ["core3", "core6"]


def _load_core_matrices():
    out = {}
    for tr in TRACKS:
        disc = pd.read_parquet(ROOT / f"data/processed/general_clustering/matrices/{tr}_discovery.parquet")
        feats = [c for c in disc.columns if c.endswith("__scaled")]
        out[tr] = disc[feats].to_numpy(dtype=np.float64)
    return out


def ga_contribution() -> pd.DataFrame:
    """Separate GA search-stage contribution from refinement contribution.
    Uses Stage 3 artefacts (search_centroids.npy, refined_centroids.npy, config.json).
    """
    rows = []
    X = _load_core_matrices()
    for tr in TRACKS:
        for seed in SEEDS:
            for algo in ("ga", "pso"):
                rundir = ROOT / "models" / "optimized" / f"{algo}_{tr}_seed{seed}"
                cfg = json.loads((rundir / "config.json").read_text())
                search_centroids = np.load(rundir / "search_centroids.npy")
                refined_centroids = np.load(rundir / "refined_centroids.npy")
                search_full_sse = compute_sse(X[tr], search_centroids).sse
                refined_full_sse = cfg["refine_final_sse_full_disc"]
                rows.append({
                    "track": tr, "seed": seed, "algorithm": algo.upper(),
                    "search_sample_sse": cfg["search_best_sse"],
                    "search_full_disc_sse": float(search_full_sse),
                    "refined_full_disc_sse": float(refined_full_sse),
                    "refinement_delta_sse": float(search_full_sse - refined_full_sse),
                    "refinement_pct_of_full_disc_gap": (
                        float(search_full_sse - refined_full_sse) / float(search_full_sse) * 100
                    ) if search_full_sse > 0 else 0.0,
                })
    return pd.DataFrame(rows)


def four_way_comparison() -> pd.DataFrame:
    stage2 = pd.read_csv(ROOT / "reports/general_clustering/baselines/stage2_metrics_all_runs.csv")
    stage2_stab = pd.read_csv(ROOT / "reports/general_clustering/baselines/stage2_stability_per_k.csv")
    stage3_sum = pd.read_csv(ROOT / "reports/optimization/stage3_run_summary.csv")
    stage3_stab = pd.read_csv(ROOT / "reports/optimization/stage3_stability_per_algo_track.csv")
    tpe = pd.read_csv(REPORTS / "stage4a_finalist_runs.csv")
    tpe_stab = pd.read_csv(REPORTS / "stage4a_finalist_stability.csv")

    rows = []
    for tr in TRACKS:
        k = LEADING[tr]
        # Stage 2 baseline (mean over 5 seeds at the leading k)
        s2 = stage2[(stage2.track == tr) & (stage2.k == k)]
        s2_stab_disc = float(stage2_stab[(stage2_stab.track == tr) & (stage2_stab.k == k)].mean_pairwise_ari.iloc[0])
        rows.append({
            "track": tr, "k": k, "approach": "Stage2_MBKM",
            "disc_sse_mean": float(s2.inertia_discovery.mean()),
            "disc_sse_min": float(s2.inertia_discovery.min()),
            "val_sse_mean": float(np.nan),
            "val_silhouette_mean": float(s2.silhouette_validation.mean()),
            "val_db_mean": float(s2.davies_bouldin_validation.mean()),
            "val_ch_mean": float(s2.calinski_harabasz_validation.mean()),
            "val_min_cluster_mean": float(s2.min_cluster_size_validation.mean()),
            "disc_ari_mean": s2_stab_disc,
        })
        # Stage 3 PSO + GA
        for algo in ("PSO", "GA"):
            sub = stage3_sum[(stage3_sum.algorithm == algo) & (stage3_sum.track == tr)]
            sub_stab = stage3_stab[(stage3_stab.algorithm == algo) & (stage3_stab.track == tr) & (stage3_stab.split == "discovery")]
            rows.append({
                "track": tr, "k": k, "approach": f"Stage3_{algo}_refined",
                "disc_sse_mean": float(sub.refine_final_sse_full_disc.mean()),
                "disc_sse_min": float(sub.refine_final_sse_full_disc.min()),
                "val_sse_mean": float(sub.val_inertia.mean()),
                "val_silhouette_mean": float(sub.val_silhouette_sub15k_n1500.mean()),
                "val_db_mean": float(sub.val_davies_bouldin_sub15k.mean()),
                "val_ch_mean": float(sub.val_calinski_harabasz_full.mean()),
                "val_min_cluster_mean": float(sub.val_min_cluster_size.mean()),
                "disc_ari_mean": float(sub_stab.mean_ari.iloc[0]) if len(sub_stab) else float("nan"),
            })
        # Stage 4A TPE — rank-1 finalist, 5-seed mean
        tpe_r1 = tpe[(tpe.track == tr) & (tpe.finalist_rank == 1)]
        trial = int(tpe_r1.trial_number.iloc[0])
        stab_disc = tpe_stab[(tpe_stab.track == tr) & (tpe_stab.trial_number == trial) & (tpe_stab.split == "discovery")]
        rows.append({
            "track": tr, "k": k, "approach": "Stage4A_TPE_rank1",
            "disc_sse_mean": float(tpe_r1.disc_inertia_full.mean()),
            "disc_sse_min": float(tpe_r1.disc_inertia_full.min()),
            "val_sse_mean": float(tpe_r1.val_inertia.mean()),
            "val_silhouette_mean": float(tpe_r1.val_silhouette_sub15k_n1500.mean()),
            "val_db_mean": float(tpe_r1.val_davies_bouldin_sub15k.mean()),
            "val_ch_mean": float(tpe_r1.val_calinski_harabasz_full.mean()),
            "val_min_cluster_mean": float(tpe_r1.val_min_cluster_size.mean()),
            "disc_ari_mean": float(stab_disc.mean_ari.iloc[0]) if len(stab_disc) else float("nan"),
        })
        # Stage 4A TPE — rank-2 and rank-3 also
        for rank in (2, 3):
            tpe_r = tpe[(tpe.track == tr) & (tpe.finalist_rank == rank)]
            if len(tpe_r) == 0:
                continue
            trial = int(tpe_r.trial_number.iloc[0])
            stab_disc = tpe_stab[(tpe_stab.track == tr) & (tpe_stab.trial_number == trial) & (tpe_stab.split == "discovery")]
            rows.append({
                "track": tr, "k": k, "approach": f"Stage4A_TPE_rank{rank}",
                "disc_sse_mean": float(tpe_r.disc_inertia_full.mean()),
                "disc_sse_min": float(tpe_r.disc_inertia_full.min()),
                "val_sse_mean": float(tpe_r.val_inertia.mean()),
                "val_silhouette_mean": float(tpe_r.val_silhouette_sub15k_n1500.mean()),
                "val_db_mean": float(tpe_r.val_davies_bouldin_sub15k.mean()),
                "val_ch_mean": float(tpe_r.val_calinski_harabasz_full.mean()),
                "val_min_cluster_mean": float(tpe_r.val_min_cluster_size.mean()),
                "disc_ari_mean": float(stab_disc.mean_ari.iloc[0]) if len(stab_disc) else float("nan"),
            })
    return pd.DataFrame(rows)


def main() -> int:
    ga = ga_contribution()
    ga.to_csv(REPORTS / "stage4a_ga_contribution.csv", index=False)
    print("[contrib] GA search vs refinement summary:")
    print(ga.groupby(["track", "algorithm"]).agg(
        mean_search_full_disc_sse=("search_full_disc_sse", "mean"),
        mean_refined_full_disc_sse=("refined_full_disc_sse", "mean"),
        mean_refinement_delta=("refinement_delta_sse", "mean"),
        mean_refinement_pct=("refinement_pct_of_full_disc_gap", "mean"),
    ).round(2).to_string())

    cmp_df = four_way_comparison()
    cmp_df.to_csv(REPORTS / "stage4a_four_way_comparison.csv", index=False)

    # Figures
    # 1. Four-way bar: disc SSE per approach
    for tr in TRACKS:
        sub = cmp_df[cmp_df.track == tr].reset_index(drop=True)
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
        x = np.arange(len(sub))
        colors = ["#7f7f7f" if a == "Stage2_MBKM" else "#1f4e79" if "PSO" in a else "#2ca02c" if "GA" in a else "#c0392b" for a in sub.approach]
        axes[0].bar(x, sub.disc_sse_mean, color=colors)
        axes[0].set_xticks(x); axes[0].set_xticklabels(sub.approach, rotation=25, ha="right", fontsize=8)
        axes[0].set_ylabel("Discovery SSE (mean over seeds)")
        axes[0].set_title(f"{tr.upper()} — Discovery SSE by approach")
        axes[0].grid(True, axis="y", alpha=0.3)

        axes[1].bar(x, sub.val_silhouette_mean, color=colors)
        axes[1].set_xticks(x); axes[1].set_xticklabels(sub.approach, rotation=25, ha="right", fontsize=8)
        axes[1].set_ylabel("Validation silhouette (mean)")
        axes[1].set_title(f"{tr.upper()} — Validation silhouette by approach")
        axes[1].grid(True, axis="y", alpha=0.3)
        fig.tight_layout()
        fig.savefig(FIG / f"stage4a_four_way_{tr}.png", dpi=150)
        plt.close(fig)

    # 2. GA contribution figure
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=False)
    for ax, tr in zip(axes, TRACKS):
        sub = ga[ga.track == tr]
        parts = []
        lab = []
        for algo in ("PSO", "GA"):
            a = sub[sub.algorithm == algo]
            parts.append([float(a.search_full_disc_sse.mean()), float(a.refined_full_disc_sse.mean())])
            lab.append(algo)
        x = np.arange(2)
        w = 0.4
        ax.bar(x - w/2, [p[0] for p in parts], w, color="#8aa6c2", label="Search centroids on full Disc")
        ax.bar(x + w/2, [p[1] for p in parts], w, color="#1f4e79", label="Refined centroids on full Disc")
        ax.set_xticks(x); ax.set_xticklabels(lab)
        ax.set_title(f"{tr.upper()} — Search vs Refined SSE")
        ax.set_ylabel("Full-Discovery SSE (mean over seeds)")
        ax.grid(True, axis="y", alpha=0.3)
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "stage4a_search_vs_refinement.png", dpi=150)
    plt.close(fig)

    print("[comparison] DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
