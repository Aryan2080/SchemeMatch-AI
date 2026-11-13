"""Stage 4 Phase 2 preprocessing primitives.

Numerical transformations (log1p, signed log1p, sqrt, identity) and
categorical encoding (one-hot with NaN preserved, binary projection).

Design notes:

- No module in this file auto-imputes NaN. Every transform preserves NaN.
- log1p is guarded against negative inputs: if any raw value is < 0, an
  AssertionError fires at fit time (the caller must switch to signed_log1p).
- signed_log1p is `sign(x) * log1p(|x|)` so legitimate negatives keep sign.
- One-hot encoding returns a DataFrame of 0/1 ints, with all-zero rows for
  NaN inputs (no "is_missing" synthetic category is introduced unless the
  caller explicitly asks).
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def log1p_nonneg(x: pd.Series) -> pd.Series:
    """log1p on a non-negative series; NaN propagates.

    Raises AssertionError if ANY non-null value is strictly negative.
    """
    nn = x.dropna()
    if len(nn):
        min_v = float(nn.min())
        assert min_v >= 0.0, (
            f"log1p_nonneg received a negative value (min={min_v}); "
            "switch to signed_log1p for legitimately signed data")
    return np.log1p(x.astype("float64"))


def signed_log1p(x: pd.Series) -> pd.Series:
    """sign(x) * log1p(|x|); NaN propagates."""
    a = x.astype("float64")
    return np.sign(a) * np.log1p(np.abs(a))


def sqrt_nonneg(x: pd.Series) -> pd.Series:
    """Square-root for non-negative series; NaN propagates."""
    nn = x.dropna()
    if len(nn):
        min_v = float(nn.min())
        assert min_v >= 0.0, f"sqrt_nonneg received negative value: {min_v}"
    return np.sqrt(x.astype("float64"))


def identity(x: pd.Series) -> pd.Series:
    """No transform; cast to float64 to standardise dtypes."""
    return x.astype("float64")


def onehot_nullable(x: pd.Series, prefix: str,
                     categories: list | None = None) -> pd.DataFrame:
    """One-hot encode a categorical series.

    - Each category produces a {0, 1} column named `<prefix>_<category>`.
    - NaN input rows produce ALL-ZERO one-hot rows (no `_missing` column).
    - If `categories` is provided, only those categories are emitted
      (useful for enforcing a stable schema across train/validation splits).
    """
    out = pd.DataFrame(index=x.index)
    cats = (list(categories) if categories is not None
            else sorted({v for v in x.dropna().unique()}, key=lambda z: str(z)))
    for c in cats:
        safe = str(c).replace(" ", "_").replace("/", "_").replace("-", "_")
        # NaN-aware comparison: NaN inputs produce 0 (no synthetic missing col)
        out[f"{prefix}_{safe}"] = (x == c).fillna(False).astype("int8")
    return out


def binary_from_code(x: pd.Series, true_code: int) -> pd.Series:
    """Project a 2-value numeric code to a nullable boolean.

    Where x == true_code -> True; where x != true_code AND not null -> False;
    where x is null -> pd.NA.
    """
    out = pd.Series(pd.NA, index=x.index, dtype="boolean")
    out[x == true_code] = True
    nonnull = x.notna()
    out[nonnull & (x != true_code)] = False
    return out


__all__ = ["log1p_nonneg", "signed_log1p", "sqrt_nonneg", "identity",
             "onehot_nullable", "binary_from_code"]
