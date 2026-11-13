"""GA numerical correctness on synthetic datasets."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from optimization.ga import GAConfig, run_ga  # noqa: E402
from optimization.objective import compute_sse  # noqa: E402


def _three_blobs(seed=0, n=300):
    rng = np.random.default_rng(seed)
    centres = np.array([[-5., 0., 0.], [5., 0., 0.], [0., 8., 0.]])
    X = np.vstack([rng.normal(c, 0.4, size=(n, 3)) for c in centres])
    rng.shuffle(X)
    return X, centres


def test_ga_improves_sse():
    X, _ = _three_blobs()
    cfg = GAConfig(k=3, d=3, population=15, n_generations=100, patience=25)
    res = run_ga(X, cfg, seed=1)
    assert res.best_sse <= res.initial_sse  # elitism guarantees monotone improvement
    assert res.n_evaluations >= cfg.population


def test_ga_determinism():
    X, _ = _three_blobs()
    cfg = GAConfig(k=3, d=3, population=15, n_generations=50, patience=20)
    a = run_ga(X, cfg, seed=11)
    b = run_ga(X, cfg, seed=11)
    assert np.array_equal(a.best_centroids, b.best_centroids)
    assert a.best_sse == b.best_sse
    assert a.n_evaluations == b.n_evaluations


def test_ga_elitism_monotone():
    X, _ = _three_blobs()
    cfg = GAConfig(k=3, d=3, population=12, n_generations=60, patience=25, n_elite=2)
    res = run_ga(X, cfg, seed=1)
    # best-so-far history must be non-increasing
    hist = np.array(res.history)
    assert np.all(np.diff(hist) <= 1e-9)


def test_ga_recovers_three_blobs():
    X, true = _three_blobs(seed=42, n=400)
    cfg = GAConfig(k=3, d=3, population=30, n_generations=200, patience=40)
    res = run_ga(X, cfg, seed=7)
    rec = res.best_centroids[np.argsort(res.best_centroids[:, 0])]
    truex = true[np.argsort(true[:, 0])]
    dist = np.linalg.norm(rec - truex, axis=1)
    assert dist.max() < 1.0, f"max centroid error {dist.max():.3f}"


def test_ga_centroid_shape():
    X, _ = _three_blobs()
    cfg = GAConfig(k=4, d=3, population=12, n_generations=10, patience=5)
    res = run_ga(X, cfg, seed=3)
    assert res.best_centroids.shape == (4, 3)


def test_ga_seed_centroids_injection():
    X, _ = _three_blobs()
    cfg = GAConfig(k=3, d=3, population=10, n_generations=10, patience=5)
    seeded = np.array([[-4., 0., 0.], [4., 0., 0.], [0., 7., 0.]])
    res = run_ga(X, cfg, seed=4, seed_centroids=seeded)
    seeded_sse = compute_sse(X, seeded).sse
    assert res.initial_sse <= seeded_sse + 1e-9
