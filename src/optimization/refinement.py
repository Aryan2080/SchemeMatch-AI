"""Full-Discovery MiniBatch K-Means refinement starting from supplied centroids.

Why this wrapper exists
-----------------------
`schememmatch.clustering.MiniBatchKMeans.fit` uses k-means++ to initialise
centroids internally. To refine an optimised centroid set on the full
Discovery, we need an entry point that *accepts* supplied centroids and
*preserves* them (no silent reinit).

The wrapper replicates the same mini-batch running-mean update as the Stage 2
MBKM implementation — one SGD-style step per batch, convergence on center
L2 shift, patience on batch inertia — but:
  (1) centroids are provided as an argument,
  (2) counts start at zero (so the running-mean update is well-defined),
  (3) the final labels are the chunked nearest-centroid assignment of X to the
      refined centroids.

Reads:
  from schememmatch.clustering import MiniBatchKMeans (algorithm reference)
  from src.optimization.objective import compute_sse, assign_labels
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from .objective import compute_sse, assign_labels


@dataclass
class RefinementConfig:
    batch_size: int = 1024
    max_iter: int = 100
    tol: float = 1e-4
    max_no_improvement: int = 10
    reassignment_ratio: float = 0.01


@dataclass
class RefinementResult:
    centroids: np.ndarray  # (k, d)
    counts: np.ndarray  # (k,) float64
    labels: np.ndarray  # (N,) int32
    initial_sse: float
    final_sse: float
    n_iter: int
    converged_by_tol: bool
    termination_reason: str
    reassignments_total: int
    initial_centroids: np.ndarray  # (k, d) — exact copy of the input for audit


def refine_from_centroids(
    X: np.ndarray,
    init_centroids: np.ndarray,
    seed: int,
    cfg: Optional[RefinementConfig] = None,
) -> RefinementResult:
    """Refine supplied centroids on X by project-canonical MiniBatch K-Means.

    Deterministic given (seed, X, init_centroids, cfg).
    Does not modify `init_centroids`.
    """
    cfg = cfg or RefinementConfig()
    X = np.ascontiguousarray(X, dtype=np.float64)
    init_centroids = np.ascontiguousarray(init_centroids, dtype=np.float64)
    k, d = init_centroids.shape
    N, d2 = X.shape
    assert d == d2
    rng = np.random.default_rng(seed)

    centroids = init_centroids.copy()
    counts = np.zeros(k, dtype=np.float64)
    prev_centroids = centroids.copy()
    initial_sse = compute_sse(X, init_centroids).sse

    best_batch_inertia = np.inf
    no_improve = 0
    reassignments_total = 0
    reason = "STOPPED_BY_MAX_ITER"
    final_iter = 0

    for it in range(cfg.max_iter):
        final_iter = it + 1
        if N >= cfg.batch_size:
            idx = rng.choice(N, size=cfg.batch_size, replace=False)
        else:
            idx = rng.choice(N, size=cfg.batch_size, replace=True)
        batch = X[idx]
        # Pairwise distance to centroids (b, k, d) via chunked identity is cheap at b=1024
        diff = batch[:, None, :] - centroids[None, :, :]
        d2_batch = (diff * diff).sum(axis=2)
        labels_batch = d2_batch.argmin(axis=1)
        # Running-mean update per cluster
        for c in range(k):
            mask = labels_batch == c
            b_c = int(mask.sum())
            if b_c == 0:
                continue
            sum_c = batch[mask].sum(axis=0)
            new_count = counts[c] + b_c
            centroids[c] = (counts[c] * centroids[c] + sum_c) / new_count
            counts[c] = new_count

        shift = float(np.sqrt(((centroids - prev_centroids) ** 2).sum()))
        prev_centroids = centroids.copy()
        batch_inertia = float(d2_batch.min(axis=1).sum())
        if batch_inertia < best_batch_inertia - 1e-8:
            best_batch_inertia = batch_inertia
            no_improve = 0
        else:
            no_improve += 1

        if shift < cfg.tol:
            reason = "CONVERGED_BY_TOLERANCE"
            break
        if no_improve >= cfg.max_no_improvement:
            reason = "STOPPED_BY_PATIENCE"
            break

        # Reassignment of starved clusters
        mean_count = counts.mean() if counts.size else 0.0
        if mean_count > 0:
            starved = np.where(counts < cfg.reassignment_ratio * mean_count)[0]
            for s in starved:
                centroids[s] = batch[int(rng.integers(0, len(batch)))]
                counts[s] = mean_count
                reassignments_total += 1

    labels = assign_labels(X, centroids)
    final_res = compute_sse(X, centroids, return_labels=False)
    return RefinementResult(
        centroids=centroids,
        counts=counts,
        labels=labels,
        initial_sse=initial_sse,
        final_sse=final_res.sse,
        n_iter=final_iter,
        converged_by_tol=(reason == "CONVERGED_BY_TOLERANCE"),
        termination_reason=reason,
        reassignments_total=reassignments_total,
        initial_centroids=init_centroids.copy(),
    )
