"""Stage 4 Phase 2 contract tests.

Validate the five candidate feature matrices in
`data/processed/feature_selection/`. The canonical Stage 2.2 master is
NOT read for mutation checks here (its SHA is verified in the
Phase 2 build script).
"""
from __future__ import annotations
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from schememmatch.nic_sections import nic_division_to_section
from schememmatch.activity_groups import ACTIVITY_GROUPS
from schememmatch.preprocessing import (log1p_nonneg, signed_log1p,
                                           sqrt_nonneg, onehot_nullable)

KEY = ["fsu", "segno", "sss", "estno"]
L2_ROW_COUNT = 712_651
FS = Path(r"D:/Unsupervised/data/processed/feature_selection")

MATS = {
    "general":        FS / "candidate_matrix_general.parquet",
    "hwe_comp":       FS / "candidate_matrix_hwe_compensation.parquet",
    "ict_detailed":   FS / "candidate_matrix_ict_detailed.parquet",
    "loans":          FS / "candidate_matrix_loans.parquet",
    "non_market":     FS / "candidate_matrix_non_market.parquet",
}


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Row count and composite-key integrity (every matrix)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("tag,p", list(MATS.items()))
def test_s4p2_01_row_count(tag, p):
    md = pq.read_metadata(_req(p))
    assert md.num_rows == L2_ROW_COUNT


@pytest.mark.parametrize("tag,p", list(MATS.items()))
def test_s4p2_02_key_cols_present_and_string(tag, p):
    schema = pq.read_schema(_req(p))
    for k in KEY:
        assert k in schema.names, f"{tag}: missing key {k}"
        assert str(schema.field(k).type) == "string"


@pytest.mark.parametrize("tag,p", list(MATS.items()))
def test_s4p2_03_key_set_equals_l2(tag, p):
    m = pq.read_table(_req(p), columns=KEY).to_pandas()
    l2 = pq.read_table(r"D:/Unsupervised/data/interim/l2_base.parquet",
                        columns=KEY).to_pandas()
    km = set(zip(m["fsu"], m["segno"], m["sss"], m["estno"]))
    kl2 = set(zip(l2["fsu"], l2["segno"], l2["sss"], l2["estno"]))
    assert km == kl2, f"{tag}: diff={len(km^kl2)}"


# ---------------------------------------------------------------------------
# Transform correctness (recompute from canonical master)
# ---------------------------------------------------------------------------
def test_s4p2_04_opex_log1p_matches_master():
    g = pq.read_table(_req(MATS["general"]), columns=KEY + ["opex_total_rs_log1p"]).to_pandas()
    m = pq.read_table(r"D:/Unsupervised/data/processed/master_establishment.parquet",
                       columns=KEY + ["opex_total_rs"]).to_pandas()
    mrg = g.merge(m, on=KEY)
    expected = np.log1p(mrg["opex_total_rs"].astype("float64"))
    got = mrg["opex_total_rs_log1p"].astype("float64")
    both_nan = np.isnan(expected) & np.isnan(got)
    close = np.isclose(expected, got, equal_nan=False) | both_nan
    assert close.all()


def test_s4p2_05_gva_signedlog_preserves_sign():
    g = pq.read_table(_req(MATS["general"]),
                       columns=KEY + ["gross_value_added_market_rs_signedlog"]).to_pandas()
    m = pq.read_table(r"D:/Unsupervised/data/processed/master_establishment.parquet",
                       columns=KEY + ["gross_value_added_market_rs"]).to_pandas()
    mrg = g.merge(m, on=KEY).dropna()
    # Signs must agree on every non-null row
    s_raw = np.sign(mrg["gross_value_added_market_rs"])
    s_trans = np.sign(mrg["gross_value_added_market_rs_signedlog"])
    assert (s_raw == s_trans).all()
    # negative values must round-trip
    neg = mrg[mrg["gross_value_added_market_rs"] < 0]
    assert (neg["gross_value_added_market_rs_signedlog"] < 0).all()
    assert len(neg) == 280


def test_s4p2_06_tenure_both_variants_present():
    schema = pq.read_schema(_req(MATS["general"]))
    assert "tenure_years_raw" in schema.names
    assert "tenure_years_sqrt" in schema.names


# ---------------------------------------------------------------------------
# Rule 7: no auto zero-fill of loan/asset/comp NaN
# ---------------------------------------------------------------------------
def test_s4p2_07_general_preserves_nan_on_conditional_numeric():
    schema = pq.read_schema(_req(MATS["general"]))
    assert "fixed_assets_hired_market_value_rs_log1p" in schema.names
    t = pq.read_table(_req(MATS["general"]),
                       columns=["fixed_assets_hired_market_value_rs_log1p"])
    assert t.column(0).null_count > 500_000, (
        "hired MV log1p should preserve hundreds of thousands of NaN values")


def test_s4p2_08_hwe_log1p_preserves_compensation_nan():
    t = pq.read_table(_req(MATS["hwe_comp"]),
                       columns=["compensation_total_rs_log1p"])
    # Stage 2 had 72.4% NaN on compensation; log1p must keep NaN.
    assert t.column(0).null_count > 400_000


def test_s4p2_09_loans_preserves_nan():
    t = pq.read_table(_req(MATS["loans"]),
                       columns=["outstanding_loan_total_rs_log1p"])
    assert t.column(0).null_count > 500_000


# ---------------------------------------------------------------------------
# ICT family: never NA -> False
# ---------------------------------------------------------------------------
def test_s4p2_10_ict_detailed_has_22_indicators():
    schema = pq.read_schema(_req(MATS["ict_detailed"]))
    ict = [n for n in schema.names if n.startswith("ict_")]
    assert len(ict) == 22


def test_s4p2_11_ict_binary_dtypes_preserve_nan():
    schema = pq.read_schema(_req(MATS["ict_detailed"]))
    # Each ICT col stored as Int8 (nullable) so NA stays NA, not False
    for n in schema.names:
        if n.startswith("ict_"):
            assert "int8" in str(schema.field(n).type).lower()


# ---------------------------------------------------------------------------
# NIC section one-hot correctness
# ---------------------------------------------------------------------------
def test_s4p2_12_nic_section_crosswalk_sanity():
    # Spot-check: division 14 (apparel) -> C Manufacturing; 47 (retail) -> G
    assert nic_division_to_section(14) == "C"
    assert nic_division_to_section(47) == "G"
    assert nic_division_to_section(55) == "I"
    assert nic_division_to_section(85) == "P"
    assert nic_division_to_section(99) == "U"


def test_s4p2_13_general_matrix_has_nic_section_cols():
    schema = pq.read_schema(_req(MATS["general"]))
    nic_cols = [n for n in schema.names if n.startswith("nic_section_")]
    assert len(nic_cols) >= 10
    # At least these major sections should appear in Indian MSME data
    for s in ("C", "G", "H", "I"):
        assert f"nic_section_{s}" in nic_cols


# ---------------------------------------------------------------------------
# Activity multi-hot groups
# ---------------------------------------------------------------------------
def test_s4p2_14_five_activity_groups_present():
    schema = pq.read_schema(_req(MATS["general"]))
    for g in ACTIVITY_GROUPS:
        assert g in schema.names, f"missing {g}"


def test_s4p2_15_activity_flags_all_14_preserved():
    schema = pq.read_schema(_req(MATS["general"]))
    flags = [n for n in schema.names if n.startswith("activity_flag_")]
    assert len(flags) == 14


# ---------------------------------------------------------------------------
# Preprocessing module unit tests
# ---------------------------------------------------------------------------
def test_s4p2_u01_log1p_refuses_negatives():
    s = pd.Series([1.0, -1.0, 2.0])
    with pytest.raises(AssertionError):
        log1p_nonneg(s)


def test_s4p2_u02_signed_log1p_preserves_sign():
    s = pd.Series([-10.0, 0.0, 10.0])
    r = signed_log1p(s)
    assert r[0] < 0 and r[1] == 0 and r[2] > 0


def test_s4p2_u03_onehot_nan_becomes_all_zero():
    s = pd.Series([1, 2, None, 1], dtype="Int64")
    oh = onehot_nullable(s, "x", categories=[1, 2])
    # NaN row -> all zeros on both one-hot columns
    assert oh.iloc[2].sum() == 0


# ---------------------------------------------------------------------------
# Composite view integrity: canonical master untouched
# ---------------------------------------------------------------------------
def test_s4p2_16_canonical_master_sha_unchanged():
    import hashlib
    h = hashlib.sha256()
    with open(r"D:/Unsupervised/data/processed/master_establishment.parquet", "rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")
