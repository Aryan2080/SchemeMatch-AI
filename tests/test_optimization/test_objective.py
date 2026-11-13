"""Numerical correctness of the SSE objective."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from optimization.objective import assign_labels, compute_sse, assignment_distances  # noqa: E402


def test_sse_hand_computed_tiny():
    # 4 points, 2 well-separated centroids → each cluster gets 2 points.
    X = np.array([[0.0, 0.0], [1.0, 0.0], [10.0, 0.0], [11.0, 0.0]])
    C = np.array([[0.5, 0.0], [10.5, 0.0]])
    res = compute_sse(X, C, return_labels=True)
    # distances: 0.5, 0.5, 0.5, 0.5 → squared = 0.25 × 4 = 1.0
    assert res.sse == pytest.approx(1.0)
    assert res.empty_clusters == 0
    assert res.labels.tolist() == [0, 0, 1, 1]


def test_sse_tiny_with_empty_cluster_is_penalised():
    X = np.array([[0.0, 0.0], [10.0, 0.0], [0.0, 10.0]])
    C = np.array([[0.0, 0.0], [10.0, 10.0]])
    res = compute_sse(X, C, return_labels=True)
    # All 3 points closer to C[0]=(0,0): dist^2 = 0, 100, 100 → nearest sum = 200.
    # C[1]=(10,10) left empty → penalty = 10 * 1 * N * max_norm2
    # max_norm2 = max of (0, 100, 100) = 100; N=3 → penalty = 3000.
    # Total = 200 + 3000 = 3200.
    assert res.empty_clusters == 1
    assert res.sse == pytest.approx(3200.0)


def test_sse_matches_full_broadcast():
    rng = np.random.default_rng(1)
    X = rng.standard_normal((500, 5))
    C = rng.standard_normal((4, 5))
    diff = X[:, None, :] - C[None, :, :]
    d2 = (diff * diff).sum(axis=2)
    expected_sse = float(d2.min(axis=1).sum())
    res = compute_sse(X, C, return_labels=True)
    assert np.isclose(res.sse, expected_sse, atol=1e-8)
    expected_labels = d2.argmin(axis=1)
    assert np.array_equal(res.labels, expected_labels.astype(np.int32))


def test_sse_chunk_independence():
    rng = np.random.default_rng(2)
    X = rng.standard_normal((3_123, 4))
    C = rng.standard_normal((6, 4))
    a = compute_sse(X, C, chunk_size=200).sse
    b = compute_sse(X, C, chunk_size=1_000).sse
    c = compute_sse(X, C, chunk_size=10_000).sse
    assert np.isclose(a, b, atol=1e-8)
    assert np.isclose(b, c, atol=1e-8)


def test_empty_cluster_penalised():
    rng = np.random.default_rng(3)
    X = rng.standard_normal((200, 2))
    C_good = np.array([[0.0, 0.0], [0.0, 0.0]])  # both centroids at origin
    # This causes an argmin tie — one cluster will be empty under index-0 tie-break
    res = compute_sse(X, C_good)
    assert res.empty_clusters >= 1
    # Penalised SSE should strictly exceed naive nearest-only sum
    naive = float(np.linalg.norm(X, axis=1).__pow__(2).sum())
    assert res.sse > naive * 1.5


def test_assignment_distances_shape_and_consistency():
    rng = np.random.default_rng(4)
    X = rng.standard_normal((300, 3))
    C = rng.standard_normal((5, 3))
    nearest, second, labels = assignment_distances(X, C)
    assert nearest.shape == (300,)
    assert second.shape == (300,)
    assert labels.shape == (300,)
    # nearest <= second always
    assert np.all(nearest <= second + 1e-9)
    # labels match compute_sse labels
    res = compute_sse(X, C, return_labels=True)
    assert np.array_equal(labels, res.labels)


def test_nonfinite_centroids_return_inf():
    rng = np.random.default_rng(5)
    X = rng.standard_normal((50, 2))
    C = np.array([[np.inf, 0.0], [0.0, 0.0]])
    res = compute_sse(X, C)
    assert res.sse == float("inf")
    assert res.empty_clusters == 2
