"""Tests for the FI Option B / Option C design artefacts."""
from __future__ import annotations
import hashlib
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
SC = ROOT / "reports/preprocessing/specialist_cohorts"

OPT_B_COV = SC / "fi_option_b_coverage_per_group.csv"
OPT_B_CC = SC / "fi_option_b_complete_case_per_group.csv"
OPT_B_DIST = SC / "fi_option_b_feature_distribution.csv"
OPT_C_OVR = SC / "fi_option_c_pairwise_overlap_summary.csv"
OPT_C_HIST = SC / "fi_option_c_per_row_feature_count_hist.csv"

DESIGN_MD = ROOT / "reports/preprocessing/fi_option_b_option_c_design.md"
HYBRID_MD = ROOT / "reports/preprocessing/hybrid_reporting_architecture.md"
NICK_MD = ROOT / "reports/preprocessing/nic_k_specialist_feasibility.md"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Option B per-group coverage CSV
# ---------------------------------------------------------------------------
def test_optb_01_coverage_per_group_has_12_rows_4_features_x_3_cohorts():
    df = pd.read_csv(_req(OPT_B_COV))
    assert len(df) == 12
    assert df["feature"].nunique() == 4
    assert set(df["cohort"].unique()) == {"FI (all)", "SHG", "NIC-K-only"}


def test_optb_02_four_features_are_exact_set():
    df = pd.read_csv(_req(OPT_B_COV))
    assert set(df["feature"].unique()) == {
        "receipts_component_sum_rs",
        "tenure_under_current_owner_at_location",
        "b2i211",
        "b2i220",
    }


def test_optb_03_receipts_and_categoricals_100pct_both_groups():
    df = pd.read_csv(_req(OPT_B_COV))
    for feat in ("receipts_component_sum_rs", "b2i211", "b2i220"):
        for cohort in ("SHG", "NIC-K-only"):
            row = df[(df["feature"] == feat) & (df["cohort"] == cohort)].iloc[0]
            assert float(row["pct_coverage_unweighted"]) >= 99.9999, \
                f"{feat}/{cohort}: {row['pct_coverage_unweighted']}%"


def test_optb_04_tenure_coverage_approx_99_8_both_groups():
    df = pd.read_csv(_req(OPT_B_COV))
    for cohort in ("SHG", "NIC-K-only"):
        row = df[(df["feature"] == "tenure_under_current_owner_at_location") &
                 (df["cohort"] == cohort)].iloc[0]
        pc = float(row["pct_coverage_unweighted"])
        assert 99.70 <= pc <= 99.90, f"{cohort}: tenure cov {pc}% out of 99.70-99.90"


def test_optb_05_complete_case_per_group_shg_and_nickonly_both_above_99_8():
    df = pd.read_csv(_req(OPT_B_CC))
    assert len(df) == 3
    for cohort in ("SHG", "NIC-K-only"):
        r = df[df["cohort"] == cohort].iloc[0]
        assert float(r["pct_unweighted"]) >= 99.80
        assert float(r["pct_weighted"]) >= 99.80


def test_optb_06_complete_case_fi_total_25849():
    df = pd.read_csv(_req(OPT_B_CC))
    fi = df[df["cohort"] == "FI (all)"].iloc[0]
    assert int(fi["n_cohort"]) == 25_897
    # 23,094 SHG + 2,755 NIC-K-only = 25,849 complete-case
    assert int(fi["complete_case"]) == 25_849


def test_optb_07_shg_and_nickonly_subcounts_match_fi_total():
    df = pd.read_csv(_req(OPT_B_CC))
    shg = int(df[df["cohort"] == "SHG"].iloc[0]["complete_case"])
    nko = int(df[df["cohort"] == "NIC-K-only"].iloc[0]["complete_case"])
    fi = int(df[df["cohort"] == "FI (all)"].iloc[0]["complete_case"])
    assert shg + nko == fi
    assert shg == 23_094
    assert nko == 2_755


# ---------------------------------------------------------------------------
# Option C pairwise overlap summary
# ---------------------------------------------------------------------------
def test_optc_01_overlap_summary_has_3_pair_types():
    df = pd.read_csv(_req(OPT_C_OVR))
    assert len(df) == 3
    assert set(df["pair_type"].unique()) == {"SHG-SHG", "NKO-NKO", "MIXED"}


def test_optc_02_all_pairs_have_at_least_3_valid_features():
    df = pd.read_csv(_req(OPT_C_OVR))
    assert (df["min_overlap"] >= 3).all()


def test_optc_03_minimum_4_feature_safeguard_loses_leq_0p1pct():
    df = pd.read_csv(_req(OPT_C_OVR))
    assert (df["pct_pairs_overlap_lt_4"] <= 0.1).all()


def test_optc_04_mean_overlap_asymmetry_present():
    df = pd.read_csv(_req(OPT_C_OVR))
    shg = float(df[df["pair_type"] == "SHG-SHG"].iloc[0]["mean_overlap"])
    nko = float(df[df["pair_type"] == "NKO-NKO"].iloc[0]["mean_overlap"])
    mixed = float(df[df["pair_type"] == "MIXED"].iloc[0]["mean_overlap"])
    # SHG-SHG should have highest mean overlap (SHGs share loan + fixed-asset NaN patterns)
    assert shg > mixed
    # NIC-K-only pairs share ~6 features (no loan features) — mean ~6
    assert nko >= 5.5 and nko <= 6.5


def test_optc_05_per_row_feature_count_hist_covers_0_to_10():
    df = pd.read_csv(_req(OPT_C_HIST))
    assert set(df["cohort"].unique()) == {"SHG", "NIC-K-only"}
    for cohort in ("SHG", "NIC-K-only"):
        ks = df[df["cohort"] == cohort]["available_features_per_row"].tolist()
        assert ks == sorted(ks)
        assert min(ks) == 0 and max(ks) == 10


# ---------------------------------------------------------------------------
# Design document presence and structure
# ---------------------------------------------------------------------------
def test_design_01_doc_exists_and_has_all_four_parts():
    txt = _req(DESIGN_MD).read_text(encoding="utf-8")
    assert "## PART A" in txt
    assert "## PART B" in txt
    assert "## PART C" in txt
    assert "## PART D" in txt
    assert "Change log" in txt


def test_design_02_option_b_features_listed_verbatim():
    txt = _req(DESIGN_MD).read_text(encoding="utf-8")
    for feat in ("receipts_component_sum_rs",
                 "tenure_under_current_owner_at_location",
                 "b2i211", "b2i220"):
        assert feat in txt


def test_design_03_option_c_minimum_overlap_4_documented():
    txt = _req(DESIGN_MD).read_text(encoding="utf-8")
    assert "|F_ij| ≥ 4" in txt or "minimum valid feature overlap" in txt.lower()
    assert "20,000" in txt or "20000" in txt


def test_design_04_option_d_requires_all_four_conjunctive_conditions():
    txt = _req(DESIGN_MD).read_text(encoding="utf-8")
    assert "All four conditions required" in txt or "ALL of the following hold" in txt


def test_design_05_fi_scope_priority_documented():
    txt = _req(DESIGN_MD).read_text(encoding="utf-8")
    assert "FINANCIAL_INTERMEDIATION" in txt
    assert "NON_MARKET" in txt
    assert "GENERAL_CORE3" in txt
    assert "OUT_OF_CLUSTER_SCOPE" in txt


# ---------------------------------------------------------------------------
# Hybrid architecture FI worked example
# ---------------------------------------------------------------------------
def test_hybrid_01_fi_worked_example_present():
    txt = _req(HYBRID_MD).read_text(encoding="utf-8")
    assert "Worked example 2" in txt or "FINANCIAL_INTERMEDIATION_SPECIALIST** (wins by priority" in txt
    # FI worked example must state FI scope beats CORE_3 eligibility
    assert "wins by priority" in txt or "wins the priority" in txt


def test_hybrid_02_fi_worked_example_shows_concurrent_labels():
    txt = _req(HYBRID_MD).read_text(encoding="utf-8")
    # FI example must assert T1 label coexists with FI scope
    assert "T1_7" in txt
    assert "FI_3" in txt or "t3_financial_intermediation_label = FI_" in txt


def test_hybrid_03_nick_feasibility_no_stale_cascade_text():
    txt = _req(NICK_MD).read_text(encoding="utf-8")
    assert "typically the most specific T3 if applicable, else T2, else T1" not in txt
    assert "independent analytical label layers" in txt


# ---------------------------------------------------------------------------
# SHA invariance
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
