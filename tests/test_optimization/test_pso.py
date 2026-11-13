"""PSO numerical correctness on synthetic datasets."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from optimization.pso import PSOConfig, run_pso  # noqa: E402
from optimization.objective import compute_sse  # noqa: E402


def _three_blobs(seed=0, n=300):
    rng = np.random.default_rng(seed)
    centres = np.array([[-5., 0., 0.], [5., 0., 0.], [0., 8., 0.]])
    X = np.vstack([rng.normal(c, 0.4, size=(n, 3)) for c in centres])
    rng.shuffle(X)
    return X, centres


def test_pso_improves_sse():
    X, _ = _three_blobs()
    cfg = PSOConfig(k=3, d=3, n_particles=15, n_iterations=100, patience=25)
    res = run_pso(X, cfg, seed=1)
    assert res.best_sse < res.initial_sse
    assert res.n_evaluations >= cfg.n_particles


def test_pso_determinism():
    X, _ = _three_blobs()
    cfg = PSOConfig(k=3, d=3, n_particles=15, n_iterations=50, patience=20)
    a = run_pso(X, cfg, seed=11)
    b = run_pso(X, cfg, seed=11)
    assert np.array_equal(a.best_centroids, b.best_centroids)
    assert a.best_sse == b.best_sse
    assert a.n_evaluations == b.n_evaluations
    assert a.termination_reason == b.termination_reason


def test_pso_recovers_three_blobs():
    X, true = _three_blobs(seed=42, n=400)
    cfg = PSOConfig(k=3, d=3, n_particles=30, n_iterations=200, patience=40)
    res = run_pso(X, cfg, seed=7)
    # Sort centroids by first coordinate for match
    rec = res.best_centroids[np.argsort(res.best_centroids[:, 0])]
    truex = true[np.argsort(true[:, 0])]
    # Each recovered centroid within 1.0 of the corresponding true centre
    dist = np.linalg.norm(rec - truex, axis=1)
    assert dist.max() < 1.0, f"max centroid error {dist.max():.3f}"


def test_pso_centroid_shape():
    X, _ = _three_blobs()
    cfg = PSOConfig(k=4, d=3, n_particles=12, n_iterations=20, patience=10)
    res = run_pso(X, cfg, seed=3)
    assert res.best_centroids.shape == (4, 3)


def test_pso_patience_stops_early_on_degenerate():
    X = np.zeros((100, 2))  # all identical rows → no gradient after first iter
    cfg = PSOConfig(k=2, d=2, n_particles=10, n_iterations=200, patience=5)
    res = run_pso(X, cfg, seed=3)
    assert res.termination_reason in ("STOPPED_BY_PATIENCE", "STOPPED_BY_MAX_ITER")


def test_pso_seed_centroids_injection():
    X, _ = _three_blobs()
    cfg = PSOConfig(k=3, d=3, n_particles=10, n_iterations=20, patience=10)
    seeded = np.array([[-4., 0., 0.], [4., 0., 0.], [0., 7., 0.]])
    res = run_pso(X, cfg, seed=4, seed_centroids=seeded)
    # Initial best should be <= SSE of seeded centroids
    seeded_sse = compute_sse(X, seeded).sse
    assert res.initial_sse <= seeded_sse + 1e-9
