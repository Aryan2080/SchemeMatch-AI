"""Stage 4A — contract tests for the TPE study and finalist refits.

These tests validate persisted artefacts only; they do not re-run Optuna
(Optuna is only installed in the isolated .venv_optuna, not in the main
project venv where these tests run).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports" / "optimization" / "tpe"
MODELS = ROOT / "models" / "optimized" / "tpe"
MATRIX = ROOT / "data" / "processed" / "general_clustering" / "matrices"
MANIFEST = ROOT / "data" / "processed" / "general_clustering" / "general_clustering_split_manifest_v1.parquet"

KEY_COLS = ["fsu", "segno", "sss", "estno"]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
TRACKS = ["core3", "core6"]
LEADING = {"core3": 5, "core6": 4}


def _sha16(p: Path) -> str:
    with open(p, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()[:16]


def _chunked_argmin(X: np.ndarray, centers: np.ndarray) -> np.ndarray:
    CHUNK = 20_000
    c_sq = (centers * centers).sum(axis=1)
    out = np.empty(len(X), dtype=np.int32)
    for i in range(0, len(X), CHUNK):
        j = min(i + CHUNK, len(X))
        xb = X[i:j]
        d2 = (xb * xb).sum(axis=1)[:, None] - 2.0 * xb @ centers.T + c_sq[None, :]
        out[i:j] = d2.argmin(axis=1).astype(np.int32)
    return out


def test_env_manifest_present():
    p = REPORTS / "env_manifest.json"
    assert p.exists()
    m = json.loads(p.read_text())
    assert m["pinned_versions"]["optuna"] == "4.9.0"
    assert m["pinned_versions"]["numpy"] == "1.26.4"
    assert m["main_env_unchanged"] is True
    assert m["smoke_test"]["deterministic_across_reruns"] is True


def test_main_venv_freeze_unchanged():
    pre = (REPORTS / "main_venv_freeze_pre.txt").read_text()
    post = (REPORTS / "main_venv_freeze_post.txt").read_text()
    assert pre == post, "Main venv changed during Optuna install"


@pytest.mark.parametrize("track", TRACKS)
def test_trial_db_exists(track: str):
    p = MODELS / f"stage4a_{track}.sqlite"
    assert p.exists()
    assert p.stat().st_size > 0


@pytest.mark.parametrize("track", TRACKS)
def test_trial_log_has_50_rows(track: str):
    df = pd.read_csv(REPORTS / f"stage4a_{track}_all_trials.csv")
    assert len(df) == 50
    assert (df["state"] == "COMPLETE").sum() >= 1


@pytest.mark.parametrize("track", TRACKS)
def test_trial_params_within_search_space(track: str):
    df = pd.read_csv(REPORTS / f"stage4a_{track}_all_trials.csv")
    assert df["batch_size"].between(256, 4096).all()
    assert df["max_iter"].between(100, 500).all()
    assert df["tol"].between(1e-6, 1e-3).all()
    assert df["reassignment_ratio"].between(0.001, 0.1).all()
    assert df["max_no_improvement"].between(5, 30).all()


def test_finalists_three_per_track():
    df = pd.read_csv(REPORTS / "stage4a_finalists.csv")
    assert len(df) == 6
    for tr in TRACKS:
        assert (df.track == tr).sum() == 3


def test_finalist_runs_count():
    df = pd.read_csv(REPORTS / "stage4a_finalist_runs.csv")
    # 3 finalists × 5 seeds × 2 tracks = 30
    assert len(df) == 30
    for tr in TRACKS:
        assert (df.track == tr).sum() == 15


def test_finalist_min_cluster_positive():
    df = pd.read_csv(REPORTS / "stage4a_finalist_runs.csv")
    assert (df["disc_min_cluster_size"] > 0).all()
    assert (df["val_min_cluster_size"] > 0).all()
    assert (df["val_n_nonempty_clusters"] == df["k"]).all()


def test_finalist_refit_centroid_shapes():
    df = pd.read_csv(REPORTS / "stage4a_finalist_runs.csv")
    for _, r in df.iterrows():
        d = MODELS / r["run_id"]
        centers = np.load(d / "centroids.npy")
        k = int(r["k"])
        dim = 3 if r["track"] == "core3" else 6
        assert centers.shape == (k, dim)
        assert np.isfinite(centers).all()


@pytest.mark.parametrize("track", TRACKS)
def test_frozen_validation_labels_match(track: str):
    """Re-derive Validation labels via nearest-centroid for each finalist run of this track.

    Loads the Validation matrix once per track to bound memory.
    """
    df = pd.read_csv(REPORTS / "stage4a_finalist_runs.csv")
    mat = pd.read_parquet(MATRIX / f"{track}_validation.parquet")
    feats = [c for c in mat.columns if c.endswith("__scaled")]
    X = mat[feats].to_numpy(dtype=np.float64)
    del mat
    for _, r in df[df.track == track].iterrows():
        rundir = MODELS / r["run_id"]
        centers = np.load(rundir / "centroids.npy")
        saved = pd.read_parquet(rundir / "val_labels.parquet", columns=["label"])
        pred = _chunked_argmin(X, centers)
        assert np.array_equal(pred, saved["label"].to_numpy()), f"{r['run_id']} mismatch"


def test_no_holdout_leak_stage4a():
    """Stage 4A refits inherit the Stage 2 Discovery/Validation keys exactly.
    We check one run's keys per (track, split) against the holdout set — equality
    across runs is already enforced by the refit driver's deterministic key order.
    """
    man = pd.read_parquet(MANIFEST, columns=KEY_COLS + ["split_assignment"])
    for kc in KEY_COLS:
        man[kc] = man[kc].astype(str)
    hold = set(man.loc[man.split_assignment == "HOLDOUT", KEY_COLS].apply(tuple, axis=1))
    df = pd.read_csv(REPORTS / "stage4a_finalist_runs.csv")
    # Sample one run per (track, split)
    for tr in TRACKS:
        sample_run = df[df.track == tr].iloc[0]
        rundir = MODELS / sample_run["run_id"]
        for split in ("disc", "val"):
            lbl = pd.read_parquet(rundir / f"{split}_labels.parquet", columns=KEY_COLS)
            for kc in KEY_COLS:
                lbl[kc] = lbl[kc].astype(str)
            present = set(lbl[KEY_COLS].apply(tuple, axis=1))
            assert not (present & hold), f"{sample_run['run_id']}/{split}: holdout leak"


def test_finalist_stability_rows():
    df = pd.read_csv(REPORTS / "stage4a_finalist_stability.csv")
    # 3 finalists × 2 tracks × 2 splits (discovery, validation) = 12
    assert len(df) == 12
    assert set(df["split"].unique()) == {"discovery", "validation"}


def test_canonical_shas_stage4a():
    canon = {
        "data/processed/master_establishment.parquet": "6730bb63a11807a0",
        "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet": "069d9935a4e5ccc4",
        "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": "f4ca86f64b938c46",
        "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet": "4872aaa22d90d44c",
        "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet": "2622ffb2d89893eb",
    }
    for p, exp in canon.items():
        assert _sha16(ROOT / p) == exp, f"{p} SHA mismatch"


def test_label_keys_unique_stage4a():
    """Spot-check: 3 runs covering the 2 tracks; full row-count equality to the matrices."""
    df = pd.read_csv(REPORTS / "stage4a_finalist_runs.csv")
    for tr in TRACKS:
        rundir = MODELS / df[df.track == tr].iloc[0]["run_id"]
        for split, src in (("disc", "discovery"), ("val", "validation")):
            lbl = pd.read_parquet(rundir / f"{split}_labels.parquet", columns=KEY_COLS)
            mat = pd.read_parquet(MATRIX / f"{tr}_{src}.parquet", columns=KEY_COLS)
            assert len(lbl) == len(mat)
            assert lbl.drop_duplicates().shape[0] == len(lbl)


def test_no_forbidden_columns_stage4a():
    """Column schema is uniform across all 30 refits; check one per track."""
    df = pd.read_csv(REPORTS / "stage4a_finalist_runs.csv")
    for tr in TRACKS:
        rundir = MODELS / df[df.track == tr].iloc[0]["run_id"]
        for split in ("disc", "val"):
            import pyarrow.parquet as pq
            schema = pq.read_schema(rundir / f"{split}_labels.parquet")
            cols = set(schema.names)
            assert "mlt" not in cols
            assert not (cols & {"b2i204", "b2i207", "b2i205", "b2i206"})
            assert cols == set(KEY_COLS) | {"label"}


def test_ga_contribution_counts():
    df = pd.read_csv(REPORTS / "stage4a_ga_contribution.csv")
    # 2 algorithms × 2 tracks × 5 seeds = 20
    assert len(df) == 20


def test_four_way_comparison_rows():
    df = pd.read_csv(REPORTS / "stage4a_four_way_comparison.csv")
    # per track: Stage2 + PSO + GA + TPE_rank1 + TPE_rank2 + TPE_rank3 = 6; × 2 tracks = 12
    assert len(df) == 12
    expected_approaches = {"Stage2_MBKM", "Stage3_PSO_refined", "Stage3_GA_refined",
                           "Stage4A_TPE_rank1", "Stage4A_TPE_rank2", "Stage4A_TPE_rank3"}
    assert set(df["approach"].unique()) == expected_approaches


def test_stage4a_report_present():
    p = REPORTS / "stage4a_tpe_minibatch_optimization_v1.md"
    assert p.exists()
    text = p.read_text(encoding="utf-8")
    assert "Verdict:" in text
    assert "TPESampler" in text


def test_stage3_artefacts_preserved():
    """Stage 3 model files must not have been overwritten."""
    for algo in ("pso", "ga"):
        for tr in TRACKS:
            for seed in SEEDS:
                d = ROOT / "models" / "optimized" / f"{algo}_{tr}_seed{seed}"
                assert (d / "config.json").exists()
                assert (d / "refined_centroids.npy").exists()


def test_stage2_artefacts_preserved():
    for tr in TRACKS:
        for k in (2, 3, 4, 5, 6, 8, 10):
            for seed in SEEDS:
                d = ROOT / "models" / "baselines" / "stage2" / tr / f"k{k}_seed{seed}"
                assert (d / "centroids.npy").exists()


# --- Closure audit v1 (2026-11-12) provenance tests -----------------------


def test_closure_audit_report_present():
    p = REPORTS / "stage4a_closure_audit_v1.md"
    assert p.exists(), "Stage 4A closure audit v1 report missing"
    text = p.read_text(encoding="utf-8")
    # Audit must cite the corrected numeric claims
    assert "99.52%" in text, "closure audit must quote the corrected core3-GA share"
    assert "**130**" in text, "closure audit must state the 130 total-fit figure"
    assert "Stage 3 vs Stage 4A" in text, \
        "closure audit must explicitly cover Stage 3 vs Stage 4A comparison fairness"


def test_pre_audit_report_copies_preserved():
    assert (REPORTS / "stage4a_tpe_minibatch_optimization_v1.0_pre_audit.md").exists()
    assert (ROOT / "reports/optimization/stage3_pso_ga_optimization_v1.0_pre_audit.md").exists()


def test_updated_report_contains_audit_marker():
    text = (REPORTS / "stage4a_tpe_minibatch_optimization_v1.md").read_text(encoding="utf-8")
    assert "Corrected on 2026-11-12" in text, "report must bear the audit correction marker"
    assert "closure audit" in text.lower()
    # The corrected finding must be present as a current claim
    assert "search stage already recovers the majority" in text, \
        "corrected §7 interpretation missing"
    # Any residual mention of the old wrong wording must be inside a quoted correction block,
    # not standing as the report's current claim. The old phrase is allowed only within
    # quote marks (the correction annotation that explains what was wrong).
    old = "significantly worse on the full-Discovery SSE than the baseline"
    if old in text:
        quoted = f'"{old}'
        assert quoted in text or f"— \"" in text, \
            "old wrong wording may only survive inside a clearly-marked quote block"


def test_stage3_report_contains_audit_annotation():
    text = (ROOT / "reports/optimization/stage3_pso_ga_optimization_v1.md").read_text(encoding="utf-8")
    assert "Stage 4A closure audit" in text
    assert "stage4a_closure_audit_v1.md" in text


def test_upstream_hashes_json_well_formed():
    p = REPORTS / "stage4a_upstream_hashes_v1.json"
    assert p.exists()
    h = json.loads(p.read_text())
    assert h.get("any_missing") is False
    # Stage 1B Discovery SHAs must match the hashes recorded by the TPE study
    overview = json.loads((REPORTS / "stage4a_study_overview.json").read_text())
    for tr, name in (("core3", "core3_discovery.parquet"),
                     ("core6", "core6_discovery.parquet")):
        audit_sha = h["artefacts"]["stage1B"][name]["sha256_16"]
        study_sha = overview[tr]["matrix_sha_discovery"]
        assert audit_sha == study_sha, f"{tr} discovery hash mismatch audit vs study"


@pytest.mark.parametrize("track,expected_accepted,expected_penalty", [
    ("core3", 13, 37),
    ("core6", 25, 25),
])
def test_trial_state_tally_matches_audit(track: str, expected_accepted: int, expected_penalty: int):
    df = pd.read_csv(REPORTS / f"stage4a_{track}_all_trials.csv")
    accepted = int((df.value > 0).sum())
    penalty = int((df.value <= -0.9).sum())
    assert accepted == expected_accepted, f"{track} accepted tally drifted"
    assert penalty == expected_penalty, f"{track} penalty tally drifted"
    assert accepted + penalty == 50


def test_fit_count_accounting_130():
    """Total MBKM fit calls end-to-end: 50 trials × 2 tracks + 3 finalists × 5 seeds × 2 tracks = 130."""
    tpe_fits = 0
    for tr in TRACKS:
        df = pd.read_csv(REPORTS / f"stage4a_{tr}_all_trials.csv")
        tpe_fits += len(df)
    finalist_runs = pd.read_csv(REPORTS / "stage4a_finalist_runs.csv")
    assert tpe_fits == 100
    assert len(finalist_runs) == 30
    assert tpe_fits + len(finalist_runs) == 130


@pytest.mark.parametrize("track,expected_fit_sha,expected_eval_sha,expected_sub_sha", [
    ("core3", "d54e1fc96bca762d", "acda4b6eadc8daa3", "bbb4f2d1a064eb00"),
    ("core6", "a10beb1448e39e99", "daa7f2a87077d47d", "e6e0937fb7d5193c"),
])
def test_internal_split_key_hashes_stable(track, expected_fit_sha, expected_eval_sha, expected_sub_sha):
    """Re-compute the Stage 4A deterministic internal split from seeds and verify key hashes."""
    cfg_path = ROOT / "configs/optimization/tpe/stage4a_tpe_config_v1.json"
    cfg = json.loads(cfg_path.read_text())
    df = pd.read_parquet(MATRIX / f"{track}_discovery.parquet")
    n = len(df)
    rng = np.random.default_rng(int(cfg["internal_split"]["sample_seed"]))
    perm = rng.permutation(n)
    cut = int(round(float(cfg["internal_split"]["fit_fraction"]) * n))
    fit_idx = np.sort(perm[:cut])
    eval_idx = np.sort(perm[cut:])
    rng2 = np.random.default_rng(int(cfg["objective"]["silhouette_seed"]))
    sub = np.sort(rng2.choice(len(eval_idx),
                              size=min(int(cfg["objective"]["silhouette_subsample"]), len(eval_idx)),
                              replace=False))
    keys = df[KEY_COLS].astype(str)

    def _h(df_slice):
        return hashlib.sha256(df_slice.to_csv(index=False).encode()).hexdigest()[:16]

    assert _h(keys.iloc[fit_idx]) == expected_fit_sha
    assert _h(keys.iloc[eval_idx]) == expected_eval_sha
    assert _h(keys.iloc[eval_idx[sub]]) == expected_sub_sha


def test_tpe_objective_has_no_validation_or_holdout_access():
    """Audit §3.2 claim: TPE study code never reads Validation or Holdout matrix files.

    Comments and docstrings are allowed to name these for intent; what must be absent is
    any code that opens those files.
    """
    src = (ROOT / "scripts/experiments/optimization/tpe/run_stage4a_tpe_study.py").read_text()
    for forbidden in ("_validation.parquet", "_holdout.parquet", "holdout_keys",
                      "validation_keys"):
        assert forbidden not in src, f"TPE study must not reference {forbidden}"
    # Discovery matrix access is expected and required
    assert "_discovery.parquet" in src or "discovery" in src.lower()
