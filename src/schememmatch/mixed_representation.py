"""P2-REP schema and validation contracts for mixed CORE6 representations.

This module is deliberately code-only: it validates caller-supplied frames,
category maps, row keys, and transformation metadata. It does not load project
data, read manifests, construct matrices, encode categories, or fit estimators.
"""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd


SCHEMA_ID = "stage4b_core6_mixed_schema_v1"
SCHEMA_VERSION = 1
TRANSFORMATION_METADATA_ID = (
    "reports/general_clustering/stage1b_matrix_preparation_v1.md#CORE_6"
)
SCALER_METADATA_ID = (
    "reports/general_clustering/stage1b_scaler_parameters.csv#CORE_6"
)
CATEGORICAL_MAPPING_METADATA_ID = (
    "reports/general_clustering/stage4b_phase1/"
    "stage4b_categorical_feature_manifest_v1.csv"
)

NUMERICAL_FEATURES: tuple[str, ...] = (
    "receipts_component_sum_rs__scaled",
    "employment_total_headcount__scaled",
    "tenure_under_current_owner_at_location__scaled",
    "opex_total_rs__scaled",
    "gross_value_added_market_rs__scaled",
    "fixed_assets_owned_market_value_rs__scaled",
)
CATEGORICAL_FEATURES: tuple[str, ...] = (
    "ownership_form",
    "nic_section",
    "b2i227",
    "b2i222",
    "b2i223",
)
FEATURE_ORDER: tuple[str, ...] = NUMERICAL_FEATURES + CATEGORICAL_FEATURES
CATEGORICAL_INDICES: tuple[int, ...] = (6, 7, 8, 9, 10)
NUMERICAL_DTYPES: dict[str, str] = {name: "float64" for name in NUMERICAL_FEATURES}
CATEGORICAL_DTYPE = "string_values"

APPROVED_TRANSFORMS: dict[str, str] = {
    "receipts_component_sum_rs__scaled": "log1p",
    "employment_total_headcount__scaled": "log1p",
    "tenure_under_current_owner_at_location__scaled": "sqrt_nonneg",
    "opex_total_rs__scaled": "log1p",
    "gross_value_added_market_rs__scaled": "signed_log1p",
    "fixed_assets_owned_market_value_rs__scaled": "log1p",
}
APPROVED_SCALER_DEFINITION = (
    "RobustScaler median/IQR; fit on CORE6 Discovery only; frozen for Validation"
)

EXCLUDED_FEATURES: tuple[str, ...] = (
    "b2i209",
    "b2i210",
    "sensitive/contextual attributes",
    "composite identifiers",
    "administrative codes",
    "mlt",
)


class RepresentationContractError(ValueError):
    """Raised when a value violates the P2-REP representation contract."""


def schema_definition() -> dict[str, Any]:
    """Return a fresh JSON-serializable schema definition."""
    return {
        "schema_id": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "numerical_features": list(NUMERICAL_FEATURES),
        "categorical_features": list(CATEGORICAL_FEATURES),
        "feature_order": list(FEATURE_ORDER),
        "categorical_indices": list(CATEGORICAL_INDICES),
        "expected_dtypes": {
            **NUMERICAL_DTYPES,
            **{name: CATEGORICAL_DTYPE for name in CATEGORICAL_FEATURES},
        },
        "transformation_metadata_id": TRANSFORMATION_METADATA_ID,
        "scaler_metadata_id": SCALER_METADATA_ID,
        "categorical_mapping_metadata_id": CATEGORICAL_MAPPING_METADATA_ID,
        "validation_constraints": {
            "numeric_dtype": "float64",
            "numeric_values": "finite; no coercion or imputation",
            "categorical_values": "non-empty strings; exact membership in supplied mapping",
            "categorical_codes": "nominal strings; no ordinal interpretation or pooling",
            "columns": "exact names and order; no extra model features",
            "categorical_indices": [6, 7, 8, 9, 10],
            "keys": "separate sidecar; exact order alignment required by default",
        },
        "exclusions": list(EXCLUDED_FEATURES),
    }


SCHEMA: dict[str, Any] = schema_definition()


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise RepresentationContractError(message)


def _matches_exact_typed_value(value: Any, expected: Any) -> bool:
    """Compare JSON-shaped values while requiring exact Python scalar types."""
    if isinstance(expected, dict):
        if not isinstance(value, Mapping) or len(value) != len(expected):
            return False
        if any(type(key) is not str for key in value):
            return False
        return all(
            key in value and _matches_exact_typed_value(value[key], expected_value)
            for key, expected_value in expected.items()
        )
    if isinstance(expected, list):
        return (
            type(value) is list
            and len(value) == len(expected)
            and all(_matches_exact_typed_value(item, expected_item)
                    for item, expected_item in zip(value, expected))
        )
    return type(value) is type(expected) and value == expected


def validate_schema(schema: Mapping[str, Any] | None = None) -> None:
    """Assert exact schema structure, values, and JSON scalar/container types."""
    candidate = SCHEMA if schema is None else schema
    _require(isinstance(candidate, Mapping), "schema: expected a mapping")
    expected = schema_definition()
    for field in (
        "schema_id", "schema_version", "numerical_features",
        "categorical_features", "feature_order", "categorical_indices",
        "expected_dtypes", "transformation_metadata_id", "scaler_metadata_id",
        "categorical_mapping_metadata_id", "validation_constraints", "exclusions",
    ):
        _require(field in candidate, f"schema.{field}: required field is missing")
        _require(_matches_exact_typed_value(candidate[field], expected[field]),
                 f"schema.{field}: does not match the approved contract")
    _require(all(type(key) is str for key in candidate),
             "schema: field names must be strings")
    _require(set(candidate) == set(expected), "schema: unexpected or missing fields")


def validate_categorical_indices(indices: Sequence[int]) -> None:
    """Require the exact categorical positions for the fixed eleven-column schema."""
    _require(not isinstance(indices, (str, bytes)),
             "categorical_indices: expected a sequence of integer positions")
    try:
        values = list(indices)
    except TypeError as exc:
        raise RepresentationContractError(
            "categorical_indices: expected a sequence of integer positions"
        ) from exc
    _require(all(type(value) is int for value in values),
             "categorical_indices: positions must be integers")
    _require(values == list(CATEGORICAL_INDICES),
             "categorical_indices: expected exactly [6, 7, 8, 9, 10]")


def validate_category_mapping(
    category_mapping: Mapping[str, Sequence[str]],
) -> None:
    """Validate an explicit, caller-supplied nominal vocabulary.

    This checks mapping shape and value types only. The caller must source the
    vocabulary from the approved versioned Phase 1 mapping; this function does
    not invent or load project category meanings.
    """
    _require(isinstance(category_mapping, Mapping),
             "category_mapping: expected a feature-to-category mapping")
    try:
        supplied_keys = list(category_mapping.keys())
    except Exception as exc:
        raise RepresentationContractError(
            "category_mapping: could not read mapping feature keys"
        ) from exc
    _require(all(type(key) is str for key in supplied_keys),
             "category_mapping: feature names must be strings")
    expected_features = set(CATEGORICAL_FEATURES)
    actual_features = set(supplied_keys)
    missing = sorted(expected_features - actual_features)
    extra = sorted(actual_features - expected_features)
    _require(not missing, f"category_mapping: missing feature mappings {missing}")
    _require(not extra, f"category_mapping: unexpected feature mappings {extra}")
    for feature in CATEGORICAL_FEATURES:
        try:
            categories = category_mapping[feature]
        except Exception as exc:
            raise RepresentationContractError(
                f"category_mapping.{feature}: could not read category vocabulary"
            ) from exc
        _require(isinstance(categories, Sequence) and
                 not isinstance(categories, (str, bytes)),
                 f"category_mapping.{feature}: expected an ordered sequence of strings")
        try:
            values = list(categories)
        except Exception as exc:
            raise RepresentationContractError(
                f"category_mapping.{feature}: could not read category vocabulary"
            ) from exc
        _require(len(values) > 0,
                 f"category_mapping.{feature}: category list must not be empty")
        for category in values:
            _require(isinstance(category, str) and bool(category.strip()),
                     f"category_mapping.{feature}: categories must be non-empty strings")
        _require(len(set(values)) == len(values),
                 f"category_mapping.{feature}: duplicate categories are not allowed")


def validate_mixed_frame(
    frame: pd.DataFrame,
    category_mapping: Mapping[str, Sequence[str]],
    *,
    categorical_indices: Sequence[int] = CATEGORICAL_INDICES,
) -> None:
    """Validate a mixed model frame without coercing, encoding, or modifying it."""
    _require(isinstance(frame, pd.DataFrame), "frame: expected a pandas DataFrame")
    _require(len(frame) > 0,
             "frame: an empty mixed representation is invalid; at least one row is required")
    validate_categorical_indices(categorical_indices)
    validate_category_mapping(category_mapping)

    columns = list(frame.columns)
    if columns != list(FEATURE_ORDER):
        expected = list(FEATURE_ORDER)
        for position in range(max(len(columns), len(expected))):
            actual = columns[position] if position < len(columns) else "<missing>"
            wanted = expected[position] if position < len(expected) else "<no extra column>"
            if actual != wanted:
                raise RepresentationContractError(
                    f"frame.columns[{position}]: expected {wanted!r}, got {actual!r}"
                )

    for feature in NUMERICAL_FEATURES:
        dtype = frame[feature].dtype
        _require(dtype == np.dtype("float64"),
                 f"{feature}: expected float64 dtype, got {dtype}")
        values = frame[feature].to_numpy(copy=False)
        _require(bool(np.isfinite(values).all()),
                 f"{feature}: numeric values must all be finite")

    for feature in CATEGORICAL_FEATURES:
        series = frame[feature]
        _require(pd.api.types.is_object_dtype(series.dtype) or
                 isinstance(series.dtype, pd.StringDtype),
                 f"{feature}: expected string-valued object or pandas string dtype, got {series.dtype}")
        allowed = set(category_mapping[feature])
        for row_index, value in enumerate(series.array):
            _require(isinstance(value, str),
                     f"{feature}[row={row_index}]: category must be a string, got {value!r}")
            _require(bool(value.strip()),
                     f"{feature}[row={row_index}]: category must not be empty")
            _require(value in allowed,
                     f"{feature}[row={row_index}]: unknown category {value!r}")


def validate_transformation_metadata(metadata: Mapping[str, Any]) -> None:
    """Check supplied provenance declarations; never load or fit a scaler."""
    _require(isinstance(metadata, Mapping),
             "transformation_metadata: expected a mapping")
    _require(metadata.get("transformation_metadata_id") == TRANSFORMATION_METADATA_ID,
             "transformation_metadata.transformation_metadata_id: expected approved Stage 1B CORE6 reference")
    _require(metadata.get("scaler_metadata_id") == SCALER_METADATA_ID,
             "transformation_metadata.scaler_metadata_id: expected approved CORE6 Discovery scaler reference")
    _require(metadata.get("numerical_features") == list(NUMERICAL_FEATURES),
             "transformation_metadata.numerical_features: order must match the six CORE6 features")
    _require(metadata.get("transforms") == APPROVED_TRANSFORMS,
             "transformation_metadata.transforms: must match the approved CORE6 transforms")
    _require(metadata.get("scaler_definition") == APPROVED_SCALER_DEFINITION,
             "transformation_metadata.scaler_definition: must identify frozen Discovery median/IQR scaling")
    _require(metadata.get("gva_transform") == "signed_log1p",
             "transformation_metadata.gva_transform: market GVA must use signed_log1p")


def validate_key_alignment(
    expected_keys: Sequence[Any],
    representation_keys: Sequence[Any],
    representation: pd.DataFrame,
    *,
    require_same_order: bool = True,
) -> None:
    """Validate a key allowlist against the mixed frame and its separate sidecar."""
    _require(type(require_same_order) is bool,
             "require_same_order: expected a Boolean value")
    _require(isinstance(representation, pd.DataFrame),
             "representation: expected a pandas DataFrame")
    _require(not isinstance(expected_keys, (str, bytes)) and
             not isinstance(representation_keys, (str, bytes)),
             "keys: expected sequences of non-empty strings, not a string scalar")
    try:
        left, right = list(expected_keys), list(representation_keys)
    except Exception as exc:
        raise RepresentationContractError(
            "keys: expected iterable sequences of non-empty strings"
        ) from exc
    for name, keys in (("expected_keys", left), ("representation_keys", right)):
        for position, key in enumerate(keys):
            _require(type(key) is str,
                     f"{name}[{position}]: key must be a string")
            _require(bool(key.strip()),
                     f"{name}[{position}]: key must not be empty or whitespace-only")
        unique_count = len(set(keys))
        _require(unique_count == len(keys), f"{name}: duplicate keys detected")

    left_set, right_set = set(left), set(right)
    missing = left_set - right_set
    additional = right_set - left_set
    _require(len(right) == len(representation),
             "key alignment: representation sidecar row count does not match "
             f"mixed representation ({len(right)} != {len(representation)})")
    _require(len(left) == len(right),
             "key alignment: row counts differ "
             f"({len(left)} != {len(right)}); missing keys: {len(missing)}; "
             f"additional keys: {len(additional)}")
    _require(not missing, f"key alignment: representation is missing {len(missing)} key(s)")
    _require(not additional,
             f"key alignment: representation has {len(additional)} additional key(s)")
    if require_same_order:
        _require(left == right,
                 "key alignment: row order differs while order preservation is required")


def serialize_schema(schema: Mapping[str, Any] | None = None) -> str:
    """Return deterministic UTF-8-compatible JSON text for the contract."""
    candidate = schema_definition() if schema is None else schema
    validate_schema(candidate)
    return json.dumps(candidate, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")) + "\n"
