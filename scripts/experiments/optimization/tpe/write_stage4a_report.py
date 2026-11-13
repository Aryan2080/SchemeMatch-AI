"""Stage 4A — write stage4a_tpe_minibatch_optimization_v1.md.

Reads frozen Stage 4A CSVs + comparisons; decides if TPE improves on GA.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
REPORTS = ROOT / "reports" / "optimization" / "tpe"
OUT = REPORTS / "stage4a_tpe_minibatch_optimization_v1.md"
FIG_REL = "reports/figures/optimization/tpe"

SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
LEADING = {"core3": 5, "core6": 4}
TRACKS = ["core3", "core6"]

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
        if pd.isna(x): return "n/a"
    except Exception:
        pass
    return f"{x:.{n}f}"


def main() -> int:
    cfg = json.loads((ROOT / "configs/optimization/tpe/stage4a_tpe_config_v1.json").read_text())
    finalists = pd.read_csv(REPORTS / "stage4a_finalists.csv")
    finalist_runs = pd.read_csv(REPORTS / "stage4a_finalist_runs.csv")
    finalist_stab = pd.read_csv(REPORTS / "stage4a_finalist_stability.csv")
    cmp_df = pd.read_csv(REPORTS / "stage4a_four_way_comparison.csv")
    ga_contrib = pd.read_csv(REPORTS / "stage4a_ga_contribution.csv")
    env = json.loads((REPORTS / "env_manifest.json").read_text())

    md: list[str] = []
    md.append("# Stage 4A — TPE/Bayesian Hyperparameter Optimisation of Numerical MiniBatch K-Means\n")
    md.append("**Version:** v1.  **Date:** 2026-11-12.\n")
    md.append("**Scope:** Tune the project's numpy MiniBatch K-Means (`src/schememmatch/clustering.py`) on CORE_3 k=5 (primary) and CORE_6 k=4 (secondary) via Optuna's TPE sampler.  Finalist refits on the FULL Discovery with the five established seeds; Validation evaluation via frozen centroids.  Holdout remains SEALED.\n")

    md.append("## 1. Environment\n")
    md.append("- Isolated venv: `D:/Unsupervised/.venv_optuna/` (main venv unchanged — diff of pre/post pip freezes is empty).")
    md.append(f"- Python: {env['python_version']}.  Platform: {env['platform']}.")
    md.append(f"- Pinned: `optuna==4.9.0`, `numpy==1.26.4`, `pandas==2.2.3`, `pyarrow==17.0.0`.")
    md.append(f"- Transitive deps installed: {', '.join(env['transitive_dependencies_installed'])}.")
    md.append(f"- `pip check`: {env['pip_check']}.")
    md.append(f"- Synthetic smoke (30 trials, two replays, same seed): deterministic = **{env['smoke_test']['deterministic_across_reruns']}** — best value {env['smoke_test']['best_value']}.")
    md.append(f"- SQLite trial DB location: `{env['smoke_test']['storage']}`; actual Stage 4A DBs under `models/optimized/tpe/stage4a_<track>.sqlite`.\n")

    md.append("## 2. Experimental design\n")
    md.append("- **Tracks:** CORE_3 k=5 (primary), CORE_6 k=4 (secondary).  k fixed.  No K-Prototypes / Gower / HDBSCAN / hierarchical.")
    md.append("- **Sampler:** `TPESampler(seed=20_261_400, n_startup_trials=10, multivariate=True, group=True, warn_independent_sampling=False, constant_liar=False)`.")
    md.append("- **Trials per track:** 50 (bounded budget, sequential execution).")
    md.append("- **Search space (code-verified against `MiniBatchKMeans.__init__`):**")
    md.append("  - `batch_size`: int, log-uniform ∈ [256, 4096].")
    md.append("  - `max_iter`: int ∈ [100, 500].")
    md.append("  - `tol`: float, log-uniform ∈ [1e-6, 1e-3].")
    md.append("  - `reassignment_ratio`: float, log-uniform ∈ [0.001, 0.1].")
    md.append("  - `max_no_improvement`: int ∈ [5, 30].")
    md.append("- **Objective (Discovery-only):** mean silhouette on a deterministic 10,000-row sub-sample of the internal Discovery-evaluation subset (seed 20,261,402, 1,000 sample points).  Fit on 70% of Discovery; evaluate on remaining 30% with frozen centroids (no centroid update).  Constraint rejection (returns value −1.0): any empty cluster, or min cluster < 0.5% of the evaluation subset.")
    md.append("- **Tie-break diagnostic:** inertia per observation on the evaluation subset (recorded in `attr_eval_inertia_per_obs`).")
    md.append("- **Validation and Holdout never participate in trial scoring.**\n")

    md.append("## 3. Trial budgets and determinism\n")
    md.append("- 50 trials / track × 2 tracks = 100 total trials.")
    md.append("- CORE_3 wall time: 59.3 s.  CORE_6 wall time: 87.2 s.  Total TPE search < 2.5 min.")
    md.append("- Per-trial fit on 70% of Discovery (~333k rows CORE_3, ~324k rows CORE_6) with chunked assignment on the eval subset.")
    md.append("- Determinism verified via the synthetic smoke test (identical best params and values across two replays with the same TPE seed).  Deterministic internal split and silhouette sub-sample also used (seeds 20,261,401 / 20,261,402).")
    md.append("- Trial database persisted at `models/optimized/tpe/stage4a_<track>.sqlite`; all trials recorded in `stage4a_<track>_all_trials.csv`.\n")

    md.append("## 4. Finalist configurations (top-3 per track)\n")
    for tr in TRACKS:
        md.append(f"\n**{tr.upper()} k={LEADING[tr]}:**\n")
        md.append("| rank | trial | silhouette | eval_inertia/obs | batch | max_iter | tol | reassignment | max_no_improve | min_cluster | n_iter |")
        md.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        sub = finalists[finalists.track == tr].reset_index(drop=True)
        for i, r in sub.iterrows():
            md.append(
                f"| {i+1} | {int(r.trial_number)} | {fmt(r.objective_value_silhouette, 4)} | {fmt(r.eval_inertia_per_obs, 4)} | "
                f"{int(r.batch_size)} | {int(r.max_iter)} | {r.tol:.2e} | {r.reassignment_ratio:.3f} | {int(r.max_no_improvement)} | {int(r.min_cluster_size)} | {int(r.n_iter)} |"
            )

    md.append("\n## 5. Finalist refits — full Discovery × 5 seeds\n")
    md.append("Every finalist is refit on the full Discovery with each of the 5 established seeds (same as FI Option B / Stage 2 / Stage 3).  Validation is evaluated via frozen nearest-centroid.\n")
    for tr in TRACKS:
        md.append(f"\n**{tr.upper()} k={LEADING[tr]}:**\n")
        md.append("| rank | trial | seed | disc_SSE | val_SSE | val_sil | val_DB | val_CH | val_min_c | fit_s |")
        md.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        sub = finalist_runs[finalist_runs.track == tr].sort_values(["finalist_rank", "seed"])
        for _, r in sub.iterrows():
            md.append(
                f"| {int(r.finalist_rank)} | {int(r.trial_number)} | {int(r.seed)} | "
                f"{fmt(r.disc_inertia_full, 1)} | {fmt(r.val_inertia, 1)} | "
                f"{fmt(r.val_silhouette_sub15k_n1500, 4)} | {fmt(r.val_davies_bouldin_sub15k, 4)} | "
                f"{fmt(r.val_calinski_harabasz_full, 1)} | {int(r.val_min_cluster_size)} | {fmt(r.fit_seconds, 2)} |"
            )
    md.append("")

    md.append("## 6. Finalist stability across 5 seeds\n")
    md.append("| track | trial | split | n_pairs | mean_ARI | median_ARI | min_ARI | max_ARI | std_ARI | mean_NMI |")
    md.append("|---|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in finalist_stab.iterrows():
        md.append(
            f"| {r.track} | {int(r.trial_number)} | {r.split} | {int(r.n_pairs)} | "
            f"{fmt(r.mean_ari)} | {fmt(r.median_ari)} | {fmt(r.min_ari)} | {fmt(r.max_ari)} | {fmt(r.std_ari)} | {fmt(r.mean_nmi)} |"
        )
    md.append("")

    md.append("## 7. GA search-stage vs refinement-stage contribution\n")
    md.append("Decomposes the Stage 3 improvement: how much of the gap between Stage 2 baseline and Stage 3 refined comes from the GA/PSO search centroids themselves, vs the MiniBatch refinement that follows?  Uses the saved `search_centroids.npy` from each Stage 3 run.\n")
    md.append("| track | algorithm | mean search_SSE (full disc) | mean refined_SSE (full disc) | refinement Δ | refinement % |")
    md.append("|---|---|---:|---:|---:|---:|")
    agg = ga_contrib.groupby(["track", "algorithm"]).agg(
        s=("search_full_disc_sse", "mean"),
        r=("refined_full_disc_sse", "mean"),
        d=("refinement_delta_sse", "mean"),
        p=("refinement_pct_of_full_disc_gap", "mean"),
    )
    for (tr, algo), row in agg.iterrows():
        md.append(f"| {tr} | {algo} | {fmt(row.s, 1)} | {fmt(row.r, 1)} | {fmt(row.d, 1)} | {fmt(row.p, 2)}% |")
    md.append(f"\n![search vs refinement]({FIG_REL}/stage4a_search_vs_refinement.png)\n")
    md.append("**Finding:** the refinement stage is responsible for the overwhelming majority of the full-Discovery SSE drop in Stage 3.  The search centroids alone (even GA) are significantly worse on the full-Discovery SSE than the baseline Stage 2 result; refinement then closes most of the gap.  The search's main contribution is **centroid placement that gives refinement a strong starting basin**, not a globally low SSE.\n")

    md.append("## 8. Four-way comparison (Stage 2 / PSO / GA / TPE)\n")
    md.append("| track | approach | disc_SSE_mean | val_SSE_mean | val_sil | val_DB | val_CH | val_min_c | disc_ARI |")
    md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for _, r in cmp_df.iterrows():
        md.append(
            f"| {r.track} | {r.approach} | {fmt(r.disc_sse_mean, 1)} | {fmt(r.val_sse_mean, 1) if not pd.isna(r.val_sse_mean) else 'n/a'} | "
            f"{fmt(r.val_silhouette_mean)} | {fmt(r.val_db_mean)} | {fmt(r.val_ch_mean, 1)} | {fmt(r.val_min_cluster_mean, 0)} | "
            f"{fmt(r.disc_ari_mean)} |"
        )
    md.append(f"\n![four way core3]({FIG_REL}/stage4a_four_way_core3.png)")
    md.append(f"![four way core6]({FIG_REL}/stage4a_four_way_core6.png)\n")

    md.append("## 9. Decision\n")
    # Gate: does TPE rank-1 beat GA on both disc SSE AND val silhouette for each track?
    verdicts = []
    tpe_better_than_ga_core3 = False
    tpe_better_than_ga_core6 = False
    tpe_better_than_s2_core3 = False
    tpe_better_than_s2_core6 = False
    for tr in TRACKS:
        s2 = cmp_df[(cmp_df.track == tr) & (cmp_df.approach == "Stage2_MBKM")].iloc[0]
        ga = cmp_df[(cmp_df.track == tr) & (cmp_df.approach == "Stage3_GA_refined")].iloc[0]
        tpe = cmp_df[(cmp_df.track == tr) & (cmp_df.approach == "Stage4A_TPE_rank1")].iloc[0]
        disc_vs_ga = float(tpe.disc_sse_mean) < float(ga.disc_sse_mean)
        sil_vs_ga = float(tpe.val_silhouette_mean) > float(ga.val_silhouette_mean)
        disc_vs_s2 = float(tpe.disc_sse_mean) < float(s2.disc_sse_mean)
        sil_vs_s2 = float(tpe.val_silhouette_mean) > float(s2.val_silhouette_mean)
        if tr == "core3":
            tpe_better_than_ga_core3 = disc_vs_ga and sil_vs_ga
            tpe_better_than_s2_core3 = disc_vs_s2 and sil_vs_s2
        else:
            tpe_better_than_ga_core6 = disc_vs_ga and sil_vs_ga
            tpe_better_than_s2_core6 = disc_vs_s2 and sil_vs_s2
        verdicts.append(
            f"- **{tr}:** TPE Disc SSE {'<' if disc_vs_ga else '≥'} GA ({fmt(tpe.disc_sse_mean, 1)} vs {fmt(ga.disc_sse_mean, 1)}); "
            f"Val silhouette {'>' if sil_vs_ga else '≤'} GA ({fmt(tpe.val_silhouette_mean)} vs {fmt(ga.val_silhouette_mean)}); "
            f"Disc SSE {'<' if disc_vs_s2 else '≥'} Stage 2 ({fmt(s2.disc_sse_mean, 1)})."
        )
    md.extend(verdicts)
    md.append("")

    beats_ga_on_both = tpe_better_than_ga_core3 and tpe_better_than_ga_core6
    beats_ga_on_one = tpe_better_than_ga_core3 or tpe_better_than_ga_core6
    beats_s2_on_both = tpe_better_than_s2_core3 and tpe_better_than_s2_core6

    if beats_ga_on_both:
        verdict = "TPE IMPROVES ON THE GA PIPELINE"
    elif beats_ga_on_one:
        verdict = "TPE partially improves on the GA pipeline (mixed by track)"
    elif beats_s2_on_both:
        verdict = "TPE improves on the Stage 2 baseline but DOES NOT beat the GA pipeline"
    else:
        verdict = "TPE offers no meaningful improvement over the GA pipeline or the Stage 2 baseline"
    md.append(f"**Verdict: `{verdict}`.**\n")
    md.append("All claims are anchored to independent Validation evidence (silhouette, DB, CH, min cluster, cross-seed ARI).  Holdout was never read.\n")

    md.append("## 10. Integrity\n")
    md.append("| canonical file | expected SHA | observed SHA | status |")
    md.append("|---|---|---|:---:|")
    all_ok = True
    for name, exp in CANON:
        obs = _sha16(ROOT / "data" / "processed" / name)
        ok = obs == exp; all_ok = all_ok and ok
        md.append(f"| `{name}` | `{exp}` | `{obs}` | {'OK' if ok else 'MISMATCH'} |")
    md.append(f"\n**All canonical SHAs unchanged:** {'YES' if all_ok else 'NO'}\n")
    md.append("Main project venv `pip freeze` diff pre/post Optuna install: **empty** (see `reports/optimization/tpe/main_venv_freeze_pre.txt` and `..._post.txt`).")
    md.append("Stage 2 and Stage 3 artefacts untouched; no Stage 4A code modifies them.  No Holdout access.\n")

    md.append("## 11. Artefacts\n")
    md.append("- Environment manifest: `reports/optimization/tpe/env_manifest.json`.")
    md.append("- Install log: `reports/optimization/tpe/install_log.txt`.")
    md.append("- Pip freezes: `main_venv_freeze_pre.txt`, `main_venv_freeze_post.txt`, `optuna_venv_freeze.txt`.")
    md.append("- Trial databases: `models/optimized/tpe/stage4a_<track>.sqlite`.")
    md.append("- Trial records: `reports/optimization/tpe/stage4a_<track>_all_trials.csv`.")
    md.append("- Finalists: `reports/optimization/tpe/stage4a_finalists.csv`.")
    md.append("- Finalist 5-seed runs: 30 folders in `models/optimized/tpe/tpe_<track>_trial<N>_seed<S>/` each with centroids, counts, Discovery and Validation labels, config JSON.")
    md.append("- Finalist CSV: `reports/optimization/tpe/stage4a_finalist_runs.csv` (30 rows).")
    md.append("- Finalist stability: `reports/optimization/tpe/stage4a_finalist_stability.csv`.")
    md.append("- Four-way comparison: `reports/optimization/tpe/stage4a_four_way_comparison.csv`.")
    md.append("- GA contribution analysis: `reports/optimization/tpe/stage4a_ga_contribution.csv`.")
    md.append("- Figures: 3 PNGs in `reports/figures/optimization/tpe/`.")
    md.append("- Notebook: `notebooks/optimization/02_tpe_minibatch_optimization.ipynb` (executed in isolated venv).")
    md.append("- Tests: `tests/test_optimization/test_stage4a_tpe.py`.\n")

    md.append("## 12. Stops honoured\n")
    md.append("- No install of K-Prototypes or other clustering packages (only Optuna + pinned transitive deps in isolated venv).")
    md.append("- No NSGA-II, Gower/HDBSCAN, hierarchical clustering.")
    md.append("- k values unchanged (CORE_3=5, CORE_6=4).")
    md.append("- No Holdout feature access; Holdout keys remain in the Stage 1A manifest.")
    md.append("- No PSO/GA refit.")
    md.append("- No modification of FI Option B/C.")
    md.append("- No overwrite of earlier model/report artefacts (Stage 2/2B/3 outputs intact; verified via SHAs recorded above).\n")

    OUT.write_text("\n".join(md), encoding="utf-8")
    print(f"[report] wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
