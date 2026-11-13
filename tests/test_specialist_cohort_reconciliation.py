"""Tests for the SHG x NIC-K reconciliation and specialist feasibility artefacts."""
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
SC = ROOT / "reports/preprocessing/specialist_cohorts"
CROSS = SC / "shg_nick_crosstab.csv"
SHG_COV = SC / "shg_feature_coverage.csv"
NICK_COV = SC / "nic_k_feature_coverage.csv"
NICK_SUB = SC / "nic_k_subsector_counts.csv"

RECON_MD = ROOT / "reports/preprocessing/specialist_cohort_reconciliation.md"
SHG_MD = ROOT / "reports/preprocessing/shg_specialist_feasibility.md"
NICK_MD = ROOT / "reports/preprocessing/nic_k_specialist_feasibility.md"
HYBRID_MD = ROOT / "reports/preprocessing/hybrid_reporting_architecture.md"
CORE6_MD = ROOT / "reports/preprocessing/core6_selection_bias_assessment.md"

L2 = 712_651


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


def test_sc_01_crosstab_reconciles_each_cohort_to_total():
    df = pd.read_csv(_req(CROSS))
    for cohort, grp in df.groupby("cohort"):
        total_row = grp[grp["state"] == "TOTAL"]
        assert len(total_row) == 1
        total_n = int(total_row.iloc[0]["n_rows"])
        cells_sum = int(grp[grp["state"] != "TOTAL"]["n_rows"].sum())
        assert cells_sum == total_n, f"{cohort}: sum of cells {cells_sum} != total {total_n}"


def test_sc_02_shg_is_subset_of_nick():
    """SHG only (SHG=True AND NIC-K=False) must be zero across all cohorts."""
    df = pd.read_csv(_req(CROSS))
    shg_only = df[df["state"] == "shg_only"]
    assert (shg_only["n_rows"] == 0).all()


def test_sc_03_L2_total_reconciles_to_712651():
    df = pd.read_csv(_req(CROSS))
    l2 = df[(df["cohort"] == "L2 total") & (df["state"] == "TOTAL")]
    assert int(l2.iloc[0]["n_rows"]) == L2


def test_sc_04_shg_total_count():
    df = pd.read_csv(_req(CROSS))
    l2 = df[df["cohort"] == "L2 total"]
    # SHG count = shg_and_nick (since shg_only = 0)
    assert int(l2[l2["state"] == "shg_and_nick"].iloc[0]["n_rows"]) == 23_137


def test_sc_05_nick_total_count():
    df = pd.read_csv(_req(CROSS))
    l2 = df[df["cohort"] == "L2 total"]
    # NIC-K count = nick_only + shg_and_nick = 2,760 + 23,137 = 25,897
    nick_only = int(l2[l2["state"] == "nick_only"].iloc[0]["n_rows"])
    shg_nick = int(l2[l2["state"] == "shg_and_nick"].iloc[0]["n_rows"])
    assert nick_only + shg_nick == 25_897


def test_sc_06_core3_excluded_overlap_cell():
    df = pd.read_csv(_req(CROSS))
    c3e = df[df["cohort"] == "CORE_3 excluded"]
    cell = int(c3e[c3e["state"] == "shg_and_nick"].iloc[0]["n_rows"])
    assert cell == 19_625


def test_sc_07_nick_divisions_only_64_and_66():
    df = pd.read_csv(_req(NICK_SUB))
    divs = sorted(df["nic_2digit_division"].astype(int).unique().tolist())
    assert divs == [64, 66], f"got NIC-K divisions {divs}"
    # Division 65 (insurance) must be absent
    assert 65 not in divs


def test_sc_08_shg_feature_coverage_signals():
    df = pd.read_csv(_req(SHG_COV))
    # receipts universal
    rec = df[df["feature"] == "receipts_component_sum_rs"].iloc[0]
    assert rec["pct_shg_non_null"] >= 99.9
    # employment unsuitable for SHG
    emp = df[df["feature"] == "employment_total_headcount"].iloc[0]
    assert emp["pct_shg_non_null"] < 25
    assert bool(emp["suitable_signal"]) is False


def test_sc_09_reports_exist_and_nonempty():
    for p in (RECON_MD, SHG_MD, NICK_MD, HYBRID_MD):
        assert _req(p).stat().st_size > 1_000


def test_sc_10_core6_report_has_change_log():
    txt = _req(CORE6_MD).read_text(encoding="utf-8")
    assert "Change log" in txt
    assert "689,744" in txt
    assert "Part A correction" in txt or "Part A" in txt


def test_sc_11_core6_report_does_not_claim_core3_99_70():
    """The incorrect 'CORE_3 coverage 99.70%' line must be corrected."""
    txt = _req(CORE6_MD).read_text(encoding="utf-8")
    # The exact incorrect sentence must be replaced.
    assert "complete-case coverage would reach ≈ 710,483 (99.70%)" not in txt
    # Must contain the corrected value
    assert "689,744" in txt


def test_sc_12_canonical_master_sha_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_sc_13_approved_outputs_unchanged():
    for p, (rows, cols) in {
        ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet":   (712_651, 87),
        ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (712_651, 67),
        ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet":   (712_651, 61),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows
        assert md.num_columns == cols
