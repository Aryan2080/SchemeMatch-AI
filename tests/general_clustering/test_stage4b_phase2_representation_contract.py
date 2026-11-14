"""Synthetic-only tests for the Stage 4B mixed representation contract."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from schememmatch.mixed_representation import (
    APPROVED_SCALER_DEFINITION,
    APPROVED_TRANSFORMS,
    CATEGORICAL_FEATURES,
    CATEGORICAL_INDICES,
    FEATURE_ORDER,
    NUMERICAL_FEATURES,
    SCALER_METADATA_ID,
    SCHEMA,
    SCHEMA_ID,
    TRANSFORMATION_METADATA_ID,
    RepresentationContractError,
    schema_definition,
    serialize_schema,
    validate_category_mapping,
    validate_categorical_indices,
    validate_key_alignment,
    validate_mixed_frame,
    validate_schema,
    validate_transformation_metadata,
)


def _synthetic_category_mapping() -> dict[str, list[str]]:
    """Fabricated test vocabularies; not project category mappings."""
    return {
        "ownership_form": ["FABRICATED_FORM_A", "FABRICATED_FORM_B"],
        "nic_section": ["FABRICATED_SECTION_A", "FABRICATED_SECTION_B"],
        "b2i227": ["1", "2"],
        "b2i222": ["1", "2"],
        "b2i223": ["1", "2"],
    }


def _synthetic_frame() -> pd.DataFrame:
    values: dict[str, object] = {
        feature: np.array([0.25, -1.5], dtype=np.float64)
        for feature in NUMERICAL_FEATURES
    }
    values.update({
        "ownership_form": np.array(["FABRICATED_FORM_A", "FABRICATED_FORM_B"], dtype=object),
        "nic_section": np.array(["FABRICATED_SECTION_A", "FABRICATED_SECTION_B"], dtype=object),
        "b2i227": np.array(["1", "2"], dtype=object),
        "b2i222": np.array(["2", "1"], dtype=object),
        "b2i223": np.array(["1", "2"], dtype=object),
    })
    return pd.DataFrame(values, columns=FEATURE_ORDER)


def _synthetic_transformation_metadata() -> dict[str, object]:
    return {
        "transformation_metadata_id": TRANSFORMATION_METADATA_ID,
        "scaler_metadata_id": SCALER_METADATA_ID,
        "numerical_features": list(NUMERICAL_FEATURES),
        "transforms": dict(APPROVED_TRANSFORMS),
        "scaler_definition": APPROVED_SCALER_DEFINITION,
        "gva_transform": "signed_log1p",
    }


def _synthetic_representation(row_count: int) -> pd.DataFrame:
    """A fabricated row-count stand-in; it contains no project features."""
    return pd.DataFrame({"synthetic_payload": [f"ROW_{i}" for i in range(row_count)]})


def test_correct_schema_and_synthetic_frame_are_accepted():
    validate_schema(SCHEMA)
    validate_mixed_frame(_synthetic_frame(), _synthetic_category_mapping())
    assert SCHEMA_ID == "stage4b_core6_mixed_schema_v1"
    assert list(FEATURE_ORDER[:6]) == list(NUMERICAL_FEATURES)
    assert list(FEATURE_ORDER[6:]) == list(CATEGORICAL_FEATURES)


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("schema_version", True),
        ("schema_version", False),
        ("schema_version", 1.0),
        ("schema_id", 1),
        ("schema_id", True),
        ("categorical_indices", [6.0, 7, 8, 9, 10]),
        ("categorical_indices", [True, 7, 8, 9, 10]),
    ],
)
def test_schema_rejects_incorrect_scalar_types(field: str, bad_value: object):
    schema = schema_definition()
    schema[field] = bad_value
    with pytest.raises(RepresentationContractError, match=f"schema.{field}"):
        validate_schema(schema)


def test_schema_rejects_non_string_field_names():
    schema = schema_definition()
    schema[1] = "unexpected"  # type: ignore[index]
    with pytest.raises(RepresentationContractError, match="field names must be strings"):
        validate_schema(schema)


def test_incorrect_feature_order_is_rejected():
    frame = _synthetic_frame()[list(reversed(FEATURE_ORDER))]
    with pytest.raises(RepresentationContractError, match="frame.columns"):
        validate_mixed_frame(frame, _synthetic_category_mapping())


def test_missing_feature_is_rejected():
    frame = _synthetic_frame().drop(columns=[NUMERICAL_FEATURES[0]])
    with pytest.raises(RepresentationContractError, match="frame.columns"):
        validate_mixed_frame(frame, _synthetic_category_mapping())


def test_additional_feature_is_rejected():
    frame = _synthetic_frame()
    frame["unexpected_feature"] = np.array([1.0, 2.0], dtype=np.float64)
    with pytest.raises(RepresentationContractError, match="frame.columns"):
        validate_mixed_frame(frame, _synthetic_category_mapping())


def test_empty_mixed_frame_is_rejected():
    frame = _synthetic_frame().iloc[0:0].copy()
    with pytest.raises(RepresentationContractError, match="at least one row is required"):
        validate_mixed_frame(frame, _synthetic_category_mapping())


def test_incorrect_categorical_indices_are_rejected():
    with pytest.raises(RepresentationContractError, match=r"\[6, 7, 8, 9, 10\]"):
        validate_categorical_indices([5, 6, 7, 8, 9])
    with pytest.raises(RepresentationContractError, match="categorical_indices"):
        validate_mixed_frame(
            _synthetic_frame(), _synthetic_category_mapping(), categorical_indices=[6, 7, 8, 9]
        )
    assert list(CATEGORICAL_INDICES) == [6, 7, 8, 9, 10]


@pytest.mark.parametrize("bad_value", [np.nan, np.inf, -np.inf])
def test_nonfinite_numeric_values_are_rejected(bad_value: float):
    frame = _synthetic_frame()
    frame.loc[0, NUMERICAL_FEATURES[0]] = bad_value
    with pytest.raises(RepresentationContractError, match=NUMERICAL_FEATURES[0]):
        validate_mixed_frame(frame, _synthetic_category_mapping())


@pytest.mark.parametrize("bad_value", [None, pd.NA, np.nan])
def test_missing_categorical_values_are_rejected(bad_value: object):
    frame = _synthetic_frame()
    frame["ownership_form"] = frame["ownership_form"].astype(object)
    frame.at[0, "ownership_form"] = bad_value
    with pytest.raises(RepresentationContractError, match=r"ownership_form\[row=0\]"):
        validate_mixed_frame(frame, _synthetic_category_mapping())


@pytest.mark.parametrize("bad_value", ["", "   "])
def test_empty_categorical_values_are_rejected(bad_value: str):
    frame = _synthetic_frame()
    frame.at[0, "ownership_form"] = bad_value
    with pytest.raises(RepresentationContractError, match="must not be empty"):
        validate_mixed_frame(frame, _synthetic_category_mapping())


def test_numeric_looking_category_codes_remain_nominal_strings():
    frame = _synthetic_frame()
    validate_mixed_frame(frame, _synthetic_category_mapping())
    assert isinstance(frame.at[0, "b2i227"], str)
    assert frame.at[0, "b2i227"] == "1"
    assert SCHEMA["expected_dtypes"]["b2i227"] == "string_values"


def test_unknown_validation_category_is_rejected():
    frame = _synthetic_frame()
    frame.at[1, "nic_section"] = "UNLISTED_FABRICATED_CATEGORY"
    with pytest.raises(RepresentationContractError, match="unknown category"):
        validate_mixed_frame(frame, _synthetic_category_mapping())


def test_category_mapping_rejects_duplicate_levels():
    mapping = _synthetic_category_mapping()
    mapping["ownership_form"] = ["FABRICATED_FORM_A", "FABRICATED_FORM_A"]
    with pytest.raises(RepresentationContractError, match="duplicate categories"):
        validate_category_mapping(mapping)


def test_category_mapping_rejects_non_mapping_input():
    with pytest.raises(RepresentationContractError, match="expected a feature-to-category mapping"):
        validate_category_mapping([("ownership_form", ["FABRICATED_FORM_A"])])  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_key", [1, None, ("ownership_form",)])
def test_category_mapping_rejects_non_string_feature_keys(bad_key: object):
    mapping = _synthetic_category_mapping()
    del mapping["ownership_form"]
    mapping[bad_key] = ["FABRICATED_FORM_A"]  # type: ignore[index]
    with pytest.raises(RepresentationContractError, match="feature names must be strings"):
        validate_category_mapping(mapping)


def test_category_mapping_rejects_missing_feature_key():
    mapping = _synthetic_category_mapping()
    del mapping["ownership_form"]
    with pytest.raises(RepresentationContractError, match="missing feature mappings"):
        validate_category_mapping(mapping)


def test_category_mapping_rejects_additional_feature_key():
    mapping = _synthetic_category_mapping()
    mapping["unexpected_feature"] = ["FABRICATED"]
    with pytest.raises(RepresentationContractError, match="unexpected feature mappings"):
        validate_category_mapping(mapping)


@pytest.mark.parametrize("bad_vocabulary", ["not-a-list", 7, None, {"x": "y"}])
def test_category_mapping_rejects_malformed_vocabulary_structure(bad_vocabulary: object):
    mapping = _synthetic_category_mapping()
    mapping["b2i222"] = bad_vocabulary  # type: ignore[assignment]
    with pytest.raises(RepresentationContractError, match="expected an ordered sequence"):
        validate_category_mapping(mapping)


@pytest.mark.parametrize("invalid_level", [None, 1])
def test_category_mapping_rejects_missing_or_numeric_levels(invalid_level: object):
    mapping = _synthetic_category_mapping()
    mapping["b2i222"] = ["1", invalid_level]  # type: ignore[list-item]
    with pytest.raises(RepresentationContractError, match="non-empty strings"):
        validate_category_mapping(mapping)


def test_duplicate_synthetic_keys_are_rejected():
    keys = ["SYN-A|01", "SYN-A|01"]
    with pytest.raises(RepresentationContractError, match="duplicate keys"):
        validate_key_alignment(keys, keys, _synthetic_representation(2))


def test_duplicate_expected_keys_are_rejected_independently():
    expected_keys = ["A001", "A002", "A002"]
    representation_keys = ["A001", "A002", "A003"]
    with pytest.raises(RepresentationContractError, match=r"expected_keys: duplicate keys"):
        validate_key_alignment(
            expected_keys, representation_keys, _synthetic_representation(3)
        )


def test_duplicate_representation_keys_are_rejected_independently():
    expected_keys = ["A001", "A002", "A003"]
    representation_keys = ["A001", "A002", "A002"]
    with pytest.raises(RepresentationContractError, match=r"representation_keys: duplicate keys"):
        validate_key_alignment(
            expected_keys, representation_keys, _synthetic_representation(3)
        )


def test_missing_synthetic_key_value_is_rejected():
    keys = ["SYN-A|01", None]
    with pytest.raises(RepresentationContractError, match="key must be a string"):
        validate_key_alignment(keys, keys, _synthetic_representation(2))


def test_missing_synthetic_keys_are_reported():
    expected = ["SYN-A|01", "SYN-B|02"]
    actual = ["SYN-A|01"]
    with pytest.raises(RepresentationContractError, match=r"missing keys: 1; additional keys: 0"):
        validate_key_alignment(expected, actual, _synthetic_representation(1))


def test_additional_synthetic_keys_are_reported():
    expected = ["SYN-A|01"]
    actual = ["SYN-A|01", "SYN-C|03"]
    with pytest.raises(RepresentationContractError, match=r"missing keys: 0; additional keys: 1"):
        validate_key_alignment(expected, actual, _synthetic_representation(2))


def test_synthetic_key_sidecar_row_count_must_match_representation():
    keys = ["SYN-A|01", "SYN-B|02"]
    with pytest.raises(RepresentationContractError, match="sidecar row count"):
        validate_key_alignment(keys, keys, _synthetic_representation(1))


def test_synthetic_key_order_is_preserved_by_default():
    expected = ["SYN-A|01", "SYN-B|02"]
    with pytest.raises(RepresentationContractError, match="row order differs"):
        validate_key_alignment(expected, list(reversed(expected)), _synthetic_representation(2))
    validate_key_alignment(
        expected, list(reversed(expected)), _synthetic_representation(2), require_same_order=False
    )


@pytest.mark.parametrize(
    "bad_key", [True, False, 1, 1.5, None, np.nan, "", "   "]
)
def test_expected_keys_must_be_non_empty_strings(bad_key: object):
    with pytest.raises(RepresentationContractError, match=r"expected_keys\[1\]"):
        validate_key_alignment(
            ["SYN-A|01", bad_key],
            ["SYN-A|01", "SYN-B|02"],
            _synthetic_representation(2),
        )


@pytest.mark.parametrize(
    "bad_key", [True, False, 1, 1.5, None, np.nan, "", "   "]
)
def test_representation_keys_must_be_non_empty_strings(bad_key: object):
    with pytest.raises(RepresentationContractError, match=r"representation_keys\[1\]"):
        validate_key_alignment(
            ["SYN-A|01", "SYN-B|02"],
            ["SYN-A|01", bad_key],
            _synthetic_representation(2),
        )


def test_valid_exact_string_composite_keys_are_accepted():
    keys = ["SYN-FSU-001|SYN-SEG-02|SYN-SSS-03|SYN-EST-004"]
    validate_key_alignment(keys, list(keys), _synthetic_representation(1))


@pytest.mark.parametrize("bad_flag", [0, 1, None, "True", "False"])
def test_require_same_order_rejects_non_boolean_values(bad_flag: object):
    with pytest.raises(RepresentationContractError, match="require_same_order.*Boolean"):
        validate_key_alignment(
            ["SYN-A|01"], ["SYN-A|01"], _synthetic_representation(1),
            require_same_order=bad_flag,  # type: ignore[arg-type]
        )


def test_require_same_order_accepts_true_and_false():
    keys = ["SYN-A|01", "SYN-B|02"]
    validate_key_alignment(keys, list(keys), _synthetic_representation(2), require_same_order=True)
    validate_key_alignment(
        keys, list(reversed(keys)), _synthetic_representation(2), require_same_order=False
    )


def test_incorrect_transformation_metadata_is_rejected():
    metadata = _synthetic_transformation_metadata()
    metadata["transformation_metadata_id"] = "unapproved-version"
    with pytest.raises(RepresentationContractError, match="transformation_metadata_id"):
        validate_transformation_metadata(metadata)


def test_incorrect_signed_log_gva_metadata_is_rejected():
    metadata = _synthetic_transformation_metadata()
    metadata["gva_transform"] = "log1p"
    with pytest.raises(RepresentationContractError, match="signed_log1p"):
        validate_transformation_metadata(metadata)


def test_incorrect_numerical_feature_order_is_rejected():
    metadata = _synthetic_transformation_metadata()
    metadata["numerical_features"] = list(reversed(NUMERICAL_FEATURES))
    with pytest.raises(RepresentationContractError, match="numerical_features"):
        validate_transformation_metadata(metadata)


def test_valid_synthetic_transformation_metadata_is_accepted():
    validate_transformation_metadata(_synthetic_transformation_metadata())


def test_schema_serialization_is_deterministic_and_contains_no_data_values():
    first = serialize_schema(schema_definition())
    second = serialize_schema(schema_definition())
    assert first == second
    decoded = json.loads(first)
    assert decoded["schema_id"] == SCHEMA_ID
    assert decoded["feature_order"] == list(FEATURE_ORDER)
    assert "FABRICATED_FORM_A" not in first
    assert "SYN-A" not in first
