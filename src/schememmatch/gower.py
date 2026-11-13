"""Gower pairwise-distance primitives for Option C sensitivity experiment.

Zero-variance-aware, pairwise-overlap-aware, memory-conscious. Pure numpy.

Features are declared with per-feature kind in {"continuous", "nominal"} and a
family tag. Continuous features are range-normalised using an IQR-based range
(so a few outliers don't compress legitimate variation). Nominal features
produce 0/1 per-feature dissimilarity.

For a pair (i, j):
- valid_feature_count = count of features where BOTH rows are non-NaN AND the
  feature is not zero-variance on the fit cohort.
- weighted_overlap_share = sum(w_f for valid f) / sum(w_f for all non-excluded f).
- If valid_feature_count < 4 OR weighted_overlap_share < min_wshare → distance = np.inf.
- Else distance = sum(w_f * d_f(i, j) for valid f) / sum(w_f for valid f).

No missingness indicators. Structural and unanswered NaN are treated identically
(both drop the feature from the pair's distance) per the Option C design.

Nothing in here uses `mlt`.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np


@dataclass
class FeatureSpec:
    name: str
    kind: str          # "continuous" or "nominal"
    family: str        # "scale", "maturity", "structural", "credit", ...
    pre_transform: Optional[str] = None  # "log1p" | "sqrt" | None
    # Filled by fit():
    range_: Optional[float] = None       # IQR * 1.5
    is_zero_variance_: bool = False
    exclusion_reason_: Optional[str] = None


NORMALIZATION_POLICY_A = "A"
NORMALIZATION_POLICY_B_HISTORICAL = "B_historical"
NORMALIZATION_POLICY_VERSION = {
    NORMALIZATION_POLICY_A: (
        "Policy A (standard Gower, approved 2026-11-09): primary range = IQR × 1.5; "
        "when IQR = 0 and span > 0, fall back to (max − min). Genuinely zero-range "
        "features (max == min) are caught by the n_unique ≤ 1 zero-variance test "
        "and excluded from the distance."
    ),
    NORMALIZATION_POLICY_B_HISTORICAL: (
        "Policy B (historical, Option C v1 2026-11-09): primary range = IQR × 1.5; "
        "when IQR = 0 and span > 0, fall back to (max − min) × 0.5. Preserved for "
        "reproducibility of the original Option C PAM outputs; deprecated for new work."
    ),
}


def fit_feature_specs(
    data: dict[str, np.ndarray],
    specs: Sequence[FeatureSpec],
    normalization_policy: str = NORMALIZATION_POLICY_A,
) -> list[FeatureSpec]:
    """Fit per-feature range / zero-variance flag from the cohort data.

    Args:
        data: dict mapping feature name -> raw 1-D array (may contain NaN or
              "None" / "nan" strings for nominal). Nominal features are passed
              as object/string arrays; continuous features as float arrays.
        normalization_policy: one of "A" (standard, DEFAULT since 2026-11-09)
              or "B_historical" (deprecated; preserved for reproducing the
              original Option C PAM outputs). Both policies use IQR × 1.5 as
              the primary range; they differ in the fallback when IQR = 0:
              Policy A uses (max − min), Policy B uses (max − min) × 0.5.

    Zero-variance definition: a feature is zero-variance iff it has 0 or 1
    distinct non-null values in the fit cohort. These are excluded entirely
    from the distance (constant-feature with zero contribution).
    """
    if normalization_policy not in NORMALIZATION_POLICY_VERSION:
        raise ValueError(
            f"normalization_policy must be one of "
            f"{list(NORMALIZATION_POLICY_VERSION.keys())}; got {normalization_policy!r}"
        )
    fitted = []
    for spec in specs:
        x = data[spec.name]
        if spec.kind == "continuous":
            x = np.asarray(x, dtype=np.float64)
            x_nn = x[~np.isnan(x)]
            if spec.pre_transform == "log1p":
                x_t = np.log1p(np.where(x_nn < 0, 0, x_nn))
            elif spec.pre_transform == "sqrt":
                x_t = np.sqrt(np.where(x_nn < 0, 0, x_nn))
            else:
                x_t = x_nn
            if x_t.size == 0:
                r = 1.0
                n_unique = 0
                range_method = "empty_cohort_default_1.0"
            else:
                n_unique = int(np.unique(x_t).size)
                q25, q75 = np.percentile(x_t, [25, 75])
                iqr = float(q75 - q25)
                if iqr > 0:
                    r = iqr * 1.5
                    range_method = "iqr_x_1.5"
                else:
                    span = float(x_t.max() - x_t.min())
                    if span > 0:
                        if normalization_policy == NORMALIZATION_POLICY_A:
                            r = span
                            range_method = "policyA_max_minus_min"
                        else:
                            r = span * 0.5
                            range_method = "policyB_historical_max_minus_min_x_0.5"
                    else:
                        r = 1e-9  # Never reached in practice: span=0 → n_unique=1 → zero-variance
                        range_method = "epsilon_fallback_zero_range"
            # Zero-variance iff n_unique <= 1
            is_zv = n_unique <= 1
            zv_reason = (
                "zero variance on fit cohort (≤ 1 unique value — excluded as constant feature)"
                if is_zv else None
            )
        elif spec.kind == "nominal":
            vals = np.asarray(x)
            not_null = (vals != None) & (vals != "nan") & (vals != "") & (vals == vals)
            try:
                nn = vals[not_null]
            except Exception:
                nn = vals
            uniq = set(str(v) for v in nn)
            is_zv = len(uniq) <= 1
            r = 1.0
            zv_reason = (
                "zero variance on fit cohort (≤ 1 unique category — excluded as constant feature)"
                if is_zv else None
            )
            range_method = "nominal_0_or_1"
        else:
            raise ValueError(f"unknown kind: {spec.kind}")

        fs = FeatureSpec(
            name=spec.name, kind=spec.kind, family=spec.family,
            pre_transform=spec.pre_transform,
            range_=float(r) if spec.kind == "continuous" else None,
            is_zero_variance_=bool(is_zv),
            exclusion_reason_=zv_reason,
        )
        fs.range_method_ = range_method
        fs.normalization_policy_ = normalization_policy
        fitted.append(fs)
    return fitted


def family_w2_weights(
    specs: Sequence[FeatureSpec],
    exclude_zero_variance: bool = True,
) -> dict[str, float]:
    """Recompute W2 (1/sqrt(k)) weights per family after excluding
    zero-variance features."""
    active = [s for s in specs
              if not (exclude_zero_variance and s.is_zero_variance_)]
    family_count: dict[str, int] = {}
    for s in active:
        family_count[s.family] = family_count.get(s.family, 0) + 1
    weights = {}
    for s in active:
        weights[s.name] = 1.0 / np.sqrt(family_count[s.family])
    return weights


def _normalise_continuous(values: np.ndarray, spec: FeatureSpec) -> np.ndarray:
    """Apply pre-transform (log1p/sqrt/none). Returns float64 with NaN preserved."""
    v = np.asarray(values, dtype=np.float64)
    out = np.full_like(v, np.nan, dtype=np.float64)
    nn = ~np.isnan(v)
    if spec.pre_transform == "log1p":
        out[nn] = np.log1p(np.where(v[nn] < 0, 0, v[nn]))
    elif spec.pre_transform == "sqrt":
        out[nn] = np.sqrt(np.where(v[nn] < 0, 0, v[nn]))
    else:
        out[nn] = v[nn]
    return out


def prepare_feature_arrays(
    data: dict[str, np.ndarray],
    specs: Sequence[FeatureSpec],
) -> tuple[np.ndarray, np.ndarray, list[FeatureSpec], np.ndarray]:
    """Build (values, availability, active_specs, weight_vector) arrays.

    values : (n, F) float64 — pre-transformed values; NaN for unobserved.
             For nominal features we store integer codes (0, 1, 2, ...).
    availability : (n, F) bool — True where observed.
    active_specs : list of FeatureSpec with is_zero_variance_ already filled.
                   Includes ALL specs (zero-variance or not) for traceability.
    weight_vector : (F',) float64 — the W2 weights for the ACTIVE (non-zero-
                   variance) features, in the order of active_specs filtered.
    Returns also the (n, F) availability for ACTIVE features only.
    """
    n = len(next(iter(data.values())))
    F = len(specs)
    values = np.full((n, F), np.nan, dtype=np.float64)
    avail = np.zeros((n, F), dtype=bool)
    for fi, spec in enumerate(specs):
        raw = data[spec.name]
        if spec.kind == "continuous":
            vals = _normalise_continuous(raw, spec)
            values[:, fi] = vals
            avail[:, fi] = ~np.isnan(vals)
        else:
            # Nominal → integer codes
            raw_arr = np.asarray(raw, dtype=object)
            codes = np.full(n, -1, dtype=np.int64)
            uniq_map = {}
            next_code = 0
            for r in range(n):
                v = raw_arr[r]
                if v is None or (isinstance(v, float) and np.isnan(v)):
                    continue
                vs = str(v)
                if vs == "nan" or vs == "":
                    continue
                if vs not in uniq_map:
                    uniq_map[vs] = next_code
                    next_code += 1
                codes[r] = uniq_map[vs]
            values[:, fi] = codes.astype(np.float64)
            avail[:, fi] = codes != -1
    return values, avail


def compute_gower_pairwise(
    values: np.ndarray,
    avail: np.ndarray,
    specs: Sequence[FeatureSpec],
    weights: np.ndarray,
    active_mask: np.ndarray,
    min_feature_count: int = 4,
    min_weighted_share: float = 0.50,
    row_chunk: int = 500,
) -> np.ndarray:
    """Compute n × n Gower distance matrix.

    Pairs failing the overlap policy get np.inf (never NaN, never finite large).
    """
    n = values.shape[0]
    # Use only active features (non-zero-variance)
    v = values[:, active_mask]
    a = avail[:, active_mask]
    specs_active = [s for s, m in zip(specs, active_mask) if m]
    F = v.shape[1]
    assert weights.shape == (F,)
    total_w = float(weights.sum())

    is_nominal = np.array([s.kind == "nominal" for s in specs_active], dtype=bool)
    ranges = np.array([s.range_ if s.kind == "continuous" else 1.0
                        for s in specs_active], dtype=np.float64)

    D = np.empty((n, n), dtype=np.float32)
    for r0 in range(0, n, row_chunk):
        r1 = min(r0 + row_chunk, n)
        for c0 in range(0, n, row_chunk):
            c1 = min(c0 + row_chunk, n)
            # For each (i, j) in [r0:r1] × [c0:c1]
            vi = v[r0:r1][:, None, :]   # (A, 1, F)
            vj = v[c0:c1][None, :, :]   # (1, B, F)
            ai = a[r0:r1][:, None, :]
            aj = a[c0:c1][None, :, :]
            both = ai & aj              # (A, B, F)
            # Per-feature dissimilarity:
            # Continuous: |vi - vj| / range (clipped to [0,1])
            # Nominal: 0 if vi==vj else 1
            diff = np.abs(vi - vj)      # (A, B, F)
            # For nominal, replace with (vi != vj) * 1
            # Vectorise: for continuous columns, use diff / range; for nominal, use (diff > 0.5)
            diss = np.where(
                is_nominal[None, None, :],
                (diff > 0.5).astype(np.float64),
                np.minimum(diff / ranges[None, None, :], 1.0),
            )
            # Zero out invalid entries
            diss = np.where(both, diss, 0.0)
            w_both = np.where(both, weights[None, None, :], 0.0)
            num = (diss * w_both).sum(axis=2)
            denom = w_both.sum(axis=2)
            # Compute pair-validity flags
            cnt = both.sum(axis=2)
            wshare = denom / total_w
            valid = (cnt >= min_feature_count) & (wshare >= min_weighted_share)
            # Pair distance
            with np.errstate(divide="ignore", invalid="ignore"):
                dist = np.where(valid, num / np.where(denom > 0, denom, 1.0), np.inf)
            D[r0:r1, c0:c1] = dist.astype(np.float32)

    # Ensure symmetry (floating point drift is tiny but normalise)
    D = np.minimum(D, D.T)
    # Zero diagonal
    np.fill_diagonal(D, 0.0)
    return D


def pairwise_overlap_diagnostics(
    avail: np.ndarray,
    weights: np.ndarray,
    active_mask: np.ndarray,
    row_chunk: int = 500,
) -> dict:
    """Streaming computation of pairwise-overlap counts and weighted shares.

    Returns a dict with per-pair-type aggregates — but we don't know pair types
    here (SHG/NKO). Caller can pass group masks separately.
    """
    a = avail[:, active_mask]
    n = a.shape[0]
    total_w = float(weights.sum())
    # Return raw overlap count and weighted overlap matrices (upper triangle only to save space)
    iu, ju = np.triu_indices(n, k=1)
    count = (a[iu].astype(np.int8) & a[ju].astype(np.int8)).sum(axis=1).astype(np.int16)
    wshare = ((a[iu].astype(np.float32) * a[ju].astype(np.float32))
              * weights.astype(np.float32)).sum(axis=1) / total_w
    return {"iu": iu, "ju": ju, "count": count, "weighted_share": wshare,
            "total_weight": total_w}
