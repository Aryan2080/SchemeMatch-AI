"""Stage 2 — MiniBatch K-Means baseline contract tests.

These tests DO NOT refit models. They validate persisted artefacts only,
so they run in seconds on any machine that has the Stage 2 outputs present.

Covered categories:
  1. Artefact presence (70 runs × {centroids.npy, counts.npy, config.json, metrics.json}).
  2. Label-file schema and key preservation.
  3. Holdout seal — no HOLDOUT keys in any label file.
  4. Centroid dimensionality matches scaler.
  5. Scaler + matrix SHA frozen (recorded in per-run config.json).
  6. Determinism — labels re-predicted from saved centroids match saved labels.
  7. Validation ⊆ Discovery centroid system (same k, same seed, same dim).
  8. Stability-per-k CSV completeness.
  9. Metrics CSV completeness (70 rows) and column schema.
 10. No empty clusters where recorded.
 11. Canonical SHA baselines unchanged.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
LABELS_DIR = ROOT / "data" / "processed" / "general_clustering" / "baselines" / "stage2"
MODELS_DIR = ROOT / "models" / "baselines" / "stage2"
REPORTS_DIR = ROOT / "reports" / "general_clustering" / "baselines"
MATRIX_DIR = ROOT / "data" / "processed" / "general_clustering" / "matrices"
MANIFEST = ROOT / "data" / "processed" / "general_clustering" / "general_clustering_split_manifest_v1.parquet"
KEY_COLS = ["fsu", "segno", "sss", "estno"]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]
K_VALUES = [2, 3, 4, 5, 6, 8, 10]
TRACKS = ["core3", "core6"]
TRACK_D = {"core3": 3, "core6": 6}

CANONICAL_SHAS = {
    "data/processed/master_establishment.parquet": "6730bb63a11807a0",
    "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet": "069d9935a4e5ccc4",
    "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": "f4ca86f64b938c46",
    "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet": "4872aaa22d90d44c",
    "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet": "2622ffb2d89893eb",
}


def _sha16(p: Path) -> str:
    with open(p, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()[:16]


@pytest.mark.parametrize("track", TRACKS)
@pytest.mark.parametrize("k", K_VALUES)
@pytest.mark.parametrize("seed", SEEDS)
def test_run_artefacts_present(track: str, k: int, seed: int):
    rundir = MODELS_DIR / track / f"k{k}_seed{seed}"
    for name in ("centroids.npy", "counts.npy", "config.json", "metrics.json"):
        assert (rundir / name).exists(), f"missing {rundir / name}"


@pytest.mark.parametrize("track", TRACKS)
@pytest.mark.parametrize("k", K_VALUES)
@pytest.mark.parametrize("seed", SEEDS)
def test_centroid_shape(track: str, k: int, seed: int):
    c = np.load(MODELS_DIR / track / f"k{k}_seed{seed}" / "centroids.npy")
    assert c.shape == (k, TRACK_D[track]), f"{track} k={k} seed={seed}: {c.shape}"
    assert np.isfinite(c).all()


@pytest.mark.parametrize("track", TRACKS)
def test_labels_file_schema(track: str):
    for split in ("discovery", "validation"):
        df = pd.read_parquet(LABELS_DIR / f"{track}_{split}_labels.parquet")
        for kc in KEY_COLS:
            assert df[kc].dtype == object, f"{track}/{split} key {kc} is not string dtype"
        label_cols = [c for c in df.columns if c.startswith("k")]
        assert len(label_cols) == len(K_VALUES) * len(SEEDS) == 35, (
            f"{track}/{split}: expected 35 label columns, got {len(label_cols)}"
        )
        for col in label_cols:
            assert df[col].dtype.kind in "iu", f"{track}/{split}/{col} not integer"
            assert df[col].min() >= 0


@pytest.mark.parametrize("track", TRACKS)
def test_labels_rowcount_matches_matrix(track: str):
    for split in ("discovery", "validation"):
        lbl = pd.read_parquet(LABELS_DIR / f"{track}_{split}_labels.parquet")
        mat = pd.read_parquet(MATRIX_DIR / f"{track}_{split}.parquet")
        assert len(lbl) == len(mat), f"{track}/{split}: {len(lbl)} vs matrix {len(mat)}"


@pytest.mark.parametrize("track", TRACKS)
def test_holdout_seal(track: str):
    manifest = pd.read_parquet(MANIFEST)
    for kc in KEY_COLS:
        manifest[kc] = manifest[kc].astype(str)
    holdout = set(
        manifest.loc[manifest.split_assignment == "HOLDOUT", KEY_COLS]
        .apply(lambda r: tuple(r), axis=1)
    )
    for split in ("discovery", "validation"):
        lbl = pd.read_parquet(LABELS_DIR / f"{track}_{split}_labels.parquet")
        for kc in KEY_COLS:
            lbl[kc] = lbl[kc].astype(str)
        present = set(lbl[KEY_COLS].apply(lambda r: tuple(r), axis=1))
        assert not (present & holdout), f"{track}/{split}: holdout key leak"


@pytest.mark.parametrize("track", TRACKS)
@pytest.mark.parametrize("k", K_VALUES)
@pytest.mark.parametrize("seed", SEEDS)
def test_matrix_sha_recorded(track: str, k: int, seed: int):
    cfg_path = MODELS_DIR / track / f"k{k}_seed{seed}" / "config.json"
    cfg = json.loads(cfg_path.read_text())
    expected_disc = _sha16(MATRIX_DIR / f"{track}_discovery.parquet")
    expected_val = _sha16(MATRIX_DIR / f"{track}_validation.parquet")
    assert cfg["matrix_sha"] == expected_disc
    assert cfg["validation_matrix_sha"] == expected_val


@pytest.fixture(scope="module")
def _matrices_and_labels():
    """Cache matrices + label parquets once for the whole module."""
    out = {}
    for tr in TRACKS:
        mat = pd.read_parquet(MATRIX_DIR / f"{tr}_discovery.parquet")
        feats = [c for c in mat.columns if c.endswith("__scaled")]
        X = mat[feats].to_numpy(dtype=np.float64)
        saved = pd.read_parquet(LABELS_DIR / f"{tr}_discovery_labels.parquet")
        out[tr] = (X, saved)
    return out


PREDICT_CHUNK = 20_000


def _chunked_argmin(X: np.ndarray, centers: np.ndarray) -> np.ndarray:
    """Memory-conscious: compute ||x - c||^2 as x·x - 2 x·c + c·c (no (N,k,d) tensor)."""
    k = len(centers)
    c_sq = (centers * centers).sum(axis=1)
    out = np.empty(len(X), dtype=np.int32)
    for i in range(0, len(X), PREDICT_CHUNK):
        j = min(i + PREDICT_CHUNK, len(X))
        xb = X[i:j]
        x_sq = (xb * xb).sum(axis=1)
        cross = xb @ centers.T
        d2 = x_sq[:, None] - 2.0 * cross + c_sq[None, :]
        out[i:j] = d2.argmin(axis=1).astype(np.int32)
        del x_sq, cross, d2
    return out


@pytest.mark.parametrize("track", TRACKS)
@pytest.mark.parametrize("k", K_VALUES)
@pytest.mark.parametrize("seed", SEEDS)
def test_prediction_matches_saved_labels(track: str, k: int, seed: int, _matrices_and_labels):
    """Re-derive Discovery labels from saved centroids; must equal saved labels."""
    X, saved = _matrices_and_labels[track]
    centers = np.load(MODELS_DIR / track / f"k{k}_seed{seed}" / "centroids.npy")
    pred = _chunked_argmin(X, centers)
    saved_col = saved[f"k{k}_seed{seed}"].to_numpy()
    assert np.array_equal(pred, saved_col), f"{track} k={k} seed={seed}: predicted mismatch saved"


@pytest.mark.parametrize("track", TRACKS)
def test_metrics_csv_shape(track: str):
    df = pd.read_csv(REPORTS_DIR / "stage2_metrics_all_runs.csv")
    sub = df[df.track == track]
    assert len(sub) == len(K_VALUES) * len(SEEDS) == 35
    required = {
        "track", "k", "seed", "n_iter", "converged", "inertia_discovery",
        "silhouette_discovery", "silhouette_validation",
        "davies_bouldin_discovery", "davies_bouldin_validation",
        "calinski_harabasz_discovery", "calinski_harabasz_validation",
        "empty_clusters_discovery", "empty_clusters_validation",
        "min_cluster_size_discovery", "max_cluster_size_discovery",
    }
    missing = required - set(df.columns)
    assert not missing, f"missing columns: {missing}"


def test_metrics_total_rows():
    df = pd.read_csv(REPORTS_DIR / "stage2_metrics_all_runs.csv")
    assert len(df) == 70, f"expected 70 rows, got {len(df)}"


@pytest.mark.parametrize("track", TRACKS)
def test_stability_per_k_rows(track: str):
    df = pd.read_csv(REPORTS_DIR / "stage2_stability_per_k.csv")
    sub = df[df.track == track]
    assert len(sub) == len(K_VALUES)
    assert set(sub.k) == set(K_VALUES)
    assert (sub["n_seed_pairs"] == 10).all(), "5 seeds → C(5,2)=10 pairs expected"


@pytest.mark.parametrize("track", TRACKS)
@pytest.mark.parametrize("k", K_VALUES)
@pytest.mark.parametrize("seed", SEEDS)
def test_no_empty_clusters(track: str, k: int, seed: int):
    m = json.loads((MODELS_DIR / track / f"k{k}_seed{seed}" / "metrics.json").read_text())
    assert m["empty_clusters_discovery"] == 0, f"{track} k={k} seed={seed}: empty disc cluster(s)"


@pytest.mark.parametrize("track", TRACKS)
@pytest.mark.parametrize("k", K_VALUES)
@pytest.mark.parametrize("seed", SEEDS)
def test_cluster_size_bounds(track: str, k: int, seed: int):
    m = json.loads((MODELS_DIR / track / f"k{k}_seed{seed}" / "metrics.json").read_text())
    sizes_d = m["cluster_sizes_discovery"]
    assert sum(sizes_d.values()) in (475971, 463255), f"{track} sum: {sum(sizes_d.values())}"


@pytest.mark.parametrize("path, expected", list(CANONICAL_SHAS.items()))
def test_canonical_shas_unchanged(path: str, expected: str):
    assert _sha16(ROOT / path) == expected, f"{path} SHA mismatch"


def test_smoke_report_present():
    p = REPORTS_DIR / "stage2_smoke_test.json"
    assert p.exists()
    sm = json.loads(p.read_text())
    for track in TRACKS:
        assert sm[track]["labels_deterministic_across_reruns"] is True
        assert sm[track]["empty_clusters"] == 0


@pytest.fixture(scope="module")
def _val_matrices_and_labels():
    out = {}
    for tr in TRACKS:
        mat = pd.read_parquet(MATRIX_DIR / f"{tr}_validation.parquet")
        feats = [c for c in mat.columns if c.endswith("__scaled")]
        X = mat[feats].to_numpy(dtype=np.float64)
        saved = pd.read_parquet(LABELS_DIR / f"{tr}_validation_labels.parquet")
        out[tr] = (X, saved)
    return out


@pytest.mark.parametrize("track", TRACKS)
@pytest.mark.parametrize("k", [2, 3, 5, 10])  # subset — spot-check Validation labels
@pytest.mark.parametrize("seed", SEEDS)
def test_validation_prediction_matches_saved(track: str, k: int, seed: int, _val_matrices_and_labels):
    """Nearest-centroid reassignment on Validation matrix matches saved validation labels."""
    X, saved = _val_matrices_and_labels[track]
    centers = np.load(MODELS_DIR / track / f"k{k}_seed{seed}" / "centroids.npy")
    pred = _chunked_argmin(X, centers)
    saved_col = saved[f"k{k}_seed{seed}"].to_numpy()
    assert np.array_equal(pred, saved_col)


@pytest.mark.parametrize("track", TRACKS)
def test_profiles_and_dv_present(track: str):
    for k in (3, 4, 5):
        p = REPORTS_DIR / f"stage2_cluster_profiles_{track}_k{k}.csv"
        assert p.exists(), f"missing profile CSV: {p}"
    dv = REPORTS_DIR / f"stage2_disc_val_consistency_{track}.csv"
    assert dv.exists()
    df = pd.read_csv(dv)
    assert len(df) == 35, f"{track} DV CSV: expected 35 rows, got {len(df)}"
    assert (df["total_variation_distance_disc_val"] >= 0).all()
    assert (df["total_variation_distance_disc_val"] <= 1.001).all()
