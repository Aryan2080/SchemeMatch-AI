"""Stage 4A — TPE/Bayesian hyperparameter optimisation of the project
MiniBatch K-Means on CORE_3 k=5 and CORE_6 k=4.

Runs in the isolated .venv_optuna environment.

Discovery-only objective:
  * Split Discovery into a fitting subset (70%) and an internal evaluation
    subset (30%) using a fixed seed.  The evaluation subset never updates
    centroids.
  * One trial = fit MBKM with the trial's parameters on the fitting subset
    using a fixed MBKM seed (20,261,109) → apply frozen centroids to the
    evaluation subset → compute mean silhouette on a deterministic 10k
    sub-sample with 1,000 sample points.
  * Constraint rejection: if any cluster is empty on the evaluation subset
    or the minimum cluster size falls below 0.5% of the evaluation subset,
    return penalty value -1.0 so the trial cannot win.
  * Inertia per observation on the evaluation subset is recorded as a
    tie-break diagnostic.

Validation / Holdout are NEVER touched by the trial objective.  Finalist
refits and official Validation evaluation happen in a separate downstream
step (`run_stage4a_finalist_refit.py`).
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import optuna
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.clustering import MiniBatchKMeans, silhouette_sampled  # noqa: E402
from optimization.objective import assign_labels  # noqa: E402

CFG = json.loads((ROOT / "configs/optimization/tpe/stage4a_tpe_config_v1.json").read_text())
KEY_COLS = ["fsu", "segno", "sss", "estno"]

TRACKS = {
    "core3": {
        "discovery": ROOT / "data/processed/general_clustering/matrices/core3_discovery.parquet",
        "features": [
            "receipts_component_sum_rs__scaled",
            "employment_total_headcount__scaled",
            "tenure_under_current_owner_at_location__scaled",
        ],
        "k": 5,
    },
    "core6": {
        "discovery": ROOT / "data/processed/general_clustering/matrices/core6_discovery.parquet",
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

STORAGE_DIR = ROOT / "models" / "optimized" / "tpe"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR = ROOT / "reports" / "optimization" / "tpe"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def _sha16(p: Path) -> str:
    with open(p, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()[:16]


def _load_discovery(track: str) -> tuple[np.ndarray, int]:
    cfg = TRACKS[track]
    df = pd.read_parquet(cfg["discovery"])
    X = df[cfg["features"]].to_numpy(dtype=np.float64)
    return X, len(X)


def _internal_split(n: int, seed: int, fit_frac: float) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    perm = rng.permutation(n)
    cut = int(round(fit_frac * n))
    return np.sort(perm[:cut]), np.sort(perm[cut:])


def _objective_factory(track: str, X: np.ndarray, fit_idx: np.ndarray, eval_idx: np.ndarray):
    k = TRACKS[track]["k"]
    obj_cfg = CFG["objective"]
    ss_ss = obj_cfg["silhouette_subsample"]
    ss_n = obj_cfg["silhouette_sample_size"]
    ss_seed = obj_cfg["silhouette_seed"]
    min_floor = obj_cfg["min_cluster_size_pct_of_internal_eval"]
    penalty = obj_cfg["penalty_for_constraint_violation"]
    fit_seed = int(CFG["tracks"][track]["fit_seed"])
    X_fit = X[fit_idx]
    X_eval = X[eval_idx]
    n_eval = len(X_eval)
    # Deterministic eval sub-sample for silhouette (same keys across all trials)
    rng = np.random.default_rng(ss_seed)
    sub = np.sort(rng.choice(n_eval, size=min(ss_ss, n_eval), replace=False))
    X_eval_sub = X_eval[sub]

    def objective(trial: optuna.Trial) -> float:
        sp = CFG["search_space"]
        bs = trial.suggest_int("batch_size", int(sp["batch_size"]["low"]), int(sp["batch_size"]["high"]), log=True)
        mi = trial.suggest_int("max_iter", int(sp["max_iter"]["low"]), int(sp["max_iter"]["high"]))
        tol = trial.suggest_float("tol", float(sp["tol"]["low"]), float(sp["tol"]["high"]), log=True)
        rr = trial.suggest_float("reassignment_ratio", float(sp["reassignment_ratio"]["low"]), float(sp["reassignment_ratio"]["high"]), log=True)
        mni = trial.suggest_int("max_no_improvement", int(sp["max_no_improvement"]["low"]), int(sp["max_no_improvement"]["high"]))

        t0 = time.perf_counter()
        try:
            model = MiniBatchKMeans(
                n_clusters=k,
                seed=fit_seed,
                batch_size=bs,
                max_iter=mi,
                tol=tol,
                reassignment_ratio=rr,
                max_no_improvement=mni,
            )
            model.fit(X_fit)
        except Exception as e:
            trial.set_user_attr("error", str(e))
            return float(penalty)
        fit_s = time.perf_counter() - t0

        labels_eval = assign_labels(X_eval, model.centers_)
        # Evaluate SSE per obs
        diff = X_eval - model.centers_[labels_eval]
        eval_inertia = float((diff * diff).sum())
        eval_inertia_per_obs = eval_inertia / n_eval

        uniq, cnt = np.unique(labels_eval, return_counts=True)
        min_c = int(cnt.min()) if cnt.size else 0
        n_nonempty = int((cnt > 0).sum())
        if n_nonempty < k or min_c < min_floor * n_eval:
            trial.set_user_attr("rejected", True)
            trial.set_user_attr("min_cluster_size", min_c)
            trial.set_user_attr("n_nonempty", n_nonempty)
            trial.set_user_attr("eval_inertia_per_obs", eval_inertia_per_obs)
            trial.set_user_attr("fit_seconds", fit_s)
            return float(penalty)

        # Silhouette on deterministic sub-sample (reuse sub idx)
        labels_sub = labels_eval[sub]
        try:
            sil = silhouette_sampled(X_eval_sub, labels_sub, sample_size=ss_n, seed=ss_seed)["silhouette"]
        except Exception as e:
            trial.set_user_attr("silhouette_error", str(e))
            return float(penalty)

        trial.set_user_attr("rejected", False)
        trial.set_user_attr("min_cluster_size", min_c)
        trial.set_user_attr("n_nonempty", n_nonempty)
        trial.set_user_attr("eval_inertia_per_obs", eval_inertia_per_obs)
        trial.set_user_attr("fit_seconds", fit_s)
        trial.set_user_attr("n_iter", int(model.n_iter_))
        trial.set_user_attr("converged", bool(model.converged_))
        return float(sil)

    return objective


def run_study_for_track(track: str) -> dict:
    X, n = _load_discovery(track)
    fit_idx, eval_idx = _internal_split(n, CFG["internal_split"]["sample_seed"], CFG["internal_split"]["fit_fraction"])
    assert set(fit_idx).isdisjoint(set(eval_idx)), f"{track}: internal split overlap"

    matrix_sha = _sha16(TRACKS[track]["discovery"])
    storage_path = STORAGE_DIR / f"stage4a_{track}.sqlite"
    if storage_path.exists():
        storage_path.unlink()
    storage = optuna.storages.RDBStorage(url=f"sqlite:///{storage_path}")
    sampler_cfg = CFG["sampler"]
    sampler = optuna.samplers.TPESampler(
        seed=int(sampler_cfg["seed"]),
        n_startup_trials=int(sampler_cfg["n_startup_trials"]),
        multivariate=bool(sampler_cfg["multivariate"]),
        group=bool(sampler_cfg["group"]),
        warn_independent_sampling=bool(sampler_cfg["warn_independent_sampling"]),
        constant_liar=bool(sampler_cfg["constant_liar"]),
    )
    study = optuna.create_study(
        study_name=f"stage4a_{track}",
        storage=storage,
        sampler=sampler,
        direction="maximize",
        load_if_exists=False,
    )

    objective = _objective_factory(track, X, fit_idx, eval_idx)
    optuna.logging.set_verbosity(optuna.logging.WARNING)

    t0 = time.perf_counter()
    study.optimize(objective, n_trials=int(CFG["n_trials_per_track"]), show_progress_bar=False, gc_after_trial=True)
    wall = time.perf_counter() - t0
    print(f"[tpe/{track}] completed {len(study.trials)} trials in {wall:.1f}s; best value={study.best_value:.6f}", flush=True)

    # Persist all trials
    rows = []
    for t in study.trials:
        row = {
            "trial_number": t.number,
            "state": t.state.name,
            "value": t.value if t.value is not None else float("nan"),
            **t.params,
            **{f"attr_{k}": v for k, v in t.user_attrs.items()},
        }
        rows.append(row)
    trials_df = pd.DataFrame(rows)
    trials_df.insert(0, "track", track)
    trials_df.to_csv(REPORTS_DIR / f"stage4a_{track}_all_trials.csv", index=False)

    # Shortlist finalists (top-3 valid)
    valid = trials_df[(trials_df["state"] == "COMPLETE") & (trials_df.get("attr_rejected", False) != True)].copy()
    if "attr_eval_inertia_per_obs" in valid.columns:
        valid = valid.sort_values(by=["value", "attr_eval_inertia_per_obs"], ascending=[False, True])
    else:
        valid = valid.sort_values(by="value", ascending=False)
    top = valid.head(int(CFG["finalist_count"]))
    top_records = []
    for _, r in top.iterrows():
        rec = {
            "track": track,
            "trial_number": int(r["trial_number"]),
            "objective_value_silhouette": float(r["value"]),
            "eval_inertia_per_obs": float(r.get("attr_eval_inertia_per_obs", float("nan"))),
            "batch_size": int(r["batch_size"]),
            "max_iter": int(r["max_iter"]),
            "tol": float(r["tol"]),
            "reassignment_ratio": float(r["reassignment_ratio"]),
            "max_no_improvement": int(r["max_no_improvement"]),
            "n_iter": int(r.get("attr_n_iter", 0)),
            "min_cluster_size": int(r.get("attr_min_cluster_size", 0)),
            "fit_seconds": float(r.get("attr_fit_seconds", 0.0)),
            "matrix_sha_discovery": matrix_sha,
            "optuna_version": CFG["optuna_version"],
            "sampler_config": CFG["sampler"],
        }
        top_records.append(rec)

    storage.remove_session()

    return {
        "track": track,
        "n_trials": len(study.trials),
        "n_complete": int((trials_df["state"] == "COMPLETE").sum()),
        "n_rejected": int((trials_df.get("attr_rejected", False) == True).sum()),
        "best_value": float(study.best_value),
        "best_params": dict(study.best_params),
        "wall_seconds": wall,
        "matrix_sha_discovery": matrix_sha,
        "storage_path": str(storage_path.relative_to(ROOT)),
        "sampler_seed": int(sampler_cfg["seed"]),
        "optuna_version": CFG["optuna_version"],
        "finalists": top_records,
    }


def main() -> int:
    summary = {}
    all_finalists = []
    for track in ["core3", "core6"]:
        print(f"[stage4a] study for {track}", flush=True)
        res = run_study_for_track(track)
        summary[track] = res
        all_finalists.extend(res["finalists"])
        (REPORTS_DIR / f"stage4a_{track}_study_summary.json").write_text(json.dumps(res, indent=2, default=str))

    pd.DataFrame(all_finalists).to_csv(REPORTS_DIR / "stage4a_finalists.csv", index=False)
    (REPORTS_DIR / "stage4a_study_overview.json").write_text(json.dumps(summary, indent=2, default=str))
    print(f"[stage4a] DONE; outputs under {REPORTS_DIR.relative_to(ROOT)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
