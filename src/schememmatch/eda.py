"""EDA primitives used by notebooks/02_eda_l2.ipynb.

All functions are pure in the sense that they either return a DataFrame/
Figure, or they save to an explicit path passed by the caller. Nothing is
written implicitly.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from .config import FIGURES_DIR, L2_IDENTIFIER_COLS, WEIGHT_COL


# ---------------------------------------------------------------------------
# Classification helpers
# ---------------------------------------------------------------------------

def classify_columns(df: pd.DataFrame,
                     max_categorical_card: int = 50
                     ) -> dict[str, list[str]]:
    """Split columns into identifier / weight / numerical / categorical groups.

    A column is considered *categorical* when its dtype is non-numeric OR when
    it is numeric but has ≤ ``max_categorical_card`` distinct values.
    """
    groups = {"identifier": [], "weight": [], "numerical": [],
              "categorical": [], "other": []}

    for col in df.columns:
        if col in L2_IDENTIFIER_COLS:
            groups["identifier"].append(col)
            continue
        if col == WEIGHT_COL:
            groups["weight"].append(col)
            continue
        series = df[col]
        if pd.api.types.is_numeric_dtype(series):
            n_unique = series.nunique(dropna=True)
            if n_unique <= max_categorical_card:
                groups["categorical"].append(col)
            else:
                groups["numerical"].append(col)
        elif pd.api.types.is_string_dtype(series) or series.dtype == "object":
            groups["categorical"].append(col)
        else:
            groups["other"].append(col)
    return groups


# ---------------------------------------------------------------------------
# Basic summaries
# ---------------------------------------------------------------------------

def missing_summary(df: pd.DataFrame) -> pd.DataFrame:
    n = len(df)
    miss = df.isna().sum()
    return (pd.DataFrame({
                "column": miss.index,
                "n_missing": miss.values,
                "pct_missing": (miss.values / n * 100).round(3),
                "dtype": [str(df[c].dtype) for c in miss.index],
            })
            .sort_values("pct_missing", ascending=False)
            .reset_index(drop=True))


def duplicate_summary(df: pd.DataFrame, key_cols: Sequence[str]) -> dict:
    full_dup = int(df.duplicated().sum())
    key_dup = int(df.duplicated(subset=list(key_cols)).sum())
    return {
        "n_rows": int(len(df)),
        "n_full_row_duplicates": full_dup,
        "n_composite_key_duplicates": key_dup,
    }


def unique_value_summary(df: pd.DataFrame) -> pd.DataFrame:
    return (pd.DataFrame({
                "column": df.columns,
                "n_unique": [df[c].nunique(dropna=True) for c in df.columns],
                "n_non_null": [int(df[c].notna().sum()) for c in df.columns],
                "dtype": [str(df[c].dtype) for c in df.columns],
            })
            .sort_values("n_unique")
            .reset_index(drop=True))


def numeric_describe(df: pd.DataFrame, cols: Iterable[str]) -> pd.DataFrame:
    sub = df[list(cols)].apply(pd.to_numeric, errors="coerce")
    desc = sub.describe(percentiles=[0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]).T
    desc["skew"] = sub.skew(numeric_only=True)
    desc["kurtosis"] = sub.kurtosis(numeric_only=True)
    desc["n_missing"] = sub.isna().sum()
    return desc


def weighted_mean(values: pd.Series, weights: pd.Series) -> float:
    v = pd.to_numeric(values, errors="coerce")
    w = pd.to_numeric(weights, errors="coerce")
    mask = v.notna() & w.notna()
    if not mask.any():
        return float("nan")
    return float(np.average(v[mask], weights=w[mask]))


def categorical_frequency(df: pd.DataFrame, col: str, top_n: int = 20
                          ) -> pd.DataFrame:
    vc = df[col].value_counts(dropna=False).head(top_n)
    pct = (vc / len(df) * 100).round(3)
    return pd.DataFrame({"value": vc.index.astype(str), "count": vc.values,
                         "pct": pct.values})


# ---------------------------------------------------------------------------
# Plot helpers
# ---------------------------------------------------------------------------

def _savefig(fig: plt.Figure, stem: str, out_dir: Path | None = None) -> Path:
    out = Path(out_dir or FIGURES_DIR)
    out.mkdir(parents=True, exist_ok=True)
    png = out / f"{stem}.png"
    svg = out / f"{stem}.svg"
    fig.savefig(png, dpi=150, bbox_inches="tight")
    fig.savefig(svg, bbox_inches="tight")
    plt.close(fig)
    return png


def plot_missingness_bar(df: pd.DataFrame, stem: str,
                         out_dir: Path | None = None) -> Path:
    pct = df.isna().mean().sort_values(ascending=False) * 100
    pct = pct[pct > 0]
    fig, ax = plt.subplots(figsize=(10, max(4, 0.25 * len(pct))))
    sns.barplot(x=pct.values, y=pct.index, ax=ax, color="#4C72B0")
    ax.set_xlabel("% missing")
    ax.set_ylabel("")
    ax.set_title("Missingness by column")
    return _savefig(fig, stem, out_dir)


def plot_histogram(series: pd.Series, stem: str,
                   log_y: bool = False, bins: int = 60,
                   out_dir: Path | None = None) -> Path:
    s = pd.to_numeric(series, errors="coerce").dropna()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(s, bins=bins, color="#4C72B0", edgecolor="white")
    if log_y:
        ax.set_yscale("log")
    ax.set_title(f"Distribution of {series.name}")
    ax.set_xlabel(series.name)
    ax.set_ylabel("count")
    return _savefig(fig, stem, out_dir)


def plot_boxplot(df: pd.DataFrame, col: str, by: str | None,
                 stem: str, out_dir: Path | None = None) -> Path:
    fig, ax = plt.subplots(figsize=(8, 4.5))
    if by is None:
        sns.boxplot(x=pd.to_numeric(df[col], errors="coerce"), ax=ax,
                    color="#4C72B0")
    else:
        sns.boxplot(x=df[by].astype(str),
                    y=pd.to_numeric(df[col], errors="coerce"),
                    ax=ax)
    ax.set_title(f"Boxplot of {col}" + (f" by {by}" if by else ""))
    return _savefig(fig, stem, out_dir)


def plot_frequency(df: pd.DataFrame, col: str, stem: str,
                   top_n: int = 20, out_dir: Path | None = None) -> Path:
    vc = df[col].astype(str).value_counts(dropna=False).head(top_n)
    fig, ax = plt.subplots(figsize=(8, max(3, 0.3 * len(vc))))
    sns.barplot(x=vc.values, y=vc.index, ax=ax, color="#55A868")
    ax.set_title(f"Top {top_n} values of {col}")
    ax.set_xlabel("count")
    return _savefig(fig, stem, out_dir)
