"""SSE objective for centroid optimisation.

Minimises `sum_i min_j ||x_i - c_j||^2` under Euclidean distance.

Design decisions:
  * Chunked distance computation: never allocates an (N, k, d) tensor; instead
    computes d^2 = ||x||^2 - 2 x·c + ||c||^2 in slices of `chunk_size` rows.
    This is memory-bounded and numerically equivalent to the broadcast form.
  * Empty-cluster handling: if a candidate assigns zero points to some
    centroid, the objective adds a large *finite* penalty rather than ignoring
    the centroid. The penalty is `penalty * N * max(||x_i||^2)` per empty
    cluster — this is strictly larger than the best achievable SSE on the
    sample so an empty-cluster solution can never win on SSE alone.
  * Returns an `ObjectiveResult` with SSE, labels (optional), per-cluster
    counts, and an `empty_clusters` count.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


CHUNK_SIZE = 20_000
EMPTY_PENALTY_MULTIPLIER = 10.0  # finite penalty per empty cluster


@dataclass
class ObjectiveResult:
    sse: float
    counts: np.ndarray  # (k,) int64
    empty_clusters: int
    labels: Optional[np.ndarray] = None


def _max_norm2(X: np.ndarray) -> float:
    m = 0.0
    for i in range(0, len(X), CHUNK_SIZE):
        j = min(i + CHUNK_SIZE, len(X))
        m = max(m, float(((X[i:j]) ** 2).sum(axis=1).max()))
    return m


def compute_sse(
    X: np.ndarray,
    centroids: np.ndarray,
    return_labels: bool = False,
    max_norm2_cache: Optional[float] = None,
    chunk_size: int = CHUNK_SIZE,
    empty_penalty_multiplier: float = EMPTY_PENALTY_MULTIPLIER,
) -> ObjectiveResult:
    """Return the within-cluster SSE of centroids on X.

    Parameters
    ----------
    X : (N, d) float64
    centroids : (k, d) float64 — any finite k ≥ 1.
    return_labels : if True, the ObjectiveResult carries the full-N label array.
    max_norm2_cache : if you've already computed `max(||x_i||^2)` on this X,
        pass it to skip recomputation.
    chunk_size : number of rows per batch; smaller values cap peak memory.
    empty_penalty_multiplier : penalty per empty cluster, multiplied by
        `N * max(||x_i||^2)`.

    Notes
    -----
    `sse` is mathematically identical to the chunked or vectorised argmin form
    for ANY cluster assignment, which is the defining property of this
    objective.  No ARI, label permutation, or NMI concern applies here — SSE
    is label-permutation invariant by construction.
    """
    X = np.ascontiguousarray(X, dtype=np.float64)
    centroids = np.ascontiguousarray(centroids, dtype=np.float64)
    if not np.isfinite(centroids).all():
        return ObjectiveResult(sse=float("inf"), counts=np.zeros(len(centroids), dtype=np.int64),
                               empty_clusters=int(len(centroids)), labels=None)
    n = len(X)
    k = len(centroids)
    c_sq = (centroids * centroids).sum(axis=1)
    sse = 0.0
    counts = np.zeros(k, dtype=np.int64)
    labels = np.empty(n, dtype=np.int32) if return_labels else None
    for i in range(0, n, chunk_size):
        j = min(i + chunk_size, n)
        xb = X[i:j]
        x_sq = (xb * xb).sum(axis=1)
        cross = xb @ centroids.T  # (b, k)
        d2 = x_sq[:, None] - 2.0 * cross + c_sq[None, :]
        np.clip(d2, 0.0, None, out=d2)  # numeric floor
        lab = d2.argmin(axis=1)
        nearest = d2[np.arange(d2.shape[0]), lab]
        sse += float(nearest.sum())
        # accumulate counts
        for c, cnt in zip(*np.unique(lab, return_counts=True)):
            counts[int(c)] += int(cnt)
        if labels is not None:
            labels[i:j] = lab.astype(np.int32)
        del x_sq, cross, d2, lab, nearest
    empty_clusters = int((counts == 0).sum())
    if empty_clusters > 0:
        if max_norm2_cache is None:
            max_norm2_cache = _max_norm2(X)
        sse += empty_penalty_multiplier * empty_clusters * n * max_norm2_cache
    return ObjectiveResult(sse=sse, counts=counts, empty_clusters=empty_clusters, labels=labels)


def assign_labels(X: np.ndarray, centroids: np.ndarray, chunk_size: int = CHUNK_SIZE) -> np.ndarray:
    """Return hard assignments argmin_j ||x - c_j||^2, chunked."""
    X = np.ascontiguousarray(X, dtype=np.float64)
    centroids = np.ascontiguousarray(centroids, dtype=np.float64)
    n = len(X)
    out = np.empty(n, dtype=np.int32)
    c_sq = (centroids * centroids).sum(axis=1)
    for i in range(0, n, chunk_size):
        j = min(i + chunk_size, n)
        xb = X[i:j]
        x_sq = (xb * xb).sum(axis=1)
        cross = xb @ centroids.T
        d2 = x_sq[:, None] - 2.0 * cross + c_sq[None, :]
        out[i:j] = d2.argmin(axis=1).astype(np.int32)
    return out


def assignment_distances(X: np.ndarray, centroids: np.ndarray, chunk_size: int = CHUNK_SIZE
                         ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For every row, return (nearest_distance, second_nearest_distance, label)."""
    X = np.ascontiguousarray(X, dtype=np.float64)
    centroids = np.ascontiguousarray(centroids, dtype=np.float64)
    n, _ = X.shape
    k = len(centroids)
    nearest = np.empty(n)
    second = np.empty(n)
    labels = np.empty(n, dtype=np.int32)
    c_sq = (centroids * centroids).sum(axis=1)
    for i in range(0, n, chunk_size):
        j = min(i + chunk_size, n)
        xb = X[i:j]
        x_sq = (xb * xb).sum(axis=1)
        cross = xb @ centroids.T
        d2 = x_sq[:, None] - 2.0 * cross + c_sq[None, :]
        if k >= 2:
            part = np.partition(d2, 1, axis=1)[:, :2]
            part.sort(axis=1)
            nearest[i:j] = np.sqrt(np.maximum(part[:, 0], 0.0))
            second[i:j] = np.sqrt(np.maximum(part[:, 1], 0.0))
        else:
            nearest[i:j] = np.sqrt(np.maximum(d2[:, 0], 0.0))
            second[i:j] = np.inf
        labels[i:j] = d2.argmin(axis=1).astype(np.int32)
    return nearest, second, labels
