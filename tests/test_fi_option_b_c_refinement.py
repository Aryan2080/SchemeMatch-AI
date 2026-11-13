"""Tests for the Option B feature-contribution audit and Option C weighted-overlap diagnostics."""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
MASTER = ROOT / "data/processed/master_establishment.parquet"
SC = ROOT / "reports/preprocessing/specialist_cohorts"

CONTRIB = SC / "fi_option_b_feature_contribution.csv"
SCALER = SC / "fi_option_b_scaler_params_provisional.json"
WSUM = SC / "fi_option_c_weighted_overlap_summary.csv"
REJ = SC / "fi_option_c_threshold_rejection.csv"
FAMD = SC / "fi_option_c_family_diversity.csv"
DESIGN = ROOT / "reports/preprocessing/fi_option_b_option_c_design.md"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Part A — feature-contribution audit
# ---------------------------------------------------------------------------
def test_pa_01_contribution_csv_has_12_rows_3_pair_types_x_4_features():
    df = pd.read_csv(_req(CONTRIB))
    assert len(df) == 12
    assert set(df["pair_type"].unique()) == {"SHG-SHG", "NKO-NKO", "MIXED"}
    assert set(df["conceptual_feature"].unique()) == {"receipts", "tenure", "banking", "exporter"}


def test_pa_02_exporter_is_zero_variance_on_fi():
    df = pd.read_csv(_req(CONTRIB))
    for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
        exp = df[(df["pair_type"] == pt) & (df["conceptual_feature"] == "exporter")].iloc[0]
        assert float(exp["mean_squared_contribution"]) == 0.0
        assert float(exp["mean_share_of_total_distance"]) == 0.0


def test_pa_03_no_feature_dominates_beyond_50pct():
    df = pd.read_csv(_req(CONTRIB))
    for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
        sub = df[df["pair_type"] == pt]
        max_share = sub["mean_share_of_total_distance"].max()
        assert max_share <= 0.50, f"{pt}: max feature share {max_share} exceeds 50% (dominance)"


def test_pa_04_receipts_dominates_shg_shg_and_mixed():
    df = pd.read_csv(_req(CONTRIB))
    for pt in ("SHG-SHG", "MIXED"):
        sub = df[df["pair_type"] == pt].set_index("conceptual_feature")
        top = sub["mean_squared_contribution"].idxmax()
        assert top == "receipts", f"{pt}: expected receipts, got {top}"


def test_pa_05_tenure_dominates_nko_nko():
    df = pd.read_csv(_req(CONTRIB))
    sub = df[df["pair_type"] == "NKO-NKO"].set_index("conceptual_feature")
    top = sub["mean_squared_contribution"].idxmax()
    assert top == "tenure"


def test_pa_06_scaler_params_json_present_and_well_formed():
    with _req(SCALER).open("r", encoding="utf-8") as f:
        p = json.load(f)
    assert p["random_seed"] == 20_261_109
    assert p["fit_cohort"] == "FI complete-case on the 4 Option B features"
    assert p["fit_cohort_size"] == 25_849
    for k in ("receipts_center", "receipts_scale", "tenure_center", "tenure_scale"):
        assert float(p[k]) > 0  # all strictly positive


# ---------------------------------------------------------------------------
# Part B — weighted-overlap diagnostics
# ---------------------------------------------------------------------------
def test_pb_01_weighted_overlap_summary_has_3_pair_types():
    df = pd.read_csv(_req(WSUM))
    assert len(df) == 3
    assert set(df["pair_type"]) == {"SHG-SHG", "NKO-NKO", "MIXED"}


def test_pb_02_w2_total_weight_is_6_1463():
    # computed from the family weights documented in the design doc
    total = math.sqrt(3) + 1.0 + math.sqrt(2) + 2.0
    assert abs(total - 6.1463) < 0.0001


def test_pb_03_nko_median_overlap_weight_is_ceiling_without_credit():
    df = pd.read_csv(_req(WSUM))
    nko = df[df["pair_type"] == "NKO-NKO"].iloc[0]
    # Max achievable for NKO is (total - credit) / total
    total = math.sqrt(3) + 1.0 + math.sqrt(2) + 2.0
    ceiling = (total - 2.0) / total
    assert abs(float(nko["median_weighted_share"]) - ceiling) < 0.001


def test_pb_04_rejection_at_count4_wshare050_is_permissive():
    df = pd.read_csv(_req(REJ))
    for pt in ("SHG-SHG", "NKO-NKO", "MIXED"):
        row = df[(df["pair_type"] == pt) &
                 (df["min_feature_count"] == 4) &
                 (df["min_weighted_share"] == 0.5)].iloc[0]
        assert float(row["pct_accepted"]) >= 86.5, f"{pt}: {row['pct_accepted']}% < 86.5%"


def test_pb_05_rejection_at_wshare_070_blocks_nko():
    df = pd.read_csv(_req(REJ))
    nko = df[(df["pair_type"] == "NKO-NKO") &
             (df["min_feature_count"] == 4) &
             (df["min_weighted_share"] == 0.7)].iloc[0]
    assert float(nko["pct_rejected"]) >= 98.0


def test_pb_06_family_diversity_all_accepted_pairs_have_ge_2_families():
    df = pd.read_csv(_req(FAMD))
    assert (df["pct_pairs_with_ge2_families"] == 100.0).all()
    assert (df["pct_pairs_with_ge3_families"] == 100.0).all()


# ---------------------------------------------------------------------------
# Part C — design doc terminology refinement
# ---------------------------------------------------------------------------
def test_pc_01_design_doc_distinguishes_association_and_predictability():
    txt = _req(DESIGN).read_text(encoding="utf-8")
    # The three distinct criteria must be present
    assert "Association" in txt and "Cramér's V" in txt
    assert "Predictability" in txt and "Classification accuracy" in txt
    assert "Silhouette" in txt or "silhouette" in txt
    # The old conflation must not be used as a CURRENT criterion.
    # It may appear only as a quoted reference inside the refinement explanation,
    # which must note the conflation.
    if "90% predictable" in txt:
        # Must only appear in a quoted explanation, flagged as the old wording
        idx = txt.find("90% predictable")
        context = txt[max(0, idx - 200): idx + 200]
        assert "conflated" in context or "original" in context.lower() or "superseded" in context.lower()


def test_pc_02_option_d_requires_five_conditions():
    txt = _req(DESIGN).read_text(encoding="utf-8")
    assert "five conjunctive" in txt.lower() or "all five conditions" in txt.lower()


def test_pc_03_thresholds_labeled_project_provisional():
    txt = _req(DESIGN).read_text(encoding="utf-8")
    assert "project-provisional" in txt
    assert "NOT a universal standard" in txt or "Not a universal standard" in txt


# ---------------------------------------------------------------------------
# Part D — readiness checklist
# ---------------------------------------------------------------------------
def test_pd_01_design_doc_has_readiness_checklist_and_open_decisions():
    txt = _req(DESIGN).read_text(encoding="utf-8")
    assert "D-R.1 Frozen parameters" in txt
    assert "D-R.2 Open methodological decisions" in txt
    assert "D-R.3 Hard gates" in txt


def test_pd_02_design_doc_flags_zero_variance_exporter():
    txt = _req(DESIGN).read_text(encoding="utf-8")
    assert "zero-variance on the FI cohort" in txt or "Exporter is zero-variance" in txt


def test_pd_03_design_doc_names_correct_w2_total():
    txt = _req(DESIGN).read_text(encoding="utf-8")
    assert "6.1463" in txt
    # The arithmetic-error correction must be flagged
    assert "5.146" in txt  # the OLD wrong value is cited in the correction note


# ---------------------------------------------------------------------------
# SHA invariance
# ---------------------------------------------------------------------------
def test_sha_01_master_unchanged():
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
