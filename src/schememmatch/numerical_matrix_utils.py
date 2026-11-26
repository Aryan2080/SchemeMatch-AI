"""Small, data-independent helpers for Stage 1B numerical matrices.

The reader retains only requested composite-key rows across bounded Parquet
batches. Parquet pages may still contain non-requested rows in the current
batch; callers must not describe this as physical page-level isolation.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd
import pyarrow.parquet as pq


def select_ordered_split_keys(
    split_assignments: pd.DataFrame,
    *,
    key_columns: Sequence[str],
    assignment_column: str,
    assignments_by_partition: dict[str, str],
    key_widths: Sequence[int],
) -> dict[str, list[tuple[str, ...]]]:
    """Select exact split keys while preserving each split's source row order."""
    key_columns = tuple(key_columns)
    widths = tuple(key_widths)
    if (not key_columns or len(widths) != len(key_columns)
            or assignment_column in key_columns
            or not assignments_by_partition
            or len(set(assignments_by_partition.values())) != len(assignments_by_partition)):
        raise ValueError("invalid split-key selection contract")
    missing = [name for name in (*key_columns, assignment_column)
               if name not in split_assignments.columns]
    if missing:
        raise ValueError(f"split assignments are missing required columns: {missing}")

    normalized_all: list[tuple[str, ...]] = []
    for values in split_assignments.loc[:, list(key_columns)].itertuples(index=False, name=None):
        if any(value is None or pd.isna(value) for value in values):
            raise ValueError("split assignments contain a null composite key component")
        normalized_all.append(tuple(str(value).zfill(width) for value, width in zip(values, widths)))
    if len(normalized_all) != len(set(normalized_all)):
        raise ValueError("split assignments contain duplicate composite keys")

    result: dict[str, list[tuple[str, ...]]] = {}
    assignments = split_assignments[assignment_column]
    for partition, assignment in assignments_by_partition.items():
        if type(partition) is not str or not partition or type(assignment) is not str:
            raise ValueError("partition and assignment labels must be non-empty strings")
        result[partition] = [
            key for key, value in zip(normalized_all, assignments)
            if value == assignment
        ]
    return result


def read_partitioned_keyed_parquet(
    path: Path,
    *,
    requested_keys_by_partition: dict[str, Sequence[tuple[str, ...]]],
    key_columns: Sequence[str],
    feature_columns: Sequence[str],
    key_widths: Sequence[int],
    batch_size: int = 65_536,
) -> dict[str, pd.DataFrame]:
    """Read a projected stream and retain cohort rows in each cohort's order.

    Cohorts are materialized as separate frames, never as a combined feature
    frame. Non-requested rows in a bounded Arrow batch are discarded immediately;
    their projected values can still be transiently resident in that batch.
    Duplicate requested keys across or within cohorts, duplicate matching source
    keys, missing source keys, invalid null keys, and ambiguous columns fail closed.
    """
    path = Path(path)
    key_columns = tuple(key_columns)
    feature_columns = tuple(feature_columns)
    widths = tuple(key_widths)
    if (not key_columns or len(widths) != len(key_columns)
            or len(set(key_columns)) != len(key_columns)
            or len(set(feature_columns)) != len(feature_columns)
            or set(key_columns) & set(feature_columns)):
        raise ValueError("invalid key/feature column contract")
    if type(batch_size) is not int or batch_size <= 0:
        raise ValueError("batch_size must be a positive integer")

    def normalize_key(key: Sequence[object]) -> tuple[str, ...]:
        if len(key) != len(key_columns):
            raise ValueError("composite key has an unexpected width")
        normalized = []
        for value, width in zip(key, widths):
            if value is None:
                raise ValueError("null composite key component")
            normalized.append(str(value).zfill(width))
        return tuple(normalized)

    ordered_by_partition = {
        name: [normalize_key(key) for key in keys]
        for name, keys in requested_keys_by_partition.items()
    }
    if any(type(name) is not str or not name for name in ordered_by_partition):
        raise ValueError("partition names must be non-empty strings")
    positions: dict[tuple[str, ...], tuple[str, int]] = {}
    rows_by_partition: dict[str, list[tuple[object, ...] | None]] = {}
    for partition, ordered_keys in ordered_by_partition.items():
        rows_by_partition[partition] = [None] * len(ordered_keys)
        for position, key in enumerate(ordered_keys):
            if key in positions:
                raise ValueError("requested composite keys contain duplicates across partitions")
            positions[key] = (partition, position)

    parquet_file = pq.ParquetFile(path)
    available = set(parquet_file.schema_arrow.names)
    required = (*key_columns, *feature_columns)
    missing_columns = [name for name in required if name not in available]
    if missing_columns:
        raise ValueError(f"Parquet input is missing required columns: {missing_columns}")

    for batch in parquet_file.iter_batches(batch_size=batch_size, columns=list(required)):
        key_arrays = [batch.column(batch.schema.get_field_index(name)) for name in key_columns]
        feature_arrays = [batch.column(batch.schema.get_field_index(name)) for name in feature_columns]
        for row_index in range(batch.num_rows):
            raw_key = tuple(array[row_index].as_py() for array in key_arrays)
            key = normalize_key(raw_key)
            target = positions.get(key)
            if target is None:
                continue
            partition, target_position = target
            rows = rows_by_partition[partition]
            if rows[target_position] is not None:
                raise ValueError("source Parquet contains a duplicate requested composite key")
            rows[target_position] = tuple(array[row_index].as_py() for array in feature_arrays)

    output: dict[str, pd.DataFrame] = {}
    for partition, ordered_keys in ordered_by_partition.items():
        rows = rows_by_partition[partition]
        missing_count = sum(row is None for row in rows)
        if missing_count:
            raise ValueError(
                f"source Parquet is missing {missing_count} requested keys in {partition}"
            )
        frame = pd.DataFrame(
            [key + tuple(row) for key, row in zip(ordered_keys, rows)],
            columns=[*key_columns, *feature_columns],
        )
        output[partition] = frame.set_index(list(key_columns), drop=False)
    return output


def read_ordered_keyed_parquet(
    path: Path,
    *,
    requested_keys: Sequence[tuple[str, ...]],
    key_columns: Sequence[str],
    feature_columns: Sequence[str],
    key_widths: Sequence[int],
    batch_size: int = 65_536,
) -> pd.DataFrame:
    """Compatibility wrapper for one requested key cohort."""
    return read_partitioned_keyed_parquet(
        path,
        requested_keys_by_partition={"requested": requested_keys},
        key_columns=key_columns,
        feature_columns=feature_columns,
        key_widths=key_widths,
        batch_size=batch_size,
    )["requested"]


def apply_transform(values: np.ndarray, kind: str) -> np.ndarray:
    """Apply a named Stage 1B transform to a 1-D float64 vector."""
    values = np.asarray(values, dtype=np.float64)
    if kind == "log1p":
        if not (values >= 0).all():
            raise ValueError("log1p requires non-negative input")
        return np.log1p(values)
    if kind == "sqrt_nonneg":
        if not (values >= 0).all():
            raise ValueError("sqrt_nonneg requires non-negative input")
        return np.sqrt(values)
    if kind == "signed_log1p":
        return np.sign(values) * np.log1p(np.abs(values))
    raise ValueError(f"unsupported numerical transform: {kind}")


class RobustScalerNumPy:
    """Stage 1B median/IQR scaler, fitted explicitly by the caller's cohort."""

    def __init__(self):
        self.center_ = None
        self.scale_ = None
        self.q25_ = None
        self.q75_ = None
        self.n_fit_ = None

    def fit(self, values: np.ndarray) -> "RobustScalerNumPy":
        values = np.asarray(values, dtype=np.float64).ravel()
        if values.size == 0 or not np.isfinite(values).all():
            raise ValueError("scaler fit requires non-empty finite values")
        self.n_fit_ = int(values.size)
        self.center_ = float(np.median(values))
        q25, q75 = np.percentile(values, [25.0, 75.0])
        self.q25_ = float(q25)
        self.q75_ = float(q75)
        self.iqr_ = float(q75 - q25)
        self.scale_ = self.iqr_ if self.iqr_ > 0 else 1.0
        return self

    def transform(self, values: np.ndarray) -> np.ndarray:
        if self.center_ is None or self.scale_ is None:
            raise ValueError("scaler must be fitted before transform")
        return (np.asarray(values, dtype=np.float64) - self.center_) / self.scale_

    def to_dict(self) -> dict:
        return {
            "center": self.center_,
            "scale": self.scale_,
            "q25": self.q25_,
            "q75": self.q75_,
            "iqr": getattr(self, "iqr_", None),
            "n_fit": self.n_fit_,
        }
