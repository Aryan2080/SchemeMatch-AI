"""PAM (Partitioning Around Medoids) from scratch, numpy-only.

Uses a precomputed pairwise distance matrix. BUILD (greedy init) + SWAP
(single best swap per round) phases. Deterministic given seed.

Infinite distances (ineligible pairs per Option C overlap policy) are handled:
a point is assigned to the "nearest" medoid among those that have a FINITE
distance; a point with no finite distance to any medoid gets label -1
("insufficient overlap") and is excluded from the cost sum until a medoid
becomes finite-reachable (in practice, if the finite-distance graph is
connected, every point will reach at least one medoid).

Note: PAM with ∞ distances behaves differently than vanilla PAM. We document
this and treat unreachable points honestly as noise.
"""
from __future__ import annotations
import numpy as np


class PAM:
    def __init__(self, k: int, seed: int, max_swap_rounds: int = 100):
        self.k = int(k)
        self.seed = int(seed)
        self.max_swap_rounds = int(max_swap_rounds)
        self.medoid_indices_: np.ndarray | None = None
        self.labels_: np.ndarray | None = None
        self.cost_: float | None = None
        self.n_swap_rounds_: int = 0
        self.n_unreachable_: int = 0

    def fit(self, D: np.ndarray) -> "PAM":
        D = np.asarray(D, dtype=np.float64)
        n = D.shape[0]
        assert D.shape == (n, n), "distance matrix must be square"
        rng = np.random.default_rng(self.seed)

        # BUILD: first medoid = point with minimum total finite distance to others
        finite_rowsum = np.where(np.isinf(D), 0, D).sum(axis=1)
        # Count of finite neighbours (excluding self)
        finite_count = (np.isfinite(D) & (np.arange(n)[None, :] != np.arange(n)[:, None])).sum(axis=1)
        # Normalised score to penalise points with few finite neighbours
        score = np.where(finite_count > 0, finite_rowsum / finite_count, np.inf)
        first = int(np.argmin(score))
        medoids = [first]

        # Greedy add remaining medoids: each one chosen to minimise total cost
        for _ in range(1, self.k):
            # For every candidate c, compute total cost if added as a medoid
            # cost = sum_i min_over_current_medoids_plus_c(D[i, m])
            best_c = -1
            best_cost = np.inf
            current = np.array(medoids)
            cur_dists = D[:, current]  # (n, m)
            cur_min = cur_dists.min(axis=1)  # (n,)
            # cur_min can contain inf for points unreachable from the current medoid set
            for c in range(n):
                if c in medoids:
                    continue
                new_dists = np.minimum(cur_min, D[:, c])
                finite_mask = np.isfinite(new_dists)
                cost = new_dists[finite_mask].sum() if finite_mask.any() else np.inf
                # Prefer candidates that reduce unreachable count
                n_unreach = int((~finite_mask).sum())
                score_val = (n_unreach * 1e12) + cost  # strong penalty on unreachable
                if score_val < best_cost:
                    best_cost = score_val
                    best_c = c
            if best_c < 0:
                break
            medoids.append(best_c)

        medoids = np.array(medoids, dtype=np.int64)

        # SWAP phase
        def _assign(med):
            d = D[:, med]  # (n, k)
            d_min = d.min(axis=1)  # (n,)
            labels = d.argmin(axis=1).astype(np.int32)
            labels[~np.isfinite(d_min)] = -1
            cost = d_min[np.isfinite(d_min)].sum() if np.isfinite(d_min).any() else np.inf
            return labels, cost, d_min

        labels, cost, d_min = _assign(medoids)

        for swap_round in range(self.max_swap_rounds):
            improved = False
            best_cost_round = cost
            best_swap = (-1, -1)
            # Vectorised candidate evaluation per medoid slot
            for mi in range(self.k):
                # For each non-medoid candidate h, compute new cost if h replaces medoid mi
                others = np.delete(medoids, mi)
                d_others = D[:, others]  # (n, k-1)
                d_others_min = d_others.min(axis=1) if len(others) > 0 else np.full(n, np.inf)
                for h in range(n):
                    if h in medoids:
                        continue
                    d_h = D[:, h]  # (n,)
                    new_min = np.minimum(d_others_min, d_h)
                    finite_mask = np.isfinite(new_min)
                    if not finite_mask.any():
                        continue
                    new_cost = new_min[finite_mask].sum()
                    # Penalise unreachable increases
                    n_unreach = int((~finite_mask).sum())
                    cur_unreach = int(np.sum(~np.isfinite(d_min)))
                    if n_unreach > cur_unreach:
                        continue  # Never accept a swap that increases unreachable count
                    if new_cost + 1e-12 < best_cost_round:
                        best_cost_round = new_cost
                        best_swap = (mi, h)
                        improved = True
            if not improved:
                self.n_swap_rounds_ = swap_round
                break
            medoids[best_swap[0]] = best_swap[1]
            labels, cost, d_min = _assign(medoids)

        self.medoid_indices_ = medoids
        self.labels_ = labels
        self.cost_ = float(cost)
        self.n_unreachable_ = int((labels == -1).sum())
        return self
