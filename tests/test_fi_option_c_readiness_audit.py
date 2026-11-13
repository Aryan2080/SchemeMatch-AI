"""Validation tests for the FI Option C implementation-readiness audit."""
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
AUDIT = ROOT / "reports/experiments/fi_option_c_audit"
REPORT = ROOT / "reports/experiments/fi_option_c_readiness_audit.md"
MASTER = ROOT / "data/processed/master_establishment.parquet"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# Part A — W2 reconciliation
# ---------------------------------------------------------------------------
def test_a_01_w2_before_matches_6_1463_exactly():
    with _req(AUDIT / "A_w2_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    before = float(d["total_weight_before_exclusion"])
    expected = math.sqrt(3) + 1.0 + math.sqrt(2) + 2.0
    assert abs(before - expected) < 1e-6
    assert abs(before - 6.14626) < 0.001


def test_a_02_w2_after_matches_5_7321_exactly():
    with _req(AUDIT / "A_w2_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    after = float(d["total_weight_after_exclusion"])
    expected = math.sqrt(3) + 1.0 + 1.0 + 2.0
    assert abs(after - expected) < 1e-6
    assert abs(after - 5.73205) < 0.001


def test_a_03_change_equals_sqrt_2_minus_1():
    with _req(AUDIT / "A_w2_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    change = float(d["resulting_change"])
    assert abs(change - (math.sqrt(2) - 1)) < 1e-6
    assert d["matches_expected_change_sqrt2_minus_1"] is True


def test_a_04_only_b2i220_excluded():
    with _req(AUDIT / "A_w2_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["features_excluded_zero_variance"] == ["b2i220"]
    assert d["features_active"] == 9


def test_a_05_family_sizes_recomputed_after_exclusion():
    with _req(AUDIT / "A_w2_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    before = d["family_sizes_before_exclusion"]
    after = d["family_sizes_after_exclusion"]
    assert before == {"scale": 3, "maturity": 1, "structural": 2, "credit": 4}
    assert after == {"scale": 3, "maturity": 1, "structural": 1, "credit": 4}


def test_a_06_gower_weight_consistency_verified():
    with _req(AUDIT / "A_gower_weight_consistency.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["numerator_uses_weights_vector"] is True
    assert d["denominator_uses_same_weights_vector"] is True
    assert d["weighted_share_denominator_matches_sum_of_weights_vector"] is True


def test_a_07_reconciliation_table_has_10_rows():
    df = pd.read_csv(_req(AUDIT / "A_w2_reconciliation.csv"))
    assert len(df) == 10
    excl = df[df["active_or_excluded"] == "EXCLUDED"]
    assert len(excl) == 1
    assert excl.iloc[0]["feature"] == "b2i220"


# ---------------------------------------------------------------------------
# Part B — loans_source_count normalisation
# ---------------------------------------------------------------------------
def test_b_01_distribution_shows_98_pct_at_value_1():
    df = pd.read_csv(_req(AUDIT / "B_loans_source_count_distribution.csv"))
    one = df[df["value"] == 1].iloc[0]
    assert float(one["pct_of_observed"]) >= 98.0


def test_b_02_only_three_unique_values():
    df = pd.read_csv(_req(AUDIT / "B_loans_source_count_distribution.csv"))
    assert set(df["value"]) == {1, 2, 3}


def test_b_03_iqr_is_zero_but_range_is_nonzero():
    with _req(AUDIT / "B_loans_source_count_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["iqr"] == 0.0
    assert d["range"] == 2
    assert d["n_unique_values"] == 3


def test_b_04_policies_rank_correlated_near_1():
    with _req(AUDIT / "B_policies_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert float(d["spearman_B_vs_A"]) > 0.999
    assert float(d["spearman_C_vs_A"]) > 0.999


def test_b_05_policy_a_recommended_in_summary():
    with _req(AUDIT / "B_policies_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    rec = d["policy_recommendation"]
    assert "Policy A" in rec
    assert "most defensible" in rec


def test_b_06_policy_b_compresses_max_dissim():
    df = pd.read_csv(_req(AUDIT / "B_policy_comparison.csv"))
    # Under policy B, "pct_at_max_dissimilarity_1p0" on ALL should be greater than under A
    a_all = df[(df["policy"] == "A_full_range") & (df["pair_type"] == "ALL")].iloc[0]
    b_all = df[(df["policy"] == "B_half_range") & (df["pair_type"] == "ALL")].iloc[0]
    assert float(b_all["pct_at_max_dissimilarity_1p0"]) >= float(a_all["pct_at_max_dissimilarity_1p0"])


# ---------------------------------------------------------------------------
# Part C — PAM singletons + unreachable
# ---------------------------------------------------------------------------
def test_c_01_pam_singleton_inventory_shows_expected_pattern():
    df = pd.read_csv(_req(AUDIT / "C_pam_singleton_inventory.csv"))
    # At k=3 under each policy: 1 singleton + 1 unreachable row entry
    for pol in (0.5, 0.6):
        for k in (3, 4):
            sub = df[(df["policy"] == pol) & (df["k"] == k)]
            n_singletons = int((sub["cluster_type"] == "SINGLETON").sum())
            # k=3 → 1 singleton, k=4 → 2 singletons
            expected_singletons = k - 2
            assert n_singletons == expected_singletons, \
                f"policy={pol} k={k}: expected {expected_singletons} singletons, got {n_singletons}"


def test_c_02_implementation_audit_explains_singletons():
    with _req(AUDIT / "C_pam_implementation_audit.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    diag = d["singleton_origin_diagnosis"]
    assert "isolated" in diag.lower()
    assert "overlap-policy-induced" in diag or "overlap" in diag
    assert "not a PAM bug" in diag or "NOT a PAM bug" in diag


def test_c_03_pam_metric_treatment_distinguishes_three_categories():
    with _req(AUDIT / "C_pam_implementation_audit.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    m = d["metric_treatment"]
    assert "clustered_observations" in m
    assert "noise_label_minus_1" in m
    assert "singleton_clusters" in m


# ---------------------------------------------------------------------------
# Part D — 20k connectivity
# ---------------------------------------------------------------------------
def test_d_01_connectivity_summary_has_both_policies():
    with _req(AUDIT / "D_connectivity_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert "0.50" in d and "0.60" in d


def test_d_02_policy_050_meets_95pct_criterion():
    with _req(AUDIT / "D_connectivity_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    p050 = d["0.50"]
    assert p050["meets_95pct_largest_criterion"] is True
    assert float(p050["largest_component_share"]) >= 0.95


def test_d_03_policy_060_FAILS_95pct_criterion():
    with _req(AUDIT / "D_connectivity_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    p060 = d["0.60"]
    assert p060["meets_95pct_largest_criterion"] is False
    assert float(p060["largest_component_share"]) < 0.95


def test_d_04_second_largest_is_tiny_singleton():
    """Under both policies, the second-largest component is size 1 —
    characteristic of 'giant component + isolated vertices' structure."""
    with _req(AUDIT / "D_connectivity_summary.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    for pol in ("0.50", "0.60"):
        assert int(d[pol]["second_largest_component_size"]) == 1


def test_d_05_connectivity_computed_without_distance_matrix():
    """The connectivity script uses union-find on blockwise overlap only.
    No 20k × 20k distance matrix exists under the audit outputs."""
    # Check that no 20k × 20k matrix was written
    for p in AUDIT.glob("*.parquet"):
        md = pq.read_metadata(p)
        assert md.num_rows < 20_000, f"audit wrote a 20k-row parquet: {p}"


# ---------------------------------------------------------------------------
# Part E — HDBSCAN availability
# ---------------------------------------------------------------------------
def test_e_01_four_packages_all_not_available():
    df = pd.read_csv(_req(AUDIT / "E_hdbscan_availability.csv"))
    assert len(df) == 4
    assert (df["status"] == "NOT_AVAILABLE").all()


def test_e_02_install_options_documented_but_not_executed():
    with _req(AUDIT / "E_hdbscan_install_options.json").open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert "option_1_pypi_hdbscan_standalone" in d
    assert "option_2_scikit_learn_builtin_hdbscan" in d
    # The numpy-only implementation is documented as NOT RECOMMENDED
    opt4 = d["option_4_not_recommended_numpy_implementation"]
    combined = opt4.get("description", "") + " " + opt4.get("risk", "")
    assert "HIGH" in combined or "not recommended" in combined.lower() or "NOT RECOMMENDED" in combined


# ---------------------------------------------------------------------------
# Report presence + content
# ---------------------------------------------------------------------------
def test_report_01_exists_and_has_executive_verdict():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Executive verdict" in txt
    assert "90.14%" in txt or "90.14" in txt
    assert "97.09%" in txt or "97.09" in txt


def test_report_02_recommends_policy_a_for_loans_source_count():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Policy A" in txt and "most defensible" in txt


def test_report_03_notes_path_correction_from_single_m():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "schemematch" in txt  # user typo
    assert "schememmatch" in txt  # real path


def test_report_04_flags_060_as_not_ready():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "0.60" in txt
    assert ("NOT ready" in txt or "FAILS 95" in txt or "FAILS the 95" in txt)


def test_report_05_lists_five_conditions_for_hdbscan():
    txt = _req(REPORT).read_text(encoding="utf-8")
    assert "Conditions required before future HDBSCAN authorisation" in txt


# ---------------------------------------------------------------------------
# SHA invariance across all 5 canonical artefacts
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
        ROOT / "data/processed/experiments/fi_option_c/pam_labels_4k.parquet": (4_000, 11),
    }.items():
        md = pq.read_metadata(p)
        assert md.num_rows == rows, f"{p} rows changed to {md.num_rows}"
        assert md.num_columns == cols, f"{p} cols changed to {md.num_columns}"
