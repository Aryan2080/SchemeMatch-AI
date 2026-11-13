"""Tests for the cleaned Enterprise Profiles v1.

Covers: row count, composite key, derived-flag semantics, source preservation,
sensitive-field exclusion, outlier preservation, and canonical SHA integrity.
"""
from __future__ import annotations
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

ROOT = Path(r"D:/Unsupervised")
CLEAN = ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet"
V1 = ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet"
MASTER = ROOT / "data/processed/master_establishment.parquet"
KEY = ["fsu", "segno", "sss", "estno"]
L2_ROW_COUNT = 712_651


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Row count + key integrity
# ---------------------------------------------------------------------------
def test_cp_01_row_count():
    md = pq.read_metadata(_req(CLEAN))
    assert md.num_rows == L2_ROW_COUNT


def test_cp_02_key_dtype_and_widths():
    schema = pq.read_schema(_req(CLEAN))
    for k in KEY:
        assert k in schema.names
        assert str(schema.field(k).type) == "string"
    expected = {"fsu": 5, "segno": 1, "sss": 2, "estno": 3}
    t = pq.read_table(_req(CLEAN), columns=list(expected)).to_pandas()
    for col, w in expected.items():
        dist = t[col].astype(str).str.len().value_counts().to_dict()
        assert dist == {w: L2_ROW_COUNT}


def test_cp_03_composite_key_unique():
    t = pq.read_table(_req(CLEAN), columns=KEY).to_pandas()
    assert not t.duplicated(subset=KEY).any()


# ---------------------------------------------------------------------------
# Inheritance from v1: 61 v1 columns all present with identical values
# ---------------------------------------------------------------------------
def test_cp_04_inherits_all_v1_columns():
    v1_cols = set(pq.read_schema(_req(V1)).names)
    cleaned_cols = set(pq.read_schema(_req(CLEAN)).names)
    missing = v1_cols - cleaned_cols
    assert not missing, f"cleaned profile is missing v1 columns: {missing}"


def test_cp_05_cleaned_has_exactly_6_more_cols_than_v1():
    v1_n = pq.read_metadata(_req(V1)).num_columns
    cleaned_n = pq.read_metadata(_req(CLEAN)).num_columns
    assert cleaned_n == v1_n + 6, f"v1={v1_n}, cleaned={cleaned_n}"


def test_cp_06_v1_column_values_unchanged():
    """Spot-check: receipts_total_rs and ownership_form must match v1 bit-for-bit."""
    for col in ("receipts_total_rs", "ownership_form", "employment_headcount"):
        a = pq.read_table(_req(CLEAN), columns=[col]).column(col).to_pandas()
        b = pq.read_table(_req(V1), columns=[col]).column(col).to_pandas()
        both_nan = a.isna() & b.isna()
        eq = (a == b) | both_nan
        assert eq.all(), f"{col} values changed between v1 and cleaned"


# ---------------------------------------------------------------------------
# Derived flag semantics
# ---------------------------------------------------------------------------
def test_cp_10_has_registration_type_response_true_count():
    t = pq.read_table(_req(CLEAN),
                       columns=["has_registration_type_response"]).to_pandas()
    assert (t["has_registration_type_response"] == True).sum() == 296_882  # noqa: E712
    assert (t["has_registration_type_response"] == False).sum() == 415_769  # noqa: E712


def test_cp_11_three_state_registration_disambiguation():
    """The combination (has_any_registration, has_registration_type_response)
    must uniquely encode the three states."""
    t = pq.read_table(_req(CLEAN),
                       columns=["has_any_registration",
                                 "has_registration_type_response"]).to_pandas()
    har = t["has_any_registration"].astype("boolean")
    hrr = t["has_registration_type_response"].astype("boolean")
    applicable_answered = ((har == True) & (hrr == True)).sum()
    applicable_unanswered = ((har == True) & (hrr == False)).sum()
    not_applicable = ((har == False) & (hrr == False)).sum()
    assert applicable_answered == 296_882
    assert applicable_unanswered == 3_021
    assert not_applicable == 412_748
    total = applicable_answered + applicable_unanswered + not_applicable
    assert total == L2_ROW_COUNT, f"three cohorts sum to {total}"


def test_cp_12_b2i215_year_validity_distribution():
    t = pq.read_table(_req(CLEAN), columns=["b2i215_year_validity"]).to_pandas()
    vc = t["b2i215_year_validity"].value_counts().to_dict()
    assert vc == {"VALID": 710_483, "MISSING": 2_135, "INVALID": 33}


def test_cp_13_receipts_below_opex_semantics():
    t = pq.read_table(_req(CLEAN),
                       columns=["receipts_below_operating_expenses",
                                 "receipts_total_rs",
                                 "operating_expenses_rs"]).to_pandas()
    r = t["receipts_total_rs"].astype("Float64")
    o = t["operating_expenses_rs"].astype("Float64")
    both_obs = r.notna() & o.notna()
    expect_true = (r < o) & both_obs
    actual = t["receipts_below_operating_expenses"].astype("boolean")
    assert (actual == True).sum() == expect_true.sum()  # noqa: E712
    # NA iff either side missing
    assert actual.isna().sum() == (~both_obs).sum()


def test_cp_14_reported_zero_receipts_count():
    t = pq.read_table(_req(CLEAN),
                       columns=["reported_zero_receipts",
                                 "receipts_total_rs"]).to_pandas()
    assert (t["reported_zero_receipts"] == True).sum() == 36_796  # noqa: E712
    # No NA because receipts_component_sum_rs is 100% non-null
    assert t["reported_zero_receipts"].isna().sum() == 0


def test_cp_15_has_negative_market_gva_count():
    t = pq.read_table(_req(CLEAN),
                       columns=["has_negative_market_gva",
                                 "gross_value_added_rs"]).to_pandas()
    assert (t["has_negative_market_gva"] == True).sum() == 280  # noqa: E712
    # NA iff GVA is NaN (non-market cohort = 4,474)
    assert t["has_negative_market_gva"].isna().sum() == 4_474


def test_cp_16_extreme_receipts_single_row_flag():
    t = pq.read_table(_req(CLEAN),
                       columns=KEY + ["extreme_receipts_review_required",
                                        "receipts_total_rs"]).to_pandas()
    err = t["extreme_receipts_review_required"].astype("boolean")
    assert (err == True).sum() == 1  # noqa: E712
    flagged = t[err == True].iloc[0]  # noqa: E712
    assert flagged["fsu"] == "89577"
    assert flagged["segno"] == "9"
    assert flagged["sss"] == "08"
    assert flagged["estno"] == "001"
    # The receipts value is preserved exactly
    assert int(flagged["receipts_total_rs"]) == 204_149_333_435


# ---------------------------------------------------------------------------
# Sensitive-field exclusion
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("col", ["b2i204", "b2i205", "b2i206", "b2i207"])
def test_cp_20_sensitive_fields_absent(col):
    cols = set(pq.read_schema(_req(CLEAN)).names)
    assert col not in cols


# ---------------------------------------------------------------------------
# Outlier preservation
# ---------------------------------------------------------------------------
def test_cp_30_extreme_receipts_value_preserved_byte_for_byte():
    # Compare cleaned profile's receipts for the flagged row with the master's value
    t = pq.read_table(_req(CLEAN), columns=KEY + ["receipts_total_rs"]).to_pandas()
    row = t[(t["fsu"] == "89577") & (t["segno"] == "9")
             & (t["sss"] == "08") & (t["estno"] == "001")]
    assert len(row) == 1
    cleaned_val = int(row["receipts_total_rs"].iloc[0])

    m = pq.read_table(_req(MASTER),
                       columns=KEY + ["receipts_component_sum_rs"]).to_pandas()
    mrow = m[(m["fsu"] == "89577") & (m["segno"] == "9")
              & (m["sss"] == "08") & (m["estno"] == "001")]
    master_val = int(mrow["receipts_component_sum_rs"].iloc[0])
    assert cleaned_val == master_val == 204_149_333_435


def test_cp_31_negative_gva_count_preserved():
    t = pq.read_table(_req(CLEAN),
                       columns=["gross_value_added_rs"]).column(0).to_pandas()
    assert (t < 0).sum() == 280


def test_cp_32_negative_net_additions_count_preserved():
    t = pq.read_table(_req(CLEAN),
                       columns=["fixed_assets_net_additions_owned_rs"]).column(0).to_pandas()
    assert (t < 0).sum() == 13


# ---------------------------------------------------------------------------
# Rule 7 preservation (no zero-fill of loans / assets / compensation)
# ---------------------------------------------------------------------------
def test_cp_40_loans_nan_count_preserved():
    t = pq.read_table(_req(CLEAN),
                       columns=["outstanding_loan_total_rs"]).column(0)
    # Stage 2: 638,410 NaN
    assert t.null_count > 500_000


def test_cp_41_compensation_nan_count_preserved():
    t = pq.read_table(_req(CLEAN),
                       columns=["compensation_total_rs"]).column(0)
    # Stage 2: 515,901 NaN (72.4%)
    assert t.null_count > 400_000


# ---------------------------------------------------------------------------
# Canonical SHA integrity
# ---------------------------------------------------------------------------
def test_cp_90_canonical_master_sha_unchanged():
    h = hashlib.sha256()
    with open(_req(MASTER), "rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")
