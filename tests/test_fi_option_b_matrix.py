"""Contract tests for SchemeMatch_FI_OptionB_Matrix_v1 and companion artefacts."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
PRE = ROOT / "data/processed/preprocessing"
MATRIX = PRE / "SchemeMatch_FI_OptionB_Matrix_v1.parquet"
KEYS = PRE / "SchemeMatch_FI_OptionB_Keys_v1.csv"
METADATA = PRE / "SchemeMatch_FI_OptionB_Metadata_v1.parquet"
MANIFEST = PRE / "fi_option_b_feature_manifest_v1.csv"
SCALER = PRE / "fi_option_b_scaler_params_v1.json"
CONFIG = PRE / "fi_option_b_generation_config_v1.json"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Matrix shape + contents
# ---------------------------------------------------------------------------
def test_m_01_matrix_shape_25849_x_5():
    md = pq.read_metadata(_req(MATRIX))
    assert md.num_rows == 25_849
    assert md.num_columns == 5


def test_m_02_matrix_columns_exact():
    df = pq.read_table(_req(MATRIX)).to_pandas()
    assert list(df.columns) == [
        "receipts_log1p_scaled",
        "tenure_sqrt_scaled",
        "banking_1", "banking_2", "banking_3",
    ]


def test_m_03_no_nan_anywhere_in_feature_matrix():
    df = pq.read_table(_req(MATRIX)).to_pandas()
    assert df.isna().sum().sum() == 0


def test_m_04_no_identifier_mlt_or_subcohort_leaks_into_matrix():
    df = pq.read_table(_req(MATRIX)).to_pandas()
    forbidden = {"fsu", "segno", "sss", "estno", "mlt", "is_shg",
                 "nic_division", "b2i220", "b2i220_exporter_code",
                 "ownership_form", "b2i202a", "b2i202b", "nic_section"}
    assert not (forbidden & set(df.columns))


def test_m_05_one_hot_banking_row_sum_equals_1():
    df = pq.read_table(_req(MATRIX)).to_pandas()
    s = df["banking_1"] + df["banking_2"] + df["banking_3"]
    assert (s == 1).all()


def test_m_06_one_hot_values_are_0_or_1():
    df = pq.read_table(_req(MATRIX)).to_pandas()
    for c in ("banking_1", "banking_2", "banking_3"):
        assert set(df[c].unique()) <= {0, 1}


def test_m_07_scaled_columns_are_float64():
    df = pq.read_table(_req(MATRIX)).to_pandas()
    assert df["receipts_log1p_scaled"].dtype == np.float64
    assert df["tenure_sqrt_scaled"].dtype == np.float64


# ---------------------------------------------------------------------------
# Keys CSV — 25,897 rows preserved
# ---------------------------------------------------------------------------
def test_k_01_keys_csv_has_25897_rows():
    df = pd.read_csv(_req(KEYS))
    assert len(df) == 25_897


def test_k_02_cohort_inclusion_flag_counts_25849_true_48_false():
    df = pd.read_csv(_req(KEYS))
    flag = df["cohort_inclusion_flag"].map(
        {"True": True, "False": False, True: True, False: False})
    assert int(flag.sum()) == 25_849
    assert int((~flag).sum()) == 48


def test_k_03_excluded_rows_have_matrix_row_index_minus_1():
    df = pd.read_csv(_req(KEYS))
    df["flag_bool"] = df["cohort_inclusion_flag"].map(
        {"True": True, "False": False, True: True, False: False})
    excl = df[~df["flag_bool"]]
    assert len(excl) == 48
    assert (excl["matrix_row_index"] == -1).all()


def test_k_04_included_matrix_row_index_is_a_permutation_of_0_to_25848():
    df = pd.read_csv(_req(KEYS))
    df["flag_bool"] = df["cohort_inclusion_flag"].map(
        {"True": True, "False": False, True: True, False: False})
    inc = df[df["flag_bool"]].copy()
    assert len(inc) == 25_849
    assert sorted(inc["matrix_row_index"].tolist()) == list(range(25_849))


def test_k_05_only_exclusion_reason_is_missing_tenure():
    df = pd.read_csv(_req(KEYS))
    df["flag_bool"] = df["cohort_inclusion_flag"].map(
        {"True": True, "False": False, True: True, False: False})
    reasons = set(df.loc[~df["flag_bool"], "exclusion_reason"].unique())
    assert reasons == {"missing:tenure"}
    # Included rows marked complete_case
    assert set(df.loc[df["flag_bool"], "exclusion_reason"].unique()) == {"complete_case"}


def test_k_06_keys_dtypes_preserve_leading_zeros_in_fsu():
    df = pd.read_csv(_req(KEYS), dtype={"fsu": str, "segno": str, "sss": str, "estno": str})
    # First row's fsu should be a zero-padded 5-char string per the master
    assert all(isinstance(x, str) for x in df["fsu"].tolist())
    assert all(len(x) == 5 for x in df["fsu"].tolist())


# ---------------------------------------------------------------------------
# Metadata parquet
# ---------------------------------------------------------------------------
def test_md_01_metadata_shape_25897_x_10():
    md = pq.read_metadata(_req(METADATA))
    assert md.num_rows == 25_897
    assert md.num_columns == 10


def test_md_02_metadata_contains_mlt_is_shg_nic_division_b2i220():
    df = pq.read_table(_req(METADATA)).to_pandas()
    for c in ("mlt", "is_shg", "nic_division", "b2i220_exporter_code"):
        assert c in df.columns


def test_md_03_is_shg_counts_match_fi_subcohort_sizes():
    df = pq.read_table(_req(METADATA)).to_pandas()
    assert int(df["is_shg"].sum()) == 23_137
    assert int((~df["is_shg"]).sum()) == 2_760


def test_md_04_nic_division_only_64_or_66_on_fi():
    df = pq.read_table(_req(METADATA)).to_pandas()
    divs = set(df["nic_division"].dropna().astype(int).unique().tolist())
    assert divs == {64, 66}


def test_md_05_metadata_and_keys_share_composite_key_order():
    km = pd.read_csv(_req(KEYS), dtype={"fsu": str, "segno": str, "sss": str, "estno": str})
    md = pq.read_table(_req(METADATA)).to_pandas()
    for c in ("fsu", "segno", "sss", "estno"):
        km[c] = km[c].astype(str)
        md[c] = md[c].astype(str)
    assert km[["fsu", "segno", "sss", "estno"]].equals(md[["fsu", "segno", "sss", "estno"]])


# ---------------------------------------------------------------------------
# Feature manifest + scaler params JSON + config
# ---------------------------------------------------------------------------
def test_mf_01_feature_manifest_has_5_rows_in_position_order():
    df = pd.read_csv(_req(MANIFEST))
    assert len(df) == 5
    assert df["position"].tolist() == [0, 1, 2, 3, 4]
    assert df["name"].tolist() == [
        "receipts_log1p_scaled", "tenure_sqrt_scaled",
        "banking_1", "banking_2", "banking_3",
    ]


def test_mf_02_scaler_params_json_matches_report():
    with _req(SCALER).open("r", encoding="utf-8") as f:
        p = json.load(f)
    assert p["fit_cohort_size"] == 25_849
    assert p["random_seed"] == 20_261_109
    assert abs(float(p["receipts"]["center"]) - 7.888710) < 1e-5
    assert abs(float(p["receipts"]["scale"]) - 1.617054) < 1e-5
    assert abs(float(p["tenure"]["center"]) - 2.645751) < 1e-5
    assert abs(float(p["tenure"]["scale"]) - 1.464102) < 1e-5


def test_mf_03_generation_config_has_source_sha_and_hash_of_each_artefact():
    with _req(CONFIG).open("r", encoding="utf-8") as f:
        c = json.load(f)
    assert c["source_canonical_master"]["sha256"] == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")
    assert c["random_seed"] == 20_261_109
    assert c["cohort"]["fi_total_rows"] == 25_897
    assert c["cohort"]["complete_case_rows"] == 25_849
    assert c["cohort"]["shg_complete_case"] == 23_094
    assert c["cohort"]["nic_k_only_complete_case"] == 2_755
    assert "sha256" in c["feature_matrix"]
    for key in ("feature_matrix", "keys_artefact", "metadata_artefact",
                "feature_manifest", "scaler_params"):
        assert len(c[key]["sha256"]) == 64


def test_mf_04_config_asserts_no_identifiers_in_matrix():
    with _req(CONFIG).open("r", encoding="utf-8") as f:
        c = json.load(f)
    fm = c["feature_matrix"]
    assert fm["identifiers_in_matrix"] is False
    assert fm["mlt_in_matrix"] is False
    assert fm["is_shg_in_matrix"] is False
    assert fm["nic_division_in_matrix"] is False


# ---------------------------------------------------------------------------
# Scaler reproducibility — recompute first row's scaled receipts from raw
# ---------------------------------------------------------------------------
def test_sr_01_first_row_scaled_receipts_recomputes_from_raw():
    with _req(SCALER).open("r", encoding="utf-8") as f:
        sp = json.load(f)
    r_center = float(sp["receipts"]["center"])
    r_scale = float(sp["receipts"]["scale"])

    km = pd.read_csv(_req(KEYS), dtype={"fsu": str, "segno": str, "sss": str, "estno": str})
    km["flag_bool"] = km["cohort_inclusion_flag"].map(
        {"True": True, "False": False, True: True, False: False})
    km_inc = km[km["flag_bool"]].sort_values("matrix_row_index").reset_index(drop=True)
    first_key = km_inc.iloc[0][["fsu", "segno", "sss", "estno"]].to_dict()

    # Get the raw receipts from canonical master for this key
    raw = pq.read_table(MASTER, columns=["fsu", "segno", "sss", "estno",
                                          "receipts_component_sum_rs"]).to_pandas()
    for c in ("fsu", "segno", "sss", "estno"):
        raw[c] = raw[c].astype(str)
    row = raw[
        (raw["fsu"] == first_key["fsu"]) &
        (raw["segno"] == first_key["segno"]) &
        (raw["sss"] == first_key["sss"]) &
        (raw["estno"] == first_key["estno"])
    ]
    assert len(row) == 1
    raw_receipts = float(row.iloc[0]["receipts_component_sum_rs"])

    # Recompute scaled value
    expected = (np.log1p(raw_receipts) - r_center) / r_scale

    # Compare against matrix row 0
    df = pq.read_table(MATRIX).to_pandas()
    got = float(df.iloc[0]["receipts_log1p_scaled"])
    assert abs(got - expected) < 1e-9


# ---------------------------------------------------------------------------
# SHA invariance (canonical outputs untouched)
# ---------------------------------------------------------------------------
def test_sha_01_canonical_master_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_sha_02_approved_outputs_shape_unchanged():
    for p, (rows, cols) in {
        ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet":   (712_651, 87),
        ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (712_651, 67),
        ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet":   (712_651, 61),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows
        assert md.num_columns == cols
