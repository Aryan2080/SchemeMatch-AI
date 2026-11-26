"""Synthetic-only regression tests for strict numeric-token validation."""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.io_utils import (  # noqa: E402
    NumericTokenValidationError,
    iter_csv_chunks,
    strict_numeric_series,
)


def test_valid_integer_decimal_and_exponent_tokens_keep_numeric_values():
    source = pd.Series(["12", "2.75", "1e2"], name="b5c4")
    actual = strict_numeric_series(source, field_name="b5c4")
    assert actual.tolist() == [12, 2.75, 100.0]


def test_legitimate_blank_and_missing_values_remain_missing():
    source = pd.Series(["", None, np.nan, "0"], dtype=object, name="b4c3")
    actual = strict_numeric_series(source, field_name="b4c3")
    assert actual.iloc[:3].isna().all()
    assert actual.iloc[3] == 0


@pytest.mark.parametrize("token", ["abc", "1,2", "not reported"])
def test_malformed_nonempty_token_fails_with_field_and_count(token):
    with pytest.raises(NumericTokenValidationError) as caught:
        strict_numeric_series(pd.Series(["2", token]), field_name="b5c4")
    assert caught.value.field_name == "b5c4"
    assert caught.value.invalid_count == 1
    assert caught.value.non_finite_count == 0
    assert "b5c4" in str(caught.value)
    assert "1 malformed nonempty token" in str(caught.value)


def test_whitespace_only_token_is_not_treated_as_blank_missing():
    with pytest.raises(NumericTokenValidationError) as caught:
        strict_numeric_series(pd.Series(["   "]), field_name="b8c9")
    assert caught.value.invalid_count == 1


@pytest.mark.parametrize("token", ["NaN", "Infinity", "-inf", np.inf, -np.inf])
def test_nonfinite_or_nonempty_nan_spelling_fails_closed(token):
    with pytest.raises(NumericTokenValidationError) as caught:
        strict_numeric_series(pd.Series([token], dtype=object), field_name="b7pt1b7pt2c3")
    assert caught.value.field_name == "b7pt1b7pt2c3"
    assert caught.value.invalid_count + caught.value.non_finite_count == 1


def test_boolean_is_not_accepted_as_numeric_measurement():
    with pytest.raises(NumericTokenValidationError) as caught:
        strict_numeric_series(pd.Series([True, False]), field_name="b8c9")
    assert caught.value.invalid_count == 2


def test_malformed_component_prevents_partial_sum():
    source = pd.Series(["10", "bad", "5"], name="b5c4")
    with pytest.raises(NumericTokenValidationError, match="b5c4"):
        parsed = strict_numeric_series(source, field_name="b5c4")
        # This mirrors the downstream component sum: strict parsing must fail
        # before a valid subset can be summed into a plausible partial total.
        parsed.sum(min_count=1)


def test_entirely_missing_component_group_remains_missing():
    source = pd.Series(["", None], name="b5c4", dtype=object)
    parsed = strict_numeric_series(source, field_name="b5c4")
    grouped = pd.DataFrame({"key": ["A", "A"], "value": parsed}).groupby("key")["value"].sum(min_count=1)
    assert pd.isna(grouped.loc["A"])


def test_valid_component_sum_is_unchanged():
    source = pd.Series(["10", "2.5", ""], name="b5c4", dtype=object)
    parsed = strict_numeric_series(source, field_name="b5c4")
    actual = pd.DataFrame({"key": ["A", "A", "A"], "value": parsed}).groupby("key")["value"].sum(min_count=1)
    assert actual.loc["A"] == 12.5


def test_strict_csv_ingestion_preserves_nonempty_na_like_text(tmp_path):
    source_path = tmp_path / "synthetic_numeric.csv"
    source_path.write_text(
        "key,amount\na,1\nb,NA\nc,\n", encoding="utf-8"
    )
    frame = pd.concat(
        list(iter_csv_chunks(source_path, chunksize=2, preserve_nonempty_tokens=True)),
        ignore_index=True,
    )
    assert pd.isna(frame.loc[2, "amount"])
    with pytest.raises(NumericTokenValidationError) as caught:
        strict_numeric_series(frame["amount"], field_name="amount")
    assert caught.value.invalid_count == 1


def test_column_specific_token_preservation_keeps_other_na_behavior(tmp_path):
    source_path = tmp_path / "synthetic_l2.csv"
    source_path.write_text("b2i215,note\nNA,NA\n,\n", encoding="utf-8")
    frame = pd.concat(
        list(iter_csv_chunks(
            source_path,
            preserve_nonempty_token_columns=("b2i215",),
        )),
        ignore_index=True,
    )
    assert frame.loc[0, "b2i215"] == "NA"
    assert pd.isna(frame.loc[0, "note"])
    with pytest.raises(NumericTokenValidationError) as caught:
        strict_numeric_series(frame["b2i215"], field_name="b2i215")
    assert caught.value.invalid_count == 1


def test_item_code_tokens_are_strictly_validated_too():
    with pytest.raises(NumericTokenValidationError) as caught:
        strict_numeric_series(pd.Series(["1019", "x"]), field_name="b10c2")
    assert caught.value.field_name == "b10c2"
    assert caught.value.invalid_count == 1
