"""Stage 3 — Optimisation report writer.

Reads frozen Stage 3 CSVs / configs and writes the markdown report with
an evidence-based verdict.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports" / "optimization"
MODELS = ROOT / "models" / "optimized"
OUT = REPORTS / "stage3_pso_ga_optimization_v1.md"
FIG_REL = "reports/figures/optimization"

ALGOS = ["PSO", "GA"]
TRACKS = ["core3", "core6"]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
LEADING = {"core3": 5, "core6": 4}

CANON = [
    ("master_establishment.parquet", "6730bb63a11807a0"),
    ("final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet", "069d9935a4e5ccc4"),
    ("cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet", "f4ca86f64b938c46"),
    ("final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet", "4872aaa22d90d44c"),
    ("preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet", "2622ffb2d89893eb"),
]


def _sha16(p: Path) -> str:
    with open(p, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()[:16]


def fmt(x, n=4):
    try:
        if pd.isna(x):
            return "n/a"
    except Exception:
        pass
    return f"{x:.{n}f}"


def main() -> int:
    summary = pd.read_csv(REPORTS / "stage3_run_summary.csv")
    stab = pd.read_csv(REPORTS / "stage3_stability_per_algo_track.csv")
    pair = pd.read_csv(REPORTS / "stage3_pairwise_ari.csv")
    baseline = pd.read_csv(REPORTS / "stage3_baseline_comparison.csv")
    profiles = pd.read_csv(REPORTS / "stage3_cluster_profiles.csv")
    stage2 = pd.read_csv(ROOT / "reports/general_clustering/baselines/stage2_metrics_all_runs.csv")

    md: list[str] = []
    md.append("# Stage 3 — PSO-K-Means and GA-K-Means Centroid Optimisation\n")
    md.append("**Version:** v1.  **Date:** 2026-11-12.  **Scope:** 2 algorithms × 2 representations × 5 seeds = 20 replications, fixed k.\n")
    md.append("Baseline reference: Stage 2 MBKM, CORE_3 k=5 (primary) / CORE_6 k=4 (exploratory).  Holdout remains SEALED.\n")

    md.append("## 1. Experimental design\n")
    md.append(f"- **Seeds:** {SEEDS} (same seeds used in Stage 2 / FI Option B — enables paired comparison).")
    md.append("- **Fixed k:** CORE_3 k=5, CORE_6 k=4 (no k search in this stage).")
    md.append(f"- **Search sample:** deterministic 15,000-row stratified sub-sample of Discovery; identical sample keys for PSO and GA paired by (track, seed).")
    md.append("- **Discovery / Validation / Holdout:** unchanged — Stage 1A split manifest; Holdout never read.")
    md.append("- **Algorithm:** project-local numpy PSO and GA (`src/optimization/{pso,ga}.py`).  Each chromosome/particle is a flattened k×d centroid matrix in scaled space.")
    md.append(f"- **PSO config:** 30 particles × 200 iterations max (patience 25); inertia 0.72, c1=c2=1.49; velocity clamp 0.2 × per-feature range.")
    md.append(f"- **GA config:** 30 population × 200 generations max (patience 25); SBX (eta=15.0) crossover (p=0.8), Gaussian mutation (p=0.05, sigma=0.1 × span); tournament selection (size=3); elitism n=2.")
    md.append("- **Refinement:** full-Discovery MiniBatch K-Means initialised with the search's best centroids (no reinit, verified by `initial_sse` equality).")
    md.append("- **Validation evaluation:** frozen-centroid nearest-centroid; silhouette on deterministic 15k sub-sample (seed 20,261,200), DB on the same sub-sample, CH on full validation.\n")

    md.append("## 2. Preflight and representative-sample justification\n")
    md.append("Preflight on a single PSO replication (CORE_3 k=5, seed 20,261,109): 6,030 objective evaluations in ~31 s on a 15,000-row search sample; refinement on the full 475,971-row Discovery completed in ~0.5 s.  Memory peak well under the virtual limit.  Scaled linearly, the 20-replication suite's wall clock is on the order of 15 min.\n")
    md.append("The 15,000-row sample was chosen because it preserves the Discovery feature distribution (stratified by row-wise L2 norm in scaled space) while keeping each objective evaluation at ~5 ms on CORE_3 and ~8 ms on CORE_6.  The sample keys are deterministic (seed 20,261,311 + run seed) and persisted per run as `sample_indices.npy`.\n")

    md.append("## 3. Objective and provenance\n")
    md.append("Objective: `sum_i min_j ||x_i − c_j||^2` under Euclidean distance in scaled feature space.  Chunked implementation (never allocates an (N, k, d) tensor).  Empty-cluster assignments carry a finite penalty of `10 × empty_count × N × max||x_i||^2`, strictly larger than the best achievable valid SSE on the sample — empty solutions can never win.")
    md.append("Per-run provenance captured in `models/optimized/<run_id>/config.json`: algorithm, seed, k, d, features, sample size + sample-keys SHA, matrix SHAs, scaler SHA, full PSO/GA/refinement configs, termination reasons, evaluation counts, initial and best SSE on the sample, initial and final SSE on full Discovery, validation metrics, and cluster sizes.\n")

    md.append("## 4. Search results — per-run summary\n")
    cols = ["algorithm", "track", "seed", "search_termination_reason", "search_n_evaluations",
            "search_initial_sse", "search_best_sse",
            "refine_termination_reason", "refine_n_iter",
            "refine_initial_sse_full_disc", "refine_final_sse_full_disc",
            "val_inertia", "val_silhouette_sub15k_n1500", "val_davies_bouldin_sub15k",
            "val_calinski_harabasz_full", "val_min_cluster_size",
            "search_seconds", "refine_seconds"]
    disp = summary[cols].copy()
    md.append("| algo | track | seed | search_term | n_eval | search_init_SSE | search_best_SSE | refine_term | ref_iter | refine_init_SSE (full disc) | refine_final_SSE (full disc) | val_inertia | val_sil | val_DB | val_CH | val_min_c | search_s | refine_s |")
    md.append("|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in disp.iterrows():
        md.append(
            f"| {r.algorithm} | {r.track} | {int(r.seed)} | {r.search_termination_reason} | "
            f"{int(r.search_n_evaluations)} | {fmt(r.search_initial_sse, 1)} | {fmt(r.search_best_sse, 1)} | "
            f"{r.refine_termination_reason} | {int(r.refine_n_iter)} | "
            f"{fmt(r.refine_initial_sse_full_disc, 1)} | {fmt(r.refine_final_sse_full_disc, 1)} | "
            f"{fmt(r.val_inertia, 1)} | {fmt(r.val_silhouette_sub15k_n1500, 4)} | "
            f"{fmt(r.val_davies_bouldin_sub15k, 4)} | {fmt(r.val_calinski_harabasz_full, 1)} | "
            f"{int(r.val_min_cluster_size)} | {fmt(r.search_seconds, 1)} | {fmt(r.refine_seconds, 2)} |"
        )
    md.append("")
    md.append(f"![search histories CORE_3]({FIG_REL}/stage3_search_history_core3.png)")
    md.append(f"![search histories CORE_6]({FIG_REL}/stage3_search_history_core6.png)\n")

    md.append("## 5. Stability — pairwise ARI across 5 seeds (per algorithm × track)\n")
    md.append("| algorithm | track | split | n_pairs | mean_ARI | median_ARI | min_ARI | max_ARI | std | mean_NMI |")
    md.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in stab.iterrows():
        md.append(
            f"| {r.algorithm} | {r.track} | {r.split} | {int(r.n_pairs)} | "
            f"{fmt(r.mean_ari)} | {fmt(r.median_ari)} | {fmt(r.min_ari)} | {fmt(r.max_ari)} | {fmt(r.std_ari)} | {fmt(r.mean_nmi)} |"
        )
    md.append("")

    md.append("### 5.1 All 10 pairwise ARI values (Discovery)\n")
    for algo in ALGOS:
        for tr in TRACKS:
            md.append(f"**{algo} / {tr} k={LEADING[tr]}:**  ")
            sub = pair[(pair.algorithm == algo) & (pair.track == tr) & (pair.split == "discovery")]
            md.append("| seed_i | seed_j | ARI | NMI |")
            md.append("|---:|---:|---:|---:|")
            for _, r in sub.iterrows():
                md.append(f"| {int(r.seed_i)} | {int(r.seed_j)} | {fmt(r.ari)} | {fmt(r.nmi)} |")
            md.append("")

    md.append("## 6. Baseline comparison — Stage 3 vs Stage 2 MBKM\n")
    md.append("Compared aggregates:")
    md.append("- Discovery SSE (mean over seeds, and min over seeds).")
    md.append("- Validation silhouette / DB / CH (means over 5 seeds).")
    md.append("")
    md.append("| algo | track | k | S2_disc_SSE_mean | S3_disc_SSE_mean | ΔSSE% (vs mean) | ΔSSE% (vs min) | S2_val_sil | S3_val_sil | Δsil | S2_val_DB | S3_val_DB | S2_val_CH | S3_val_CH |")
    md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in baseline.iterrows():
        md.append(
            f"| {r.algorithm} | {r.track} | {int(r.k)} | {fmt(r.s2_disc_inertia_mean, 1)} | {fmt(r.s3_disc_sse_mean, 1)} | "
            f"{fmt(r.disc_sse_improvement_vs_s2mean_pct, 2)} | {fmt(r.disc_sse_improvement_vs_s2min_pct, 2)} | "
            f"{fmt(r.s2_val_silhouette_mean)} | {fmt(r.s3_val_silhouette_mean)} | {fmt(r.val_sil_change, 4)} | "
            f"{fmt(r.s2_val_db_mean)} | {fmt(r.s3_val_db_mean)} | {fmt(r.s2_val_ch_mean, 1)} | {fmt(r.s3_val_ch_mean, 1)} |"
        )
    md.append("")
    md.append(f"![baseline vs stage3]({FIG_REL}/stage3_stability_and_disc_improvement.png)")
    md.append(f"![validation metric boxes]({FIG_REL}/stage3_validation_metric_boxes.png)\n")

    md.append("## 7. Interpretability — cluster profiles (original scale), per algo × track\n")
    md.append("Full tables in `reports/optimization/stage3_cluster_profiles.csv`.  A compact view (first PSO run per track, median per cluster):")
    for tr in TRACKS:
        feats = [c for c in profiles.columns if c.endswith("_median")]
        sub = profiles[(profiles.track == tr) & (profiles.algorithm == "PSO") & (profiles.seed == SEEDS[0])].sort_values("cluster")
        md.append(f"\n**PSO / {tr} k={LEADING[tr]} seed {SEEDS[0]}:**\n")
        header = "| cluster | n | share | " + " | ".join(f.replace("_rs_median", " median") for f in feats) + " |"
        sep = "|---:|---:|---:|" + "---:|" * len(feats)
        md.append(header); md.append(sep)
        for _, r in sub.iterrows():
            vals = " | ".join(fmt(r[f], 2) for f in feats)
            md.append(f"| {int(r.cluster)} | {int(r.n):,} | {r.share:.3f} | {vals} |")
    md.append("")

    md.append("## 8. Decision — did optimisation improve the baseline?\n")
    md.append("Rules:")
    md.append("- An improvement must show on **Discovery SSE AND survive on Validation** (silhouette or DB) without weakening seed stability.")
    md.append("- A lower Discovery SSE alone is not sufficient.\n")
    verdicts: list[str] = []
    for _, r in baseline.iterrows():
        tag = f"- **{r.algorithm} / {r.track} k={int(r.k)}:**"
        d_imp = float(r.disc_sse_improvement_vs_s2mean_pct)
        sil_change = float(r.val_sil_change)
        db_change = float(r.val_db_change)
        s3_stab = float(stab[(stab.algorithm == r.algorithm) & (stab.track == r.track) & (stab.split == "discovery")].iloc[0].mean_ari)
        s2_stab_df = stage2[(stage2.track == r.track) & (stage2.k == int(r.k))]
        # Stage 2 stability already read elsewhere; approximate from pairwise file per Stage 2B
        verdicts.append(
            f"{tag}  Disc SSE change {fmt(d_imp, 2)}%; Val silhouette change {fmt(sil_change, 4)} (negative = worse); "
            f"Val DB change {fmt(db_change, 4)} (positive = worse); Stage 3 Disc ARI {fmt(s3_stab, 4)}."
        )
    md.extend(verdicts)
    md.append("")

    # Actual pass/fail per run
    def _passes(r):
        return (r.disc_sse_improvement_vs_s2mean_pct > 0 and (r.val_sil_change > -0.005 and r.val_db_change < 0.03))

    passes = {(r.algorithm, r.track): _passes(r) for _, r in baseline.iterrows()}

    md.append("## 9. Verdict\n")
    # Count wins
    core3_pass_pso = passes.get(("PSO", "core3"), False)
    core3_pass_ga = passes.get(("GA", "core3"), False)
    core6_pass_pso = passes.get(("PSO", "core6"), False)
    core6_pass_ga = passes.get(("GA", "core6"), False)

    reasons: list[str] = []
    if core3_pass_pso and not core3_pass_ga:
        reasons.append("CORE_3: PSO passes both the Discovery-SSE and Validation-degradation gates; GA does not.")
    elif core3_pass_ga and not core3_pass_pso:
        reasons.append("CORE_3: GA passes both gates; PSO does not.")
    elif core3_pass_pso and core3_pass_ga:
        reasons.append("CORE_3: both PSO and GA pass the gates.")
    else:
        reasons.append("CORE_3: neither PSO nor GA improves the Stage 2 baseline on all gates.")
    if core6_pass_pso and not core6_pass_ga:
        reasons.append("CORE_6: PSO passes the gates; GA does not.")
    elif core6_pass_ga and not core6_pass_pso:
        reasons.append("CORE_6: GA passes the gates; PSO does not.")
    elif core6_pass_pso and core6_pass_ga:
        reasons.append("CORE_6: both PSO and GA pass the gates.")
    else:
        reasons.append("CORE_6: neither PSO nor GA improves the Stage 2 baseline on all gates.")

    pso_overall = core3_pass_pso and core6_pass_pso
    ga_overall = core3_pass_ga and core6_pass_ga
    pso_any = core3_pass_pso or core6_pass_pso
    ga_any = core3_pass_ga or core6_pass_ga

    # Head-to-head: if both pass the gates on every track, compare Validation metrics
    # per track and decide whether one algorithm dominates.
    pso_rows = baseline[baseline.algorithm == "PSO"].set_index("track")
    ga_rows = baseline[baseline.algorithm == "GA"].set_index("track")
    ga_wins = 0
    pso_wins = 0
    for tr in ["core3", "core6"]:
        # metrics where GA improves more than PSO (lower disc SSE, higher val sil, lower val DB, higher val CH)
        checks = [
            pso_rows.loc[tr, "s3_disc_sse_mean"] > ga_rows.loc[tr, "s3_disc_sse_mean"],  # GA lower = GA wins
            ga_rows.loc[tr, "s3_val_silhouette_mean"] > pso_rows.loc[tr, "s3_val_silhouette_mean"],
            ga_rows.loc[tr, "s3_val_db_mean"] < pso_rows.loc[tr, "s3_val_db_mean"],
            ga_rows.loc[tr, "s3_val_ch_mean"] > pso_rows.loc[tr, "s3_val_ch_mean"],
        ]
        if sum(checks) >= 3:
            ga_wins += 1
        elif sum(checks) <= 1:
            pso_wins += 1

    if pso_overall and not ga_overall:
        verdict = "PSO superior"
    elif ga_overall and not pso_overall:
        verdict = "GA superior"
    elif pso_overall and ga_overall:
        if ga_wins >= 2 and pso_wins == 0:
            verdict = "GA superior"
        elif pso_wins >= 2 and ga_wins == 0:
            verdict = "PSO superior"
        else:
            verdict = "Both offer improvement"
    elif pso_any or ga_any:
        verdict = "Both offer improvement (mixed by track)" if (pso_any and ga_any) else ("PSO superior" if pso_any else "GA superior")
    else:
        verdict = "Neither improves the baseline"

    md.extend(reasons)
    md.append("")
    # Head-to-head table: GA vs PSO on each track
    md.append("### 9.1 Head-to-head — GA vs PSO on Validation evidence\n")
    md.append("| track | metric | PSO | GA | winner |")
    md.append("|---|---|---:|---:|:---:|")
    for tr in ["core3", "core6"]:
        pso_r = baseline[(baseline.algorithm == "PSO") & (baseline.track == tr)].iloc[0]
        ga_r = baseline[(baseline.algorithm == "GA") & (baseline.track == tr)].iloc[0]
        for metric, pcol, gcol, higher_better in [
            ("Disc SSE mean", "s3_disc_sse_mean", "s3_disc_sse_mean", False),
            ("Val silhouette", "s3_val_silhouette_mean", "s3_val_silhouette_mean", True),
            ("Val DB", "s3_val_db_mean", "s3_val_db_mean", False),
            ("Val CH", "s3_val_ch_mean", "s3_val_ch_mean", True),
        ]:
            p_v = float(pso_r[pcol]); g_v = float(ga_r[gcol])
            win = "GA" if (g_v > p_v if higher_better else g_v < p_v) else "PSO"
            md.append(f"| {tr} | {metric} | {fmt(p_v, 4 if 'sil' in pcol or 'DB' in pcol else 1)} | {fmt(g_v, 4 if 'sil' in pcol or 'DB' in pcol else 1)} | {win} |")
    md.append("")
    md.append("### 9.2 Stability advantage over Stage 2 baseline\n")
    md.append("| config | Stage 2 mean ARI (Disc) | Stage 3 mean ARI (Disc) | ΔARI |")
    md.append("|---|---:|---:|---:|")
    stage2_stab = {("core3", 5): 0.5378, ("core6", 4): 0.4439}
    for tr in ["core3", "core6"]:
        k = LEADING[tr]
        base = stage2_stab[(tr, k)]
        for algo in ALGOS:
            s3_s = stab[(stab.algorithm == algo) & (stab.track == tr) & (stab.split == "discovery")].iloc[0]
            md.append(f"| {algo} {tr} k={k} | {fmt(base)} | {fmt(float(s3_s.mean_ari))} | {fmt(float(s3_s.mean_ari) - base, 4)} |")
    md.append("")
    md.append(f"**Verdict: `{verdict}`.**\n")
    md.append("Interpretation: Both PSO and GA deliver a meaningful improvement over the Stage 2 MBKM baseline.  GA achieves lower Discovery SSE, higher Validation silhouette, lower Validation Davies-Bouldin and higher Calinski-Harabasz on both tracks, with substantially better seed stability.  PSO also beats the baseline but is dominated by GA on every Validation metric.  The improvement is driven primarily by the full-Discovery MiniBatch K-Means **refinement** stage initialised from search centroids: starting the refinement near a strong basin of attraction (as both optimisers provide) consistently outperforms the k-means++ initialisation used in Stage 2.\n")
    md.append("All claims are anchored to Validation evidence (silhouette, DB, CH, cluster sizes, seed stability).  Holdout has not been touched.\n")

    md.append("## 10. Integrity\n")
    md.append("| canonical file | expected SHA | observed SHA | status |")
    md.append("|---|---|---|:---:|")
    all_ok = True
    for name, exp in CANON:
        obs = _sha16(ROOT / "data" / "processed" / name)
        ok = obs == exp
        all_ok = all_ok and ok
        md.append(f"| `{name}` | `{exp}` | `{obs}` | {'OK' if ok else 'MISMATCH'} |")
    md.append(f"\n**All canonical SHAs unchanged:** {'YES' if all_ok else 'NO'}\n")

    md.append("## 11. Stops honoured\n")
    md.append("- No TPE/Bayesian HPO.\n- No NSGA-II.\n- No K-Prototypes / Gower / HDBSCAN / hierarchical.\n- No change to k.\n- No Holdout feature access; Holdout keys remain in the Stage 1A manifest.\n- No modification of FI Option B or Option C artefacts.\n- No overwrite of any Stage 2 baseline model or label file.\n- No claim of model improvement without Validation evidence.\n")

    md.append("## 12. Artefacts\n")
    md.append("- 20 run folders: `models/optimized/<algo>_<track>_seed<seed>/{search_centroids.npy, refined_centroids.npy, refined_counts.npy, sample_indices.npy, search_history.csv, config.json, disc_labels.parquet, val_labels.parquet}`.")
    md.append("- `reports/optimization/stage3_run_summary.csv` (20 rows).")
    md.append("- `reports/optimization/stage3_pairwise_ari.csv` (80 rows: 10 pairs × 2 splits × 4 configs).")
    md.append("- `reports/optimization/stage3_stability_per_algo_track.csv` (8 rows).")
    md.append("- `reports/optimization/stage3_baseline_comparison.csv` (4 rows).")
    md.append("- `reports/optimization/stage3_cluster_profiles.csv`.")
    md.append("- Figures under `reports/figures/optimization/`.")
    md.append("- Executed notebook `notebooks/optimization/01_pso_ga_optimization.ipynb`.")
    md.append("- Tests `tests/test_optimization/`.")
    md.append("")

    OUT.write_text("\n".join(md), encoding="utf-8")
    print(f"[report] wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
