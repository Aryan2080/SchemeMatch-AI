"""Tests for the Stage 1B CORE_3 and CORE_6 numerical matrices."""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
SPLIT_MANIFEST = ROOT / "data/processed/general_clustering/general_clustering_split_manifest_v1.parquet"
MATRIX_DIR = ROOT / "data/processed/general_clustering/matrices"
SCALER_DIR = ROOT / "data/processed/general_clustering/scalers"
MANIFEST_DIR = ROOT / "data/processed/general_clustering/manifests"
REPORT_DIR = ROOT / "reports/general_clustering"

CORE3_DISC = MATRIX_DIR / "core3_discovery.parquet"
CORE3_VAL = MATRIX_DIR / "core3_validation.parquet"
CORE6_DISC = MATRIX_DIR / "core6_discovery.parquet"
CORE6_VAL = MATRIX_DIR / "core6_validation.parquet"
CORE3_SCALER = SCALER_DIR / "core3_scaler_params.json"
CORE6_SCALER = SCALER_DIR / "core6_scaler_params.json"
CORE3_MANIFEST = MANIFEST_DIR / "core3_feature_manifest.csv"
CORE6_MANIFEST = MANIFEST_DIR / "core6_feature_manifest.csv"
ROW_COUNTS = REPORT_DIR / "stage1b_row_counts_reconciliation.csv"
FEATURE_STATS = REPORT_DIR / "stage1b_feature_statistics.csv"
SCALER_PARAMS = REPORT_DIR / "stage1b_scaler_parameters.csv"
REPORT = REPORT_DIR / "stage1b_matrix_preparation_v1.md"

KEYS = ["fsu", "segno", "sss", "estno"]

CORE3_EXPECTED_FEATURES = [
    "receipts_component_sum_rs__scaled",
    "employment_total_headcount__scaled",
    "tenure_under_current_owner_at_location__scaled",
]
CORE6_EXPECTED_FEATURES = CORE3_EXPECTED_FEATURES + [
    "opex_total_rs__scaled",
    "gross_value_added_market_rs__scaled",
    "fixed_assets_owned_market_value_rs__scaled",
]


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Row counts
# ---------------------------------------------------------------------------
def test_m_01_core3_discovery_rows_475971():
    md = pq.read_metadata(_req(CORE3_DISC))
    assert md.num_rows == 475_971


def test_m_02_core3_validation_rows_101994():
    md = pq.read_metadata(_req(CORE3_VAL))
    assert md.num_rows == 101_994


def test_m_03_core6_discovery_rows_463255():
    md = pq.read_metadata(_req(CORE6_DISC))
    assert md.num_rows == 463_255


def test_m_04_core6_validation_rows_99255():
    md = pq.read_metadata(_req(CORE6_VAL))
    assert md.num_rows == 99_255


def test_m_05_core6_total_recon_661883():
    disc = pq.read_metadata(_req(CORE6_DISC)).num_rows
    val = pq.read_metadata(_req(CORE6_VAL)).num_rows
    # Holdout = 99,373 from manifest (SEALED; not built)
    assert disc + val + 99_373 == 661_883


# ---------------------------------------------------------------------------
# Column schema
# ---------------------------------------------------------------------------
def test_m_06_core3_columns_exact_order():
    df = pq.read_table(_req(CORE3_DISC)).to_pandas()
    assert list(df.columns) == KEYS + CORE3_EXPECTED_FEATURES


def test_m_07_core3_val_columns_exact_order():
    df = pq.read_table(_req(CORE3_VAL)).to_pandas()
    assert list(df.columns) == KEYS + CORE3_EXPECTED_FEATURES


def test_m_08_core6_columns_exact_order():
    df = pq.read_table(_req(CORE6_DISC)).to_pandas()
    assert list(df.columns) == KEYS + CORE6_EXPECTED_FEATURES


def test_m_09_core6_val_columns_exact_order():
    df = pq.read_table(_req(CORE6_VAL)).to_pandas()
    assert list(df.columns) == KEYS + CORE6_EXPECTED_FEATURES


# ---------------------------------------------------------------------------
# Matrix content validity
# ---------------------------------------------------------------------------
def test_m_10_no_nan_in_any_matrix():
    for p in (CORE3_DISC, CORE3_VAL, CORE6_DISC, CORE6_VAL):
        df = pq.read_table(_req(p)).to_pandas()
        scaled = df[[c for c in df.columns if c.endswith("__scaled")]]
        assert scaled.isna().sum().sum() == 0, f"{p} has NaN"


def test_m_11_no_inf_in_any_matrix():
    for p in (CORE3_DISC, CORE3_VAL, CORE6_DISC, CORE6_VAL):
        df = pq.read_table(_req(p)).to_pandas()
        scaled = df[[c for c in df.columns if c.endswith("__scaled")]].to_numpy()
        assert np.isfinite(scaled).all(), f"{p} has non-finite values"


# ---------------------------------------------------------------------------
# Key integrity + split inheritance
# ---------------------------------------------------------------------------
def test_m_12_composite_keys_unique_in_all_matrices():
    for p in (CORE3_DISC, CORE3_VAL, CORE6_DISC, CORE6_VAL):
        df = pq.read_table(p, columns=KEYS).to_pandas()
        assert df.drop_duplicates().shape[0] == len(df), f"{p} has duplicate keys"


def test_m_13_core6_disc_is_subset_of_core3_disc_by_keys():
    c3 = set(tuple(x) for x in pq.read_table(_req(CORE3_DISC), columns=KEYS).to_pandas().itertuples(index=False, name=None))
    c6 = set(tuple(x) for x in pq.read_table(_req(CORE6_DISC), columns=KEYS).to_pandas().itertuples(index=False, name=None))
    assert c6.issubset(c3)


def test_m_14_core6_val_is_subset_of_core3_val_by_keys():
    c3 = set(tuple(x) for x in pq.read_table(_req(CORE3_VAL), columns=KEYS).to_pandas().itertuples(index=False, name=None))
    c6 = set(tuple(x) for x in pq.read_table(_req(CORE6_VAL), columns=KEYS).to_pandas().itertuples(index=False, name=None))
    assert c6.issubset(c3)


def test_m_15_split_inheritance_matches_manifest():
    """Every key in CORE_3 Discovery must have split_assignment == DISCOVERY in the manifest."""
    manifest = pq.read_table(SPLIT_MANIFEST).to_pandas()
    for c, width in zip(KEYS, (5, 1, 2, 3)):
        manifest[c] = manifest[c].astype(str).str.zfill(width)
    manifest_idx = manifest.set_index(KEYS)

    for p, expected_split in [(CORE3_DISC, "DISCOVERY"), (CORE3_VAL, "VALIDATION"),
                               (CORE6_DISC, "DISCOVERY"), (CORE6_VAL, "VALIDATION")]:
        df = pq.read_table(p, columns=KEYS).to_pandas()
        for c in KEYS: df[c] = df[c].astype(str)
        joined = df.merge(manifest[KEYS + ["split_assignment"]], on=KEYS, how="left")
        assert (joined["split_assignment"] == expected_split).all(), f"{p} has rows not matching {expected_split}"


# ---------------------------------------------------------------------------
# HOLDOUT PROTECTION (critical)
# ---------------------------------------------------------------------------
def test_holdout_01_no_holdout_keys_in_any_matrix():
    manifest = pq.read_table(SPLIT_MANIFEST).to_pandas()
    for c, width in zip(KEYS, (5, 1, 2, 3)):
        manifest[c] = manifest[c].astype(str).str.zfill(width)
    holdout_keys = set(tuple(x) for x in manifest[manifest["split_assignment"] == "HOLDOUT"][KEYS].itertuples(index=False, name=None))
    assert len(holdout_keys) == 101_994

    for p in (CORE3_DISC, CORE3_VAL, CORE6_DISC, CORE6_VAL):
        df = pq.read_table(p, columns=KEYS).to_pandas()
        for c in KEYS: df[c] = df[c].astype(str)
        out_keys = set(tuple(x) for x in df[KEYS].itertuples(index=False, name=None))
        bad = out_keys & holdout_keys
        assert not bad, f"HOLDOUT SEAL VIOLATION: {p} contains {len(bad)} holdout keys"


def test_holdout_02_no_holdout_statistics_in_reports():
    """Sanity: Stage 1B reports must not include Holdout feature statistics."""
    txt = _req(REPORT).read_text(encoding="utf-8")
    # The report should EXPLICITLY state Holdout is SEALED
    assert "SEALED" in txt
    # The feature statistics CSV should have only Discovery and Validation columns
    df = pd.read_csv(_req(FEATURE_STATS))
    non_disc_val_cols = [c for c in df.columns if "holdout" in c.lower() or "hold" in c.lower()]
    assert len(non_disc_val_cols) == 0, f"Holdout stats leaked into feature_statistics.csv: {non_disc_val_cols}"


def test_holdout_03_row_counts_reconciliation_names_holdout_sealed():
    # Read with keep_default_na=False so "n/a" in the CSV stays as a string
    df = pd.read_csv(_req(ROW_COUNTS), keep_default_na=False)
    hold_rows = df[df["split"].str.contains("Holdout", case=False)]
    assert len(hold_rows) == 2  # one for CORE_3, one for CORE_6
    for _, r in hold_rows.iterrows():
        assert "SEALED" in str(r["split"]).upper() or "sealed" in str(r["split"]).lower()
        assert str(r["n_features_scaled"]).lower() == "n/a"
        assert "not built" in str(r["n_cols_total"]).lower()


# ---------------------------------------------------------------------------
# Scaler-fit validation
# ---------------------------------------------------------------------------
def test_sc_01_core3_scaler_fit_cohort_is_core3_discovery():
    with _req(CORE3_SCALER).open("r", encoding="utf-8") as f:
        s = json.load(f)
    assert s["fit_cohort"] == "CORE_3 Discovery"
    assert s["fit_cohort_size"] == 475_971


def test_sc_02_core6_scaler_fit_cohort_is_core6_discovery():
    with _req(CORE6_SCALER).open("r", encoding="utf-8") as f:
        s = json.load(f)
    assert s["fit_cohort"] == "CORE_6 Discovery"
    assert s["fit_cohort_size"] == 463_255


def test_sc_03_core3_scaler_feature_order():
    with _req(CORE3_SCALER).open("r", encoding="utf-8") as f:
        s = json.load(f)
    assert s["feature_order"] == [
        "receipts_component_sum_rs",
        "employment_total_headcount",
        "tenure_under_current_owner_at_location",
    ]


def test_sc_04_core6_scaler_feature_order():
    with _req(CORE6_SCALER).open("r", encoding="utf-8") as f:
        s = json.load(f)
    assert s["feature_order"] == [
        "receipts_component_sum_rs",
        "employment_total_headcount",
        "tenure_under_current_owner_at_location",
        "opex_total_rs",
        "gross_value_added_market_rs",
        "fixed_assets_owned_market_value_rs",
    ]


def test_sc_05_core3_scaler_quantile_range_25_75():
    with _req(CORE3_SCALER).open("r", encoding="utf-8") as f:
        s = json.load(f)
    assert s["quantile_range"] == [25.0, 75.0]


def test_sc_06_core6_signed_log1p_convention_documented():
    with _req(CORE6_SCALER).open("r", encoding="utf-8") as f:
        s = json.load(f)
    assert s["pre_transforms"]["gross_value_added_market_rs"] == "signed_log1p"
    assert "sign(x) * log1p(abs(x))" in s["signed_log1p_convention"]


# ---------------------------------------------------------------------------
# Scaler determinism: Validation uses frozen parameters (spot check)
# ---------------------------------------------------------------------------
def test_sc_07_validation_uses_discovery_scaler_core3_spot_check():
    """For one row of CORE_3 Validation, recompute transform+scale from master and
    verify it matches the saved Validation matrix."""
    # Read scaler
    with _req(CORE3_SCALER).open("r", encoding="utf-8") as f:
        s = json.load(f)
    # Read first validation row's key + scaled value
    df_val = pq.read_table(_req(CORE3_VAL)).to_pandas()
    first = df_val.iloc[0]
    # Load the raw value from master
    master = pq.read_table(MASTER, columns=KEYS + ["receipts_component_sum_rs"]).to_pandas()
    for c, width in zip(KEYS, (5, 1, 2, 3)):
        master[c] = master[c].astype(str).str.zfill(width)
    key = {c: str(first[c]) for c in KEYS}
    raw_row = master[(master["fsu"] == key["fsu"]) & (master["segno"] == key["segno"]) &
                     (master["sss"] == key["sss"]) & (master["estno"] == key["estno"])]
    assert len(raw_row) == 1
    raw = float(raw_row.iloc[0]["receipts_component_sum_rs"])
    # Recompute transform
    expected_t = math.log1p(raw)
    center = s["features"]["receipts_component_sum_rs"]["center"]
    scale = s["features"]["receipts_component_sum_rs"]["scale"]
    expected_scaled = (expected_t - center) / scale
    observed_scaled = float(first["receipts_component_sum_rs__scaled"])
    assert abs(observed_scaled - expected_scaled) < 1e-9


def test_sc_08_core3_scaler_parameters_in_reports_table():
    df = pd.read_csv(_req(SCALER_PARAMS))
    # 3 CORE_3 rows + 6 CORE_6 rows = 9
    assert len(df) == 9
    c3_rows = df[df["track"] == "CORE_3"]
    assert len(c3_rows) == 3
    for _, row in c3_rows.iterrows():
        assert int(row["fit_n_discovery"]) == 475_971


# ---------------------------------------------------------------------------
# No leakage of forbidden columns
# ---------------------------------------------------------------------------
def test_leak_01_no_forbidden_columns_in_matrices():
    forbidden = {"mlt", "is_shg", "is_fi", "is_non_market", "ownership_form",
                 "b2i202a", "b2i204", "b2i207", "b2i205", "b2i206",
                 "nic_division", "nic_section", "b2i211", "b2i220",
                 "outstanding_loan_total_rs", "outstanding_loan_interest_total_rs",
                 "compensation_total_rs", "l5_record_present", "l15_record_present",
                 "sch", "sec", "nssreg", "dist", "strm", "sstrm",
                 "has_registration_type_response", "b2i215_year_validity",
                 "receipts_below_operating_expenses",
                 "population_scope", "cluster_assignment_status", "split_assignment"}
    for p in (CORE3_DISC, CORE3_VAL, CORE6_DISC, CORE6_VAL):
        cols = set(pq.read_metadata(p).schema.names)
        leak = forbidden & cols
        assert not leak, f"{p} leaks forbidden columns: {leak}"


# ---------------------------------------------------------------------------
# signed_log1p correctness (zero → zero; sign preserved)
# ---------------------------------------------------------------------------
def test_signed_log1p_01_zero_maps_to_zero():
    x = np.array([0.0])
    y = np.sign(x) * np.log1p(np.abs(x))
    assert y[0] == 0.0


def test_signed_log1p_02_preserves_sign():
    x = np.array([1e6, -1e6, 100.0, -100.0])
    y = np.sign(x) * np.log1p(np.abs(x))
    assert y[0] > 0 and y[1] < 0 and y[2] > 0 and y[3] < 0
    assert abs(y[0] + y[1]) < 1e-9  # symmetric around 0


def test_signed_log1p_03_monotone_increasing():
    x = np.linspace(-1e6, 1e6, 500)
    y = np.sign(x) * np.log1p(np.abs(x))
    assert (np.diff(y) >= 0).all()


# ---------------------------------------------------------------------------
# Row count reconciliation CSV
# ---------------------------------------------------------------------------
def test_rec_01_row_counts_csv_lists_six_entries():
    df = pd.read_csv(_req(ROW_COUNTS))
    assert len(df) == 6  # 2 tracks × 3 splits


# ---------------------------------------------------------------------------
# Feature manifest CSVs
# ---------------------------------------------------------------------------
def test_fm_01_core3_manifest_three_rows():
    df = pd.read_csv(_req(CORE3_MANIFEST))
    assert len(df) == 3
    assert list(df["feature"]) == [
        "receipts_component_sum_rs",
        "employment_total_headcount",
        "tenure_under_current_owner_at_location",
    ]


def test_fm_02_core6_manifest_six_rows():
    df = pd.read_csv(_req(CORE6_MANIFEST))
    assert len(df) == 6
    assert list(df["feature"]) == [
        "receipts_component_sum_rs",
        "employment_total_headcount",
        "tenure_under_current_owner_at_location",
        "opex_total_rs",
        "gross_value_added_market_rs",
        "fixed_assets_owned_market_value_rs",
    ]


# ---------------------------------------------------------------------------
# Report content
# ---------------------------------------------------------------------------
def test_rep_01_report_names_holdout_as_sealed():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Holdout is SEALED" in txt or "SEALED" in txt


def test_rep_02_report_ready_for_stage_2():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "READY FOR STAGE 2" in txt


def test_rep_03_report_core6_counts_explicit():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "463,255" in txt
    assert "99,255" in txt
    assert "99,373" in txt


def test_rep_04_report_describes_signed_log1p():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "signed_log1p" in txt
    assert "zero → zero" in txt.lower() or "zero maps to zero" in txt.lower() or "Zero maps to zero" in txt


# ---------------------------------------------------------------------------
# Canonical SHAs
# ---------------------------------------------------------------------------
def test_sha_01_master_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_sha_02_accepted_outputs_shape_unchanged():
    for p, (rows, cols) in {
        ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet": (25_849, 5),
        ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet": (712_651, 87),
        ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (712_651, 67),
        ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet": (712_651, 61),
        ROOT / "data/processed/experiments/fi_option_b/labels_all_runs.parquet": (25_849, 34),
        ROOT / "data/processed/experiments/fi_option_c/pam_labels_4k.parquet": (4_000, 11),
        ROOT / "data/processed/experiments/fi_option_c_hdbscan/labels_hdbscan_8000.parquet": (8_000, 24),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows
        assert md.num_columns == cols
