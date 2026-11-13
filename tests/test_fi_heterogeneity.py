"""Tests for the Financial-Intermediation heterogeneity assessment artefacts."""
from __future__ import annotations
import csv
import hashlib
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
SC = ROOT / "reports/preprocessing/specialist_cohorts"

NUM = SC / "fi_heterogeneity_numerical.csv"
EFF = SC / "fi_heterogeneity_effect_size.csv"
CAT = SC / "fi_heterogeneity_categorical.csv"
ELIG = SC / "fi_complete_case_scenarios.csv"

FI_MD = ROOT / "reports/preprocessing/fi_heterogeneity_assessment.md"
HYBRID_MD = ROOT / "reports/preprocessing/hybrid_reporting_architecture.md"
C3_MD = ROOT / "reports/preprocessing/core3_selection_bias_assessment.md"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


def test_fi_01_numerical_has_14_rows_7_features_x_2_cohorts():
    df = pd.read_csv(_req(NUM))
    assert len(df) == 14
    assert set(df["cohort"].unique()) == {"SHG", "NIC-K-only"}
    assert df["feature"].nunique() == 7


def test_fi_02_shg_cohort_row_count_23137():
    df = pd.read_csv(_req(NUM))
    shg_rows = df[df["cohort"] == "SHG"]
    assert (shg_rows["n_rows"] == 23_137).all()


def test_fi_03_nickonly_cohort_row_count_2760():
    df = pd.read_csv(_req(NUM))
    n = df[df["cohort"] == "NIC-K-only"]
    assert (n["n_rows"] == 2_760).all()


def test_fi_04_shg_plus_nickonly_equals_fi_cohort_25897():
    df = pd.read_csv(_req(NUM))
    one = df.iloc[0]
    assert int(one["n_rows"]) + int(df[df["cohort"] != one["cohort"]].iloc[0]["n_rows"]) == 25_897


def test_fi_05_loans_coverage_disparity_shg_vs_nickonly():
    df = pd.read_csv(_req(NUM))
    for feat in ("outstanding_loan_total_rs",
                 "outstanding_loan_interest_total_rs",
                 "loans_source_count"):
        shg = df[(df["feature"] == feat) & (df["cohort"] == "SHG")].iloc[0]
        nko = df[(df["feature"] == feat) & (df["cohort"] == "NIC-K-only")].iloc[0]
        assert shg["pct_coverage"] >= 60.0, f"{feat}: SHG cov {shg['pct_coverage']} < 60"
        assert nko["pct_coverage"] <= 20.0, f"{feat}: NIC-K-only cov {nko['pct_coverage']} > 20"


def test_fi_06_fixed_assets_coverage_inverse_pattern():
    df = pd.read_csv(_req(NUM))
    shg = df[(df["feature"] == "fixed_assets_owned_market_value_rs") & (df["cohort"] == "SHG")].iloc[0]
    nko = df[(df["feature"] == "fixed_assets_owned_market_value_rs") & (df["cohort"] == "NIC-K-only")].iloc[0]
    assert shg["pct_coverage"] < 70.0
    assert nko["pct_coverage"] > 99.0


def test_fi_07_receipts_universal_coverage_in_both_cohorts():
    df = pd.read_csv(_req(NUM))
    rec = df[df["feature"] == "receipts_component_sum_rs"]
    assert (rec["pct_coverage"] >= 99.9).all()


def test_fi_08_effect_size_csv_has_7_rows_7_features():
    df = pd.read_csv(_req(EFF))
    assert len(df) == 7
    assert df["feature"].nunique() == 7


def test_fi_09_material_effects_flagged():
    df = pd.read_csv(_req(EFF))
    verdicts = dict(zip(df["feature"], df["verdict"]))
    assert verdicts.get("outstanding_loan_total_rs") == "MATERIAL"
    assert verdicts.get("fixed_assets_owned_market_value_rs") == "MATERIAL"


def test_fi_10_complete_case_scenarios_has_4_x_3_rows():
    df = pd.read_csv(_req(ELIG))
    assert len(df) == 12
    assert df["scenario"].nunique() == 4
    assert set(df["cohort"].unique()) == {"FI (all)", "SHG", "NIC-K-only"}


def test_fi_11_nickonly_dropped_by_full_10_feature_complete_case():
    df = pd.read_csv(_req(ELIG))
    full = df[df["scenario"] == "full 10 FI features"]
    nko = full[full["cohort"] == "NIC-K-only"].iloc[0]
    assert int(nko["complete_case"]) <= 400
    assert float(nko["pct_complete"]) <= 15.0


def test_fi_12_minimal_4_feature_scenario_near_universal():
    df = pd.read_csv(_req(ELIG))
    mini = df[df["scenario"] == "only receipts + tenure + banking + exporter"]
    assert (mini["pct_complete"] >= 99.5).all()


def test_fi_13_assessment_report_exists_and_mentions_four_options():
    txt = _req(FI_MD).read_text(encoding="utf-8")
    assert "Option A" in txt and "Option B" in txt and "Option C" in txt and "Option D" in txt
    assert "25,897" in txt
    assert "23,137" in txt and "2,760" in txt


def test_fi_14_hybrid_report_distinguishes_layers_from_scopes():
    txt = _req(HYBRID_MD).read_text(encoding="utf-8")
    assert "analytical label layer" in txt or "label layers" in txt
    assert "population_scope" in txt or "population scope" in txt
    assert "FINANCIAL_INTERMEDIATION_SPECIALIST" in txt
    assert "NON_MARKET_SPECIALIST" in txt
    assert "GENERAL_CORE3" in txt
    assert "OUT_OF_CLUSTER_SCOPE" in txt
    assert "Change log" in txt


def test_fi_15_hybrid_report_has_worked_example_for_concurrent_labels():
    txt = _req(HYBRID_MD).read_text(encoding="utf-8")
    # Worked example must demonstrate T1 AND T2 AND T3 labels coexisting
    assert "Worked example" in txt
    assert "concurrently" in txt.lower() or "both T1 and T2" in txt or "both** T1 and T2" in txt


def test_fi_16_core3_bias_report_cites_core6_not_v1_design():
    txt = _req(C3_MD).read_text(encoding="utf-8")
    # Stale citation must be removed
    assert "updated_preprocessing_design_v1.md" not in txt or "citation correction" in txt
    # Corrected citation present
    assert "core6_selection_bias_assessment.md" in txt


def test_fi_17_canonical_master_sha_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_fi_18_approved_outputs_unchanged():
    for p, (rows, cols) in {
        ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet":   (712_651, 87),
        ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (712_651, 67),
        ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet":   (712_651, 61),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows
        assert md.num_columns == cols
