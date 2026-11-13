"""Tests for the Policy A normalization correction and the Addendum audit."""
from __future__ import annotations
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
sys.path.insert(0, str(ROOT / "src"))
from schememmatch.gower import (  # noqa: E402
    FeatureSpec,
    fit_feature_specs,
    family_w2_weights,
    compute_gower_pairwise,
    prepare_feature_arrays,
    NORMALIZATION_POLICY_A,
    NORMALIZATION_POLICY_B_HISTORICAL,
    NORMALIZATION_POLICY_VERSION,
)

AUDIT = ROOT / "reports/experiments/fi_option_c_audit"
REPORT = ROOT / "reports/experiments/fi_option_c_readiness_audit.md"
MASTER = ROOT / "data/processed/master_establishment.parquet"
PAM_HISTORICAL = ROOT / "data/processed/experiments/fi_option_c/pam_labels_4k.parquet"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Gower Policy A / Policy B semantics
# ---------------------------------------------------------------------------
def test_policy_01_constants_and_registry_present():
    assert NORMALIZATION_POLICY_A == "A"
    assert NORMALIZATION_POLICY_B_HISTORICAL == "B_historical"
    assert "A" in NORMALIZATION_POLICY_VERSION
    assert "B_historical" in NORMALIZATION_POLICY_VERSION


def test_policy_02_default_is_policy_A():
    # loans_source_count-like distribution: 98% at 1, 2% at 2, 1 at 3
    data = {"lsc": np.concatenate([np.full(9800, 1.0), np.full(199, 2.0), np.full(1, 3.0)])}
    specs = [FeatureSpec(name="lsc", kind="continuous", family="credit")]
    fitted = fit_feature_specs(data, specs)
    assert fitted[0].normalization_policy_ == "A"
    assert fitted[0].range_ == 2.0  # max - min = 3 - 1 = 2
    assert fitted[0].range_method_ == "policyA_max_minus_min"


def test_policy_03_policy_B_historical_uses_half_range():
    data = {"lsc": np.concatenate([np.full(9800, 1.0), np.full(199, 2.0), np.full(1, 3.0)])}
    specs = [FeatureSpec(name="lsc", kind="continuous", family="credit")]
    fitted = fit_feature_specs(data, specs,
                                normalization_policy=NORMALIZATION_POLICY_B_HISTORICAL)
    assert fitted[0].normalization_policy_ == "B_historical"
    assert fitted[0].range_ == 1.0  # (max - min) * 0.5
    assert fitted[0].range_method_ == "policyB_historical_max_minus_min_x_0.5"


def test_policy_04_invalid_policy_raises_valueerror():
    data = {"x": np.array([1.0, 2.0, 3.0])}
    specs = [FeatureSpec(name="x", kind="continuous", family="scale")]
    with pytest.raises(ValueError, match="normalization_policy must be one of"):
        fit_feature_specs(data, specs, normalization_policy="invalid")


def test_policy_05_zero_range_feature_is_zero_variance():
    """Truly zero-range (max == min) feature is caught by n_unique <= 1."""
    data = {"const": np.full(100, 5.0)}
    specs = [FeatureSpec(name="const", kind="continuous", family="scale")]
    fitted = fit_feature_specs(data, specs)
    assert fitted[0].is_zero_variance_ is True
    assert "excluded as constant feature" in fitted[0].exclusion_reason_


def test_policy_06_iqr_positive_uses_iqr_x_1_5_regardless_of_policy():
    """When IQR > 0, both policies use IQR × 1.5."""
    rng = np.random.default_rng(42)
    data = {"x": rng.normal(100, 20, size=1000)}
    specs = [FeatureSpec(name="x", kind="continuous", family="scale")]
    fitted_A = fit_feature_specs(data, specs, normalization_policy="A")
    fitted_B = fit_feature_specs(data, specs, normalization_policy="B_historical")
    assert fitted_A[0].range_ == fitted_B[0].range_
    assert fitted_A[0].range_method_ == "iqr_x_1.5"
    assert fitted_B[0].range_method_ == "iqr_x_1.5"


def _lsc_like():
    """Loans-source-count-like distribution: 98% at 1, 1.87% at 2, 0.01% at 3.
    This produces Q25 = Q75 = 1, IQR = 0, hitting the policy-specific fallback."""
    return np.concatenate([np.full(9800, 1.0), np.full(199, 2.0), np.full(1, 3.0)])


def test_policy_07_policy_A_dissimilarities_on_lsc_match_standard_gower():
    """For an lsc-like concentrated count distribution (IQR=0), Policy A gives
    d(1,2)=0.5, d(1,3)=1.0, d(2,3)=0.5 (standard Gower observed-range)."""
    data = {"lsc": _lsc_like()}
    specs = [FeatureSpec(name="lsc", kind="continuous", family="credit")]
    fitted = fit_feature_specs(data, specs, normalization_policy="A")
    r = fitted[0].range_
    assert r == 2.0
    assert fitted[0].range_method_ == "policyA_max_minus_min"
    assert abs(abs(1 - 2) / r - 0.5) < 1e-9
    assert abs(abs(1 - 3) / r - 1.0) < 1e-9
    assert abs(abs(2 - 3) / r - 0.5) < 1e-9


def test_policy_08_policy_B_dissimilarities_cap_at_1():
    """For Policy B historical on lsc-like data, d(1,2)=1.0 (cap), d(1,3)=2.0->1.0, d(2,3)=1.0."""
    data = {"lsc": _lsc_like()}
    specs = [FeatureSpec(name="lsc", kind="continuous", family="credit")]
    fitted = fit_feature_specs(data, specs, normalization_policy="B_historical")
    r = fitted[0].range_
    assert r == 1.0
    assert fitted[0].range_method_ == "policyB_historical_max_minus_min_x_0.5"
    assert abs(1 - 2) / r == 1.0
    assert abs(1 - 3) / r == 2.0  # exceeds; downstream Gower caps to 1.0
    assert abs(2 - 3) / r == 1.0


# ---------------------------------------------------------------------------
# Historical Policy B reproducibility
# ---------------------------------------------------------------------------
def test_policy_09_policy_B_historical_name_preserved_for_reproducibility():
    """Policy B must remain callable so historical PAM outputs can be re-derived."""
    data = {"lsc": _lsc_like()}
    specs = [FeatureSpec(name="lsc", kind="continuous", family="credit")]
    fitted = fit_feature_specs(data, specs, normalization_policy="B_historical")
    assert fitted[0].range_ == 1.0


# ---------------------------------------------------------------------------
# Addendum.B — 4k pilot distribution comparison
# ---------------------------------------------------------------------------
def test_addb_01_policy_a_vs_b_distributions_exist():
    df = pd.read_csv(_req(AUDIT / "F_policy_A_vs_B_distributions.csv"))
    assert set(df["pair_type"]) == {"ALL", "SHG-SHG", "NKO-NKO", "MIXED"}


def test_addb_02_lsc_range_doubled_under_policy_a():
    with _req(AUDIT / "F_policy_A_vs_B_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["loans_source_count_range_A"] == 2.0
    assert d["loans_source_count_range_B"] == 1.0


def test_addb_03_spearman_near_1():
    with _req(AUDIT / "F_policy_A_vs_B_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert float(d["spearman_correlation_ALL"]) > 0.999


def test_addb_04_most_pair_distances_identical():
    with _req(AUDIT / "F_policy_A_vs_B_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    # Most pairs don't involve differing lsc values → identical distances
    assert float(d["pct_pair_distances_identical"]) >= 98.0


def test_addb_05_eligibility_unchanged():
    """Policy A correction affects distance VALUES only, not pair ELIGIBILITY."""
    with _req(AUDIT / "F_policy_A_vs_B_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["validation"]["eligibility_unchanged_pct_inf_A_equals_B"] is True


def test_addb_06_max_abs_diff_bounded_by_lsc_weight():
    """Max abs diff per pair is bounded by lsc weight × 0.5 (= 0.25)."""
    with _req(AUDIT / "F_policy_A_vs_B_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    # lsc weight = 0.5; max half-diff = 0.25; over per-pair denominator ≤ sum of weights
    assert float(d["max_abs_distance_difference_overall"]) <= 0.25


def test_addb_07_policy_a_lsc_contribution_half_of_b():
    with _req(AUDIT / "F_policy_A_vs_B_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    a_m = float(d["lsc_contribution_A_mean"])
    b_m = float(d["lsc_contribution_B_mean"])
    assert abs(a_m * 2 - b_m) < 1e-4


# ---------------------------------------------------------------------------
# Addendum.C — 20k finite-neighbour degree
# ---------------------------------------------------------------------------
def test_addc_01_degree_csv_has_10_rows_2_policies_x_5_subsets():
    df = pd.read_csv(_req(AUDIT / "F_finite_neighbour_degree_20k.csv"))
    assert len(df) == 10
    assert set(df["subset"]) == {"ALL", "SHG", "NIC_K_only", "in_giant_component", "out_of_giant_component"}


def test_addc_02_out_of_giant_has_zero_finite_neighbours():
    df = pd.read_csv(_req(AUDIT / "F_finite_neighbour_degree_20k.csv"))
    oof = df[df["subset"] == "out_of_giant_component"]
    assert (oof["pct_zero_finite_neighbours"] == 100.0).all()
    assert (oof["max"] == 0).all()


def test_addc_03_in_giant_has_high_minimum_degree_at_050():
    df = pd.read_csv(_req(AUDIT / "F_finite_neighbour_degree_20k.csv"))
    ing = df[(df["subset"] == "in_giant_component") & (df["policy"] == 0.5)].iloc[0]
    assert int(ing["min"]) >= 10_000, f"giant-component min degree {ing['min']} too low"


def test_addc_04_policy_050_isolated_vertices_approx_582():
    df = pd.read_csv(_req(AUDIT / "F_finite_neighbour_degree_20k.csv"))
    oof = df[(df["subset"] == "out_of_giant_component") & (df["policy"] == 0.5)].iloc[0]
    assert int(oof["n_rows"]) == 582


def test_addc_05_degree_distribution_is_bimodal_at_050():
    """At 0.50: pct < 5 == pct zero (no middle-ground rows with 1-4 neighbours)."""
    df = pd.read_csv(_req(AUDIT / "F_finite_neighbour_degree_20k.csv"))
    all_050 = df[(df["subset"] == "ALL") & (df["policy"] == 0.5)].iloc[0]
    assert float(all_050["pct_lt_5"]) == float(all_050["pct_zero_finite_neighbours"])
    # Also pct < 30 == pct zero (no rows with 5-29 either)
    assert float(all_050["pct_lt_30"]) == float(all_050["pct_zero_finite_neighbours"])


def test_addc_06_shg_isolated_higher_rate_than_nko_at_050():
    df = pd.read_csv(_req(AUDIT / "F_finite_neighbour_degree_20k.csv"))
    shg = df[(df["subset"] == "SHG") & (df["policy"] == 0.5)].iloc[0]
    nko = df[(df["subset"] == "NIC_K_only") & (df["policy"] == 0.5)].iloc[0]
    assert float(shg["pct_zero_finite_neighbours"]) > float(nko["pct_zero_finite_neighbours"])


def test_addc_07_min_samples_up_to_30_well_supported():
    """At 0.50 policy, any min_samples ≤ 30 leaves only ~2.91% unsupported (= the 582 isolated vertices)."""
    with _req(AUDIT / "F_finite_neighbour_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    stats_050 = next(s for s in d["per_policy_summary"]["0.50"]["stats"] if s["subset"] == "ALL")
    assert float(stats_050["pct_lt_30"]) < 5.0
    # In the giant component, pct_lt_30 should be 0
    ig = next(s for s in d["per_policy_summary"]["0.50"]["stats"] if s["subset"] == "in_giant_component")
    assert float(ig["pct_lt_30"]) == 0.0


# ---------------------------------------------------------------------------
# Report content
# ---------------------------------------------------------------------------
def test_report_01_addendum_present():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Addendum" in txt
    assert "Policy A" in txt
    assert "Policy B" in txt
    assert "NORMALIZATION_POLICY_A" in txt or "normalization_policy" in txt


def test_report_02_notes_policy_B_still_callable():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "B_historical" in txt
    assert "reproducibility" in txt or "preserved" in txt


def test_report_03_updated_readiness_conditions_table():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "STILL REQUIRED" in txt or "DONE" in txt


def test_report_04_declares_no_full_distance_matrix_built():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Blockwise overlap only" in txt or "blockwise overlap only" in txt.lower()


# ---------------------------------------------------------------------------
# Historical PAM outputs unchanged
# ---------------------------------------------------------------------------
def test_integrity_01_pam_labels_untouched():
    md = pq.read_metadata(_req(PAM_HISTORICAL))
    assert md.num_rows == 4_000
    assert md.num_columns == 11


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


def test_sha_02_approved_outputs_shape_unchanged():
    for p, (rows, cols) in {
        ROOT / "data/processed/preprocessing/SchemeMatch_FI_OptionB_Matrix_v1.parquet": (25_849, 5),
        ROOT / "data/processed/final_outputs/SchemeMatch_Clustering_Matrix_v1.parquet": (712_651, 87),
        ROOT / "data/processed/cleaned/SchemeMatch_Cleaned_Enterprise_Profiles_v1.parquet": (712_651, 67),
        ROOT / "data/processed/final_outputs/SchemeMatch_Enterprise_Profiles_v1.parquet": (712_651, 61),
        ROOT / "data/processed/experiments/fi_option_b/labels_all_runs.parquet": (25_849, 34),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows, f"{p} rows changed"
        assert md.num_columns == cols, f"{p} cols changed"
