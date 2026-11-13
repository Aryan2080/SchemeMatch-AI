"""GA over flattened k*d centroid vectors.

Each chromosome is a flattened (k*d,) real-valued centroid matrix in scaled
feature space. The fitness is the SSE objective from objective.py.

Operators
  Selection : binary tournament (deterministic under rng).
  Crossover : simulated binary crossover (SBX) per element with probability
              `p_crossover`. Falls back to a copy of parent-1 otherwise.
  Mutation  : per-element Gaussian noise with std `mutation_sigma *
              per_feature_span`, applied with probability `p_mutation`.
  Elitism   : the top `n_elite` chromosomes are carried unchanged each
              generation; the remainder are produced by the operators above.
  Bounds    : positions clipped to the per-feature box from X only.
  Patience  : early-stop after `patience` generations without SSE improvement.

Determinism: all random draws come from a single numpy Generator seeded with
the run seed.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional

import numpy as np

from .objective import compute_sse, _max_norm2


@dataclass
class GAConfig:
    k: int
    d: int
    population: int = 30
    n_generations: int = 200
    p_crossover: float = 0.8
    p_mutation: float = 0.05
    mutation_sigma: float = 0.1
    tournament_size: int = 3
    n_elite: int = 2
    patience: int = 20
    tol_improve: float = 1e-6
    sbx_eta: float = 15.0

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class GAResult:
    best_centroids: np.ndarray
    best_sse: float
    history: list[float]
    initial_sse: float
    final_generation: int
    termination_reason: str
    n_evaluations: int
    config: GAConfig


def _init_population(X: np.ndarray, cfg: GAConfig, rng: np.random.Generator,
                     seed_centroids: Optional[np.ndarray] = None) -> np.ndarray:
    N = len(X)
    pop = np.empty((cfg.population, cfg.k * cfg.d), dtype=np.float64)
    for i in range(cfg.population):
        idx = rng.choice(N, size=cfg.k, replace=False)
        pop[i] = X[idx].reshape(-1)
    if seed_centroids is not None:
        pop[0] = seed_centroids.reshape(-1)
    return pop


def _tournament_select(fitness: np.ndarray, rng: np.random.Generator, tsize: int) -> int:
    idx = rng.choice(len(fitness), size=tsize, replace=False)
    return int(idx[np.argmin(fitness[idx])])


def _sbx(parent1: np.ndarray, parent2: np.ndarray, rng: np.random.Generator,
         eta: float, p: float) -> tuple[np.ndarray, np.ndarray]:
    c1 = parent1.copy()
    c2 = parent2.copy()
    mask = rng.random(parent1.shape) < p
    u = rng.random(parent1.shape)
    beta = np.where(u <= 0.5, (2 * u) ** (1.0 / (eta + 1)), (1.0 / (2 * (1 - u))) ** (1.0 / (eta + 1)))
    new1 = 0.5 * ((parent1 + parent2) - beta * (parent2 - parent1))
    new2 = 0.5 * ((parent1 + parent2) + beta * (parent2 - parent1))
    c1 = np.where(mask, new1, c1)
    c2 = np.where(mask, new2, c2)
    return c1, c2


def run_ga(X: np.ndarray, cfg: GAConfig, seed: int,
           seed_centroids: Optional[np.ndarray] = None) -> GAResult:
    rng = np.random.default_rng(seed)
    X = np.ascontiguousarray(X, dtype=np.float64)
    N, d = X.shape
    assert d == cfg.d
    max_n2 = _max_norm2(X)

    x_min = X.min(axis=0)
    x_max = X.max(axis=0)
    span = x_max - x_min
    pos_min = np.tile(x_min, cfg.k)
    pos_max = np.tile(x_max, cfg.k)
    mutation_scale = np.tile(cfg.mutation_sigma * span, cfg.k)

    pop = _init_population(X, cfg, rng, seed_centroids=seed_centroids)
    fitness = np.empty(cfg.population)
    n_eval = 0
    for i in range(cfg.population):
        res = compute_sse(X, pop[i].reshape(cfg.k, cfg.d), max_norm2_cache=max_n2)
        fitness[i] = res.sse
        n_eval += 1

    best_idx = int(np.argmin(fitness))
    best_chrom = pop[best_idx].copy()
    best_sse = float(fitness[best_idx])
    initial_sse = best_sse

    history = [best_sse]
    no_improve = 0
    reason = "STOPPED_BY_MAX_ITER"

    for gen in range(cfg.n_generations):
        # Elitism: carry top n_elite
        order = np.argsort(fitness)
        new_pop = np.empty_like(pop)
        new_fit = np.empty_like(fitness)
        for e in range(cfg.n_elite):
            new_pop[e] = pop[order[e]]
            new_fit[e] = fitness[order[e]]

        # Offspring generation
        i = cfg.n_elite
        while i < cfg.population:
            p1 = _tournament_select(fitness, rng, cfg.tournament_size)
            p2 = _tournament_select(fitness, rng, cfg.tournament_size)
            c1, c2 = _sbx(pop[p1], pop[p2], rng, cfg.sbx_eta, cfg.p_crossover)
            # Gaussian mutation
            mask1 = rng.random(c1.shape) < cfg.p_mutation
            mask2 = rng.random(c2.shape) < cfg.p_mutation
            c1 = c1 + mask1 * rng.standard_normal(c1.shape) * mutation_scale
            c2 = c2 + mask2 * rng.standard_normal(c2.shape) * mutation_scale
            np.clip(c1, pos_min, pos_max, out=c1)
            np.clip(c2, pos_min, pos_max, out=c2)
            new_pop[i] = c1
            new_fit[i] = compute_sse(X, c1.reshape(cfg.k, cfg.d), max_norm2_cache=max_n2).sse
            n_eval += 1
            i += 1
            if i < cfg.population:
                new_pop[i] = c2
                new_fit[i] = compute_sse(X, c2.reshape(cfg.k, cfg.d), max_norm2_cache=max_n2).sse
                n_eval += 1
                i += 1

        pop = new_pop
        fitness = new_fit

        cur_best_idx = int(np.argmin(fitness))
        cur_best_sse = float(fitness[cur_best_idx])
        if cur_best_sse < best_sse - cfg.tol_improve:
            best_sse = cur_best_sse
            best_chrom = pop[cur_best_idx].copy()
            no_improve = 0
        else:
            no_improve += 1
        history.append(best_sse)
        if no_improve >= cfg.patience:
            reason = "STOPPED_BY_PATIENCE"
            break
    else:
        reason = "STOPPED_BY_MAX_ITER"

    return GAResult(
        best_centroids=best_chrom.reshape(cfg.k, cfg.d),
        best_sse=best_sse,
        history=history,
        initial_sse=initial_sse,
        final_generation=len(history) - 1,
        termination_reason=reason,
        n_evaluations=n_eval,
        config=cfg,
    )
