"""Tests for the CORE_6 selection-bias assessment outputs."""
from __future__ import annotations
import csv
import hashlib
import sys
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
SB = ROOT / "reports/preprocessing/selection_bias"
COUNTS = SB / "cohort_counts.csv"
WCOV = SB / "weighted_coverage.csv"
CAT = SB / "categorical_comparison.csv"
NUM = SB / "numerical_comparison.csv"
VERD = SB / "per_variable_verdict.csv"

L2 = 712_651
INC_EXPECTED = 667_520
EXC_EXPECTED = 45_131


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


def test_core6_bias_01_cohort_counts_reconcile():
    rows = list(csv.DictReader(_req(COUNTS).open(encoding="utf-8")))
    inc = int(rows[0]["n_rows"])
    exc = int(rows[1]["n_rows"])
    total = int(rows[2]["n_rows"])
    assert inc == INC_EXPECTED
    assert exc == EXC_EXPECTED
    assert total == L2
    assert inc + exc == L2


def test_core6_bias_02_weighted_coverage_shares_sum_to_100():
    rows = list(csv.DictReader(_req(WCOV).open(encoding="utf-8")))
    data = {r["measure"]: float(r["value"]) for r in rows}
    total_mlt = data["sum(mlt) total"]
    inc_mlt = data["sum(mlt) included"]
    exc_mlt = data["sum(mlt) excluded"]
    assert abs(total_mlt - (inc_mlt + exc_mlt)) < 1e-6
    inc_share = data["included weighted share (%)"]
    exc_share = data["excluded weighted share (%)"]
    assert abs(inc_share + exc_share - 100.0) < 1e-4


def test_core6_bias_03_categorical_comparison_has_expected_vars():
    df = pd.read_csv(_req(CAT))
    expected = {"ownership_form", "nic_section_letter", "b2i213_establishment_type",
                 "b2i216_nature_of_operation", "b2i201_mixed_activity",
                 "b2i219_audited_books", "b2i220_is_exporter",
                 "b2i222_uses_computer", "b2i223_uses_internet",
                 "b2i227_has_any_registration", "is_non_market_establishment",
                 "nssreg", "sec"}
    assert expected.issubset(set(df["variable"]))


def test_core6_bias_04_weighted_shares_per_cohort_sum_to_100_per_variable():
    df = pd.read_csv(_req(CAT))
    for v, grp in df.groupby("variable"):
        sum_inc = grp["included_pct_weighted"].sum()
        sum_exc = grp["excluded_pct_weighted"].sum()
        assert abs(sum_inc - 100.0) < 0.1, f"{v} inc sums to {sum_inc}"
        assert abs(sum_exc - 100.0) < 0.1, f"{v} exc sums to {sum_exc}"


def test_core6_bias_05_numerical_count_matches_cohorts():
    df = pd.read_csv(_req(NUM))
    assert len(df) == 3
    for _, r in df.iterrows():
        assert r["n_included"] + r["n_excluded"] <= L2


def test_core6_bias_06_verdict_present_for_all_vars():
    df = pd.read_csv(_req(VERD))
    assert len(df) == 16


def test_core6_bias_07_shg_dominates_excluded_cohort():
    df = pd.read_csv(_req(CAT))
    shg = df[(df["variable"] == "ownership_form") & (df["category"] == "SHG")]
    assert len(shg) == 1
    assert shg.iloc[0]["excluded_pct_weighted"] > 40.0


def test_core6_bias_08_nic_K_dominates_excluded():
    df = pd.read_csv(_req(CAT))
    nic_k = df[(df["variable"] == "nic_section_letter") & (df["category"] == "K")]
    assert len(nic_k) == 1
    assert nic_k.iloc[0]["excluded_pct_weighted"] > 40.0


def test_core6_bias_09_non_market_fully_excluded():
    df = pd.read_csv(_req(CAT))
    # CSV stores Python booleans as strings "True"/"False"
    nm = df[(df["variable"] == "is_non_market_establishment")
            & (df["category"].astype(str) == "True")]
    assert len(nm) == 1
    assert nm.iloc[0]["included_pct_weighted"] == 0.0


def test_core6_bias_10_canonical_master_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_core6_bias_11_candidate_matrix_unchanged():
    p = ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet"
    assert p.exists()
    md = pq.read_metadata(p)
    assert md.num_rows == 712_651
    assert md.num_columns == 87


def test_core6_bias_12_cleaned_profile_unchanged():
    p = ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet"
    assert p.exists()
    md = pq.read_metadata(p)
    assert md.num_rows == 712_651
    assert md.num_columns == 67
