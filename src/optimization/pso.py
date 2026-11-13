"""PSO over flattened k*d centroid vectors.

Variables
---------
Each particle holds a flattened centroid matrix of shape (k*d,) in scaled
feature space. The fitness is the SSE objective from `src.optimization.objective`.

Hyperparameters (project defaults; override via `PSOConfig`)
  n_particles      — swarm size.
  n_iterations     — hard outer-loop cap.
  inertia_w        — ω (inertia coefficient).
  cognitive_c1     — c1 (personal-best attraction).
  social_c2        — c2 (global-best attraction).
  v_max_frac       — velocity clamp as a fraction of the per-dim search range.
  patience         — early-stop after this many iterations without improvement
                     in global-best SSE (tolerance 1e-6 on SSE).

Initialisation (deterministic given the seed)
  1. Each particle starts as `k` points sampled uniformly at random from X,
     ensuring every centroid lies on the data manifold.
  2. Velocities start at zero.

Bounds
  Per-feature min/max derived from X only; particles are clipped to this box
  after each update. This is reproducibly recorded in the run config.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional

import numpy as np

from .objective import compute_sse, _max_norm2


@dataclass
class PSOConfig:
    k: int
    d: int
    n_particles: int = 30
    n_iterations: int = 200
    inertia_w: float = 0.72
    cognitive_c1: float = 1.49
    social_c2: float = 1.49
    v_max_frac: float = 0.2
    patience: int = 20
    tol_improve: float = 1e-6

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class PSOResult:
    best_centroids: np.ndarray  # (k, d)
    best_sse: float
    history: list[float]  # per-iteration best-so-far SSE
    initial_sse: float
    final_iteration: int
    termination_reason: str
    n_evaluations: int
    config: PSOConfig


def _init_particles(X: np.ndarray, cfg: PSOConfig, rng: np.random.Generator,
                    seed_centroids: Optional[np.ndarray] = None) -> np.ndarray:
    """Return particles with shape (P, k*d).

    If `seed_centroids` is given, one particle is set to this candidate and
    the others start from random data samples. The seed_centroids path is
    used for baseline-initialised runs when applicable (equal access for PSO
    and GA).
    """
    N = len(X)
    particles = np.empty((cfg.n_particles, cfg.k * cfg.d), dtype=np.float64)
    for p in range(cfg.n_particles):
        idx = rng.choice(N, size=cfg.k, replace=False)
        particles[p] = X[idx].reshape(-1)
    if seed_centroids is not None:
        particles[0] = seed_centroids.reshape(-1)
    return particles


def run_pso(X: np.ndarray, cfg: PSOConfig, seed: int,
            seed_centroids: Optional[np.ndarray] = None) -> PSOResult:
    rng = np.random.default_rng(seed)
    X = np.ascontiguousarray(X, dtype=np.float64)
    N, d = X.shape
    assert d == cfg.d
    max_n2 = _max_norm2(X)

    # Bounds from X only
    x_min = X.min(axis=0)
    x_max = X.max(axis=0)
    span = x_max - x_min
    v_max = cfg.v_max_frac * span

    # Flatten bounds to (k*d,)
    pos_min = np.tile(x_min, cfg.k)
    pos_max = np.tile(x_max, cfg.k)
    v_min = -np.tile(v_max, cfg.k)
    v_max_flat = np.tile(v_max, cfg.k)

    # Initialise
    particles = _init_particles(X, cfg, rng, seed_centroids=seed_centroids)
    velocities = np.zeros_like(particles)

    # Evaluate each particle
    pbest = particles.copy()
    pbest_sse = np.empty(cfg.n_particles)
    n_eval = 0
    for p in range(cfg.n_particles):
        res = compute_sse(X, particles[p].reshape(cfg.k, cfg.d), max_norm2_cache=max_n2)
        pbest_sse[p] = res.sse
        n_eval += 1
    gbest_idx = int(np.argmin(pbest_sse))
    gbest = particles[gbest_idx].copy()
    gbest_sse = float(pbest_sse[gbest_idx])
    initial_sse = gbest_sse

    history = [gbest_sse]
    no_improve = 0
    reason = "STOPPED_BY_MAX_ITER"

    for it in range(cfg.n_iterations):
        # Draw per-particle r1, r2 ∈ [0, 1)
        r1 = rng.random(size=particles.shape)
        r2 = rng.random(size=particles.shape)
        velocities = (
            cfg.inertia_w * velocities
            + cfg.cognitive_c1 * r1 * (pbest - particles)
            + cfg.social_c2 * r2 * (gbest[None, :] - particles)
        )
        np.clip(velocities, v_min, v_max_flat, out=velocities)
        particles = particles + velocities
        np.clip(particles, pos_min, pos_max, out=particles)

        # Evaluate updated particles
        improved_global = False
        for p in range(cfg.n_particles):
            res = compute_sse(X, particles[p].reshape(cfg.k, cfg.d), max_norm2_cache=max_n2)
            n_eval += 1
            if res.sse < pbest_sse[p] - cfg.tol_improve:
                pbest_sse[p] = res.sse
                pbest[p] = particles[p]
                if res.sse < gbest_sse - cfg.tol_improve:
                    gbest_sse = float(res.sse)
                    gbest = particles[p].copy()
                    improved_global = True

        history.append(gbest_sse)
        if improved_global:
            no_improve = 0
        else:
            no_improve += 1
            if no_improve >= cfg.patience:
                reason = "STOPPED_BY_PATIENCE"
                break
    else:
        reason = "STOPPED_BY_MAX_ITER"

    return PSOResult(
        best_centroids=gbest.reshape(cfg.k, cfg.d),
        best_sse=gbest_sse,
        history=history,
        initial_sse=initial_sse,
        final_iteration=len(history) - 1,
        termination_reason=reason,
        n_evaluations=n_eval,
        config=cfg,
    )
