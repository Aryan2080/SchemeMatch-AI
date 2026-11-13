"""Refinement correctness: supplied centroids must be preserved as the starting
point of the MBKM refinement, SSE must be reported sanely, and determinism must
hold under a fixed seed.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from optimization.refinement import RefinementConfig, refine_from_centroids  # noqa: E402
from optimization.objective import compute_sse  # noqa: E402


def _three_blobs(seed=0, n=500):
    rng = np.random.default_rng(seed)
    centres = np.array([[-5., 0., 0.], [5., 0., 0.], [0., 8., 0.]])
    X = np.vstack([rng.normal(c, 0.4, size=(n, 3)) for c in centres])
    rng.shuffle(X)
    return X, centres


def test_refinement_preserves_initial_centroids():
    X, true = _three_blobs()
    init = true.copy()
    res = refine_from_centroids(X, init, seed=1, cfg=RefinementConfig(max_iter=10))
    assert np.array_equal(res.initial_centroids, init)
    # initial_centroids returned MUST equal input
    assert res.initial_centroids is not init  # defensive copy
    # Initial SSE must equal SSE(init)
    assert np.isclose(res.initial_sse, compute_sse(X, init).sse)


def test_refinement_determinism():
    X, true = _three_blobs()
    init = true + 0.5
    a = refine_from_centroids(X, init, seed=11, cfg=RefinementConfig(max_iter=50))
    b = refine_from_centroids(X, init, seed=11, cfg=RefinementConfig(max_iter=50))
    assert np.array_equal(a.centroids, b.centroids)
    assert a.final_sse == b.final_sse


def test_refinement_improves_bad_init():
    X, _ = _three_blobs()
    init = np.random.default_rng(99).standard_normal((3, 3)) * 2.0
    res = refine_from_centroids(X, init, seed=7, cfg=RefinementConfig(max_iter=100))
    # final SSE should be much better than a random init on well-separated blobs
    assert res.final_sse < res.initial_sse


def test_refinement_termination_reason_valid():
    X, true = _three_blobs()
    res = refine_from_centroids(X, true.copy(), seed=5, cfg=RefinementConfig(max_iter=30))
    assert res.termination_reason in {"CONVERGED_BY_TOLERANCE", "STOPPED_BY_PATIENCE", "STOPPED_BY_MAX_ITER"}


def test_refinement_label_shape():
    X, true = _three_blobs()
    res = refine_from_centroids(X, true.copy(), seed=5, cfg=RefinementConfig(max_iter=10))
    assert res.labels.shape == (len(X),)
    assert res.labels.dtype == np.int32
    assert set(np.unique(res.labels).tolist()) <= {0, 1, 2}
