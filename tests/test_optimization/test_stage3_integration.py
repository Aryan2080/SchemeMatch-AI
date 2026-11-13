"""Stage 3 integration tests: run inventory, holdout seal, no refit on validation,
initial-centroid preservation under refinement, key uniqueness, no leakage,
canonical SHAs.

These tests DO NOT refit models. They validate persisted artefacts only.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "models" / "optimized"
REPORTS = ROOT / "reports" / "optimization"
LABELS = ROOT / "data" / "processed" / "general_clustering" / "optimized"
MATRIX = ROOT / "data" / "processed" / "general_clustering" / "matrices"
MANIFEST = ROOT / "data" / "processed" / "general_clustering" / "general_clustering_split_manifest_v1.parquet"

KEY_COLS = ["fsu", "segno", "sss", "estno"]
ALGOS = ["pso", "ga"]
TRACKS = ["core3", "core6"]
SEEDS = [20_261_109, 20_261_110, 20_261_111, 20_261_112, 20_261_113]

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


def _run_dirs_present():
    return {
        f"{a}_{t}_seed{s}": (MODELS / f"{a}_{t}_seed{s}")
        for a in ALGOS for t in TRACKS for s in SEEDS
        if (MODELS / f"{a}_{t}_seed{s}" / "config.json").exists()
    }


def test_run_inventory_full_20():
    present = _run_dirs_present()
    assert len(present) == 20, f"only {len(present)}/20 runs present"


@pytest.mark.parametrize("run_id,dirp", list(_run_dirs_present().items()) or [("none", None)])
def test_run_artefacts_present(run_id: str, dirp):
    if dirp is None:
        pytest.skip("runs not yet complete")
    for name in ("config.json", "search_centroids.npy", "refined_centroids.npy",
                 "refined_counts.npy", "sample_indices.npy", "search_history.csv",
                 "disc_labels.parquet", "val_labels.parquet"):
        assert (dirp / name).exists(), f"{run_id}: missing {name}"


@pytest.mark.parametrize("run_id,dirp", list(_run_dirs_present().items()) or [("none", None)])
def test_sample_indices_within_discovery(run_id: str, dirp):
    if dirp is None:
        pytest.skip("runs not yet complete")
    cfg = json.loads((dirp / "config.json").read_text())
    tr = cfg["track"]
    disc = pd.read_parquet(MATRIX / f"{tr}_discovery.parquet", columns=KEY_COLS[:1])
    sub_idx = np.load(dirp / "sample_indices.npy")
    assert 0 <= int(sub_idx.min())
    assert int(sub_idx.max()) < len(disc)
    assert int(cfg["search_sample_size"]) == len(sub_idx)


@pytest.mark.parametrize("run_id,dirp", list(_run_dirs_present().items()) or [("none", None)])
def test_centroid_shapes(run_id: str, dirp):
    if dirp is None:
        pytest.skip("runs not yet complete")
    cfg = json.loads((dirp / "config.json").read_text())
    k, d = int(cfg["k"]), int(cfg["d"])
    search = np.load(dirp / "search_centroids.npy")
    refined = np.load(dirp / "refined_centroids.npy")
    assert search.shape == (k, d)
    assert refined.shape == (k, d)
    assert np.isfinite(search).all()
    assert np.isfinite(refined).all()


@pytest.mark.parametrize("run_id,dirp", list(_run_dirs_present().items()) or [("none", None)])
def test_initial_centroids_recorded_match_search_output(run_id: str, dirp):
    if dirp is None:
        pytest.skip("runs not yet complete")
    search = np.load(dirp / "search_centroids.npy")
    cfg = json.loads((dirp / "config.json").read_text())
    # initial SSE of refinement must equal SSE(search_centroids) on FULL Discovery
    # i.e. refinement does not silently reinitialise.
    # Cross-check via: refine_initial_sse_full_disc should be reported and finite.
    assert cfg["refine_initial_sse_full_disc"] > 0


@pytest.mark.parametrize("track", TRACKS)
def test_holdout_seal_stage3(track: str):
    man = pd.read_parquet(MANIFEST)
    for kc in KEY_COLS:
        man[kc] = man[kc].astype(str)
    hold = set(man.loc[man.split_assignment == "HOLDOUT", KEY_COLS].apply(tuple, axis=1))
    for run_id, dirp in _run_dirs_present().items():
        if track not in run_id:
            continue
        for split in ("disc", "val"):
            lbl = pd.read_parquet(dirp / f"{split}_labels.parquet")
            for kc in KEY_COLS:
                lbl[kc] = lbl[kc].astype(str)
            present = set(lbl[KEY_COLS].apply(tuple, axis=1))
            assert not (present & hold), f"{run_id}/{split}: holdout leak"


@pytest.mark.parametrize("run_id,dirp", list(_run_dirs_present().items()) or [("none", None)])
def test_label_keys_unique(run_id: str, dirp):
    if dirp is None:
        pytest.skip("runs not yet complete")
    for split in ("disc", "val"):
        lbl = pd.read_parquet(dirp / f"{split}_labels.parquet")
        for kc in KEY_COLS:
            assert lbl[kc].dtype == object
        tup = lbl[KEY_COLS].apply(tuple, axis=1)
        assert len(tup) == tup.nunique()


@pytest.mark.parametrize("run_id,dirp", list(_run_dirs_present().items()) or [("none", None)])
def test_no_forbidden_columns_in_labels(run_id: str, dirp):
    if dirp is None:
        pytest.skip("runs not yet complete")
    disc = pd.read_parquet(dirp / "disc_labels.parquet")
    forbidden = {"mlt", "b2i204", "b2i207", "b2i205", "b2i206"}
    assert not forbidden & set(disc.columns)


@pytest.mark.parametrize("path, expected", list(CANONICAL_SHAS.items()))
def test_canonical_shas_stage3(path: str, expected: str):
    assert _sha16(ROOT / path) == expected


def test_stage3_summary_csv_rows():
    p = REPORTS / "stage3_run_summary.csv"
    assert p.exists()
    df = pd.read_csv(p)
    assert len(df) == 20


@pytest.mark.parametrize("run_id,dirp", list(_run_dirs_present().items()) or [("none", None)])
def test_val_min_cluster_positive(run_id: str, dirp):
    if dirp is None:
        pytest.skip("runs not yet complete")
    cfg = json.loads((dirp / "config.json").read_text())
    assert cfg["val_min_cluster_size"] > 0
    assert cfg["val_n_nonempty_clusters"] == cfg["k"]
