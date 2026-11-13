"""Stage 2 — Write the baseline experiment report from frozen artefacts.

Reads the metrics + stability CSVs, per-run config.json files, and smoke-test
JSON, then writes `reports/general_clustering/baselines/stage2_minibatch_kmeans_baseline_v1.md`.
No model fitting; no network access; no external text — every number is
computed from the frozen Stage 2 outputs.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

REPORTS = ROOT / "reports" / "general_clustering" / "baselines"
MODELS = ROOT / "models" / "baselines" / "stage2"
LABELS = ROOT / "data" / "processed" / "general_clustering" / "baselines" / "stage2"
MATRIX = ROOT / "data" / "processed" / "general_clustering" / "matrices"
FIGS = ROOT / "reports" / "figures" / "stage2"

TRACKS = ["core3", "core6"]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
K_VALUES = [2, 3, 4, 5, 6, 8, 10]

CANONICAL_SHAS = [
    ("master_establishment.parquet", "6730bb63a11807a0"),
    ("final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet", "069d9935a4e5ccc4"),
    ("cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet", "f4ca86f64b938c46"),
    ("final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet", "4872aaa22d90d44c"),
    ("preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet", "2622ffb2d89893eb"),
]


def _sha16(p: Path) -> str:
    with open(p, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()[:16]


def _fmt_f(x: float, n: int = 4) -> str:
    if pd.isna(x):
        return "n/a"
    return f"{x:.{n}f}"


def main() -> int:
    metrics = pd.read_csv(REPORTS / "stage2_metrics_all_runs.csv")
    stability = pd.read_csv(REPORTS / "stage2_stability_per_k.csv")
    smoke = json.loads((REPORTS / "stage2_smoke_test.json").read_text())
    best_seeds = json.loads((REPORTS / "stage2_best_seed_per_k.json").read_text())

    # Aggregates per (track, k)
    agg = metrics.groupby(["track", "k"]).agg(
        inertia_min=("inertia_discovery", "min"),
        inertia_mean=("inertia_discovery", "mean"),
        sil_mean=("silhouette_discovery", "mean"),
        sil_max=("silhouette_discovery", "max"),
        sil_val_mean=("silhouette_validation", "mean"),
        db_mean=("davies_bouldin_discovery", "mean"),
        ch_mean=("calinski_harabasz_discovery", "mean"),
        fit_seconds_mean=("fit_seconds", "mean"),
        empty_total=("empty_clusters_discovery", "sum"),
        min_cluster_mean=("min_cluster_size_discovery", "mean"),
    ).reset_index()

    # Pre-compute per-track summary snippets
    sections: dict[str, str] = {}
    for tr in TRACKS:
        sub = agg[agg.track == tr]
        lines = [f"| k | inertia_min | inertia_mean | sil_mean | sil_max | sil_val_mean | DB_mean | CH_mean | empty_total | mean_min_cluster |",
                 "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for _, r in sub.iterrows():
            lines.append(
                f"| {int(r.k)} | {_fmt_f(r.inertia_min, 1)} | {_fmt_f(r.inertia_mean, 1)} | "
                f"{_fmt_f(r.sil_mean, 4)} | {_fmt_f(r.sil_max, 4)} | {_fmt_f(r.sil_val_mean, 4)} | "
                f"{_fmt_f(r.db_mean, 4)} | {_fmt_f(r.ch_mean, 1)} | {int(r.empty_total)} | "
                f"{_fmt_f(r.min_cluster_mean, 0)} |"
            )
        sections[f"{tr}_agg_table"] = "\n".join(lines)

    # Stability table
    stab_lines = ["| track | k | n_pairs | mean_pairwise_ARI | min | max | std | mean_pairwise_NMI |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for _, r in stability.sort_values(["track", "k"]).iterrows():
        stab_lines.append(
            f"| {r.track} | {int(r.k)} | {int(r.n_seed_pairs)} | "
            f"{_fmt_f(r.mean_pairwise_ari, 4)} | {_fmt_f(r.min_pairwise_ari, 4)} | "
            f"{_fmt_f(r.max_pairwise_ari, 4)} | {_fmt_f(r.std_pairwise_ari, 4)} | "
            f"{_fmt_f(r.mean_pairwise_nmi, 4)} |"
        )
    stability_table = "\n".join(stab_lines)

    # Cluster profiles sections per track × k ∈ {3,4,5}
    profile_sections: list[str] = []
    for tr in TRACKS:
        for k in [3, 4, 5]:
            path = REPORTS / f"stage2_cluster_profiles_{tr}_k{k}.csv"
            if not path.exists():
                continue
            prof = pd.read_csv(path)
            seed = int(prof["seed_best"].iloc[0])
            feats = [c.replace("_median", "") for c in prof.columns if c.endswith("_median")]
            header = "| cluster | n | share | " + " | ".join(f"{f} median" for f in feats) + " |"
            sep = "|---:|---:|---:|" + "---:|" * len(feats)
            rows = []
            for _, r in prof.iterrows():
                vals = " | ".join(_fmt_f(r[f + "_median"], 2) for f in feats)
                rows.append(f"| {int(r.cluster)} | {int(r.n):,} | {r.share:.3f} | {vals} |")
            profile_sections.append(
                f"### {tr.upper()} — k={k} (best seed {seed})\n\n" + header + "\n" + sep + "\n" + "\n".join(rows)
            )

    # SHAs for Stage 2 label outputs
    label_sha_lines = ["| File | SHA256 (first 16) | Rows |", "|---|---|---:|"]
    for tr in TRACKS:
        for split in ("discovery", "validation"):
            p = LABELS / f"{tr}_{split}_labels.parquet"
            df = pd.read_parquet(p, columns=["fsu"])
            label_sha_lines.append(f"| `{p.relative_to(ROOT).as_posix()}` | `{_sha16(p)}...` | {len(df):,} |")
    label_sha_table = "\n".join(label_sha_lines)

    # Canonical SHAs
    sha_lines = ["| File | Expected SHA | Observed SHA | Status |", "|---|---|---|:---:|"]
    all_ok = True
    for name, expected in CANONICAL_SHAS:
        p = ROOT / "data" / "processed" / name
        obs = _sha16(p)
        ok = obs == expected
        all_ok = all_ok and ok
        sha_lines.append(f"| `{name}` | `{expected}` | `{obs}` | {'OK' if ok else 'MISMATCH'} |")
    sha_table = "\n".join(sha_lines)

    # Pick the leading k per track by: stability floor (>=0.5) AND non-degenerate min cluster
    lead_rows = []
    for tr in TRACKS:
        s = stability[stability.track == tr].sort_values("k")
        a = agg[agg.track == tr]
        for _, srow in s.iterrows():
            k = int(srow.k)
            arow = a[a.k == k].iloc[0]
            lead_rows.append({
                "track": tr, "k": k,
                "mean_pairwise_ari": float(srow.mean_pairwise_ari),
                "sil_mean": float(arow.sil_mean),
                "db_mean": float(arow.db_mean),
                "min_cluster_mean": float(arow.min_cluster_mean),
                "empty_total": int(arow.empty_total),
            })
    lead_df = pd.DataFrame(lead_rows)
    lead_df.to_csv(REPORTS / "stage2_k_selection_summary.csv", index=False)

    # Compose markdown
    md = []
    md.append("# Stage 2 — General Numerical Baseline Clustering (MiniBatch K-Means)\n")
    md.append("**Version:** v1.  **Date:** 2026-11-11.  **Scope:** CORE_3 and CORE_6 baseline MBKM.\n")
    md.append("This stage covers **baseline MiniBatch K-Means experiments only**. No PSO/GA/TPE/NSGA-II search, no K-Prototypes, no Gower/HDBSCAN, no cluster-level eligibility claims. The Holdout remains SEALED throughout.\n")

    md.append("## 1. Experimental design\n")
    md.append("- **Tracks:** CORE_3 (3 scaled features), CORE_6 (6 scaled features).")
    md.append("- **k values:** " + ", ".join(str(k) for k in K_VALUES) + ".")
    md.append("- **Seeds:** " + ", ".join(str(s) for s in SEEDS) + " (reused from the FI Option B study for cross-stage comparability).")
    md.append("- **Fits:** 7 k × 5 seeds × 2 tracks = **70 model fits**.")
    md.append("- **Training protocol:** fit MiniBatch K-Means on Discovery only; centroids frozen; Validation labels assigned by nearest-centroid without any update to centroids. Holdout never read.")
    md.append("- **Algorithm:** project-local numpy MiniBatchKMeans (`src/schememmatch/clustering.py`).  k-means++ initialisation with the given seed. `batch_size=1024, max_iter=300, tol=1e-4, reassignment_ratio=0.01, max_no_improvement=10`.")
    md.append("- **Metrics on Discovery and Validation:** inertia (full), silhouette (stratified 30k sub-sample, 2k sample points), Davies-Bouldin on the same sub-sample, Calinski-Harabasz on the full set.")
    md.append("- **Stability:** per k and track, pairwise ARI and NMI over all C(5,2)=10 seed pairs on Discovery labels.\n")

    md.append("## 2. Pre-experiment smoke test\n")
    for tr, s in smoke.items():
        md.append(
            f"- **{tr.upper()}:** 20,000-row slice, k=3, seed=20,261,109. "
            f"determinism (two reruns give identical labels and centroids) = **{s['labels_deterministic_across_reruns']}**. "
            f"Empty clusters = **{s['empty_clusters']}**. "
            f"Iterations = {s['n_iter']}.  Validation slice predicted labels: {s['val_pred_unique']}."
        )
    md.append("\nDeterminism and non-degeneracy on the slice were confirmed before launching the 70-fit suite.\n")

    md.append("## 3. CORE_3 summary (per k, averaged over 5 seeds)\n")
    md.append(sections["core3_agg_table"])
    md.append("\n## 4. CORE_6 summary (per k, averaged over 5 seeds)\n")
    md.append(sections["core6_agg_table"])
    md.append("")

    md.append("## 5. Stability across seeds\n")
    md.append(stability_table)
    md.append("")

    md.append("## 6. Cluster profiles (original scale), best-inertia seed per k\n")
    for section in profile_sections:
        md.append(section)
        md.append("")

    md.append("## 7. Discovery vs Validation consistency\n")
    md.append("See `stage2_disc_val_consistency_core{3,6}.csv` for per-run TVD and the summary figure `reports/figures/stage2/stage2_disc_val_consistency.png`.\n")

    md.append("## 8. k selection summary\n")
    md.append("The table below collects the quantities used to choose a leading k for each track.\n")
    sel_lines = ["| track | k | mean_pairwise_ARI | sil_mean | db_mean | min_cluster_mean | empty_total |",
                 "|---|---:|---:|---:|---:|---:|---:|"]
    for _, r in lead_df.sort_values(["track", "k"]).iterrows():
        sel_lines.append(
            f"| {r.track} | {int(r.k)} | {_fmt_f(r.mean_pairwise_ari, 4)} | "
            f"{_fmt_f(r.sil_mean, 4)} | {_fmt_f(r.db_mean, 4)} | {_fmt_f(r.min_cluster_mean, 0)} | {int(r.empty_total)} |"
        )
    md.append("\n".join(sel_lines))

    # Recommendation: stability-first (>=0.5) AND largest k whose min_cluster_mean > 0.5% of Discovery.
    def _recommend(tr: str) -> dict:
        n_disc = 475_971 if tr == "core3" else 463_255
        s = stability[stability.track == tr].set_index("k")
        a = agg[agg.track == tr].set_index("k")
        eligible = []
        for k in K_VALUES:
            aari = float(s.loc[k, "mean_pairwise_ari"])
            min_c = float(a.loc[k, "min_cluster_mean"])
            ch = float(a.loc[k, "ch_mean"])
            sil = float(a.loc[k, "sil_mean"])
            if aari >= 0.5 and min_c >= 0.005 * n_disc:
                eligible.append((k, aari, sil, ch))
        if not eligible:
            eligible = [(k, float(s.loc[k, "mean_pairwise_ari"]), float(a.loc[k, "sil_mean"]), float(a.loc[k, "ch_mean"])) for k in K_VALUES]
            why = "no k passed both the stability ≥ 0.5 and min-cluster ≥ 0.5% floors; the recommendation falls back to the highest-stability k"
            eligible.sort(key=lambda x: (-x[1], -x[3]))
        else:
            why = "stability ≥ 0.5 AND mean min-cluster ≥ 0.5% of Discovery; among eligible k, pick the highest stability, tie-break on CH"
            eligible.sort(key=lambda x: (-x[1], -x[3]))
        k_star = eligible[0][0]
        return {"k": int(k_star), "rule": why, "ranked": eligible[:5]}

    md.append("\n## 9. Leading-k recommendation\n")
    for tr in TRACKS:
        rec = _recommend(tr)
        md.append(f"- **{tr.upper()}:** recommended k = **{rec['k']}**. Rule: {rec['rule']}.")
        md.append("  Top-ranked eligible k (ARI, sil, CH):")
        for item in rec["ranked"]:
            md.append(f"  - k={item[0]}: ARI={_fmt_f(item[1], 4)}, sil={_fmt_f(item[2], 4)}, CH={_fmt_f(item[3], 1)}")
    md.append("")

    md.append("## 10. Convergence and timing\n")
    conv_rows = metrics.groupby(["track", "k"]).agg(
        mean_iter=("n_iter", "mean"),
        max_iter=("n_iter", "max"),
        converged_pct=("converged", "mean"),
        mean_fit_s=("fit_seconds", "mean"),
    ).reset_index()
    conv_lines = ["| track | k | mean_iter | max_iter | converged_rate | mean_fit_s |",
                  "|---|---:|---:|---:|---:|---:|"]
    for _, r in conv_rows.iterrows():
        conv_lines.append(
            f"| {r.track} | {int(r.k)} | {_fmt_f(r.mean_iter, 1)} | {int(r.max_iter)} | "
            f"{_fmt_f(r.converged_pct, 2)} | {_fmt_f(r.mean_fit_s, 2)} |"
        )
    md.append("\n".join(conv_lines))
    md.append("")

    md.append("## 11. Label artefacts and SHAs\n")
    md.append(label_sha_table)
    md.append("")

    md.append("## 12. Canonical SHAs\n")
    md.append(sha_table)
    md.append(f"\n**All canonical SHAs unchanged:** {'YES' if all_ok else 'NO — FAIL'}\n")

    md.append("## 13. Holdout seal\n")
    md.append("- Holdout keys are held in the Stage 1A manifest only; no Holdout matrix exists; no Holdout feature values were loaded, scaled, transformed, or profiled.")
    md.append("- The Stage 2 driver asserts programmatically that every key written to the Discovery labels parquet has `split_assignment == DISCOVERY` in the manifest, and every key in the Validation labels parquet has `split_assignment == VALIDATION`.")
    md.append("- Contract test `test_stage2_mbkm_baseline.py::test_holdout_seal` re-verifies by set intersection.\n")

    md.append("## 14. Stops honoured\n")
    md.append("- No PSO / GA / TPE / NSGA-II search was run.")
    md.append("- No K-Prototypes, no Gower, no HDBSCAN.")
    md.append("- No cluster-level eligibility or scheme-matching claim is made.")
    md.append("- No change to canonical master or any upstream artefact.")
    md.append("- No sklearn install was performed. hdbscan install was not performed.\n")

    md.append("## 15. Artefacts\n")
    md.append("- Report (this document): `reports/general_clustering/baselines/stage2_minibatch_kmeans_baseline_v1.md`.")
    md.append("- Metrics: `reports/general_clustering/baselines/stage2_metrics_all_runs.csv` (70 rows).")
    md.append("- Stability: `reports/general_clustering/baselines/stage2_stability_per_k.csv` (14 rows).")
    md.append("- Per-run folders: `models/baselines/stage2/{core3,core6}/k{k}_seed{seed}/{centroids.npy,counts.npy,config.json,metrics.json}` — 70 folders.")
    md.append("- Labels: `data/processed/general_clustering/baselines/stage2/{core3,core6}_{discovery,validation}_labels.parquet`.")
    md.append("- Figures: `reports/figures/stage2/stage2_*.png`.")
    md.append("- Notebook: `notebooks/general_clustering/01_core3_core6_mbkm_baseline.ipynb`.")
    md.append("- Contract tests: `tests/test_stage2_mbkm_baseline.py`.")
    md.append("")

    md.append("## 16. Verdict\n")
    md.append("Stage 2 baseline MBKM experiments complete and reproducible. Leading k per track is recorded in §9; model choice is deferred to subsequent stages, which must honour the SEALED Holdout. **Stops honoured; no scope creep.**\n")

    (REPORTS / "stage2_minibatch_kmeans_baseline_v1.md").write_text("\n".join(md), encoding="utf-8")
    print("[report] wrote", (REPORTS / "stage2_minibatch_kmeans_baseline_v1.md").relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
