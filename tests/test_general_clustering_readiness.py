"""Tests for the Stage 0 General Clustering Readiness audit."""
from __future__ import annotations
import hashlib
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
READINESS = ROOT / "reports/general_clustering/readiness"
REPORT = ROOT / "reports/general_clustering/general_clustering_readiness_v1.md"
MASTER = ROOT / "data/processed/master_establishment.parquet"

CORE3_MANIFEST = READINESS / "core3_feature_manifest.csv"
CORE6_MANIFEST = READINESS / "core6_feature_manifest.csv"
RECONCILE = READINESS / "core3_core6_cohort_reconciliation.csv"
MISS = READINESS / "feature_missingness_summary.csv"
DIST = READINESS / "feature_distribution_summary.csv"
EXCL = READINESS / "feature_exclusion_audit.csv"
MIXED = READINESS / "mixed_data_feature_candidates.csv"
SCOPE = READINESS / "population_scope_reconciliation.csv"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# CORE_3 manifest
# ---------------------------------------------------------------------------
def test_core3_01_manifest_has_three_features():
    df = pd.read_csv(_req(CORE3_MANIFEST))
    assert len(df) == 3
    assert set(df["feature"]) == {
        "receipts_component_sum_rs",
        "employment_total_headcount",
        "tenure_under_current_owner_at_location",
    }


def test_core3_02_tenure_is_not_enterprise_age():
    df = pd.read_csv(_req(CORE3_MANIFEST))
    tenure = df[df["feature"] == "tenure_under_current_owner_at_location"].iloc[0]
    meaning = str(tenure["business_meaning"])
    assert "NEVER enterprise age" in meaning or "not enterprise age" in meaning.lower()


def test_core3_03_transformations_are_approved():
    df = pd.read_csv(_req(CORE3_MANIFEST))
    expected = {
        "receipts_component_sum_rs": "log1p",
        "employment_total_headcount": "log1p",
        "tenure_under_current_owner_at_location": "sqrt_nonneg",
    }
    for _, row in df.iterrows():
        assert row["approved_transformation"] == expected[row["feature"]]


def test_core3_04_scaler_fitting_deferred_to_stage1():
    df = pd.read_csv(_req(CORE3_MANIFEST))
    for _, row in df.iterrows():
        assert "Stage 1" in str(row["scaling"]) or "discovery" in str(row["scaling"])


# ---------------------------------------------------------------------------
# CORE_6 manifest
# ---------------------------------------------------------------------------
def test_core6_01_manifest_has_six_features():
    df = pd.read_csv(_req(CORE6_MANIFEST))
    assert len(df) == 6
    assert set(df["feature"]) == {
        "receipts_component_sum_rs",
        "employment_total_headcount",
        "tenure_under_current_owner_at_location",
        "opex_total_rs",
        "gross_value_added_market_rs",
        "fixed_assets_owned_market_value_rs",
    }


def test_core6_02_gva_uses_signed_log1p():
    """Market GVA can be negative; transformation must preserve sign."""
    df = pd.read_csv(_req(CORE6_MANIFEST))
    gva = df[df["feature"] == "gross_value_added_market_rs"].iloc[0]
    assert "signed_log1p" in str(gva["approved_transformation"])


# ---------------------------------------------------------------------------
# Cohort reconciliation
# ---------------------------------------------------------------------------
def test_recon_01_core3_included_689744():
    df = pd.read_csv(_req(RECONCILE))
    r = df[df["category"].str.contains("CORE_3 included")].iloc[0]
    assert int(r["n_rows"]) == 689_744
    assert bool(r["matches_expected"]) is True


def test_recon_02_core3_excluded_22907():
    df = pd.read_csv(_req(RECONCILE))
    r = df[df["category"].str.contains("CORE_3 excluded")].iloc[0]
    assert int(r["n_rows"]) == 22_907


def test_recon_03_core6_included_667520():
    df = pd.read_csv(_req(RECONCILE))
    r = df[df["category"].str.contains("CORE_6 included")].iloc[0]
    assert int(r["n_rows"]) == 667_520


def test_recon_04_core6_excluded_45131():
    df = pd.read_csv(_req(RECONCILE))
    r = df[df["category"].str.contains("CORE_6 excluded")].iloc[0]
    assert int(r["n_rows"]) == 45_131


def test_recon_05_nesting_core6_subset_of_core3():
    df = pd.read_csv(_req(RECONCILE))
    r = df[df["category"].str.contains("CORE_6 but not CORE_3")].iloc[0]
    assert int(r["n_rows"]) == 0


def test_recon_06_core3_coverage_pct_matches():
    df = pd.read_csv(_req(RECONCILE))
    r = df[df["category"].str.contains("CORE_3 included")].iloc[0]
    assert abs(float(r["pct_unweighted"]) - 96.7857) < 0.01
    assert abs(float(r["pct_weighted"]) - 96.5377) < 0.01


def test_recon_07_core6_coverage_pct_matches():
    df = pd.read_csv(_req(RECONCILE))
    r = df[df["category"].str.contains("CORE_6 included")].iloc[0]
    assert abs(float(r["pct_unweighted"]) - 93.6672) < 0.01
    assert abs(float(r["pct_weighted"]) - 92.7522) < 0.01


# ---------------------------------------------------------------------------
# Missingness
# ---------------------------------------------------------------------------
def test_miss_01_shg_employment_nulls_concentrated():
    df = pd.read_csv(_req(MISS))
    emp = df[df["feature"] == "employment_total_headcount"].iloc[0]
    assert float(emp["pct_null_shg_only"]) > 80.0  # SHGs structurally don't report headcount


def test_miss_02_non_market_gva_is_100pct_null():
    df = pd.read_csv(_req(MISS))
    gva = df[df["feature"] == "gross_value_added_market_rs"].iloc[0]
    assert abs(float(gva["pct_null_non_market_only"]) - 100.0) < 0.01


# ---------------------------------------------------------------------------
# Distribution + skew
# ---------------------------------------------------------------------------
def test_dist_01_all_six_features_present():
    df = pd.read_csv(_req(DIST))
    assert len(df) == 6


def test_dist_02_rupee_features_highly_right_skewed():
    df = pd.read_csv(_req(DIST))
    for feat in ("receipts_component_sum_rs", "opex_total_rs",
                 "fixed_assets_owned_market_value_rs"):
        r = df[df["feature"] == feat].iloc[0]
        assert float(r["skew_raw"]) > 1.0


def test_dist_03_log1p_reduces_rupee_skew():
    df = pd.read_csv(_req(DIST))
    r = df[df["feature"] == "receipts_component_sum_rs"].iloc[0]
    # Raw receipts have extreme skew (thousands); log1p brings it close to 0
    assert abs(float(r["skew_log1p"])) < abs(float(r["skew_raw"]))
    assert abs(float(r["skew_log1p"])) < 5.0


# ---------------------------------------------------------------------------
# Feature exclusion audit
# ---------------------------------------------------------------------------
def test_excl_01_identifiers_excluded():
    df = pd.read_csv(_req(EXCL))
    r = df[df["category"] == "Composite identifier"].iloc[0]
    assert "fsu" in str(r["features"]) and "EXCLUDED" in str(r["disposition"])


def test_excl_02_mlt_excluded():
    df = pd.read_csv(_req(EXCL))
    r = df[df["category"] == "Survey multiplier"].iloc[0]
    assert "mlt" == str(r["features"]).strip()
    assert "descriptive" in str(r["disposition"]).lower()


def test_excl_03_sensitive_attributes_excluded():
    df = pd.read_csv(_req(EXCL))
    r = df[df["category"] == "Sensitive attributes"].iloc[0]
    assert "b2i204" in str(r["features"]) and "b2i207" in str(r["features"])


def test_excl_04_diagnostic_flags_excluded():
    df = pd.read_csv(_req(EXCL))
    r = df[df["category"] == "Cleaning diagnostic flags"].iloc[0]
    assert "b2i215_year_validity" in str(r["features"])


def test_excl_05_specialist_only_variables_excluded():
    df = pd.read_csv(_req(EXCL))
    r = df[df["category"] == "Unapproved specialist-only variables"].iloc[0]
    assert "outstanding_loan_total_rs" in str(r["features"])


# ---------------------------------------------------------------------------
# Mixed-data candidates
# ---------------------------------------------------------------------------
def test_mixed_01_continuous_candidates_cover_core6():
    df = pd.read_csv(_req(MIXED))
    cont = df[df["kind"] == "continuous"]
    core6_features = {"receipts_component_sum_rs", "employment_total_headcount",
                      "tenure_under_current_owner_at_location", "opex_total_rs",
                      "gross_value_added_market_rs", "fixed_assets_owned_market_value_rs"}
    assert core6_features.issubset(set(cont["candidate_feature"]))


def test_mixed_02_nominal_includes_ownership_and_nic_section():
    df = pd.read_csv(_req(MIXED))
    nominal = df[df["kind"] == "nominal"]
    features = set(nominal["candidate_feature"].tolist())
    assert "ownership_form" in features
    assert any("nic_section" in f for f in features)


def test_mixed_03_rejects_nic_division_and_banking():
    df = pd.read_csv(_req(MIXED))
    excl = df[df["kind"].str.contains("EXCLUDED")]
    features = " ".join(excl["candidate_feature"].tolist())
    assert "nic_division" in features
    assert "b2i211" in features or "banking" in features.lower()


# ---------------------------------------------------------------------------
# Population scope
# ---------------------------------------------------------------------------
def test_scope_01_partition_sum_equals_L2():
    df = pd.read_csv(_req(SCOPE))
    r = df[df["population_scope"] == "TOTAL (partition check)"].iloc[0]
    assert int(r["n_rows"]) == 712_651


def test_scope_02_fi_is_25897():
    df = pd.read_csv(_req(SCOPE))
    r = df[df["population_scope"] == "FINANCIAL_INTERMEDIATION_SPECIALIST"].iloc[0]
    assert int(r["n_rows"]) == 25_897


def test_scope_03_non_market_near_4474():
    df = pd.read_csv(_req(SCOPE))
    r = df[df["population_scope"] == "NON_MARKET_SPECIALIST"].iloc[0]
    # 4,466 after priority rule removes 8 FI∩NM rows from NM; within tolerance of 4,474 target
    assert 4_000 <= int(r["n_rows"]) <= 5_000


def test_scope_04_general_core3_dominant():
    df = pd.read_csv(_req(SCOPE))
    r = df[df["population_scope"] == "GENERAL_CORE3"].iloc[0]
    # Should be ~679k (CORE_3 minus FI minus non-market)
    assert 670_000 <= int(r["n_rows"]) <= 690_000


def test_scope_05_out_of_scope_small():
    df = pd.read_csv(_req(SCOPE))
    r = df[df["population_scope"] == "OUT_OF_CLUSTER_SCOPE"].iloc[0]
    # Residual should be < 5% of L2
    assert int(r["n_rows"]) < 5_000


# ---------------------------------------------------------------------------
# Report content
# ---------------------------------------------------------------------------
def test_report_01_ready_verdict():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "READY FOR STAGE 1" in txt


def test_report_02_distinguishes_previous_and_new_findings():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Previously completed findings" in txt
    assert "Newly verified findings" in txt
    assert "Methodological decisions" in txt


def test_report_03_lists_open_decisions():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Open decisions" in txt
    # Should enumerate specific items like discovery split, seed, algorithm
    assert "D-1" in txt and "D-5" in txt


def test_report_04_states_no_matrix_generation():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "No matrices built" in txt or "No matrix" in txt


def test_report_05_tenure_not_enterprise_age_disclaimer():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "NOT enterprise age" in txt or "not enterprise age" in txt.lower()


# ---------------------------------------------------------------------------
# Canonical SHAs unchanged
# ---------------------------------------------------------------------------
def test_integrity_01_master_sha_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_integrity_02_approved_outputs_shape_unchanged():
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
        assert md.num_rows == rows, f"{p} rows changed"
        assert md.num_columns == cols, f"{p} cols changed"
