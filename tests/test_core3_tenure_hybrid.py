"""Tests for the CORE_3 + tenure + hybrid assessment artefacts (Parts A-D)."""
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
C3 = ROOT / "reports/preprocessing/core3_assessment"
C3_COUNTS = C3 / "cohort_counts.csv"
C3_WCOV = C3 / "weighted_coverage.csv"
C3_CAT = C3 / "categorical_comparison.csv"
C3_VERD = C3 / "per_variable_verdict.csv"
C3_REC = C3 / "recovery_from_CORE6_to_CORE3.csv"

CORE3_REPORT = ROOT / "reports/preprocessing/core3_selection_bias_assessment.md"
TENURE_REPORT = ROOT / "reports/preprocessing/tenure_feature_assessment.md"
HYBRID_REPORT = ROOT / "reports/preprocessing/hybrid_segmentation_feasibility.md"
CORE6_REPORT = ROOT / "reports/preprocessing/core6_selection_bias_assessment.md"

L2 = 712_651
C3_INC_EXPECTED = 689_744
C3_EXC_EXPECTED = 22_907


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


def test_c3_01_cohort_counts_reconcile():
    rows = list(csv.DictReader(_req(C3_COUNTS).open(encoding="utf-8")))
    inc = int(rows[0]["n_rows"])
    exc = int(rows[1]["n_rows"])
    tot = int(rows[2]["n_rows"])
    assert inc == C3_INC_EXPECTED
    assert exc == C3_EXC_EXPECTED
    assert tot == L2
    assert inc + exc == L2


def test_c3_02_weighted_coverage_consistent():
    rows = list(csv.DictReader(_req(C3_WCOV).open(encoding="utf-8")))
    d = {r["measure"]: float(r["value"]) for r in rows}
    assert abs(d["sum(mlt) total"] - (d["sum(mlt) included"] + d["sum(mlt) excluded"])) < 1e-6
    assert abs(d["included weighted share (%)"] + d["excluded weighted share (%)"] - 100.0) < 1e-4


def test_c3_03_per_variable_verdict_has_16_vars():
    df = pd.read_csv(_req(C3_VERD))
    assert len(df) == 16


def test_c3_04_categorical_cohort_shares_sum_to_100():
    df = pd.read_csv(_req(C3_CAT))
    for v, grp in df.groupby("variable"):
        assert abs(grp["included_pct_weighted"].sum() - 100.0) < 0.1
        assert abs(grp["excluded_pct_weighted"].sum() - 100.0) < 0.1


def test_c3_05_recovered_rows_sum_matches_cohort_overlap():
    """The 22,224 rows that CORE_3 recovers from CORE_6-excluded should appear
    at least implicitly in the recovery CSV's row counts."""
    df = pd.read_csv(_req(C3_REC))
    # The ownership breakdown should sum to 22,224 recovered rows
    own = df[df["dimension"] == "ownership_form"]
    assert own["n_recovered"].sum() == 22_224


def test_c3_06_shg_recovery_is_marginal():
    """SHG recovery via CORE_3 relaxation is small (<5%)."""
    df = pd.read_csv(_req(C3_REC))
    shg = df[(df["dimension"] == "ownership_form") & (df["category"] == "SHG")]
    assert len(shg) == 1
    assert shg.iloc[0]["pct_of_recovered"] < 5.0


def test_c3_07_shg_still_dominates_core3_excluded():
    """SHG share of CORE_3 excluded weighted cohort > 80%."""
    df = pd.read_csv(_req(C3_CAT))
    shg = df[(df["variable"] == "ownership_form") & (df["category"] == "SHG")]
    assert len(shg) == 1
    assert shg.iloc[0]["excluded_pct_weighted"] > 80.0


def test_c3_08_tenure_nan_matches_invalid_b2i215():
    """Diagnostic: the 2,168 tenure NaN rows correspond exactly to invalid b2i215."""
    tbl = pq.read_table(_req(MASTER),
                         columns=["b2i215",
                                   "tenure_under_current_owner_at_location"]).to_pandas()
    yr = pd.to_numeric(tbl["b2i215"], errors="coerce")
    invalid = int((yr.isna() | (yr < 1900) | (yr > 2025)).sum())
    tenure_nan = int(tbl["tenure_under_current_owner_at_location"].isna().sum())
    assert invalid == tenure_nan == 2_168


def test_c3_09_reports_exist_and_are_nonempty():
    for p in (CORE3_REPORT, TENURE_REPORT, HYBRID_REPORT):
        assert _req(p).stat().st_size > 1_000


def test_c3_10_core6_report_contains_clarification():
    """The CORE_6 report was corrected (Part D) to disambiguate within-cohort
    share from percentage-point gap. The clarification block must be present."""
    txt = _req(CORE6_REPORT).read_text(encoding="utf-8")
    assert "Reading guide for the numbers below" in txt
    assert "WITHIN-cohort percentage" in txt
    assert "arithmetic difference" in txt.lower() or "ARITHMETIC DIFFERENCE" in txt


def test_c3_11_canonical_master_sha_unchanged():
    h = hashlib.sha256()
    with _req(MASTER).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == (
        "6730bb63a11807a01afad3c688897a5dc5bb1ff44be137d7d470df5f29e6b5e4")


def test_c3_12_approved_outputs_unchanged():
    for p, (rows, cols) in {
        ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet":   (712_651, 87),
        ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (712_651, 67),
        ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet":   (712_651, 61),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows
        assert md.num_columns == cols
