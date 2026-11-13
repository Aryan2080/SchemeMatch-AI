"""Stage 2B — Contract tests on the frozen Stage 2B outputs.

These tests do NOT refit models and do NOT read Holdout feature values.
They validate: inventory consistency, pairwise ARI column completeness,
label-file key uniqueness, frozen-centroid Validation reassignment
(spot-check: nearest-centroid labels on Validation match saved labels),
metric sanity, convergence classification, cluster-size calculations,
key uniqueness, Holdout seal, and artefact SHA consistency.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "reports" / "general_clustering" / "baselines" / "stage2b"
MODELS = ROOT / "models" / "baselines" / "stage2"
LABELS = ROOT / "data" / "processed" / "general_clustering" / "baselines" / "stage2"
MATRIX = ROOT / "data" / "processed" / "general_clustering" / "matrices"
MANIFEST = ROOT / "data" / "processed" / "general_clustering" / "general_clustering_split_manifest_v1.parquet"

KEY_COLS = ["fsu", "segno", "sss", "estno"]
TRACKS = ["core3", "core6"]
K_VALUES = [2, 3, 4, 5, 6, 8, 10]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
LEADING = {"core3": 5, "core6": 4}
PREDICT_CHUNK = 20_000


def _sha16(p: Path) -> str:
    with open(p, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()[:16]


def _chunked_argmin(X, centers):
    out = np.empty(len(X), dtype=np.int32)
    c_sq = (centers * centers).sum(axis=1)
    for i in range(0, len(X), PREDICT_CHUNK):
        j = min(i + PREDICT_CHUNK, len(X))
        xb = X[i:j]
        x_sq = (xb * xb).sum(axis=1)
        cross = xb @ centers.T
        d2 = x_sq[:, None] - 2.0 * cross + c_sq[None, :]
        out[i:j] = d2.argmin(axis=1).astype(np.int32)
    return out


# 1. Run inventory consistency
def test_inventory_covers_70_runs():
    inv = pd.read_csv(CSV / "stage2b_run_inventory.csv")
    assert len(inv) == 70
    assert set(inv.track.unique()) == {"core3", "core6"}
    assert set(inv[inv.track == "core3"].k.unique()) == set(K_VALUES)
    assert set(inv[inv.track == "core3"].seed.unique()) == set(SEEDS)
    assert inv.artefacts_present.all()


def test_inventory_centroid_shapes():
    inv = pd.read_csv(CSV / "stage2b_run_inventory.csv")
    for _, r in inv.iterrows():
        shape = eval(r["centroids_shape"]) if isinstance(r["centroids_shape"], str) else r["centroids_shape"]
        d = 3 if r.track == "core3" else 6
        assert shape == (int(r.k), d), f"bad centroid shape for {r.run_id}: {shape}"


# 2. Pairwise ARI completeness and bounds
@pytest.mark.parametrize("track", TRACKS)
@pytest.mark.parametrize("split", ["discovery", "validation"])
def test_pairwise_ari_rows(track: str, split: str):
    df = pd.read_csv(CSV / "stage2b_pairwise_ari_details.csv")
    sub = df[(df.track == track) & (df.split == split)]
    # 7 k × C(5,2)=10 pairs = 70
    assert len(sub) == 70, f"{track}/{split}: {len(sub)} rows"
    assert (sub.ari.between(-1.0001, 1.0001)).all()
    assert (sub.nmi.between(-0.0001, 1.0001)).all()


@pytest.mark.parametrize("track", TRACKS)
@pytest.mark.parametrize("k", K_VALUES)
def test_stability_mean_matches_details(track: str, k: int):
    detail = pd.read_csv(CSV / "stage2b_pairwise_ari_details.csv")
    agg_d = pd.read_csv(CSV / "stage2b_discovery_stability.csv")
    agg_v = pd.read_csv(CSV / "stage2b_validation_stability.csv")
    for split, agg in (("discovery", agg_d), ("validation", agg_v)):
        aris = detail[(detail.track == track) & (detail.split == split) & (detail.k == k)].ari.to_numpy()
        row = agg[(agg.track == track) & (agg.k == k)].iloc[0]
        assert float(row.n_pairs) == 10
        assert np.isclose(float(row.mean_ari), float(aris.mean()), atol=1e-10)
        assert np.isclose(float(row.min_ari), float(aris.min()), atol=1e-10)
        assert np.isclose(float(row.max_ari), float(aris.max()), atol=1e-10)


# 3. Label file schema and key uniqueness
@pytest.mark.parametrize("track", TRACKS)
def test_labels_keys_unique(track: str):
    for split in ("discovery", "validation"):
        df = pd.read_parquet(LABELS / f"{track}_{split}_labels.parquet")
        for kc in KEY_COLS:
            assert df[kc].dtype == object
        key_pairs = df[KEY_COLS].apply(tuple, axis=1)
        assert len(key_pairs) == key_pairs.nunique(), f"{track}/{split} keys not unique"


@pytest.mark.parametrize("track", TRACKS)
def test_label_cols_present(track: str):
    for split in ("discovery", "validation"):
        df = pd.read_parquet(LABELS / f"{track}_{split}_labels.parquet")
        label_cols = {c for c in df.columns if c.startswith("k")}
        expected = {f"k{k}_seed{s}" for k in K_VALUES for s in SEEDS}
        assert label_cols == expected


# 4. Frozen-centroid validation reassignment — spot-check leading configs
@pytest.fixture(scope="module")
def _val_matrix_and_labels():
    out = {}
    for tr in TRACKS:
        mat = pd.read_parquet(MATRIX / f"{tr}_validation.parquet")
        feats = [c for c in mat.columns if c.endswith("__scaled")]
        X = mat[feats].to_numpy(dtype=np.float64)
        saved = pd.read_parquet(LABELS / f"{tr}_validation_labels.parquet")
        out[tr] = (X, saved)
    return out


@pytest.mark.parametrize("track", TRACKS)
@pytest.mark.parametrize("seed", SEEDS)
def test_frozen_centroid_validation_leading(track: str, seed: int, _val_matrix_and_labels):
    """Leading-k Validation labels match nearest-centroid from saved Discovery centroids."""
    k = LEADING[track]
    X, saved = _val_matrix_and_labels[track]
    centers = np.load(MODELS / track / f"k{k}_seed{seed}" / "centroids.npy")
    pred = _chunked_argmin(X, centers)
    saved_col = saved[f"k{k}_seed{seed}"].to_numpy()
    assert np.array_equal(pred, saved_col)


# 5. Validation metric sanity
def test_validation_metrics_rows():
    df = pd.read_csv(CSV / "stage2b_validation_metrics.csv")
    assert len(df) == 70
    assert (df.val_mean_centroid_distance >= 0).all()
    assert (df.val_mean_assignment_margin >= 0).all()
    assert (df.val_inertia > 0).all()
    assert (df.val_n_nonempty_clusters > 0).all()


def test_validation_subsample_matches_metric():
    df = pd.read_csv(CSV / "stage2b_validation_metrics.csv")
    assert (df.val_sample_subsample_size == 15_000).all() | (df.val_sample_subsample_size <= 15_000).all()
    assert (df.val_sample_seed_subsample == 20_261_200).all()


# 6. Profile reconciliation
def test_profile_drift_leading_only():
    d = pd.read_csv(CSV / "stage2b_discovery_validation_profile_drift.csv")
    for tr, k in LEADING.items():
        sub = d[(d.track == tr) & (d.k == k)]
        n_feats = 3 if tr == "core3" else 6
        expected = 5 * k * n_feats
        assert len(sub) == expected, f"{tr} k={k}: {len(sub)} vs {expected}"
        # drift magnitudes
        assert sub["smd_val_minus_disc_scaled"].abs().max() <= 0.2, "SMD >0.2 is unusually large"


# 7. Convergence classification sanity
def test_convergence_reasons_valid():
    conv = pd.read_csv(CSV / "stage2b_convergence_diagnostics.csv")
    assert len(conv) == 70
    valid = {"CONVERGED_BY_TOLERANCE", "STOPPED_BY_PATIENCE", "STOPPED_BY_MAX_ITER", "FAILED_OR_INTERRUPTED"}
    assert set(conv.termination_reason.unique()) <= valid
    # All iterations recorded below max_iter_config
    assert (conv.n_iter < conv.max_iter_config).all()


# 8. Cluster-size diagnostics
def test_cluster_size_disc_sums():
    cs = pd.read_csv(CSV / "stage2b_cluster_size_diagnostics.csv")
    # For each (track, k, seed), discovery cluster counts sum to the track's N
    for (tr, k, seed), sub in cs.groupby(["track", "k", "seed"]):
        n_disc = 475_971 if tr == "core3" else 463_255
        n_val = 101_994 if tr == "core3" else 99_255
        assert int(sub.discovery_n.sum()) == n_disc, f"{tr}/{k}/{seed}: disc sum {sub.discovery_n.sum()} != {n_disc}"
        assert int(sub.validation_n.sum()) == n_val, f"{tr}/{k}/{seed}: val sum {sub.validation_n.sum()} != {n_val}"


def test_leading_configs_no_floor_breach():
    cs = pd.read_csv(CSV / "stage2b_cluster_size_diagnostics.csv")
    for tr, k in LEADING.items():
        sub = cs[(cs.track == tr) & (cs.k == k)]
        assert not sub.disc_below_0p5pct_floor.any(), f"{tr} k={k} has disc floor breach"
        assert not sub.below_0p5pct_floor.any(), f"{tr} k={k} has val floor breach"


# 9. Holdout seal
def test_holdout_seal_stage2b():
    man = pd.read_parquet(MANIFEST)
    for kc in KEY_COLS:
        man[kc] = man[kc].astype(str)
    hold = set(man.loc[man.split_assignment == "HOLDOUT", KEY_COLS].apply(tuple, axis=1))
    for tr in TRACKS:
        for split in ("discovery", "validation"):
            lbl = pd.read_parquet(LABELS / f"{tr}_{split}_labels.parquet")
            for kc in KEY_COLS:
                lbl[kc] = lbl[kc].astype(str)
            present = set(lbl[KEY_COLS].apply(tuple, axis=1))
            assert not (present & hold), f"{tr}/{split} holdout leak"


# 10. Artefact integrity
def test_canonical_shas_stage2b():
    integ = pd.read_csv(CSV / "stage2b_artifact_integrity.csv")
    canon = integ[integ.role == "canonical_baseline"]
    assert len(canon) == 5
    assert bool(canon["match"].all()), f"canonical mismatch: {canon}"


def test_stage2_labels_sha_match_integrity():
    integ = pd.read_csv(CSV / "stage2b_artifact_integrity.csv")
    for tr in TRACKS:
        for split in ("discovery", "validation"):
            rel = f"data/processed/general_clustering/baselines/stage2/{tr}_{split}_labels.parquet"
            row = integ[integ.path == rel].iloc[0]
            observed = _sha16(ROOT / rel)
            assert row.observed_sha == observed


# 11. Report + notebook presence
def test_stage2b_report_present():
    p = ROOT / "reports" / "general_clustering" / "baselines" / "stage2b_validation_diagnostics_v1.md"
    assert p.exists()
    text = p.read_text(encoding="utf-8")
    assert "READY FOR STAGE 3 OPTIMISATION" in text
    assert "STOPPED_BY_PATIENCE" in text


def test_stage2b_notebook_executed():
    p = ROOT / "notebooks" / "general_clustering" / "02_stage2_baseline_validation_diagnostics.ipynb"
    assert p.exists()
    nb = json.loads(p.read_text(encoding="utf-8"))
    # At least one code cell should have an output after execution
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    has_outputs = any(c.get("outputs") for c in code_cells)
    assert has_outputs, "notebook appears unexecuted (no outputs)"
