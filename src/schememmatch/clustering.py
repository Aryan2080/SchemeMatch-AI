"""Numpy-only clustering primitives for the FI Option B experiment.

Why not sklearn: install into this venv was denied by the sandbox classifier,
and the user already authorized MiniBatch K-Means as the algorithm. We implement
only what's needed, test each piece, and keep the behaviour reproducible.

Contents:
- MiniBatchKMeans — with k-means++ init, batch running-mean update, convergence on
  center movement, and reassignment of starved clusters.
- silhouette_sampled — memory-conscious silhouette over a stratified sample.
- davies_bouldin_index, calinski_harabasz_index — full-data (centroid-based; cheap).
- adjusted_rand_index, normalized_mutual_info — contingency-table based.
- cramers_v — categorical association.
- majority_prediction_accuracy, balanced_accuracy — supervised evaluation of a clustering.
- majority_class_baseline — fraction of the largest class.

All functions are deterministic given a numpy random seed.
"""
from __future__ import annotations
from typing import Optional

import numpy as np


# -----------------------------------------------------------------------------
# k-means++ initialisation
# -----------------------------------------------------------------------------
def _kmeans_plus_plus_init(X: np.ndarray, k: int, rng: np.random.Generator) -> np.ndarray:
    n = len(X)
    centers = np.empty((k, X.shape[1]), dtype=np.float64)
    i0 = int(rng.integers(0, n))
    centers[0] = X[i0]
    dist2 = ((X - centers[0]) ** 2).sum(axis=1)
    for j in range(1, k):
        total = dist2.sum()
        if total <= 0:
            centers[j] = X[int(rng.integers(0, n))]
        else:
            p = dist2 / total
            i = int(rng.choice(n, p=p))
            centers[j] = X[i]
        new_d = ((X - centers[j]) ** 2).sum(axis=1)
        dist2 = np.minimum(dist2, new_d)
    return centers


# -----------------------------------------------------------------------------
# MiniBatch K-Means
# -----------------------------------------------------------------------------
class MiniBatchKMeans:
    """MiniBatch K-Means with k-means++ init and reassignment of starved clusters.

    Fit updates centers using the running-mean batch update:

        new_center[c] = (count[c] * old_center[c] + sum_{x in batch, label(x)=c} x)
                        / (count[c] + batch_count[c])

    Convergence criterion: center-movement L2 norm < tol.
    Reassignment: if a cluster's count drops below reassignment_ratio * mean count,
    reinit it from a random batch point.
    """

    def __init__(
        self,
        n_clusters: int,
        seed: int,
        batch_size: int = 1024,
        max_iter: int = 300,
        tol: float = 1e-4,
        reassignment_ratio: float = 0.01,
        max_no_improvement: int = 10,
    ):
        self.n_clusters = int(n_clusters)
        self.seed = int(seed)
        self.batch_size = int(batch_size)
        self.max_iter = int(max_iter)
        self.tol = float(tol)
        self.reassignment_ratio = float(reassignment_ratio)
        self.max_no_improvement = int(max_no_improvement)
        self.centers_: Optional[np.ndarray] = None
        self.counts_: Optional[np.ndarray] = None
        self.labels_: Optional[np.ndarray] = None
        self.inertia_: Optional[float] = None
        self.n_iter_: int = 0
        self.converged_: bool = False
        self.reassignments_total_: int = 0

    def fit(self, X: np.ndarray) -> "MiniBatchKMeans":
        rng = np.random.default_rng(self.seed)
        X = np.ascontiguousarray(X, dtype=np.float64)
        n, d = X.shape
        if n < self.n_clusters:
            raise ValueError(f"n={n} < k={self.n_clusters}")

        self.centers_ = _kmeans_plus_plus_init(X, self.n_clusters, rng)
        self.counts_ = np.zeros(self.n_clusters, dtype=np.float64)
        prev_centers = self.centers_.copy()
        best_inertia_seen = np.inf
        no_improve = 0

        for it in range(self.max_iter):
            self.n_iter_ = it + 1
            # Sample a batch
            if n >= self.batch_size:
                idx = rng.choice(n, size=self.batch_size, replace=False)
            else:
                idx = rng.choice(n, size=self.batch_size, replace=True)
            batch = X[idx]

            # Pairwise squared distance to each center
            diff = batch[:, None, :] - self.centers_[None, :, :]
            d2 = (diff * diff).sum(axis=2)  # (batch_size, k)
            labels_batch = d2.argmin(axis=1)  # (batch_size,)

            # Update centers per cluster (vectorised running mean)
            for c in range(self.n_clusters):
                mask = labels_batch == c
                b_c = int(mask.sum())
                if b_c == 0:
                    continue
                sum_c = batch[mask].sum(axis=0)
                new_count = self.counts_[c] + b_c
                self.centers_[c] = (
                    self.counts_[c] * self.centers_[c] + sum_c
                ) / new_count
                self.counts_[c] = new_count

            # Convergence check
            shift = float(np.sqrt(((self.centers_ - prev_centers) ** 2).sum()))
            prev_centers = self.centers_.copy()

            # Approx inertia on batch for no-improvement tracking
            # (final inertia is computed on full data after fit)
            batch_inertia = float(d2.min(axis=1).sum())
            if batch_inertia < best_inertia_seen - 1e-8:
                best_inertia_seen = batch_inertia
                no_improve = 0
            else:
                no_improve += 1

            if shift < self.tol:
                self.converged_ = True
                break
            if no_improve >= self.max_no_improvement:
                # Still break; batch-inertia hasn't improved in max_no_improvement iterations
                break

            # Reassignment of starved clusters
            mean_count = self.counts_.mean()
            if mean_count > 0:
                starved = np.where(self.counts_ < self.reassignment_ratio * mean_count)[0]
                for s in starved:
                    self.centers_[s] = batch[int(rng.integers(0, self.batch_size))]
                    self.counts_[s] = mean_count
                    self.reassignments_total_ += 1

        # Final labels and inertia on full data
        self.labels_ = self._predict(X).astype(np.int32)
        resid = X - self.centers_[self.labels_]
        self.inertia_ = float((resid * resid).sum())
        return self

    def _predict(self, X: np.ndarray) -> np.ndarray:
        # Vectorised argmin; d=5 keeps this cheap at n=25,849 and k≤8
        diff = X[:, None, :] - self.centers_[None, :, :]
        d2 = (diff * diff).sum(axis=2)
        return d2.argmin(axis=1)

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self._predict(np.ascontiguousarray(X, dtype=np.float64)).astype(np.int32)


# -----------------------------------------------------------------------------
# Silhouette (stratified-sample, memory-conscious)
# -----------------------------------------------------------------------------
def silhouette_sampled(
    X: np.ndarray,
    labels: np.ndarray,
    sample_size: int = 2500,
    seed: int = 0,
) -> dict:
    """Mean silhouette over a stratified sample.

    For each sample point i: compute distance to every point in the dataset,
    then a_i = mean within-cluster distance (excluding self), b_i = min over
    other clusters of mean distance to that cluster's points.
    Memory per sample point: O(n * 8 B) ≈ 206 KB at n=25,849; no N×N matrix.
    """
    rng = np.random.default_rng(seed)
    X = np.ascontiguousarray(X, dtype=np.float64)
    labels = np.asarray(labels)
    n = len(X)
    unique_labels = np.unique(labels)

    # Stratified sampling, at least 1 per present cluster
    sample_idx = []
    for lab in unique_labels:
        lab_idx = np.where(labels == lab)[0]
        if len(lab_idx) == 0:
            continue
        n_lab = max(1, int(round(sample_size * len(lab_idx) / n)))
        n_lab = min(n_lab, len(lab_idx))
        sample_idx.append(rng.choice(lab_idx, size=n_lab, replace=False))
    sample_idx = np.concatenate(sample_idx)
    sample_size_actual = len(sample_idx)

    if len(unique_labels) < 2:
        return {"silhouette": 0.0, "sample_size": sample_size_actual, "seed": int(seed)}

    scores = np.empty(sample_size_actual, dtype=np.float64)
    for pos, i in enumerate(sample_idx):
        li = labels[i]
        # Distance from i to all points
        diff = X - X[i]
        d_i = np.sqrt((diff * diff).sum(axis=1))
        same = labels == li
        # a_i: mean within-cluster distance, excluding self
        same_count = int(same.sum()) - 1
        if same_count <= 0:
            scores[pos] = 0.0
            continue
        a_i = (d_i[same].sum() - 0.0) / same_count  # d_i[i] == 0 so subtract nothing
        # b_i: nearest-other-cluster mean distance
        b_i = np.inf
        for lab in unique_labels:
            if lab == li:
                continue
            other = labels == lab
            if other.any():
                mean_d = float(d_i[other].mean())
                if mean_d < b_i:
                    b_i = mean_d
        if not np.isfinite(b_i):
            scores[pos] = 0.0
        else:
            m = max(a_i, b_i)
            scores[pos] = (b_i - a_i) / m if m > 0 else 0.0

    return {
        "silhouette": float(scores.mean()),
        "sample_size": int(sample_size_actual),
        "seed": int(seed),
    }


# -----------------------------------------------------------------------------
# Davies-Bouldin
# -----------------------------------------------------------------------------
def davies_bouldin_index(X: np.ndarray, labels: np.ndarray) -> float:
    X = np.ascontiguousarray(X, dtype=np.float64)
    labels = np.asarray(labels)
    unique_labels = np.unique(labels)
    k = len(unique_labels)
    if k < 2:
        return float("nan")
    centroids = np.array([X[labels == lab].mean(axis=0) for lab in unique_labels])
    # Within-cluster mean distance to centroid
    s = np.zeros(k)
    for i, lab in enumerate(unique_labels):
        members = X[labels == lab]
        if len(members) > 0:
            diffs = members - centroids[i]
            s[i] = np.sqrt((diffs * diffs).sum(axis=1)).mean()
    db_sum = 0.0
    for i in range(k):
        best = 0.0
        for j in range(k):
            if i == j:
                continue
            delta = centroids[i] - centroids[j]
            d_ij = float(np.sqrt((delta * delta).sum()))
            if d_ij > 0:
                r = (s[i] + s[j]) / d_ij
                if r > best:
                    best = r
        db_sum += best
    return float(db_sum / k)


# -----------------------------------------------------------------------------
# Calinski-Harabasz
# -----------------------------------------------------------------------------
def calinski_harabasz_index(X: np.ndarray, labels: np.ndarray) -> float:
    X = np.ascontiguousarray(X, dtype=np.float64)
    labels = np.asarray(labels)
    n = len(X)
    unique_labels = np.unique(labels)
    k = len(unique_labels)
    if k < 2 or n <= k:
        return float("nan")
    overall_mean = X.mean(axis=0)
    ss_b = 0.0
    ss_w = 0.0
    for lab in unique_labels:
        members = X[labels == lab]
        n_c = len(members)
        if n_c == 0:
            continue
        centroid = members.mean(axis=0)
        delta = centroid - overall_mean
        ss_b += n_c * (delta * delta).sum()
        diffs = members - centroid
        ss_w += (diffs * diffs).sum()
    if ss_w <= 0:
        return float("inf")
    return float((ss_b / (k - 1)) / (ss_w / (n - k)))


# -----------------------------------------------------------------------------
# Contingency-table helpers
# -----------------------------------------------------------------------------
def _contingency(labels_a: np.ndarray, labels_b: np.ndarray) -> np.ndarray:
    ua, ia = np.unique(labels_a, return_inverse=True)
    ub, ib = np.unique(labels_b, return_inverse=True)
    tab = np.zeros((len(ua), len(ub)), dtype=np.int64)
    np.add.at(tab, (ia, ib), 1)
    return tab


# -----------------------------------------------------------------------------
# Adjusted Rand Index
# -----------------------------------------------------------------------------
def adjusted_rand_index(labels_a: np.ndarray, labels_b: np.ndarray) -> float:
    tab = _contingency(np.asarray(labels_a), np.asarray(labels_b))
    n = int(tab.sum())
    if n < 2:
        return float("nan")
    # Use Python int for pair-count products to avoid int64 overflow when n ~ 5e5.
    sum_ij = int((tab * (tab - 1) // 2).sum())
    a_i = tab.sum(axis=1)
    b_j = tab.sum(axis=0)
    sum_a = int((a_i * (a_i - 1) // 2).sum())
    sum_b = int((b_j * (b_j - 1) // 2).sum())
    n_c2 = n * (n - 1) // 2
    expected = (sum_a * sum_b) / n_c2
    max_index = (sum_a + sum_b) / 2
    denom = max_index - expected
    if denom == 0:
        return 1.0 if float(sum_ij) == expected else 0.0
    return float((sum_ij - expected) / denom)


# -----------------------------------------------------------------------------
# NMI (arithmetic mean normalisation)
# -----------------------------------------------------------------------------
def normalized_mutual_info(labels_a: np.ndarray, labels_b: np.ndarray) -> float:
    tab = _contingency(np.asarray(labels_a), np.asarray(labels_b))
    n = tab.sum()
    if n == 0:
        return float("nan")
    p_ab = tab / n
    p_a = tab.sum(axis=1) / n
    p_b = tab.sum(axis=0) / n
    with np.errstate(divide="ignore", invalid="ignore"):
        log_term = np.where(
            (p_ab > 0) & (p_a[:, None] > 0) & (p_b[None, :] > 0),
            np.log(p_ab / (p_a[:, None] * p_b[None, :] + 1e-300) + 1e-300),
            0.0,
        )
        mi = float((p_ab * log_term).sum())
    h_a = -float((p_a[p_a > 0] * np.log(p_a[p_a > 0])).sum())
    h_b = -float((p_b[p_b > 0] * np.log(p_b[p_b > 0])).sum())
    if h_a + h_b == 0:
        return 1.0
    return 2 * mi / (h_a + h_b)


# -----------------------------------------------------------------------------
# Cramér's V
# -----------------------------------------------------------------------------
def cramers_v(labels_a: np.ndarray, labels_b: np.ndarray) -> float:
    tab = _contingency(np.asarray(labels_a), np.asarray(labels_b)).astype(np.float64)
    n = tab.sum()
    if n == 0:
        return float("nan")
    row = tab.sum(axis=1, keepdims=True)
    col = tab.sum(axis=0, keepdims=True)
    expected = row @ col / n
    with np.errstate(divide="ignore", invalid="ignore"):
        chi2 = np.where(expected > 0, (tab - expected) ** 2 / expected, 0.0).sum()
    r, c = tab.shape
    denom = n * (min(r, c) - 1)
    if denom <= 0:
        return 0.0
    return float(np.sqrt(chi2 / denom))


# -----------------------------------------------------------------------------
# Supervised evaluation
# -----------------------------------------------------------------------------
def majority_prediction_accuracy(
    cluster_labels: np.ndarray, true_labels: np.ndarray
) -> float:
    cluster_labels = np.asarray(cluster_labels)
    true_labels = np.asarray(true_labels).astype(np.int64)
    n = len(cluster_labels)
    if n == 0:
        return float("nan")
    correct = 0
    for c in np.unique(cluster_labels):
        mask = cluster_labels == c
        if not mask.any():
            continue
        bc = np.bincount(true_labels[mask])
        maj = int(bc.argmax())
        correct += int((true_labels[mask] == maj).sum())
    return float(correct / n)


def balanced_accuracy(
    cluster_labels: np.ndarray, true_labels: np.ndarray
) -> float:
    cluster_labels = np.asarray(cluster_labels)
    true_labels = np.asarray(true_labels).astype(np.int64)
    pred = np.zeros_like(true_labels)
    for c in np.unique(cluster_labels):
        mask = cluster_labels == c
        if not mask.any():
            continue
        bc = np.bincount(true_labels[mask])
        maj = int(bc.argmax())
        pred[mask] = maj
    classes = np.unique(true_labels)
    per_class_recall = []
    for cls in classes:
        mask = true_labels == cls
        if not mask.any():
            continue
        per_class_recall.append(float((pred[mask] == cls).mean()))
    if not per_class_recall:
        return float("nan")
    return float(np.mean(per_class_recall))


def majority_class_baseline(true_labels: np.ndarray) -> float:
    true_labels = np.asarray(true_labels).astype(np.int64)
    if len(true_labels) == 0:
        return float("nan")
    bc = np.bincount(true_labels)
    return float(bc.max() / len(true_labels))
