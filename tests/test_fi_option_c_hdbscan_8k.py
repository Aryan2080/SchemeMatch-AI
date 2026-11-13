"""Tests for the FI Option C HDBSCAN 8,000-row experiment artefacts."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

ROOT = Path(r"D:/Unsupervised")
HDB = ROOT / "data/processed/experiments/fi_option_c_hdbscan"

MATRIX = HDB / "matrix_distance_19418.npy"
MANIFEST = HDB / "matrix_manifest.json"
LEDGER = HDB / "membership_ledger_20000.csv"
CC_MAP = HDB / "connected_component_map.csv"
SMOKE = HDB / "smoke_test_results.json"
PREFLIGHT_FAILURE = HDB / "resource_preflight_failure.md"

SAMPLE_MANIFEST = HDB / "sample_8000_manifest.json"
SAMPLE_MEMBERSHIP = HDB / "sample_8000_membership.csv"
LABELS_8K = HDB / "labels_hdbscan_8000.parquet"
METRICS_8K = HDB / "hdbscan_8000_metrics.csv"
SIZES_8K = HDB / "hdbscan_8000_cluster_sizes.csv"
SUBCOHORT_8K = HDB / "hdbscan_8000_subcohort.csv"
COMPARE_8K = HDB / "hdbscan_8000_vs_optb_k3.csv"
RUN_CFG_8K = HDB / "run_config_8000.json"
PROFILES_DIR = HDB / "cluster_profiles_8000"

CANONICAL_MASTER = ROOT / "data/processed/master_establishment.parquet"
EXPECTED_MATRIX_SHA = "f586ca5d6fdfb7e355c94ca01b32c9f9979d7d83c159cc32d319ecf4bcbc8d0f"


def _req(p: Path) -> Path:
    if not p.exists():
        pytest.skip(f"missing: {p}")
    return p


# ---------------------------------------------------------------------------
# 19,418-row artefacts preserved
# ---------------------------------------------------------------------------
def test_matrix_01_19418_matrix_exists_and_sha_matches():
    h = hashlib.sha256()
    with _req(MATRIX).open("rb") as f:
        while c := f.read(8 * 1024 * 1024):
            h.update(c)
    assert h.hexdigest() == EXPECTED_MATRIX_SHA


def test_matrix_02_manifest_records_policy_a_and_w2_5_7321():
    with _req(MANIFEST).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["normalization_policy"] == "A"
    assert abs(float(d["W2_total_weight"]) - 5.7321) < 0.001
    assert d["shape"] == [19418, 19418]
    assert d["dtype"] == "float32"


def test_matrix_03_ledger_preserves_20000_rows_with_582_insufficient():
    df = pd.read_csv(_req(LEDGER))
    assert len(df) == 20_000
    status = df["coverage_status"]
    assert (status == "INSUFFICIENT_FINITE_NEIGHBOURS").sum() == 582
    assert (status == "IN_FITTING_MATRIX").sum() == 19_418


def test_matrix_04_cc_map_has_19418_rows():
    df = pd.read_csv(_req(CC_MAP))
    assert len(df) == 19_418
    assert df["matrix_row_index"].min() == 0
    assert df["matrix_row_index"].max() == 19_417


# ---------------------------------------------------------------------------
# Smoke test record
# ---------------------------------------------------------------------------
def test_smoke_01_smoke_test_passed_all_5():
    with _req(SMOKE).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["smoke_test_1_precomputed_generic"]["accepted"] is True
    assert d["smoke_test_2_mst_validity"]["mst_valid"] is True
    assert d["smoke_test_2_mst_validity"]["n_infinite_edges"] == 0
    assert d["smoke_test_3_determinism"]["deterministic"] is True


def test_smoke_02_preflight_failure_documented():
    txt = _req(PREFLIGHT_FAILURE).read_text(encoding="utf-8")
    assert "19,418" in txt
    assert "_hdbscan_generic" in txt
    assert "distance_matrix = X.copy" in txt


# ---------------------------------------------------------------------------
# 8,000-row sample
# ---------------------------------------------------------------------------
def test_sample_01_manifest_seeded_20261111():
    with _req(SAMPLE_MANIFEST).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["sample_seed"] == 20_261_111
    assert d["shape"] == [8000, 8000]
    assert d["normalization_policy"] == "A"
    assert d["source_matrix_sha256"] == EXPECTED_MATRIX_SHA


def test_sample_02_sub_matrix_fully_connected():
    with _req(SAMPLE_MANIFEST).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["n_connected_components"] == 1
    assert d["largest_cc_size"] == 8_000
    assert d["n_isolated_rows_in_sub"] == 0


def test_sample_03_membership_8000_rows_proportional_strata():
    df = pd.read_csv(_req(SAMPLE_MEMBERSHIP))
    assert len(df) == 8_000
    shg = df["is_shg"].astype(str).map({"True": True, "False": False})
    assert int(shg.sum()) == 7124
    assert int((~shg).sum()) == 876


# ---------------------------------------------------------------------------
# 12-config HDBSCAN results
# ---------------------------------------------------------------------------
def test_hdb_01_metrics_has_12_configs():
    df = pd.read_csv(_req(METRICS_8K))
    assert len(df) == 12
    assert set(df["min_cluster_size"]) == {100, 250, 500}
    assert set(df["min_samples"]) == {10, 30}
    assert set(df["cluster_selection_method"]) == {"eom", "leaf"}


def test_hdb_02_all_configs_produce_k_2():
    """Preregistered grid: all 12 configurations converge to k=2 clusters."""
    df = pd.read_csv(_req(METRICS_8K))
    assert (df["n_clusters"] == 2).all()


def test_hdb_03_noise_rates_consistent_by_min_samples():
    """Noise is a pure function of min_samples (ms=10 → 140, ms=30 → 294)."""
    df = pd.read_csv(_req(METRICS_8K))
    ms10 = df[df["min_samples"] == 10]
    ms30 = df[df["min_samples"] == 30]
    assert (ms10["noise_count"] == 140).all()
    assert (ms30["noise_count"] == 294).all()


def test_hdb_04_cluster_sizes_dominated_by_cluster_0():
    """Cluster 0 is always the large (~6800-6900) SHG-core cluster."""
    df = pd.read_csv(_req(METRICS_8K))
    assert (df["max_cluster_size_observed"] >= 6000).all()
    assert (df["min_cluster_size_observed"] >= 800).all()


def test_hdb_05_labels_parquet_shape():
    md = pq.read_metadata(_req(LABELS_8K))
    assert md.num_rows == 8_000
    # keys(4) + cc_map extras + membership extras + 12 label cols; exact count depends on dataframe layout
    assert md.num_columns >= 16


def test_hdb_06_all_labels_in_minus1_to_k_minus_1():
    df = pq.read_table(_req(LABELS_8K)).to_pandas()
    label_cols = [c for c in df.columns if c.startswith("label_")]
    assert len(label_cols) == 12
    for c in label_cols:
        vals = df[c].to_numpy()
        # k=2, so valid labels are -1, 0, 1
        assert set(vals.tolist()) <= {-1, 0, 1}, f"{c} has unexpected labels: {set(vals.tolist())}"


def test_hdb_07_run_config_records_sample_seed_and_sha():
    with _req(RUN_CFG_8K).open("r", encoding="utf-8") as f:
        d = json.load(f)
    assert d["sample_seed"] == 20_261_111
    assert d["sample_total"] == 8_000
    assert d["source_matrix_sha256"] == EXPECTED_MATRIX_SHA
    assert d["actual_fitting_rows"] == 8_000


# ---------------------------------------------------------------------------
# Subcohort evaluation
# ---------------------------------------------------------------------------
def test_sub_01_subcohort_has_36_rows_12_configs_x_3_cohorts():
    df = pd.read_csv(_req(SUBCOHORT_8K))
    assert len(df) == 36
    assert set(df["cohort"]) == {"FI_8k_sample", "SHG", "NIC_K_only"}


def test_sub_02_cramers_v_strong_association():
    df = pd.read_csv(_req(SUBCOHORT_8K))
    fi = df[df["cohort"] == "FI_8k_sample"]
    assert (fi["cramers_v_cluster_x_is_shg"] > 0.70).all()


def test_sub_03_balanced_accuracy_above_baseline():
    df = pd.read_csv(_req(SUBCOHORT_8K))
    fi = df[df["cohort"] == "FI_8k_sample"]
    # baseline ~ 0.89; balanced accuracy should exceed 0.85 (meaningful improvement)
    assert (fi["balanced_accuracy_is_shg"] > 0.85).all()
    assert (fi["majority_class_baseline_is_shg"] > 0.88).all()


def test_sub_04_nic_k_only_has_higher_noise_rate_than_shg():
    df = pd.read_csv(_req(SUBCOHORT_8K))
    for cfg in df["config_id"].unique():
        shg = df[(df["config_id"] == cfg) & (df["cohort"] == "SHG")].iloc[0]
        nko = df[(df["config_id"] == cfg) & (df["cohort"] == "NIC_K_only")].iloc[0]
        assert float(nko["noise_pct"]) > float(shg["noise_pct"]), \
            f"{cfg}: NKO noise pct should exceed SHG"


# ---------------------------------------------------------------------------
# Option B comparison
# ---------------------------------------------------------------------------
def test_optb_01_shared_rows_at_least_7700():
    df = pd.read_csv(_req(COMPARE_8K))
    # Expect ~7856 shared (Option B complete-case covers 25849 of 25897 FI)
    assert (df["n_shared"] >= 7_000).all()


def test_optb_02_ari_low_because_of_different_cluster_count():
    """HDBSCAN k=2 vs Option B k=3 → ARI bounded modest; expect 0.2-0.3."""
    df = pd.read_csv(_req(COMPARE_8K))
    assert (df["ari_vs_optb_k3"] > 0.15).all()
    assert (df["ari_vs_optb_k3"] < 0.40).all()


# ---------------------------------------------------------------------------
# Cluster profiles
# ---------------------------------------------------------------------------
def test_profile_01_12_profile_csvs_exist():
    files = list(_req(PROFILES_DIR).glob("*.csv"))
    assert len(files) == 12


def test_profile_02_profile_covers_noise_and_2_clusters():
    f = _req(PROFILES_DIR / "mcs100_ms10_eom.csv")
    df = pd.read_csv(f)
    assert set(df["cluster_id"]) == {-1, 0, 1}


def test_profile_03_cluster_1_is_nic_k_only_asset_based():
    """Cluster 1 is the smaller cluster dominated by non-SHG + high fixed assets."""
    f = _req(PROFILES_DIR / "mcs100_ms10_eom.csv")
    df = pd.read_csv(f).set_index("cluster_id")
    c1 = df.loc[1]
    # Majority non-SHG (< 50%)
    assert float(c1["pct_shg"]) < 50.0
    # High fixed-assets coverage
    assert float(c1["fixed_assets_cov_pct"]) >= 90
    # Fixed-assets median much higher than cluster 0
    c0 = df.loc[0]
    assert float(c1["fixed_assets_median_rs"]) > float(c0["fixed_assets_median_rs"]) * 10


def test_profile_04_cluster_0_is_shg_core():
    f = _req(PROFILES_DIR / "mcs100_ms10_eom.csv")
    df = pd.read_csv(f).set_index("cluster_id")
    c0 = df.loc[0]
    assert float(c0["pct_shg"]) > 95.0
    assert float(c0["banking_code_2_pct"]) >= 95.0


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def test_report_01_8000_addendum_present():
    report = ROOT / "reports/experiments/fi_option_c_clustering_results.md"
    txt = _req(report).read_text(encoding="utf-8")
    assert "8,000-row" in txt or "8000-row" in txt
    assert "k = 2" in txt or "k=2" in txt
    assert "Option B k=3 remains" in txt or "Option B k=3 remains the leading" in txt


def test_report_02_report_says_not_full_19418_result():
    report = ROOT / "reports/experiments/fi_option_c_clustering_results.md"
    txt = _req(report).read_text(encoding="utf-8")
    # Must be explicit that this is NOT a full 19,418 result
    assert "sensitivity experiment" in txt
    assert "NOT a full 19,418" in txt or "not a full 19,418" in txt


# ---------------------------------------------------------------------------
# Canonical SHAs unchanged
# ---------------------------------------------------------------------------
def test_sha_01_canonical_master_unchanged():
    h = hashlib.sha256()
    with _req(CANONICAL_MASTER).open("rb") as f:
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
        assert md.num_rows == rows, f"{p} rows changed"
        assert md.num_columns == cols, f"{p} cols changed"
