"""Synthetic-only tests for Stage 1B key-bounded feature loading."""
from __future__ import annotations

import pyarrow as pa
import pyarrow.parquet as pq
import numpy as np
import pandas as pd
import pytest

from schememmatch.numerical_matrix_utils import (
    RobustScalerNumPy,
    apply_transform,
    read_ordered_keyed_parquet,
    read_partitioned_keyed_parquet,
    select_ordered_split_keys,
)


KEYS = ("fsu", "segno", "sss", "estno")
WIDTHS = (5, 1, 2, 3)
FEATURES = ("receipts_component_sum_rs", "gross_value_added_market_rs")


def _write_table(path, rows):
    table = pa.Table.from_pylist(rows)
    pq.write_table(table, path)


def _read(path, requested, batch_size=2):
    return read_ordered_keyed_parquet(
        path,
        requested_keys=requested,
        key_columns=KEYS,
        feature_columns=FEATURES,
        key_widths=WIDTHS,
        batch_size=batch_size,
    )


def test_discovery_rows_are_filtered_and_returned_in_requested_order(tmp_path):
    path = tmp_path / "synthetic_master.parquet"
    _write_table(path, [
        {"fsu": "2", "segno": "1", "sss": "01", "estno": "002", FEATURES[0]: 20.0, FEATURES[1]: -2.0},
        {"fsu": "9", "segno": "1", "sss": "01", "estno": "001", FEATURES[0]: 999999.0, FEATURES[1]: 999999.0},
        {"fsu": "1", "segno": "1", "sss": "01", "estno": "001", FEATURES[0]: 10.0, FEATURES[1]: -1.0},
        {"fsu": "8", "segno": "1", "sss": "01", "estno": "001", FEATURES[0]: 888888.0, FEATURES[1]: 888888.0},
    ])
    requested = [("00001", "1", "01", "001"), ("00002", "1", "01", "002")]

    result = read_partitioned_keyed_parquet(
        path,
        requested_keys_by_partition={
            "DISCOVERY": [requested[0]],
            "VALIDATION": [requested[1]],
        },
        key_columns=KEYS,
        feature_columns=FEATURES,
        key_widths=WIDTHS,
        batch_size=2,
    )

    discovery = result["DISCOVERY"]
    validation = result["VALIDATION"]
    assert list(discovery.index) == [requested[0]]
    assert list(validation.index) == [requested[1]]
    assert list(discovery.columns) == [*KEYS, *FEATURES]
    assert discovery[FEATURES[0]].tolist() == [10.0]
    assert validation[FEATURES[0]].tolist() == [20.0]
    assert not discovery.loc[:, list(FEATURES)].isin([999999.0, 888888.0, 20.0]).any().any()


def test_duplicate_requested_or_source_keys_fail_closed(tmp_path):
    path = tmp_path / "duplicate_master.parquet"
    row = {"fsu": "1", "segno": "1", "sss": "1", "estno": "1", FEATURES[0]: 3.0, FEATURES[1]: 4.0}
    _write_table(path, [row, row])

    with pytest.raises(ValueError, match="requested composite keys contain duplicates"):
        _read(path, [("00001", "1", "01", "001"), ("00001", "1", "01", "001")])
    with pytest.raises(ValueError, match="duplicate requested composite key"):
        _read(path, [("00001", "1", "01", "001")])


def test_missing_requested_key_fails_closed(tmp_path):
    path = tmp_path / "missing_master_key.parquet"
    _write_table(path, [
        {"fsu": "1", "segno": "1", "sss": "1", "estno": "1", FEATURES[0]: 3.0, FEATURES[1]: 4.0},
    ])
    with pytest.raises(ValueError, match="missing 1 requested keys"):
        _read(path, [("00002", "1", "01", "001")])


def test_synthetic_split_assignments_select_only_requested_splits_in_source_order():
    assignments = pd.DataFrame({
        "fsu": ["2", "9", "1", "8"],
        "segno": ["1"] * 4,
        "sss": ["1"] * 4,
        "estno": ["2", "1", "1", "1"],
        "split_assignment": ["DISCOVERY", "HOLDOUT", "DISCOVERY", "VALIDATION"],
    })
    result = select_ordered_split_keys(
        assignments,
        key_columns=KEYS,
        assignment_column="split_assignment",
        assignments_by_partition={"DISCOVERY": "DISCOVERY", "VALIDATION": "VALIDATION"},
        key_widths=WIDTHS,
    )
    assert result["DISCOVERY"] == [
        ("00002", "1", "01", "002"),
        ("00001", "1", "01", "001"),
    ]
    assert result["VALIDATION"] == [("00008", "1", "01", "001")]
    assert not any(key[0] == "00009" for keys in result.values() for key in keys)


def test_duplicate_split_key_fails_closed():
    assignments = pd.DataFrame({
        "fsu": ["1", "00001"],
        "segno": ["1", "1"],
        "sss": ["1", "01"],
        "estno": ["1", "001"],
        "split_assignment": ["DISCOVERY", "DISCOVERY"],
    })
    with pytest.raises(ValueError, match="duplicate composite keys"):
        select_ordered_split_keys(
            assignments,
            key_columns=KEYS,
            assignment_column="split_assignment",
            assignments_by_partition={"DISCOVERY": "DISCOVERY"},
            key_widths=WIDTHS,
        )


def test_discovery_scaler_uses_only_synthetic_discovery_values():
    discovery = apply_transform(np.array([0.0, 10.0, 20.0]), "log1p")
    validation_sentinel = apply_transform(np.array([1_000_000.0]), "log1p")
    scaler = RobustScalerNumPy().fit(discovery)
    validation_scaled = scaler.transform(validation_sentinel)

    assert scaler.n_fit_ == 3
    assert scaler.center_ == pytest.approx(float(np.median(discovery)))
    assert validation_scaled[0] > 5.0


def test_transform_contract_preserves_signed_gva_and_rejects_invalid_log_input():
    values = apply_transform(np.array([-4.0, 0.0, 4.0]), "signed_log1p")
    assert values[0] == pytest.approx(-values[2])
    assert values[1] == 0.0
    with pytest.raises(ValueError, match="non-negative"):
        apply_transform(np.array([-1.0]), "log1p")
